"""Read-only tests for the multi-body firmware vault (ILCE-6700 FW 2.00 + ILME-FX30 FW 6.01)."""
from __future__ import annotations

import pytest

from a6700fw.firmware_vault import inspect_body_firmware, list_vault_bodies
from a6700fw.paths import resolve_backup_for_body


def test_vault_lists_both_a6700_and_fx30_entries() -> None:
    bodies = {b["body_id"]: b for b in list_vault_bodies()}
    assert "a6700" in bodies
    assert "fx30" in bodies


def test_read_only_header_probe_a6700_and_fx30_without_modifying_files() -> None:
    a6700_path = resolve_backup_for_body("a6700")
    fx30_path = resolve_backup_for_body("fx30")
    if not (a6700_path.is_file() and fx30_path.is_file()):
        pytest.skip("Local Sony BODYDATA.DAT backups are optional and excluded from public GitHub checkouts.")

    before = {
        "a6700": (a6700_path.stat().st_size, a6700_path.stat().st_mtime_ns),
        "fx30": (fx30_path.stat().st_size, fx30_path.stat().st_mtime_ns),
    }

    r67 = inspect_body_firmware("a6700", compute_sha256=False, scan_features=False)
    rfx = inspect_body_firmware("fx30", compute_sha256=False, scan_features=False)

    assert r67["header_ok"] is True
    assert r67["version_matches_expected"] is True
    assert r67["model_matches_expected"] is True
    assert r67["probe"]["udtrfirm_version"] == "2.00"
    assert r67["probe"]["model_id"] == "0x20030001"

    assert rfx["header_ok"] is True
    assert rfx["version_matches_expected"] is True
    assert rfx["model_matches_expected"] is True
    assert rfx["probe"]["udtrfirm_version"] == "6.01"
    assert rfx["probe"]["model_id"] == "0x11030082"

    # Guarantee virgin backups were strictly read-only
    assert (a6700_path.stat().st_size, a6700_path.stat().st_mtime_ns) == before["a6700"]
    assert (fx30_path.stat().st_size, fx30_path.stat().st_mtime_ns) == before["fx30"]
