from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QLineEdit,
    QMessageBox,
    QVBoxLayout,
)

from a6700fw.gui.widgets import label
from a6700fw.registry import CATEGORIES, RISKS, Source, add_source


class AddRepoDialog(QDialog):
    """Adds a GitHub repo to registry/sources.json so every page picks it up."""

    def __init__(self, parent=None, *, repo: str = "", description: str = "") -> None:
        super().__init__(parent)
        self.setWindowTitle("Track a repository")
        self.setMinimumWidth(520)
        lay = QVBoxLayout(self)
        lay.addWidget(
            label(
                "New tools and research appear on the Tools and Updates pages once tracked. "
                "Fill the download fields only if the repo publishes a Windows release ZIP.",
                "Muted",
            )
        )
        form = QFormLayout()
        self.repo = QLineEdit(repo)
        self.repo.setPlaceholderText("owner/name")
        self.name = QLineEdit(repo.split("/")[-1] if repo else "")
        self.category = QComboBox()
        self.category.addItems(CATEGORIES)
        self.category.setCurrentText("research")
        self.risk = QComboBox()
        self.risk.addItems(RISKS)
        self.a6700 = QCheckBox("Built for the a6700")
        self.a6700.setChecked("6700" in (repo + description))
        self.track = QCheckBox("Watch releases (shows NEW RELEASE)")
        self.asset = QLineEdit()
        self.asset.setPlaceholderText("e.g. *Windows-x64.zip  (leave empty if nothing to download)")
        self.exe = QLineEdit()
        self.exe.setPlaceholderText("e.g. MyTool.exe  (leave empty if nothing to launch)")
        self.notes = QLineEdit(description)
        form.addRow("Repository", self.repo)
        form.addRow("Display name", self.name)
        form.addRow("Category", self.category)
        form.addRow("Risk", self.risk)
        form.addRow("", self.a6700)
        form.addRow("", self.track)
        form.addRow("Release asset", self.asset)
        form.addRow("Launch EXE", self.exe)
        form.addRow("Notes", self.notes)
        lay.addLayout(form)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(self._save)
        buttons.rejected.connect(self.reject)
        lay.addWidget(buttons)
        self.saved_repo: str | None = None

    def _save(self) -> None:
        repo = self.repo.text().strip().removeprefix("https://github.com/").strip("/")
        source = Source(
            repo=repo,
            name=self.name.text().strip() or repo,
            category=self.category.currentText(),
            risk=self.risk.currentText(),
            a6700=self.a6700.isChecked(),
            track_releases=self.track.isChecked() or bool(self.asset.text().strip()),
            windows_asset=self.asset.text().strip() or None,
            launch_exe=self.exe.text().strip() or None,
            notes=self.notes.text().strip(),
        )
        try:
            add_source(source)
        except ValueError as exc:
            QMessageBox.warning(self, "Cannot add", str(exc))
            return
        self.saved_repo = repo
        self.accept()