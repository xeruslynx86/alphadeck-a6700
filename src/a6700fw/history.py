"""Append-only activity log (workspace/history.jsonl) shared by CLI, GUI and agent runs."""
import getpass
import json
from datetime import UTC, datetime

from a6700fw.paths import HISTORY_LOG, ensure_workspace


def default_actor(interface: str) -> str:
    return f"{getpass.getuser()} ({interface})"


def log_event(actor: str, action: str, *, ok: bool = True, detail: str = "", command: str = "") -> dict:
    ensure_workspace()
    event = {
        "utc": datetime.now(UTC).isoformat(timespec="seconds"),
        "actor": actor,
        "action": action,
        "ok": ok,
        "detail": detail,
        "command": command,
    }
    with HISTORY_LOG.open("a", encoding="utf-8") as f:
        f.write(json.dumps(event, ensure_ascii=False) + "\n")
    return event


def read_events(limit: int | None = None) -> list[dict]:
    if not HISTORY_LOG.is_file():
        return []
    events = [json.loads(line) for line in HISTORY_LOG.read_text(encoding="utf-8").splitlines() if line.strip()]
    events.reverse()
    return events[:limit] if limit else events