"""Tests for offline ELF64/AArch64 & SHA-256 verification of bundled RAM-only payloads."""
from __future__ import annotations

import struct
from pathlib import Path

import pytest

from a6700fw.paths import BUNDLED_PAYLOADS
from a6700fw.payload_verify import (
    MAX_PAYLOAD_BYTES,
    load_payload_manifest,
    verify_all_bundled_payloads,
    verify_elf_payload,
)


def _make_minimal_valid_elf(*, dt_init: int = 0x1000, dt_needed: int = 0, extra: bytes = b"") -> bytes:
    """Build a tiny synthetic valid ELF64 LE ET_DYN EM_AARCH64 binary with PT_DYNAMIC."""
    ehdr_size = 64
    phdr_size = 56
    dyn_off = ehdr_size + phdr_size
    dyn_entries: list[tuple[int, int]] = []
    if dt_init:
        dyn_entries.append((12, dt_init))  # DT_INIT
    for i in range(dt_needed):
        dyn_entries.append((1, 0x10 + i))  # DT_NEEDED
    dyn_entries.append((0, 0))  # DT_NULL
    dyn_bytes = b"".join(struct.pack("<qQ", tag, val) for tag, val in dyn_entries)

    e_ident = b"\x7fELF" + bytes([2, 1, 1]) + b"\x00" * 9
    ehdr = (
        e_ident
        + struct.pack(
            "<HHIQQQIHHHHHH",
            3,  # e_type = ET_DYN
            183,  # e_machine = EM_AARCH64
            1,  # e_version
            0,  # e_entry
            ehdr_size,  # e_phoff
            0,  # e_shoff
            0,  # e_flags
            ehdr_size,  # e_ehsize
            phdr_size,  # e_phentsize
            1,  # e_phnum
            0,
            0,
            0,
        )
    )
    phdr = struct.pack("<IIQQQQQQ", 2, 6, dyn_off, dyn_off, dyn_off, len(dyn_bytes), len(dyn_bytes), 8)
    return ehdr + phdr + dyn_bytes + extra


def test_all_20_bundled_payloads_pass_manifest_and_elf_checks() -> None:
    res = verify_all_bundled_payloads()
    assert res["ok"] is True
    assert res["total"] == 20
    assert res["verified"] == 20
    assert all(c["ok"] for c in res["checks"])


def test_manifest_contains_expected_core_modules() -> None:
    manifest = load_payload_manifest()
    for fname in (
        "a6700_probe_ro.so",
        "a6700_og_probe_ro.so",
        "a6700_pb_log_ro.so",
        "a6700_desq_probe_ro.so",
        "a6700_og_menu_ram.so",
        "a6700_looks_pack_ram.so",
        "a6700_og_ram.so",
        "a6700_og_off_ram.so",
        "a6700_desq_ram.so",
        "a6700_desq_off_ram.so",
        "a6700_sd_bypass_ram.so",
        "a6700_sd_bypass_off_ram.so",
        "a6700_cine_ei_ram.so",
        "a6700_features_ram.so",
        "a6700_fl23_ram.so",
        "a6700_fuji_ram.so",
        "a6700_cc_restore_stock.so",
    ):
        assert fname in manifest
        assert (BUNDLED_PAYLOADS / fname).is_file()


def test_rejects_bad_elf_magic(tmp_path: Path) -> None:
    p = tmp_path / "bad.so"
    p.write_bytes(b"NOT_AN_ELF" * 20)
    with pytest.raises(ValueError, match="not a valid ELF"):
        verify_elf_payload(p)


def test_rejects_oversized_payload(tmp_path: Path) -> None:
    p = tmp_path / "huge.so"
    p.write_bytes(_make_minimal_valid_elf(extra=b"\x00" * MAX_PAYLOAD_BYTES))
    with pytest.raises(ValueError, match="out of safe range"):
        verify_elf_payload(p)


def test_rejects_missing_dt_init(tmp_path: Path) -> None:
    p = tmp_path / "no_init.so"
    p.write_bytes(_make_minimal_valid_elf(dt_init=0))
    with pytest.raises(ValueError, match="missing DT_INIT"):
        verify_elf_payload(p)


def test_rejects_external_dt_needed(tmp_path: Path) -> None:
    p = tmp_path / "needs_libc.so"
    p.write_bytes(_make_minimal_valid_elf(dt_needed=1))
    with pytest.raises(ValueError, match="DT_NEEDED"):
        verify_elf_payload(p)


@pytest.mark.parametrize("marker", [b"/dev/nflash", b"/cp/cpapp", b"/setting/BACKUP"])
def test_rejects_forbidden_flash_markers(tmp_path: Path, marker: bytes) -> None:
    p = tmp_path / "flash_attempt.so"
    p.write_bytes(_make_minimal_valid_elf(extra=b"hello" + marker + b"world"))
    with pytest.raises(ValueError, match="forbidden flash-path"):
        verify_elf_payload(p)


def test_rejects_sha256_mismatch(tmp_path: Path) -> None:
    p = tmp_path / "valid.so"
    p.write_bytes(_make_minimal_valid_elf())
    with pytest.raises(ValueError, match="SHA-256 mismatch"):
        verify_elf_payload(p, expected_sha="0" * 64)
