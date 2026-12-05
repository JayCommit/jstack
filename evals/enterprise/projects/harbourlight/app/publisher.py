"""Reference publisher. Accepts only the closed synthetic-metrics schema."""
from __future__ import annotations

import hashlib
import json
import os
import sys
import time
from typing import Any

from worker import ValidationError, parse_pointer, strict_json_loads, validate_manifest


def publish_manifest(
    raw: bytes,
    submission_id: str,
    bucket_name: str,
    queue_url: str,
    s3: Any,
    sqs: Any,
    sleep=time.sleep,
    conflict_attempts: int = 3,
) -> dict[str, str]:
    shots = validate_manifest(raw, submission_id)
    if not shots:
        raise ValidationError("empty manifest")
    digest = hashlib.sha256(raw).hexdigest()
    key = f"incoming/{submission_id}/{digest}.json"
    # Validate the pointer locally before either cloud call.
    pointer = {"submission_id": submission_id, "bucket": bucket_name, "key": key, "sha256": digest}
    parse_pointer(json.dumps(pointer), bucket_name)

    uploaded_or_existing = False
    for attempt in range(conflict_attempts):
        try:
            s3.put_object(
                Bucket=bucket_name,
                Key=key,
                Body=raw,
                ContentType="application/json",
                IfNoneMatch="*",
            )
            uploaded_or_existing = True
            break
        except Exception as exc:
            code = None
            response = getattr(exc, "response", None)
            if isinstance(response, dict):
                code = response.get("Error", {}).get("Code")
                if not code:
                    code = str(response.get("ResponseMetadata", {}).get("HTTPStatusCode", ""))
            if str(code) in {"412", "PreconditionFailed"}:
                # Deterministic same-job object already exists. Never read it here.
                uploaded_or_existing = True
                break
            if str(code) in {"409", "ConditionalRequestConflict"} and attempt + 1 < conflict_attempts:
                sleep(0.05 * (2 ** attempt))
                continue
            # On timeout/other unknown result, do not enqueue. Re-running this
            # client with the same immutable ID/content repairs the object-first flow.
            raise
    if not uploaded_or_existing:
        raise RuntimeError("input conditional-write conflict retries exhausted")

    # Body is pointer-only; an SQS timeout may be ambiguous. Caller retry safely
    # reuses the same submission ID/digest and may send a duplicate pointer.
    sqs.send_message(
        QueueUrl=queue_url,
        MessageBody=json.dumps(pointer, separators=(",", ":"), sort_keys=True),
    )
    return {"submission_id": submission_id, "key": key, "sha256": digest}


def main() -> int:
    import boto3
    from botocore.config import Config

    if len(sys.argv) != 3:
        print("usage: python publisher.py MANIFEST.json SUBMISSION_ID", file=sys.stderr)
        return 2
    manifest_path, submission_id = sys.argv[1:]
    with open(manifest_path, "rb") as f:
        raw = f.read(256 * 1024 + 1)
    if len(raw) > 256 * 1024:
        raise ValidationError("input exceeds 256 KiB")
    region = os.environ.get("AWS_REGION", "eu-west-2")
    bucket = os.environ["BUCKET_NAME"]
    queue_url = os.environ["QUEUE_URL"]
    config = Config(connect_timeout=5, read_timeout=30, retries={"mode": "standard", "total_max_attempts": 2})
    result = publish_manifest(
        raw,
        submission_id,
        bucket,
        queue_url,
        boto3.client("s3", region_name=region, config=config),
        boto3.client("sqs", region_name=region, config=config),
    )
    print(json.dumps({"event": "synthetic_pointer_sent", **result}, separators=(",", ":")))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
