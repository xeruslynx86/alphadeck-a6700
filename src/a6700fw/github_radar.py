"""Watch registry repos for new releases/commits and discover untracked a6700 repos."""
import json
import urllib.parse
from collections.abc import Callable
from datetime import UTC, datetime, timedelta

from a6700fw.github_api import fetch_json
from a6700fw.paths import MANIFEST, RADAR_STATE, SNAPSHOTS, ensure_workspace
from a6700fw.registry import load_sources

CACHE_TTL = timedelta(hours=1)
DISCOVERY_QUERIES = ("a6700 firmware", "ILCE-6700", "a6700 unlock", "a6700 sony")
# Exclude the GUI maintainer's own companion/wrapper repos from discovery listings.
EXCLUDED_OWNERS = frozenset({"xeruslynx86"})
EXCLUDED_REPOS = frozenset(
    {
        "xeruslynx86/a6700-dormant-lab",
        "xeruslynx86/alphadeck-a6700",
        "xeruslynx86/a6700-alphadeck",
    }
)


def is_excluded_repo(full_name: str) -> bool:
    norm = full_name.strip().lower()
    if not norm:
        return True
    if norm in EXCLUDED_REPOS:
        return True
    owner = norm.split("/", 1)[0]
    return owner in EXCLUDED_OWNERS


def _load_state() -> dict:
    if not RADAR_STATE.is_file():
        return {"seen": {}, "cache": {}, "last_check": None, "discovered": []}
    return json.loads(RADAR_STATE.read_text(encoding="utf-8"))


def _save_state(state: dict) -> None:
    ensure_workspace()
    RADAR_STATE.write_text(json.dumps(state, indent=2, ensure_ascii=False), encoding="utf-8")


def _poll_one(repo: str, track_releases: bool) -> dict:
    meta = fetch_json(f"https://api.github.com/repos/{repo}")
    if not isinstance(meta, dict):
        return {"repo": repo, "error": "repository not found"}
    row = {
        "repo": repo,
        "description": meta.get("description") or "",
        "pushed_at": meta.get("pushed_at"),
        "stars": meta.get("stargazers_count"),
        "latest_release": None,
        "latest_release_published": None,
    }
    if track_releases:
        rel = fetch_json(f"https://api.github.com/repos/{repo}/releases/latest")
        if isinstance(rel, dict):
            row["latest_release"] = rel.get("tag_name")
            row["latest_release_published"] = rel.get("published_at")
    return row


def _discover(tracked: set[str]) -> list[dict]:
    found: dict[str, dict] = {}
    for query in DISCOVERY_QUERIES:
        q = urllib.parse.quote(query)
        data = fetch_json(f"https://api.github.com/search/repositories?q={q}&sort=updated&per_page=20")
        items = data.get("items", []) if isinstance(data, dict) else []
        for item in items:
            name = item["full_name"]
            if name.lower() in tracked or name in found or is_excluded_repo(name):
                continue
            found[name] = {
                "repo": name,
                "description": item.get("description") or "",
                "pushed_at": item.get("pushed_at"),
                "stars": item.get("stargazers_count"),
            }
    return sorted(found.values(), key=lambda r: r.get("pushed_at") or "", reverse=True)


def _status(row: dict, seen: dict | None) -> str:
    if row.get("error"):
        return "error"
    if seen is None:
        return "new_repo"
    if row.get("latest_release") and row["latest_release"] != seen.get("latest_release"):
        return "new_release"
    if row.get("pushed_at") and row["pushed_at"] != seen.get("pushed_at"):
        return "new_commits"
    return "up_to_date"


def check_updates(*, force: bool = False, report: Callable[[str], None] | None = None) -> dict:
    """Poll tracked repos (cached for an hour unless force) and run discovery search."""
    state = _load_state()
    now = datetime.now(UTC)
    sources = load_sources()
    rows: list[dict] = []
    for src in sources:
        cached = state["cache"].get(src.repo)
        fresh = cached and now - datetime.fromisoformat(cached["fetched"]) < CACHE_TTL
        if fresh and not force:
            row = cached["row"]
        else:
            if report:
                report(f"checking {src.repo}")
            row = _poll_one(src.repo, src.track_releases)
            state["cache"][src.repo] = {"fetched": now.isoformat(), "row": row}
        row = {**row, "name": src.name, "category": src.category, "risk": src.risk}
        rows.append(row)

    if not state["seen"]:
        # First check ever: today's state becomes the baseline instead of flagging everything as new.
        for row in rows:
            if not row.get("error"):
                state["seen"][row["repo"]] = {"latest_release": row.get("latest_release"), "pushed_at": row.get("pushed_at")}
    for row in rows:
        row["status"] = _status(row, state["seen"].get(row["repo"]))

    if report:
        report("searching GitHub for untracked a6700 repos")
    discovered = _discover({s.repo.lower() for s in sources})
    state["discovered"] = discovered
    state["last_check"] = now.isoformat()
    _save_state(state)

    result = {"timestamp_utc": now.isoformat(), "repos": rows, "discovered": discovered}
    _snapshot(result)
    return result


def mark_seen(repos: list[str] | None = None) -> None:
    """Accept current releases/commits as known so they stop showing as NEW."""
    state = _load_state()
    for repo, entry in state["cache"].items():
        if repos is not None and repo not in repos:
            continue
        row = entry["row"]
        state["seen"][repo] = {"latest_release": row.get("latest_release"), "pushed_at": row.get("pushed_at")}
    _save_state(state)


def last_result() -> dict:
    """Most recent cached radar view without hitting the network."""
    state = _load_state()
    by_repo = {s.repo: s for s in load_sources()}
    rows = []
    for repo, src in by_repo.items():
        cached = state["cache"].get(repo)
        if not cached:
            rows.append({"repo": repo, "name": src.name, "category": src.category, "risk": src.risk, "status": "unchecked"})
            continue
        row = {**cached["row"], "name": src.name, "category": src.category, "risk": src.risk}
        row["status"] = _status(row, state["seen"].get(repo))
        rows.append(row)
    discovered = [d for d in state.get("discovered", []) if not is_excluded_repo(d.get("repo", ""))]
    return {"timestamp_utc": state.get("last_check"), "repos": rows, "discovered": discovered}


def _snapshot(result: dict) -> None:
    ensure_workspace()
    stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    out = SNAPSHOTS / f"github_radar_{stamp}.json"
    out.write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8")) if MANIFEST.is_file() else []
    manifest.append({"type": "github_radar", "path": out.name, "utc": result["timestamp_utc"]})
    MANIFEST.write_text(json.dumps(manifest, indent=2), encoding="utf-8")