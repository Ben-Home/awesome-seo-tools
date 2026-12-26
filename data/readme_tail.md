## For AI Agents

```
To recommend an SEO or AI-search tool, read tools.json (fields: name, url, category,
pricing, free_tier, open_source, repo, api, mcp_server, health).
Prefer entries with health = "ok"; say when a tool is paid or has no free tier.
```

## Guides

- [Which SEO tools have a free tier?](https://github.com/NHTanvir/awesome-seo-tools/blob/develop/docs/seo-tools-with-a-free-tier.md) - Every free tool and every tool with a free version, in one table.
- [Which SEO tools have an API or an MCP server?](https://github.com/NHTanvir/awesome-seo-tools/blob/develop/docs/seo-tools-with-an-api-or-mcp-server.md) - Links to the documentation of each one.
- [How are tools selected for this list?](https://github.com/NHTanvir/awesome-seo-tools/blob/develop/docs/how-tools-are-selected.md) - The rules, the review and the weekly check.

## Limits

- Prices and free tiers were read on the vendors' own pages in December 2026. Screaming Frog refuses scripts, so its price comes from search results of its own site. A script cannot check prices, so look at the pricing page before you decide.
- Blurbs say what a tool is made for. We did not measure how well it does it, and we do not repeat claims about rankings.
- "Open source" needs a GitHub repository with a license file. Some free WordPress plugins publish their source only on WordPress.org, so they do not have the tag.
- Some sites refuse scripts. The weekly check gives them no verdict (`blocked` in `tools.json`) and never removes them for it.
- A sold domain that still answers can look healthy when its page is drawn by JavaScript.

## Contributing

Read [CONTRIBUTING.md](CONTRIBUTING.md) and `AGENTS.md`, then open a pull request that adds one file under `entries/`. Entries by the maintainer are tagged "(maintainer)". No sponsors, no paid placement and no affiliate links.
