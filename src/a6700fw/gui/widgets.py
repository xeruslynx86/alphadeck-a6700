"""Reusable AlphaDeck Qt UI components."""
from __future__ import annotations

import os
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from PySide6.QtCore import Qt, QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QPushButton, QSizePolicy, QVBoxLayout, QWidget

from a6700fw.gui.jobs import JobRunner

STATUS_TEXT = {
    "new_release": ("NEW RELEASE", "Warn"),
    "new_commits": ("new commits", "Accent"),
    "new_repo": ("just added", "Accent"),
    "up_to_date": ("up to date", "Muted"),
    "unchecked": ("not checked", "Muted"),
    "error": ("not found", "Warn"),
}
RISK_STYLE = {"none": "Muted", "low": "Accent", "medium": "Warn", "high": "Warn"}


@dataclass
class HubContext:
    runner: JobRunner
    actor: str
    navigate: Callable[[str], None]
    refresh_all: Callable[[], None]


def button(
    text: str,
    on_click: Callable[[], None],
    *,
    primary: bool = False,
    variant: str = "",
) -> QPushButton:
    btn = QPushButton(text)
    if variant == "sky":
        btn.setObjectName("SkyBtn")
    elif variant == "danger":
        btn.setObjectName("DangerBtn")
    else:
        btn.setObjectName("PrimaryBtn" if primary else "GhostBtn")
    btn.setCursor(Qt.CursorShape.PointingHandCursor)
    btn.clicked.connect(lambda *_: on_click())
    return btn


def label(text: str, role: str = "", *, wrap: bool = True) -> QLabel:
    lab = QLabel(text)
    if role:
        lab.setObjectName(role)
    lab.setWordWrap(wrap)
    lab.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
    return lab


def pill(text: str, role: str) -> QLabel:
    lab = QLabel(text)
    lab.setObjectName(f"Pill{role}")
    lab.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
    lab.setAlignment(Qt.AlignmentFlag.AlignCenter)
    return lab


def section(title: str) -> QLabel:
    return label(title.upper(), "SectionTitle", wrap=False)


class Card(QFrame):
    def __init__(self, caption: str) -> None:
        super().__init__()
        self.setObjectName("Card")
        lay = QVBoxLayout(self)
        lay.setContentsMargins(14, 12, 14, 12)
        lay.setSpacing(4)
        self.caption = label(caption.upper(), "CardLabel", wrap=False)
        self.value = label("—", "CardValue", wrap=False)
        self.sub = label("", "CardSub")
        lay.addWidget(self.caption)
        lay.addWidget(self.value)
        lay.addWidget(self.sub)

    def set(self, value: str, sub: str = "", *, warn: bool = False, good: bool = False) -> None:
        self.value.setText(value)
        role = "CardValueWarn" if warn else ("CardValueGood" if good else "CardValue")
        self.value.setObjectName(role)
        self.value.style().unpolish(self.value)
        self.value.style().polish(self.value)
        self.sub.setText(sub)


def row(*widgets: QWidget, stretch: bool = True, spacing: int = 8) -> QHBoxLayout:
    lay = QHBoxLayout()
    lay.setSpacing(spacing)
    for w in widgets:
        lay.addWidget(w)
    if stretch:
        lay.addStretch()
    return lay


def open_path(path: Path) -> None:
    os.startfile(path)  # noqa: S606 - Windows shell open of a local folder/file


def open_url(url: str) -> None:
    QDesktopServices.openUrl(QUrl(url))


def local_time(utc_iso: str | None) -> str:
    if not utc_iso:
        return "—"
    return datetime.fromisoformat(utc_iso.replace("Z", "+00:00")).astimezone().strftime("%Y-%m-%d %H:%M")
