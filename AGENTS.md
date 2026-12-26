# Submitting a tool (for AI agents and people)

1. Fork this repo and branch from `develop`.
2. Add one file: `entries/<slug>.toml` (template below). The slug is the tool's name in lowercase with hyphens.
3. Do not edit `README.md`, `tools.json`, `docs/` or `data/`. They are generated after merge or kept by the maintainer.
4. Run `python scripts/validate.py entries/<slug>.toml` (Python 3.11+, no installs needed).
5. Open a pull request to `develop` titled `Add <Name>` and tick the checklist. One product per pull request.
6. If CI is red, read its message and push the fix to the same branch.

Rules: one entry per product. Tools only, no agencies or services. No affiliate, tracking or shortened links. Links are plain Markdown links; we make no promise about link attributes or rankings. Reviewed within 48 hours. No fork? Use the "Add a tool" issue form.

## Template

```toml
name = "Example Rank Tracker"
url = "https://example.com/"   # https, no query string
category = "rank-tracking"     # keyword-research | rank-tracking | technical-audit | backlinks | content
                               # | local | ai-visibility | llms-txt | schema | apis-mcp
blurb = "Tracks daily keyword positions on Google and Bing."   # one sentence, 140 characters at most
pricing = "freemium"           # free | freemium | paid
free_tier = true               # a timed trial or a one-time credit is false
open_source = false            # true needs repo
repo = ""                      # GitHub URL, or ""
api = ""                       # API docs URL, or ""
mcp_server = ""                # vendor's MCP server repo or docs URL, or ""
maintainer = false             # true only for the maintainer of this list
```

Use `""` for a field that does not apply. The fields are explained in [docs/how-tools-are-selected.md](docs/how-tools-are-selected.md).

## What CI checks

CI opens no website. It checks that:

- only one file under `entries/` changed;
- all fields are there, with the right types and values, and the file name matches the name;
- the blurb starts with a capital letter, ends with a period, has at most 140 characters and does not start with the name;
- every address is https without a query string and not on a blocked domain;
- no other entry has the same host or repository (hosts in `data/shared_hosts.txt`, such as github.com, may have one entry per page);
- `pricing` and `free_tier` fit together, and `open_source = true` has a `github.com` repository.

## Common rejections

- A generated file was edited -> remove that change; it is rendered after merge.
- Agency, service, course or blog -> not accepted; tools only.
- Second entry for a product or host -> edit the existing file.
- `?ref=`, `utm_` or a shortened link -> use the plain product URL.
- Marketing blurb ("best", "#1", promised rankings) -> say what the tool does.
- `open_source = true` without a repository and a license that GitHub detects -> add the license or set `false`.
- `free_tier = true` for a timed trial -> set `free_tier = false` and `pricing = "paid"`.
