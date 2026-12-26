from __future__ import annotations

import io
import json
import socket
import urllib.request
from collections.abc import Callable
from datetime import date
from email.message import Message
from http.client import IncompleteRead
from pathlib import Path
from urllib.error import HTTPError, URLError

import pytest
from conftest import SLUG, TOOL, other, write_entry
from health import NO_ANSWER, NO_HOST, Page, RateLimitedError, check_repo, http_fetch, main

NOW = ["--now", "2026-12-23"]
REPO = {
    "full_name": "example/rank-tracker",
    "archived": False,
    "license": {"spdx_id": "MIT"},
    "pushed_at": "2026-12-01T00:00:00Z",
}
SITE = "<title>Example Rank Tracker</title><p>" + "Daily positions. " * 20
Fake = Callable[[str], Page]


def web(special: dict[str, Page] | None = None) -> Fake:
    """Answers 200 for everything, except the addresses in `special`."""

    def fetch(url: str) -> Page:
        body = json.dumps(REPO) if url.startswith("https://api.github.com/") else SITE
        return (special or {}).get(url, Page(200, url, body))

    return fetch


def saved(repo: Path) -> dict[str, object]:
    data = json.loads((repo / "data" / "health.json").read_text(encoding="utf-8"))
    return dict(data["entries"][SLUG])


def run(repo: Path, page: Page) -> tuple[int, dict[str, object]]:
    code = main(NOW, repo, web({str(TOOL["url"]): page}))
    return code, saved(repo)


def test_healthy_entry(repo: Path) -> None:
    assert main(NOW, repo, web()) == 0
    assert saved(repo) == {"state": "ok"}


@pytest.mark.parametrize("status", [401, 403, 429, 500, 503, NO_ANSWER])
def test_403_is_blocked_not_broken(repo: Path, status: int) -> None:
    for _ in range(3):
        code, info = run(repo, Page(status, str(TOOL["url"])))
        assert (code, info["state"]) == (0, "blocked"), "a firewall is nothing to fix"


@pytest.mark.parametrize("status", [404, 410, NO_HOST])
def test_broken_only_twice_in_a_row(repo: Path, status: int) -> None:
    bad, refused = Page(status, str(TOOL["url"])), Page(403, str(TOOL["url"]))
    states = [run(repo, page)[1]["state"] for page in (bad, refused, bad)]
    assert states == ["failing", "blocked", "broken"], "a week without a verdict keeps the count"
    run(repo, Page(200, str(TOOL["url"]), SITE))
    assert run(repo, bad)[1]["state"] == "failing", "a good week resets the count"


def test_moved_and_parked(repo: Path) -> None:
    _, info = run(repo, Page(200, "https://new.example/", SITE))
    assert info == {"state": "moved", "note": "now redirects to new.example"}
    assert run(repo, Page(200, "https://www.tracker.example/en", SITE))[1]["state"] == "ok"
    parked = "tracker.example is for sale. " * 20
    assert run(repo, Page(200, str(TOOL["url"]), parked))[1]["state"] == "name-missing"
    script = "<div id=root></div><script>" + "x" * 900 + "</script>"
    assert run(repo, Page(200, str(TOOL["url"]), script))[1]["state"] == "ok", "nothing to read"


@pytest.mark.parametrize(
    ("changes", "expected"),
    [
        ({}, ("ok", "")),
        ({"archived": True}, ("archived", "the repository is archived")),
        ({"license": None}, ("no-license", "GitHub finds no license in the repository")),
        ({"pushed_at": "2025-12-01T00:00:00Z"}, ("stale", "no push since 2025-12-01")),
        (
            {"full_name": "example/new"},
            ("moved", "the repository is now https://github.com/example/new"),
        ),
    ],
)
def test_repository_states(changes: dict[str, object], expected: tuple[str, str]) -> None:
    page = Page(200, "https://api.github.com/repos/x", json.dumps({**REPO, **changes}))
    assert check_repo(TOOL, page, date(2026, 12, 23)) == expected


def test_dead_docs_link_is_reported_but_keeps_the_state(
    repo: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    docs = str(TOOL["api"])
    assert main(NOW, repo, web({docs: Page(404, docs)})) == 1
    assert saved(repo) == {"state": "ok", "dead_links": {"api": "HTTP 404"}}
    assert f"- dead link: entries/{SLUG}.toml (api: HTTP 404)" in capsys.readouterr().out


def test_rate_limit_marks_nothing(repo: Path) -> None:
    def limited(url: str) -> Page:
        raise RateLimitedError(url)

    assert main(NOW, repo, limited) == 3
    assert not (repo / "data" / "health.json").exists()


def test_one_entry_is_never_written(repo: Path) -> None:
    write_entry(repo, "other", other())
    site = Page(200, "https://other.example/", "<title>Other</title>")
    assert main(["entries/other.toml"], repo, web({site.url: site})) == 0
    gone = web({"https://other.example/": Page(404, "https://other.example/")})
    assert main(["entries/other.toml"], repo, gone) == 1
    assert not (repo / "data" / "health.json").exists()


def test_http_fetch_answers(monkeypatch: pytest.MonkeyPatch) -> None:
    api = "https://api.github.com/repos/a/b"

    def fails_with(error: Exception) -> None:
        def urlopen(*args: object, **kwargs: object) -> None:
            raise error

        monkeypatch.setattr(urllib.request, "urlopen", urlopen)

    def http_error(code: int, **headers: str) -> HTTPError:
        message = Message()
        for key, value in headers.items():
            message[key.replace("_", "-")] = value
        return HTTPError(api, code, "", message, io.BytesIO())

    fails_with(URLError(socket.gaierror(socket.EAI_NONAME, "Name or service not known")))
    assert http_fetch("https://gone.example/").status == NO_HOST
    fails_with(URLError(socket.gaierror(socket.EAI_AGAIN, "Temporary failure")))
    assert http_fetch("https://slow.example/").status == NO_ANSWER
    fails_with(IncompleteRead(b""))
    assert http_fetch("https://odd.example/").status == NO_ANSWER
    fails_with(TimeoutError())
    assert http_fetch("https://slow.example/").status == NO_ANSWER
    fails_with(http_error(403))
    assert http_fetch(api).status == 403
    fails_with(http_error(403, X_RateLimit_Remaining="0"))
    with pytest.raises(RateLimitedError):
        http_fetch(api)
