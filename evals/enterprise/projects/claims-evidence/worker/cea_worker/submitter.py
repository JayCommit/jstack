from __future__ import annotations

import hashlib
import json
import uuid
from datetime import datetime, timezone
from typing import Protocol

from .contract import MAX_INPUT_BYTES, parse_source_bundle
from .contracts import AlreadyExists


class SubmissionConflict(Exception):
    """The request ID is not safely reusable for the supplied payload."""


class InputWriter(Protocol):
    def create_input_if_absent(self, blob_name: str, body: bytes) -> None: ...


class WorkSender(Protocol):
    def send_work(self, body: str) -> None: ...


def prepare_submission(
    *, request_id: str, correlation_id: str, payload: bytes,
    input_writer: InputWriter, work_sender: WorkSender, pending_tracker,
    previously_committed_sha256: str | None = None,
    now: datetime | None = None,
) -> str:
    """Implement the portal contract; prior digest comes from its durable request ledger.

    The caller must persist (request_id, digest) before reporting acceptance. If a first
    blob write succeeded but queue send failed, retry only with the same durable digest.
    The submitter identity itself cannot read or overwrite an existing input blob.
    """
    try:
        parsed_id = str(uuid.UUID(request_id))
    except (ValueError, AttributeError):
        raise SubmissionConflict("request_id must be UUIDv4") from None
    if uuid.UUID(parsed_id).version != 4 or parsed_id.lower() != request_id.lower():
        raise SubmissionConflict("request_id must be UUIDv4")
    if not isinstance(correlation_id, str) or not 1 <= len(correlation_id) <= 128:
        raise SubmissionConflict("correlation_id is invalid")
    if not isinstance(payload, bytes) or not payload or len(payload) > MAX_INPUT_BYTES:
        raise SubmissionConflict("payload size is invalid")
    parse_source_bundle(payload)
    digest = hashlib.sha256(payload).hexdigest()
    if previously_committed_sha256 is not None and previously_committed_sha256 != digest:
        raise SubmissionConflict("request ID was previously committed with different content")
    blob_name = f"requests/{parsed_id}/input.json"
    if previously_committed_sha256 is None:
        try:
            input_writer.create_input_if_absent(blob_name, payload)
        except AlreadyExists:
            # Do not read or overwrite the existing blob. A same-ID retry needs the
            # portal's own durable digest record to prove this is the same request.
            raise SubmissionConflict("request ID already exists without matching portal proof") from None
    stamped = (now or datetime.now(timezone.utc)).astimezone(timezone.utc).isoformat()
    message = {
        "input_blob": blob_name,
        "request_id": parsed_id,
        "source_sha256": digest,
        "correlation_id": correlation_id,
        "created_at": stamped,
    }
    # A marker must exist before an enqueue can become invisible to Queue peek.
    # Failed sends leave a marker: alert and reconcile; never silently discard it.
    pending_tracker.begin(parsed_id, now or datetime.now(timezone.utc))
    # Acceptance is not acknowledged until this add succeeds.
    work_sender.send_work(json.dumps(message, separators=(",", ":")))
    return digest
