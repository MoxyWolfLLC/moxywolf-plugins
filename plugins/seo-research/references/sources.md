# Where each number comes from

One row per number or panel: what it is, the tool it comes from, and the caveat that goes with it. Built from the approved scope (Dec 14, 2026). Slugs and prices are in `prices.md`; the file shapes are in `snapshots.md`. A skill that shows a number shows its source and read date beside it.

## Topic numbers (topic-research)

| What | Source | Caveat |
|---|---|---|
| Monthly searches, and volumes of surrounding searches and questions | `DATAFORSEO_GET_KW_GOOGLE_ADS_KW_FOR_KW_LIVE` | Google Ads volumes, the same source the big tools calibrate from. No clickstream adjustment, so long-tail volumes run rougher. A question Google Ads didn't return is `null`, not zero. |
| Keyword difficulty | `DATAFORSEO_POST_DATAFORSEO_LABS_BULK_KEYWORD_DIFFICULTY_LIVE` | DataForSEO's model, not Ahrefs' KD. The numbers won't match one to one. |
| 12-month trend and top countries | `DATAFORSEO_CREATE_KEYWORDS_DATA_GOOGLE_TRENDS_EXPLORE_TASK`, read with `DATAFORSEO_GET_KW_GOOGLE_TRENDS_EXPLORE_TASK_BY_ID` | Google Trends is relative interest (0 to 100), not a count of searches. |
| People Also Ask questions and top-10 rankers | `DATAFORSEO_CREATE_SERP_GOOGLE_ORGANIC_TASK_POST`, read with `DATAFORSEO_GET_SERP_GOOGLE_ORGANIC_TASK_ADVANCED_BY_ID` | One check, one location, one day. Positions move. |
| Autocomplete questions | `DATAFORSEO_CREATE_SERP_GOOGLE_AUTOCOMPLETE_TASK`, read with `DATAFORSEO_GET_SERP_GOOGLE_AUTOCOMPLETE_TASK_ADVANCED_BY_ID` | Suggestions, not volumes. Volumes come from the Google Ads read. |
| Awareness stage of each search | `moxywolf-skills:market-awareness-analyzer` rules (`references/keyword-patterns.md`) | A rule-based tag, not a measurement. Unaware is never searchable, so it reads “not searchable”. |
| Overall awareness level | Worked out from the stage strip, as `snapshots.md` says | Only as good as the volumes and tags under it. |
| Topic clusters | `searchfit-seo:keyword-clustering` | The clustering skill's grouping, not a data source. |
| Domains AI answers cite | `DATAFORSEO_GET_AI_OPTIMIZATION_LLM_MENTIONS_TOP_DOMAINS_LIVE` | DataForSEO's sample of AI answers. Not Brand Radar's scale. |
| ChatGPT answers and the domains they cite | `DATAFORSEO_GET_AI_OPTIMIZATION_CHAT_GPT_LLM_RESPONSES_LIVE` | One model, sampled, so it swings run to run. |

## Site numbers

| What | Source | Caveat |
|---|---|---|
| Top-10 position per keyword (rank-watch) | `DATAFORSEO_CREATE_SERP_GOOGLE_ORGANIC_TASK_POST`, read with `DATAFORSEO_GET_SERP_GOOGLE_ORGANIC_TASK_ADVANCED_BY_ID` | Top 10 only. No history before the first snapshot. |
| Clicks, impressions, average position (rank-watch) | `GOOGLE_SEARCH_CONSOLE_SEARCH_ANALYTICS_QUERY` | Google's own numbers, only when Search Console is already connected. Without it, rank-watch runs on the top-10 checks alone. |
| Backlinks, referring domains, rank (link-watch) | `DATAFORSEO_GET_BACKLINKS_SUMMARY_LIVE` | Good for trends and new or lost links. **Not a match for Ahrefs' index**, which crawls more of the web and finds links faster. |
| Referring-domain and backlink lists (link-watch) | `SEMRUSH_V4_BACKLINKS_OVERVIEW`, `SEMRUSH_V4_REFERRING_DOMAINS`, `SEMRUSH_V4_BACKLINKS` | Kept to 100 rows, so new and lost domains cover the newest links only. |
| Spam score of new domains (link-watch) | `DATAFORSEO_GET_BACKLINKS_BULK_SPAM_SCORE_LIVE` | DataForSEO's score. A flag to look at, not a verdict. |
| Competitor keywords, gaps, competitors and top pages (competitor-gap) | `GETANYAPI_SEO_RANKED_KEYWORDS`, `GETANYAPI_SEO_DOMAIN_INTERSECTION`, `GETANYAPI_SEO_COMPETITORS_DOMAIN`, `GETANYAPI_SEO_TOP_PAGES` | Traffic numbers are modeled, as they are in Ahrefs and Semrush. Use them to rank, not to report. |
| Pages crawled, broken pages, duplicate titles, non-indexable pages (site-crawl) | `DATAFORSEO_CREATE_ON_PAGE_TASK_POST`, `DATAFORSEO_GET_ON_PAGE_SUMMARY_BY_ID`, `DATAFORSEO_GET_ON_PAGE_PAGES`, `DATAFORSEO_GET_ON_PAGE_NON_INDEXABLE`, `DATAFORSEO_GET_ON_PAGE_DUPLICATE_TAGS` | A capped crawl in basic mode. The audit itself stays with `searchfit-seo:seo-audit`. |
| Mentioned or cited in AI answers, and who shows up instead (ai-answer-watch) | `DATAFORSEO_GET_AI_OPTIMIZATION_CHAT_GPT_LLM_RESPONSES_LIVE`, `DATAFORSEO_GET_AI_OPTIMIZATION_LLM_MENTIONS_TOP_DOMAINS_LIVE` | One model, sampled. Read the trend across runs, not one run. |

## SparkToro's panels (audience-map)

The whole audience block is a stand-in for SparkToro built from Reddit, YouTube, podcasts, LinkedIn and Apollo, not a measured audience overlap. No search engine reveals who typed a query.

| SparkToro panel | Source | Caveat |
|---|---|---|
| Gender | Not available | SparkToro's browsing panel. Nothing on Composio's instant account sells it for Google or ChatGPT searchers. |
| Age range | Not available | Same as gender. |
| Websites visited, with affinity | Partly: Google search visits from `DATAFORSEO_GET_GOOGLE_HIST_BULK_TRAFFIC_EST_LIVE`, authority from `DATAFORSEO_GET_BACKLINKS_SUMMARY_LIVE` rank scaled to 100 | Sites that rank for the topic. Search visits only, not total visits. No affinity score, since that needs a panel. |
| Search and AI tool use against the US average | Not available | Panel data. No API has it. |
| Subreddits | `GETANYAPI_REDDIT_SUBREDDIT_SEARCH`, `GETANYAPI_SEARCH_REDDIT_POSTS` | Where it's discussed, with members and posts this year. Not “popular with this audience”. |
| Social accounts, with affinity and followers | Partly: `JUST_ONE_API_TWITTER_SEARCH` | Accounts on X that post about the topic, with real follower counts. Not accounts the audience follows. No affinity score. |
| Podcasts | `LISTENNOTES_FULL_TEXT_SEARCH` | Shows whose episodes cover the topic. Where it's discussed, not what the audience listens to. |
| YouTube channels | `TIK_HUB_YOUTUBE_WEB_V2_SEARCH_CHANNELS`, `TIK_HUB_YOUTUBE_WEB_V2_GET_CHANNEL_VIDEOS` | Where it's discussed, with subscribers and videos on the topic. |

## LinkedIn (audience-map)

| What | Source | Caveat |
|---|---|---|
| Posts about the topic | `GETANYAPI_LINKEDIN_SEARCH_POSTS_FULL` | One page of up to 100 posts. Doesn't use my LinkedIn account. |
| Top authors, with titles and companies | `GETANYAPI_LINKEDIN_SEARCH_POSTS_FULL` | Headline and company from the post search. v1 reads no full profiles. |
| Engagement | `GETANYAPI_LINKEDIN_SEARCH_POSTS_FULL` | Reactions, comments and reshares per post. Who reacted isn't read in v1. |
| Company pages | `GETANYAPI_LINKEDIN_SEARCH_COMPANIES` | Followers, industry and size. |
| LinkedIn groups | `GETANYAPI_LINKEDIN_SEARCH_GROUPS` | Member counts. |
| Sales Navigator people count | LinkedIn GTM `scrape_linkedin_search_sales_nav_people`, through `call_tool` | LinkedIn's own total for a keyword search. Spends my LinkedIn account's daily scraping limit, which Amos's outreach shares: two searches at most per run, none in a scheduled run, none when the day's remaining limit is under half. A skipped count says so. |
| Job titles | Apollo `apollo_mixed_people_api_search` | People whose profiles match the keyword, not people who talk about the topic. People search only; company search costs a credit and isn't used. |
| LinkedIn audience demographics, overlap or impressions | Not available | LinkedIn doesn't expose them for other people's posts or pages. |
