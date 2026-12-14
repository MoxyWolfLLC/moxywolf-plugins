---
name: site-crawl
description: >-
  Crawls one of my sites with DataForSEO's on-page crawler through Composio's
  instant account and records hard numbers only: pages crawled, broken pages,
  duplicate titles and non-indexable pages. About $0.05 for 500 pages. Writes
  a dated crawl snapshot and hands the numbers to searchfit-seo's seo-audit,
  which stays the audit. Use when the user says “crawl my site”, “site
  crawl”, “broken pages on”, “duplicate titles”, “non-indexable pages”, “how
  many pages does Google see”, or presses Crawl site on the seo-research
  dashboard.
argument-hint: "<domain> [--max-pages 500]"
---

# site-crawl

Numbers from a real crawl, for the audit skill to reason over. This skill gives
no advice of its own.

`references/` below is this plugin's references folder
(`${CLAUDE_PLUGIN_ROOT}/references/`).

## Cost first

Before any paid call:

1. Estimate the run from `references/prices.md`: $0.001 per 10 crawled pages,
   so $0.05 for 500 pages. The reads afterwards are free. Default to 500 pages
   unless the user names a number.
2. Call the seo-research server's `get_spend` tool. If it isn't there, add up
   this month's `spend/<YYYY-MM>.jsonl` the way `references/snapshots.md` says.
3. If this month's spend plus the estimate would pass $25, stop. Say how much
   is left and what the run needs.
4. If the run is over $1 (more than 10,000 pages), state the total and the
   calls behind it and wait for a yes.
5. In a scheduled run, still do steps 1 to 3. Never ask: if the run is over $1,
   stop and report what it would have cost.
6. After the run, call `log_spend` with the skill (`site-crawl`), the target
   (the domain), the estimate, the actual cost if Composio stated one, and each
   slug with its count.

## Tools

All calls go through Composio, with `COMPOSIO_MULTI_EXECUTE_TOOL` on the
Composio connector. These run on Composio's instant account. Never call
`COMPOSIO_MANAGE_CONNECTIONS`, and never ask the user for a signup or an API
key.

- `DATAFORSEO_CREATE_ON_PAGE_TASK_POST`, basic mode, with `max_crawl_pages`
- `DATAFORSEO_GET_ON_PAGE_SUMMARY_BY_ID`, until the crawl reports finished
- `DATAFORSEO_GET_ON_PAGE_PAGES`
- `DATAFORSEO_GET_ON_PAGE_NON_INDEXABLE`
- `DATAFORSEO_GET_ON_PAGE_DUPLICATE_TAGS`

## Steps

1. Post the crawl task for the domain with the page limit.
2. Read the summary by task id until it says the crawl finished. Wait between
   reads; don't post a second task.
3. Read the pages, non-indexable pages and duplicate tags.
4. Record `pages_crawled`, `broken_pages` (4xx and 5xx, with URLs),
   `duplicate_titles` (with URLs) and `non_indexable` (with the reason the
   crawler gave). Numbers and URLs only.
5. Hand the numbers to `searchfit-seo:seo-audit`, which stays the audit. Don't
   copy its advice into the snapshot.
6. Save and commit as below.

## Where it saves

Write `sites/<domain>/crawl/<YYYY-MM-DD>.json` in the seo-research data folder
(`MW Plugins/seo-research-data/` in the MoxyWolfLLC/Projects repo; see
“Finding the folder” in `references/snapshots.md`). A second run that day is
`<YYYY-MM-DD>-2.json`. The shape is the crawl snapshot in
`references/snapshots.md`, with `schema` `seo-research/site-crawl/1` and
`"handed_to": "searchfit-seo:seo-audit"`.

- Compare with the newest earlier file in the same folder and write
  `changes_since`: pages crawled, broken pages, duplicate titles and
  non-indexable pages, up or down. The first run writes
  `{"previous": null, "lines": ["First run"]}`.
- Every number carries `source` (the slug it came from) and `read_at`, at the
  list level at least. A value nobody could read is `null` with a `note`.
- After `log_spend`, commit the files this run wrote in the MoxyWolfLLC/Projects
  repo, with any `topics.json`, `sites.json` or `spend/` changes the server left
  uncommitted. Push, then pull back so the local checkout stays current.

## Reply

The four numbers and their change, then what seo-audit made of them, then the
run's cost.
