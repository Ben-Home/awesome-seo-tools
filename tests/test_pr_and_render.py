from __future__ import annotations

import json
import socket
import subprocess
from pathlib import Path

import pytest
from conftest import SLUG, TOOL, other, tool, write_entry
from pr_check import check_pr
from pr_check import main as pr_main
from render import item, main, outputs

EMPTY: dict[str, object] = {"checked": None, "entries": {}}


@pytest.mark.parametrize(
    "path", ["README.md", "tools.json", "data/health.json", "docs/how-tools-are-selected.md"]
)
def test_generated_file_in_pr_fails_with_message(repo: Path, path: str) -> None:
    write_entry(repo, "other", other())
    assert check_pr([("A", "entries/other.toml"), ("M", path)], repo) == [
        f"{path} is generated after merge; remove your change to it and add or edit only "
        "entries/<slug>.toml"
    ]


def test_other_files_and_second_entry_fail(repo: Path) -> None:
    write_entry(repo, "other", other())
    entry = ("A", "entries/other.toml")
    assert (
        "also changed: scripts/health.py" in check_pr([entry, ("M", "scripts/health.py")], repo)[0]
    )
    second = ("M", f"entries/{SLUG}.toml")
    assert check_pr([entry, second], repo)[0].startswith("one product per PR")
    assert check_pr([("D", f"entries/{SLUG}.toml")], repo) == [], "removing an entry is fine"
    assert "are named <slug>.toml" in check_pr([("A", "entries/other")], repo)[0]


def test_one_file_pr_passes_without_network(repo: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    def git(*args: str) -> None:
        identity = ["-c", "user.name=t", "-c", "user.email=t@example.com"]
        subprocess.run(["git", *identity, *args], cwd=repo, check=True, capture_output=True)

    def no_network(*args: object, **kwargs: object) -> None:
        raise AssertionError("the PR check must not use the network")

    git("init", "-b", "develop")
    git("add", "-A")
    git("commit", "-m", "base")
    git("checkout", "-b", "pr")
    write_entry(repo, "other", other())
    git("add", "-A")
    git("commit", "-m", "add")
    monkeypatch.setattr(socket, "socket", no_network)
    monkeypatch.setattr(socket, "getaddrinfo", no_network)
    out = repo / "outputs"
    assert pr_main(["--base", "develop"], repo) == 0
    assert pr_main(["--base", "develop", "--outputs", str(out)], repo) == 0
    assert out.read_text(encoding="utf-8") == "code=false\n"


def test_item() -> None:
    entry = {"slug": SLUG, **TOOL}
    assert item(entry, EMPTY) == (
        "- [Example Rank Tracker](https://tracker.example/) - Tracks daily keyword positions on "
        "Google and Bing. Free tier, [open source](https://github.com/example/rank-tracker), "
        "[API](https://docs.tracker.example/api), "
        "[MCP server](https://github.com/example/rank-tracker-mcp)."
    )
    own = {**entry, "url": TOOL["repo"], "api": "", "pricing": "free", "maintainer": True}
    health = {"checked": "2026-12-23", "entries": {SLUG: {"state": "stale"}}}
    assert item(own, health).endswith(
        "Free, open source, [MCP server](https://github.com/example/rank-tracker-mcp), "
        "**stale**, (maintainer)."
    )
    health["entries"] = {SLUG: {"state": "blocked"}}
    assert "blocked" not in item(entry, health)


def test_outputs(repo: Path) -> None:
    write_entry(repo, "other", other(pricing="paid", free_tier=False))
    files = {path.relative_to(repo).as_posix(): text for path, text in outputs(repo).items()}
    assert "**2 tools**: 0 free, 1 with a free tier, 1 paid. 1 have an MCP" in files["README.md"]
    first, second = json.loads(files["tools.json"])["tools"]
    assert (first["free_tier"], first["health"]) == (True, "unchecked")
    assert (second["repo"], second["api"], second["mcp_server"]) == (None, None, None)
    free = files["docs/seo-tools-with-a-free-tier.md"]
    assert "1 of the 2 tools" in free and "other.example" not in free
    assert "[API](https://docs" in files["docs/seo-tools-with-an-api-or-mcp-server.md"]
    assert files["docs/how-tools-are-selected.md"].startswith("# How are tools selected for this")


def test_check_flag(repo: Path) -> None:
    assert main([], repo) == 0 and main(["--check"], repo) == 0
    write_entry(repo, SLUG, tool(blurb="Tracks positions."))
    assert main(["--check"], repo) == 1
