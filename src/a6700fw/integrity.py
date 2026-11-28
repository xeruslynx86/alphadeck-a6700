import filecmp
import hashlib
import json
from datetime import UTC, datetime
from pathlib import Path

from a6700fw.paths import BACKUP_BODYDATA, MANIFEST, SNAPSHOTS, WORK_BODYDATA, ensure_workspace


def sha256_file(path: Path, chunk: int = 8 * 1024 * 1024) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as f:
        while True:
            block = f.read(chunk)
            if not block:
                break
            digest.update(block)
    return digest.hexdigest()


def verify_virgin_backup() -> dict:
    ensure_workspace()
    if not BACKUP_BODYDATA.is_file():
        raise FileNotFoundError(f"missing virgin backup: {BACKUP_BODYDATA}")
    if not WORK_BODYDATA.is_file():
        raise FileNotFoundError(f"missing working BODYDATA: {WORK_BODYDATA}")
    identical = filecmp.cmp(BACKUP_BODYDATA, WORK_BODYDATA, shallow=False)
    result = {
        "timestamp_utc": datetime.now(UTC).isoformat(),
        "backup_path": str(BACKUP_BODYDATA),
        "work_path": str(WORK_BODYDATA),
        "byte_size": BACKUP_BODYDATA.stat().st_size,
        "work_matches_backup": identical,
        "backup_sha256": sha256_file(BACKUP_BODYDATA),
    }
    stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    out = SNAPSHOTS / f"integrity_{stamp}.json"
    out.write_text(json.dumps(result, indent=2), encoding="utf-8")
    manifest = []
    if MANIFEST.is_file():
        manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    manifest.append({"type": "integrity", "path": out.name, "utc": result["timestamp_utc"]})
    MANIFEST.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return result