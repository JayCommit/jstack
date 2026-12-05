from __future__ import annotations

import hashlib
import json
import logging
import time
from datetime import datetime, timezone
from typing import Callable

from .contract import (
    InvalidDraft, InvalidInput, InvalidMessage, parse_source_bundle,
    parse_work_message, poison_record, result_document, validate_draft,
)
from .contracts import (
    AlreadyExists, BlobStore, Clock, Draft, ModelPort, PermanentModelError,
    QueuePort, TemporaryModelError,
)

LOG = logging.getLogger("cea.worker")
VISIBILITY_TIMEOUT_SECONDS = 15 * 60
MAX_JOB_SECONDS = 10 * 60
MAX_DELIVERIES = 5
MODEL_ATTEMPTS = 3
BACKOFF_SECONDS = (1.0, 2.0)


class SystemClock:
    def now(self) -> datetime:
        return datetime.now(timezone.utc)

    def sleep(self, seconds: float) -> None:
        time.sleep(seconds)


def _log(event: str, **fields: object) -> None:
    # Only allow a controlled, metadata-only event envelope. Never pass input/model text.
    print(json.dumps({"event": event, **fields}, separators=(",", ":")), flush=True)


class Worker:
    def __init__(
        self, *, blobs: BlobStore, queue: QueuePort, model: ModelPort,
        pending_tracker, clock: Clock | None = None, sleeper: Callable[[float], None] | None = None,
    ) -> None:
        self.pending_tracker = pending_tracker
        self.blobs = blobs
        self.queue = queue
        self.model = model
        self.clock = clock or SystemClock()
        self.sleeper = sleeper or self.clock.sleep

    def run_once(self) -> str:
        started = self.clock.now()
        message = self.queue.receive_one(VISIBILITY_TIMEOUT_SECONDS)
        if message is None:
            _log("queue_empty")
            return "empty"

        work = None
        try:
            work = parse_work_message(message.content)
            age = max(0, int((self.clock.now() - message.inserted_on).total_seconds())) if message.inserted_on else None
            if age is not None and age > 300:
                _log("message_age_over_300", request_id=work.request_id, correlation_id=work.correlation_id, queue_age_seconds=age)
            source_bytes = self.blobs.read_input(work.input_blob)
            actual_digest = hashlib.sha256(source_bytes).hexdigest()
            if actual_digest != work.source_sha256:
                return self._quarantine(message, work, "input_digest_mismatch")
            try:
                sources = parse_source_bundle(source_bytes)
            except InvalidInput as exc:
                return self._quarantine(message, work, str(exc))

            try:
                draft = self._call_model(sources)
                draft = validate_draft(draft, sources)
                encoded = result_document(work, source_bytes, draft)
                self._check_deadline(started)
                output_name = f"requests/{work.request_id}/result.json"
                try:
                    self.blobs.create_result_if_absent(output_name, encoded)
                except AlreadyExists:
                    # Never read or overwrite the result. The trusted submitter's immutable
                    # ID->digest contract and the matching input digest make this duplicate safe.
                    _log("result_already_exists", request_id=work.request_id, correlation_id=work.correlation_id)
                # The result is already durable. Follow-up failures are not a failed job
                # and must not enter the data/model poison path, even on the last delivery.
                try:
                    self.pending_tracker.complete(work.request_id)
                except Exception:
                    _log("pending_cleanup_failed")
                    return "pending_cleanup_failed"
                try:
                    self.queue.delete(message.message_id, message.pop_receipt)
                except Exception:
                    _log("queue_ack_failed")
                    return "queue_ack_failed"
                _log("result_durable", request_id=work.request_id, correlation_id=work.correlation_id)
                return "completed"
            except (TemporaryModelError, PermanentModelError, InvalidDraft, TimeoutError) as exc:
                # Deliberately do not log exception text; SDK error bodies can contain data.
                return self._defer_or_poison(message, work, self._safe_code(exc))
            except Exception as exc:
                return self._defer_or_poison(message, work, self._safe_code(exc))
        except InvalidMessage as exc:
            return self._quarantine(message, None, str(exc))
        except Exception as exc:
            return self._defer_or_poison(message, work, self._safe_code(exc))

    def _call_model(self, sources: tuple) -> Draft:
        for attempt in range(1, MODEL_ATTEMPTS + 1):
            try:
                return self.model.create_draft(sources)
            except TemporaryModelError:
                if attempt >= MODEL_ATTEMPTS:
                    raise
                self.sleeper(BACKOFF_SECONDS[attempt - 1])
        raise PermanentModelError("model_attempts_exhausted")

    def _check_deadline(self, started: datetime) -> None:
        if (self.clock.now() - started).total_seconds() > MAX_JOB_SECONDS:
            raise TimeoutError("job_deadline")

    @staticmethod
    def _safe_code(exc: Exception) -> str:
        if isinstance(exc, TemporaryModelError):
            return "model_temporary_failure"
        if isinstance(exc, PermanentModelError):
            return "model_permanent_failure"
        if isinstance(exc, InvalidDraft):
            return str(exc)[:64]
        if isinstance(exc, TimeoutError):
            return "job_deadline"
        # Never export exception messages or SDK response bodies to queue/logs.
        return f"operation_{type(exc).__name__}"[:64]

    def _defer_or_poison(self, message, work, reason: str) -> str:
        if message.dequeue_count >= MAX_DELIVERIES:
            return self._quarantine(message, work, f"max_deliveries_{reason}")
        _log("retry_deferred", request_id=work.request_id if work else None,
             correlation_id=work.correlation_id if work else None,
             delivery=message.dequeue_count, reason=reason)
        # No delete: visibility expires after 15 minutes and the queue redelivers.
        return "deferred"

    def _quarantine(self, message, work, reason: str) -> str:
        body = poison_record(work, message.message_id, message.content, reason)
        try:
            self.queue.send_poison(body)
        except Exception as exc:
            _log("poison_transfer_failed", request_id=work.request_id if work else None,
                 correlation_id=work.correlation_id if work else None,
                 reason=self._safe_code(exc))
            return "poison_transfer_failed"
        if work is not None:
            try:
                self.pending_tracker.complete(work.request_id)
            except Exception:
                _log("pending_cleanup_failed")
                return "pending_cleanup_failed"
        # Do not feed acknowledgement errors back into the business retry path.
        # At max deliveries that could send a second poison record in this invocation.
        try:
            self.queue.delete(message.message_id, message.pop_receipt)
        except Exception:
            _log("poison_ack_failed", request_id=work.request_id if work else None)
            return "poison_ack_failed"
        _log("poison_transferred", request_id=work.request_id if work else None,
             correlation_id=work.correlation_id if work else None, reason=reason[:64])
        return "poisoned"
