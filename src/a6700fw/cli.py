import argparse
import json
import shlex
import sys

from a6700fw import __version__, cineei
from a6700fw.actions import check_developments, mirror_tracked, offline_check, scan_camera
from a6700fw.decrypt_probe import run_and_snapshot
from a6700fw.firmware_vault import compare_a6700_and_fx30, inspect_body_firmware, list_vault_bodies
from a6700fw.history import default_actor, log_event, read_events
from a6700fw.integrity import verify_virgin_backup
from a6700fw.mod_catalog import COMBO_PRESETS, executable_mods
from a6700fw.mod_preflight import run_preflight
from a6700fw.paths import WORK_BODYDATA
from a6700fw.progress import MILESTONES, mark, next_steps
from a6700fw.ram_engine import clean_channel, dry_run_verify, run_combo_preset, run_single_mod
from a6700fw.ram_state import mark_power_cycled
from a6700fw.ufu import parse_ufu, usb_ids_from_udid
from a6700fw.usb_driver import list_sony_driver_states, run_driver_action
from a6700fw.workflow import run_onboarding


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="a6700fw", description="AlphaDeck — Sony a6700 / FX30 firmware & RAM-mod CLI")
    parser.add_argument("--version", action="version", version=__version__)
    parser.add_argument("--actor", default=default_actor("CLI"), help="Name recorded in workspace/history.jsonl")
    sub = parser.add_subparsers(dest="cmd", required=True)

    sub.add_parser("next", help="Show the onboarding checklist and the next step")
    sub.add_parser("dry-run", help="Verify vendored USB transport and all bundled AArch64 RAM payloads offline")
    sub.add_parser("driver-status", help="Inspect Windows SetupAPI USB driver bindings for Sony camera PIDs")
    p_drv = sub.add_parser("driver-switch", help="Switch Sony USB driver via built-in libwdi UAC helper (no Zadig)")
    p_drv.add_argument("action", choices=["prepare_camera", "stage_service", "restore_stock"])
    p_drv.add_argument("--mode", choices=["winusb", "libusb-win32", "libusbk"], default="winusb")

    p_vault = sub.add_parser("vault", help="Inspect read-only a6700 (FW 2.00) and FX30 (FW 6.01) backups")
    p_vault.add_argument("--body", choices=["a6700", "fx30", "all"], default="all")
    p_vault.add_argument("--compare", action="store_true", help="Scan & compare dormant features across a6700 & FX30")

    p_ram = sub.add_parser("ram-run", help="Run one verified RAM-only mod or read-only probe over USB")
    p_ram.add_argument("mod_id", choices=[m.id for m in executable_mods()])
    p_combo = sub.add_parser("ram-combo", help="Run a 1-plug RAM-only combo preset in one USB session")
    p_combo.add_argument("combo_id", choices=[c.id for c in COMBO_PRESETS])
    sub.add_parser("ram-clean", help="Remove any stale temporary files from /tmp/jiritsu/ on camera")
    sub.add_parser("ram-power-cycled", help="Clear tracked volatile RAM mods after a camera power cycle")

    sub.add_parser("test-offline", help="Backup compare + decrypt probe + feature preflight")
    sub.add_parser("verify-backup", help="Byte-compare BODYDATA.DAT with backup/")
    p_probe = sub.add_parser("decrypt-probe", help="Decrypt the first blocks and read the UDTRFIRM header")
    p_probe.add_argument("--blocks", type=int, default=4)
    sub.add_parser("inspect-ufu", help="List UFU chunks and accepted USB ids")
    p_pre = sub.add_parser("mod-preflight", help="Scan decrypted firmware for unlock feature strings")
    p_pre.add_argument("--full", action="store_true", help="Write the full ~900 MB FDAT and scan the tar")
    sub.add_parser("scan-usb", help="Look for the camera on USB")
    p_upd = sub.add_parser("updates", help="Check tracked repos for new releases and find untracked ones")
    p_upd.add_argument("--force", action="store_true", help="Ignore the 1 hour cache")
    p_upd.add_argument("--mirror", action="store_true", help="Download a local copy of every tracked repo and its latest release files")
    sub.add_parser("mirror", help="Download local copies of tracked repos without polling for news")
    sub.add_parser("onboard", help="Run offline check, download Powerful6700, scan USB")
    p_hist = sub.add_parser("history", help="Print recent history events")
    p_hist.add_argument("-n", type=int, default=20)
    p_mark = sub.add_parser("mark", help="Record a manual milestone (e.g. demo_done)")
    p_mark.add_argument("key", choices=[m.key for m in MILESTONES])
    p_mark.add_argument("--note", default="")
    sub.add_parser("cineei-prepare", help="Stage FireHydrant Cine EI + build its Python 3.13 env")
    sub.add_parser("cineei-selftest", help="Run the Cine EI offline self-tests (no camera)")
    sub.add_parser("cineei-ap", help="Read the camera AP fingerprint (read-only, needs camera)")
    p_ce = sub.add_parser("cineei-step", help="Run one Cine EI RAM step (needs camera)")
    p_ce.add_argument("key", choices=[s.key for s in cineei.STEPS])
    p_ce.add_argument("mode", choices=["status", "apply", "undo"])
    sub.add_parser("cineei-power-cycled", help="Record a full camera power cycle (clears applied RAM steps)")
    return parser


def _run(args: argparse.Namespace) -> tuple[object, bool]:
    match args.cmd:
        case "next":
            return next_steps(), True
        case "dry-run":
            result = dry_run_verify(print)
            return result, result["ok"]
        case "driver-status":
            return list_sony_driver_states(), True
        case "driver-switch":
            result = run_driver_action(args.action, driver_mode=args.mode, progress=print)
            return result, bool(result.get("ok"))
        case "vault":
            if args.compare:
                return compare_a6700_and_fx30(scan_features=True), True
            if args.body == "all":
                return {"bodies": list_vault_bodies()}, True
            res = inspect_body_firmware(args.body, compute_sha256=True, scan_features=False)
            return res, bool(res["header_ok"])
        case "ram-run":
            result = run_single_mod(args.mod_id, print)
            return result, result["ok"]
        case "ram-combo":
            result = run_combo_preset(args.combo_id, print)
            return result, result["ok"]
        case "ram-clean":
            result = clean_channel(print)
            return result, result["ok"]
        case "ram-power-cycled":
            return mark_power_cycled(), True
        case "test-offline":
            result = offline_check(args.actor)
            return result, result["ok"]
        case "verify-backup":
            result = verify_virgin_backup()
            return result, result["work_matches_backup"]
        case "decrypt-probe":
            return run_and_snapshot(blocks=args.blocks), True
        case "inspect-ufu":
            chunks = parse_ufu(WORK_BODYDATA)
            return {"chunks": [c.__dict__ for c in chunks], "usb_ids": usb_ids_from_udid(WORK_BODYDATA)}, True
        case "mod-preflight":
            result = run_preflight(full_tar_scan=args.full)
            return result, result["powerful6700_class_unlocks_likely_applicable"]
        case "scan-usb":
            result = scan_camera(args.actor)
            return result, result["sony_visible"]
        case "updates":
            result = check_developments(args.actor, force=args.force)
            if args.mirror:
                result["mirror"] = mirror_tracked(args.actor, print)
            return result, True
        case "mirror":
            return mirror_tracked(args.actor, print), True
        case "onboard":
            return run_onboarding(args.actor), True
        case "history":
            return read_events(args.n), True
        case "mark":
            mark(args.key, args.actor, note=args.note)
            return {"marked": args.key}, True
        case "cineei-prepare":
            return cineei.prepare_env(print), True
        case "cineei-selftest":
            result = cineei.run_selftests(print)
            return result, result["ok"]
        case "cineei-ap":
            result = cineei.ap_status(print)
            return result, result["ok"]
        case "cineei-step":
            result = cineei.run_step(args.key, args.mode, print)
            return result, result["ok"]
        case "cineei-power-cycled":
            cineei.reset_after_power_cycle()
            return {"steps_cleared": True, "ap_check_required": True}, True
    raise ValueError(f"unhandled command {args.cmd}")


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    args = _build_parser().parse_args(argv)
    command = "a6700fw " + shlex.join(argv)
    quiet = args.cmd in ("next", "history", "driver-status")
    try:
        result, ok = _run(args)
    except Exception as exc:
        if not quiet:
            log_event(args.actor, args.cmd, ok=False, detail=str(exc), command=command)
        raise
    if not quiet:
        log_event(args.actor, args.cmd, ok=ok, command=command)
    print(json.dumps(result, indent=2, ensure_ascii=False, default=str))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
