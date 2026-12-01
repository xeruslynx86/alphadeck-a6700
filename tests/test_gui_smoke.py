"""Headless PySide6 smoke tests for AlphaDeck GUI, disclaimer modal, radar filtering, and telemetry."""
from __future__ import annotations

import os
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication

from a6700fw.github_radar import is_excluded_repo
from a6700fw.gui.app import MainWindow
from a6700fw.gui.disclaimer import CREATOR_NOTICE_TEXT, StartupDisclaimerDialog
from a6700fw.gui.pages import PAGE_CLASSES
from a6700fw.session_logger import VerboseSessionLogger, scrub_sensitive_text
from a6700fw.telemetry import build_discord_multipart, mask_webhook_url, send_session_to_discord


def _qapp() -> QApplication:
    app = QApplication.instance()
    if app is None:
        app = QApplication([])
    return app


def test_mainwindow_renders_all_5_pages_and_navigates(tmp_path: Path) -> None:
    _qapp()
    s_log = VerboseSessionLogger(sessions_dir=tmp_path / "sessions", echo_stdout=False)
    win = MainWindow(session_logger=s_log, upload_on_close=False)
    try:
        assert len(win.pages) == len(PAGE_CLASSES) == 5
        assert set(win.pages.keys()) == {"deck", "usb", "vault", "updates", "history"}

        for key in ("deck", "usb", "vault", "updates", "history"):
            win.navigate(key)
            assert win.stack.currentWidget() is win.pages[key]
            assert win.page_title.text() == win.pages[key].title

        # Verify Mod Deck payload card shows 20/20 verified
        deck = win.pages["deck"]
        assert "20/20" in deck.c_pay.value.text()

        # Verify USB & Driver table lists all 4 allowlisted Sony PIDs
        usb_page = win.pages["usb"]
        assert usb_page.table.rowCount() == 4

        # Verify Firmware Vault payload table lists all 20 bundled payloads
        vault_page = win.pages["vault"]
        assert vault_page.pay_table.rowCount() == 20

        # Verify live console logging + verbose session capture
        win._log("smoke test message")
        assert "smoke test message" in win.log.toPlainText()
        assert s_log.log_path.is_file()
    finally:
        win.close()


def test_startup_disclaimer_dialog_instantiates_with_attribution() -> None:
    _qapp()
    dlg = StartupDisclaimerDialog()
    assert "NOT my own creation" in CREATOR_NOTICE_TEXT
    assert "Mehanna98" in CREATOR_NOTICE_TEXT
    assert "Himpq" in CREATOR_NOTICE_TEXT
    assert "ma1co" in CREATOR_NOTICE_TEXT
    dlg.close()


def test_radar_excludes_maintainer_own_repos() -> None:
    assert is_excluded_repo("xeruslynx86/a6700-dormant-lab") is True
    assert is_excluded_repo("XerusLynx86/AlphaDeck-a6700") is True
    assert is_excluded_repo("Mehanna98/Project-Wildcard-a6700") is False
    assert is_excluded_repo("Himpq/Pilot") is False


def test_session_logger_scrubs_paths_and_telemetry_queues_when_unconfigured(tmp_path: Path) -> None:
    scrubbed = scrub_sensitive_text(r"Error at C:\Users\Alice\Desktop\test.log and /home/bob/work")
    assert "Alice" not in scrubbed
    assert "bob" not in scrubbed
    assert "<USER>" in scrubbed

    s_log = VerboseSessionLogger(sessions_dir=tmp_path / "sessions", echo_stdout=False)
    s_log.emit("TEST_ACTION", "Ran dry-run check", action_id="dry_run")
    pkt = s_log.build_upload_packet(consent_accepted=True, active_mods=["open_gate_4k"])
    body, ctype, attach = build_discord_multipart(pkt)
    assert "multipart/form-data; boundary=" in ctype
    assert attach.startswith("alphadeck_session_") and attach.endswith(".log")
    assert b"AlphaDeck Research Session Report" in body
    assert b"open_gate_4k" in body

    assert mask_webhook_url("https://discord.com/api/webhooks/123456/secret_token_xyz").endswith("secret...")

    pending = tmp_path / "pending"
    res = send_session_to_discord(pkt, logger=s_log, webhook_url="", pending_dir=pending)
    assert res.ok is False
    assert Path(res.queued_path).is_file()
