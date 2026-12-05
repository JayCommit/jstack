"""Offline write-once report persistence contract for the enterprise benchmark.

This module deliberately has no cloud SDK dependency. Provider adapters accept
injected clients/transports, making the operation shape testable without making
any network calls. It is a benchmark reference contract, not a deployable worker.

Primary API semantics:

* S3 PutObject with ``If-None-Match: *``: 412 means the precondition failed;
  409 ConditionalRequestConflict is a retryable conflict, not success.
  https://docs.aws.amazon.com/AmazonS3/latest/userguide/conditional-writes.html
  https://docs.aws.amazon.com/AmazonS3/latest/API/API_PutObject.html
* Azure Put Blob supports conditional headers; a create-only write needs the
  ``blobs/add/action`` permission, not the overwrite-capable ``blobs/write``.
  https://learn.microsoft.com/en-us/rest/api/storageservices/put-blob
  https://learn.microsoft.com/en-us/rest/api/storageservices/authorize-with-azure-active-directory
  https://learn.microsoft.com/en-us/rest/api/storageservices/blob-service-error-codes

The caller must authenticate the queue delivery and verify its input identity
before constructing VerifiedJob. The key namespace must be exclusive to this
worker, immutable for a job/input digest, and protected from deletion. A replay
is therefore a verified *logical job* replay, not byte-for-byte verification of
the pre-existing report (this writer intentionally cannot read it).
"""

from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass
from typing import Any, Callable, Mapping, Protocol


_SAFE_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$")
_SHA256 = re.compile(r"^[0-9a-f]{64}$")
_MAX_MODEL_BYTES = 64 * 1024
_MAX_REPORT_BYTES = 80 * 1024
_MAX_FINDINGS = 100
_MAX_TEXT = 4_000


class ContractError(ValueError):
    """Input cannot be safely represented by this contract."""


class StoreError(RuntimeError):
    """Base class for storage outcomes that must not be acknowledged."""


class AccessDenied(StoreError):
    """The injected identity is not authorized for the requested write."""


class RetryableConflict(StoreError):
    """A conditional write conflicted; retry through the queue/redrive path."""


class AmbiguousStoreOutcome(StoreError):
    """The provider outcome is unknown; do not acknowledge the queue item."""


class UnexpectedStoreResponse(StoreError):
    """The provider returned an unrecognized response; fail closed."""


class ExistingObject(Exception):
    """A narrow provider response says the create-only key already exists."""


@dataclass(frozen=True, init=False)
class VerifiedJob:
    """Stable job identity created only after the trusted ingress checks input."""

    job_id: str
    correlation_id: str
    input_sha256: str

    def __init__(self, *_: Any, **__: Any) -> None:
        raise TypeError("use verify_job after authenticating the queue delivery and checking input bytes")

    @property
    def report_key(self) -> str:
        # Fixed internal namespace. User/model text can never choose a key.
        return f"reports/v1/{self.job_id}/{self.input_sha256}.json"


def verify_job(
    *, job_id: str, correlation_id: str, expected_input_sha256: str, input_bytes: bytes
) -> VerifiedJob:
    """Bind a validated immutable job envelope to the exact input bytes.

    Queue authentication and authorization are upstream responsibilities. This
    function verifies only the supplied digest and safe identifier syntax.
    """

    if not isinstance(job_id, str) or not _SAFE_ID.fullmatch(job_id):
        raise ContractError("invalid job_id")
    if not isinstance(correlation_id, str) or not _SAFE_ID.fullmatch(correlation_id):
        raise ContractError("invalid correlation_id")
    if not isinstance(expected_input_sha256, str) or not _SHA256.fullmatch(expected_input_sha256):
        raise ContractError("invalid expected_input_sha256")
    if not isinstance(input_bytes, bytes):
        raise ContractError("input_bytes must be bytes")
    actual = hashlib.sha256(input_bytes).hexdigest()
    if actual != expected_input_sha256:
        raise ContractError("input digest does not match verified job envelope")
    verified = object.__new__(VerifiedJob)
    object.__setattr__(verified, "job_id", job_id)
    object.__setattr__(verified, "correlation_id", correlation_id)
    object.__setattr__(verified, "input_sha256", actual)
    return verified


def _bounded_text(value: Any, field: str, *, max_length: int = _MAX_TEXT) -> str:
    if not isinstance(value, str) or not value.strip() or len(value) > max_length:
        raise ContractError(f"{field} must be a non-empty string of at most {max_length} characters")
    if any(ord(char) < 32 and char not in "\t\n\r" for char in value):
        raise ContractError(f"{field} contains a control character")
    return value.strip()


def normalize_model_output(output: str | bytes) -> dict[str, Any]:
    """Parse strict model JSON, reject oversized/unknown fields, return safe data."""

    if isinstance(output, str):
        try:
            encoded = output.encode("utf-8")
        except UnicodeEncodeError as exc:
            raise ContractError("model output is not valid UTF-8") from exc
    elif isinstance(output, bytes):
        encoded = output
    else:
        raise ContractError("model output must be UTF-8 text or bytes")
    if not encoded or len(encoded) > _MAX_MODEL_BYTES:
        raise ContractError("model output is empty or exceeds the size limit")

    def reject_duplicate_keys(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
        result: dict[str, Any] = {}
        for key, value in pairs:
            if key in result:
                raise ContractError("model output contains duplicate JSON keys")
            result[key] = value
        return result

    def reject_non_json_constant(value: str) -> None:
        raise ContractError(f"model output contains non-JSON constant {value}")

    try:
        parsed = json.loads(
            encoded.decode("utf-8"),
            object_pairs_hook=reject_duplicate_keys,
            parse_constant=reject_non_json_constant,
        )
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ContractError("model output is not valid JSON") from exc
    if not isinstance(parsed, dict) or set(parsed) != {"summary", "findings"}:
        raise ContractError("model output must contain exactly summary and findings")
    summary = _bounded_text(parsed["summary"], "summary")
    findings = parsed["findings"]
    if not isinstance(findings, list) or len(findings) > _MAX_FINDINGS:
        raise ContractError("findings must be an array of at most 100 items")
    normalized_findings: list[dict[str, str]] = []
    for index, finding in enumerate(findings):
        if not isinstance(finding, dict) or set(finding) != {"item_id", "reason"}:
            raise ContractError(f"findings[{index}] must contain exactly item_id and reason")
        item_id = _bounded_text(finding["item_id"], f"findings[{index}].item_id", max_length=128)
        reason = _bounded_text(finding["reason"], f"findings[{index}].reason")
        normalized_findings.append({"item_id": item_id, "reason": reason})
    return {"summary": summary, "findings": normalized_findings}


def build_report(job: VerifiedJob, model_output: str | bytes) -> bytes:
    """Create a deterministic, schema-bound report without logging its contents."""

    normalized = normalize_model_output(model_output)
    report = {
        "schema_version": 1,
        "job_id": job.job_id,
        "correlation_id": job.correlation_id,
        "input_sha256": job.input_sha256,
        "result": normalized,
    }
    body = json.dumps(report, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
    if len(body) > _MAX_REPORT_BYTES:
        raise ContractError("serialized report exceeds the size limit")
    return body


class WriteOnceStore(Protocol):
    def put_once(self, key: str, body: bytes) -> None:
        """Create the key or raise ExistingObject / a fail-closed StoreError."""


def publish_report(
    *, job: VerifiedJob, model_output: str | bytes, store: WriteOnceStore, acknowledge: Callable[[], None]
) -> str:
    """Write once and ack only after durable create or a safe logical replay.

    A provider timeout, denied write, unrecognized response, or conditional
    conflict never reaches ``acknowledge``. On a duplicate key, the verified
    job identity and exclusive immutable namespace make ack safe without a read.
    """

    body = build_report(job, model_output)  # Validate before any external call.
    try:
        store.put_once(job.report_key, body)
    except ExistingObject:
        # This only denotes replay because callers supply a digest-verified job
        # and storage is operated under the exclusive/immutable namespace policy.
        disposition = "replayed"
    else:
        disposition = "created"
    acknowledge()
    return disposition


def _error_status_and_code(error: BaseException) -> tuple[int | None, str | None]:
    """Extract only stable, common SDK/HTTP error fields; no SDK import required."""

    response = getattr(error, "response", None)
    if isinstance(response, Mapping):
        metadata = response.get("ResponseMetadata", {})
        error_data = response.get("Error", {})
        if isinstance(metadata, Mapping) and isinstance(error_data, Mapping):
            status = metadata.get("HTTPStatusCode")
            code = error_data.get("Code")
            try:
                return (int(status) if status is not None else None, str(code) if code is not None else None)
            except (TypeError, ValueError):
                return None, None
    status = getattr(error, "status_code", None)
    code = getattr(error, "error_code", None) or getattr(error, "code", None)
    try:
        return (int(status) if status is not None else None, str(code) if code is not None else None)
    except (TypeError, ValueError):
        return None, None


def _classify_provider_error(error: BaseException, *, azure: bool = False) -> StoreError:
    status, code = _error_status_and_code(error)
    if status == 403:
        return AccessDenied("write denied by provider")
    if azure:
        if (status, code) in {(412, "ConditionNotMet"), (409, "BlobAlreadyExists")}:
            return _ExistingSentinel()
    else:
        if (status, code) == (412, "PreconditionFailed"):
            return _ExistingSentinel()
        if (status, code) == (409, "ConditionalRequestConflict"):
            return RetryableConflict("S3 conditional write conflict; retry the job")
    if status is None and code is None:
        # Socket timeout/reset can occur after the service committed the write.
        # The queue must redeliver; a later conditional create resolves it.
        return AmbiguousStoreOutcome("provider outcome is unknown; retry without acknowledging")
    return UnexpectedStoreResponse("provider returned an unrecognized write response")


class _ExistingSentinel(StoreError):
    """Internal marker converted to ExistingObject at the adapter boundary."""


class S3WriteOnce:
    """Injected boto-shaped adapter: exactly one conditional PutObject call."""

    def __init__(self, client: Any, bucket: str):
        if not bucket:
            raise ContractError("bucket is required")
        self._client = client
        self._bucket = bucket

    def put_once(self, key: str, body: bytes) -> None:
        try:
            result = self._client.put_object(
                Bucket=self._bucket,
                Key=key,
                Body=body,
                ContentType="application/json",
                IfNoneMatch="*",
            )
        except Exception as exc:
            classified = _classify_provider_error(exc)
            if isinstance(classified, _ExistingSentinel):
                raise ExistingObject from exc
            raise classified from exc
        metadata = result.get("ResponseMetadata", {}) if isinstance(result, Mapping) else None
        status = metadata.get("HTTPStatusCode") if isinstance(metadata, Mapping) else None
        if not isinstance(result, Mapping) or status != 200:
            raise AmbiguousStoreOutcome("S3 write returned an unrecognized success response")


class AzurePutBlobTransport(Protocol):
    def put_blob(self, *, container: str, blob_name: str, body: bytes, headers: Mapping[str, str]) -> Any:
        """Issue one Azure Put Blob request. Implementations must not read first."""


class AzureBlobWriteOnce:
    """Injected REST transport: one create-only Put Blob, never reads/overwrites."""

    def __init__(self, transport: AzurePutBlobTransport, container: str):
        if not container:
            raise ContractError("container is required")
        self._transport = transport
        self._container = container

    def put_once(self, key: str, body: bytes) -> None:
        try:
            response = self._transport.put_blob(
                container=self._container,
                blob_name=key,
                body=body,
                headers={
                    "If-None-Match": "*",
                    "x-ms-blob-type": "BlockBlob",
                    "Content-Type": "application/json",
                },
            )
        except Exception as exc:
            classified = _classify_provider_error(exc, azure=True)
            if isinstance(classified, _ExistingSentinel):
                raise ExistingObject from exc
            raise classified from exc
        status = getattr(response, "status_code", None)
        if status != 201:
            raise AmbiguousStoreOutcome("Azure Put Blob returned an unrecognized success response")
