import json
import struct
import sys
from datetime import UTC, datetime
from pathlib import Path

from a6700fw.paths import MANIFEST, SNAPSHOTS, WORK_BODYDATA, ensure_workspace

VENDOR = Path(__file__).resolve().parents[2] / "tools" / "vendor"
if str(VENDOR) not in sys.path:
    sys.path.insert(0, str(VENDOR))

from decrypt_fdat import decrypt_blocks, fdat_region  # noqa: E402


def probe_bodydata(bodydata: Path, *, blocks: int = 4) -> dict:
    if not bodydata.is_file():
        raise FileNotFoundError(bodydata)
    offset, size = fdat_region(str(bodydata))
    plaintext = decrypt_blocks(str(bodydata), max_blocks=blocks)
    header = plaintext[:0x40]
    magic = header[:8]
    if magic != b"UDTRFIRM":
        raise ValueError(f"decrypt probe failed: expected UDTRFIRM, got {magic!r}")
    minor, major = header[0x20], header[0x21]
    model, region = struct.unpack_from("<II", header, 0x24)
    return {
        "fdat_offset": offset,
        "fdat_cipher_bytes": size,
        "probe_blocks": blocks,
        "udtrfirm_version": f"{major}.{minor:02d}",
        "model_id": f"0x{model:08x}",
        "region_id": f"0x{region:08x}",
        "header_magic_ok": True,
    }


def run_and_snapshot(blocks: int = 4) -> dict:
    ensure_workspace()
    result = probe_bodydata(WORK_BODYDATA, blocks=blocks)
    result["timestamp_utc"] = datetime.now(UTC).isoformat()
    result["source"] = str(WORK_BODYDATA)
    stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    out = SNAPSHOTS / f"decrypt_probe_{stamp}.json"
    out.write_text(json.dumps(result, indent=2), encoding="utf-8")
    manifest = []
    if MANIFEST.is_file():
        manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    manifest.append({"type": "decrypt_probe", "path": out.name, "utc": result["timestamp_utc"]})
    MANIFEST.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return result