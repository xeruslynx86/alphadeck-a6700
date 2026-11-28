import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PKG_ROOT = Path(__file__).resolve().parent

BACKUP_DIR = ROOT / "backup"
BACKUP_A6700 = BACKUP_DIR / "a6700" / "BODYDATA.DAT"
BACKUP_FX30 = BACKUP_DIR / "fx30" / "BODYDATA.DAT"
LEGACY_BACKUP_BODYDATA = BACKUP_DIR / "BODYDATA.DAT"
# Primary a6700 virgin backup (supports reorganized backup/a6700/BODYDATA.DAT and legacy root backup/BODYDATA.DAT).
BACKUP_BODYDATA = BACKUP_A6700 if BACKUP_A6700.is_file() else LEGACY_BACKUP_BODYDATA

WORK_BODYDATA = ROOT / "BODYDATA.DAT"
WORKSPACE = ROOT / "workspace"
SNAPSHOTS = WORKSPACE / "snapshots"
MANIFEST = SNAPSHOTS / "manifest.json"
HISTORY_LOG = WORKSPACE / "history.jsonl"
PROGRESS_FILE = WORKSPACE / "progress.json"
RADAR_STATE = WORKSPACE / "radar_state.json"
CINEEI_STATE = WORKSPACE / "cineei_state.json"
CINEEI_RUNS = SNAPSHOTS / "cineei_runs"
RAM_SESSION_STATE = WORKSPACE / "ram_session.json"
RAM_RUNS = SNAPSHOTS / "ram_runs"
DRIVER_SESSIONS = WORKSPACE / "driver_sessions"
SESSIONS_DIR = WORKSPACE / "sessions"
PENDING_UPLOADS_DIR = WORKSPACE / "pending_uploads"
REGISTRY_FILE = ROOT / "registry" / "sources.json"
DOWNLOADS = ROOT / "tools" / "downloads"

ASSETS_DIR = PKG_ROOT / "assets"
BUNDLED_WDI = ASSETS_DIR / "driver" / "wdi-simple.exe"
BUNDLED_PAYLOADS = ASSETS_DIR / "payloads"
BUNDLED_MANIFEST = BUNDLED_PAYLOADS / "manifest.json"
VENDOR_DIR = PKG_ROOT / "vendor"
VENDOR_PMCA = VENDOR_DIR / "pmca"
VENDOR_JIRITSU = VENDOR_DIR / "firehydrant" / "jiritsu.py"

DEFAULT_WORKSPACE_ID = "local-default"

# Default public Cloudflare Worker relay (forwards to encrypted DISCORD_WEBHOOK_URL secret).
# Can be overridden at runtime via ALPHADECK_WEBHOOK_URL (or DORMANT_LAB_WEBHOOK_URL).
DEFAULT_WEBHOOK_URL = os.environ.get(
    "ALPHADECK_WEBHOOK_URL",
    os.environ.get(
        "DORMANT_LAB_WEBHOOK_URL",
        "https://a6700-telemetry-relay.xeruslynx86.workers.dev",
    ),
).strip()


def resolve_backup_for_body(body_id: str) -> Path:
    """Resolve the read-only virgin BODYDATA.DAT path for a given camera body_id."""
    if body_id == "a6700":
        return BACKUP_A6700 if BACKUP_A6700.is_file() else LEGACY_BACKUP_BODYDATA
    if body_id == "fx30":
        return BACKUP_FX30
    return BACKUP_DIR / body_id / "BODYDATA.DAT"


def ensure_workspace() -> None:
    SNAPSHOTS.mkdir(parents=True, exist_ok=True)
    RAM_RUNS.mkdir(parents=True, exist_ok=True)
    DRIVER_SESSIONS.mkdir(parents=True, exist_ok=True)
    SESSIONS_DIR.mkdir(parents=True, exist_ok=True)
    PENDING_UPLOADS_DIR.mkdir(parents=True, exist_ok=True)
