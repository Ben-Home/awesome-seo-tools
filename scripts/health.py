"""Ask every tool's site, API docs, MCP page and repository once and write data/health.json.

Usage: python scripts/health.py [--no-write] [--report PATH] [--now YYYY-MM-DD]
       python scripts/health.py entries/a.toml     (only these files, never writes)
Exit codes: 0 nothing to fix, 1 something to fix, 3 rate limited (nothing written).
Set GITHUB_TOKEN: without it the GitHub API allows 60 requests an hour.
"""

from __future__ import annotations

import html
import json
import os
import re
import socket
import sys
import urllib.error
import urllib.request
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, date, datetime, timedelta
from http.client import HTTPException
from pathlib import Path
from typing import NamedTuple

from common import ROOT, Json, github_repo, host_of, load_entries, load_health

GITHUB = "https://api.github.com/repos"
WORKERS = 32
TIMEOUT_SECONDS = 20
MAX_BYTES = 1_500_000
NO_ANSWER = 0
NO_HOST = -1
BROKEN_AFTER = 2
STALE_AFTER = timedelta(days=365)
MIN_VISIBLE_TEXT = 200
USER_AGENT = "Mozilla/5.0 (compatible; awesome-seo-tools-check/0.1)"
SEVERITY = (
    "failing",
    "moved",
    "name-missing",
    "archived",
    "no-license",
    "stale",
    "blocked",
    "ok",
)


class Page(NamedTuple):
    status: int
    url: str
    body: str = ""


class RateLimitedError(Exception):
    """GitHub refused more requests; no verdict can be given."""


Fetch = Callable[[str], Page]
Verdict = tuple[str, str]


def http_fetch(url: str) -> Page:
    """GET with redirects. NO_HOST when the name does not resolve, NO_ANSWER for other failures."""
    is_github = url.startswith(f"{GITHUB}/")
    headers = {"User-Agent": USER_AGENT, "Accept": "*/*" if is_github else "text/html,*/*;q=0.8"}
    token = os.environ.get("GITHUB_TOKEN")
    if token and is_github:
        headers["Authorization"] = f"Bearer {token}"
    try:
        request = urllib.request.Request(url, headers=headers)
        with urllib.request.urlopen(request, timeout=TIMEOUT_SECONDS) as response:
            body = response.read(MAX_BYTES).decode("utf-8", errors="replace")
            return Page(response.status, response.url, body)
    except urllib.error.HTTPError as exc:
        limited = exc.headers.get("X-RateLimit-Remaining") == "0" or exc.headers.get("Retry-After")
        if is_github and (exc.code == 429 or (exc.code == 403 and limited)):
            raise RateLimitedError(url) from exc
        return Page(exc.code, exc.url or url)
    except urllib.error.URLError as exc:
        reason = exc.reason
        unknown = isinstance(reason, socket.gaierror) and reason.errno == socket.EAI_NONAME
        return Page(NO_HOST if unknown else NO_ANSWER, url)
    except (OSError, ValueError, HTTPException):
        return Page(NO_ANSWER, url)


def address(url: str) -> str:
    """The API address for a repository front page, because github.com limits page views."""
    repo = github_repo(url)
    return f"{GITHUB}/{repo}" if repo else url


def _squeeze(text: str) -> str:
    return re.sub(r"[\W_]+", "", text.lower())


def shows_name(name: str, page: Page) -> bool:
    """False when a page with real text never mentions the tool, as on a parked domain."""
    source, host = html.unescape(page.body).lower(), host_of(page.url)
    if host not in name.lower():
        source = source.replace(host, " ")
    text = re.sub(r"(?s)<(script|style)\b.*?</\1>|<[^>]+>", " ", source)
    if len(re.sub(r"\s+", " ", text)) < MIN_VISIBLE_TEXT:
        return True
    if _squeeze(name) in _squeeze(source) or _squeeze(name) in _squeeze(text):
        return True
    return all(word in source for word in re.findall(r"\w{3,}", name.lower()))


def check_answer(page: Page) -> Verdict | None:
    """The verdict of a page that did not answer with 2xx, or None."""
    if page.status == NO_HOST:
        return "failing", "the host name does not resolve"
    if page.status in (404, 410):
        return "failing", f"HTTP {page.status}"
    if not 200 <= page.status < 300:
        return "blocked", f"HTTP {page.status}" if page.status else "no answer"
    return None


def check_site(entry: Json, page: Page) -> Verdict:
    refused = check_answer(page)
    if refused or github_repo(entry["url"]):
        return refused or ("ok", "")
    if host_of(page.url) != host_of(entry["url"]):
        return "moved", f"now redirects to {host_of(page.url)}"
    if not shows_name(entry["name"], page):
        return "name-missing", "the page does not mention the name"
    return "ok", ""


def check_repo(entry: Json, page: Page, today: date) -> Verdict:
    refused = check_answer(page)
    if refused:
        return refused[0], f"repository: {refused[1]}"
    data = json.loads(page.body)
    if data["full_name"].lower() != str(github_repo(entry["repo"])).lower():
        return "moved", f"the repository is now https://github.com/{data['full_name']}"
    if data["archived"]:
        return "archived", "the repository is archived"
    if not data["license"]:
        return "no-license", "GitHub finds no license in the repository"
    pushed = date.fromisoformat(data["pushed_at"][:10])
    if today - pushed > STALE_AFTER:
        return "stale", f"no push since {pushed}"
    return "ok", ""


def links_of(entry: Json) -> list[str]:
    repo = entry["repo"] if entry["open_source"] else ""
    return [link for link in (entry["url"], repo, entry["api"], entry["mcp_server"]) if link]


def check_entry(entry: Json, pages: dict[str, Page], today: date) -> Json:
    verdicts = [check_site(entry, pages[address(entry["url"])])]
    if entry["open_source"]:
        verdicts.append(check_repo(entry, pages[address(entry["repo"])], today))
    result: Json = {"state": min((state for state, _ in verdicts), key=SEVERITY.index)}
    notes = [note for _, note in verdicts if note]
    if notes:
        result["note"] = "; ".join(notes)
    dead = {}
    for key in ("api", "mcp_server"):
        refused = check_answer(pages[address(entry[key])]) if entry[key] else None
        if refused and refused[0] == "failing":
            dead[key] = refused[1]
    return {**result, "dead_links": dead} if dead else result


def with_history(result: Json, previous: Json) -> Json:
    """Two failing weeks in a row make an entry broken; a week without a verdict keeps the count."""
    runs = int(previous.get("bad_runs", 0))
    if result["state"] == "failing":
        state = "broken" if runs + 1 >= BROKEN_AFTER else "failing"
        return {**result, "state": state, "bad_runs": runs + 1}
    return {**result, "bad_runs": runs} if result["state"] == "blocked" and runs else result


def check_all(entries: list[Json], fetch: Fetch, today: date, old: Json) -> Json:
    wanted = sorted({address(link) for entry in entries for link in links_of(entry)})
    with ThreadPoolExecutor(WORKERS) as pool:
        pages = dict(zip(wanted, pool.map(fetch, wanted), strict=True))
    results = {
        entry["slug"]: with_history(
            check_entry(entry, pages, today), old["entries"].get(entry["slug"], {})
        )
        for entry in entries
    }
    return {"checked": today.isoformat(), "entries": dict(sorted(results.items()))}


def to_fix(health: Json) -> list[str]:
    """One line per problem; a site that refuses scripts is not a problem."""
    lines = []
    for slug, info in health["entries"].items():
        if info["state"] not in ("ok", "blocked"):
            lines.append(f"- {info['state']}: entries/{slug}.toml ({info['note']})")
        for key, note in info.get("dead_links", {}).items():
            lines.append(f"- dead link: entries/{slug}.toml ({key}: {note})")
    return lines


def report(health: Json) -> str:
    lines = to_fix(health)
    blocked = [slug for slug, info in health["entries"].items() if info["state"] == "blocked"]
    out = [f"Link health, {health['checked']}:", "", *(lines or ["Nothing to fix."])]
    if blocked:
        out += ["", f"No verdict, the site refuses scripts: {', '.join(blocked)}"]
    return "\n".join(out) + "\n"


def main(argv: list[str], root: Path = ROOT, fetch: Fetch = http_fetch) -> int:
    def option(name: str) -> str | None:
        return argv[argv.index(name) + 1] if name in argv else None

    now = option("--now")
    today = date.fromisoformat(now) if now else datetime.now(UTC).date()
    only = {Path(arg).stem for arg in argv if arg.endswith(".toml")}
    entries = [e for e in load_entries(root) if not only or e["slug"] in only]
    try:
        health = check_all(entries, fetch, today, load_health(root))
    except RateLimitedError as exc:
        print(f"rate limited ({exc}); nothing was marked", file=sys.stderr)
        return 3
    if "--no-write" not in argv and not only:
        path = root / "data" / "health.json"
        path.write_text(json.dumps(health, indent=2) + "\n", encoding="utf-8")
    text = report(health)
    print(text, end="")
    target = option("--report")
    if target:
        Path(target).write_text(text, encoding="utf-8")
    return 1 if to_fix(health) else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
