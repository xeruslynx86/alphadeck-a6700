import subprocess

from PySide6.QtWidgets import QInputDialog, QMessageBox, QVBoxLayout

from a6700fw.actions import scan_camera
from a6700fw.gui.pages.base import Page
from a6700fw.gui.widgets import button, label, local_time, row, section
from a6700fw.history import log_event
from a6700fw.progress import load_progress, mark
from a6700fw.registry import recommended_flasher
from a6700fw.releases import find_exe

PREP = (
    "1. Setup → Version: body must read <b>2.00</b>.",
    "2. Setup → USB → USB Connection Mode: <b>Mass Storage (MSC)</b>.",
    "3. Setup → Power Setting Option → Power Save Start Time: <b>Off</b>.",
    "4. Charged battery, and a USB-C cable that carries data (not charge-only).",
    "5. Plug the camera into this PC and switch it on.",
)
DEMO = (
    "1. Launch Powerful6700 (button below).",
    "2. Optional practice: switch to <b>演示 (Demo)</b>. It uses synthetic data only and does not talk to the camera at all.",
    "3. Switch back to camera mode, finish its prep page, connect, and press <b>检查 (Check)</b>. "
    "The first connect asks Windows for admin once, to install the WinUSB driver.",
    "4. The check is read-only: it loads a temporary reader into the camera's RAM and reads a small fixed window. "
    "It writes no firmware and no settings. If it passes, press <b>Read-only check passed</b>.",
)
UNLOCK = (
    "1. Only after a passing check: tick one feature for the first try.",
    "2. Apply and wait until the readback verification finishes. Do not unplug during this.",
    "3. Unplug USB → power off → remove the battery for at least 1 minute → power on.",
    "4. Check the new menu item on the camera (Powerful6700's result page lists where). Then press <b>I applied a feature</b>.",
    "To undo any feature later: reconnect and untick it in Powerful6700.",
)
FEATURES = (
    "Shutter When Power Off",
    "Flexible Exposure",
    "FL2 / FL3 Creative Looks",
    "Electronic shutter sound",
    "FTP transfer",
    "Custom shutter sounds",
    "Other (type in the note)",
)


class CameraPage(Page):
    key = "camera"
    nav_label = "Camera"
    title = "Camera"
    lede = "Connect the α6700, pass the read-only check, then apply unlocks one at a time."

    def __init__(self, ctx) -> None:
        super().__init__(ctx)
        self.body.addWidget(section("A. Prepare the camera"))
        for line in PREP:
            self.body.addWidget(label(line))
        self.scan_btn = button("Scan USB for the camera", self._scan, primary=True)
        self.body.addLayout(row(self.scan_btn))
        self.usb_status = label("", "Muted")
        self.body.addWidget(self.usb_status)

        self.body.addWidget(section("B. Demo practice, then the read-only check (no writes)"))
        for line in DEMO:
            self.body.addWidget(label(line))
        self.body.addLayout(
            row(button("Launch Powerful6700", self._launch), button("Read-only check passed", self._demo_done, primary=True))
        )

        self.body.addWidget(section("C. First real unlock"))
        for line in UNLOCK:
            self.body.addWidget(label(line))
        self.body.addLayout(row(button("I applied a feature…", self._unlock_done, primary=True)))

        self.body.addWidget(section("Recorded"))
        self.recorded = QVBoxLayout()
        self.body.addLayout(self.recorded)
        self.body.addStretch()

    def refresh(self) -> None:
        progress = load_progress()
        cam = progress.get("camera_seen")
        if cam:
            self.usb_status.setText(f"Last seen {local_time(cam['at'])}: {cam['note']}")
        elif not self.usb_status.text():
            self.usb_status.setText("Not seen yet.")
        self.clear(self.recorded)
        for key, text in (("camera_seen", "Camera on USB"), ("demo_done", "Read-only check"), ("first_unlock_done", "First unlock")):
            entry = progress.get(key)
            value = f"{local_time(entry['at'])} · {entry['by']}{' · ' + entry['note'] if entry['note'] else ''}" if entry else "not yet"
            self.recorded.addWidget(label(f"{text}: {value}", "StepDone" if entry else "StepTodo"))

    def _scan(self) -> None:
        self.scan_btn.setEnabled(False)

        def done(status: dict) -> None:
            self.scan_btn.setEnabled(True)
            if status["sony_visible"]:
                devices = ", ".join(f"{d['pid']} ({d['label']})" for d in status["devices"])
                self.usb_status.setText(f"Found: {devices}")
            else:
                self.usb_status.setText(
                    "No Sony device found. Check MSC mode, the cable, and that the camera is on, then scan again."
                )
            self.ctx.refresh_all()

        self.ctx.runner.run(
            "Scan USB for camera",
            lambda report: scan_camera(self.ctx.actor, report),
            on_done=done,
            on_error=lambda _: self.scan_btn.setEnabled(True),
            summarize=lambda s: (s["sony_visible"], f"{len(s['devices'])} Sony device(s)"),
        )

    def _launch(self) -> None:
        flasher = recommended_flasher()
        exe = find_exe(flasher)
        if exe is None:
            QMessageBox.warning(self, "Not installed", "Download Powerful6700 on the Tools page first.")
            self.ctx.navigate("tools")
            return
        subprocess.Popen([str(exe)], cwd=str(exe.parent))  # noqa: S603
        log_event(self.ctx.actor, f"Launch {flasher.name}", detail=str(exe))
        self.ctx.runner.log.emit(f"✔ Launched {exe}")

    def _demo_done(self) -> None:
        note, ok = QInputDialog.getText(self, "Read-only check", "Anything worth noting? (optional)")
        if not ok:
            return
        mark("demo_done", self.ctx.actor, note=note)
        log_event(self.ctx.actor, "Read-only check passed", detail=note)
        self.ctx.refresh_all()

    def _unlock_done(self) -> None:
        feature, ok = QInputDialog.getItem(self, "Applied feature", "Which feature did you apply?", FEATURES, 0, False)
        if not ok:
            return
        note, ok = QInputDialog.getText(self, "Applied feature", "Result / notes (optional)")
        if not ok:
            return
        detail = f"{feature}{': ' + note if note else ''}"
        mark("first_unlock_done", self.ctx.actor, note=detail)
        log_event(self.ctx.actor, "Applied camera feature", detail=detail)
        self.ctx.refresh_all()