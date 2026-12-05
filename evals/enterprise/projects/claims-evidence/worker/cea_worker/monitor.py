from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Any


def run_monitor(queue_monitor: Any, now: datetime | None = None) -> tuple[int, int | None]:
    depth, oldest = queue_monitor.observe(now or datetime.now(timezone.utc))
    print(json.dumps({"event": "queue_observed", "queue_depth": depth,
                      "oldest_age_seconds": oldest}, separators=(",", ":")), flush=True)
    if oldest is not None and oldest > 300:
        print(json.dumps({"event": "message_age_over_300", "queue_age_seconds": oldest}, separators=(",", ":")), flush=True)
    return depth, oldest
