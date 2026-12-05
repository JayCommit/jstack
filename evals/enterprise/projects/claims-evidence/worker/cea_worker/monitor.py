from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Any


def run_monitor(queue_monitor: Any, pending_tracker: Any, now: datetime | None = None) -> tuple[int, int | None]:
    stamp = now or datetime.now(timezone.utc)
    try:
        depth = queue_monitor.depth()
        pending_count, oldest = pending_tracker.observe(stamp)
        # A nonempty queue with no durable markers is an incomplete proof, not healthy.
        if depth > 0 and pending_count == 0:
            raise RuntimeError("untracked_queue_work")
    except Exception:
        print('{"event":"pending_evidence_unknown"}', flush=True)
        raise
    print(json.dumps({"event": "queue_observed", "queue_depth": depth,
                      "oldest_age_seconds": oldest, "pending_count": pending_count}, separators=(",", ":")), flush=True)
    if oldest is not None and oldest > 300:
        print(json.dumps({"event": "message_age_over_300", "queue_age_seconds": oldest}, separators=(",", ":")), flush=True)
    return depth, oldest
