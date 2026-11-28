"""Tracked repositories (registry/sources.json). The GUI and radar read everything from here."""
import json
from dataclasses import asdict, dataclass, field
from datetime import date

from a6700fw.paths import REGISTRY_FILE

CATEGORIES = ("flasher", "experimental", "research", "companion", "avoid")
RISKS = ("none", "low", "medium", "high")


@dataclass
class Source:
    repo: str
    name: str
    category: str
    risk: str = "none"
    a6700: bool = False
    recommended: bool = False
    track_releases: bool = False
    windows_asset: str | None = None
    launch_exe: str | None = None
    notes: str = ""
    extra: dict = field(default_factory=dict)

    @property
    def url(self) -> str:
        return f"https://github.com/{self.repo}"

    @property
    def downloadable(self) -> bool:
        return bool(self.windows_asset)


_KNOWN_FIELDS = {f for f in Source.__dataclass_fields__ if f != "extra"}


def _from_dict(raw: dict) -> Source:
    known = {k: v for k, v in raw.items() if k in _KNOWN_FIELDS}
    extra = {k: v for k, v in raw.items() if k not in _KNOWN_FIELDS}
    return Source(**known, extra=extra)


def _to_dict(src: Source) -> dict:
    data = asdict(src)
    extra = data.pop("extra")
    data = {k: v for k, v in data.items() if v not in (None, False, "") or k in ("repo", "name", "category")}
    data.update(extra)
    return data


def load_registry() -> dict:
    return json.loads(REGISTRY_FILE.read_text(encoding="utf-8"))


def load_sources() -> list[Source]:
    return [_from_dict(s) for s in load_registry().get("sources", [])]


def category_descriptions() -> dict[str, str]:
    return load_registry().get("categories", {})


def get_source(repo: str) -> Source | None:
    key = repo.lower()
    return next((s for s in load_sources() if s.repo.lower() == key), None)


def recommended_flasher() -> Source:
    sources = load_sources()
    pick = next((s for s in sources if s.category == "flasher" and s.recommended), None)
    if pick is None:
        raise LookupError("registry has no recommended flasher")
    return pick


def save_sources(sources: list[Source]) -> None:
    data = load_registry()
    data["sources"] = [_to_dict(s) for s in sources]
    data["updated"] = date.today().isoformat()
    REGISTRY_FILE.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def add_source(src: Source) -> None:
    if src.category not in CATEGORIES:
        raise ValueError(f"unknown category {src.category!r}")
    if "/" not in src.repo:
        raise ValueError("repo must look like owner/name")
    sources = load_sources()
    if any(s.repo.lower() == src.repo.lower() for s in sources):
        raise ValueError(f"{src.repo} is already tracked")
    sources.append(src)
    save_sources(sources)


def remove_source(repo: str) -> None:
    sources = [s for s in load_sources() if s.repo.lower() != repo.lower()]
    save_sources(sources)