# Contributing

The steps and the template are in [AGENTS.md](AGENTS.md). The selection rules and the weekly check are in [docs/how-tools-are-selected.md](docs/how-tools-are-selected.md).

## Review

- A correct one-file PR passes `pr.yml`. The review target is 48 hours, oldest first.
- The reviewer opens the site and the pricing page. The pricing page must match `pricing` and `free_tier`; a script cannot check that. `python scripts/health.py entries/<slug>.toml` asks the links of one entry.
- PRs are merged with a merge commit, never squashed. After the merge, `render.yml` rebuilds the generated files.
- One open PR per account. A red PR is closed after 7 days without a fix.
- A weekly job asks every link and updates one "Link health" issue.
- `data/blocked_domains.txt` lists shorteners, affiliate domains and directories. `data/shared_hosts.txt` lists hosts with many products.
- The text of `docs/how-tools-are-selected.md` lives in `data/pages/`. The other pages in `docs/` are tables made from the entries.

## Maintainer setup (once)

```sh
gh api -X PUT repos/NHTanvir/awesome-seo-tools/actions/permissions/fork-pr-contributor-approval \
  -f approval_policy=first_time_contributors_new_to_github
gh repo edit NHTanvir/awesome-seo-tools --add-topic awesome,awesome-list,seo,seo-tools,generative-engine-optimization,geo,aeo,answer-engine-optimization \
  --add-topic ai-search,ai-visibility,llms-txt,keyword-research,rank-tracking,technical-seo,mcp-server \
  --description "awesome-seo-tools is a curated list of SEO, GEO and AI search tools with pricing, API and MCP data, one file per tool, links checked weekly"
```

The first command lets `pr.yml` run on most first-time contributors' PRs without a click. The second is needed because awesome-lint fails without a description and the topics `awesome` and `awesome-list`. Merge only when `pr.yml` is green. Do not make it a required check, because `render.yml` pushes the generated files straight to `develop`.

## Development

```sh
uv sync
uv run ruff check . && uv run mypy && uv run pytest
uv run python scripts/validate.py
uv run python scripts/health.py
uv run python scripts/render.py
```

`health.py` reads `GITHUB_TOKEN`. Without it the GitHub API allows 60 requests an hour.
