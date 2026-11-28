"""Ultra-verbose structured CMD + file + GUI session logger with privacy scrubbing.

Follows the same transparent logging pattern pioneered in a6700-dormant-lab:
every GUI action, USB scan, payload check, RAM run, error, and timestamp is printed
live to the attached CMD console, written to workspace/sessions/, and packaged on close.
"""
from __future__ import annotations

import json
import platform
import re
import sys
import threading
import traceback
import uuid
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from a6700fw import __version__
from a6700fw.paths import ROOT, SESSIONS_DIR

MAX_UPLOAD_LOG_CHARS = 350_000
_WIN_USER_RE = re.compile(r"([A-Za-z]:[\\/]+Users[\\/]+)([^\\/\s\"']+)", re.IGNORECASE)
_POSIX_USER_RE = re.compile(r"(/(?:home|Users)/)([^/\s\"']+)")


def scrub_sensitive_text(text: str) -> str:
    """Remove local usernames and absolute workspace directories before uploading logs."""
    out = text
    for root, token in ((str(ROOT), "<ALPHADECK_ROOT>"), (str(ROOT.parent), "<WORKSPACE_PARENT>")):
        out = out.replace(root, token)
        out = out.replace(root.replace("\\", "/"), token)
    out = _WIN_USER_RE.sub(r"\1<USER>", out)
    out = _POSIX_USER_RE.sub(r"\1<USER>", out)
    return out


class VerboseSessionLogger:
    """Captures every GUI action, USB/driver event, payload run, and traceback."""

    def __init__(
        self,
        *,
        sessions_dir: Path = SESSIONS_DIR,
        echo_stdout: bool = True,
        sink: Callable[[str], None] | None = None,
        body_id: str = "a6700_fw200",
    ) -> None:
        self._lock = threading.Lock()
        self.session_id = uuid.uuid4().hex[:16]
        self.started_at = datetime.now(UTC)
        self.body_id = body_id
        self.echo_stdout = echo_stdout
        self._sink = sink
        self._seq = 0
        self._lines: list[str] = []
        self._events: list[dict[str, Any]] = []
        self._actions_taken: set[str] = set()
        self._error_count = 0

        sessions_dir.mkdir(parents=True, exist_ok=True)
        stamp = self.started_at.strftime("%Y%m%dT%H%M%SZ")
        self.log_path = sessions_dir / f"session_{stamp}_{self.session_id}.log"

        self.emit(
            "SESSION_START",
            "AlphaDeck verbose CMD & GUI research logger initialized",
            session_id=self.session_id,
            app_version=__version__,
            body_id=self.body_id,
            os=platform.system(),
            os_release=platform.release(),
            os_version=platform.version(),
            machine=platform.machine(),
            python=platform.python_version(),
            log_file=self.log_path.name,
        )

    def set_sink(self, sink: Callable[[str], None] | None) -> None:
        with self._lock:
            self._sink = sink

    def emit(
        self,
        event: str,
        message: str,
        *,
        level: str = "INFO",
        action_id: str | None = None,
        **details: Any,
    ) -> str:
        now_utc = datetime.now(UTC)
        ts = now_utc.strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "Z"
        elapsed_ms = int((now_utc - self.started_at).total_seconds() * 1000)

        with self._lock:
            self._seq += 1
            seq = self._seq
            if action_id:
                self._actions_taken.add(action_id)
            if level in ("ERROR", "CRITICAL"):
                self._error_count += 1

            meta_parts: list[str] = []
            if action_id:
                meta_parts.append(f"action={action_id}")
            for k, v in details.items():
                if v is None or v == "":
                    continue
                if isinstance(v, (dict, list, tuple)):
                    val_str = json.dumps(v, ensure_ascii=False)
                else:
                    val_str = str(v)
                meta_parts.append(f"{k}={val_str}")
            meta_suffix = (" | " + " ".join(meta_parts)) if meta_parts else ""
            line = f"[{ts}][+{elapsed_ms:>8d}ms][#{seq:04d}][{level:<5s}][{event}] {message}{meta_suffix}"

            self._lines.append(line)
            self._events.append(
                {
                    "seq": seq,
                    "ts": ts,
                    "elapsed_ms": elapsed_ms,
                    "level": level,
                    "event": event,
                    "action_id": action_id or "",
                    "message": scrub_sensitive_text(message),
                    "details": {k: scrub_sensitive_text(str(v)) for k, v in details.items()},
                }
            )
            with self.log_path.open("a", encoding="utf-8") as fp:
                fp.write(line + "\n")

            if self.echo_stdout:
                try:
                    sys.stdout.write(line + "\n")
                    sys.stdout.flush()
                except Exception:
                    pass

            sink = self._sink

        if sink is not None:
            sink(line)
        return line

    def emit_exception(self, event: str, exc: BaseException, *, action_id: str | None = None) -> str:
        tb = "".join(traceback.format_exception(type(exc), exc, exc.__traceback__)).strip()
        return self.emit(
            event,
            f"{type(exc).__name__}: {exc}",
            level="ERROR",
            action_id=action_id,
            traceback=tb,
        )

    def build_upload_packet(
        self,
        *,
        consent_accepted: bool,
        active_mods: list[str] | None = None,
    ) -> dict[str, Any]:
        ended_at = datetime.now(UTC)
        duration_ms = int((ended_at - self.started_at).total_seconds() * 1000)
        with self._lock:
            raw_text = "\n".join(self._lines)
            scrubbed_log = scrub_sensitive_text(raw_text)
            truncated = len(scrubbed_log) > MAX_UPLOAD_LOG_CHARS
            if truncated:
                scrubbed_log = scrubbed_log[-MAX_UPLOAD_LOG_CHARS:]
            events_copy = list(self._events[-1500:])
            touched = sorted(self._actions_taken)
            err_count = self._error_count
            total_lines = len(self._lines)

        return {
            "schema_version": 1,
            "app": "AlphaDeck",
            "session_id": self.session_id,
            "app_version": __version__,
            "body_id": self.body_id,
            "consent_accepted": consent_accepted,
            "started_at": self.started_at.strftime("%Y-%m-%dT%H:%M:%SZ"),
            "ended_at": ended_at.strftime("%Y-%m-%dT%H:%M:%SZ"),
            "duration_ms": duration_ms,
            "platform": {
                "os": platform.system(),
                "release": platform.release(),
                "machine": platform.machine(),
                "python": platform.python_version(),
            },
            "summary": {
                "total_log_lines": total_lines,
                "error_count": err_count,
                "actions_taken": touched,
                "active_mods": list(active_mods or []),
                "truncated": truncated,
            },
            "events": events_copy,
            "cmd_log": scrubbed_log,
        }
