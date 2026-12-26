from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
TOOL: dict[str, object] = {
    "name": "Example Rank Tracker",
    "url": "https://tracker.example/",
    "category": "rank-tracking",
    "blurb": "Tracks daily keyword positions on Google and Bing.",
    "pricing": "freemium",
    "free_tier": True,
    "open_source": True,
    "repo": "https://github.com/example/rank-tracker",
    "api": "https://docs.tracker.example/api",
    "mcp_server": "https://github.com/example/rank-tracker-mcp",
}
SLUG = "example-rank-tracker"


def tool(**overrides: object) -> dict[str, object]:
    return {**TOOL, **overrides}


def other(**overrides: object) -> dict[str, object]:
    """A second tool that shares nothing with the first one."""
    plain = {"open_source": False, "repo": "", "api": "", "mcp_server": ""}
    return {**TOOL, "name": "Other", "url": "https://other.example/", **plain, **overrides}


def write_entry(repo: Path, slug: str, data: dict[str, object]) -> Path:
    path = repo / "entries" / f"{slug}.toml"
    path.write_text("".join(f"{k} = {json.dumps(v)}\n" for k, v in data.items()), encoding="utf-8")
    return path


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    shutil.copytree(ROOT / "data", tmp_path / "data", ignore=shutil.ignore_patterns("health.json"))
    (tmp_path / "entries").mkdir()
    write_entry(tmp_path, SLUG, TOOL)
    return tmp_path
