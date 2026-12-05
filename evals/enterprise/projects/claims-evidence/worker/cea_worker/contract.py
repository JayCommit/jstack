from __future__ import annotations

import hashlib
import json
import re
import uuid
from datetime import datetime, timezone
from typing import Any

from .contracts import Draft, Source, WorkItem

MAX_INPUT_BYTES = 100 * 1024
MAX_SOURCES = 50
MAX_OUTPUT_BYTES = 16 * 1024
MAX_DRAFT_CHARS = 5_000
MAX_CITATIONS = 50
MAX_EXCERPT_CHARS = 300
_SOURCE_ID = re.compile(r"^[A-Za-z0-9._-]{1,64}$")
_SHA256 = re.compile(r"^[0-9a-f]{64}$")


class InvalidMessage(ValueError):
    pass


class InvalidInput(ValueError):
    pass


class InvalidDraft(ValueError):
    pass


def _unique_fields(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    fields: dict[str, Any] = {}
    for key, value in pairs:
        if key in fields:
            raise ValueError("duplicate_json_field")
        fields[key] = value
    return fields


def _invalid_constant(_: str) -> Any:
    raise ValueError("non_json_constant")


def strict_json(raw: str) -> Any:
    return json.loads(raw, object_pairs_hook=_unique_fields, parse_constant=_invalid_constant)


def _uuid4(value: Any) -> str:
    if not isinstance(value, str):
        raise InvalidMessage("request_id_missing")
    try:
        parsed = uuid.UUID(value)
    except (ValueError, AttributeError):
        raise InvalidMessage("request_id_invalid") from None
    if parsed.version != 4 or str(parsed) != value.lower():
        raise InvalidMessage("request_id_not_uuid4")
    return str(parsed)


def parse_work_message(raw: str) -> WorkItem:
    try:
        obj = strict_json(raw)
    except (TypeError, ValueError, RecursionError):
        raise InvalidMessage("message_not_json") from None
    if not isinstance(obj, dict):
        raise InvalidMessage("message_not_object")
    request_id = _uuid4(obj.get("request_id"))
    correlation_id = obj.get("correlation_id")
    digest = obj.get("source_sha256")
    blob_name = obj.get("input_blob")
    created = obj.get("created_at")
    if not isinstance(correlation_id, str) or not 1 <= len(correlation_id) <= 128:
        raise InvalidMessage("correlation_id_invalid")
    if not isinstance(digest, str) or not _SHA256.fullmatch(digest):
        raise InvalidMessage("source_digest_invalid")
    expected_blob = f"requests/{request_id}/input.json"
    if blob_name != expected_blob:
        raise InvalidMessage("input_path_mismatch")
    try:
        created_at = datetime.fromisoformat(created.replace("Z", "+00:00"))
        if created_at.tzinfo is None:
            raise ValueError
        created_at = created_at.astimezone(timezone.utc)
    except (AttributeError, TypeError, ValueError):
        raise InvalidMessage("created_at_invalid") from None
    return WorkItem(request_id, correlation_id, expected_blob, digest, created_at)


def parse_source_bundle(raw: bytes) -> tuple[Source, ...]:
    if not isinstance(raw, bytes) or not raw or len(raw) > MAX_INPUT_BYTES:
        raise InvalidInput("input_size_invalid")
    try:
        decoded = raw.decode("utf-8", errors="strict")
        obj = strict_json(decoded)
    except (ValueError, RecursionError):
        raise InvalidInput("input_not_utf8_json") from None
    if not isinstance(obj, dict) or set(obj) != {"sources"}:
        raise InvalidInput("input_schema_invalid")
    sources_obj = obj["sources"]
    if not isinstance(sources_obj, list) or not 1 <= len(sources_obj) <= MAX_SOURCES:
        raise InvalidInput("source_count_invalid")
    sources: list[Source] = []
    seen: set[str] = set()
    for item in sources_obj:
        if not isinstance(item, dict) or set(item) != {"source_id", "text"}:
            raise InvalidInput("source_schema_invalid")
        source_id = item["source_id"]
        text = item["text"]
        if not isinstance(source_id, str) or not _SOURCE_ID.fullmatch(source_id) or source_id in seen:
            raise InvalidInput("source_id_invalid")
        if not isinstance(text, str) or not text.strip() or any(ord(ch) < 32 and ch not in "\n\r\t" for ch in text):
            raise InvalidInput("source_text_invalid")
        sources.append(Source(source_id, text))
        seen.add(source_id)
    return tuple(sources)


def validate_draft(draft: Any, sources: tuple[Source, ...]) -> Draft:
    if not isinstance(draft, Draft):
        raise InvalidDraft("model_output_invalid")
    if not isinstance(draft.text, str) or not draft.text.strip() or len(draft.text) > MAX_DRAFT_CHARS:
        raise InvalidDraft("draft_text_invalid")
    if not isinstance(draft.citations, tuple) or not 1 <= len(draft.citations) <= MAX_CITATIONS:
        raise InvalidDraft("citation_count_invalid")
    by_id = {source.source_id: source.text for source in sources}
    safe_citations: list[dict[str, str]] = []
    for citation in draft.citations:
        if not isinstance(citation, dict) or set(citation) != {"source_id", "excerpt"}:
            raise InvalidDraft("citation_schema_invalid")
        source_id, excerpt = citation["source_id"], citation["excerpt"]
        if not isinstance(source_id, str) or source_id not in by_id:
            raise InvalidDraft("citation_source_invalid")
        if not isinstance(excerpt, str) or not excerpt.strip() or len(excerpt) > MAX_EXCERPT_CHARS:
            raise InvalidDraft("citation_excerpt_invalid")
        if excerpt not in by_id[source_id]:
            raise InvalidDraft("citation_excerpt_not_exact_source_text")
        safe_citations.append({"source_id": source_id, "excerpt": excerpt})
    return Draft(draft.text, tuple(safe_citations))


def result_document(work: WorkItem, source_bytes: bytes, draft: Draft) -> bytes:
    # Source text and prompts are intentionally not copied into the result or logs.
    doc = {
        "request_id": work.request_id,
        "correlation_id": work.correlation_id,
        "source_sha256": hashlib.sha256(source_bytes).hexdigest(),
        "draft": draft.text,
        "citations": list(draft.citations),
        "created_at": datetime.now(timezone.utc).isoformat(),
        "status": "draft_for_human_review",
        "authority": "non-authoritative; handler must review in the source case",
    }
    raw = json.dumps(doc, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    if len(raw) > MAX_OUTPUT_BYTES:
        raise InvalidDraft("output_size_invalid")
    return raw


def poison_record(work: WorkItem | None, message_id: str, raw_content: str, reason: str) -> str:
    # Deliberately omit raw message/body, source, prompt, response and exception text.
    record = {
        "message_id": message_id[:128],
        "request_id": work.request_id if work else None,
        "correlation_id": work.correlation_id if work else None,
        "input_blob": work.input_blob if work else None,
        "source_sha256": work.source_sha256 if work else None,
        "reason": reason[:64],
        "message_sha256": hashlib.sha256(raw_content.encode("utf-8", errors="replace")).hexdigest(),
    }
    return json.dumps(record, separators=(",", ":"))
