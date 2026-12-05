from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Protocol


@dataclass(frozen=True)
class QueueMessage:
    message_id: str
    pop_receipt: str
    content: str
    dequeue_count: int
    inserted_on: datetime | None


@dataclass(frozen=True)
class Source:
    source_id: str
    text: str


@dataclass(frozen=True)
class WorkItem:
    request_id: str
    correlation_id: str
    input_blob: str
    source_sha256: str
    created_at: datetime


@dataclass(frozen=True)
class Draft:
    text: str
    citations: tuple[dict[str, str], ...]


class AlreadyExists(Exception):
    """Create-only write conflict. The caller must not read the existing object."""


class TemporaryModelError(Exception):
    """A bounded-retry model failure, such as throttling or transient transport."""


class PermanentModelError(Exception):
    """A non-retryable model/configuration failure."""


class BlobStore(Protocol):
    def read_input(self, blob_name: str) -> bytes: ...
    def create_result_if_absent(self, blob_name: str, body: bytes) -> None: ...


class QueuePort(Protocol):
    def receive_one(self, visibility_timeout: int) -> QueueMessage | None: ...
    def delete(self, message_id: str, pop_receipt: str) -> None: ...
    def send_poison(self, body: str) -> None: ...


class ModelPort(Protocol):
    def create_draft(self, sources: tuple[Source, ...]) -> Draft: ...


class Clock(Protocol):
    def now(self) -> datetime: ...
    def sleep(self, seconds: float) -> None: ...
