"""Headless runner for the automatic onboarding steps (offline check, download, USB scan)."""
import json
import subprocess
from datetime import UTC, datetime

from a6700fw.actions import download_tool, offline_check, scan_camera
from a6700fw.paths import SNAPSHOTS, ensure_workspace
from a6700fw.registry import recommended_flasher
from a6700fw.releases import find_exe


def run_onboarding(actor: str, *, launch: bool = False) -> dict:
    ensure_workspace()
    flasher = recommended_flasher()
    offline = offline_check(actor)
    download = download_tool(flasher.repo, actor)
    usb = scan_camera(actor)
    launched = False
    exe = find_exe(flasher)
    if launch and exe:
        subprocess.Popen([str(exe)], cwd=str(exe.parent))  # noqa: S603
        launched = True
    report = {
        "timestamp_utc": datetime.now(UTC).isoformat(),
        "actor": actor,
        "steps": {
            "offline_check": {"ok": offline["ok"], "fw": offline["decrypt_probe"]["udtrfirm_version"]},
            "download": {"ok": download["exe"] is not None, "tag": download["tag"], "exe": download["exe"]},
            "camera_usb": {"ok": usb["sony_visible"], "devices": usb["devices"]},
            "launched_tool": launched,
        },
    }
    (SNAPSHOTS / "workflow_onboarding.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    return report