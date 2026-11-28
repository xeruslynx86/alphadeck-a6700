"""Detect Sony USB devices (Windows SetupAPI + PnP fallback) including active driver status."""
from __future__ import annotations

import json
import re
import subprocess
from dataclasses import dataclass

from a6700fw.usb_driver import list_sony_driver_states

SONY_VID = "054C"
KNOWN_PIDS = {
    "0E76": "ILCE-6700 Mass Storage (MSC)",
    "0E0E": "ILME-FX30 / Sony Mass Storage (MSC)",
    "047D": "Sony Mass Storage (MSC)",
    "0336": "Sony Service Mode (a6700 post-handshake)",
    "0D68": "Sony Service Mode (FX30)",
    "096F": "Sony Service/Auth Mode (FX30)",
    "0E72": "ILCE-6700 (alternate)",
    "0E78": "ILCE-6700 PC Remote",
}


@dataclass(frozen=True)
class UsbDevice:
    vid: str
    pid: str
    label: str
    instance_id: str
    service: str = ""


def list_sony_usb() -> list[UsbDevice]:
    """List currently present Sony USB devices with active Windows kernel driver service."""
    driver_snapshot = list_sony_driver_states()
    svc_by_pid = {
        f"{d['pid']:04X}": ",".join(d["services"])
        for d in driver_snapshot.get("devices", [])
        if d.get("present")
    }
    script = (
        "Get-PnpDevice -PresentOnly -ErrorAction SilentlyContinue | "
        "Where-Object { $_.InstanceId -match 'VID_054C' } | "
        "Select-Object FriendlyName, InstanceId | ConvertTo-Json -Compress"
    )
    try:
        proc = subprocess.run(
            ["powershell", "-NoProfile", "-Command", script],
            capture_output=True,
            text=True,
            timeout=30,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired):
        proc = None
    raw = (proc.stdout or "").strip() if proc else ""
    out: list[UsbDevice] = []
    seen_pids: set[str] = set()
    if raw:
        try:
            payload = json.loads(raw)
        except json.JSONDecodeError:
            payload = []
        rows = payload if isinstance(payload, list) else [payload]
        for row in rows:
            iid = str(row.get("InstanceId", ""))
            m = re.search(r"VID_([0-9A-F]{4}).*PID_([0-9A-F]{4})", iid, re.I)
            if not m:
                continue
            vid, pid = m.group(1).upper(), m.group(2).upper()
            if "&MI_" in iid.upper() and pid in seen_pids:
                continue
            seen_pids.add(pid)
            label = KNOWN_PIDS.get(pid, str(row.get("FriendlyName", "Sony device")))
            out.append(UsbDevice(vid=vid, pid=pid, label=label, instance_id=iid, service=svc_by_pid.get(pid, "")))
    if not out:
        for d in driver_snapshot.get("devices", []):
            if d.get("present"):
                pid = f"{d['pid']:04X}"
                out.append(
                    UsbDevice(
                        vid=SONY_VID,
                        pid=pid,
                        label=KNOWN_PIDS.get(pid, d["name"]),
                        instance_id=f"USB\\VID_054C&PID_{pid}",
                        service=",".join(d["services"]),
                    )
                )
    return out


def camera_preflight_status() -> dict:
    devices = list_sony_usb()
    drivers = list_sony_driver_states()
    msc = any(d.pid.upper() in {"0E76", "0E0E", "047D"} for d in devices)
    service = any(d.pid.upper() in {"0336", "0D68", "096F", "02A9"} for d in devices)
    return {
        "devices": [
            {
                "vid": d.vid,
                "pid": d.pid,
                "label": d.label,
                "instance_id": d.instance_id,
                "service": d.service,
            }
            for d in devices
        ],
        "sony_visible": bool(devices),
        "likely_msc_mode": msc,
        "likely_service_mode": service,
        "ready_for_demo": bool(devices) and (msc or service),
        "driver_ready": bool(drivers.get("ready_for_ram_mods")),
        "service_staged": bool(drivers.get("service_staged_winusb") or drivers.get("service_staged_libusb0")),
        "drivers": drivers,
    }
