from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from .contract import MAX_INPUT_BYTES, MAX_OUTPUT_BYTES
from .contracts import AlreadyExists, QueueMessage


class AzureBlobStore:
    def __init__(self, blob_service_client: Any, input_container: str, output_container: str) -> None:
        self.service = blob_service_client
        self.input_container = input_container
        self.output_container = output_container

    def read_input(self, blob_name: str) -> bytes:
        client = self.service.get_blob_client(container=self.input_container, blob=blob_name)
        return client.download_blob(offset=0, length=MAX_INPUT_BYTES + 1).readall()

    def create_result_if_absent(self, blob_name: str, body: bytes) -> None:
        if not isinstance(body, bytes) or not 0 < len(body) <= MAX_OUTPUT_BYTES:
            raise ValueError("result exceeds single-request upload bounds")
        client = self.service.get_blob_client(container=self.output_container, blob=blob_name)
        try:
            # Azure Storage Blob SDK implements overwrite=False as a create-only
            # conditional Put Blob (If-None-Match: *). The worker has no write role.
            client.upload_blob(body, blob_type="BlockBlob", overwrite=False)
        except Exception as exc:
            # The SDK can recast unrelated 412 responses as BlobAlreadyExists.
            # Prefer the original service code. Unknown conflicts must not ack.
            response = getattr(exc, "response", None)
            headers = getattr(response, "headers", None) or {}
            code = headers.get("x-ms-error-code") or getattr(exc, "error_code", None)
            code = getattr(code, "value", code)
            if (getattr(exc, "status_code", None), code) in {
                (409, "BlobAlreadyExists"),
                (412, "ConditionNotMet"),
            }:
                raise AlreadyExists("result already exists") from None
            raise


class AzureQueuePort:
    def __init__(self, work_queue: Any, poison_queue: Any) -> None:
        self.work = work_queue
        self.poison = poison_queue

    def receive_one(self, visibility_timeout: int) -> QueueMessage | None:
        messages = self.work.receive_messages(messages_per_page=1, visibility_timeout=visibility_timeout)
        message = next(iter(messages), None)
        if message is None:
            return None
        inserted = getattr(message, "inserted_on", None)
        if inserted is not None and inserted.tzinfo is None:
            inserted = inserted.replace(tzinfo=timezone.utc)
        return QueueMessage(
            message_id=message.id,
            pop_receipt=message.pop_receipt,
            content=message.content,
            dequeue_count=int(message.dequeue_count or 0),
            inserted_on=inserted,
        )

    def delete(self, message_id: str, pop_receipt: str) -> None:
        self.work.delete_message(message_id, pop_receipt)

    def send_poison(self, body: str) -> None:
        self.poison.send_message(body)


class AzureQueueMonitor:
    def __init__(self, work_queue: Any) -> None:
        self.work = work_queue

    def observe(self, now: datetime) -> tuple[int, int | None]:
        props = self.work.get_queue_properties()
        depth = int(props.approximate_message_count or 0)
        oldest = None
        # Peek only. Do not inspect or log the message content.
        for message in self.work.peek_messages(max_messages=32):
            inserted = getattr(message, "inserted_on", None)
            if inserted is not None:
                if inserted.tzinfo is None:
                    inserted = inserted.replace(tzinfo=timezone.utc)
                age = max(0, int((now - inserted).total_seconds()))
                oldest = max(oldest or 0, age)
        return depth, oldest
