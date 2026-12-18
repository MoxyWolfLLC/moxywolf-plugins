# Prices, the ask threshold and the monthly cap

Read from Composio's own tool listing on **2026-12-14**. Every slug below ran on a Composio instant account that day: no signup, no API key, billed to the Composio wallet. Prices change, so a skill that sees a different price in a tool's response uses the response and says the table is out of date.

## The two rules every paid skill follows

1. **Ask over $1.** Before any paid call, add up the run from this table. If the run will cost more than **$1**, say the total and the calls behind it and wait for a yes.
2. **Stop at $25 a month.** Call `get_spend` on the seo-research server (or read `spend/<YYYY-MM>.jsonl`, see `snapshots.md`). If this month's spend plus the run's estimate would pass **$25**, don't run. Say how much is left and what the run needs.

After the run, log it with `log_spend` (or append the line yourself): the skill, the target, the estimate, the actual cost if Composio stated one, and each slug with its count.

A price marked *not shown* wasn't listed by Composio on 2026-12-14. Budget it at the figure in the Budget column and check the first response for the real figure.

## Instant-account tools

| Slug | Used by | Price on 2026-12-14 | Budget per call |
|---|---|---|---|
| `DATAFORSEO_GET_KW_GOOGLE_ADS_KW_FOR_KW_LIVE` | topic-research | $0.09 a task, up to 1,000 keywords | $0.09 |
| `DATAFORSEO_POST_DATAFORSEO_LABS_BULK_KEYWORD_DIFFICULTY_LIVE` | topic-research | about $0.012 a request plus $0.001 per 10 keywords | $0.02 |
| `DATAFORSEO_CREATE_SERP_GOOGLE_ORGANIC_TASK_POST` | topic-research, rank-watch, audience-map | $0.006 per 10 searches, 10 results each | $0.0006 a keyword |
| `DATAFORSEO_GET_SERP_GOOGLE_ORGANIC_TASK_ADVANCED_BY_ID` | topic-research, rank-watch, audience-map | not shown; reads a task already paid for | $0 |
| `DATAFORSEO_CREATE_SERP_GOOGLE_AUTOCOMPLETE_TASK` | topic-research | not shown | $0.005 |
| `DATAFORSEO_GET_SERP_GOOGLE_AUTOCOMPLETE_TASK_ADVANCED_BY_ID` | topic-research | not shown; reads a task already paid for | $0 |
| `DATAFORSEO_CREATE_KEYWORDS_DATA_GOOGLE_TRENDS_EXPLORE_TASK` | topic-research | $0.002 a request, up to 5 keywords | $0.002 |
| `DATAFORSEO_GET_KW_GOOGLE_TRENDS_EXPLORE_TASK_BY_ID` | topic-research | not shown; reads a task already paid for | $0 |
| `DATAFORSEO_GET_AI_OPTIMIZATION_LLM_MENTIONS_TOP_DOMAINS_LIVE` | topic-research, ai-answer-watch | $0.10 a request plus $0.001 a row | $0.12 |
| `DATAFORSEO_GET_AI_OPTIMIZATION_CHAT_GPT_LLM_RESPONSES_LIVE` | topic-research, ai-answer-watch | $0.0006 a prompt plus model usage | $0.01 a prompt |
| `DATAFORSEO_GET_GOOGLE_HIST_BULK_TRAFFIC_EST_LIVE` | audience-map | $0.12 a request plus $0.001 a domain | $0.13 |
| `DATAFORSEO_GET_BACKLINKS_SUMMARY_LIVE` | link-watch, audience-map | about $0.024 a request plus $0.003 per 100 rows | $0.03 |
| `DATAFORSEO_GET_BACKLINKS_BULK_SPAM_SCORE_LIVE` | link-watch | not shown | $0.02 |
| `DATAFORSEO_CREATE_ON_PAGE_TASK_POST` | site-crawl | $0.001 per 10 crawled pages, basic mode | $0.05 for 500 pages |
| `DATAFORSEO_GET_ON_PAGE_SUMMARY_BY_ID` | site-crawl | $0 | $0 |
| `DATAFORSEO_GET_ON_PAGE_PAGES` | site-crawl | $0 | $0 |
| `DATAFORSEO_GET_ON_PAGE_NON_INDEXABLE` | site-crawl | not shown; reads a crawl already paid for | $0 |
| `DATAFORSEO_GET_ON_PAGE_DUPLICATE_TAGS` | site-crawl | not shown; reads a crawl already paid for | $0 |
| `SEMRUSH_V4_BACKLINKS_OVERVIEW` | link-watch | $0.325 per 1,000 Semrush API units | $0.05 |
| `SEMRUSH_V4_REFERRING_DOMAINS` | link-watch | $0.325 per 1,000 Semrush API units | $0.10 for 100 rows |
| `SEMRUSH_V4_BACKLINKS` | link-watch | $0.325 per 1,000 Semrush API units | $0.10 for 100 rows |
| `GETANYAPI_SEO_RANKED_KEYWORDS` | competitor-gap | from $0.175 per 1,000 results | $0.10 |
| `GETANYAPI_SEO_DOMAIN_INTERSECTION` | competitor-gap | from $0.189 per 1,000 results | $0.10 |
| `GETANYAPI_SEO_COMPETITORS_DOMAIN` | competitor-gap | from $0.189 per 1,000 results | $0.05 |
| `GETANYAPI_SEO_TOP_PAGES` | competitor-gap | from $0.165 per 1,000 results | $0.05 |
| `GETANYAPI_REDDIT_SUBREDDIT_SEARCH` | audience-map | not shown | $0.02 |
| `GETANYAPI_SEARCH_REDDIT_POSTS` | audience-map | not shown | $0.02 |
| `GETANYAPI_LINKEDIN_SEARCH_POSTS_FULL` | audience-map | from $4.00 per 1,000 requests | $0.005 |
| `GETANYAPI_LINKEDIN_SEARCH_COMPANIES` | audience-map | from $5.00 per 1,000 requests | $0.005 |
| `GETANYAPI_LINKEDIN_SEARCH_GROUPS` | audience-map | not shown | $0.01 |
| `TIK_HUB_YOUTUBE_WEB_V2_SEARCH_CHANNELS` | audience-map | about $0.001 a request after Composio's 50% discount | $0.002 |
| `TIK_HUB_YOUTUBE_WEB_V2_GET_CHANNEL_VIDEOS` | audience-map | about $0.001 a request after Composio's 50% discount | $0.002 |
| `LISTENNOTES_FULL_TEXT_SEARCH` | audience-map | $0.04 a successful request | $0.04 |
| `JUST_ONE_API_TWITTER_SEARCH` | audience-map | about $0.014 a successful request | $0.03 for two searches |

GetAnyAPI tools also take a `max_cost_usd` argument. Set it to the Budget column, so a source that costs more refuses instead of charging.

## Tools that need my own sign-in (free, optional)

| Slug | Used by | Note |
|---|---|---|
| `GOOGLE_SEARCH_CONSOLE_SEARCH_ANALYTICS_QUERY` | rank-watch | Needs a Google Search Console connection in Composio, which only Dorian can make. Free. When it isn't connected, rank-watch says so and runs on the top-10 checks alone. Never ask Composio to start the connection. |

## Tools outside Composio (no wallet charge)

| Tool | Used by | Note |
|---|---|---|
| `mcp__Apollo_io__apollo_mixed_people_api_search` | audience-map | Job titles. People search spends no Apollo credit; never call Apollo's company search, which costs a credit. |
| `scrape_linkedin_search_sales_nav_people` (LinkedIn GTM, through `call_tool`) | audience-map | One Sales Navigator people count. Spends the LinkedIn account's daily scraping limit, which Amos's outreach shares. Two searches at most per run, none in a scheduled run, none when the day's remaining limit is under half. |

## What runs usually cost

| Run | Estimate |
|---|---|
| topic-research, one topic with its audience map | about $0.57 (keywords $0.09, difficulty $0.02, top 10 and autocomplete $0.01, AI answers $0.15, audience $0.30) |
| rank-watch, one site, 25 keywords | about $0.02 |
| link-watch, one domain | about $0.30 with Semrush lists, $0.05 with the summary alone |
| competitor-gap, one competitor | about $0.30 |
| site-crawl, 500 pages | about $0.05 |
| ai-answer-watch, 10 prompts | about $0.22 |
| audience-map on its own | about $0.30 |

A normal month comes to $16 to $20. The cap is $25.
