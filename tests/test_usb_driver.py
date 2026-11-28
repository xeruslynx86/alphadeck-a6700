"""Offline tests for the built-in zero-Zadig Windows USB driver manager."""
from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from a6700fw import usb_driver
from a6700fw.paths import BUNDLED_WDI


def test_bundled_wdi_exists_and_matches_pinned_sha256() -> None:
    verified = usb_driver.verify_wdi_binary(BUNDLED_WDI)
    assert verified == BUNDLED_WDI


def test_verify_wdi_rejects_tampered_binary(tmp_path: Path) -> None:
    fake = tmp_path / "wdi-simple.exe"
    fake.write_bytes(b"tampered")
    with pytest.raises(usb_driver.DriverError, match="SHA-256 mismatch"):
        usb_driver.verify_wdi_binary(fake)


def test_build_wdi_arguments_winusb_and_libusb_win32(tmp_path: Path) -> None:
    args_winusb = usb_driver.build_wdi_arguments(
        usb_driver.A6700_MSC_PID,
        tmp_path,
        driver_mode="winusb",
        wdi_exe=BUNDLED_WDI,
    )
    assert "--vid" in args_winusb and "0x054C" in args_winusb
    assert "--pid" in args_winusb and "0x0E76" in args_winusb
    assert "--type" in args_winusb and args_winusb[args_winusb.index("--type") + 1] == "0"
    assert "--extract" not in args_winusb

    args_libusb0 = usb_driver.build_wdi_arguments(
        usb_driver.SERVICE_PID,
        tmp_path,
        driver_mode="libusb-win32",
        extract_only=True,
        wdi_exe=BUNDLED_WDI,
    )
    assert "0x0336" in args_libusb0
    assert args_libusb0[args_libusb0.index("--type") + 1] == "1"
    assert "--extract" in args_libusb0


def test_rejects_non_allowlisted_pid_and_driver_mode(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="non-allowlisted PID"):
        usb_driver.build_wdi_arguments(0xDEAD, tmp_path, wdi_exe=BUNDLED_WDI)
    with pytest.raises(ValueError, match="Unsupported driver_mode"):
        usb_driver.build_wdi_arguments(usb_driver.A6700_MSC_PID, tmp_path, driver_mode="evil", wdi_exe=BUNDLED_WDI)


def test_inf_detection_for_service_staging_and_restore(tmp_path: Path) -> None:
    (tmp_path / "oem12.inf").write_text(
        'DeviceID = "VID_054C&PID_0336"\nAddService = WinUSB, 0x00000002\n',
        encoding="utf-8",
    )
    (tmp_path / "oem19.inf").write_text(
        'DeviceID = "VID_054C&PID_0E76"\nAddService = libusb0, 0x00000002\n',
        encoding="utf-16",
    )
    (tmp_path / "oem99.inf").write_text(
        'DeviceID = "VID_1234&PID_5678"\nAddService = WinUSB, 0x00000002\n',
        encoding="utf-8",
    )

    assert usb_driver.service_staged("winusb", inf_dir=tmp_path) is True
    assert usb_driver.service_staged("libusb-win32", inf_dir=tmp_path) is False
    hits_0336 = usb_driver.find_custom_sony_infs(usb_driver.SERVICE_PID, inf_dir=tmp_path)
    hits_0e76 = usb_driver.find_custom_sony_infs(usb_driver.A6700_MSC_PID, inf_dir=tmp_path)
    assert [p.name for p in hits_0336] == ["oem12.inf"]
    assert [p.name for p in hits_0e76] == ["oem19.inf"]


def test_execute_worker_request_prepare_camera_mocked(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    called: list[list[str]] = []
    monkeypatch.setattr(usb_driver, "is_admin", lambda: True)
    monkeypatch.setattr(
        usb_driver,
        "_enum_sony_setupapi",
        lambda include_nonpresent=False: [{"pid": usb_driver.A6700_MSC_PID, "service": "winusb", "instance_id": "USB\\VID_054C&PID_0E76"}],
    )
    monkeypatch.setattr(usb_driver, "service_staged", lambda mode="winusb", inf_dir=None: False)

    def fake_run(cmd, **_kwargs):
        called.append(list(cmd))
        if "--extract" in cmd:
            dest = Path(cmd[cmd.index("--dest") + 1])
            dest.mkdir(parents=True, exist_ok=True)
            (dest / "usb_device.inf").write_text(
                'DeviceID   = "VID_054C&PID_0336"\nAddService = WinUSB\n',
                encoding="utf-8",
            )
        return SimpleNamespace(returncode=0, stdout="ok", stderr="")

    monkeypatch.setattr(usb_driver.subprocess, "run", fake_run)

    req_path = tmp_path / "request.json"
    status_path = tmp_path / "status.json"
    req_path.write_text(
        json.dumps(
            {
                "schema": 1,
                "action": "prepare_camera",
                "driver_mode": "winusb",
                "target_pids": [usb_driver.A6700_MSC_PID],
                "destination": str(tmp_path / "wdi"),
                "status_path": str(status_path),
            }
        ),
        encoding="utf-8",
    )

    out = usb_driver.execute_worker_request(req_path)
    assert out["ok"] is True
    assert any("0x0E76" in c for c in called)
    assert any("0x0336" in c and "--extract" in c for c in called)
    assert any(c[0] == "pnputil.exe" and "/add-driver" in c for c in called)
    status = json.loads(status_path.read_text(encoding="utf-8"))
    assert status["stage"] == "done"


def test_execute_worker_request_rejects_bad_pid(tmp_path: Path) -> None:
    req_path = tmp_path / "bad_req.json"
    status_path = tmp_path / "status.json"
    req_path.write_text(
        json.dumps(
            {
                "schema": 1,
                "action": "prepare_camera",
                "driver_mode": "winusb",
                "target_pids": [0xBEEF],
                "destination": str(tmp_path / "wdi"),
                "status_path": str(status_path),
            }
        ),
        encoding="utf-8",
    )
    with pytest.raises(usb_driver.DriverError, match="non-allowlisted PID"):
        usb_driver.execute_worker_request(req_path)
