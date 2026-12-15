---
name: rank-watch
description: >-
  Checks where each of my sites ranks in Google's top 10 for its tracked
  keywords, and adds Google Search Console clicks, impressions and positions
  when Search Console is already connected in Composio. Reads sites.json,
  writes a dated rank snapshot per site and reports what moved since the last
  check. About $0.02 a site for 25 keywords, on Composio's instant account.
  Use when the user says “check my rankings”, “where do I rank for”, “rank
  watch”, “what moved in Google”, “track keyword X for stigviewer.com”,
  “weekly rank check”, or presses Check rankings on the seo-research
  dashboard.
argument-hint: "[domain | all]"
---

# rank-watch

A weekly top-10 check on each site's keyword list, plus Search Console's own
numbers when that connection already exists. It writes one snapshot per site
and says what moved.

`references/` below is this plugin's references folder
(`${CLAUDE_PLUGIN_ROOT}/references/`).

## Cost first

Before any paid call:

1. Estimate the run from `references/prices.md`: $0.0006 a keyword for the
   top-10 check, so about $0.02 for 25 keywords. Search Console is free. Add up
   every site in the run.
2. Call the seo-research server's `get_spend` tool. If it isn't there, the SEO Research
   connector isn't connected: stop and say so.
3. If this month's spend plus the estimate would pass $25, stop. Say how much
   is left and what the run needs.
4. If the run is over $1, state the total and the calls behind it and wait for
   a yes.
5. In a scheduled run, still do steps 1 to 3. Never ask: if the run is over $1,
   stop and report what it would have cost.
6. After the run, call `log_spend` with the skill (`rank-watch`), the target
   (the domain, or `all`), the estimate, the actual cost if Composio stated
   one, and each slug with its count.

## Tools

Paid calls go through Composio, with `COMPOSIO_MULTI_EXECUTE_TOOL` on the
Composio connector. These run on Composio's instant account. Never call
`COMPOSIO_MANAGE_CONNECTIONS`, and never ask the user for a signup or an API
key.

- `DATAFORSEO_CREATE_SERP_GOOGLE_ORGANIC_TASK_POST`, one task per keyword
- `DATAFORSEO_GET_SERP_GOOGLE_ORGANIC_TASK_ADVANCED_BY_ID`, to read each back
- `GOOGLE_SEARCH_CONSOLE_SEARCH_ANALYTICS_QUERY`, free, only when a Search
  Console connection already exists

**Search Console.** This tool needs Dorian's own Google sign-in, which only he
can make. Use it only when Composio shows an existing, active Search Console
connection. When it doesn't, say plainly “Search Console isn't connected, so
this uses the top-10 checks alone” and carry on. Never start the connection.

## Steps

1. Read `sites.json`. Take the site named, or every site for `all`.
2. Post a top-10 task for each tracked keyword. Read each back. For each
   keyword record the site's best position and URL, or `null` with a note when
   the site isn't in the top 10.
3. If Search Console is connected, query the last 28 days by query for the
   site: clicks, impressions and average position. Otherwise set
   `"search_console": {"connected": false, "rows": []}`.
4. Work out `avg_position` over the keywords that ranked, and say how many
   didn't.
5. Save and compare as below.

## Where it saves

Save `sites/<domain>/rank/<YYYY-MM-DD>.json` with the seo-research server's
`save_snapshot` tool (`path` is that path, `data` the snapshot). A second run that day is
`<YYYY-MM-DD>-2.json`. The shape is the rank snapshot in
`references/snapshots.md`, with `schema` `seo-research/site-rank/1`.

- Compare with the newest earlier snapshot (`get_snapshots`) and write
  `changes_since`: keywords that moved up or down, entered or left the top 10,
  and the change in average position. The first run writes
  `{"previous": null, "lines": ["First run"]}`.
- Every number carries `source` (the slug it came from) and `read_at`, at the
  list level at least. A value nobody could read is `null` with a `note`.
- Call `log_spend`, then `save_snapshot`. Nothing goes into a file or a commit:
  the server keeps topics, sites, spend and snapshots in one store the whole org
  shares.

## Reply

Per site: what moved, what entered or left the top 10, average position and
whether Search Console was in it. Then the run's cost.
