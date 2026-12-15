---
name: audience-map
description: >-
  The SparkToro stand-in, labeled as one. For a topic it maps where the
  topic is discussed and who discusses it: sites in the topic with Google
  search visits and authority, subreddits, X accounts, podcasts, YouTube
  channels, LinkedIn posts, authors, company pages and groups, one Sales
  Navigator count, and job titles from Apollo. Every panel names its source,
  the panels no API can fill are shown as not available, and it outputs the
  SparkToro block market-awareness-analyzer reads. About $0.30 a run on
  Composio's instant account. topic-research runs it for its audience block.
  Use when the user says “who searches for”, “where does this audience
  hang out”, “audience map”, “SparkToro for”, “which podcasts cover”,
  “which subreddits talk about”, “who posts about this on LinkedIn”, or asks
  for the SparkToro block for market-awareness-analyzer.
argument-hint: "<topic> [--domains a.com,b.com]"
---

# audience-map

Where a topic is discussed and who discusses it, assembled from sources that
sell per call. It is a lead list, not a measurement. Its output always carries
this line, word for word:

> A stand-in for SparkToro built from Reddit, YouTube, podcasts, LinkedIn and Apollo, not a measured audience overlap. No search engine reveals who typed a query.

`references/` below is this plugin's references folder
(`${CLAUDE_PLUGIN_ROOT}/references/`). Each panel's source and caveat is in
`references/sources.md`.

## Cost first

Before any paid call:

1. Estimate the run from `references/prices.md`. About $0.30: Google search
   visits $0.13, authority for two sites $0.06, Reddit $0.04, podcasts $0.04,
   X $0.015, LinkedIn $0.02, YouTube about $0.01, and $0.0006 for a top-10 check
   when run on its own. Apollo and the Sales Navigator count spend nothing from
   the wallet.
2. When topic-research runs this skill, its estimate already includes this one.
   Skip steps 3 to 5 and leave the `log_spend` line to topic-research.
3. Call the seo-research server's `get_spend` tool. If it isn't there, add up
   this month's `spend/<YYYY-MM>.jsonl` the way `references/snapshots.md` says.
4. If this month's spend plus the estimate would pass $25, stop. Say how much
   is left and what the run needs.
5. If the run is over $1, state the total and the calls behind it and wait for
   a yes. In a scheduled run, still do steps 1 to 4, never ask, and stop and
   report if the run is over $1.
6. After a run on its own, call `log_spend` with the skill (`audience-map`),
   the target (the topic), the estimate, the actual cost if Composio stated
   one, and each slug with its count.

## Tools

Paid calls go through Composio, with `COMPOSIO_MULTI_EXECUTE_TOOL` on the
Composio connector. These run on Composio's instant account. Never call
`COMPOSIO_MANAGE_CONNECTIONS`, and never ask the user for a signup or an API
key. Set each GetAnyAPI call's `max_cost_usd` to its Budget figure in
`references/prices.md`.

- `DATAFORSEO_GET_GOOGLE_HIST_BULK_TRAFFIC_EST_LIVE`
- `DATAFORSEO_GET_BACKLINKS_SUMMARY_LIVE`
- `DATAFORSEO_CREATE_SERP_GOOGLE_ORGANIC_TASK_POST` and
  `DATAFORSEO_GET_SERP_GOOGLE_ORGANIC_TASK_ADVANCED_BY_ID`, only when run on
  its own with no domains passed in
- `GETANYAPI_REDDIT_SUBREDDIT_SEARCH`, `GETANYAPI_SEARCH_REDDIT_POSTS`
- `JUST_ONE_API_TWITTER_SEARCH`
- `LISTENNOTES_FULL_TEXT_SEARCH`
- `TIK_HUB_YOUTUBE_WEB_V2_SEARCH_CHANNELS`, `TIK_HUB_YOUTUBE_WEB_V2_GET_CHANNEL_VIDEOS`
- `GETANYAPI_LINKEDIN_SEARCH_POSTS_FULL`, `GETANYAPI_LINKEDIN_SEARCH_COMPANIES`,
  `GETANYAPI_LINKEDIN_SEARCH_GROUPS`

Outside Composio, no wallet charge:

- Apollo `mcp__Apollo_io__apollo_mixed_people_api_search`, people search only.
  Never call Apollo's company search, which costs a credit.
- LinkedIn GTM `scrape_linkedin_search_sales_nav_people`, through `call_tool`,
  under the rules in “LinkedIn account rules” below.

## Panels

Each panel gives its `label`, `columns`, `source`, `read_at` and `rows`. A panel
that couldn't run keeps its label and gives `"skipped": "<why>"` in place of
`rows`. A skipped panel never shows zeros.

| Panel | How | What it is, and isn't |
|---|---|---|
| Sites in this topic | Take up to 10 domains: the cluster rankers topic-research passed in, or the top 10 for the topic from one organic check. Google search visits for all of them from `DATAFORSEO_GET_GOOGLE_HIST_BULK_TRAFFIC_EST_LIVE`. Authority for the top two by visits from `DATAFORSEO_GET_BACKLINKS_SUMMARY_LIVE` rank, scaled to 100. The rest get authority `null` with a note. | Search visits only, not total visits. No affinity score. |
| Subreddits | `GETANYAPI_REDDIT_SUBREDDIT_SEARCH` for subreddits and members, `GETANYAPI_SEARCH_REDDIT_POSTS` for posts on the topic this year. | Where it's discussed, not “popular with this audience”. |
| Social accounts on X | `JUST_ONE_API_TWITTER_SEARCH`, one search. Group posts by account, with follower counts. | Accounts that post about it, not ones the audience follows. |
| Podcasts | `LISTENNOTES_FULL_TEXT_SEARCH`. Group episodes by podcast. | Shows that cover it, with episode counts. |
| YouTube channels | `TIK_HUB_YOUTUBE_WEB_V2_SEARCH_CHANNELS`, then `TIK_HUB_YOUTUBE_WEB_V2_GET_CHANNEL_VIDEOS` for the top three to count videos on the topic. | Subscribers and videos on it. |
| LinkedIn posts and authors | `GETANYAPI_LINKEDIN_SEARCH_POSTS_FULL`, one page of up to 100 posts. Top authors with headline and company. Reactions, comments and reshares per post. | Doesn't use my LinkedIn account. Who reacted isn't read in v1. |
| LinkedIn pages, groups and people | `GETANYAPI_LINKEDIN_SEARCH_COMPANIES` (followers, industry, size), `GETANYAPI_LINKEDIN_SEARCH_GROUPS` (members), and one Sales Navigator people count through LinkedIn GTM. | The count is LinkedIn's own total for a keyword search, not people who searched the topic. |
| Job titles | Apollo people search with the topic as keyword. Count the titles on the first page and give the total. | Titles of people whose profiles match the keyword, not a topic audience. |

Always include the `not_available` list from `references/snapshots.md`:
Gender, Age, Websites visited, with affinity, Search and AI tool use against
the US average, and LinkedIn audience overlap or impressions. Show them as not
available. Never guess them.

## LinkedIn account rules

The GetAnyAPI LinkedIn tools don't use my LinkedIn account, so they're always
preferred. The Sales Navigator count does use it, and Amos's outreach shares
that account's daily scraping limit. So:

- At most two Sales Navigator searches per run.
- None in a scheduled run.
- None when that day's remaining scraping limit is under half. Read it from the
  previous call's `pacing.remaining_today`, or before the first search from
  LinkedIn GTM's smart-limits read (find it with `list_toolsets` and
  `get_toolset_tools`). If neither tells you the remaining count and the day's
  limit, don't search.
- When skipped, the count gets `"skipped": "<why>"` and the panel says so.

## The SparkToro block

Also output the block market-awareness-analyzer reads
(`references/sparktoro-integration.md` in that skill), in its own format, with
a `Source:` line under every list. Where SparkToro gives a share of the
audience, write the stand-in's own measure and “% of audience: not available”.

```
SPARKTORO FINDINGS
(A stand-in for SparkToro built from Reddit, YouTube, podcasts, LinkedIn and Apollo, not a measured audience overlap. No search engine reveals who typed a query.)

Search: [topic]
Audience size: not available

Top Social Accounts:
1. [account] - [followers] - [posts on the topic]
Source: JUST_ONE_API_TWITTER_SEARCH, read [date]

Top Websites:
1. [domain] - [Google search visits a month] - % of audience: not available
Source: DATAFORSEO_GET_GOOGLE_HIST_BULK_TRAFFIC_EST_LIVE, read [date]

Top Podcasts:
1. [podcast] - [episodes on the topic] - % of audience: not available
Source: LISTENNOTES_FULL_TEXT_SEARCH, read [date]

Top YouTube Channels:
1. [channel] - [subscribers] - % of audience: not available
Source: TIK_HUB_YOUTUBE_WEB_V2_SEARCH_CHANNELS, read [date]

Top Subreddits:
1. [subreddit] - [members] - % of audience: not available
Source: GETANYAPI_REDDIT_SUBREDDIT_SEARCH, read [date]

Keywords Searched:
1. [keyword]
Source: [topic-research's related list, or "not read in this run"]

Demographics:
- Job titles: [list]
  Source: apollo_mixed_people_api_search, read [date]
- Skills: not available
```

Store the same text in the snapshot as `audience.sparktoro_block`.

## Where it saves

When topic-research runs it, return the audience object and let topic-research
write it into the topic snapshot's `audience` field. When run on its own, write
`topics/<topic-slug>/audience/<YYYY-MM-DD>.json` in the seo-research data folder
(`MW Plugins/seo-research-data/` in the MoxyWolfLLC/Projects repo; see
“Finding the folder” in `references/snapshots.md`) with `schema`
(`seo-research/audience/1`), `topic`, `slug`, `run_at`, `audience` and
`changes_since`. A second run that day is `<YYYY-MM-DD>-2.json`. Never write a
file with only the audience into `topics/<topic-slug>/` itself: that folder
holds full topic runs, and topic-research compares against the newest one. The
`audience` shape is the one in `references/snapshots.md`, starting with the
`stand_in` line above.

- Compare with the newest earlier audience, from `topics/<topic-slug>/audience/`
  or from a topic snapshot's `audience` field, whichever is newer, and write `changes_since`: new or dropped subreddits,
  channels, podcasts and authors. The first run writes
  `{"previous": null, "lines": ["First run"]}`.
- Every number carries `source` (the slug or tool it came from) and `read_at`,
  at the panel level at least. A value nobody could read is `null` with a
  `note`.
- After `log_spend`, commit the files this run wrote in the MoxyWolfLLC/Projects
  repo, with any `topics.json`, `sites.json` or `spend/` changes the server left
  uncommitted. Push, then pull back so the local checkout stays current.

## Reply

The stand-in line first. Then the top three of each panel with its source, any
skipped panel and why, the not-available list, and the run's cost when run on
its own.
