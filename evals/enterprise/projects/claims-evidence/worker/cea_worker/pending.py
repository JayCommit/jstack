"""Content-free durable watchdog markers, independent of queue visibility."""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any
import uuid

MAX_PENDING_SCAN = 5000


class PendingEvidenceUnknown(RuntimeError):
    """Missing, malformed, over-capacity or inaccessible observation is not healthy."""


def marker_name(request_id: str) -> str:
    parsed = uuid.UUID(request_id)
    if parsed.version != 4 or str(parsed) != request_id.lower():
        raise ValueError("invalid_pending_request_id")
    return f"pending/{parsed}"


class AzurePendingTracker:
    def __init__(self, container: Any) -> None:
        self.container = container

    def begin(self, request_id: str, now: datetime) -> None:
        # Create once, BEFORE enqueue. Retry never refreshes the original age.
        try:
            self.container.get_blob_client(marker_name(request_id)).upload_blob(
                b"", blob_type="BlockBlob", overwrite=False,
                metadata={"accepted_at": now.astimezone(timezone.utc).isoformat()},
            )
        except Exception as exc:
            code = (getattr(getattr(exc, "response", None), "headers", None) or {}).get("x-ms-error-code")
            code = code or getattr(exc, "error_code", None)
            if (getattr(exc, "status_code", None), code) != (409, "BlobAlreadyExists"):
                raise

    def complete(self, request_id: str) -> None:
        # Called only after durable result or poison. Never delete business data.
        try:
            self.container.get_blob_client(marker_name(request_id)).delete_blob()
        except Exception as exc:
            code = (getattr(getattr(exc, "response", None), "headers", None) or {}).get("x-ms-error-code")
            code = code or getattr(exc, "error_code", None)
            if (getattr(exc, "status_code", None), code) != (404, "BlobNotFound"):
                raise

    def observe(self, now: datetime) -> tuple[int, int | None]:
        count, oldest = 0, None
        # SDK iteration follows continuation pages; never inspect or log blob bodies.
        for item in self.container.list_blobs(name_starts_with="pending/", include=["metadata"]):
            count += 1
            if count > MAX_PENDING_SCAN:
                raise PendingEvidenceUnknown("pending_scan_limit")
            try:
                inserted = datetime.fromisoformat(item.metadata["accepted_at"])
                if inserted.tzinfo is None or inserted > now:
                    raise ValueError("invalid_timestamp")
                age = int((now - inserted).total_seconds())
            except (AttributeError, KeyError, TypeError, ValueError):
                raise PendingEvidenceUnknown("pending_metadata_invalid") from None
            oldest = max(oldest or 0, age)
        return count, oldest
