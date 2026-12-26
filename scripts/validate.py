"""Validate entries/*.toml without network access. Exit 1 and print each problem if any fail.

Usage: python scripts/validate.py                    (every entry)
       python scripts/validate.py entries/a.toml     (only these files, duplicates against all)
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

from common import (
    OPTIONAL,
    REQUIRED,
    ROOT,
    SLUG,
    Json,
    github_repo,
    host_of,
    is_blocked,
    load_categories,
    load_words,
    page_key,
    read_entry,
    slugify,
)

MAX_BLURB = 140
PRICING = ("free", "freemium", "paid")
BOOLEANS = ("free_tier", "open_source", "maintainer")
MAY_BE_EMPTY = ("repo", "api", "mcp_server")
SALES_WORDS = re.compile(
    r"#\s?1\b|\b(?:best(?! practices?\b)|ultimate|leading|world[- ]class|revolutionary|"
    r"game[- ]chang\w+|cutting[- ]edge|top[- ]rated|must[- ]have|guarantee\w*|skyrocket\w*|boosts?|"
    r"rank(?:s|ing)? (?:higher|first|faster|better))\b",
    re.IGNORECASE,
)


def _check_types(label: str, fields: Json) -> list[str]:
    problems = []
    for key, value in fields.items():
        if key in BOOLEANS and not isinstance(value, bool):
            problems.append(f"{label}: '{key}' must be true or false")
        elif key not in BOOLEANS and not isinstance(value, str):
            problems.append(f"{label}: '{key}' must be a string")
        elif key not in (*BOOLEANS, *MAY_BE_EMPTY) and not value.strip():
            problems.append(f"{label}: '{key}' must not be empty")
        elif key not in BOOLEANS and not value.isprintable():
            problems.append(f"{label}: '{key}' has a line break or a hidden character")
    return problems


def _check_link(label: str, key: str, url: str, blocked: set[str]) -> list[str]:
    host = host_of(url)
    if not url.startswith("https://") or "." not in host or re.search(r"[\s()\[\]<>|`\"\\]", url):
        return [f"{label}: '{key}' must be an https URL"]
    if "?" in url:
        return [f"{label}: '{key}' must have no query string; remove ?ref=, utm_ and similar parts"]
    if is_blocked(host, blocked):
        return [f"{label}: '{host}' is a shortener, affiliate or directory domain; link the tool"]
    return []


def _check_pricing(label: str, fields: Json) -> list[str]:
    if fields["pricing"] not in PRICING:
        return [f"{label}: pricing must be one of {', '.join(PRICING)}"]
    if fields["pricing"] == "paid" and fields["free_tier"]:
        return [
            f"{label}: a paid tool has free_tier = false; a timed trial or a one-time credit is "
            "not a free tier"
        ]
    if fields["pricing"] != "paid" and not fields["free_tier"]:
        return [
            f"{label}: a {fields['pricing']} tool has free_tier = true; if it only has a trial, "
            'set pricing = "paid"'
        ]
    return []


def _check_repo(label: str, fields: Json) -> list[str]:
    if fields["open_source"] and not fields["repo"]:
        return [f"{label}: 'repo' is required when open_source = true"]
    if fields["repo"] and not github_repo(fields["repo"]):
        return [f"{label}: 'repo' must look like https://github.com/<owner>/<name>, or be \"\""]
    return []


def _check_blurb(label: str, blurb: str, name: str) -> list[str]:
    problems = []
    if re.match(rf"{re.escape(name)}(?=[\s.,!?:-])", blurb, re.IGNORECASE):
        problems.append(f"{label}: blurb must not start with the name '{name}'")
    if not re.match(r"[A-Z0-9]", blurb) or not blurb.endswith("."):
        problems.append(f"{label}: blurb must start with a capital letter and end with a period")
    if len(blurb) > MAX_BLURB:
        problems.append(f"{label}: blurb is {len(blurb)} characters; the limit is {MAX_BLURB}")
    if re.search(r"://|[`|<>\[\]]", blurb):
        problems.append(f"{label}: blurb must be plain text without links, code or tags")
    sales = SALES_WORDS.search(blurb)
    if sales:
        problems.append(f"{label}: blurb must say what the tool does; remove '{sales.group(0)}'")
    return problems


def check_entry(entry: Json, categories: set[str], blocked: set[str]) -> list[str]:
    label = f"entries/{entry['slug']}.toml"
    fields = {k: v for k, v in entry.items() if k != "slug"}
    problems = [f"{label}: missing required field '{key}'" for key in REQUIRED if key not in fields]
    unknown = set(fields) - set(REQUIRED) - set(OPTIONAL)
    if unknown:
        problems.append(f"{label}: unknown field(s) {', '.join(sorted(unknown))}")
    problems = problems or _check_types(label, fields)
    if problems:
        return problems
    if not SLUG.fullmatch(entry["slug"]) or entry["slug"] != slugify(fields["name"]):
        problems.append(
            f"{label}: file name must match the name; rename it to "
            f"entries/{slugify(fields['name'])}.toml"
        )
    if re.search(r"[`|<>\[\]]", fields["name"]):
        problems.append(f"{label}: name must be plain text without links, code or tags")
    if fields["category"] not in categories:
        problems.append(f"{label}: category must be one of {', '.join(sorted(categories))}")
    for key in ("url", *MAY_BE_EMPTY):
        if key == "url" or fields[key]:
            problems += _check_link(label, key, fields[key], blocked)
    problems += _check_pricing(label, fields) + _check_repo(label, fields)
    return problems + _check_blurb(label, fields["blurb"], fields["name"])


def _unique_keys(entry: Json, shared: set[str]) -> set[str]:
    """What no two entries may share: the host (the page on a shared host) and the repository."""
    url, repo = str(entry.get("url", "")), str(entry.get("repo", ""))
    host = host_of(url)
    return {page_key(url) if host in shared else host, page_key(repo)} - {""}


def check_duplicates(entries: list[Json], shared: set[str], only: set[str] | None) -> list[str]:
    owner: dict[str, str] = {}
    clashes: dict[tuple[str, str], str] = {}
    # Files outside `only` come first, so an entry that was there before owns its host.
    for entry in sorted(entries, key=lambda e: (only is not None and e["slug"] in only, e["slug"])):
        for key in sorted(_unique_keys(entry, shared)):
            first = owner.setdefault(key, entry["slug"])
            if first != entry["slug"]:
                clashes.setdefault((entry["slug"], first), key)
    return [
        f"entries/{new}.toml: {key} already has an entry in entries/{old}.toml; one entry per "
        "product, so edit that file"
        for (new, old), key in clashes.items()
        if only is None or new in only
    ]


def validate(root: Path = ROOT, only: set[str] | None = None) -> list[str]:
    """Check every entry, or only the slugs in `only` (duplicates are checked against all)."""
    categories = {str(c["id"]) for c in load_categories(root)}
    blocked = load_words("blocked_domains.txt", root)
    problems: list[str] = []
    entries: list[Json] = []
    for path in sorted((root / "entries").glob("*.toml")):
        selected = only is None or path.stem in only
        entry, error = read_entry(path)
        if entry is None:
            problems += [str(error)] if selected else []
            continue
        entries.append(entry)
        if selected:
            problems += check_entry(entry, categories, blocked)
    return problems + check_duplicates(entries, load_words("shared_hosts.txt", root), only)


def main(argv: list[str], root: Path = ROOT) -> int:
    missing = [arg for arg in argv if not (root / "entries" / f"{Path(arg).stem}.toml").exists()]
    if missing:
        print("\n".join(f"{arg}: file not found" for arg in missing))
        return 1
    only = {Path(arg).stem for arg in argv} if argv else None
    problems = validate(root, only)
    for problem in problems:
        print(problem)
    checked = len(only) if only is not None else len(list((root / "entries").glob("*.toml")))
    print(f"{checked} entries checked, {len(problems)} problems")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
