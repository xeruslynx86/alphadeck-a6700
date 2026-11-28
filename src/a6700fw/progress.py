"""Onboarding milestones and the "what do I do next" list shown on the GUI home page."""
import json
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from a6700fw.paths import PROGRESS_FILE, ensure_workspace

UPDATE_CHECK_INTERVAL = timedelta(days=7)


@dataclass(frozen=True)
class Milestone:
    key: str
    title: str
    how: str
    page: str
    manual: bool


MILESTONES: tuple[Milestone, ...] = (
    Milestone(
        "offline_verified",
        "Verify the firmware file",
        "Firmware page → Run offline check. Confirms BODYDATA.DAT is untouched FW 2.00.",
        "firmware",
        manual=False,
    ),
    Milestone(
        "tool_downloaded",
        "Download Powerful6700",
        "Tools page → Powerful6700 → Download.",
        "tools",
        manual=False,
    ),
    Milestone(
        "camera_seen",
        "Connect the camera",
        "Camera: FW 2.00, USB Connection Mode = Mass Storage, Power Save = Off, data cable. "
        "Then Camera page → Scan USB.",
        "camera",
        manual=True,
    ),
    Milestone(
        "demo_done",
        "Pass the read-only check",
        "Camera page → Launch Powerful6700. Optionally practise in 演示 (Demo; synthetic data, no camera), "
        "then camera mode → connect → 检查 (Check). The check writes nothing. "
        "When it passes, press 'Read-only check passed' on the Camera page.",
        "camera",
        manual=True,
    ),
    Milestone(
        "first_unlock_done",
        "Apply your first unlock",
        "In Powerful6700 tick only 'Shutter When Power Off' (关机快门帘), apply, wait for readback, "
        "power off, pull battery 10 s, boot, confirm the menu. Then press 'I applied a feature'.",
        "camera",
        manual=True,
    ),
    Milestone(
        "updates_checked",
        "Check for new developments",
        "Updates page → Check now. Repeat weekly; new releases show as NEW.",
        "updates",
        manual=False,
    ),
)


def load_progress() -> dict:
    if not PROGRESS_FILE.is_file():
        return {}
    return json.loads(PROGRESS_FILE.read_text(encoding="utf-8"))


def mark(key: str, actor: str, *, done: bool = True, note: str = "") -> None:
    if key not in {m.key for m in MILESTONES}:
        raise KeyError(key)
    ensure_workspace()
    state = load_progress()
    state[key] = {
        "done": done,
        "at": datetime.now(UTC).isoformat(timespec="seconds"),
        "by": actor,
        "note": note,
    }
    PROGRESS_FILE.write_text(json.dumps(state, indent=2, ensure_ascii=False), encoding="utf-8")


def _is_done(milestone: Milestone, entry: dict | None, now: datetime) -> bool:
    if not entry or not entry.get("done"):
        return False
    if milestone.key == "updates_checked":
        return now - datetime.fromisoformat(entry["at"]) < UPDATE_CHECK_INTERVAL
    return True


def next_steps() -> list[dict]:
    """Ordered checklist; exactly one item (the first unfinished) is flagged as next."""
    state = load_progress()
    now = datetime.now(UTC)
    rows: list[dict] = []
    next_assigned = False
    for m in MILESTONES:
        entry = state.get(m.key)
        done = _is_done(m, entry, now)
        is_next = not done and not next_assigned
        next_assigned = next_assigned or is_next
        rows.append(
            {
                "key": m.key,
                "title": m.title,
                "how": m.how,
                "page": m.page,
                "manual": m.manual,
                "done": done,
                "is_next": is_next,
                "at": entry.get("at") if entry else None,
                "by": entry.get("by") if entry else None,
                "note": entry.get("note", "") if entry else "",
            }
        )
    return rows