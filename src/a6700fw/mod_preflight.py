import io
import json
import struct
import sys
import tarfile
from datetime import UTC, datetime
from pathlib import Path

from a6700fw.decrypt_probe import probe_bodydata
from a6700fw.feature_catalog import PREFLIGHT_NEEDLES
from a6700fw.paths import MANIFEST, SNAPSHOTS, WORK_BODYDATA, ensure_workspace

VENDOR = Path(__file__).resolve().parents[2] / "tools" / "vendor"
if str(VENDOR) not in sys.path:
    sys.path.insert(0, str(VENDOR))

from decrypt_fdat import decrypt_blocks, decrypt_file  # noqa: E402


def _read_tar_window(bodydata: Path, scan_bytes: int) -> bytes:
    """Decrypt full FDAT once, slice firmware.tar prefix for string preflight."""
    ensure_workspace()
    stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    fdat_path = SNAPSHOTS / f"fdat_{stamp}.bin"
    decrypt_file(str(bodydata), str(fdat_path))
    with fdat_path.open("rb") as f:
        header = f.read(0x40)
    fw_off, fw_size = struct.unpack_from("<II", header, 0x30)
    take = min(scan_bytes, fw_size)
    with fdat_path.open("rb") as f:
        f.seek(fw_off)
        return f.read(take)


def _scan_tar_members(tar_bytes: bytes, needles: dict[str, list[str]]) -> dict[str, dict]:
    """Scan printable UTF-8/Latin hits inside tar member payloads (first 32 MiB each)."""
    found: dict[str, dict] = {}
    with tarfile.open(fileobj=io.BytesIO(tar_bytes), mode="r:") as tf:
        for member in tf:
            if not member.isfile():
                continue
            extracted = tf.extractfile(member)
            if extracted is None:
                continue
            blob = extracted.read(32 * 1024 * 1024)
            text = blob.decode("latin1", errors="ignore")
            for feature, patterns in needles.items():
                hits = [p for p in patterns if p in text]
                if not hits:
                    continue
                entry = found.setdefault(feature, {"members": [], "patterns": []})
                entry["members"].append(member.name)
                for h in hits:
                    if h not in entry["patterns"]:
                        entry["patterns"].append(h)
    return found


def scan_stream(body: bytes, needles: dict[str, list[str]]) -> dict[str, list[str]]:
    text = body.decode("latin1", errors="ignore")
    out: dict[str, list[str]] = {}
    for feature, patterns in needles.items():
        hits = [p for p in patterns if p in text]
        if hits:
            out[feature] = hits
    return out


def run_preflight(*, full_tar_scan: bool = False, scan_bytes: int = 64 * 1024 * 1024) -> dict:
    ensure_workspace()
    probe = probe_bodydata(WORK_BODYDATA, blocks=8)
    stream: bytes
    mode: str
    if full_tar_scan:
        stream = _read_tar_window(WORK_BODYDATA, scan_bytes)
        mode = "tar_prefix"
        features = scan_stream(stream, PREFLIGHT_NEEDLES)
        # If tar magic present, also walk members
        if stream.startswith(b"\x1f\x8b") or stream.startswith(b"./"):
            try:
                member_hits = _scan_tar_members(stream, PREFLIGHT_NEEDLES)
                for k, v in member_hits.items():
                    features[k] = v.get("patterns", features.get(k, []))
            except tarfile.TarError:
                pass
    else:
        # ~512 MiB of decrypted payload covers appFw strings without writing the full FDAT.
        stream = decrypt_blocks(str(WORK_BODYDATA), max_blocks=524288)
        mode = "decrypted_prefix"
        features = scan_stream(stream, PREFLIGHT_NEEDLES)

    core_unlocks = {
        "shutter_when_power_off",
        "flexible_exposure",
        "fl2_fl3_creative_look",
        "ftp_transfer",
        "electronic_shutter_sound",
    }
    unlock_ready = {k: (k in core_unlocks and bool(v)) for k, v in features.items()}

    result = {
        "timestamp_utc": datetime.now(UTC).isoformat(),
        "probe": probe,
        "scan_mode": mode,
        "features_found": features,
        "powerful6700_core_features_matched": sum(
            1
            for k in core_unlocks
            if features.get(k)
        ),
        "powerful6700_class_unlocks_likely_applicable": sum(
            1 for k in core_unlocks if features.get(k)
        )
        >= 4,
        "notes": (
            "True means firmware blobs contain expected strings; camera still needs "
            "USB service write (Powerful6700 read-only check first, then apply + readback)."
        ),
    }
    stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    out = SNAPSHOTS / f"mod_preflight_{stamp}.json"
    out.write_text(json.dumps(result, indent=2), encoding="utf-8")
    manifest = []
    if MANIFEST.is_file():
        manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    manifest.append({"type": "mod_preflight", "path": out.name, "utc": result["timestamp_utc"]})
    MANIFEST.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return result