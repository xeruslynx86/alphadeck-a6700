"""USB & Driver page — zero-Zadig Windows USB driver inspection and switching."""
from __future__ import annotations

from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QAbstractItemView,
    QFrame,
    QHeaderView,
    QMessageBox,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
)

from a6700fw.gui.pages.base import Page
from a6700fw.gui.theme import AMBER, CORAL, EMERALD, MUTED
from a6700fw.gui.widgets import button, label, pill, row, section
from a6700fw.usb_driver import BUNDLED_WDI_SHA256, list_sony_driver_states, run_driver_action

COLS = ("Sony PID", "Camera Identity", "Present", "Registered", "Windows Driver", "Mod Access")

PREP_STEPS = (
    "1. Camera Setup -> USB -> USB Connection Mode: Mass Storage (MSC).",
    "2. Camera Setup -> Power Setting Option -> Power Save Start Time: Off.",
    "3. For Open Gate: start from a fresh battery boot and leave the mode dial on Photo/Stills before plugging USB.",
    "4. Connect with a data-capable USB-C cable and switch the camera ON.",
)


class UsbDriverPage(Page):
    key = "usb"
    nav_label = "USB & Driver"
    title = "USB & Windows Driver"
    lede = "Built-in libwdi driver switching (WinUSB, libusb-win32, Service 0336 pre-stage, and Stock USBSTOR restore). Zero Zadig needed."

    def __init__(self, ctx) -> None:
        super().__init__(ctx)

        # Action toolbar
        self.body.addLayout(
            row(
                button("Refresh", self.refresh, variant="sky"),
                button("Bind WinUSB (Recommended)", lambda: self._switch("prepare_camera", "winusb"), primary=True),
                button("Bind libusb-win32", lambda: self._switch("prepare_camera", "libusb-win32")),
                button("Pre-stage 0336", lambda: self._switch("stage_service", "winusb")),
                button("Restore Stock USB", lambda: self._switch("restore_stock", "winusb"), variant="danger"),
            )
        )

        # Helper status strip
        self.status_bar = row(stretch=True)
        self.body.addLayout(self.status_bar)

        self.body.addWidget(section("Allowlisted Sony Camera USB Identities (VID 054C)"))
        self.table = QTableWidget(0, len(COLS))
        self.table.setHorizontalHeaderLabels(COLS)
        self.table.verticalHeader().setVisible(False)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        self.table.horizontalHeader().setStretchLastSection(True)
        self.table.setFixedHeight(190)
        self.body.addWidget(self.table)

        self.body.addWidget(section("How built-in permission switching works"))
        info = QFrame()
        info.setObjectName("Card")
        ilay = QVBoxLayout(info)
        ilay.setContentsMargins(14, 12, 14, 12)
        ilay.setSpacing(6)
        ilay.addWidget(
            label(
                "This app stays unprivileged. When you click a switch button, it launches a one-shot UAC-elevated "
                "worker (`a6700fw.usb_driver_worker`) that verifies the bundled `wdi-simple.exe` SHA-256 "
                f"({BUNDLED_WDI_SHA256[:16]}...) and only allows fixed Sony VID 0x054C camera PIDs.",
                "Muted",
            )
        )
        ilay.addWidget(
            label(
                "Recommended: Bind WinUSB. Our vendored libusb-1.0 backend talks to WinUSB natively (no external "
                "DLLs, no Zadig). Need normal SD card file transfer again? Click 'Restore Stock USB (USBSTOR)' anytime.",
                "Muted",
            )
        )
        self.body.addWidget(info)

        self.body.addWidget(section("Camera USB preparation checklist"))
        prep_box = QFrame()
        prep_box.setObjectName("Card")
        play = QVBoxLayout(prep_box)
        play.setContentsMargins(14, 12, 14, 12)
        play.setSpacing(4)
        for step in PREP_STEPS:
            play.addWidget(label(step))
        self.body.addWidget(prep_box)
        self.body.addStretch()

    def refresh(self) -> None:
        st = list_sony_driver_states()
        self.clear(self.status_bar)
        self.status_bar.addWidget(
            pill("wdi-simple.exe SHA-256 pinned ✓", "Good")
            if st["wdi_available"]
            else pill("wdi-simple.exe MISSING", "Warn")
        )
        self.status_bar.addWidget(
            pill("Service 0336 WinUSB staged ✓", "Good")
            if st["service_staged_winusb"]
            else pill("Service 0336 WinUSB not staged", "Muted")
        )
        self.status_bar.addWidget(
            pill("Service 0336 libusb0 staged ✓", "Accent")
            if st["service_staged_libusb0"]
            else pill("Service 0336 libusb0 not staged", "Muted")
        )
        self.status_bar.addWidget(
            pill("RAM MODS READY", "Good")
            if st["ready_for_ram_mods"]
            else pill("NO READY CAMERA CONNECTED", "Amber")
        )
        self.status_bar.addStretch()

        devices = st.get("devices", [])
        self.table.setRowCount(len(devices))
        for r, d in enumerate(devices):
            svcs = ", ".join(d["services"]) if d["services"] else "—"
            access = "READY (libusb)" if d["libusb_ready"] else ("Stock USBSTOR" if d["stock_usbstor"] else "Unbound / Idle")
            vals = (
                d["pid_hex"],
                d["name"],
                "CONNECTED" if d["present"] else "—",
                "Yes" if d["registered"] else "No",
                svcs,
                access,
            )
            for c, val in enumerate(vals):
                item = QTableWidgetItem(val)
                if c == 2 and d["present"]:
                    item.setForeground(QColor(EMERALD))
                elif c == 5:
                    item.setForeground(QColor(EMERALD if d["libusb_ready"] else (AMBER if d["present"] else MUTED)))
                elif c == 4 and d["stock_usbstor"] and d["present"]:
                    item.setForeground(QColor(CORAL))
                self.table.setItem(r, c, item)

    def _switch(self, action: str, driver_mode: str) -> None:
        labels = {
            "prepare_camera": f"Bind {driver_mode} to connected Sony MSC camera and pre-stage Service Mode 0x0336?",
            "stage_service": f"Pre-stage Sony Service Mode 0x0336 ({driver_mode}) in Windows Driver Store?",
            "restore_stock": "Remove custom Sony libwdi drivers and restore Windows stock USBSTOR (Mass Storage)?",
        }
        ans = QMessageBox.question(
            self,
            "Windows USB Driver Switch (UAC)",
            f"{labels[action]}\n\nWindows will ask for Administrator (UAC) approval once. Your camera firmware is not touched.",
        )
        if ans != QMessageBox.StandardButton.Yes:
            return
        self.ctx.runner.run(
            f"USB driver: {action} ({driver_mode})",
            lambda report: run_driver_action(action, driver_mode=driver_mode, progress=report),
            on_done=lambda _: self.ctx.refresh_all(),
            summarize=lambda r: (bool(r.get("ok")), f"{action} complete"),
        )
