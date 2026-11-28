"""Minimal GitHub REST client. Set GITHUB_TOKEN to raise the limit from 60 to 5000 calls/hour."""
import json
import os
import urllib.error
import urllib.request
from collections.abc import Callable
from datetime import datetime
from pathlib import Path


class RateLimited(RuntimeError):
    pass


def _headers() -> dict[str, str]:
    headers = {"User-Agent": "a6700fw", "Accept": "application/vnd.github+json"}
    token = os.environ.get("GITHUB_TOKEN")
    if token:
        headers["Authorization"] = f"Bearer {token}"
    return headers


def fetch_json(url: str) -> dict | list | None:
    """Return parsed JSON, None for 404, raise RateLimited when GitHub refuses."""
    req = urllib.request.Request(url, headers=_headers())
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        if exc.code == 404:
            return None
        if exc.code in (403, 429) and exc.headers.get("X-RateLimit-Remaining") == "0":
            reset = int(exc.headers.get("X-RateLimit-Reset", "0"))
            when = datetime.fromtimestamp(reset).strftime("%H:%M") if reset else "later"
            raise RateLimited(
                f"GitHub rate limit reached; resets at {when}. Set GITHUB_TOKEN to avoid this."
            ) from exc
        raise


def has_token() -> bool:
    return bool(os.environ.get("GITHUB_TOKEN"))


def _download_headers() -> dict[str, str]:
    headers = {"User-Agent": "a6700fw"}
    token = os.environ.get("GITHUB_TOKEN")
    if token:
        headers["Authorization"] = f"Bearer {token}"
    return headers


def download_file(url: str, dest: Path, *, report: Callable[[str], None] | None = None, timeout: int = 600) -> int:
    """Stream a URL to dest. Replaces dest only after the full file is written."""
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_suffix(dest.suffix + ".part")
    req = urllib.request.Request(url, headers=_download_headers())
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp, tmp.open("wb") as out:
            total = int(resp.headers.get("Content-Length") or 0)
            read = 0
            last_pct = -10
            while block := resp.read(1024 * 256):
                out.write(block)
                read += len(block)
                pct = int(read * 100 / total) if total else 0
                if report and total and pct >= last_pct + 25:
                    report(f"{dest.name} {pct}%")
                    last_pct = pct
    except Exception:
        tmp.unlink(missing_ok=True)
        raise
    tmp.replace(dest)
    return dest.stat().st_size