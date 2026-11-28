from PySide6.QtWidgets import QFrame, QGridLayout, QHBoxLayout, QVBoxLayout

from a6700fw.github_radar import last_result
from a6700fw.gui.pages.base import Page
from a6700fw.gui.widgets import Card, button, label, local_time, section
from a6700fw.progress import load_progress, next_steps
from a6700fw.registry import recommended_flasher
from a6700fw.releases import find_exe


class HomePage(Page):
    key = "home"
    nav_label = "Home"
    title = "Home"
    lede = "Where you are, and the one thing to do next."

    def __init__(self, ctx) -> None:
        super().__init__(ctx)
        grid = QGridLayout()
        self.c_fw = Card("Firmware file")
        self.c_tool = Card("Main unlock tool")
        self.c_cam = Card("Camera")
        self.c_upd = Card("Developments")
        for i, card in enumerate((self.c_fw, self.c_tool, self.c_cam, self.c_upd)):
            grid.addWidget(card, 0, i)
        self.body.addLayout(grid)

        self.next_panel = QFrame()
        self.next_panel.setObjectName("NextPanel")
        self.next_lay = QVBoxLayout(self.next_panel)
        self.body.addWidget(section("Your next step"))
        self.body.addWidget(self.next_panel)

        self.body.addWidget(section("Full checklist"))
        self.steps_lay = QVBoxLayout()
        self.body.addLayout(self.steps_lay)
        self.body.addStretch()

    def refresh(self) -> None:
        progress = load_progress()
        steps = next_steps()

        fw = progress.get("offline_verified")
        self.c_fw.set("FW 2.00 ✓" if fw else "Not checked", local_time(fw["at"]) if fw else "Run the offline check", warn=not fw)

        flasher = recommended_flasher()
        exe = find_exe(flasher)
        tool = progress.get("tool_downloaded")
        self.c_tool.set(
            tool["note"].split()[-1] if tool and tool.get("note") else ("Installed" if exe else "Missing"),
            flasher.name,
            warn=exe is None,
        )

        cam = progress.get("camera_seen")
        demo = progress.get("demo_done")
        unlock = progress.get("first_unlock_done")
        cam_value = "Unlocked" if unlock else "Check passed" if demo else "Seen on USB" if cam else "Not connected"
        self.c_cam.set(cam_value, local_time((unlock or demo or cam or {}).get("at")), warn=not cam)

        radar = last_result()
        changed = [r for r in radar["repos"] if r.get("status") in ("new_release", "new_commits", "new_repo")]
        self.c_upd.set(
            f"{len(changed)} changed" if radar["timestamp_utc"] else "Never checked",
            f"{len(radar['discovered'])} untracked · checked {local_time(radar['timestamp_utc'])}",
            warn=bool(changed) or not radar["timestamp_utc"],
        )

        self.clear(self.next_lay)
        upcoming = next((s for s in steps if s["is_next"]), None)
        if upcoming:
            self.next_lay.addWidget(label(upcoming["title"], "NextTitle"))
            self.next_lay.addWidget(label(upcoming["how"]))
            hint = "This one needs you at the camera." if upcoming["manual"] else "Press the button below; the hub does the work."
            self.next_lay.addWidget(label(hint, "Muted"))
            go = button(f"Go to {upcoming['page'].capitalize()}", lambda p=upcoming["page"]: self.ctx.navigate(p), primary=True)
            actions = QHBoxLayout()
            actions.addWidget(go)
            actions.addStretch()
            self.next_lay.addLayout(actions)
        else:
            self.next_lay.addWidget(label("All caught up", "NextTitle"))
            self.next_lay.addWidget(
                label("Check Updates weekly. When a tracked tool ships a release, download it from Tools.")
            )

        self.clear(self.steps_lay)
        for i, step in enumerate(steps, 1):
            mark, role = ("✓", "StepDone") if step["done"] else ("●", "StepNext") if step["is_next"] else ("○", "StepTodo")
            line = QHBoxLayout()
            line.addWidget(label(f"{mark}  {i}. {step['title']}", role, wrap=False))
            line.addStretch()
            if step["done"]:
                line.addWidget(label(f"{local_time(step['at'])} · {step['by']}", "Muted", wrap=False))
            else:
                line.addWidget(button("Open", lambda p=step["page"]: self.ctx.navigate(p)))
            self.steps_lay.addLayout(line)