"""Multi-body read-only firmware vault for Sony ILCE-6700 (FW 2.00) and ILME-FX30 (FW 6.01).

Never modifies any file under backup/. All inspection is strictly read-only.
"""
from __future__ import annotations

import json
import sys
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

from a6700fw.decrypt_probe import probe_bodydata
from a6700fw.feature_catalog import PREFLIGHT_NEEDLES
from a6700fw.integrity import sha256_file
from a6700fw.mod_preflight import scan_stream
from a6700fw.paths import ROOT, SNAPSHOTS, ensure_workspace, resolve_backup_for_body

VENDOR_TOOLS = ROOT / "tools" / "vendor"
if str(VENDOR_TOOLS) not in sys.path:
    sys.path.insert(0, str(VENDOR_TOOLS))

from decrypt_fdat import decrypt_blocks  # noqa: E402


@dataclass(frozen=True)
class BodySpec:
    body_id: str
    display_name: str
    expected_model_id: str
    expected_version: str
    msc_pid: str
    role: str


KNOWN_BODIES: tuple[BodySpec, ...] = (
    BodySpec(
        body_id="a6700",
        display_name="Sony ILCE-6700 (a6700)",
        expected_model_id="0x20030001",
        expected_version="2.00",
        msc_pid="0E76",
        role="Primary target body",
    ),
    BodySpec(
        body_id="fx30",
        display_name="Sony ILME-FX30 (FX30)",
        expected_model_id="0x11030082",
        expected_version="6.01",
        msc_pid="0E0E",
        role="Cinema-line reference firmware",
    ),
)


def list_vault_bodies() -> list[dict]:
    """Quick non-blocking inventory of virgin backups present under backup/."""
    rows: list[dict] = []
    for spec in KNOWN_BODIES:
        path = resolve_backup_for_body(spec.body_id)
        exists = path.is_file()
        rows.append(
            {
                "body_id": spec.body_id,
                "display_name": spec.display_name,
                "role": spec.role,
                "expected_version": spec.expected_version,
                "expected_model_id": spec.expected_model_id,
                "msc_pid": spec.msc_pid,
                "path": str(path),
                "exists": exists,
                "byte_size": path.stat().st_size if exists else 0,
            }
        )
    return rows


def inspect_body_firmware(
    body_id: str,
    *,
    compute_sha256: bool = True,
    scan_features: bool = False,
    max_scan_blocks: int = 262144,
    backup_path: Path | None = None,
) -> dict:
    """Strictly read-only probe (and optional SHA-256 + feature scan) of a body's BODYDATA.DAT."""
    spec = next((b for b in KNOWN_BODIES if b.body_id == body_id), None)
    if spec is None:
        raise KeyError(f"Unknown body_id: {body_id}")
    path = backup_path if backup_path is not None else resolve_backup_for_body(body_id)
    if not path.is_file():
        raise FileNotFoundError(f"Virgin backup missing for {body_id}: {path}")

    probe = probe_bodydata(path, blocks=8)
    result: dict = {
        "timestamp_utc": datetime.now(UTC).isoformat(timespec="seconds"),
        "body_id": spec.body_id,
        "display_name": spec.display_name,
        "path": str(path),
        "byte_size": path.stat().st_size,
        "probe": probe,
        "model_matches_expected": probe.get("model_id") == spec.expected_model_id,
        "version_matches_expected": probe.get("udtrfirm_version") == spec.expected_version,
        "header_ok": bool(probe.get("header_magic_ok")),
    }
    if compute_sha256:
        result["sha256"] = sha256_file(path)
    if scan_features:
        stream = decrypt_blocks(str(path), max_blocks=max_scan_blocks)
        result["features_found"] = scan_stream(stream, PREFLIGHT_NEEDLES)
        result["feature_count"] = len(result["features_found"])
    return result


def compare_a6700_and_fx30(*, scan_features: bool = True) -> dict:
    """Read-only side-by-side comparison of a6700 FW 2.00 and FX30 FW 6.01 virgin backups."""
    ensure_workspace()
    a6700 = inspect_body_firmware("a6700", compute_sha256=False, scan_features=scan_features)
    fx30 = inspect_body_firmware("fx30", compute_sha256=False, scan_features=scan_features)

    a_feats = set(a6700.get("features_found", {}).keys())
    f_feats = set(fx30.get("features_found", {}).keys())
    matrix = []
    for key in PREFLIGHT_NEEDLES:
        matrix.append(
            {
                "feature": key,
                "in_a6700": key in a_feats,
                "in_fx30": key in f_feats,
                "shared": (key in a_feats) and (key in f_feats),
            }
        )

    report = {
        "timestamp_utc": datetime.now(UTC).isoformat(timespec="seconds"),
        "a6700": a6700,
        "fx30": fx30,
        "matrix": matrix,
        "shared_features": sorted(a_feats & f_feats),
    }
    stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    out = SNAPSHOTS / f"vault_compare_{stamp}.json"
    out.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    report["snapshot_path"] = str(out)
    return report
