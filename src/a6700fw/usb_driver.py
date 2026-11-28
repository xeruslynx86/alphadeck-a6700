"""Built-in Windows USB driver & permission manager (zero external Zadig required).

Inspects fixed Sony VID 0x054C camera identities via Windows SetupAPI and performs
driver switching (WinUSB, libusb-win32, libusbK, Service 0336 pre-staging, or
Restore Stock USBSTOR) through a one-shot UAC-elevated worker using the bundled,
SHA-256-pinned libwdi `wdi-simple.exe` helper.
"""
from __future__ import annotations

import ctypes
import hashlib
import json
import os
import subprocess
import sys
import time
import uuid
from collections.abc import Callable
from ctypes import wintypes
from dataclasses import dataclass
from pathlib import Path

from a6700fw.paths import BUNDLED_WDI, DRIVER_SESSIONS, ensure_workspace

Report = Callable[[str], None]

SONY_VID = 0x054C
A6700_MSC_PID = 0x0E76
SONY_MSC_ALT_PID = 0x047D
FX30_MSC_PID = 0x0E0E
SERVICE_PID = 0x0336

MSC_PIDS: tuple[int, ...] = (A6700_MSC_PID, SONY_MSC_ALT_PID, FX30_MSC_PID)
SUPPORTED_PIDS: frozenset[int] = frozenset((*MSC_PIDS, SERVICE_PID))

PID_NAMES: dict[int, str] = {
    A6700_MSC_PID: "Sony ILCE-6700 (MSC)",
    SONY_MSC_ALT_PID: "Sony Camera (MSC)",
    FX30_MSC_PID: "Sony ILME-FX30 (MSC)",
    SERVICE_PID: "Sony Camera (Service Mode)",
}

DRIVER_TYPE_MAP: dict[str, int] = {
    "winusb": 0,
    "libusb-win32": 1,
    "libusbk": 2,
}
DRIVER_SERVICE_MARKERS: dict[str, str] = {
    "winusb": "AddService = WinUSB",
    "libusb-win32": "AddService = libusb0",
    "libusbk": "AddService = libusbK",
}
LIBUSB_READY_SERVICES: frozenset[str] = frozenset({"winusb", "libusb0", "libusbk"})

BUNDLED_WDI_SHA256 = "27b6d9847d874674b7c412af124acf64b0b1efa397e3bbea8eab9950a6a08ee0"

DIGCF_PRESENT = 0x02
DIGCF_ALLCLASSES = 0x04
SPDRP_SERVICE = 0x04
SEE_MASK_NOCLOSEPROCESS = 0x40
CREATE_NO_WINDOW = 0x08000000


class DriverError(RuntimeError):
    """Raised when USB driver inspection or switching cannot be safely completed."""


class _GUID(ctypes.Structure):
    _fields_ = [
        ("Data1", wintypes.DWORD),
        ("Data2", wintypes.WORD),
        ("Data3", wintypes.WORD),
        ("Data4", ctypes.c_ubyte * 8),
    ]


class _SP_DEVINFO_DATA(ctypes.Structure):
    _fields_ = [
        ("cbSize", wintypes.DWORD),
        ("ClassGuid", _GUID),
        ("DevInst", wintypes.DWORD),
        ("Reserved", ctypes.c_void_p),
    ]


class _SHELLEXECUTEINFOW(ctypes.Structure):
    _fields_ = [
        ("cbSize", wintypes.DWORD),
        ("fMask", ctypes.c_ulong),
        ("hwnd", wintypes.HWND),
        ("lpVerb", wintypes.LPCWSTR),
        ("lpFile", wintypes.LPCWSTR),
        ("lpParameters", wintypes.LPCWSTR),
        ("lpDirectory", wintypes.LPCWSTR),
        ("nShow", ctypes.c_int),
        ("hInstApp", wintypes.HINSTANCE),
        ("lpIDList", ctypes.c_void_p),
        ("lpClass", wintypes.LPCWSTR),
        ("hkeyClass", wintypes.HKEY),
        ("dwHotKey", wintypes.DWORD),
        ("hIcon", wintypes.HANDLE),
        ("hProcess", wintypes.HANDLE),
    ]


@dataclass(frozen=True)
class DriverDeviceState:
    pid: int
    pid_hex: str
    name: str
    present: bool
    registered: bool
    services: tuple[str, ...]
    libusb_ready: bool
    stock_usbstor: bool


def is_admin() -> bool:
    if sys.platform != "win32":
        return False
    try:
        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except Exception:
        return False


def verify_wdi_binary(path: Path = BUNDLED_WDI) -> Path:
    """Verify bundled wdi-simple.exe exists and matches its pinned SHA-256."""
    if not path.is_file():
        raise DriverError(f"Bundled libwdi helper missing: {path}")
    got = hashlib.sha256(path.read_bytes()).hexdigest()
    if got != BUNDLED_WDI_SHA256:
        raise DriverError(
            f"Bundled wdi-simple.exe SHA-256 mismatch (got {got[:16]}..., expected {BUNDLED_WDI_SHA256[:16]}...)"
        )
    return path


def _setupapi():
    api = ctypes.WinDLL("setupapi", use_last_error=True)
    api.SetupDiGetClassDevsW.restype = wintypes.HANDLE
    api.SetupDiGetClassDevsW.argtypes = [wintypes.LPCVOID, wintypes.LPCWSTR, wintypes.HWND, wintypes.DWORD]
    api.SetupDiDestroyDeviceInfoList.argtypes = [wintypes.HANDLE]
    api.SetupDiEnumDeviceInfo.argtypes = [wintypes.HANDLE, wintypes.DWORD, ctypes.POINTER(_SP_DEVINFO_DATA)]
    api.SetupDiGetDeviceInstanceIdW.argtypes = [
        wintypes.HANDLE,
        ctypes.POINTER(_SP_DEVINFO_DATA),
        wintypes.LPWSTR,
        wintypes.DWORD,
        ctypes.POINTER(wintypes.DWORD),
    ]
    api.SetupDiGetDeviceRegistryPropertyW.argtypes = [
        wintypes.HANDLE,
        ctypes.POINTER(_SP_DEVINFO_DATA),
        wintypes.DWORD,
        ctypes.POINTER(wintypes.DWORD),
        ctypes.c_void_p,
        wintypes.DWORD,
        ctypes.POINTER(wintypes.DWORD),
    ]
    return api


def _enum_sony_setupapi(*, include_nonpresent: bool = False) -> list[dict]:
    if sys.platform != "win32":
        return []
    api = _setupapi()
    flags = DIGCF_ALLCLASSES | (0 if include_nonpresent else DIGCF_PRESENT)
    handle = api.SetupDiGetClassDevsW(None, "USB", None, flags)
    if handle in (None, wintypes.HANDLE(-1).value):
        raise DriverError("Unable to query Windows SetupAPI USB device list.")
    rows: list[dict] = []
    try:
        idx = 0
        while True:
            info = _SP_DEVINFO_DATA()
            info.cbSize = ctypes.sizeof(info)
            if not api.SetupDiEnumDeviceInfo(handle, idx, ctypes.byref(info)):
                break
            idx += 1
            buf = ctypes.create_unicode_buffer(512)
            needed = wintypes.DWORD()
            if not api.SetupDiGetDeviceInstanceIdW(handle, ctypes.byref(info), buf, 512, ctypes.byref(needed)):
                continue
            iid = buf.value.upper()
            if "VID_054C&PID_" not in iid or "&MI_" in iid:
                continue
            try:
                pid = int(iid.split("PID_", 1)[1][:4], 16)
            except (ValueError, IndexError):
                continue
            sbuf = ctypes.create_unicode_buffer(256)
            sneed = wintypes.DWORD()
            svc = ""
            if api.SetupDiGetDeviceRegistryPropertyW(
                handle,
                ctypes.byref(info),
                SPDRP_SERVICE,
                None,
                ctypes.cast(sbuf, ctypes.c_void_p),
                ctypes.sizeof(sbuf),
                ctypes.byref(sneed),
            ):
                svc = sbuf.value.strip().lower()
            rows.append({"pid": pid, "service": svc, "instance_id": iid})
    finally:
        api.SetupDiDestroyDeviceInfoList(handle)
    return rows


def driver_state(pid: int) -> DriverDeviceState:
    """Inspect Windows SetupAPI state for one allowlisted Sony PID."""
    registered = [r for r in _enum_sony_setupapi(include_nonpresent=True) if r["pid"] == pid]
    present = [r for r in _enum_sony_setupapi(include_nonpresent=False) if r["pid"] == pid]
    services = tuple(sorted({r["service"] for r in (present or registered) if r["service"]}))
    return DriverDeviceState(
        pid=pid,
        pid_hex=f"0x{pid:04X}",
        name=PID_NAMES.get(pid, f"Sony USB 0x{pid:04X}"),
        present=bool(present),
        registered=bool(registered),
        services=services,
        libusb_ready=any(s in LIBUSB_READY_SERVICES for s in services),
        stock_usbstor=("usbstor" in services) and not any(s in LIBUSB_READY_SERVICES for s in services),
    )


def list_sony_driver_states() -> dict:
    """Return full status snapshot for all allowlisted Sony camera PIDs."""
    states = [driver_state(pid) for pid in (A6700_MSC_PID, SERVICE_PID, FX30_MSC_PID, SONY_MSC_ALT_PID)]
    present_msc = [s for s in states if s.pid in MSC_PIDS and s.present]
    svc_state = next(s for s in states if s.pid == SERVICE_PID)
    staged_winusb = service_staged("winusb")
    staged_libusb0 = service_staged("libusb-win32")
    return {
        "platform": sys.platform,
        "is_admin": is_admin(),
        "wdi_available": BUNDLED_WDI.is_file(),
        "service_staged_winusb": staged_winusb,
        "service_staged_libusb0": staged_libusb0,
        "present_msc_pids": [s.pid_hex for s in present_msc],
        "service_present": svc_state.present,
        "ready_for_ram_mods": bool(present_msc and any(s.libusb_ready for s in present_msc))
        or (svc_state.present and svc_state.libusb_ready),
        "devices": [
            {
                "pid": s.pid,
                "pid_hex": s.pid_hex,
                "name": s.name,
                "present": s.present,
                "registered": s.registered,
                "services": list(s.services),
                "libusb_ready": s.libusb_ready,
                "stock_usbstor": s.stock_usbstor,
            }
            for s in states
        ],
    }


def _windows_inf_dir() -> Path:
    return Path(os.environ.get("SystemRoot", "C:/Windows")) / "INF"


def _read_inf_text(path: Path) -> str:
    raw = path.read_bytes()
    enc = "utf-16" if raw.startswith((b"\xff\xfe", b"\xfe\xff")) else "utf-8"
    return raw.decode(enc, errors="ignore")


def find_custom_sony_infs(pid: int, inf_dir: Path | None = None) -> list[Path]:
    """Find installed oem*.inf packages generated by libwdi for a specific Sony PID."""
    if pid not in SUPPORTED_PIDS:
        raise ValueError(f"PID 0x{pid:04X} is not in the allowlisted Sony camera PID set")
    root = inf_dir if inf_dir is not None else _windows_inf_dir()
    if not root.is_dir():
        return []
    needle_pid = f"VID_054C&PID_{pid:04X}"
    hits: list[Path] = []
    for inf in sorted(root.glob("oem*.inf")):
        try:
            text = _read_inf_text(inf)
        except OSError:
            continue
        if needle_pid in text and any(marker in text for marker in DRIVER_SERVICE_MARKERS.values()):
            hits.append(inf)
    return hits


def service_staged(driver_mode: str = "winusb", inf_dir: Path | None = None) -> bool:
    """Return True if an exact VID_054C&PID_0336 package for driver_mode is already in Windows INF store."""
    if sys.platform != "win32" and inf_dir is None:
        return False
    marker = DRIVER_SERVICE_MARKERS.get(driver_mode)
    if marker is None:
        raise ValueError(f"Unsupported driver_mode: {driver_mode}")
    root = inf_dir if inf_dir is not None else _windows_inf_dir()
    if not root.is_dir():
        return False
    for inf in root.glob("oem*.inf"):
        try:
            text = _read_inf_text(inf)
        except OSError:
            continue
        if "VID_054C&PID_0336" in text and marker in text:
            return True
    return False


def build_wdi_arguments(
    pid: int,
    destination: Path,
    *,
    driver_mode: str = "winusb",
    extract_only: bool = False,
    wdi_exe: Path | None = None,
) -> list[str]:
    """Construct strict allowlisted CLI arguments for wdi-simple.exe."""
    if pid not in SUPPORTED_PIDS:
        raise ValueError(f"Refusing driver operation for non-allowlisted PID 0x{pid:04X}")
    if driver_mode not in DRIVER_TYPE_MAP:
        raise ValueError(f"Unsupported driver_mode {driver_mode!r}; expected one of {sorted(DRIVER_TYPE_MAP)}")
    exe = wdi_exe if wdi_exe is not None else verify_wdi_binary()
    args = [
        str(exe),
        "--vid",
        f"0x{SONY_VID:04X}",
        "--pid",
        f"0x{pid:04X}",
        "--type",
        str(DRIVER_TYPE_MAP[driver_mode]),
        "--name",
        PID_NAMES[pid],
        "--dest",
        str(destination),
        "--log",
        "0",
    ]
    if extract_only:
        args.append("--extract")
    return args


def bind_pid_elevated(
    pid: int,
    destination: Path,
    *,
    driver_mode: str = "winusb",
    progress: Report = lambda _: None,
) -> dict:
    """Bind driver_mode (winusb / libusb-win32 / libusbk) to one allowlisted Sony PID (requires admin)."""
    if not is_admin():
        raise DriverError("Driver binding requires administrator privileges.")
    args = build_wdi_arguments(pid, destination, driver_mode=driver_mode, extract_only=False)
    destination.mkdir(parents=True, exist_ok=True)
    progress(f"Binding {driver_mode} to Sony 0x{pid:04X} ({PID_NAMES[pid]})...")
    try:
        proc = subprocess.run(
            args,
            capture_output=True,
            text=True,
            timeout=240,
            creationflags=CREATE_NO_WINDOW if sys.platform == "win32" else 0,
            check=False,
        )
    except subprocess.TimeoutExpired as exc:
        st = driver_state(pid)
        if st.libusb_ready:
            return {"ok": True, "pid": pid, "driver_mode": driver_mode, "services": list(st.services)}
        raise DriverError(f"wdi-simple.exe timed out binding 0x{pid:04X}") from exc
    if proc.returncode != 0:
        detail = (proc.stderr or proc.stdout or "").strip()[:300]
        raise DriverError(f"wdi-simple.exe failed (exit {proc.returncode}) for 0x{pid:04X}: {detail}")
    for _ in range(30):
        st = driver_state(pid)
        if st.libusb_ready:
            progress(f"Confirmed {st.services} bound on Sony 0x{pid:04X}.")
            return {"ok": True, "pid": pid, "driver_mode": driver_mode, "services": list(st.services)}
        time.sleep(0.25)
    raise DriverError(f"Driver binding for 0x{pid:04X} did not appear in SetupAPI after install.")


def stage_service_pid_elevated(
    destination: Path,
    *,
    driver_mode: str = "winusb",
    progress: Report = lambda _: None,
) -> dict:
    """Extract signed libwdi INF for VID_054C&PID_0336 and pre-register it in Windows Driver Store."""
    if not is_admin():
        raise DriverError("Pre-staging Service Mode driver requires administrator privileges.")
    destination.mkdir(parents=True, exist_ok=True)
    args = build_wdi_arguments(SERVICE_PID, destination, driver_mode=driver_mode, extract_only=True)
    progress(f"Extracting {driver_mode} INF package for Service Mode 0x0336...")
    proc = subprocess.run(
        args,
        capture_output=True,
        text=True,
        timeout=120,
        creationflags=CREATE_NO_WINDOW if sys.platform == "win32" else 0,
        check=False,
    )
    inf = destination / "usb_device.inf"
    if proc.returncode != 0 or not inf.is_file():
        raise DriverError(f"Failed to generate 0x0336 INF package (exit {proc.returncode}).")
    text = _read_inf_text(inf)
    marker = DRIVER_SERVICE_MARKERS[driver_mode]
    if 'VID_054C&PID_0336' not in text or marker not in text:
        raise DriverError("Generated 0x0336 INF identity check failed; refusing pnputil install.")
    progress("Pre-staging 0x0336 package into Windows Driver Store via pnputil...")
    res = subprocess.run(
        ["pnputil.exe", "/add-driver", str(inf), "/install"],
        capture_output=True,
        text=True,
        timeout=60,
        creationflags=CREATE_NO_WINDOW if sys.platform == "win32" else 0,
        check=False,
    )
    if res.returncode != 0 and not service_staged(driver_mode):
        raise DriverError(f"pnputil /add-driver failed (exit {res.returncode}): {(res.stdout + res.stderr)[:240]}")
    return {"ok": True, "pid": SERVICE_PID, "driver_mode": driver_mode, "staged": True}


def restore_stock_drivers_elevated(
    pids: tuple[int, ...] = (A6700_MSC_PID, SERVICE_PID, FX30_MSC_PID, SONY_MSC_ALT_PID),
    *,
    progress: Report = lambda _: None,
) -> dict:
    """Uninstall custom libwdi oem*.inf drivers for allowlisted Sony PIDs so Windows USBSTOR returns."""
    if not is_admin():
        raise DriverError("Restoring stock USB drivers requires administrator privileges.")
    removed: list[str] = []
    seen: set[str] = set()
    for pid in pids:
        if pid not in SUPPORTED_PIDS:
            raise ValueError(f"PID 0x{pid:04X} not allowlisted")
        for inf in find_custom_sony_infs(pid):
            if inf.name in seen:
                continue
            seen.add(inf.name)
            progress(f"Removing custom Sony driver package {inf.name} (PID 0x{pid:04X})...")
            res = subprocess.run(
                ["pnputil.exe", "/delete-driver", inf.name, "/uninstall", "/force"],
                capture_output=True,
                text=True,
                timeout=60,
                creationflags=CREATE_NO_WINDOW if sys.platform == "win32" else 0,
                check=False,
            )
            if res.returncode == 0:
                removed.append(inf.name)
    progress("Triggering Windows PnP device rescan (restores USBSTOR)...")
    subprocess.run(
        ["pnputil.exe", "/scan-devices"],
        capture_output=True,
        text=True,
        timeout=60,
        creationflags=CREATE_NO_WINDOW if sys.platform == "win32" else 0,
        check=False,
    )
    return {"ok": True, "removed_infs": removed}


def _launch_elevated_worker(request_path: Path, working_dir: Path) -> int:
    shell = ctypes.WinDLL("shell32", use_last_error=True)
    info = _SHELLEXECUTEINFOW()
    info.cbSize = ctypes.sizeof(info)
    info.fMask = SEE_MASK_NOCLOSEPROCESS
    info.lpVerb = "runas"
    info.lpFile = sys.executable
    info.lpParameters = subprocess.list2cmdline(["-m", "a6700fw.usb_driver_worker", str(request_path)])
    info.lpDirectory = str(working_dir)
    info.nShow = 0
    if not shell.ShellExecuteExW(ctypes.byref(info)):
        raise DriverError("Windows administrator (UAC) elevation was cancelled. No driver was changed.")
    return int(info.hProcess or 0)


def run_driver_action(
    action: str,
    *,
    driver_mode: str = "winusb",
    target_pids: list[int] | None = None,
    progress: Report = lambda _: None,
    timeout_seconds: float = 300.0,
) -> dict:
    """Execute a driver action cleanly via a one-shot UAC worker (or inline if already admin).

    Supported actions:
      - 'prepare_camera': bind driver_mode to present MSC camera PID + pre-stage Service 0336.
      - 'stage_service': pre-stage Service Mode 0336 driver package only.
      - 'restore_stock': remove custom libwdi Sony INF packages so Windows USBSTOR returns.
    """
    if sys.platform != "win32":
        raise DriverError("Windows driver switching is only applicable on Windows.")
    if action not in ("prepare_camera", "stage_service", "restore_stock"):
        raise ValueError(f"Unsupported driver action: {action}")
    if action != "restore_stock":
        verify_wdi_binary()
        if driver_mode not in DRIVER_TYPE_MAP:
            raise ValueError(f"Unsupported driver_mode: {driver_mode}")
    if target_pids is not None:
        for pid in target_pids:
            if pid not in SUPPORTED_PIDS:
                raise ValueError(f"PID 0x{pid:04X} not allowlisted")

    ensure_workspace()
    session_dir = DRIVER_SESSIONS / uuid.uuid4().hex
    session_dir.mkdir(parents=True, exist_ok=True)
    req_path = session_dir / "request.json"
    status_path = session_dir / "status.json"
    req_payload = {
        "schema": 1,
        "action": action,
        "driver_mode": driver_mode,
        "target_pids": target_pids or [],
        "destination": str(session_dir / "wdi"),
        "status_path": str(status_path),
    }
    req_path.write_text(json.dumps(req_payload, indent=2), encoding="utf-8")

    if is_admin():
        progress("Running driver task with existing administrator privileges...")
        return execute_worker_request(req_path, progress=progress)

    progress("Requesting one-shot Windows Administrator (UAC) approval for USB driver switch...")
    handle = _launch_elevated_worker(req_path, session_dir)
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    deadline = time.monotonic() + timeout_seconds
    last_msg = ""
    try:
        while time.monotonic() < deadline:
            if status_path.is_file():
                try:
                    st = json.loads(status_path.read_text(encoding="utf-8"))
                except (OSError, json.JSONDecodeError):
                    st = {}
                msg = str(st.get("message", ""))
                if msg and msg != last_msg:
                    progress(msg)
                    last_msg = msg
                if st.get("stage") == "done":
                    return st.get("result", {"ok": True})
                if st.get("stage") == "error":
                    raise DriverError(str(st.get("error", "Driver worker failed.")))
            # Check if elevated worker exited
            if handle and kernel.WaitForSingleObject(wintypes.HANDLE(handle), 200) == 0:
                if status_path.is_file():
                    st = json.loads(status_path.read_text(encoding="utf-8"))
                    if st.get("stage") == "done":
                        return st.get("result", {"ok": True})
                    raise DriverError(str(st.get("error", "Driver worker exited without completing.")))
                raise DriverError("Driver worker exited unexpectedly without writing status.")
            time.sleep(0.15)
        raise DriverError("Timed out waiting for Windows USB driver helper.")
    finally:
        if handle:
            kernel.CloseHandle(wintypes.HANDLE(handle))


def _write_worker_status(status_path: Path, **fields) -> None:
    status_path.write_text(json.dumps(fields, ensure_ascii=False), encoding="utf-8")


def execute_worker_request(request_path: Path, progress: Report = lambda _: None) -> dict:
    """Execute a validated worker request JSON (called by usb_driver_worker or inline admin)."""
    req = json.loads(request_path.read_text(encoding="utf-8"))
    if req.get("schema") != 1:
        raise DriverError("Unsupported driver worker request schema.")
    action = str(req.get("action", ""))
    driver_mode = str(req.get("driver_mode", "winusb"))
    destination = Path(str(req["destination"]))
    status_path = Path(str(req["status_path"]))
    requested_pids = [int(p) for p in req.get("target_pids", [])]
    for p in requested_pids:
        if p not in SUPPORTED_PIDS:
            raise DriverError(f"Refused non-allowlisted PID 0x{p:04X}")

    def emit(msg: str) -> None:
        progress(msg)
        _write_worker_status(status_path, stage="working", message=msg)

    try:
        if action == "prepare_camera":
            present_msc = [pid for pid in MSC_PIDS if driver_state(pid).present]
            targets = requested_pids or present_msc
            results: list[dict] = []
            for pid in targets:
                results.append(bind_pid_elevated(pid, destination / f"pid_{pid:04x}", driver_mode=driver_mode, progress=emit))
            if not service_staged(driver_mode):
                results.append(stage_service_pid_elevated(destination / "svc_0336", driver_mode=driver_mode, progress=emit))
            else:
                emit(f"Service Mode 0x0336 ({driver_mode}) already staged in Windows Driver Store.")
            out = {"ok": True, "action": action, "driver_mode": driver_mode, "steps": results}
        elif action == "stage_service":
            out = stage_service_pid_elevated(destination / "svc_0336", driver_mode=driver_mode, progress=emit)
        elif action == "restore_stock":
            pids = tuple(requested_pids) if requested_pids else (A6700_MSC_PID, SERVICE_PID, FX30_MSC_PID, SONY_MSC_ALT_PID)
            out = restore_stock_drivers_elevated(pids, progress=emit)
        else:
            raise DriverError(f"Unknown driver worker action: {action!r}")
        _write_worker_status(status_path, stage="done", message="Driver operation completed.", result=out)
        return out
    except Exception as exc:
        _write_worker_status(status_path, stage="error", error=str(exc))
        raise
