"""Local JSONL event-store adapter for development and demonstrations."""

import json
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

EVENTS_FILE = Path(__file__).with_name("events.jsonl")


def save_event(event: dict[str, Any]) -> dict[str, Any]:
    """Append a structured event and return the persisted record."""
    record = {
        **event,
        "event_id": str(uuid.uuid4()),
        "call_id": event.get("call_id") or str(uuid.uuid4()),
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }
    with EVENTS_FILE.open("a", encoding="utf-8") as stream:
        stream.write(json.dumps(record, ensure_ascii=False) + "\n")
    return record
