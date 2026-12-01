"""Self-contained RAM-only mod runner (zero flash writes, zero external scripts).

Safety guarantees enforced on every session:
  1. Verifies every .so payload offline (ELF64/AArch64, DT_INIT != 0, DT_NEEDED == 0,
     zero forbidden flash strings, exact SHA-256 against bundled manifest.json) BEFORE touching USB.
  2. Refuses to proceed if stale temporary files exist in /tmp/jiritsu/ (clean first).
  3. Saves timestamped camera reports to workspace/snapshots/ram_runs/.
  4. Always cleans /tmp/jiritsu/ temporary files in a `finally` block.
"""
from __future__ import annotations

from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path

from a6700fw.mod_catalog import ComboPreset, ModItem, get_combo, get_mod
from a6700fw.paths import BUNDLED_MANIFEST, BUNDLED_PAYLOADS, DEFAULT_WORKSPACE_ID, RAM_RUNS, ensure_workspace
from a6700fw.payload_verify import load_payload_manifest, verify_all_bundled_payloads, verify_elf_payload
from a6700fw.ram_state import record_dry_run, record_mod_run
from a6700fw.transport import (
    ALLOWED_CHANNEL_FILES,
    RESULT_NAME,
    STAGE_NAME,
    TRIGGER_NAME,
    LiveJiritsuSession,
    transport_self_check,
)

Report = Callable[[str], None]
ChannelFactory = Callable[[], LiveJiritsuSession]


def _noop(_: str) -> None:
    pass


def parse_recovery_hints(report_text: str) -> list[str]:
    """Extract actionable plain-English hints from a camera RAM payload report."""
    hints: list[str] = []
    if "dmm_57f_already_divided" in report_text or "sizetbl_guards_uninitialized" in report_text:
        hints.append(
            "Video buffer memory was already partitioned (usually from switching to Movie mode before "
            "plugging in, or from an earlier run). Power OFF -> remove battery for 10s -> reinsert -> "
            "keep mode dial on Photo/Stills -> power ON -> plug USB MSC -> retry."
        )
    if "RESULT=ALREADY_APPLIED" in report_text or "RESULT=NOTHING_TO_DO" in report_text:
        hints.append("Already active in camera RAM (0 bytes modified).")
    if "RESULT=RESTORE_STOCK_OK" in report_text:
        hints.append(
            "Stock Creative Look tables restored. Unplug USB, power camera OFF normally once, then pull "
            "the battery for 10 seconds for 100% factory stock."
        )
    return hints


def _report_succeeded(report_text: str, mode: str) -> bool:
    if "RESULT=FAIL" in report_text or "RESULT=ABORT" in report_text or "ERROR=" in report_text:
        return False
    if mode == "read_only":
        return bool(report_text.strip()) and "FAIL" not in report_text
    if any(
        marker in report_text
        for marker in ("RESULT=OK", "RESULT=APPLY_OK", "RESULT=ALREADY_APPLIED", "RESULT=NOTHING_TO_DO", "RESULT=RESTORE_STOCK_OK", "RESULT=DESQ_OFF_OK")
    ):
        return True
    return bool(report_text.strip())


def _cleanup_channel(ch, report: Report) -> list[str]:
    cleaned: list[str] = []
    for fn in (TRIGGER_NAME, STAGE_NAME, RESULT_NAME):
        try:
            if ch.read(fn, missing=True) is not None:
                ch.remove(fn)
                gone = ch.read(fn, missing=True) is None
                if gone:
                    cleaned.append(fn)
                report(f"[CLEAN] /tmp/jiritsu/{fn} removed={gone}")
        except Exception as exc:
            report(f"[WARN] Cleanup failed for /tmp/jiritsu/{fn}: {exc}")
    return cleaned


def _save_report(label: str, text: str, runs_dir: Path = RAM_RUNS) -> Path:
    runs_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    out = runs_dir / f"{stamp}_{label}.txt"
    out.write_text(text, encoding="utf-8")
    return out


def dry_run_verify(
    report: Report = _noop,
    *,
    payload_dir: Path = BUNDLED_PAYLOADS,
    manifest_path: Path = BUNDLED_MANIFEST,
    workspace_id: str = DEFAULT_WORKSPACE_ID,
    body_id: str = "a6700",
    state_path: Path | None = None,
) -> dict:
    """100% offline verification of bundled transport + all pinned ELF64/AArch64 payloads."""
    report("Checking vendored Sony PMCA-RE + FireHydrant Jiritsu USB transport...")
    tx = transport_self_check()
    report(f"Transport OK (MSC {tx['msc_pid']}, Service {tx['service_pid']}, prefix {tx['prefix']})")
    report("Verifying all bundled AArch64 RAM-only payloads against manifest.json...")
    res = verify_all_bundled_payloads(payload_dir=payload_dir, manifest_path=manifest_path)
    for chk in res["checks"]:
        status = "OK" if chk["ok"] else f"FAIL ({chk['error']})"
        report(f"  [{status}] {chk['file']} ({chk['size']:,} B, sha256={chk['sha256'][:14]}...)")
    if state_path is not None:
        record_dry_run(res["verified"], res["total"], res["ok"], workspace_id=workspace_id, body_id=body_id, state_path=state_path)
    else:
        record_dry_run(res["verified"], res["total"], res["ok"], workspace_id=workspace_id, body_id=body_id)
    return {"ok": bool(tx["ok"] and res["ok"]), "transport": tx, "payloads": res}


def clean_channel(
    report: Report = _noop,
    *,
    channel_factory: ChannelFactory = LiveJiritsuSession,
) -> dict:
    """Remove any leftover temporary files inside /tmp/jiritsu/ on the connected camera."""
    removed: list[str] = []
    report("Connecting to camera to inspect /tmp/jiritsu/...")
    with channel_factory() as ch:
        for fn in ALLOWED_CHANNEL_FILES:
            if ch.read(fn, missing=True) is not None:
                ch.remove(fn)
                removed.append(fn)
                report(f"[CLEAN] Removed /tmp/jiritsu/{fn}")
            else:
                report(f"[OK] /tmp/jiritsu/{fn} already clean")
    return {"ok": True, "removed": removed}


def _resolve_verified_blob(
    mod: ModItem,
    *,
    payload_dir: Path = BUNDLED_PAYLOADS,
    manifest_path: Path = BUNDLED_MANIFEST,
) -> tuple[bytes, dict]:
    if not mod.payload_file:
        raise ValueError(f"{mod.title} does not have a directly executable RAM-only payload.")
    manifest = load_payload_manifest(manifest_path)
    meta = manifest.get(mod.payload_file)
    if meta is None:
        raise ValueError(f"{mod.payload_file} is not pinned in {manifest_path}")
    so_path = payload_dir / mod.payload_file
    chk = verify_elf_payload(so_path, expected_sha=str(meta["sha256"]))
    return so_path.read_bytes(), {
        "file": chk.file,
        "size": chk.size,
        "sha256": chk.sha256,
        "dt_init": chk.dt_init,
    }


def run_single_mod(
    mod_id: str,
    report: Report = _noop,
    *,
    channel_factory: ChannelFactory = LiveJiritsuSession,
    payload_dir: Path = BUNDLED_PAYLOADS,
    manifest_path: Path = BUNDLED_MANIFEST,
    runs_dir: Path = RAM_RUNS,
    workspace_id: str = DEFAULT_WORKSPACE_ID,
    body_id: str = "a6700",
    state_path: Path | None = None,
) -> dict:
    """Validate and execute one RAM-only mod or read-only probe over the built-in Jiritsu channel."""
    ensure_workspace()
    mod = get_mod(mod_id)
    blob, meta = _resolve_verified_blob(mod, payload_dir=payload_dir, manifest_path=manifest_path)
    report(f"[PREFLIGHT] Verified {meta['file']} ({meta['size']:,} B, sha256={meta['sha256'][:16]}...)")
    report(f"Connecting to camera for: {mod.title}...")

    with channel_factory() as ch:
        stale = [fn for fn in ALLOWED_CHANNEL_FILES if ch.read(fn, missing=True) is not None]
        if stale:
            raise RuntimeError(
                f"Leftover files found in /tmp/jiritsu/: {stale}. Run 'Clean Channel' first."
            )
        try:
            raw_res, _ = ch.run_module(
                blob=blob,
                stage_name=STAGE_NAME,
                out_name=RESULT_NAME,
                trigger_name=TRIGGER_NAME,
                force=False,
            )
            text = raw_res.decode("utf-8", "replace") if raw_res else "(empty report)"
            log_path = _save_report(mod.id, text, runs_dir=runs_dir)
            report(f"[OK] Saved camera report to {log_path}")
            for line in text.splitlines():
                if line.strip():
                    report(f"  {line}")
            hints = parse_recovery_hints(text)
            for h in hints:
                report(f"[HINT] {h}")
            ok = _report_succeeded(text, mod.mode)
        finally:
            _cleanup_channel(ch, report)

    state_kwargs = {"workspace_id": workspace_id, "body_id": body_id}
    if state_path is not None:
        state_kwargs["state_path"] = state_path
    record_mod_run(mod.id, mode=mod.mode, ok=ok, report_path=str(log_path), summary=text.splitlines()[0] if text else "", **state_kwargs)
    return {
        "ok": ok,
        "mod_id": mod.id,
        "title": mod.title,
        "mode": mod.mode,
        "report_path": str(log_path),
        "report_text": text,
        "hints": hints,
    }


def run_combo_preset(
    combo_id: str,
    report: Report = _noop,
    *,
    channel_factory: ChannelFactory = LiveJiritsuSession,
    payload_dir: Path = BUNDLED_PAYLOADS,
    manifest_path: Path = BUNDLED_MANIFEST,
    runs_dir: Path = RAM_RUNS,
    workspace_id: str = DEFAULT_WORKSPACE_ID,
    body_id: str = "a6700",
    state_path: Path | None = None,
) -> dict:
    """Execute a 1-plug multi-mod combo inside ONE single USB session."""
    ensure_workspace()
    preset: ComboPreset = get_combo(combo_id)
    prepared: list[tuple[ModItem, bytes, dict]] = []
    for mid in preset.mod_ids:
        mod = get_mod(mid)
        blob, meta = _resolve_verified_blob(mod, payload_dir=payload_dir, manifest_path=manifest_path)
        report(f"[PREFLIGHT] {mod.title} -> {meta['file']} ({meta['size']:,} B, sha256={meta['sha256'][:12]}...)")
        prepared.append((mod, blob, meta))

    report(f"Starting 1-plug combo '{preset.title}' ({len(prepared)} modules, ~{preset.estimated_seconds}s). Do not unplug!")
    step_results: list[dict] = []
    all_ok = True

    with channel_factory() as ch:
        stale = [fn for fn in ALLOWED_CHANNEL_FILES if ch.read(fn, missing=True) is not None]
        if stale:
            raise RuntimeError(
                f"Leftover files found in /tmp/jiritsu/: {stale}. Run 'Clean Channel' first."
            )
        try:
            for idx, (mod, blob, _meta) in enumerate(prepared, start=1):
                report(f"=== [{idx}/{len(prepared)}] {mod.title} ===")
                raw_res, _ = ch.run_module(
                    blob=blob,
                    stage_name=STAGE_NAME,
                    out_name=RESULT_NAME,
                    trigger_name=TRIGGER_NAME,
                    force=False,
                )
                text = raw_res.decode("utf-8", "replace") if raw_res else "(empty report)"
                log_path = _save_report(f"{preset.id}_{idx}_{mod.id}", text, runs_dir=runs_dir)
                hints = parse_recovery_hints(text)
                ok = _report_succeeded(text, mod.mode)
                all_ok = all_ok and ok
                step_results.append(
                    {
                        "mod_id": mod.id,
                        "title": mod.title,
                        "ok": ok,
                        "report_path": str(log_path),
                        "hints": hints,
                    }
                )
                state_kwargs = {"workspace_id": workspace_id, "body_id": body_id}
                if state_path is not None:
                    state_kwargs["state_path"] = state_path
                record_mod_run(mod.id, mode=mod.mode, ok=ok, report_path=str(log_path), **state_kwargs)
                for h in hints:
                    report(f"[HINT] {h}")
                _cleanup_channel(ch, report)
                if not ok:
                    report(f"[STOP] Halting remaining combo steps because {mod.title} did not report OK.")
                    break
        finally:
            _cleanup_channel(ch, report)

    return {
        "ok": all_ok and len(step_results) == len(prepared),
        "combo_id": preset.id,
        "title": preset.title,
        "steps": step_results,
    }
