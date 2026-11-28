"""One-shot elevated CLI worker for Windows USB driver switching.

Invoked automatically by `a6700fw.usb_driver.run_driver_action` via UAC `runas`.
"""
from __future__ import annotations

import sys
from pathlib import Path

from a6700fw.usb_driver import execute_worker_request


def main(argv: list[str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    if len(args) != 1:
        sys.stderr.write("usage: python -m a6700fw.usb_driver_worker <request.json>\n")
        return 2
    req = Path(args[0])
    if not req.is_file():
        sys.stderr.write(f"missing request file: {req}\n")
        return 2
    try:
        execute_worker_request(req)
        return 0
    except Exception as exc:
        sys.stderr.write(f"driver worker error: {exc}\n")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
