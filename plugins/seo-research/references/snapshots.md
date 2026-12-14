# Where seo-research keeps its data

Every skill writes here, the dashboard server reads here, and nothing else holds a copy. One place, one shape, so every run has a "last time" to compare against.

## The folder

The data lives in the `MoxyWolfLLC/Projects` repository, in one folder:

```
MW Plugins/seo-research-data/
  topics.json                     saved topics and their groups
  sites.json                      my sites, their keywords, competitors and AI prompts
  spend/<YYYY-MM>.jsonl           one line per paid run; the $25 cap reads this
  topics/<topic-slug>/<YYYY-MM-DD>.json
  topics/<topic-slug>/audience/<YYYY-MM-DD>.json   audience-map run on its own
  sites/<domain>/<check>/<YYYY-MM-DD>.json   check is rank, links, gap, crawl or ai
```

A second run on the same day writes `<YYYY-MM-DD>-2.json`, then `-3`, and so on. Files are never edited after they're written. The newest file in a folder is the latest run; the one before it is "last time". A file directly in `topics/<topic-slug>/` is always a full topic-research run. audience-map run on its own writes only to `audience/` beneath it, and the dashboard shows that audience in place of the snapshot's when it is newer.

`<topic-slug>` is the topic lowercased, with every run of characters other than `a-z` and `0-9` turned into one hyphen and hyphens trimmed from both ends: `ODRL` is `odrl`, `policy as code` is `policy-as-code`. `<domain>` is the bare host, lowercased, without `www.`: `stigviewer.com`.

**Finding the folder.** The dashboard server reads the absolute path from the `SEO_RESEARCH_DATA` environment variable. When it isn't set, the server looks for `Projects/MW Plugins/seo-research-data` under each Google Drive folder in `~/Library/CloudStorage/` (its `Shared drives/GitHub/` and `My Drive/GitHub/`), then under `~/GitHub/`. A skill finds it the same way: `drive_roots.py` in project-init prints the `github` root on a Mac. If the folder doesn't exist, the first skill that writes creates it.

**Committing.** After a skill writes a file here, it commits the files it wrote in the Projects repository and pushes, then pulls back, the way every workspace document is kept. The dashboard server writes `topics.json`, `sites.json` and spend lines but never runs git; the next skill run commits them with its own files.

**Later: Supabase.** Once the topic list outgrows files, the same shapes move into Supabase tables. v1 writes no database.

## Every number carries its source

A number is never bare. It's an object with the value, where it came from and when it was read:

```json
{"value": 2100, "source": "DATAFORSEO_GET_KW_GOOGLE_ADS_KW_FOR_KW_LIVE", "read_at": "2026-12-14"}
```

A list (rows in a panel, related searches) can carry `source` and `read_at` once for the whole list instead of on each row. `source` is the Composio tool slug, or another tool's name when the data didn't come from Composio (`apollo_mixed_people_api_search`, `scrape_linkedin_search_sales_nav_people`). A value nobody could read is `null` with a `note` saying why. It's never a guess and never zero.

## topics.json

```json
{
  "version": 1,
  "topics": [
    {"name": "ODRL", "slug": "odrl", "group": "Data rights", "saved_at": "2026-12-14"}
  ],
  "hidden": ["old-topic"]
}
```

Only the name, slug, group and save date live here. `hidden` lists topics removed from My topics whose snapshot folders stay on disk, so they don't come back as Unsorted. Adding a topic again takes it off `hidden`. Searches, change and awareness level come from each topic's newest snapshot. A topic saved but never run has no snapshot folder yet.

## sites.json

```json
{
  "version": 1,
  "sites": [
    {
      "domain": "stigviewer.com",
      "keywords": ["stig viewer", "disa stig checklist"],
      "competitors": ["tenable.com"],
      "prompts": ["what is the best free STIG viewer"],
      "added_at": "2026-12-14"
    }
  ]
}
```

## spend/<YYYY-MM>.jsonl

One JSON object per line, appended after every paid run:

```json
{"at": "2026-12-14T18:40:00Z", "skill": "topic-research", "target": "ODRL", "estimated_usd": 0.57, "actual_usd": null, "calls": [{"slug": "DATAFORSEO_GET_KW_GOOGLE_ADS_KW_FOR_KW_LIVE", "count": 1, "usd": 0.09}]}
```

`actual_usd` is filled when Composio's response states a cost; otherwise the estimate counts. The month's spend is the sum of `actual_usd`, or `estimated_usd` where `actual_usd` is `null`, over that month's file. The cap is $25 a month (`references/prices.md`).

## A topic snapshot

`topics/<topic-slug>/<YYYY-MM-DD>.json`:

```json
{
  "schema": "seo-research/topic/1",
  "topic": "ODRL",
  "slug": "odrl",
  "run_at": "2026-12-14T18:40:00Z",
  "location": "Worldwide",
  "language": "en",
  "estimated_usd": 0.57,
  "metrics": {
    "monthly_searches": {"value": 2100, "source": "...", "read_at": "2026-12-14"},
    "trend_12m": {"change_pct": 18, "series": [120, 130, 150], "source": "...", "read_at": "2026-12-14"},
    "difficulty": {"value": 18, "source": "...", "read_at": "2026-12-14"},
    "top_countries": {"values": ["DE", "US", "NL"], "source": "...", "read_at": "2026-12-14"}
  },
  "related": {
    "source": "...", "read_at": "2026-12-14",
    "rows": [
      {"query": "what is odrl", "kind": "question", "volume": 320, "difficulty": 9, "stage": "Solution aware"}
    ]
  },
  "stages": {
    "rules": "moxywolf-skills:market-awareness-analyzer",
    "Unaware": null,
    "Problem aware": 380,
    "Solution aware": 1690,
    "Product aware": 250,
    "Most aware": 30
  },
  "awareness": {"score": 2.97, "stage": "Solution aware", "share": 0.72},
  "clusters": {"source": "searchfit-seo:keyword-clustering", "rows": [{"name": "Policy languages", "volume": 1900, "terms": ["ODRL", "XACML"]}]},
  "rankers": {"source": "...", "read_at": "2026-12-14", "rows": [{"position": 1, "domain": "w3.org", "url": "https://www.w3.org/TR/odrl-model/"}]},
  "ai_cited": {"source": "...", "read_at": "2026-12-14", "rows": [{"domain": "w3.org", "answers": 9, "of": 10}],
               "llm_mentions": {"source": "...", "read_at": "2026-12-14", "rows": [{"domain": "w3.org", "mentions": 41}]}},
  "audience": {
    "stand_in": "A stand-in for SparkToro built from Reddit, YouTube, podcasts, LinkedIn and Apollo, not a measured audience overlap. No search engine reveals who typed a query.",
    "panels": [
      {"label": "Subreddits", "columns": "Members · posts on it this year", "source": "GETANYAPI_REDDIT_SUBREDDIT_SEARCH", "read_at": "2026-12-14",
       "rows": [{"name": "r/semanticweb", "value": "28K · 14"}]}
    ],
    "not_available": ["Gender", "Age", "Websites visited, with affinity", "Search and AI tool use against the US average", "LinkedIn audience overlap or impressions"],
    "sparktoro_block": "the same block audience-map prints for market-awareness-analyzer, as text"
  },
  "changes_since": {"previous": "2026-11-14", "lines": ["Searches up 12%", "Two new questions"]}
}
```

**Stages.** Each related search gets one stage from market-awareness-analyzer's own rules (its `references/keyword-patterns.md`), loaded at run time, never restated in this plugin. `Unaware` is always `null` in `stages`: nobody searches at that stage, and the dashboard shows it as "not searchable".

**Overall awareness.** Problem aware counts 2, Solution aware 3, Product aware 4, Most aware 5. `score` is the sum of each stage's number times its monthly searches, divided by the searches across those four stages, rounded to two places. `stage` is the stage whose number is nearest the score (2.5 rounds up to Solution aware). `share` is that stage's searches divided by the searches across the four stages. With no searchable volume, `score`, `stage` and `share` are all `null`.

**A panel the run skipped** keeps its label and gives `"skipped": "<why>"` in place of `rows`: the Sales Navigator count when the day's LinkedIn limit was under half, Reddit when a search failed. A skipped panel never shows zeros.

**changes_since** is written by comparing with the newest earlier file in the same folder. The first run writes `{"previous": null, "lines": ["First run"]}`.

## A site snapshot

`sites/<domain>/<check>/<YYYY-MM-DD>.json`, with `schema` set to `seo-research/site-<check>/1`:

- **rank:** `{"keywords": [{"keyword", "position", "url"}], "search_console": {"connected": true|false, "rows": [{"query", "clicks", "impressions", "position"}]}, "avg_position", "changes_since"}`
- **links:** `{"backlinks", "referring_domains", "rank", "referring_domain_list": {"source", "read_at", "rows": ["example.com", ...]} | null, "new_domains": [...] | null, "lost_domains": [...] | null, "spam_flags": [...], "changes_since"}`. `referring_domain_list` is the list as fetched, kept so the next run has a baseline. It's `null` when no list was pulled this run, and `{"rows": []}` only when a list was pulled and came back empty.
- **gap:** `{"competitor", "keywords_they_rank_for": [{"keyword", "position", "volume"}], "top_pages": [...]}`
- **crawl:** `{"pages_crawled", "broken_pages", "duplicate_titles", "non_indexable", "handed_to": "searchfit-seo:seo-audit"}`
- **ai:** `{"prompts": [{"prompt", "mentioned": true|false, "cited_domains": [...]}], "top_domains": [{"domain", "mentions"}], "handed_to": "searchfit-seo:ai-visibility", "changes_since"}` (`top_domains` only on the monthly run)

Every number in them carries `source` and `read_at` as above, at the list level at least.
