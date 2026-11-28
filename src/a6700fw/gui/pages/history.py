"""Activity & Logs — full append-only audit trail plus saved RAM session reports."""
from __future__ import annotations

from PySide6.QtGui import QColor
from PySide6.QtWidgets import QAbstractItemView, QHeaderView, QTableWidget, QTableWidgetItem

from a6700fw.gui.pages.base import Page
from a6700fw.gui.theme import CORAL, EMERALD
from a6700fw.gui.widgets import button, label, local_time, open_path, row
from a6700fw.history import read_events
from a6700fw.paths import HISTORY_LOG, RAM_RUNS, ROOT

COLS = ("Time", "Actor", "Action", "Result", "Detail")
HISTORY_NOTES = ROOT / "2026-11-23_PROJECT_HISTORY.md"


class HistoryPage(Page):
    key = "history"
    nav_label = "Activity & Logs"
    title = "Activity & Camera Reports"
    lede = "Every action from AlphaDeck GUI, CLI, and agent sessions (workspace/history.jsonl), newest first."

    def __init__(self, ctx) -> None:
        super().__init__(ctx)
        self.body.addLayout(
            row(
                button("Refresh", self.refresh, variant="sky"),
                button("Open RAM Reports Folder", lambda: open_path(RAM_RUNS)),
                button("Open Raw history.jsonl", lambda: open_path(HISTORY_LOG)),
                button("Open Project History Notes", lambda: open_path(HISTORY_NOTES)),
            )
        )
        self.count = label("", "Muted")
        self.body.addWidget(self.count)
        self.table = QTableWidget(0, len(COLS))
        self.table.setHorizontalHeaderLabels(COLS)
        self.table.verticalHeader().setVisible(False)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        self.table.horizontalHeader().setStretchLastSection(True)
        self.table.setMinimumHeight(460)
        self.body.addWidget(self.table)

    def refresh(self) -> None:
        events = read_events()
        self.count.setText(f"{len(events)} recorded events")
        self.table.setRowCount(len(events))
        for i, e in enumerate(events):
            detail = e.get("detail") or e.get("command") or ""
            ok = bool(e.get("ok"))
            values = (local_time(e["utc"]), e["actor"], e["action"], "OK" if ok else "FAILED", detail)
            for c, value in enumerate(values):
                item = QTableWidgetItem(value)
                if c == 3:
                    item.setForeground(QColor(EMERALD if ok else CORAL))
                item.setToolTip(detail)
                self.table.setItem(i, c, item)
