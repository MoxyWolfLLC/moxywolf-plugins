# seo-research

Topic-first SEO and audience research for MoxyWolf, in place of Ahrefs, Semrush and SparkToro. Type a topic like ODRL and find out who searches it and how many, what people search around it, how aware they are, who ranks, what AI answers cite and where the audience gathers. My own sites get rank, backlink, competitor-gap, crawl and AI-answer checks on a second tab.

All data comes from Composio tools one call at a time, on Composio's instant accounts: no vendor signup, no API key, billed to the Composio wallet. Every skill prices the run first, asks before anything over $1, and stops before the month passes $25.

## Install

Add the marketplace once, then install the plugin:

```bash
claude plugin marketplace add MoxyWolfLLC/moxywolf-plugins
claude plugin install seo-research@moxywolf-plugins
```

If the marketplace is already added, run `claude plugin marketplace update moxywolf-plugins` first. In Cowork, use **Personal plugins**, then **Refresh**, then install. The plugin needs Node on the machine, because the dashboard server runs with it.

## Setup

There's nothing to sign up for. The plugin uses the Composio connector that's already in your account, on Composio's instant accounts. No vendor signup, no API key. Composio bills each call to its wallet. Search Console is the one optional extra: connect it in Composio and `rank-watch` adds clicks and impressions. Without it, `rank-watch` still runs.

Set `SEO_RESEARCH_DATA` only if the data folder isn't under the Google Drive GitHub folder. Otherwise leave it empty.

## The skills

| Skill | What it does | Usual cost |
|---|---|---|
| `topic-research` | One topic in, one report out: monthly searches, 12-month trend, difficulty, top countries, surrounding searches and questions with volumes, each tagged with a Schwartz awareness stage, a stage strip, an overall awareness level, clusters, who ranks, what AI answers cite, and the audience map. Saves a dated snapshot and says what changed. | about $0.57 |
| `rank-watch` | Top-10 checks on each site's tracked keywords, plus Search Console when that connection exists. | about $0.02 a site |
| `link-watch` | Backlink totals and referring domains per site and competitor, new and lost since last time. | $0.05 to $0.30 a domain |
| `competitor-gap` | Keywords a competitor ranks for that my site doesn't, and their top pages. Hands ideas to searchfit-seo. | about $0.30 |
| `site-crawl` | Hard numbers on broken, duplicate and non-indexable pages. Hands them to `searchfit-seo:seo-audit`. | about $0.05 for 500 pages |
| `ai-answer-watch` | Runs each site's prompts through ChatGPT answers and logs whether the site is cited. Hands to `searchfit-seo:ai-visibility`. | about $0.22 for 10 prompts |
| `audience-map` | The SparkToro stand-in, labeled as one: sites in the topic, subreddits, X accounts, podcasts, YouTube channels, LinkedIn posts, pages and groups, job titles. Panels no API can fill show as not available. | about $0.30 |

Prices, the slugs behind them and the date they were read: `references/prices.md`. Where each number comes from and its caveat: `references/sources.md`.

## The dashboard

`open_dashboard` opens the dashboard inside Claude as an MCP app: the topic search first, a My topics list (find, group, sort, eight at a time, tick and re-run), the topic report with its awareness level and stage strip, and a My sites tab where sites, keywords and competitors are added or removed. Spend against the $25 cap sits in the header.

The dashboard never spends. A Research or Run press shows the cost, asks, and then sends a chat message such as “Run topic-research for “ODRL” (dashboard estimate about $0.57).” Claude runs the skill, which checks the cap and asks again before anything over $1. Where MCP apps don't render, `open_dashboard` returns the same numbers as text, and every action works by asking Claude in chat.

The server is `server/index.mjs`, started by `.mcp.json` with Node over stdio. It has no dependencies, opens no network connection and holds no key. Its six tools are `open_dashboard`, `get_snapshots`, `get_spend`, `log_spend`, `save_topic` and `save_site`. The last two edit only `topics.json` and `sites.json`.

## Where the data lives

Dated JSON files in the `MoxyWolfLLC/Projects` repository, under `MW Plugins/seo-research-data/`: one folder per topic and per site, one file per run, every number with its source and read date, plus `topics.json`, `sites.json` and a monthly spend log. `references/snapshots.md` is the one description of the paths and shapes. The server finds the folder from `SEO_RESEARCH_DATA`, or by looking under the Google Drive GitHub folder. Supabase is the later step once the topic list outgrows files.

## What it doesn't do

- It doesn't sign up for anything, add a key, or start a Composio connection. Search Console stays off until Dorian connects it.
- It doesn't measure an audience. No search engine says who typed a query, and gender, age, affinity scores and tool use need a browsing panel no API sells.
- It doesn't match Ahrefs' backlink index. The numbers are good for trends and new or lost links.
- It doesn't replace searchfit-seo's audits and strategy; it hands numbers to them.

## Version history

- **0.1.2** (2026-12-14): shortens the plugin description to 449 characters, under the 500 claude.ai accepts for publishing. No code change.
- **0.1.1** (2026-12-14): adds `GOVERNANCE.md` with a risk tier for every skill, and Install and Setup sections in this README. No code change.
- **0.1.0** (2026-12-14, SEO-001): first release. Seven skills, the price table, the snapshot rules and the dashboard server.
