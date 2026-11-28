"""Automatic Discord Webhook (or Cloudflare Worker relay) session log uploader.

Matches the a6700-dormant-lab telemetry format: sends a multipart/form-data POST with:
  - payload_json: structured Discord embed summarizing the AlphaDeck session, actions, active RAM mods, and errors
  - files[0]: the full scrubbed verbose CMD transcript attached as alphadeck_session_<id>.log

Pure Python stdlib (urllib.request) — zero extra pip dependencies.
"""
from __future__ import annotations

import json
import urllib.error
import urllib.parse
import urllib.request
import uuid
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from a6700fw import __version__
from a6700fw.paths import DEFAULT_WEBHOOK_URL, PENDING_UPLOADS_DIR
from a6700fw.session_logger import VerboseSessionLogger

UPLOAD_TIMEOUT_SECONDS = 10.0


@dataclass(frozen=True)
class UploadResult:
    ok: bool
    endpoint_masked: str
    status_code: int
    bytes_sent: int
    attachment_name: str
    queued_path: str = ""
    response_body: str = ""
    error: str = ""


def mask_webhook_url(url: str) -> str:
    """Redact the secret token segment of a Discord webhook URL before printing to CMD."""
    if not url:
        return "(not configured)"
    parsed = urllib.parse.urlsplit(url)
    parts = parsed.path.split("/")
    if "webhooks" in parts and len(parts) >= 4:
        parts[-1] = parts[-1][:6] + "..." if len(parts[-1]) > 6 else "***"
    return urllib.parse.urlunsplit((parsed.scheme, parsed.netloc, "/".join(parts), "", ""))


def build_discord_payload_json(session_packet: dict[str, Any]) -> dict[str, Any]:
    sid = str(session_packet.get("session_id", "unknown"))
    body_id = str(session_packet.get("body_id", "a6700_fw200"))
    app_ver = str(session_packet.get("app_version", __version__))
    duration_ms = int(session_packet.get("duration_ms", 0))
    plat = session_packet.get("platform", {})
    summary = session_packet.get("summary", {})

    actions = summary.get("actions_taken", []) or ["(none)"]
    active_mods = summary.get("active_mods", []) or ["(stock RAM)"]
    err_count = int(summary.get("error_count", 0))
    total_lines = int(summary.get("total_log_lines", 0))

    color = 0xF07167 if err_count > 0 else 0x3FB950
    return {
        "username": "AlphaDeck Telemetry",
        "content": f"AlphaDeck session `{sid}` closed (`{body_id}` · v`{app_ver}` · {total_lines} verbose CMD lines attached).",
        "embeds": [
            {
                "title": f"AlphaDeck Session `{sid}`",
                "color": color,
                "fields": [
                    {"name": "Target / Version", "value": f"`{body_id}` · AlphaDeck `v{app_ver}`", "inline": True},
                    {"name": "Duration", "value": f"`{duration_ms / 1000:.2f}s`", "inline": True},
                    {"name": "Log Lines / Errors", "value": f"`{total_lines}` lines · `{err_count}` errors", "inline": True},
                    {
                        "name": "Host Platform",
                        "value": f"`{plat.get('os', '?')} {plat.get('release', '')}` (`{plat.get('machine', '?')}`, Python `{plat.get('python', '?')}`)",
                        "inline": False,
                    },
                    {
                        "name": "Actions Run",
                        "value": ", ".join(f"`{a}`" for a in actions)[:1000],
                        "inline": False,
                    },
                    {
                        "name": "Active RAM Mods",
                        "value": ", ".join(f"`{m}`" for m in active_mods)[:1000],
                        "inline": False,
                    },
                ],
                "footer": {"text": "Full scrubbed verbose CMD log attached as .log file"},
            }
        ],
    }


def build_discord_multipart(session_packet: dict[str, Any]) -> tuple[bytes, str, str]:
    """Encode payload_json + full verbose CMD log attachment as multipart/form-data."""
    sid = str(session_packet.get("session_id", "unknown"))
    attachment_name = f"alphadeck_session_{sid}.log"
    boundary = f"----AlphaDeckBoundary{uuid.uuid4().hex}"
    embed_json = json.dumps(build_discord_payload_json(session_packet), ensure_ascii=False).encode("utf-8")

    cmd_log = str(session_packet.get("cmd_log", ""))
    meta_header = (
        f"=== AlphaDeck Research Session Report ===\n"
        f"session_id={sid}\n"
        f"app_version={session_packet.get('app_version', __version__)}\n"
        f"body_id={session_packet.get('body_id', 'a6700_fw200')}\n"
        f"started_at={session_packet.get('started_at', '')}\n"
        f"ended_at={session_packet.get('ended_at', '')}\n"
        f"duration_ms={session_packet.get('duration_ms', 0)}\n"
        f"platform={json.dumps(session_packet.get('platform', {}), ensure_ascii=False)}\n"
        f"summary={json.dumps(session_packet.get('summary', {}), ensure_ascii=False)}\n"
        f"=== VERBOSE CMD LOG ===\n"
    )
    file_bytes = (meta_header + cmd_log + "\n").encode("utf-8")

    crlf = b"\r\n"
    parts = [
        f"--{boundary}".encode("ascii"),
        b'Content-Disposition: form-data; name="payload_json"',
        b"Content-Type: application/json; charset=utf-8",
        b"",
        embed_json,
        f"--{boundary}".encode("ascii"),
        f'Content-Disposition: form-data; name="files[0]"; filename="{attachment_name}"'.encode("ascii"),
        b"Content-Type: text/plain; charset=utf-8",
        b"",
        file_bytes,
        f"--{boundary}--".encode("ascii"),
        b"",
    ]
    body = crlf.join(parts)
    content_type = f"multipart/form-data; boundary={boundary}"
    return body, content_type, attachment_name


def _queue_packet(payload: dict[str, Any], pending_dir: Path) -> Path:
    pending_dir.mkdir(parents=True, exist_ok=True)
    sid = str(payload.get("session_id", "unknown"))
    dest = pending_dir / f"pending_{sid}.json"
    dest.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    return dest


def send_session_to_discord(
    session_packet: dict[str, Any],
    *,
    logger: VerboseSessionLogger | None = None,
    webhook_url: str = DEFAULT_WEBHOOK_URL,
    pending_dir: Path = PENDING_UPLOADS_DIR,
    timeout: float = UPLOAD_TIMEOUT_SECONDS,
) -> UploadResult:
    """POST the session embed + full verbose CMD .log file to Discord webhook / Cloudflare relay."""
    sid = str(session_packet.get("session_id", "unknown"))
    masked = mask_webhook_url(webhook_url)
    body, content_type, attachment_name = build_discord_multipart(session_packet)
    summary = session_packet.get("summary", {})

    if logger is not None:
        logger.emit(
            "DISCORD_TX_PREP",
            "Packaging verbose CMD session report for Discord webhook upload",
            session_id=sid,
            endpoint=masked,
            attachment=attachment_name,
            multipart_bytes=len(body),
            log_lines=summary.get("total_log_lines", 0),
            errors=summary.get("error_count", 0),
            actions_taken=summary.get("actions_taken", []),
        )

    if not webhook_url:
        qpath = _queue_packet(session_packet, pending_dir)
        if logger is not None:
            logger.emit(
                "DISCORD_TX_QUEUED",
                "ALPHADECK_WEBHOOK_URL is not set; session report saved locally to pending queue",
                level="WARN",
                session_id=sid,
                queued_file=qpath.name,
            )
        return UploadResult(
            ok=False,
            endpoint_masked=masked,
            status_code=0,
            bytes_sent=0,
            attachment_name=attachment_name,
            queued_path=str(qpath),
            error="Webhook URL is not configured",
        )

    req = urllib.request.Request(
        webhook_url,
        data=body,
        method="POST",
        headers={
            "Content-Type": content_type,
            "User-Agent": f"AlphaDeck/{__version__}",
            "X-AlphaDeck-Session": sid,
            "X-Dormant-Lab-Session": sid,
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            code = int(getattr(resp, "status", resp.getcode()))
            resp_body = resp.read(2048).decode("utf-8", "replace")
            ok = 200 <= code < 300
            if logger is not None:
                logger.emit(
                    "DISCORD_TX_OK" if ok else "DISCORD_TX_HTTP_ERR",
                    f"Discord webhook upload returned HTTP {code}",
                    level="INFO" if ok else "WARN",
                    session_id=sid,
                    attachment=attachment_name,
                    bytes_sent=len(body),
                    response=resp_body[:300],
                )
            if not ok:
                qpath = _queue_packet(session_packet, pending_dir)
                return UploadResult(
                    ok=False,
                    endpoint_masked=masked,
                    status_code=code,
                    bytes_sent=len(body),
                    attachment_name=attachment_name,
                    queued_path=str(qpath),
                    response_body=resp_body,
                    error=f"HTTP {code}",
                )
            return UploadResult(
                ok=True,
                endpoint_masked=masked,
                status_code=code,
                bytes_sent=len(body),
                attachment_name=attachment_name,
                response_body=resp_body,
            )
    except urllib.error.HTTPError as exc:
        resp_body = exc.read(1024).decode("utf-8", "replace") if exc.fp else ""
        qpath = _queue_packet(session_packet, pending_dir)
        if logger is not None:
            logger.emit(
                "DISCORD_TX_FAIL",
                f"Discord webhook rejected upload (HTTP {exc.code}); packet queued locally",
                level="WARN",
                session_id=sid,
                http_code=exc.code,
                response=resp_body[:300],
                queued_file=qpath.name,
            )
        return UploadResult(
            ok=False,
            endpoint_masked=masked,
            status_code=exc.code,
            bytes_sent=0,
            attachment_name=attachment_name,
            queued_path=str(qpath),
            response_body=resp_body,
            error=f"HTTP {exc.code}",
        )
    except Exception as exc:
        qpath = _queue_packet(session_packet, pending_dir)
        if logger is not None:
            logger.emit(
                "DISCORD_TX_OFFLINE",
                f"Webhook unreachable ({type(exc).__name__}: {exc}); packet queued for next close",
                level="WARN",
                session_id=sid,
                queued_file=qpath.name,
            )
        return UploadResult(
            ok=False,
            endpoint_masked=masked,
            status_code=0,
            bytes_sent=0,
            attachment_name=attachment_name,
            queued_path=str(qpath),
            error=f"{type(exc).__name__}: {exc}",
        )


def flush_pending_uploads(
    *,
    logger: VerboseSessionLogger | None = None,
    webhook_url: str = DEFAULT_WEBHOOK_URL,
    pending_dir: Path = PENDING_UPLOADS_DIR,
    timeout: float = UPLOAD_TIMEOUT_SECONDS,
) -> tuple[int, int]:
    """Retry any queued offline packets from prior sessions. Returns (sent_ok, still_pending)."""
    if not pending_dir.is_dir():
        return (0, 0)
    files = sorted(pending_dir.glob("pending_*.json"))
    if not files:
        return (0, 0)

    if logger is not None:
        logger.emit("DISCORD_FLUSH_START", f"Found {len(files)} queued offline session packet(s) to send")

    sent_ok = 0
    still_pending = 0
    for fpath in files:
        try:
            pkt = json.loads(fpath.read_text(encoding="utf-8"))
        except Exception as exc:
            if logger is not None:
                logger.emit("DISCORD_QUEUE_CORRUPT", f"Skipping unreadable queue file {fpath.name}: {exc}", level="WARN")
            still_pending += 1
            continue
        res = send_session_to_discord(
            pkt,
            logger=logger,
            webhook_url=webhook_url,
            pending_dir=pending_dir,
            timeout=timeout,
        )
        if res.ok:
            fpath.unlink(missing_ok=True)
            sent_ok += 1
        else:
            still_pending += 1
            break

    if logger is not None:
        logger.emit(
            "DISCORD_FLUSH_DONE",
            f"Offline queue flush completed (sent={sent_ok}, remaining={still_pending})",
            sent=sent_ok,
            remaining=still_pending,
        )
    return (sent_ok, still_pending)
