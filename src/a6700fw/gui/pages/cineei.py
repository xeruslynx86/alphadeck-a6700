from PySide6.QtWidgets import QMessageBox, QVBoxLayout

from a6700fw import cineei
from a6700fw.gui.pages.base import Page
from a6700fw.gui.widgets import button, label, local_time, open_path, pill, row, section
from a6700fw.history import log_event
from a6700fw.paths import CINEEI_RUNS

INTRO = (
    "FireHydrant's Cine EI is a <b>RAM patch</b>: it changes the running camera, not flash. "
    "A 10-second battery pull always restores stock. It is research code, so work one step at a "
    "time and read each result. Do steps 1\u20136; skip the experimental steps 7 and 8.",
    "Order to use it safely: finish Powerful6700's read-only check + first unlock first, then run the offline "
    "self-tests here, then the read-only AP check with the camera connected, then the steps.",
)
WARN_STATE = (
    "Before every apply/undo: stop recording, use a full battery, and keep only one tool connected. "
    "After each step, unplug and check the camera menu before the next step."
)


class CineEIPage(Page):
    key = "cineei"
    nav_label = "Cine EI (RAM)"
    title = "Cine EI — FireHydrant RAM patch"
    lede = "Experimental, RAM-only, reversible. Power off to undo everything."

    def __init__(self, ctx) -> None:
        super().__init__(ctx)
        for line in INTRO:
            self.body.addWidget(label(line))

        self.body.addWidget(section("1. Offline setup (no camera)"))
        self.body.addWidget(label(
            "Stages the package to C:\\a6700cineei, builds a Python 3.13 environment, then runs the "
            "package self-tests. None of this touches the camera."))
        self.prep_btn = button("Prepare environment", self._prepare)
        self.selftest_btn = button("Run offline self-tests", self._selftests, primary=True)
        self.body.addLayout(row(self.prep_btn, self.selftest_btn))
        self.setup_status = label("", "Muted")
        self.body.addWidget(self.setup_status)

        self.body.addWidget(section("2. AP fingerprint (camera connected, read-only)"))
        self.body.addWidget(label(
            "Confirms the camera is stock or FL23 firmware 2.00. If it reports anything else, stop: "
            "these scripts refuse to run and you should not force them."))
        self.ap_btn = button("Check AP fingerprint", self._ap)
        self.body.addLayout(row(self.ap_btn))
        self.ap_status = label("", "Muted")
        self.body.addWidget(self.ap_status)

        self.body.addWidget(section("3. Steps (camera connected)"))
        self.body.addWidget(label(WARN_STATE, "Muted"))
        self.step_rows = QVBoxLayout()
        self.body.addLayout(self.step_rows)

        self.body.addWidget(section("4. Back to stock"))
        self.body.addWidget(label(
            "Undo runs in reverse step order. A full power cycle removes every RAM step at once: unplug USB, "
            "power off, battery out at least 1 minute, power on. Before powering off, set Log shooting back to "
            "Off or Flexible ISO — selecting Cine EI in the menu is saved by Sony's own code and survives the power cycle."))
        self.body.addLayout(row(
            button("I power-cycled the camera", self._power_cycled),
            button("Open run logs", lambda: open_path(CINEEI_RUNS)),
        ))
        self.cycle_status = label("", "Muted")
        self.body.addWidget(self.cycle_status)
        self.body.addStretch()

    def refresh(self) -> None:
        state = cineei.load_state()
        if not cineei.package_available():
            self.setup_status.setText("Package not downloaded yet. Tools page → FireHydrant → Download.")
        elif state.get("selftests_at"):
            ok = state.get("selftests_passed")
            self.setup_status.setText(
                f"Self-tests {'passed' if ok else 'FAILED'} · {local_time(state['selftests_at'])}")
        elif cineei.env_ready():
            self.setup_status.setText("Environment ready. Run the offline self-tests.")
        else:
            self.setup_status.setText("Not prepared yet.")

        if state.get("ap_at"):
            prof = state.get("ap_profile") or "unknown"
            self.ap_status.setText(
                f"{'OK' if state.get('ap_ok') else 'NOT stock/FL23 — stop'}: {prof} · {local_time(state['ap_at'])}")
        else:
            self.ap_status.setText("Not checked.")

        cycled = state.get("power_cycled_at")
        self.cycle_status.setText(f"Last power cycle recorded {local_time(cycled)}." if cycled else "")

        self.clear(self.step_rows)
        applied = set(cineei.applied_steps(state))
        for step in cineei.STEPS:
            done = step.key in applied
            head = label(
                f"{'✓' if done else '○'}  {step.title}",
                "StepDone" if done else ("StepTodo" if not step.optional else "Muted"), wrap=False)
            tags = row(head, stretch=False)
            if step.optional:
                tags.addWidget(pill("experimental", "Warn"))
            if step.camera_state:
                tags.addWidget(label(f"camera: {step.camera_state}", "Muted", wrap=False))
            tags.addStretch()
            self.step_rows.addLayout(tags)
            self.step_rows.addWidget(label(step.note, "Muted"))

            btns = []
            if step.has_status:
                btns.append(button("Status", lambda k=step.key: self._step(k, "status")))
            apply_ok, apply_why = cineei.can_apply(step.key, state)
            apply_btn = button("Apply", lambda k=step.key: self._step(k, "apply"), primary=True)
            apply_btn.setEnabled(apply_ok)
            apply_btn.setToolTip(apply_why)
            btns.append(apply_btn)
            undo_why = ""
            if step.has_undo:
                undo_ok, undo_why = cineei.can_undo(step.key, state)
                undo_btn = button("Undo", lambda k=step.key: self._step(k, "undo"))
                undo_btn.setEnabled(undo_ok)
                undo_btn.setToolTip(undo_why)
                btns.append(undo_btn)
            self.step_rows.addLayout(row(*btns))
            hint = undo_why if done else apply_why
            if hint:
                self.step_rows.addWidget(label(hint, "Muted"))

    def _prepare(self) -> None:
        self.ctx.runner.run(
            "Cine EI: prepare environment",
            cineei.prepare_env,
            on_done=lambda _: self.ctx.refresh_all(),
            summarize=lambda r: (True, r["python"]),
        )

    def _selftests(self) -> None:
        if not cineei.package_available():
            QMessageBox.warning(self, "Not downloaded", "Download FireHydrant on the Tools page first.")
            self.ctx.navigate("tools")
            return
        self.ctx.runner.run(
            "Cine EI: offline self-tests",
            cineei.run_selftests,
            on_done=lambda _: self.ctx.refresh_all(),
            summarize=lambda r: (r["ok"], f"{sum(x['passed'] for x in r['results'])}/{len(r['results'])} passed"),
        )

    def _ap(self) -> None:
        if not cineei.env_ready():
            QMessageBox.warning(self, "Prepare first", "Run step 1 (Prepare environment) first.")
            return
        self.ctx.runner.run(
            "Cine EI: AP fingerprint",
            cineei.ap_status,
            on_done=lambda _: self.ctx.refresh_all(),
            summarize=lambda r: (r["ok"], r["ap_profile"] or "no profile"),
        )

    def _power_cycled(self) -> None:
        confirm = QMessageBox.question(
            self, "Power cycle",
            "Did you unplug USB, power off, and keep the battery out for at least 1 minute?\n\n"
            "This clears the hub's list of applied steps (the camera has dropped them) and asks for a fresh "
            "AP fingerprint check before the next apply.")
        if confirm != QMessageBox.StandardButton.Yes:
            return
        cineei.reset_after_power_cycle()
        log_event(self.ctx.actor, "Cine EI: camera power-cycled", detail="RAM steps cleared; AP check required again")
        self.ctx.refresh_all()

    def _step(self, key: str, mode: str) -> None:
        step = cineei.get_step(key)
        if mode == "apply":
            allowed, why = cineei.can_apply(key)
            if not allowed:
                QMessageBox.warning(self, "Not yet", why)
                return
            extra = f"\n\nCamera state required: {step.camera_state}." if step.camera_state else ""
            warn = ("\n\nThis step is EXPERIMENTAL and not fully verified by the author."
                    if step.optional else "")
            confirm = QMessageBox.question(
                self, "Apply RAM step",
                f"Apply {step.title}?\n\nThis writes to the running camera (RAM only; a full power cycle "
                f"reverts it). Stop recording first.{extra}{warn}")
            if confirm != QMessageBox.StandardButton.Yes:
                return
        if mode == "undo":
            allowed, why = cineei.can_undo(key)
            if not allowed:
                QMessageBox.warning(self, "Not yet", why)
                return
            extra = f"\n\nCamera state required: {step.undo_state}." if step.undo_state else ""
            confirm = QMessageBox.question(
                self, "Undo RAM step",
                f"Undo {step.title}?\n\nThis restores the original bytes in the running camera. "
                f"Stop recording first.{extra}")
            if confirm != QMessageBox.StandardButton.Yes:
                return
        self.ctx.runner.run(
            f"Cine EI: {step.title} [{mode}]",
            lambda report, k=key, m=mode: cineei.run_step(k, m, report),
            on_done=lambda _: self.ctx.refresh_all(),
            summarize=lambda r: (r["ok"], r["mode"]),
        )
