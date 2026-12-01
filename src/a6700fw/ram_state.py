"""Persistence for volatile RAM mod sessions, scoped by workspace_id and body_id."""
from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path

from a6700fw.paths import DEFAULT_WORKSPACE_ID, RAM_SESSION_STATE, ensure_workspace


def _now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


def load_ram_state(
    *,
    workspace_id: str = DEFAULT_WORKSPACE_ID,
    body_id: str = "a6700",
    state_path: Path = RAM_SESSION_STATE,
) -> dict:
    """Return session state for the given workspace and camera body."""
    default = {
        "workspace_id": workspace_id,
        "body_id": body_id,
        "active_mods": [],
        "last_probe": None,
        "last_report_path": None,
        "last_dry_run": None,
        "power_cycled_at": None,
        "updated_at": None,
    }
    if not state_path.is_file():
        return default
    try:
        raw = json.loads(state_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return default
    scoped = raw.get("sessions", {}).get(f"{workspace_id}:{body_id}")
    if not isinstance(scoped, dict):
        return default
    merged = dict(default)
    merged.update(scoped)
    return merged


def _save_scoped(
    patch: dict,
    *,
    workspace_id: str = DEFAULT_WORKSPACE_ID,
    body_id: str = "a6700",
    state_path: Path = RAM_SESSION_STATE,
) -> dict:
    ensure_workspace()
    root: dict = {"sessions": {}}
    if state_path.is_file():
        try:
            loaded = json.loads(state_path.read_text(encoding="utf-8"))
            if isinstance(loaded, dict) and isinstance(loaded.get("sessions"), dict):
                root = loaded
        except (OSError, json.JSONDecodeError):
            root = {"sessions": {}}
    key = f"{workspace_id}:{body_id}"
    cur = load_ram_state(workspace_id=workspace_id, body_id=body_id, state_path=state_path)
    cur.update(patch)
    cur["workspace_id"] = workspace_id
    cur["body_id"] = body_id
    cur["updated_at"] = _now()
    root["sessions"][key] = cur
    state_path.parent.mkdir(parents=True, exist_ok=True)
    state_path.write_text(json.dumps(root, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return cur


def record_mod_run(
    mod_id: str,
    *,
    mode: str,
    ok: bool,
    report_path: str | None = None,
    summary: str = "",
    workspace_id: str = DEFAULT_WORKSPACE_ID,
    body_id: str = "a6700",
    state_path: Path = RAM_SESSION_STATE,
) -> dict:
    cur = load_ram_state(workspace_id=workspace_id, body_id=body_id, state_path=state_path)
    active = list(cur.get("active_mods", []))
    patch: dict = {"last_report_path": report_path}
    if mode == "read_only":
        patch["last_probe"] = {"mod_id": mod_id, "ok": ok, "summary": summary, "at": _now()}
    elif ok:
        if mod_id == "restore_stock_looks":
            active = [m for m in active if m not in ("fl23_looks", "fuji_8sim", "looks_pack")]
        elif mod_id == "open_gate_4k_off":
            active = [m for m in active if m != "open_gate_4k"]
        elif mod_id == "sd_bypass_off":
            active = [m for m in active if m != "sd_bypass"]
        elif mod_id == "desqueeze_13x_off":
            active = [m for m in active if m != "desqueeze_13x"]
        elif mod_id not in active:
            active.append(mod_id)
        patch["active_mods"] = active
    return _save_scoped(patch, workspace_id=workspace_id, body_id=body_id, state_path=state_path)


def record_dry_run(
    verified: int,
    total: int,
    ok: bool,
    *,
    workspace_id: str = DEFAULT_WORKSPACE_ID,
    body_id: str = "a6700",
    state_path: Path = RAM_SESSION_STATE,
) -> dict:
    return _save_scoped(
        {"last_dry_run": {"verified": verified, "total": total, "ok": ok, "at": _now()}},
        workspace_id=workspace_id,
        body_id=body_id,
        state_path=state_path,
    )


def mark_power_cycled(
    *,
    workspace_id: str = DEFAULT_WORKSPACE_ID,
    body_id: str = "a6700",
    state_path: Path = RAM_SESSION_STATE,
) -> dict:
    return _save_scoped(
        {"active_mods": [], "power_cycled_at": _now()},
        workspace_id=workspace_id,
        body_id=body_id,
        state_path=state_path,
    )
