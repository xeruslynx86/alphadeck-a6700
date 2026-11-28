"""Startup safety gate: one warning per page, no close button, click through to mod."""
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QDialog, QFrame, QHBoxLayout, QVBoxLayout

from a6700fw.gui.widgets import button, label, pill

PAGES: tuple[tuple[str, str], ...] = (
    ("Before you touch the camera",
     "This hub drives <b>experimental, unofficial</b> firmware mods. They can brick the camera and "
     "may void the warranty. You run them at your own risk.<br><br>"
     "The safeguards: the virgin firmware at <b>backup\\BODYDATA.DAT</b> is never written, and the "
     "safe path begins with steps that write nothing: Powerful6700 <b>demo mode</b> (practice, never touches the "
     "camera) and its <b>read-only check</b>. Nothing is written until you press unlock yourself."),
    ("Power — the one that bricks cameras",
     "<ul>"
     "<li>Battery <b>fully charged</b> (never below 80%), with a charged spare nearby.</li>"
     "<li>Prefer a <b>genuine Sony</b> battery — on the A7C II, mods broke third-party battery recognition.</li>"
     "<li>Power Save / auto power-off set to <b>Off</b> so the camera cannot sleep mid-write.</li>"
     "<li>Use a <b>data</b> USB-C cable, not charge-only.</li>"
     "<li>Never pull the cable or power during a write or readback.</li>"
     "</ul>"),
    ("SD card & your photos",
     "<ul>"
     "<li>Insert a card. In Mass Storage mode the camera exposes it.</li>"
     "<li><b>Back up your photos off that card first</b> — you will power-cycle a lot, and there is brick risk.</li>"
     "<li>A card freshly formatted in-camera is the safest state. The card is not the mod transport; USB is.</li>"
     "</ul>"),
    ("Firmware — and the limits of recovery",
     "<ul>"
     "<li>Body must read exactly <b>2.00</b>. Do not let it update to newer firmware — an official update wipes every mod.</li>"
     "<li><b>There is no do-it-yourself re-flash.</b> Sony's camera refuses to install the same or an older version, "
     "so the official 2.00 file cannot undo a mod. Keep <b>backup\\BODYDATA.DAT</b> anyway; the hub's offline checks use it.</li>"
     "<li>If the camera stops booting <b>and</b> stops connecting over USB, the only published hardware route (Pico) "
     "can read backups but has no verified restore. That case means Sony service.</li>"
     "<li>So the real protection is never getting there: read-only check first, one feature at a time, full battery, no retries.</li>"
     "</ul>"),
    ("Connection hygiene",
     "<ul>"
     "<li>Only one camera connected. Turn the camera's FTP function <b>off</b> if that menu exists.</li>"
     "<li>Plug <b>straight into the PC</b> — no hub or dock. If a blue USB 3 port isn't detected, use a black USB 2.0 port.</li>"
     "<li>Close every other camera tool (Imaging Edge, Capture One tethering, etc.).</li>"
     "<li>Allow the one-time Windows admin prompt that installs the WinUSB driver.</li>"
     "<li>While drivers switch, the camera may show <b>\"Please check the connected device\"</b> and the drive letter may vanish. "
     "That is normal — judge by the tool's progress, do not unplug.</li>"
     "</ul>"),
    ("During an apply — do & don't",
     "<ul>"
     "<li><b>Stop recording</b> before any apply or undo.</li>"
     "<li>Do not unplug during the readback / verify step.</li>"
     "<li>Run <b>one</b> operation at a time. Don't stack patches.</li>"
     "<li>If anything fails: <b>stop</b>. Don't click again or try another version — users who retried turned "
     "\"maybe recoverable\" into \"not recoverable\". Unplug, battery out a full minute, then a read-only check. Export the diagnostics.</li>"
     "</ul>"),
    ("What other a6700 owners ran into",
     "<ul>"
     "<li><b>Shutter When Power Off:</b> some users saw the camera power-cycle repeatedly at shutdown. A cold boot or "
     "a camera-settings reset fixed it. Not a brick.</li>"
     "<li><b>FL2/FL3:</b> needs 40–60 s after a cold boot to appear; one 0.5.0 user's camera crashed when switching to FL3.</li>"
     "<li><b>Electronic shutter sound:</b> the \"except shutter\" setting reverts after a reboot (reproduced by several users).</li>"
     "<li><b>Error 04000010:</b> leftovers from an unclean session. Close the tool, unplug, battery out, reconnect, run the check first.</li>"
     "<li><b>SD card missing in Explorer</b> after WinUSB: the driver binding, not a broken camera — reinstall that device's driver in Device Manager.</li>"
     "</ul>"),
    ("Know your undo before you apply",
     "<ul>"
     "<li>Powerful6700: reconnect and untick the feature.</li>"
     "<li>A full power cycle means: unplug USB, power off, <b>battery out at least 1 minute</b>, battery in, power on. "
     "For FireHydrant Cine EI this clears every RAM patch back to stock — your reset if the UI freezes.</li>"
     "<li>With FL2/FL3 or custom shutter sounds installed, wait 40–90 s after a cold boot before plugging USB back in.</li>"
     "<li>Selecting Cine EI in the menu writes it to flash via Sony's own code — set Log shooting back to Off / Flexible ISO before powering off.</li>"
     "</ul>"),
)


class PreflightDialog(QDialog):
    """Modal, frameless, cannot be dismissed except by clicking through to the end."""

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setObjectName("Preflight")
        self.setModal(True)
        self.setWindowFlag(Qt.WindowType.FramelessWindowHint, True)
        self.setFixedWidth(660)
        self._i = 0

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        card = QFrame()
        card.setObjectName("PreflightCard")
        lay = QVBoxLayout(card)
        lay.setContentsMargins(26, 22, 26, 22)
        lay.setSpacing(12)

        head = QHBoxLayout()
        head.addWidget(pill("SAFETY CHECK", "Warn"))
        head.addStretch()
        self.counter = label("", "Muted", wrap=False)
        head.addWidget(self.counter)
        lay.addLayout(head)

        self.title = label("", "NextTitle")
        self.body_text = label("")
        self.body_text.setMinimumHeight(190)
        self.body_text.setAlignment(Qt.AlignmentFlag.AlignTop)
        lay.addWidget(self.title)
        lay.addWidget(self.body_text, 1)

        actions = QHBoxLayout()
        self.back_btn = button("Back", self._back)
        actions.addWidget(self.back_btn)
        actions.addStretch()
        self.next_btn = button("I take the risk", self._advance, primary=True)
        actions.addWidget(self.next_btn)
        lay.addLayout(actions)
        outer.addWidget(card)
        self._render()

    def _render(self) -> None:
        title, html = PAGES[self._i]
        last = self._i == len(PAGES) - 1
        self.counter.setText(f"{self._i + 1} / {len(PAGES)}")
        self.title.setText(title)
        self.body_text.setText(html)
        self.next_btn.setText("Lets mod" if last else "I take the risk")
        self.back_btn.setVisible(self._i > 0)

    def _advance(self) -> None:
        if self._i == len(PAGES) - 1:
            self.accept()
            return
        self._i += 1
        self._render()

    def _back(self) -> None:
        if self._i > 0:
            self._i -= 1
            self._render()

    def showEvent(self, event) -> None:  # noqa: N802 - Qt override
        super().showEvent(event)
        parent = self.parentWidget()
        if parent:
            center = parent.frameGeometry().center()
            self.move(center.x() - self.width() // 2, center.y() - self.height() // 2)

    def keyPressEvent(self, event) -> None:  # noqa: N802 - Qt override
        if event.key() == Qt.Key.Key_Escape:
            event.ignore()
            return
        super().keyPressEvent(event)

    def closeEvent(self, event) -> None:  # noqa: N802 - Qt override
        # Block Alt+F4 / window-manager close; the only exit is "Lets mod".
        event.ignore()

    def reject(self) -> None:
        # No decline path: the only way out is to click through to "Lets mod".
        pass
