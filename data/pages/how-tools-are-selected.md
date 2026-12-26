# How are tools selected for this list?

A tool gets in when it does one clear SEO or AI-search job, its site works, and its pricing can be read. We do not rank tools, and nobody can pay for a place.

## What fits

- Software that somebody can use: a web app, a desktop program, a plugin, a library, an API or an MCP server.
- One entry per product. A product with several features gets one entry, in the group of its main job.

## What does not fit

- Agencies, freelancers and done-for-you services.
- Shops for links or guest posts.
- Courses, blogs, newsletters and other lists.
- Waiting lists and pages without a working product.

## What the fields mean

| Field | Meaning |
| --- | --- |
| `pricing = "free"` | There is no paid plan. |
| `pricing = "freemium"` | There is a free version or a free quota that renews, next to paid plans. |
| `pricing = "paid"` | You pay after a trial, or from the first day. |
| `free_tier` | `true` for free and freemium tools. A timed trial or a one-time credit is `false`. |
| `open_source` | `true` when the code is in a GitHub repository with a license. |
| `api`, `mcp_server` | The vendor's own page about it: documentation, a product page or a repository. `""` when there is none. |
| `maintainer` | `true` when the maintainer of this list made the tool. |

## Review

1. CI checks the file: fields, address, duplicates and blurb. It opens no website.
2. A person opens the site and the pricing page and compares them with the fields.
3. The entry is merged with a merge commit. The target is 48 hours.

## The weekly check

`scripts/health.py` asks every site, API page, MCP page and GitHub repository once a week and writes the result to `tools.json`.

| Status | Meaning |
| --- | --- |
| `ok` | The site answers on its own host and shows the name of the tool. |
| `failing` | HTTP 404 or 410, or the host name does not resolve, for the first week. |
| `broken` | The same for a second week in a row. |
| `blocked` | No verdict: the site refuses scripts (401, 403, 429), has a server error or does not answer. |
| `moved` | The site redirects to another host, or the repository has a new name. |
| `name-missing` | The page answers but never mentions the tool, as on a parked domain. |
| `archived`, `stale`, `no-license` | The GitHub repository is archived, had no push for 12 months, or has no license. |

MCP servers are not contacted; only their documentation page is opened. The results go into one "Link health" issue. A person decides what happens to an entry; no script removes one.
