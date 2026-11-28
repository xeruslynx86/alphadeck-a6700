"""FireHydrant Cine EI RAM-patch runner (research, RAM-only, reversible).

Wraps the Himpq/FireHydrant CineEI package: stage it to a space-free path, build a
Python 3.13 environment, run the offline self-tests, and drive each step as a
subprocess. Every step is RAM-only; a 10 second battery pull restores stock.
This module never writes flash and never touches backup/BODYDATA.DAT.
"""
import json
import shutil
import subprocess
import sys
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path

from a6700fw.paths import CINEEI_RUNS, CINEEI_STATE, DOWNLOADS, ensure_workspace

Report = Callable[[str], None]

# The package ships as a release asset; downloaded via the Tools registry entry.
SOURCE_PKG = DOWNLOADS / "Himpq__FireHydrant" / "CineEI" / "FireHydrant_CineEI_RAMPATCH_20261025"
# Author warns against running from a path with spaces or non-ASCII characters.
STAGE_ROOT = Path("C:/a6700cineei")
PKG_DIR = STAGE_ROOT / "pkg"
VENV_PY = STAGE_ROOT / "venv313" / "Scripts" / "python.exe"

AP_OK_PROFILES = ("A6700_2.00_STOCK", "A6700_2.00_CUSTOM56_ST_FL23")


@dataclass(frozen=True)
class Step:
    key: str
    title: str
    script: str
    apply_marker: str
    needs: tuple[str, ...] = ()
    camera_state: str = ""
    undo_state: str = ""
    optional: bool = False
    has_undo: bool = True
    has_status: bool = True
    note: str = ""

    @property
    def short(self) -> str:
        return self.title.split(" —")[0]


# Dependency chain from the package's STEP_FLOW.md: 0 → 1 → 2 → {3, 4} → 5 → {6, 7, 8}.
# Undo runs in reverse step order. 7/8 are experimental.
STEPS: tuple[Step, ...] = (
    Step("step0", "Step 0 — display baseline", "ui-baseline/cineei_ui_recover.py",
         "RECOVERY=SUCCESS_UI_REAPPLIED", has_status=False,
         note="Makes the Base ISO / exposure-index entries appear. Step 2 needs it."),
    Step("step1", "Step 1 — menu entries", "FireHydrant/scripts/cineei_step1_enable.py",
         "RESULT=OK", needs=("step0",), has_undo=False,
         note="Log shooting shows Cine EI / Cine EI Quick and they are selectable. No undo: power off to revert."),
    Step("step2", "Step 2 — support layer", "FireHydrant/scripts/cineei_step2_support_sync.py",
         "RESULT=APPLY_OK", needs=("step1",),
         note="Unblocks the Base ISO / exposure-index panel so values are not shown as '—'."),
    Step("step3", "Step 3 — HIGH baseline 2500", "FireHydrant/scripts/cineei_step3_high_anchor.py",
         "RESULT=APPLY_OK", needs=("step2",), camera_state="Cine EI + Base ISO 800 (LOW)",
         undo_state="Cine EI + Base ISO 800 (LOW)",
         note="Aligns the HIGH calculation anchor from 12800 to 2500."),
    Step("step4", "Step 4 — title Base N", "FireHydrant/scripts/cineei_step4_uifix.py",
         "RESULT=APPLY_OK", needs=("step2",),
         note="Title reads the Base ladder (800/2500) instead of the current EI."),
    Step("step5", "Step 5 — range / consistency",
         "FireHydrant/scripts/step5_consistency_fix/cineei_step5_consistency_fix.py",
         "RESULT=APPLY_OK", needs=("step3", "step4"), camera_state="Cine EI or Quick, Base LOW",
         undo_state="Cine EI + Base LOW",
         note="Fixes the EI range, HIGH reload and derived values. Steps 6-8 depend on it."),
    Step("step6", "Step 6 — ISO dial maps to EI", "FireHydrant/scripts/cineei_step6_common_iso.py",
         "RESULT=APPLY_OK", needs=("step5",), camera_state="Cine EI or Quick",
         note="The normal ISO dial drives native ISO/EI."),
    Step("step7", "Step 7 — touch EI entry (experimental)",
         "FireHydrant/test_scripts/cineei_step7_footer_touch.py",
         "RESULT=APPLY_OK", needs=("step5",), camera_state="video, Cine EI/Quick, ISO fixed (not AUTO)",
         optional=True,
         note="Author marks the drag/close behaviour as not fully closed. Skip unless experimenting."),
    Step("step8", "Step 8 — AUTO stops overriding (experimental)",
         "FireHydrant/scripts/cineei_step8_base_request.py",
         "RESULT=APPLY_OK", needs=("step5",), camera_state="video, engine idle",
         optional=True,
         note="Author marks the CP-side exposure as not fully closed. Skip unless experimenting."),
)

# step key -> (label, argv, pass marker). verify_package is global; step8 uses --check-deps.
SELFTESTS: tuple[tuple[str, tuple[str, ...], str], ...] = (
    ("package integrity", ("verify_package.py",), "RESULT=PASS"),
    ("step0", ("ui-baseline/cineei_ui_recover.py", "--self-test"), "HOST_SELF_TEST=PASS"),
    ("step2", ("FireHydrant/scripts/cineei_step2_support_sync.py", "--self-test"), "HOST_SELF_TEST=PASS"),
    ("step3", ("FireHydrant/scripts/cineei_step3_high_anchor.py", "--self-test"), "HOST_SELF_TEST=PASS"),
    ("step4", ("FireHydrant/scripts/cineei_step4_uifix.py", "--self-test"), "HOST_SELF_TEST=PASS"),
    ("step5", ("FireHydrant/scripts/step5_consistency_fix/cineei_step5_consistency_fix.py", "--self-test"),
     "HOST_SELF_TEST=PASS"),
    ("step6", ("FireHydrant/scripts/cineei_step6_common_iso.py", "--self-test"), "HOST_SELF_TEST=PASS"),
    ("step7", ("FireHydrant/test_scripts/cineei_step7_footer_touch.py", "--self-test"), "HOST_SELF_TEST=PASS"),
    ("step8", ("FireHydrant/scripts/cineei_step8_base_request.py", "--check-deps"), "TRANSPORT_IMPORT=PASS"),
)


def get_step(key: str) -> Step:
    for step in STEPS:
        if step.key == key:
            return step
    raise KeyError(key)


def package_available() -> bool:
    return (SOURCE_PKG / "verify_package.py").is_file()


def env_ready() -> bool:
    return (PKG_DIR / "verify_package.py").is_file() and VENV_PY.is_file()


def _find_python313() -> str:
    """Interpreter used to build the venv. The package requires 3.13."""
    for cmd in (["py", "-3.13", "-c", "import sys;print(sys.executable)"],
                ["python3.13", "-c", "import sys;print(sys.executable)"]):
        try:
            out = subprocess.run(cmd, capture_output=True, text=True, timeout=20)  # noqa: S603
        except (OSError, subprocess.SubprocessError):
            continue
        if out.returncode == 0 and out.stdout.strip():
            return out.stdout.strip()
    raise RuntimeError("Python 3.13 not found. Install it (winget install Python.Python.3.13) and retry.")


def _run(argv: list[str], *, report: Report, tag: str, timeout: int = 1200) -> tuple[int, str]:
    ensure_workspace()
    CINEEI_RUNS.mkdir(parents=True, exist_ok=True)
    lines: list[str] = []
    proc = subprocess.Popen(  # noqa: S603
        argv, cwd=str(PKG_DIR), stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
        text=True, encoding="utf-8", errors="replace", bufsize=1,
    )
    try:
        for line in proc.stdout:  # type: ignore[union-attr]
            line = line.rstrip()
            lines.append(line)
            if line:
                report(line)
        rc = proc.wait(timeout=timeout)
    except subprocess.TimeoutExpired:
        proc.kill()
        lines.append("TIMEOUT")
        rc = 124
    stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    (CINEEI_RUNS / f"{stamp}_{tag}.log").write_text("\n".join(lines), encoding="utf-8")
    return rc, "\n".join(lines)


def prepare_env(report: Report) -> dict:
    """Stage the package to a space-free path and build a Python 3.13 venv with pyusb."""
    if not package_available():
        raise FileNotFoundError(
            "FireHydrant CineEI package is not downloaded. Tools page → FireHydrant → Download."
        )
    report(f"staging package to {PKG_DIR}")
    if PKG_DIR.exists():
        shutil.rmtree(PKG_DIR)
    PKG_DIR.parent.mkdir(parents=True, exist_ok=True)
    shutil.copytree(SOURCE_PKG, PKG_DIR)

    if not VENV_PY.is_file():
        py313 = _find_python313()
        report(f"creating Python 3.13 environment ({py313})")
        rc = subprocess.run([py313, "-m", "venv", str(VENV_PY.parents[1])],  # noqa: S603
                            capture_output=True, text=True).returncode
        if rc != 0:
            raise RuntimeError("failed to create the Python 3.13 venv")
    report("installing pyusb + libusb-package + pycryptodomex")
    rc, _ = _run([str(VENV_PY), "-m", "pip", "install", "-q", "pyusb", "libusb-package", "pycryptodomex"],
                 report=report, tag="pip", timeout=600)
    if rc != 0:
        raise RuntimeError("pip install failed in the Python 3.13 venv")
    return {"pkg": str(PKG_DIR), "python": str(VENV_PY)}


def run_selftests(report: Report) -> dict:
    """Offline checks only; no camera, no USB import. Safe to run anytime."""
    if not env_ready():
        prepare_env(report)
    results: list[dict] = []
    ok_all = True
    for label, argv, marker in SELFTESTS:
        report(f"— {label}")
        rc, text = _run([str(VENV_PY), "-B", *argv], report=report, tag=f"selftest_{label.replace(' ', '_')}")
        passed = rc == 0 and marker in text
        ok_all = ok_all and passed
        results.append({"label": label, "passed": passed})
    _save_state({"selftests_passed": ok_all, "selftests_at": _now()})
    return {"ok": ok_all, "results": results}


def ap_status(report: Report) -> dict:
    """Read-only AP fingerprint check; needs the camera connected. Writes nothing."""
    if not env_ready():
        raise RuntimeError("Prepare the environment first.")
    rc, text = _run(
        [str(VENV_PY), "-B", "FireHydrant/scripts/cineei_step2_support_sync.py", "--status", "--usb-wait", "180"],
        report=report, tag="ap_status",
    )
    profile = ""
    for line in text.splitlines():
        if line.startswith("AP_PROFILE="):
            profile = line.split("=", 1)[1].strip()
    stock_ok = profile in AP_OK_PROFILES
    state = {"ap_profile": profile, "ap_ok": stock_ok, "ap_at": _now()}
    _save_state(state)
    return {"ok": rc == 0 and stock_ok, "ap_profile": profile, "stock_or_fl23": stock_ok}


def applied_steps(state: dict | None = None) -> list[str]:
    """Steps applied since the last power cycle, in step order."""
    state = load_state() if state is None else state
    steps = state.get("steps", {})
    return [s.key for s in STEPS if steps.get(s.key, {}).get("applied")]


def can_apply(key: str, state: dict | None = None) -> tuple[bool, str]:
    state = load_state() if state is None else state
    step = get_step(key)
    if not state.get("ap_ok"):
        return False, "Run the AP fingerprint check first (needed again after every power cycle)."
    applied = applied_steps(state)
    if key in applied:
        return False, "Already applied since the last power cycle."
    missing = [get_step(n).short for n in step.needs if n not in applied]
    if missing:
        return False, f"Needs {', '.join(missing)} applied first."
    return True, ""


def can_undo(key: str, state: dict | None = None) -> tuple[bool, str]:
    state = load_state() if state is None else state
    step = get_step(key)
    applied = applied_steps(state)
    if key not in applied:
        return False, "Not applied since the last power cycle."
    if not step.has_undo:
        return False, f"{step.short} has no undo: power-cycle the camera to revert all steps."
    latest = get_step(applied[-1])
    if latest.key != key:
        if not latest.has_undo:
            return False, f"{latest.short} has no undo: power-cycle the camera to revert all steps."
        return False, f"Undo in reverse order: undo {latest.short} first."
    return True, ""


def reset_after_power_cycle() -> None:
    """A full power cycle removes every RAM step; the AP check must be redone for the new session."""
    state = load_state()
    state.update({"steps": {}, "ap_ok": False, "power_cycled_at": _now()})
    _save_state(state)


def run_step(key: str, mode: str, report: Report) -> dict:
    """mode is 'status', 'apply' or 'undo'. Camera must be connected and prepared."""
    if mode not in ("status", "apply", "undo"):
        raise ValueError(f"unknown mode {mode!r}")
    step = get_step(key)
    if mode == "status" and not step.has_status:
        raise ValueError(f"{step.title} has no read-only status mode.")
    if mode == "apply":
        allowed, why = can_apply(key)
        if not allowed:
            raise RuntimeError(why)
    if mode == "undo":
        allowed, why = can_undo(key)
        if not allowed:
            raise RuntimeError(why)
    if not env_ready():
        raise RuntimeError("Prepare the environment first.")
    argv = [str(VENV_PY), "-B", step.script, f"--{mode}"]
    if key != "step1" or mode != "apply":  # step1 --apply takes no --usb-wait
        argv += ["--usb-wait", "180"]
    rc, text = _run(argv, report=report, tag=f"{key}_{mode}")
    ok = rc == 0 and (step.apply_marker in text if mode == "apply" else "RESULT=" in text or rc == 0)
    if mode == "apply" and ok:
        _mark_step(key, applied=True)
    elif mode == "undo" and rc == 0:
        _mark_step(key, applied=False)
    return {"ok": ok, "mode": mode, "step": key, "marker_found": step.apply_marker in text}


def _now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


def load_state() -> dict:
    if not CINEEI_STATE.is_file():
        return {}
    return json.loads(CINEEI_STATE.read_text(encoding="utf-8"))


def _save_state(patch: dict) -> None:
    ensure_workspace()
    state = load_state()
    state.update(patch)
    CINEEI_STATE.write_text(json.dumps(state, indent=2, ensure_ascii=False), encoding="utf-8")


def _mark_step(key: str, *, applied: bool) -> None:
    state = load_state()
    steps = state.get("steps", {})
    steps[key] = {"applied": applied, "at": _now()}
    state["steps"] = steps
    _save_state(state)
