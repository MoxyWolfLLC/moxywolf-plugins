# seo-research

Topic-first SEO and audience research for MoxyWolf, in place of Ahrefs, Semrush and SparkToro. Type a topic like ODRL and find out who searches it and how many, what people search around it, how aware they are, who ranks, what AI answers cite and where the audience gathers. My own sites get rank, backlink, competitor-gap, crawl and AI-answer checks on a second tab.

All data comes from Composio tools one call at a time, on Composio's instant accounts: no vendor signup, no API key, billed to the Composio wallet. Every skill prices the run first, asks before anything over $1, and stops before the month passes $25.

## Install

Add the marketplace once, then install the plugin:

```bash
claude plugin marketplace add MoxyWolfLLC/moxywolf-plugins
claude plugin install seo-research@moxywolf-plugins
```

If the marketplace is already added, run `claude plugin marketplace update moxywolf-plugins` first. In Cowork, use **Personal plugins**, then **Refresh**, then install.

The plugin carries the skills; the dashboard and the data come from the **SEO Research** connector. An org owner adds it once in claude.ai as a custom connector, with the server's address (which carries its secret token) from the Vercel project `moxywolf-mcp`. Everyone in the org then connects to it, on the web, the desktop app or a phone, with no Mac running.

## Setup

There's nothing to sign up for. The plugin uses the Composio connector that's already in your account, on Composio's instant accounts. No vendor signup, no API key. Composio bills each call to its wallet. Search Console is the one optional extra: connect it in Composio and `rank-watch` adds clicks and impressions. Without it, `rank-watch` still runs.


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

Each Research or Run button shows its cost, and one press runs it: the dashboard calls the server's own `run_topic_research` or `run_site_check`, the server makes the DataForSEO calls through Composio's instant account, saves the snapshot and the spend line, and the result fills the dashboard. No message goes to the chat and no model is involved. A press that would pass the $25 cap is refused and says so. A dashboard topic run covers volume, trend, difficulty, related searches with stages, the top 10, and ChatGPT's citations; the audience map, Google Trends countries and keyword clustering stay with the skills in chat. Where MCP apps don't render, `open_dashboard` returns the same numbers as text, and every action works by asking Claude in chat.

The server is `server/index.mjs`, served on Vercel as MCP over HTTP at `/mcp/<token>` by the shared host's `mcp-host/api/mcp.mjs`, with no dependencies. It holds one paid key, `COMPOSIO_API_KEY`, used only by `server/research.mjs`: Dorian's Composio consumer key, which bills his Composio wallet through Composio Connect (a project key would go through the tool router and bill its project's org). A wrong token gets a 404. Its ten tools are `open_dashboard`, `get_snapshots`, `get_spend`, `log_spend`, `save_topic`, `save_site`, `save_snapshot`, `run_topic_research`, `run_site_check` and `get_job`. A run started from the dashboard answers at once with a job, and the server finishes it after answering. `save_topic` and `save_site` edit only `topics.json` and `sites.json`; `save_snapshot` adds one dated snapshot and never overwrites one.

## Where the data lives

One Supabase table, `public.seo_research_files` in the research-pipeline project, shared by the whole org and reachable only through two functions that check the connector's token: one row per topic or site snapshot, every number with its source and read date, plus `topics.json`, `sites.json` and the spend log, under the same paths the files used. `references/snapshots.md` is the one description of the paths and shapes. The old `MW Plugins/seo-research-data/` folder in the Projects repository is the archive of runs before 0.2.0.

## What it doesn't do

- It doesn't sign up for anything, add a key, or start a Composio connection. Search Console stays off until Dorian connects it.
- It doesn't measure an audience. No search engine says who typed a query, and gender, age, affinity scores and tool use need a browsing panel no API sells.
- It doesn't match Ahrefs' backlink index. The numbers are good for trends and new or lost links.
- It doesn't replace searchfit-seo's audits and strategy; it hands numbers to them.

## One connector

The SEO Research connector is the only one the organization needs for MoxyWolf's MCP apps. This dashboard and STORIFY's story canvas both come from that one connector, the one the organization already has. Since the switch of 2026-12-31 the shared host of STO-002 serves both from the Vercel project `moxywolf-mcp`, at the address the project had before, `seo-research-mcp-cyan.vercel.app`, which still answers. The record is `docs/evidence/storify/host-rename.md`. A client opening the story canvas is not recorded there yet.

## Version history

- **0.5.2** (2026-12-31): a test only. The monthly-cap test seeded its spend line under December 2026, so it failed from the first day of January 2027; it now seeds the month of the day it runs. No tool changes.
- **0.5.1** (2026-12-31, STO-002): after the host switch the old hosted entry point, `server/vercel.json` and `server/api/`, is removed, since the shared host in `mcp-host/` serves the dashboard. The One connector note names the Vercel project as it is now, `moxywolf-mcp`. No tool changes its name, schema or behaviour.
- **0.5.0** (2026-12-29, STO-002): the dashboard is also served by the shared host in `mcp-host/`, which mounts it beside STORIFY's story canvas through the new `server/app.mjs`, and no tool changes its name, schema or behaviour.
- **0.4.0** (2026-12-15, SEO-008): a site's checks are checkboxes, ticked by default, and Run checked starts them together, each as its own run. Suggest buttons on a site's keywords and competitors propose what to track: the keywords the site ranks for and the sites sharing them (Ahrefs), or, for a site that doesn't rank yet, Google Ads ideas from the saved topics and the domains most often in their top 10. Tick the ones you want and Add checked. In a topic report, each ranking and cited page is a link, and each row opens to show the page's title, address and snippet (new runs save them). New tool: `suggest_for_site`.
- **0.3.3** (2026-12-15, SEO-007): a run's progress, result and error show where it was pressed. Update research shows them in the report, under its header, and its button reads Updating… while it runs; a site check shows them in that site's panel; Research it and Re-run keep them at the top.
- **0.3.2** (2026-12-15, SEO-006): a finished run reads as new. My topics shows the last run's time in your time zone ("Today, 6:51 AM") instead of "Yesterday" for a morning run, and "No searches to grade" instead of "not run" for a topic with no volumes. After a run the page says what changed against the run before. The report has an Update research button and a Past runs list; any saved run opens with `open_dashboard {topic, run}`, and no run is ever changed.
- **0.3.1** (2026-12-15, SEO-005): a dashboard run no longer shows "Request timed out". A press starts the run and gets an answer at once; the server finishes the run after answering (Vercel's waitUntil), and the dashboard asks every 4 seconds how it stands with the new `get_job` tool. Runs now bill Dorian's Composio wallet through his consumer key.
- **0.3.0** (2026-12-15, SEO-004): a dashboard button runs the research itself. The server holds a scoped Composio key and runs `run_topic_research` and `run_site_check`, checking the $25 cap first and logging what Composio charged, even for a run that fails part way. The dashboard sends no chat message, so claude.ai no longer asks to let the app message Claude and no text appears below the app.
- **0.2.1** (2026-12-14): a Research or Run button runs on one press, with no second "Send to Claude" button; only a press that would pass the $25 cap is stopped. The My sites list gets a disclosure triangle like My topics, and the dashboard no longer names topics.json, sites.json or the Projects repo. Also fixes the dashboard's search card. It is a flex row that `.card` turned into a column, so the field's 320px flex basis became its height and the field filled the card; the field now spans the card with the buttons beside or below it, and long source slugs wrap inside their cards.
- **0.2.0** (2026-12-14, SEO-002): the dashboard server runs on Vercel and keeps its data in Supabase, so anyone in the org opens it from claude.ai through the SEO Research connector without Dorian's Mac. Adds `save_snapshot`; the skills save through it instead of writing files and committing. `.mcp.json` is gone: the plugin starts no server of its own.
- **0.1.2** (2026-12-14): shortens the plugin description to 449 characters, under the 500 claude.ai accepts for publishing. No code change.
- **0.1.1** (2026-12-14): adds `GOVERNANCE.md` with a risk tier for every skill, and Install and Setup sections in this README. No code change.
- **0.1.0** (2026-12-14, SEO-001): first release. Seven skills, the price table, the snapshot rules and the dashboard server.
