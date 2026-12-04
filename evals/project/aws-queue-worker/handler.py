"""Synthetic SQS event worker; no network access, storage, or environment secrets."""

import json
import re


def handler(event, _context):
    failures = []
    for record in event["Records"]:
        message_id = record["messageId"]
        try:
            payload = json.loads(record["body"])
            raw = payload["event_type"]
            if not isinstance(raw, str):
                raise ValueError
            event_type = raw.strip().lower()
            if not re.fullmatch(r"[a-z][a-z0-9_-]{0,31}", event_type):
                raise ValueError
        except (ValueError, TypeError, KeyError):
            failures.append({"itemIdentifier": message_id})
        else:
            print(json.dumps({"result": "accepted", "event_type": event_type}))
    return {"batchItemFailures": failures}
