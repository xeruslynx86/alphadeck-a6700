import subprocess

from PySide6.QtWidgets import QFrame, QHBoxLayout, QMessageBox, QVBoxLayout

from a6700fw.actions import download_tool
from a6700fw.gui.pages.add_repo import AddRepoDialog
from a6700fw.gui.pages.base import Page
from a6700fw.gui.widgets import RISK_STYLE, button, label, open_path, open_url, pill, row, section
from a6700fw.history import log_event
from a6700fw.registry import CATEGORIES, Source, category_descriptions, load_sources
from a6700fw.releases import find_exe, installed_versions, open_target

CATEGORY_TITLES = {
    "flasher": "Unlock tools",
    "experimental": "Experimental modules",
    "research": "Research",
    "companion": "Companion apps",
    "avoid": "Do not use on the a6700",
}


class ToolsPage(Page):
    key = "tools"
    nav_label = "Tools"
    title = "Tools & repositories"
    lede = "Everything tracked in registry/sources.json. Add a repo once and it shows up here and on Updates."

    def __init__(self, ctx) -> None:
        super().__init__(ctx)
        self.body.addLayout(row(button("Track a new repository…", self._add_repo, primary=True)))
        self.list_lay = QVBoxLayout()
        self.body.addLayout(self.list_lay)
        self.body.addStretch()

    def refresh(self) -> None:
        self.clear(self.list_lay)
        sources = load_sources()
        descriptions = category_descriptions()
        for category in CATEGORIES:
            group = [s for s in sources if s.category == category]
            if not group:
                continue
            self.list_lay.addWidget(section(CATEGORY_TITLES.get(category, category)))
            self.list_lay.addWidget(label(descriptions.get(category, ""), "Muted"))
            for src in sorted(group, key=lambda s: (not s.recommended, s.name.lower())):
                self.list_lay.addWidget(self._source_row(src))

    def _source_row(self, src: Source) -> QFrame:
        frame = QFrame()
        frame.setObjectName("SourceRow")
        lay = QVBoxLayout(frame)
        head = QHBoxLayout()
        head.addWidget(label(f"<b>{src.name}</b>  <span style='color:#9aa4b2'>{src.repo}</span>", wrap=False))
        if src.recommended:
            head.addWidget(pill("RECOMMENDED", "Accent"))
        if src.a6700:
            head.addWidget(pill("a6700", "Muted"))
        head.addWidget(pill(f"risk: {src.risk}", RISK_STYLE.get(src.risk, "Muted")))
        head.addStretch()
        lay.addLayout(head)
        if src.notes:
            lay.addWidget(label(src.notes, "Muted"))

        versions = installed_versions(src)
        exe = find_exe(src)
        actions = QHBoxLayout()
        if src.downloadable:
            text = "Download latest" if not (versions or exe) else "Update / re-download"
            actions.addWidget(button(text, lambda s=src: self._download(s), primary=src.recommended and not exe))
        if exe:
            actions.addWidget(button("Launch", lambda s=src: self._launch(s), primary=src.recommended))
        target = open_target(src)
        if target:
            actions.addWidget(button("Open folder", lambda t=target: open_path(t)))
        actions.addWidget(button("GitHub", lambda s=src: open_url(s.url)))
        actions.addStretch()
        if versions:
            actions.addWidget(label(f"installed: {', '.join(versions)}", "Muted", wrap=False))
        elif exe:
            actions.addWidget(label("installed", "Muted", wrap=False))
        lay.addLayout(actions)
        return frame

    def _download(self, src: Source) -> None:
        if src.risk == "high":
            answer = QMessageBox.question(
                self,
                "Experimental download",
                f"{src.name} is experimental (risk: high). Downloading is safe; installing it on the camera is not "
                "covered by this hub. Read the upstream README first. Download anyway?",
            )
            if answer != QMessageBox.StandardButton.Yes:
                return
        self.ctx.runner.run(
            f"Download {src.name}",
            lambda report: download_tool(src.repo, self.ctx.actor, report),
            on_done=lambda _: self.ctx.refresh_all(),
            summarize=lambda r: (True, f"{r['tag']} → {r['exe'] or r['folder']}"),
        )

    def _launch(self, src: Source) -> None:
        exe = find_exe(src)
        if exe is None:
            QMessageBox.warning(self, "Not installed", "Download it first.")
            return
        subprocess.Popen([str(exe)], cwd=str(exe.parent))  # noqa: S603
        log_event(self.ctx.actor, f"Launch {src.name}", detail=str(exe))
        self.ctx.runner.log.emit(f"✔ Launched {exe}")

    def _add_repo(self) -> None:
        dialog = AddRepoDialog(self)
        if dialog.exec() and dialog.saved_repo:
            log_event(self.ctx.actor, "Track repository", detail=dialog.saved_repo)
            self.ctx.refresh_all()