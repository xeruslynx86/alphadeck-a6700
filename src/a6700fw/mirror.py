"""Save a local copy of every tracked repository and its latest release files.

Source snapshots live in tools/sources/<owner>__<repo>/.
Release files live in tools/downloads/<owner>__<repo>/<tag>/.
Nothing here talks to the camera.
"""
import json
import os
import shutil
import zipfile
from collections.abc import Callable
from pathlib import Path

from a6700fw.github_api import download_file, fetch_json
from a6700fw.paths import DOWNLOADS, ROOT
from a6700fw.registry import Source, load_sources

SOURCES = ROOT / "tools" / "sources"


def _folder(repo: str) -> str:
    return repo.replace("/", "__")


def _safe_extract(zip_path: Path, dest: Path) -> None:
    dest.mkdir(parents=True, exist_ok=True)
    root = dest.resolve()
    with zipfile.ZipFile(zip_path) as zf:
        for info in zf.infolist():
            target = (dest / info.filename).resolve()
            if os.path.commonpath([root, target]) != str(root):
                raise ValueError(f"unsafe path in {zip_path.name}: {info.filename}")
        zf.extractall(dest)


def _save(url: str, dest: Path, size: int, report: Callable[[str], None]) -> str:
    if dest.is_file() and size and dest.stat().st_size == size:
        return "present"
    if dest.is_file() and not size and dest.stat().st_size > 0 and zipfile.is_zipfile(dest):
        return "present"
    report(f"downloading {dest.name}")
    download_file(url, dest, report=report)
    if dest.suffix.lower() == ".zip" and not zipfile.is_zipfile(dest):
        dest.unlink(missing_ok=True)
        raise ValueError(f"{dest.name} is not a zip archive")
    return "downloaded"


def mirror_source(source: Source, report: Callable[[str], None]) -> dict:
    """Download the default-branch snapshot and the latest release assets for one repo."""
    meta = fetch_json(f"https://api.github.com/repos/{source.repo}")
    if not isinstance(meta, dict):
        return {"repo": source.repo, "ok": False, "error": "repository not found"}
    branch = meta.get("default_branch") or "main"
    commit = fetch_json(f"https://api.github.com/repos/{source.repo}/commits/{branch}")
    if not isinstance(commit, dict) or not commit.get("sha"):
        return {"repo": source.repo, "ok": False, "error": "no commit on default branch"}
    sha = str(commit["sha"])
    short = sha[:12]
    folder = SOURCES / _folder(source.repo)
    archive = folder / f"{short}.zip"
    tree = folder / "tree"
    state_path = folder / "snapshot.json"
    report(f"{source.repo} @ {short}")
    archive_status = _save(
        f"https://api.github.com/repos/{source.repo}/zipball/{branch}",
        archive,
        0,
        report,
    )
    current = (tree / ".sha").read_text(encoding="utf-8").strip() if (tree / ".sha").is_file() else ""
    if archive_status == "downloaded" or current != sha:
        if tree.exists():
            shutil.rmtree(tree)
        _safe_extract(archive, tree)
        (tree / ".sha").write_text(sha, encoding="utf-8")

    assets: list[dict] = []
    release = fetch_json(f"https://api.github.com/repos/{source.repo}/releases/latest") if source.track_releases else None
    tag = None
    if isinstance(release, dict) and release.get("tag_name"):
        tag = str(release["tag_name"])
        rel_dir = DOWNLOADS / _folder(source.repo) / tag
        for asset in release.get("assets") or []:
            name = str(asset.get("name") or "")
            url = str(asset.get("browser_download_url") or "")
            if not name or not url:
                continue
            dest = rel_dir / name
            status = _save(url, dest, int(asset.get("size") or 0), report)
            extracted = None
            if dest.suffix.lower() == ".zip":
                extracted = str(dest.with_suffix(""))
                marker = Path(extracted) / ".extracted"
                if not marker.is_file():
                    _safe_extract(dest, Path(extracted))
                    marker.write_text(dest.name, encoding="utf-8")
            assets.append({"name": name, "status": status, "path": str(dest), "extracted": extracted})

    snapshot = {
        "repo": source.repo,
        "name": source.name,
        "default_branch": branch,
        "sha": sha,
        "pushed_at": meta.get("pushed_at"),
        "archive": str(archive),
        "tree": str(tree),
        "latest_release": tag,
        "assets": assets,
    }
    state_path.write_text(json.dumps(snapshot, indent=2) + "\n", encoding="utf-8")
    return {"repo": source.repo, "ok": True, "sha": short, "release": tag, "assets": [a["name"] for a in assets], "archive": archive_status}


def mirror_all(report: Callable[[str], None] | None = None) -> dict:
    """Mirror every registry source. One failure does not stop the rest."""
    say = report or (lambda _text: None)
    rows = []
    for source in load_sources():
        try:
            rows.append(mirror_source(source, say))
        except Exception as exc:
            say(f"{source.repo} failed: {exc}")
            rows.append({"repo": source.repo, "ok": False, "error": str(exc)})
    return {
        "root": str(SOURCES),
        "downloads": str(DOWNLOADS),
        "ok": sum(1 for row in rows if row.get("ok")),
        "failed": sum(1 for row in rows if not row.get("ok")),
        "repos": rows,
    }
