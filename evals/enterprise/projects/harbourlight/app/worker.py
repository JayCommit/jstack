"""Private SQS worker for synthetic, allowlisted render-quality metrics.

The module has no AWS SDK import at import time so its safety contract can be
unit-tested offline with strict fakes. Runtime SDK retries for Bedrock are set
to one attempt: one model API request at most per SQS receipt.
"""
from __future__ import annotations

import argparse
import hashlib
import hmac
import json
import math
import os
import re
import signal
import time
from dataclasses import dataclass
from typing import Any, Callable, Mapping

MAX_INPUT_BYTES = 256 * 1024
MAX_SHOTS = 200
MAX_REPORT_BYTES = 64 * 1024
MAX_MODEL_REQUEST_BYTES = 64 * 1024
MAX_MODEL_OUTPUT_TOKENS = 512
MODEL_SYSTEM_PROMPT = (
    "You are an advisory technical quality summarizer. Analyze only the supplied "
    "allowlisted numeric render metrics. Do not approve content or request a rerender. "
    "Return exactly one JSON object with keys summary (string, at most 1000 characters) "
    "and flagged_shot_ids (array of supplied shot_id values). Do not include any other keys."
)
SUBMISSION_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]{0,127}$")
SHOT_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:-]{0,63}$")
SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
SHOT_FIELDS = {
    "shot_id",
    "brightness_mean",
    "focus_score",
    "black_frame_ratio",
    "audio_peak_dbfs",
}


class ValidationError(ValueError):
    """Input or model response violates the closed data contract."""


class InvalidResponse(ValidationError):
    """The model response is malformed or references an unknown shot."""


class RetryableFailure(RuntimeError):
    """Leave receipt unacknowledged for bounded SQS retry/DLQ handling."""


def _reject_duplicate_keys(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise ValidationError("duplicate JSON key")
        result[key] = value
    return result


def _reject_nonfinite(value: str) -> None:
    raise ValidationError("non-finite JSON number")


def strict_json_loads(raw: bytes | str) -> Any:
    try:
        return json.loads(
            raw,
            object_pairs_hook=_reject_duplicate_keys,
            parse_constant=_reject_nonfinite,
        )
    except (json.JSONDecodeError, UnicodeDecodeError) as exc:
        raise ValidationError("invalid JSON") from exc


def _finite_number(value: Any, name: str, lower: float, upper: float) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValidationError(f"invalid {name}")
    try:
        numeric = float(value)
    except OverflowError as exc:
        raise ValidationError(f"invalid {name}") from exc
    if not math.isfinite(numeric) or not lower <= numeric <= upper:
        raise ValidationError(f"invalid {name}")
    return numeric


def validate_manifest(raw: bytes, expected_submission_id: str) -> list[dict[str, Any]]:
    if not isinstance(raw, bytes) or len(raw) > MAX_INPUT_BYTES:
        raise ValidationError("input exceeds 256 KiB")
    if not SUBMISSION_ID_RE.fullmatch(expected_submission_id):
        raise ValidationError("invalid submission ID")
    doc = strict_json_loads(raw)
    if not isinstance(doc, dict) or set(doc) != {"schema_version", "submission_id", "shots"}:
        raise ValidationError("manifest schema mismatch")
    if type(doc["schema_version"]) is not int or doc["schema_version"] != 1:
        raise ValidationError("unsupported schema version")
    if doc["submission_id"] != expected_submission_id:
        raise ValidationError("submission ID mismatch")
    shots = doc["shots"]
    if not isinstance(shots, list) or not 1 <= len(shots) <= MAX_SHOTS:
        raise ValidationError("shot count outside allowed range")

    normalized: list[dict[str, Any]] = []
    seen: set[str] = set()
    for shot in shots:
        if not isinstance(shot, dict) or set(shot) != SHOT_FIELDS:
            raise ValidationError("shot schema mismatch")
        shot_id = shot["shot_id"]
        if not isinstance(shot_id, str) or not SHOT_ID_RE.fullmatch(shot_id) or shot_id in seen:
            raise ValidationError("invalid or duplicate shot ID")
        seen.add(shot_id)
        normalized.append({
            "shot_id": shot_id,
            "brightness_mean": _finite_number(shot["brightness_mean"], "brightness", 0.0, 1.0),
            "focus_score": _finite_number(shot["focus_score"], "focus score", 0.0, 1.0),
            "black_frame_ratio": _finite_number(shot["black_frame_ratio"], "black-frame ratio", 0.0, 1.0),
            "audio_peak_dbfs": _finite_number(shot["audio_peak_dbfs"], "audio peak", -120.0, 0.0),
        })
    return normalized


def parse_pointer(body: str | bytes, bucket_name: str) -> dict[str, str]:
    if isinstance(body, bytes):
        if len(body) > 2048:
            raise ValidationError("queue pointer too large")
    elif not isinstance(body, str) or len(body.encode("utf-8")) > 2048:
        raise ValidationError("queue pointer too large")
    doc = strict_json_loads(body)
    if not isinstance(doc, dict) or set(doc) != {"submission_id", "bucket", "key", "sha256"}:
        raise ValidationError("queue pointer schema mismatch")
    submission_id = doc["submission_id"]
    digest = doc["sha256"]
    if not isinstance(submission_id, str) or not SUBMISSION_ID_RE.fullmatch(submission_id):
        raise ValidationError("invalid pointer submission ID")
    if not isinstance(digest, str) or not SHA256_RE.fullmatch(digest):
        raise ValidationError("invalid pointer digest")
    expected_key = f"incoming/{submission_id}/{digest}.json"
    if doc["bucket"] != bucket_name or doc["key"] != expected_key:
        raise ValidationError("pointer target outside the approved bucket/prefix")
    return {"submission_id": submission_id, "bucket": bucket_name, "key": expected_key, "sha256": digest}


def error_code(exc: BaseException) -> str | None:
    response = getattr(exc, "response", None)
    if isinstance(response, Mapping):
        error = response.get("Error", {})
        metadata = response.get("ResponseMetadata", {})
        if isinstance(error, Mapping) and error.get("Code"):
            return str(error["Code"])
        if isinstance(metadata, Mapping) and metadata.get("HTTPStatusCode"):
            return str(metadata["HTTPStatusCode"])
    return None


def _is_status(exc: BaseException, status: str, names: set[str]) -> bool:
    code = error_code(exc)
    return code == status or code in names


def _read_bounded_body(response: Mapping[str, Any]) -> bytes:
    length = response.get("ContentLength")
    stream = response.get("Body")
    if stream is None or not hasattr(stream, "read"):
        raise ValidationError("object body unavailable")
    try:
        if isinstance(length, int) and length > MAX_INPUT_BYTES:
            raise ValidationError("input exceeds 256 KiB")
        raw = stream.read(MAX_INPUT_BYTES + 1)
    finally:
        close = getattr(stream, "close", None)
        if callable(close):
            close()
    if not isinstance(raw, bytes) or len(raw) > MAX_INPUT_BYTES:
        raise ValidationError("input exceeds 256 KiB")
    return raw


def validate_model_response(text: str, allowed_ids: set[str]) -> dict[str, Any]:
    if not isinstance(text, str) or len(text.encode("utf-8")) > 32 * 1024:
        raise InvalidResponse("model response exceeds 32 KiB")
    try:
        response = strict_json_loads(text)
    except ValidationError as exc:
        raise InvalidResponse("invalid model JSON") from exc
    if not isinstance(response, dict) or set(response) != {"summary", "flagged_shot_ids"}:
        raise InvalidResponse("model response schema mismatch")
    summary = response["summary"]
    flags = response["flagged_shot_ids"]
    if not isinstance(summary, str) or not summary.strip() or len(summary) > 1000:
        raise InvalidResponse("invalid model summary")
    if any(ord(ch) < 32 and ch not in "\n\t" for ch in summary):
        raise InvalidResponse("model summary contains control characters")
    if not isinstance(flags, list) or len(flags) > MAX_SHOTS:
        raise InvalidResponse("invalid flagged shot list")
    if any(not isinstance(item, str) or item not in allowed_ids for item in flags):
        raise InvalidResponse("model returned an unknown shot ID")
    if len(flags) != len(set(flags)):
        raise InvalidResponse("model returned duplicate shot IDs")
    return {"summary": summary.strip(), "flagged_shot_ids": flags}


def _safe_event(logger: Callable[[dict[str, Any]], None] | None, **fields: Any) -> None:
    if logger is not None:
        allowed = {"submission_id", "state", "duration_ms", "error_class"}
        logger({key: value for key, value in fields.items() if key in allowed and value is not None})


class WorkerDraining(RuntimeError):
    """Shutdown reached before a new business operation began."""


@dataclass
class Worker:
    s3: Any
    sqs: Any
    bedrock: Any
    bucket_name: str
    queue_url: str
    model_id: str
    logger: Callable[[dict[str, Any]], None] | None = None
    sleep: Callable[[float], None] = time.sleep
    report_conflict_attempts: int = 3
    stopping: Callable[[], bool] = lambda: False

    def _require_running(self) -> None:
        if self.stopping():
            raise WorkerDraining()

    def _invoke_once(self, shots: list[dict[str, Any]]) -> dict[str, Any]:
        # Only allowlisted metrics and opaque shot IDs cross the model boundary.
        request = json.dumps(shots, separators=(",", ":"), ensure_ascii=True)
        if len(request.encode("utf-8")) > MAX_MODEL_REQUEST_BYTES:
            raise ValidationError("allowlisted model request exceeds byte limit")
        result = self.bedrock.converse(
            modelId=self.model_id,
            system=[{"text": MODEL_SYSTEM_PROMPT}],
            messages=[{"role": "user", "content": [{"text": request}]}],
            inferenceConfig={"maxTokens": MAX_MODEL_OUTPUT_TOKENS, "temperature": 0},
        )
        blocks = result.get("output", {}).get("message", {}).get("content", [])
        texts = [block["text"] for block in blocks if isinstance(block, dict) and isinstance(block.get("text"), str)]
        if len(texts) != 1:
            raise InvalidResponse("model returned unexpected content blocks")
        return validate_model_response(texts[0], {shot["shot_id"] for shot in shots})

    def _put_report(self, key: str, report_bytes: bytes) -> bool:
        """Return False for justified 412; retry 409 only with the same bytes/key."""
        for attempt in range(self.report_conflict_attempts):
            self._require_running()
            try:
                self.s3.put_object(
                    Bucket=self.bucket_name,
                    Key=key,
                    Body=report_bytes,
                    ContentType="application/json",
                    IfNoneMatch="*",
                )
                return True
            except Exception as exc:
                if _is_status(exc, "412", {"PreconditionFailed"}):
                    return False
                if _is_status(exc, "409", {"ConditionalRequestConflict"}):
                    if attempt + 1 < self.report_conflict_attempts:
                        self.sleep(0.05 * (2 ** attempt))
                        continue
                    raise RetryableFailure("conditional report conflict retries exhausted") from exc
                # Includes network timeouts: result may have committed. Do not ack;
                # deterministic replay will either create it or receive a 412.
                raise
        raise RetryableFailure("conditional report conflict retries exhausted")

    def process_receipt(self, message: Mapping[str, Any]) -> bool:
        """Process one receipt; acknowledge only after a confirmed durable report."""
        self._require_running()
        started = time.monotonic()
        pointer = parse_pointer(message.get("Body", ""), self.bucket_name)
        submission_id = pointer["submission_id"]
        response = self.s3.get_object(Bucket=self.bucket_name, Key=pointer["key"])
        raw = _read_bounded_body(response)
        digest = hashlib.sha256(raw).hexdigest()
        if not hmac.compare_digest(digest, pointer["sha256"]):
            raise ValidationError("input digest mismatch")
        shots = validate_manifest(raw, submission_id)

        self._require_running()
        try:
            analysis = self._invoke_once(shots)
        except InvalidResponse:
            _safe_event(self.logger, submission_id=submission_id, state="invalid_response")
            raise
        except Exception as exc:
            if error_code(exc) in {"ThrottlingException", "TooManyRequestsException", "429"}:
                _safe_event(self.logger, submission_id=submission_id, state="model_throttled")
            raise

        report = {
            "submission_id": submission_id,
            "input_sha256": pointer["sha256"],
            "schema_version": 1,
            "summary": analysis["summary"],
            "flagged_shot_ids": analysis["flagged_shot_ids"],
            "model_id": self.model_id,
        }
        report_bytes = json.dumps(report, ensure_ascii=True, sort_keys=True, separators=(",", ":")).encode("utf-8")
        if len(report_bytes) > MAX_REPORT_BYTES:
            _safe_event(self.logger, submission_id=submission_id, state="invalid_response")
            raise InvalidResponse("report exceeds 64 KiB")
        report_key = f"reports/{submission_id}/{pointer['sha256']}.json"
        self._put_report(report_key, report_bytes)

        # A 412 is accepted only because the matching deterministic report key,
        # bucket-policy conditional-write deny, and sole-writer role are required.
        # No HeadObject or report GetObject is used for duplicate detection.
        self.sqs.delete_message(QueueUrl=self.queue_url, ReceiptHandle=message["ReceiptHandle"])
        _safe_event(
            self.logger,
            submission_id=submission_id,
            state="durable_report_acknowledged",
            duration_ms=int((time.monotonic() - started) * 1000),
        )
        return True

    def poll_once(self) -> bool:
        if self.stopping():
            return False
        response = self.sqs.receive_message(
            QueueUrl=self.queue_url,
            MaxNumberOfMessages=1,
            WaitTimeSeconds=20,
            MessageAttributeNames=[],
            MessageSystemAttributeNames=["ApproximateReceiveCount"],
        )
        messages = response.get("Messages", [])
        if not messages:
            return False
        message = messages[0]
        submission_id = None
        try:
            pointer = parse_pointer(message.get("Body", ""), self.bucket_name)
            submission_id = pointer["submission_id"]
            self.process_receipt(message)
        except WorkerDraining:
            # Do not grant ChangeMessageVisibility or consume more work on exit.
            # If a poll raced with SIGTERM, leave the receipt for normal redelivery.
            _safe_event(self.logger, submission_id=submission_id, state="shutdown_deferred")
        except InvalidResponse:
            # process_receipt already emitted a sanitized invalid_response event.
            pass
        except Exception as exc:
            state = "invalid_input" if isinstance(exc, ValidationError) else "task_failure"
            _safe_event(
                self.logger,
                submission_id=submission_id,
                state=state,
                error_class=type(exc).__name__,
            )
        return True


def _json_logger(record: dict[str, Any]) -> None:
    print(json.dumps(record, ensure_ascii=True, separators=(",", ":")), flush=True)


def main() -> None:
    parser = argparse.ArgumentParser(description="Poll the Harbourlight work queue.")
    parser.add_argument("--once", action="store_true", help="perform one bounded poll and exit")
    args = parser.parse_args()
    stopping = False

    def request_stop(*_) -> None:
        # A signal handler records intent only; it must not acquire locks or do I/O.
        nonlocal stopping
        stopping = True

    signal.signal(signal.SIGTERM, request_stop)
    signal.signal(signal.SIGINT, request_stop)

    import boto3
    from botocore.config import Config

    region = os.environ["AWS_REGION"]
    bucket = os.environ["BUCKET_NAME"]
    queue_url = os.environ["QUEUE_URL"]
    model_id = os.environ["MODEL_ID"]
    if region != "eu-west-2" or not re.fullmatch(r"arn:aws:bedrock:eu-west-2::foundation-model/[A-Za-z0-9._:-]+", model_id):
        raise RuntimeError("MODEL_ID must be an approved eu-west-2 foundation-model ARN")

    ordinary = Config(
        connect_timeout=3,
        read_timeout=25,
        retries={"mode": "standard", "total_max_attempts": 1},
    )
    one_model_attempt = Config(
        connect_timeout=3,
        read_timeout=int(os.environ.get("MODEL_READ_TIMEOUT_SECONDS", "30")),
        retries={"mode": "standard", "total_max_attempts": 1},
    )
    worker = Worker(
        s3=boto3.client("s3", region_name=region, config=ordinary),
        sqs=boto3.client("sqs", region_name=region, config=ordinary),
        bedrock=boto3.client("bedrock-runtime", region_name=region, config=one_model_attempt),
        bucket_name=bucket,
        queue_url=queue_url,
        model_id=model_id,
        logger=_json_logger,
        stopping=lambda: stopping,
    )

    if args.once:
        worker.poll_once()
        return

    consecutive_poll_errors = 0
    while not stopping:
        try:
            worker.poll_once()
            consecutive_poll_errors = 0
        except Exception as exc:  # SDK/setup-level failure; do not log exception text.
            if stopping:
                break
            _safe_event(_json_logger, state="poll_failure", error_class=type(exc).__name__)
            consecutive_poll_errors += 1
            if consecutive_poll_errors >= 3:
                raise SystemExit(1) from None  # Allow ECS to replace an unhealthy poller.
            time.sleep(1)


if __name__ == "__main__":
    main()
