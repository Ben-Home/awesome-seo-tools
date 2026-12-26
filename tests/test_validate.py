from __future__ import annotations

from pathlib import Path

import pytest
from conftest import ROOT, SLUG, TOOL, other, tool, write_entry
from validate import main, validate

E = f"entries/{SLUG}.toml"


def test_seed_entries_are_valid() -> None:
    assert validate(ROOT) == []


@pytest.mark.parametrize("key", list(TOOL))
def test_missing_required_field_fails(repo: Path, key: str) -> None:
    write_entry(repo, SLUG, {k: v for k, v in TOOL.items() if k != key})
    assert validate(repo) == [f"{E}: missing required field '{key}'"]


@pytest.mark.parametrize(
    "url",
    [
        "https://github.com/Example/Tool/",
        "https://www.github.com/example/tool",
        "http://github.com/example/tool",
        "https://github.com/example/tool#readme",
    ],
)
def test_duplicate_url_after_normalization_fails(repo: Path, url: str) -> None:
    write_entry(repo, "first", other(name="First", url="https://github.com/example/tool"))
    write_entry(repo, "second", other(name="Second", url=url))
    message = "entries/second.toml: github.com/example/tool already has an entry in"
    assert any(problem.startswith(message) for problem in validate(repo, {"second"}))


@pytest.mark.parametrize(
    "url",
    ["https://tracker.example/pricing", "https://www.tracker.example/", "https://tracker.example"],
)
def test_second_entry_on_same_host_fails(repo: Path, url: str) -> None:
    write_entry(repo, "another", other(name="Another", url=url))
    assert validate(repo, {"another"}) == [
        f"entries/another.toml: tracker.example already has an entry in {E}; one entry per "
        "product, so edit that file"
    ]


def test_shared_hosts_and_subdomains_may_have_many_entries(repo: Path) -> None:
    write_entry(repo, "a", other(name="A", url="https://github.com/example/a"))
    write_entry(repo, "b", other(name="B", url="https://github.com/example/b"))
    write_entry(repo, "c", other(name="C", url="https://visible.tracker.example/"))
    assert validate(repo) == []


def test_same_repository_twice_fails(repo: Path) -> None:
    write_entry(repo, "clone", other(name="Clone", url="https://github.com/example/rank-tracker/"))
    assert "github.com/example/rank-tracker already has an entry" in validate(repo, {"clone"})[0]


@pytest.mark.parametrize("key", ["url", "api", "mcp_server"])
@pytest.mark.parametrize("query", ["?ref=me", "?utm_source=list"])
def test_query_string_rejected(repo: Path, key: str, query: str) -> None:
    write_entry(repo, SLUG, tool(**{key: f"https://tracker.example/{query}"}))
    assert validate(repo) == [
        f"{E}: '{key}' must have no query string; remove ?ref=, utm_ and similar parts"
    ]


@pytest.mark.parametrize(
    ("changes", "message"),
    [
        ({"url": "http://tracker.example"}, "'url' must be an https URL"),
        ({"url": "https://[broken"}, "'url' must be an https URL"),
        ({"api": "docs.tracker.example"}, "'api' must be an https URL"),
        ({"url": "https://bit.ly/x"}, "'bit.ly' is a shortener, affiliate or directory"),
        ({"repo": ""}, "'repo' is required when open_source = true"),
        ({"repo": "https://gitlab.com/a/b"}, "'repo' must look like https://github.com/"),
        ({"category": "seo"}, "category must be one of"),
        ({"pricing": "trial"}, "pricing must be one of free, freemium, paid"),
        ({"pricing": "paid"}, "a timed trial or a one-time credit is not a free tier"),
        ({"free_tier": False}, "a freemium tool has free_tier = true"),
        ({"free_tier": "yes"}, "'free_tier' must be true or false"),
        ({"stars": 5}, "unknown field(s) stars"),
        ({"blurb": "tracks positions."}, "capital letter"),
        ({"blurb": "T" * 140 + "."}, "141 characters; the limit is 140"),
        ({"blurb": "The best rank tracker."}, "remove 'best'"),
        ({"blurb": "Makes your pages rank higher."}, "remove 'rank higher'"),
        ({"blurb": "Tracks | positions."}, "blurb must be plain text"),
        ({"blurb": "Tracks <b>positions</b>."}, "blurb must be plain text"),
        ({"blurb": "Tracks\u202e positions."}, "'blurb' has a line break or a hidden character"),
        ({"url": "https://tracker.example/)[x](https://evil.example/"}, "must be an https URL"),
        ({"blurb": "Example Rank Tracker: positions."}, "must not start with the name"),
        ({"name": "Other Name"}, "rename it to entries/other-name.toml"),
    ],
)
def test_field_rules(repo: Path, changes: dict[str, object], message: str) -> None:
    write_entry(repo, SLUG, tool(**changes))
    problems = validate(repo)
    assert len(problems) == 1 and message in problems[0]


def test_link_in_the_name_fails(repo: Path) -> None:
    name = "Tool](https://evil.example/) [x"
    write_entry(repo, "tool-https-evil-example-x", other(name=name))
    assert "name must be plain text" in validate(repo, {"tool-https-evil-example-x"})[0]


def test_best_practices_is_not_a_sales_word(repo: Path) -> None:
    write_entry(repo, SLUG, tool(blurb="Checks a page against best practices."))
    assert validate(repo) == []


def test_main(repo: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert main([E], repo) == 0
    assert main(["entries/none.toml"], repo) == 1
    (repo / "entries" / "bad.toml").write_text("name = \n", encoding="utf-8")
    assert main(["entries/bad.toml"], repo) == 1
    assert "not valid TOML" in capsys.readouterr().out
