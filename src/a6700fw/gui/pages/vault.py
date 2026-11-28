"""Firmware Vault — read-only multi-body inspector for ILCE-6700 (FW 2.00) & ILME-FX30 (FW 6.01)."""
from __future__ import annotations

from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QAbstractItemView,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QHeaderView,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
)

from a6700fw.firmware_vault import compare_a6700_and_fx30, inspect_body_firmware, list_vault_bodies
from a6700fw.gui.pages.base import Page
from a6700fw.gui.theme import CORAL, EMERALD, MUTED
from a6700fw.gui.widgets import button, label, open_path, pill, row, section
from a6700fw.paths import BACKUP_DIR, SNAPSHOTS
from a6700fw.payload_verify import verify_all_bundled_payloads


def _fmt_mb(size_bytes: int) -> str:
    return f"{size_bytes / (1024 * 1024):.1f} MB ({size_bytes:,} B)"


class FirmwareVaultPage(Page):
    key = "vault"
    nav_label = "Firmware Vault"
    title = "Firmware Vault (a6700 + FX30)"
    lede = "Strictly read-only inspection of virgin backups under backup/. Never writes to backup/."

    def __init__(self, ctx) -> None:
        super().__init__(ctx)
        self._probes: dict[str, dict] = {}
        self._compare: dict | None = None
        self._payloads: dict = verify_all_bundled_payloads()

        self.body.addLayout(
            row(
                button("Probe a6700 (2.00)", lambda: self._probe("a6700"), primary=True),
                button("Probe FX30 (6.01)", lambda: self._probe("fx30"), variant="sky"),
                button("Compare a6700 vs FX30", self._compare_both),
                button("Verify Payloads", self._verify_payloads),
                button("backup/", lambda: open_path(BACKUP_DIR)),
                button("snapshots/", lambda: open_path(SNAPSHOTS)),
            )
        )

        self.vault_grid = QGridLayout()
        self.vault_grid.setSpacing(10)
        self.body.addLayout(self.vault_grid)

        self.body.addWidget(section("Cross-Body Dormant Feature Comparison (a6700 2.00 vs FX30 6.01)"))
        self.cmp_hint = label("Click 'Compare a6700 vs FX30 Features' to scan both decrypted images read-only (~20s).", "Muted")
        self.body.addWidget(self.cmp_hint)
        self.cmp_table = QTableWidget(0, 4)
        self.cmp_table.setHorizontalHeaderLabels(("Feature Domain", "a6700 FW 2.00", "FX30 FW 6.01", "Shared"))
        self.cmp_table.verticalHeader().setVisible(False)
        self.cmp_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.cmp_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        self.cmp_table.horizontalHeader().setStretchLastSection(True)
        self.cmp_table.setFixedHeight(230)
        self.body.addWidget(self.cmp_table)

        self.body.addWidget(section("Bundled Self-Contained RAM-Only Payloads (assets/payloads/)"))
        self.pay_table = QTableWidget(0, 5)
        self.pay_table.setHorizontalHeaderLabels(("Payload File", "Size", "DT_INIT", "SHA-256 (pinned)", "Status"))
        self.pay_table.verticalHeader().setVisible(False)
        self.pay_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.pay_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        self.pay_table.horizontalHeader().setStretchLastSection(True)
        self.pay_table.setFixedHeight(260)
        self.body.addWidget(self.pay_table)
        self.body.addStretch()

    def refresh(self) -> None:
        self.clear(self.vault_grid)
        for idx, info in enumerate(list_vault_bodies()):
            self.vault_grid.addWidget(self._body_card(info), 0, idx)

        # Render comparison table if available
        matrix = (self._compare or {}).get("matrix", [])
        self.cmp_table.setRowCount(len(matrix))
        for r, m in enumerate(matrix):
            vals = (
                m["feature"],
                "Present ✓" if m["in_a6700"] else "—",
                "Present ✓" if m["in_fx30"] else "—",
                "Shared ✓" if m["shared"] else "—",
            )
            for c, val in enumerate(vals):
                it = QTableWidgetItem(val)
                if "✓" in val:
                    it.setForeground(QColor(EMERALD))
                else:
                    it.setForeground(QColor(MUTED))
                self.cmp_table.setItem(r, c, it)

        # Render payload verification table
        checks = self._payloads.get("checks", [])
        self.pay_table.setRowCount(len(checks))
        for r, chk in enumerate(checks):
            vals = (
                chk["file"],
                f"{chk['size']:,} B",
                chk["dt_init"] or "—",
                chk["sha256"][:24] + "..." if chk["sha256"] else "—",
                "PASS · 0 flash paths" if chk["ok"] else f"FAIL: {chk['error']}",
            )
            for c, val in enumerate(vals):
                it = QTableWidgetItem(val)
                if c == 4:
                    it.setForeground(QColor(EMERALD if chk["ok"] else CORAL))
                self.pay_table.setItem(r, c, it)

    def _body_card(self, info: dict) -> QFrame:
        frame = QFrame()
        frame.setObjectName("VaultCard")
        lay = QVBoxLayout(frame)
        lay.setContentsMargins(14, 12, 14, 12)
        lay.setSpacing(5)

        head = QHBoxLayout()
        head.addWidget(label(info["display_name"], "ModTitle"))
        head.addStretch()
        if info["exists"]:
            head.addWidget(pill("READ-ONLY VAULT ✓", "Good"))
        else:
            head.addWidget(pill("MISSING", "Warn"))
        lay.addLayout(head)

        lay.addWidget(label(f"Role: {info['role']}  ·  Expected FW {info['expected_version']}  ·  USB MSC 054C:{info['msc_pid']}", "Muted"))
        lay.addWidget(label(f"File: {info['path']}", "Mono"))
        lay.addWidget(label(f"Size: {_fmt_mb(info['byte_size']) if info['exists'] else 'not found'}", "Mono"))

        probed = self._probes.get(info["body_id"])
        if probed:
            p = probed["probe"]
            lay.addWidget(
                label(
                    f"Verified FW {p['udtrfirm_version']}  ·  Model {p['model_id']}  ·  "
                    f"Magic {'OK' if probed['header_ok'] else 'BAD'}",
                    "Good" if probed["header_ok"] and probed["version_matches_expected"] else "Warn",
                )
            )
            if probed.get("sha256"):
                lay.addWidget(label(f"SHA-256: {probed['sha256']}", "Mono"))
        return frame

    def _probe(self, body_id: str) -> None:
        def done(res: dict) -> None:
            self._probes[body_id] = res
            self.refresh()

        self.ctx.runner.run(
            f"Vault probe ({body_id})",
            lambda report: inspect_body_firmware(body_id, compute_sha256=True, scan_features=False),
            on_done=done,
            summarize=lambda r: (
                r["header_ok"],
                f"FW {r['probe']['udtrfirm_version']} ({r['probe']['model_id']}) sha={r['sha256'][:12]}...",
            ),
        )

    def _compare_both(self) -> None:
        def done(res: dict) -> None:
            self._compare = res
            self._probes["a6700"] = res["a6700"]
            self._probes["fx30"] = res["fx30"]
            self.cmp_hint.setText(f"Compared read-only · snapshot saved to {res['snapshot_path']}")
            self.refresh()

        self.ctx.runner.run(
            "Compare a6700 FW 2.00 vs FX30 FW 6.01",
            lambda report: compare_a6700_and_fx30(scan_features=True),
            on_done=done,
            summarize=lambda r: (True, f"{len(r['shared_features'])} shared feature domains"),
        )

    def _verify_payloads(self) -> None:
        self._payloads = verify_all_bundled_payloads()
        self.ctx.runner.log.emit(
            f"✔ Verified {self._payloads['verified']}/{self._payloads['total']} bundled payloads offline."
        )
        self.refresh()
