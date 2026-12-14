---
name: competitor-gap
description: >-
  Finds the keywords a competitor ranks for that my site doesn't, and the
  competitor's top pages, using GetAnyAPI's ranked keywords, domain
  intersection, competitors and top pages through Composio's instant account.
  About $0.30 a competitor. Writes a dated gap snapshot and hands content ideas
  to searchfit-seo's competitor-analyzer and content-strategy instead of
  writing strategy itself. Use when the user says “keyword gap”, “what does
  tenable.com rank for that I don't”, “competitor gap”, “who are my organic
  competitors”, “competitor top pages”, “content gaps against”, or asks to
  compare a site with a competitor.
argument-hint: "<my-domain> [competitor-domain | all]"
---

# competitor-gap

Hard numbers on what a competitor ranks for and I don't. The thinking about
what to write stays with the searchfit-seo skills.

`references/` below is this plugin's references folder
(`${CLAUDE_PLUGIN_ROOT}/references/`).

## Cost first

Before any paid call:

1. Estimate the run from `references/prices.md`: about $0.30 a competitor
   (ranked keywords $0.10, intersection $0.10, top pages $0.05, and $0.05 once
   per run for the competitors list).
2. Call the seo-research server's `get_spend` tool. If it isn't there, add up
   this month's `spend/<YYYY-MM>.jsonl` the way `references/snapshots.md` says.
3. If this month's spend plus the estimate would pass $25, stop. Say how much
   is left and what the run needs.
4. If the run is over $1 (four or more competitors), state the total and the
   calls behind it and wait for a yes.
5. In a scheduled run, still do steps 1 to 3. Never ask: if the run is over $1,
   stop and report what it would have cost.
6. After the run, call `log_spend` with the skill (`competitor-gap`), the
   target, the estimate, the actual cost if Composio stated one, and each slug
   with its count.

## Tools

All calls go through Composio, with `COMPOSIO_MULTI_EXECUTE_TOOL` on the
Composio connector. These run on Composio's instant account. Never call
`COMPOSIO_MANAGE_CONNECTIONS`, and never ask the user for a signup or an API
key. Set each GetAnyAPI call's `max_cost_usd` to its Budget figure in
`references/prices.md`, so a source that costs more refuses instead of
charging.

- `GETANYAPI_SEO_COMPETITORS_DOMAIN`, organic competitors of my site
- `GETANYAPI_SEO_RANKED_KEYWORDS`, what the competitor ranks for
- `GETANYAPI_SEO_DOMAIN_INTERSECTION`, keywords both rank for
- `GETANYAPI_SEO_TOP_PAGES`, the competitor's top pages

## Steps

1. Read `sites.json` for my site and its competitors. If none are listed, run
   the competitors call and offer the top five to add with the server's
   `save_site` tool. Adding them is free.
2. For each competitor, read its ranked keywords and the intersection with my
   site. The gap is every keyword it ranks for that isn't in the intersection.
   Keep keyword, position and volume.
3. Read its top pages.
4. Hand the gap list and top pages to the searchfit-seo `competitor-analyzer`
   agent and the `searchfit-seo:content-strategy` skill for content ideas.
   Don't write strategy here. Traffic figures are modeled, so use them to rank,
   not to report.
5. Save and commit as below.

## Where it saves

Write `sites/<domain>/gap/<YYYY-MM-DD>.json` under my site's domain in the
seo-research data folder (`MW Plugins/seo-research-data/` in the
MoxyWolfLLC/Projects repo; see “Finding the folder” in
`references/snapshots.md`), one file per competitor. A second run that day is
`<YYYY-MM-DD>-2.json`. The shape is the gap snapshot in
`references/snapshots.md`, with `schema` `seo-research/site-gap/1`.

- Compare with the newest earlier file for the same competitor in that folder
  and write `changes_since`: gap keywords gained and closed. The first run
  writes `{"previous": null, "lines": ["First run"]}`.
- Every number carries `source` (the slug it came from) and `read_at`, at the
  list level at least. A value nobody could read is `null` with a `note`.
- After `log_spend`, commit the files this run wrote in the MoxyWolfLLC/Projects
  repo, with any `topics.json`, `sites.json` or `spend/` changes the server left
  uncommitted. Push, then pull back so the local checkout stays current.

## Reply

Per competitor: the size of the gap, its ten biggest keywords by volume, its
top pages and what the searchfit-seo skills suggested. Then the run's cost.
