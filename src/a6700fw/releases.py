"""Download and locate release assets for any registry source."""
import fnmatch
import urllib.request
import zipfile
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from a6700fw.github_api import fetch_json
from a6700fw.paths import DOWNLOADS
from a6700fw.registry import Source

HELPER_EXES = {"wdi-simple.exe"}


@dataclass(frozen=True)
class ReleaseAsset:
    repo: str
    tag: str
    name: str
    url: str
    size: int


def latest_asset(source: Source) -> ReleaseAsset:
    if not source.windows_asset:
        raise LookupError(f"{source.repo} has no downloadable asset configured")
    rel = fetch_json(f"https://api.github.com/repos/{source.repo}/releases/latest")
    if not isinstance(rel, dict):
        raise LookupError(f"{source.repo} has no published release")
    for asset in rel.get("assets", []):
        name = asset.get("name", "")
        if fnmatch.fnmatch(name, source.windows_asset) and "source" not in name.lower():
            return ReleaseAsset(
                repo=source.repo,
                tag=rel["tag_name"],
                name=name,
                url=asset["browser_download_url"],
                size=int(asset.get("size", 0)),
            )
    raise LookupError(f"no asset matching {source.windows_asset!r} in {source.repo} {rel.get('tag_name')}")


def _repo_dir(repo: str) -> Path:
    return DOWNLOADS / repo.replace("/", "__")


def download_asset(asset: ReleaseAsset, *, report: Callable[[str], None] | None = None) -> Path:
    folder = _repo_dir(asset.repo) / asset.tag
    folder.mkdir(parents=True, exist_ok=True)
    dest = folder / asset.name
    if dest.is_file() and asset.size and dest.stat().st_size == asset.size:
        return dest
    req = urllib.request.Request(asset.url, headers={"User-Agent": "a6700fw"})
    tmp = dest.with_suffix(dest.suffix + ".part")
    with urllib.request.urlopen(req, timeout=120) as resp, tmp.open("wb") as out:
        total = int(resp.headers.get("Content-Length") or asset.size or 0)
        read, last_pct = 0, -10
        while block := resp.read(1024 * 256):
            out.write(block)
            read += len(block)
            pct = int(read * 100 / total) if total else 0
            if report and pct >= last_pct + 10:
                report(f"downloaded {pct}%")
                last_pct = pct
    tmp.replace(dest)
    return dest


def extract_zip(zip_path: Path) -> Path:
    target = zip_path.with_suffix("")
    marker = target / ".extracted"
    if marker.is_file():
        return target
    target.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(zip_path) as zf:
        zf.extractall(target)
    marker.write_text(zip_path.name, encoding="utf-8")
    return target


def version_dir(source: Source, tag: str) -> Path:
    return _repo_dir(source.repo) / tag


def installed_versions(source: Source) -> list[str]:
    base = _repo_dir(source.repo)
    if not base.is_dir():
        return []
    return sorted((p.name for p in base.iterdir() if p.is_dir()), reverse=True)


def find_exe(source: Source) -> Path | None:
    if not source.launch_exe:
        return None
    for base in (_repo_dir(source.repo), _legacy_dir(source)):
        if base is None or not base.is_dir():
            continue
        hits = [
            p
            for p in base.rglob("*.exe")
            if fnmatch.fnmatch(p.name, source.launch_exe) and p.name.lower() not in HELPER_EXES
            and "service" not in p.parent.name.lower()
        ]
        if hits:
            return max(hits, key=lambda p: p.stat().st_mtime)
    return None


def _legacy_dir(source: Source) -> Path | None:
    """Folder used by the first download script (before per-repo folders)."""
    if source.repo == "xyzhangxin/sony-a6700-powerful":
        return DOWNLOADS / "Powerful6700-0.5.2-Windows-x64"
    return None


def download_and_extract(source: Source, *, report: Callable[[str], None] | None = None) -> dict:
    asset = latest_asset(source)
    if report:
        report(f"{asset.name} ({asset.size // (1024 * 1024)} MB) from {asset.tag}")
    path = download_asset(asset, report=report)
    folder = extract_zip(path) if path.suffix.lower() == ".zip" else path.parent
    exe = find_exe(source)
    return {"repo": source.repo, "tag": asset.tag, "file": str(path), "folder": str(folder), "exe": str(exe) if exe else None}


def open_target(source: Source) -> Path | None:
    exe = find_exe(source)
    if exe:
        return exe.parent
    base = _repo_dir(source.repo)
    return base if base.is_dir() else None