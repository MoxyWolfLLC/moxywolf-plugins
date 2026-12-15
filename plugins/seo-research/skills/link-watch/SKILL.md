---
name: link-watch
description: >-
  Tracks backlinks and referring domains for each of my sites and each
  competitor in sites.json. Reads DataForSEO backlink totals, pulls small
  Semrush lists of referring domains and backlinks only when asked or when the
  totals changed, scores new domains for spam, and reports new and lost
  referring domains since the last snapshot. About $0.05 a domain with the
  summary alone, $0.30 with Semrush lists, on Composio's instant account. Not
  a match for Ahrefs' index. Use when the user says “check my backlinks”,
  “new or lost links”, “link watch”, “referring domains for”, “who links to”,
  “competitor backlinks”, or presses Check backlinks on the seo-research
  dashboard.
argument-hint: "[domain | all] [--lists]"
---

# link-watch

Backlink totals and referring domains per site and per competitor, compared
with last time. Good enough for trends and new or lost links. It is not a
match for Ahrefs' index: Ahrefs crawls more of the web and finds links faster.
Say so in every reply. For a full link audit of a big site, renting a month of
Ahrefs is the honest answer.

`references/` below is this plugin's references folder
(`${CLAUDE_PLUGIN_ROOT}/references/`).

## Cost first

Before any paid call:

1. Estimate the run from `references/prices.md`: $0.03 a domain for the
   summary, $0.02 for a spam-score call, and $0.25 more for a domain that gets
   Semrush lists (overview $0.05, referring domains $0.10, backlinks $0.10).
   Add up every site and competitor in the run.
2. Call the seo-research server's `get_spend` tool. If it isn't there, add up
   this month's `spend/<YYYY-MM>.jsonl` the way `references/snapshots.md` says.
3. If this month's spend plus the estimate would pass $25, stop. Say how much
   is left and what the run needs.
4. If the run is over $1, state the total and the calls behind it and wait for
   a yes. Lists are decided after the summaries, so re-check the total, and the
   $25 cap, before pulling them.
5. In a scheduled run, still do steps 1 to 3. Never ask: if the run is over $1,
   stop and report what it would have cost.
6. After the run, call `log_spend` with the skill (`link-watch`), the target,
   the estimate, the actual cost if Composio stated one, and each slug with its
   count.

## Tools

All calls go through Composio, with `COMPOSIO_MULTI_EXECUTE_TOOL` on the
Composio connector. These run on Composio's instant account. Never call
`COMPOSIO_MANAGE_CONNECTIONS`, and never ask the user for a signup or an API
key.

- `DATAFORSEO_GET_BACKLINKS_SUMMARY_LIVE`, totals for every domain
- `SEMRUSH_V4_BACKLINKS_OVERVIEW`, only with lists
- `SEMRUSH_V4_REFERRING_DOMAINS`, only with lists, at most 100 rows
- `SEMRUSH_V4_BACKLINKS`, only with lists, at most 100 rows
- `DATAFORSEO_GET_BACKLINKS_BULK_SPAM_SCORE_LIVE`, on new referring domains

## Steps

1. Read `sites.json`. Take the site named, or every site for `all`, with each
   site's competitors.
2. Get the backlink summary for each domain: backlinks, referring domains and
   rank.
3. Pull Semrush lists for a domain only when the user asked (`--lists`) or its
   backlinks or referring domains differ from the last snapshot. Keep each list
   to 100 rows, newest first.
4. Save the fetched referring domains as `referring_domain_list` (with
   `source` and `read_at`) so the next run has a baseline. Compare them with
   the newest earlier snapshot that has a non-null `referring_domain_list` to
   get `new_domains` and `lost_domains`. Without lists this run, set
   `referring_domain_list`, `new_domains` and `lost_domains` to `null` with a
   note that only totals were read. With no earlier list, say this run sets
   the baseline and leave `new_domains` and `lost_domains` `null`.
5. Send the new domains in one spam-score call. Put any that score high in
   `spam_flags`.
6. Save, compare, commit as below.

## Where it saves

Write `sites/<domain>/links/<YYYY-MM-DD>.json` in the seo-research data folder
(`MW Plugins/seo-research-data/` in the MoxyWolfLLC/Projects repo; see
“Finding the folder” in `references/snapshots.md`), one file per domain
checked, competitors included under their own domain. A second run that day is
`<YYYY-MM-DD>-2.json`. The shape is the links snapshot in
`references/snapshots.md`, with `schema` `seo-research/site-links/1`.

- Compare with the newest earlier file in the same folder and write
  `changes_since`: change in backlinks, referring domains and rank, and the
  count of new and lost domains. The first run writes
  `{"previous": null, "lines": ["First run"]}`.
- Every number carries `source` (the slug it came from) and `read_at`, at the
  list level at least. A value nobody could read is `null` with a `note`.
- After `log_spend`, commit the files this run wrote in the MoxyWolfLLC/Projects
  repo, with any `topics.json`, `sites.json` or `spend/` changes the server left
  uncommitted. Push, then pull back so the local checkout stays current.

## Reply

Per domain: totals and their change, new and lost referring domains, any spam
flags. One line that this isn't a match for Ahrefs' index. Then the run's cost.
