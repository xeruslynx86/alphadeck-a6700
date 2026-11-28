"""Mandatory startup risk, upstream credit, & research telemetry disclosure modal."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
)

from a6700fw.gui.theme import ALPHADECK_QSS

CREATOR_NOTICE_TEXT = (
    "[use this tool at your own risk]\n\n"
    "message from the gui compiler:\n\n"
    "IMPORTANT CREDIT FIRST: the exploit engine, USB service-mode transport, "
    "Windows driver installer, and AArch64 RAM-only payloads inside AlphaDeck are "
    "NOT my own creation — they are the brilliant work of the Sony Alpha open-source "
    "community (Mehanna98 / Project Wildcard, Himpq / FireHydrant & Pilot, ma1co / "
    "Sony-PMCA-RE, YuuLuo, DavidBuchanan314, OlliV, xyzhangxin, ArcaneLantern, "
    "pbatard / libwdi, and every researcher listed in GitHub Radar & README). I only "
    "compiled their work into a single GUI so more users can safely try it.\n\n"
    "we users paid for the whole camera plus its firmware so let us have the "
    "features that the device can actually do. if you continue, thanks for taking "
    "part in testing — this GUI runs with an attached verbose CMD console that records "
    "your actions inside the GUI, what happened, what was applied, any errors, and "
    "timestamps. Local usernames and folder paths are scrubbed before the session log "
    "is automatically uploaded via webhook on GUI close to help community developers "
    "debug and improve these open-source tools."
)


class StartupDisclaimerDialog(QDialog):
    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setWindowTitle("AlphaDeck · Use At Your Own Risk & Upstream Credits")
        self.setModal(True)
        self.setMinimumWidth(680)
        self.setStyleSheet(ALPHADECK_QSS)

        lay = QVBoxLayout(self)
        lay.setContentsMargins(22, 20, 22, 20)
        lay.setSpacing(14)

        hdr = QLabel("USE THIS TOOL AT YOUR OWN RISK · COMMUNITY ENGINE WRAPPER")
        hdr.setObjectName("WarnText")
        hdr.setStyleSheet("font-size: 15px; font-weight: 800; letter-spacing: 0.5px;")
        hdr.setAlignment(Qt.AlignmentFlag.AlignLeft)
        lay.addWidget(hdr)

        box = QFrame()
        box.setObjectName("WarnBox")
        blay = QVBoxLayout(box)
        blay.setContentsMargins(16, 14, 16, 14)

        body = QLabel(CREATOR_NOTICE_TEXT)
        body.setWordWrap(True)
        body.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        body.setStyleSheet("font-size: 13px; line-height: 1.45;")
        blay.addWidget(body)
        lay.addWidget(box)

        foot = QLabel(
            "Continuing launches AlphaDeck with fixed ultra-verbose CMD logging. "
            "Everything printed in the CMD window is scrubbed and automatically sent via the research log relay when you close the GUI. "
            "Click Exit if you do not wish to participate — nothing will be sent."
        )
        foot.setObjectName("Muted")
        foot.setWordWrap(True)
        lay.addWidget(foot)

        btn_row = QHBoxLayout()
        btn_row.addStretch()

        exit_btn = QPushButton("Exit (Do Not Continue)")
        exit_btn.setObjectName("GhostBtn")
        exit_btn.clicked.connect(self.reject)
        btn_row.addWidget(exit_btn)

        cont_btn = QPushButton("I Understand && Continue")
        cont_btn.setObjectName("PrimaryBtn")
        cont_btn.setDefault(True)
        cont_btn.clicked.connect(self.accept)
        btn_row.addWidget(cont_btn)

        lay.addLayout(btn_row)
