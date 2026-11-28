from PySide6.QtWidgets import QMessageBox, QVBoxLayout

from a6700fw.actions import offline_check, restore_working_copy
from a6700fw.feature_catalog import PREFLIGHT_NEEDLES
from a6700fw.gui.pages.base import Page
from a6700fw.gui.widgets import button, label, local_time, open_path, row, section
from a6700fw.mod_preflight import run_preflight
from a6700fw.paths import BACKUP_BODYDATA, SNAPSHOTS, WORK_BODYDATA
from a6700fw.progress import load_progress

FEATURE_LABELS = {
    "shutter_when_power_off": "Shutter When Power Off",
    "flexible_exposure": "Flexible Exposure",
    "fl2_fl3_creative_look": "FL2 / FL3 Creative Looks",
    "ftp_transfer": "FTP transfer",
    "electronic_shutter_sound": "Electronic shutter sound",
    "cine_ei_research_only": "Cine EI (experimental tools only)",
    "open_gate_risky": "Open Gate (not ready)",
}


class FirmwarePage(Page):
    key = "firmware"
    nav_label = "Firmware"
    title = "Firmware file"
    lede = "Offline checks on BODYDATA.DAT (Sony FW 2.00). Nothing here touches the camera."

    def __init__(self, ctx) -> None:
        super().__init__(ctx)
        self.body.addWidget(
            label(
                f"Working copy: {WORK_BODYDATA.name}  ·  Virgin backup: backup\\{BACKUP_BODYDATA.name} (never written). "
                "The check confirms the working copy still matches the backup, decrypts the header, "
                "and looks for the dormant features unlock tools switch on. Takes about 20 seconds.",
                "Muted",
            )
        )
        self.run_btn = button("Run offline check", self._run_check, primary=True)
        self.body.addLayout(
            row(
                self.run_btn,
                button("Full decrypt (~900 MB)…", self._full_decrypt),
                button("Restore working copy…", self._restore),
                button("Open snapshots", lambda: open_path(SNAPSHOTS)),
            )
        )
        self.status = label("", "Muted")
        self.body.addWidget(self.status)
        self.body.addWidget(section("Features found in this firmware"))
        self.features_lay = QVBoxLayout()
        self.body.addLayout(self.features_lay)
        self.body.addStretch()
        self._last: dict | None = None

    def refresh(self) -> None:
        entry = load_progress().get("offline_verified")
        if entry:
            self.status.setText(f"Last passed {local_time(entry['at'])} by {entry['by']} — {entry['note']}")
        else:
            self.status.setText("Not verified yet.")
        self.clear(self.features_lay)
        found = (self._last or {}).get("mod_preflight", {}).get("features_found")
        if found is None:
            self.features_lay.addWidget(label("Run the check to list features.", "Muted"))
            return
        for key in PREFLIGHT_NEEDLES:
            hit = key in found
            self.features_lay.addWidget(
                label(f"{'✓' if hit else '–'}  {FEATURE_LABELS.get(key, key)}", "StepDone" if hit else "StepTodo")
            )

    def _run_check(self) -> None:
        self.run_btn.setEnabled(False)

        def done(result: dict) -> None:
            self._last = result
            self.run_btn.setEnabled(True)
            self.ctx.refresh_all()

        self.ctx.runner.run(
            "Offline firmware check",
            lambda report: offline_check(self.ctx.actor, report),
            on_done=done,
            on_error=lambda _: self.run_btn.setEnabled(True),
            summarize=lambda r: (
                r["ok"],
                f"FW {r['decrypt_probe']['udtrfirm_version']}, "
                f"{r['mod_preflight']['powerful6700_core_features_matched']}/5 features, "
                f"backup match {r['integrity']['work_matches_backup']}",
            ),
        )

    def _full_decrypt(self) -> None:
        answer = QMessageBox.question(
            self,
            "Full decrypt",
            "Writes a ~900 MB decrypted image into workspace/snapshots and scans it. Continue?",
        )
        if answer != QMessageBox.StandardButton.Yes:
            return
        self.ctx.runner.run(
            "Full firmware decrypt + scan",
            lambda report: run_preflight(full_tar_scan=True),
            on_done=lambda _: self.ctx.refresh_all(),
            summarize=lambda r: (True, f"{r['powerful6700_core_features_matched']}/5 features"),
        )

    def _restore(self) -> None:
        answer = QMessageBox.question(
            self,
            "Restore working copy",
            "Overwrite BODYDATA.DAT with backup/BODYDATA.DAT? The backup itself is not changed.",
        )
        if answer != QMessageBox.StandardButton.Yes:
            return
        self.ctx.runner.run(
            "Restore BODYDATA.DAT from backup",
            lambda report: restore_working_copy(),
            on_done=lambda _: self.ctx.refresh_all(),
            summarize=lambda r: (r["work_matches_backup"], "working copy matches backup"),
        )