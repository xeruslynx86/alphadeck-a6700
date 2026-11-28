"""GitHub Radar — track all open-source Sony a6700 / FX30 mod repos and keep local mirrors fresh."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor
from PySide6.QtWidgets import QAbstractItemView, QHeaderView, QTableWidget, QTableWidgetItem

from a6700fw.actions import check_developments, mirror_tracked
from a6700fw.github_api import has_token
from a6700fw.github_radar import last_result, mark_seen
from a6700fw.gui.pages.add_repo import AddRepoDialog
from a6700fw.gui.pages.base import Page
from a6700fw.gui.theme import CORAL, MUTED, SKY
from a6700fw.gui.widgets import STATUS_TEXT, button, label, local_time, open_path, open_url, row, section
from a6700fw.history import log_event
from a6700fw.paths import ROOT
from a6700fw.registry import CATEGORIES

TRACKED_COLS = ("Name", "Category", "Latest release", "Last push", "Status")
FOUND_COLS = ("Repository", "Last push", "Stars", "Description")
ROLE_COLOR = {"Warn": CORAL, "Accent": SKY, "Muted": MUTED}


def _table(cols: tuple[str, ...]) -> QTableWidget:
    table = QTableWidget(0, len(cols))
    table.setHorizontalHeaderLabels(cols)
    table.verticalHeader().setVisible(False)
    table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
    table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
    table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
    table.horizontalHeader().setStretchLastSection(True)
    table.setMinimumHeight(250)
    return table


def _category_rank(r: dict) -> int:
    category = r.get("category", "")
    return CATEGORIES.index(category) if category in CATEGORIES else len(CATEGORIES)


def _cell(text: str, role: str = "") -> QTableWidgetItem:
    item = QTableWidgetItem(text)
    if role in ROLE_COLOR:
        item.setForeground(QColor(ROLE_COLOR[role]))
    return item


class UpdatesPage(Page):
    key = "updates"
    nav_label = "GitHub Radar"
    title = "GitHub Radar & Local Mirrors"
    lede = "Credits & tracks the upstream Sony Alpha open-source repos whose engines, payloads, and research make AlphaDeck possible."

    def __init__(self, ctx) -> None:
        super().__init__(ctx)
        self.check_btn = button("Check Updates + Mirror All", lambda: self._check(True, mirror=True), primary=True)
        self.body.addLayout(
            row(
                self.check_btn,
                button("Quick Check", lambda: self._check(False, mirror=False), variant="sky"),
                button("Mark all seen", self._mark_seen),
                button("Track repo...", lambda: self._add()),
                button("Open tools/sources", lambda: open_path(ROOT / "tools" / "sources")),
            )
        )
        token = (
            "GITHUB_TOKEN active (5,000 API calls/hr)."
            if has_token()
            else "No GITHUB_TOKEN set: unauthenticated GitHub limit (60 calls/hr, cached 1 hr)."
        )
        self.meta = label("", "Muted")
        self.body.addWidget(self.meta)
        self.body.addWidget(label(token, "Muted"))

        self.body.addWidget(section("Tracked open-source repositories"))
        self.tracked = _table(TRACKED_COLS)
        self.tracked.cellDoubleClicked.connect(lambda r, _c: self._open_row(self.tracked, r))
        self.body.addWidget(self.tracked)
        self.body.addWidget(label("Double-click any row to open the repository on GitHub.", "CardSub"))

        self.body.addWidget(section("Discovered on GitHub (not yet tracked)"))
        self.found = _table(FOUND_COLS)
        self.found.cellDoubleClicked.connect(lambda r, _c: self._open_row(self.found, r))
        self.body.addWidget(self.found)
        self.body.addLayout(row(button("Track selected repo", self._track_selected, variant="sky")))
        self.body.addStretch()
        self._rows: list[dict] = []
        self._discovered: list[dict] = []

    def refresh(self) -> None:
        self._render(last_result())

    def _render(self, result: dict) -> None:
        self._rows = sorted(
            result["repos"],
            key=lambda r: (r.get("status") not in ("new_release", "new_commits", "new_repo"), _category_rank(r), r["repo"]),
        )
        self._discovered = result["discovered"]
        self.meta.setText(f"Last radar check: {local_time(result['timestamp_utc'])}  ·  {len(self._rows)} tracked repos")

        self.tracked.setRowCount(len(self._rows))
        for i, r in enumerate(self._rows):
            text, role = STATUS_TEXT.get(r.get("status", "unchecked"), ("?", "Muted"))
            release = r.get("latest_release") or "—"
            if r.get("latest_release_published"):
                release += f" ({local_time(r['latest_release_published'])})"
            values = (r.get("name", r["repo"]), r.get("category", ""), release, local_time(r.get("pushed_at")), text)
            for c, value in enumerate(values):
                item = _cell(value, role if c == 4 else "")
                item.setData(Qt.ItemDataRole.UserRole, r["repo"])
                item.setToolTip(r["repo"])
                self.tracked.setItem(i, c, item)

        self.found.setRowCount(len(self._discovered))
        for i, d in enumerate(self._discovered):
            values = (d["repo"], local_time(d.get("pushed_at")), str(d.get("stars", "")), d.get("description", ""))
            for c, value in enumerate(values):
                item = _cell(value)
                item.setData(Qt.ItemDataRole.UserRole, d["repo"])
                self.found.setItem(i, c, item)

    def _check(self, force: bool, *, mirror: bool) -> None:
        self.check_btn.setEnabled(False)

        def job(report) -> dict:
            res = check_developments(self.ctx.actor, force=force, report=report)
            if mirror:
                res["mirror"] = mirror_tracked(self.ctx.actor, report)
            return res

        def done(result: dict) -> None:
            self.check_btn.setEnabled(True)
            self._render(result)
            self.ctx.refresh_all()

        def summarize(result: dict) -> tuple[bool, str]:
            changed = [r["repo"] for r in result["repos"] if r["status"] in ("new_release", "new_commits", "new_repo")]
            extra = ""
            if "mirror" in result:
                m = result["mirror"]
                extra = f", mirrored {m.get('ok', 0)}/{m.get('total', 0)}"
            return True, f"{len(changed)} changed, {len(result['discovered'])} discovered{extra}"

        self.ctx.runner.run(
            "Check GitHub updates" + (" & mirror" if mirror else ""),
            job,
            on_done=done,
            on_error=lambda _: self.check_btn.setEnabled(True),
            summarize=summarize,
        )

    def _mark_seen(self) -> None:
        mark_seen()
        log_event(self.ctx.actor, "Mark developments as seen")
        self.refresh()
        self.ctx.refresh_all()

    def _open_row(self, table: QTableWidget, r: int) -> None:
        item = table.item(r, 0)
        if item:
            open_url(f"https://github.com/{item.data(Qt.ItemDataRole.UserRole)}")

    def _track_selected(self) -> None:
        rows = {i.row() for i in self.found.selectedItems()}
        if not rows:
            return
        found = self._discovered[min(rows)]
        self._add(found["repo"], found.get("description", ""))

    def _add(self, repo: str = "", description: str = "") -> None:
        dialog = AddRepoDialog(self, repo=repo, description=description)
        if dialog.exec() and dialog.saved_repo:
            log_event(self.ctx.actor, "Track repository", detail=dialog.saved_repo)
            self.ctx.refresh_all()
