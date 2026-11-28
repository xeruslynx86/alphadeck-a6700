"""Operations shared by the GUI and CLI. Each one updates onboarding progress on success."""
import shutil
from collections.abc import Callable

from a6700fw.decrypt_probe import run_and_snapshot
from a6700fw.github_radar import check_updates
from a6700fw.integrity import verify_virgin_backup
from a6700fw.mod_preflight import run_preflight
from a6700fw.paths import BACKUP_BODYDATA, WORK_BODYDATA
from a6700fw.progress import mark
from a6700fw.registry import get_source
from a6700fw.mirror import mirror_all
from a6700fw.releases import download_and_extract
from a6700fw.usb_probe import camera_preflight_status

Report = Callable[[str], None]


def _noop(_: str) -> None:
    pass


def offline_check(actor: str, report: Report = _noop) -> dict:
    report("comparing BODYDATA.DAT with backup/BODYDATA.DAT (1 GB)")
    integrity = verify_virgin_backup()
    report("decrypting header")
    probe = run_and_snapshot(blocks=8)
    report("scanning ~512 MB of decrypted firmware for unlock features")
    preflight = run_preflight(full_tar_scan=False)
    ok = bool(
        integrity["work_matches_backup"]
        and probe["header_magic_ok"]
        and probe["udtrfirm_version"] == "2.00"
        and preflight["powerful6700_class_unlocks_likely_applicable"]
    )
    if ok:
        mark("offline_verified", actor, note=f"FW {probe['udtrfirm_version']}, {preflight['powerful6700_core_features_matched']}/5 features")
    return {"ok": ok, "integrity": integrity, "decrypt_probe": probe, "mod_preflight": preflight}


def download_tool(repo: str, actor: str, report: Report = _noop) -> dict:
    source = get_source(repo)
    if source is None:
        raise LookupError(f"{repo} is not in registry/sources.json")
    result = download_and_extract(source, report=report)
    if source.recommended and source.category == "flasher":
        mark("tool_downloaded", actor, note=f"{source.name} {result['tag']}")
    return result


def scan_camera(actor: str, report: Report = _noop) -> dict:
    report("listing USB devices with Sony vendor id 054C")
    status = camera_preflight_status()
    if status["sony_visible"]:
        mark("camera_seen", actor, note=", ".join(f"{d['pid']} {d['label']}" for d in status["devices"]))
    return status


def mirror_tracked(actor: str, report: Report = _noop) -> dict:
    """Download source snapshots and latest release files for every tracked repo."""
    del actor
    return mirror_all(report)


def check_developments(actor: str, *, force: bool = False, report: Report = _noop) -> dict:
    result = check_updates(force=force, report=report)
    new = [r["repo"] for r in result["repos"] if r["status"] in ("new_release", "new_commits", "new_repo")]
    mark("updates_checked", actor, note=f"{len(new)} changed, {len(result['discovered'])} untracked found")
    return result


def restore_working_copy() -> dict:
    """Overwrite BODYDATA.DAT with the virgin backup (never the other way round)."""
    shutil.copyfile(BACKUP_BODYDATA, WORK_BODYDATA)
    return verify_virgin_backup()