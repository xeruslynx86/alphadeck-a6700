"""AlphaDeck main window — unified self-contained Sony a6700 / FX30 mod console.

Compiles open-source Sony Alpha RE engines & payloads into a single Windows GUI,
with mandatory startup notice, fixed ultra-verbose CMD logging, and automatic
scrubbed Discord webhook session reporting on close (matching a6700-dormant-lab).
"""
from __future__ import annotations

import sys

from PySide6.QtCore import Qt
from PySide6.QtGui import QCloseEvent
from PySide6.QtWidgets import (
    QApplication,
    QDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QPlainTextEdit,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from a6700fw import __version__
from a6700fw.gui.disclaimer import StartupDisclaimerDialog
from a6700fw.gui.jobs import JobRunner
from a6700fw.gui.pages import PAGE_CLASSES
from a6700fw.gui.pages.base import Page
from a6700fw.gui.theme import ALPHADECK_QSS
from a6700fw.gui.widgets import HubContext, button, label, pill
from a6700fw.history import default_actor, log_event
from a6700fw.paths import DEFAULT_WEBHOOK_URL, ensure_workspace
from a6700fw.payload_verify import load_payload_manifest
from a6700fw.ram_state import load_ram_state
from a6700fw.session_logger import VerboseSessionLogger
from a6700fw.telemetry import flush_pending_uploads, mask_webhook_url, send_session_to_discord
from a6700fw.usb_driver import list_sony_driver_states


class MainWindow(QMainWindow):
    def __init__(
        self,
        *,
        session_logger: VerboseSessionLogger | None = None,
        upload_on_close: bool = True,
        webhook_url: str = DEFAULT_WEBHOOK_URL,
    ) -> None:
        super().__init__()
        ensure_workspace()
        self.upload_on_close = upload_on_close
        self.webhook_url = webhook_url
        self._closing_uploaded = False
        self.session_log = session_logger or VerboseSessionLogger(echo_stdout=upload_on_close)

        self.setWindowTitle(f"AlphaDeck · Sony a6700 / FX30 Community Mod Console v{__version__}")
        self.resize(1320, 860)
        self.setStyleSheet(ALPHADECK_QSS)

        self.runner = JobRunner(default_actor("GUI"))
        self.ctx = HubContext(
            runner=self.runner,
            actor=self.runner.actor,
            navigate=self.navigate,
            refresh_all=self.refresh_all,
        )

        root = QWidget()
        self.setCentralWidget(root)
        shell = QHBoxLayout(root)
        shell.setContentsMargins(0, 0, 0, 0)
        shell.setSpacing(0)
        shell.addWidget(self._build_rail())

        main = QWidget()
        main_lay = QVBoxLayout(main)
        main_lay.setContentsMargins(0, 0, 0, 0)
        main_lay.setSpacing(0)
        main_lay.addWidget(self._build_top_bar())

        self.stack = QStackedWidget()
        self.pages: dict[str, Page] = {}
        for cls in PAGE_CLASSES:
            page = cls(self.ctx)
            self.pages[page.key] = page
            self.stack.addWidget(page)
            item = QListWidgetItem(page.nav_label)
            item.setData(Qt.ItemDataRole.UserRole, page.key)
            self.nav.addItem(item)
        main_lay.addWidget(self.stack, 1)

        main_lay.addWidget(self._build_console_drawer())
        shell.addWidget(main, 1)

        self.session_log.set_sink(self._append_console_line)
        self.runner.log.connect(self._log)
        self.runner.busy_changed.connect(self._on_busy_changed)
        self.nav.currentRowChanged.connect(self._on_nav)
        self.nav.setCurrentRow(0)
        self.refresh_all()

        n_payloads = len(load_payload_manifest())
        self.session_log.emit(
            "APP_READY",
            f"AlphaDeck v{__version__} ready — community engines & {n_payloads} pinned RAM-only payloads loaded",
            actor=self.runner.actor,
            payloads=n_payloads,
            telemetry_endpoint=mask_webhook_url(self.webhook_url),
            upload_on_close=self.upload_on_close,
        )

    def _build_rail(self) -> QWidget:
        rail = QWidget()
        rail.setObjectName("Rail")
        rail.setFixedWidth(228)
        lay = QVBoxLayout(rail)
        lay.setContentsMargins(10, 16, 10, 14)
        lay.setSpacing(10)

        brand = QHBoxLayout()
        brand.setContentsMargins(6, 0, 6, 8)
        mark = QLabel("αD")
        mark.setObjectName("BrandMark")
        mark.setFixedSize(36, 36)
        mark.setAlignment(Qt.AlignmentFlag.AlignCenter)
        titles = QVBoxLayout()
        titles.setSpacing(1)
        t1 = QLabel("ALPHADECK")
        t1.setObjectName("BrandTitle")
        t2 = QLabel("a6700 · FX30 CONSOLE")
        t2.setObjectName("BrandSub")
        titles.addWidget(t1)
        titles.addWidget(t2)
        brand.addWidget(mark)
        brand.addLayout(titles)
        brand.addStretch()
        lay.addLayout(brand)

        self.nav = QListWidget()
        self.nav.setObjectName("Nav")
        lay.addWidget(self.nav, 1)

        status_card = QFrame()
        status_card.setObjectName("RailStatus")
        slay = QVBoxLayout(status_card)
        slay.setContentsMargins(10, 9, 10, 9)
        slay.setSpacing(3)
        slay.addWidget(label("CAMERA LINK", "CardLabel", wrap=False))
        self.rail_usb = label("Disconnected", "Muted")
        self.rail_drv = label("Built-in libwdi ready", "CardSub")
        slay.addWidget(self.rail_usb)
        slay.addWidget(self.rail_drv)
        lay.addWidget(status_card)

        foot = QLabel("GUI wrapper for community\nopen-source engines.\nZero-flash RAM-only.")
        foot.setObjectName("RailFoot")
        foot.setContentsMargins(6, 2, 6, 0)
        lay.addWidget(foot)
        return rail

    def _build_top_bar(self) -> QWidget:
        top = QWidget()
        top.setObjectName("TopBar")
        top.setFixedHeight(74)
        lay = QHBoxLayout(top)
        lay.setContentsMargins(26, 8, 26, 8)
        lay.setSpacing(12)

        titles = QVBoxLayout()
        titles.setSpacing(2)
        self.page_title = QLabel()
        self.page_title.setObjectName("PageTitle")
        self.page_lede = QLabel()
        self.page_lede.setObjectName("PageLede")
        titles.addWidget(self.page_title)
        titles.addWidget(self.page_lede)
        lay.addLayout(titles)
        lay.addStretch()

        self.busy = QLabel()
        self.busy.setObjectName("Busy")
        lay.addWidget(self.busy)
        lay.addWidget(pill("ZERO FLASH · RAM-ONLY", "Good"))
        lay.addWidget(pill(f"v{__version__}", "Muted"))
        return top

    def _build_console_drawer(self) -> QWidget:
        wrap = QWidget()
        wrap.setObjectName("LogBar")
        lay = QVBoxLayout(wrap)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(0)

        bar = QHBoxLayout()
        bar.setContentsMargins(14, 4, 14, 4)
        bar.addWidget(
            label("LIVE VERBOSE CMD MIRROR (ALL LINES RECORDED & AUTO-SENT ON CLOSE)", "CardLabel", wrap=False)
        )
        bar.addStretch()
        clear_btn = button("Clear View Only", self._clear_console_view)
        clear_btn.setFixedHeight(24)
        bar.addWidget(clear_btn)
        lay.addLayout(bar)

        self.log = QPlainTextEdit()
        self.log.setObjectName("Log")
        self.log.setReadOnly(True)
        self.log.setMaximumBlockCount(10000)
        self.log.setFixedHeight(145)
        lay.addWidget(self.log)
        return wrap

    def navigate(self, key: str) -> None:
        for i in range(self.nav.count()):
            if self.nav.item(i).data(Qt.ItemDataRole.UserRole) == key:
                self.nav.setCurrentRow(i)
                return

    def _on_nav(self, row_idx: int) -> None:
        if row_idx < 0:
            return
        key = self.nav.item(row_idx).data(Qt.ItemDataRole.UserRole)
        page = self.pages[key]
        self.page_title.setText(page.title)
        self.page_lede.setText(page.lede)
        self.stack.setCurrentWidget(page)
        self.session_log.emit("UI_NAV", f"Switched page to '{page.nav_label}'", page_key=key)
        page.refresh()

    def _on_busy_changed(self, busy: bool) -> None:
        self.busy.setText("WORKING..." if busy else "")
        self.session_log.emit("UI_BUSY_STATE", f"Background runner busy={busy}", busy=busy)

    def _clear_console_view(self) -> None:
        self.log.clear()
        self.session_log.emit(
            "UI_CONSOLE_CLEARED",
            "Cleared GUI console drawer view (CMD stdout & session file remain intact)",
        )

    def refresh_all(self) -> None:
        self._refresh_rail_status()
        for page in self.pages.values():
            page.refresh()

    def _refresh_rail_status(self) -> None:
        drv = list_sony_driver_states()
        if drv.get("service_present"):
            self.rail_usb.setText("Sony Service 0x0336")
            self.rail_drv.setText("Ready for RAM session")
        elif drv.get("present_msc_pids"):
            self.rail_usb.setText(f"MSC {', '.join(drv['present_msc_pids'])}")
            self.rail_drv.setText("libusb Ready ✓" if drv["ready_for_ram_mods"] else "Needs WinUSB switch")
        else:
            self.rail_usb.setText("No camera on USB")
            staged = drv["service_staged_winusb"] or drv["service_staged_libusb0"]
            self.rail_drv.setText("0336 driver staged ✓" if staged else "Built-in libwdi ready")

    def _append_console_line(self, line: str) -> None:
        self.log.appendPlainText(line)

    def _log(self, msg: str) -> None:
        level = "ERROR" if msg.startswith("ERROR") or "FAILED" in msg else "INFO"
        self.session_log.emit("GUI_EVENT", msg, level=level)

    def _finalize_and_upload_session(self) -> None:
        if self._closing_uploaded:
            return
        self._closing_uploaded = True

        self.session_log.emit("SESSION_CLOSING", "GUI closed by user — packaging full verbose CMD session report")
        active_mods = list(load_ram_state().get("active_mods", []))
        packet = self.session_log.build_upload_packet(
            consent_accepted=True,
            active_mods=active_mods,
        )
        if not self.upload_on_close:
            self.session_log.emit("TELEMETRY_SKIPPED", "upload_on_close=False (offline test mode)")
            return

        flush_pending_uploads(logger=self.session_log, webhook_url=self.webhook_url)
        send_session_to_discord(packet, logger=self.session_log, webhook_url=self.webhook_url)

    def closeEvent(self, event: QCloseEvent) -> None:
        self._finalize_and_upload_session()
        super().closeEvent(event)


def run() -> None:
    app = QApplication(sys.argv)
    ensure_workspace()
    session_log = VerboseSessionLogger(echo_stdout=True)
    session_log.emit("STARTUP_DISCLAIMER_SHOW", "Presenting mandatory risk, credit & telemetry notice to user")

    dlg = StartupDisclaimerDialog()
    if dlg.exec() != QDialog.DialogCode.Accepted:
        session_log.emit(
            "STARTUP_DISCLAIMER_DECLINED",
            "User chose Exit at startup disclaimer — closing without upload",
        )
        raise SystemExit(0)

    session_log.emit(
        "STARTUP_DISCLAIMER_ACCEPTED",
        "User accepted risk notice, upstream attribution, & fixed verbose CMD research reporting",
    )
    window = MainWindow(session_logger=session_log, upload_on_close=True)
    log_event(window.runner.actor, "Open AlphaDeck", detail=f"version {__version__}")
    window.show()
    raise SystemExit(app.exec())
