"""Offline ELF64/AArch64 and SHA-256 verification for bundled Jiritsu RAM-only payloads.

Pure domain module: no USB calls, no GUI imports, no flash writes.
"""
from __future__ import annotations

import hashlib
import json
import struct
from dataclasses import dataclass
from pathlib import Path

from a6700fw.paths import BUNDLED_MANIFEST, BUNDLED_PAYLOADS

MAX_PAYLOAD_BYTES = 65536
FORBIDDEN_FLASH_MARKERS: tuple[bytes, ...] = (
    b"/dev/nflash",
    b"/cp/cpapp",
    b"/setting/BACKUP",
)
ELF_MAGIC = b"\x7fELF"
ELFCLASS64 = 2
ELFDATA2LSB = 1
ET_DYN = 3
EM_AARCH64 = 183
PT_DYNAMIC = 2
DT_NULL = 0
DT_NEEDED = 1
DT_INIT = 12


@dataclass(frozen=True)
class PayloadCheck:
    name: str
    file: str
    path: Path
    size: int
    sha256: str
    dt_init: str
    dt_needed: int
    expected_sha256: str | None
    ok: bool
    error: str = ""


def load_payload_manifest(manifest_path: Path = BUNDLED_MANIFEST) -> dict[str, dict]:
    """Load pinned module metadata keyed by filename."""
    if not manifest_path.is_file():
        raise FileNotFoundError(f"Missing bundled payload manifest: {manifest_path}")
    doc = json.loads(manifest_path.read_text(encoding="utf-8"))
    modules = doc.get("modules", [])
    return {str(m["file"]): dict(m) for m in modules}


def verify_elf_payload(path: Path, expected_sha: str | None = None) -> PayloadCheck:
    """Strictly validate a freestanding AArch64 Jiritsu .so payload offline.

    Raises ValueError on any safety or integrity violation.
    """
    if not path.is_file():
        raise ValueError(f"{path.name}: payload file does not exist ({path})")
    data = path.read_bytes()
    size = len(data)
    if size == 0 or size >= MAX_PAYLOAD_BYTES:
        raise ValueError(f"{path.name}: size {size} out of safe range (1..{MAX_PAYLOAD_BYTES - 1})")
    if size < 64 or data[:4] != ELF_MAGIC:
        raise ValueError(f"{path.name}: not a valid ELF binary")

    ei_class, ei_data = data[4], data[5]
    if ei_class != ELFCLASS64 or ei_data != ELFDATA2LSB:
        raise ValueError(f"{path.name}: expected ELF64 little-endian (class={ei_class}, data={ei_data})")

    e_type, e_machine = struct.unpack_from("<HH", data, 16)
    if e_type != ET_DYN or e_machine != EM_AARCH64:
        raise ValueError(f"{path.name}: expected ET_DYN/EM_AARCH64 (got type={e_type}, machine={e_machine})")

    e_phoff = struct.unpack_from("<Q", data, 32)[0]
    e_phentsize, e_phnum = struct.unpack_from("<HH", data, 54)
    if e_phentsize < 56 or e_phoff + e_phentsize * e_phnum > size:
        raise ValueError(f"{path.name}: malformed ELF program header table")

    pt_dynamic: tuple[int, int] | None = None
    for idx in range(e_phnum):
        off = e_phoff + idx * e_phentsize
        p_type, _flags, p_off, _vaddr, _paddr, p_filesz, _memsz, _align = struct.unpack_from("<IIQQQQQQ", data, off)
        if p_type == PT_DYNAMIC:
            pt_dynamic = (p_off, p_filesz)
            break
    if pt_dynamic is None:
        raise ValueError(f"{path.name}: missing PT_DYNAMIC segment")

    dyn_off, dyn_sz = pt_dynamic
    if dyn_off + dyn_sz > size:
        raise ValueError(f"{path.name}: PT_DYNAMIC extends past end of file")

    dt_init = 0
    dt_needed = 0
    for pos in range(dyn_off, dyn_off + dyn_sz - 15, 16):
        tag, val = struct.unpack_from("<qQ", data, pos)
        if tag == DT_NULL:
            break
        if tag == DT_INIT:
            dt_init = val
        elif tag == DT_NEEDED:
            dt_needed += 1

    if dt_init == 0:
        raise ValueError(f"{path.name}: missing DT_INIT entry point")
    if dt_needed != 0:
        raise ValueError(f"{path.name}: has {dt_needed} DT_NEEDED external dependencies (must be 0)")

    for forbidden in FORBIDDEN_FLASH_MARKERS:
        if forbidden in data:
            raise ValueError(f"{path.name}: forbidden flash-path marker {forbidden!r} detected in binary")

    sha = hashlib.sha256(data).hexdigest()
    if expected_sha is not None and sha != expected_sha.lower():
        raise ValueError(f"{path.name}: SHA-256 mismatch (got {sha}, expected {expected_sha})")

    return PayloadCheck(
        name=path.stem,
        file=path.name,
        path=path,
        size=size,
        sha256=sha,
        dt_init=hex(dt_init),
        dt_needed=dt_needed,
        expected_sha256=expected_sha,
        ok=True,
    )


def verify_all_bundled_payloads(
    payload_dir: Path = BUNDLED_PAYLOADS,
    manifest_path: Path = BUNDLED_MANIFEST,
) -> dict:
    """Verify every payload listed in manifest.json offline (zero USB contact)."""
    manifest = load_payload_manifest(manifest_path)
    checks: list[dict] = []
    ok_all = True
    for fname, meta in manifest.items():
        fpath = payload_dir / fname
        exp = str(meta["sha256"])
        try:
            res = verify_elf_payload(fpath, expected_sha=exp)
            checks.append(
                {
                    "name": res.name,
                    "file": res.file,
                    "size": res.size,
                    "sha256": res.sha256,
                    "dt_init": res.dt_init,
                    "dt_needed": res.dt_needed,
                    "ok": True,
                    "error": "",
                }
            )
        except ValueError as exc:
            ok_all = False
            checks.append(
                {
                    "name": Path(fname).stem,
                    "file": fname,
                    "size": fpath.stat().st_size if fpath.is_file() else 0,
                    "sha256": "",
                    "dt_init": "",
                    "dt_needed": -1,
                    "ok": False,
                    "error": str(exc),
                }
            )
    return {
        "ok": ok_all and len(checks) > 0,
        "verified": sum(1 for c in checks if c["ok"]),
        "total": len(checks),
        "checks": checks,
    }
