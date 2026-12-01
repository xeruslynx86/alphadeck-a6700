"""Mod Deck — self-contained RAM-only mod launcher, 1-plug combos, and read-only diagnostics."""
from __future__ import annotations

from PySide6.QtWidgets import QFrame, QGridLayout, QHBoxLayout, QMessageBox, QVBoxLayout

from a6700fw.gui.pages.base import Page
from a6700fw.gui.widgets import Card, button, label, local_time, open_path, pill, row, section
from a6700fw.history import log_event
from a6700fw.mod_catalog import COMBO_PRESETS, MOD_CATALOG, ComboPreset, ModItem
from a6700fw.paths import RAM_RUNS
from a6700fw.payload_verify import verify_all_bundled_payloads
from a6700fw.ram_engine import clean_channel, dry_run_verify, run_combo_preset, run_single_mod
from a6700fw.ram_state import load_ram_state, mark_power_cycled
from a6700fw.usb_driver import list_sony_driver_states


class ModDeckPage(Page):
    key = "deck"
    nav_label = "Mod Deck"
    title = "Mod Deck"
    lede = "Community GUI wrapper over open-source RAM-only Sony a6700 (FW 2.00) engines. Zero flash writes — battery pull restores stock."

    def __init__(self, ctx) -> None:
        super().__init__(ctx)
        self._payload_summary = verify_all_bundled_payloads()

        # Live telemetry cards
        metrics = QGridLayout()
        metrics.setSpacing(10)
        self.c_usb = Card("Camera USB")
        self.c_drv = Card("Windows USB Driver")
        self.c_pay = Card("Bundled Payloads")
        self.c_ram = Card("Active RAM Session")
        for idx, card in enumerate((self.c_usb, self.c_drv, self.c_pay, self.c_ram)):
            metrics.addWidget(card, 0, idx)
        self.body.addLayout(metrics)

        # Quick safety & diagnostic actions
        self.body.addLayout(
            row(
                button("Scan USB", self.refresh, variant="sky"),
                button("Verify Payloads", self._dry_run, variant="sky"),
                button("AP Probe (RO)", lambda: self._run_mod("probe_ro")),
                button("OG Probe (RO)", lambda: self._run_mod("og_probe_ro")),
                button("Playback Probe (RO)", lambda: self._run_mod("pb_log_ro")),
                button("De-Squeeze Probe (RO)", lambda: self._run_mod("desq_probe_ro")),
                button("Clean Channel", self._clean_channel),
                button("Power Cycled", self._power_cycled),
                button("Reports", lambda: open_path(RAM_RUNS)),
            )
        )

        # 1-Plug Combos
        self.body.addWidget(section("1-Plug RAM Combos (Single USB Session · Zero Flash)"))
        self.combo_grid = QGridLayout()
        self.combo_grid.setSpacing(10)
        self.body.addLayout(self.combo_grid)

        # Individual RAM-only mods
        self.body.addWidget(section("Individual Pure RAM-Only Mods (Zero Flash Writes)"))
        self.mod_grid = QGridLayout()
        self.mod_grid.setSpacing(10)
        self.body.addLayout(self.mod_grid)

        # Reference / Requires CP Flash Ecosystem Mods
        self.body.addWidget(section("Other Open-Source Ecosystem Mods (Transparent Status)"))
        self.eco_grid = QGridLayout()
        self.eco_grid.setSpacing(10)
        self.body.addLayout(self.eco_grid)

        self.body.addStretch()

    def refresh(self) -> None:
        drv = list_sony_driver_states()
        state = load_ram_state()
        active_mods = set(state.get("active_mods", []))

        present_msc = drv.get("present_msc_pids", [])
        if drv.get("service_present"):
            self.c_usb.set("Service 0x0336", "Camera in Sony Service Mode", good=True)
        elif present_msc:
            self.c_usb.set(", ".join(present_msc), "Sony MSC connected", good=True)
        else:
            self.c_usb.set("Not connected", "Set camera USB Mode = MSC & plug in", warn=False)

        if drv.get("ready_for_ram_mods"):
            svc_note = "0336 staged ✓" if (drv["service_staged_winusb"] or drv["service_staged_libusb0"]) else "0336 not pre-staged"
            self.c_drv.set("Ready (libusb)", svc_note, good=True)
        elif present_msc:
            self.c_drv.set("Stock USBSTOR", "Switch to WinUSB on USB & Driver tab", warn=True)
        else:
            staged = drv["service_staged_winusb"] or drv["service_staged_libusb0"]
            self.c_drv.set("0336 Staged" if staged else "Idle", "WinUSB switch built-in (no Zadig)", good=staged)

        p = self._payload_summary
        self.c_pay.set(
            f"{p['verified']}/{p['total']} Verified",
            "ELF64 AArch64 · SHA-256 · 0 flash paths" if p["ok"] else "Verification failed!",
            good=p["ok"],
            warn=not p["ok"],
        )

        if active_mods:
            self.c_ram.set(f"{len(active_mods)} Active", ", ".join(sorted(active_mods)), good=True)
        else:
            last_probe = state.get("last_probe")
            sub = f"Last probe {local_time(last_probe['at'])}" if last_probe else "Stock RAM (power cycle clears all)"
            self.c_ram.set("0 Active", sub)

        self.clear(self.combo_grid)
        for idx, preset in enumerate(COMBO_PRESETS):
            self.combo_grid.addWidget(self._build_combo_card(preset, active_mods), idx // 2, idx % 2)

        self.clear(self.mod_grid)
        ram_items = [m for m in MOD_CATALOG if m.payload_file is not None and m.mode == "ram_only"]
        for idx, item in enumerate(ram_items):
            self.mod_grid.addWidget(self._build_mod_card(item, active_mods), idx // 2, idx % 2)

        self.clear(self.eco_grid)
        eco_items = [m for m in MOD_CATALOG if m.payload_file is None]
        for idx, item in enumerate(eco_items):
            self.eco_grid.addWidget(self._build_eco_card(item), idx // 2, idx % 2)

    def _build_combo_card(self, preset: ComboPreset, active_mods: set[str]) -> QFrame:
        frame = QFrame()
        frame.setObjectName("ComboCard")
        lay = QVBoxLayout(frame)
        lay.setContentsMargins(14, 12, 14, 12)
        lay.setSpacing(6)

        head = QHBoxLayout()
        head.addWidget(label(preset.title, "ModTitle"), 1)
        head.addWidget(pill(f"~{preset.estimated_seconds}s · 1-PLUG", "Amber"))
        lay.addLayout(head)

        lay.addWidget(label(preset.subtitle, "Muted"))
        lay.addWidget(label(f"Prep: {preset.camera_prep}", "CardSub"))

        all_active = all(mid in active_mods for mid in preset.mod_ids)
        btn_text = "Re-run Combo in RAM" if all_active else "Run 1-Plug Combo"
        foot = row(
            button(btn_text, lambda cid=preset.id: self._run_combo(cid), primary=not all_active),
            pill("ACTIVE", "Good") if all_active else pill("RAM-ONLY", "Accent"),
        )
        lay.addLayout(foot)
        return frame

    def _build_mod_card(self, item: ModItem, active_mods: set[str]) -> QFrame:
        frame = QFrame()
        frame.setObjectName("ModCard")
        lay = QVBoxLayout(frame)
        lay.setContentsMargins(14, 11, 14, 11)
        lay.setSpacing(5)

        is_active = item.id in active_mods
        head = QHBoxLayout()
        head.addWidget(label(item.title, "ModTitle"), 1)
        if is_active:
            head.addWidget(pill("ACTIVE IN RAM", "Good"))
        elif item.category == "recovery":
            head.addWidget(pill("ROLLBACK", "Accent"))
        else:
            head.addWidget(pill("RAM-ONLY", "Accent"))
        lay.addLayout(head)

        lay.addWidget(label(item.subtitle, "Muted"))
        lay.addWidget(label(f"{item.verified_summary}  ·  {item.payload_file}", "Mono"))

        btn_label = "Run Rollback" if item.category == "recovery" else ("Re-apply in RAM" if is_active else "Apply in RAM")
        lay.addWidget(label(f"Prep: {item.camera_prep}", "CardSub"))
        lay.addLayout(
            row(
                button(btn_label, lambda mid=item.id: self._run_mod(mid), primary=(item.id in ("open_gate_4k", "cine_ei") and not is_active)),
            )
        )
        return frame

    def _build_eco_card(self, item: ModItem) -> QFrame:
        frame = QFrame()
        frame.setObjectName("ModCard")
        lay = QVBoxLayout(frame)
        lay.setContentsMargins(14, 11, 14, 11)
        lay.setSpacing(5)

        badge_map = {
            "requires_cp_flash": ("NEEDS PILOT CP FLASH", "Warn"),
            "requires_ap_pilot": ("NEEDS PILOT AP LOADER", "Amber"),
            "flash_optional": ("OPTIONAL FLASH", "Warn"),
            "research": ("RESEARCH / IN-DEV", "Muted"),
            "ram_only": ("RAM-ONLY DESIGN", "Accent"),
        }
        badge_text, badge_role = badge_map.get(item.mode, ("ECOSYSTEM", "Muted"))
        head = QHBoxLayout()
        head.addWidget(label(item.title, "ModTitle"), 1)
        head.addWidget(pill(badge_text, badge_role))
        lay.addLayout(head)
        lay.addWidget(label(item.subtitle, "Muted"))
        lay.addWidget(label(f"Source: {item.upstream_repo}  ·  {item.verified_summary}", "Mono"))
        lay.addWidget(label(item.camera_prep, "CardSub"))
        return frame

    def _confirm_usb_ready(self, title: str, prep: str, revert: str) -> bool:
        drv = list_sony_driver_states()
        if not drv.get("ready_for_ram_mods"):
            warn = (
                "No libusb/WinUSB-ready Sony camera detected yet.\n\n"
                "If your camera is plugged in with Windows' stock USBSTOR driver, go to the "
                "'USB & Driver' tab and click 'Bind WinUSB' (no Zadig needed).\n\n"
                "Continue anyway?"
            )
            ans = QMessageBox.question(self, f"{title} — Driver Check", warn)
            if ans != QMessageBox.StandardButton.Yes:
                return False
        ans = QMessageBox.question(
            self,
            f"Run: {title}",
            f"Camera prep:\n{prep}\n\nSafety / Revert:\n{revert}\n\nProceed with RAM-only USB session?",
        )
        return ans == QMessageBox.StandardButton.Yes

    def _dry_run(self) -> None:
        def done(res: dict) -> None:
            self._payload_summary = res["payloads"]
            self.ctx.refresh_all()

        self.ctx.runner.run(
            "Offline payload & transport verify",
            dry_run_verify,
            on_done=done,
            summarize=lambda r: (r["ok"], f"{r['payloads']['verified']}/{r['payloads']['total']} bundled .so verified"),
        )

    def _run_mod(self, mod_id: str) -> None:
        item = next(m for m in MOD_CATALOG if m.id == mod_id)
        if not self._confirm_usb_ready(item.title, item.camera_prep, item.revert_note):
            return
        self.ctx.runner.run(
            f"RAM run: {item.title}",
            lambda report: run_single_mod(mod_id, report),
            on_done=lambda _: self.ctx.refresh_all(),
            summarize=lambda r: (r["ok"], f"report saved to {r['report_path']}"),
        )

    def _run_combo(self, combo_id: str) -> None:
        preset = next(c for c in COMBO_PRESETS if c.id == combo_id)
        if not self._confirm_usb_ready(preset.title, preset.camera_prep, preset.revert_note):
            return
        self.ctx.runner.run(
            f"1-Plug Combo: {preset.title}",
            lambda report: run_combo_preset(combo_id, report),
            on_done=lambda _: self.ctx.refresh_all(),
            summarize=lambda r: (r["ok"], f"{sum(1 for s in r['steps'] if s['ok'])}/{len(r['steps'])} steps OK"),
        )

    def _clean_channel(self) -> None:
        self.ctx.runner.run(
            "Clean /tmp/jiritsu channel",
            clean_channel,
            on_done=lambda _: self.ctx.refresh_all(),
            summarize=lambda r: (r["ok"], f"removed {len(r['removed'])} file(s)"),
        )

    def _power_cycled(self) -> None:
        mark_power_cycled()
        log_event(self.ctx.actor, "Camera power cycled", detail="Cleared volatile RAM session tracking")
        self.ctx.runner.log.emit("✔ Recorded camera power cycle (active RAM mods cleared).")
        self.ctx.refresh_all()
