"""Writes one JSON line per security event, so a SIEM can read the file."""
import json
import threading
from datetime import datetime, timezone
from pathlib import Path

LOG = Path(__file__).resolve().parent.parent / "logs" / "bank.jsonl"
_lock = threading.Lock()


def log(event, session, defences, **details):
    row = {"nb": {
        "app": "northgate-bank",
        "time": datetime.now(timezone.utc).isoformat(timespec="milliseconds"),
        "event": event,
        "session": session,
        "defences": "on" if defences else "off",
        **{k: str(v) for k, v in details.items()},
    }}
    with _lock:
        LOG.parent.mkdir(exist_ok=True)
        with LOG.open("a", encoding="utf-8") as f:
            f.write(json.dumps(row, ensure_ascii=True) + "\n")
    return row["nb"]
