---
name: topic-research
description: >-
  Researches one topic or term (ODRL, policy as code, a question) and writes
  one report: monthly searches, 12-month trend, keyword difficulty, top
  countries, the searches and questions around it with their volumes, each
  tagged with a Schwartz awareness stage, a stage strip, an overall awareness
  level, topic clusters, the top-10 rankers, the domains AI answers cite and
  an audience map. Pulls DataForSEO data through Composio's instant account,
  costs about $0.57 a topic, saves a dated snapshot and says what changed
  since the last run. Use when the user says “research ODRL”, “topic
  research for”, “how many people search”, “keyword research for”, “what do
  people ask about”, “awareness stage of”, “watch this topic”, “re-run my
  topics”, or presses Research or Re-run on the seo-research dashboard.
argument-hint: "<topic or term> [--location Worldwide] [--language en]"
---

# topic-research

One term in, one report out. This is the main skill of seo-research. It reads
real numbers through Composio, tags every surrounding search with an awareness
stage using market-awareness-analyzer's own rules, hands the list to the
existing clustering skill, runs audience-map for the audience block, and saves
one dated snapshot the dashboard reads.

`references/` below is this plugin's references folder
(`${CLAUDE_PLUGIN_ROOT}/references/`).

## Cost first

Before any paid call:

1. Estimate the run from `references/prices.md`. One topic with its audience
   map is about $0.57: keyword ideas $0.09, difficulty $0.02, the top-10 checks,
   autocomplete and Trends about $0.01, AI answers $0.15, audience $0.30. Each
   extra topic in a batch adds the same.
2. Call the seo-research server's `get_spend` tool. If it isn't there, add up
   this month's `spend/<YYYY-MM>.jsonl` the way `references/snapshots.md` says.
3. If this month's spend plus the estimate would pass $25, stop. Say how much
   is left and what the run needs. Don't run part of it.
4. If the run is over $1 (two or more topics), state the total and the calls
   behind it and wait for a yes.
5. In a scheduled run, still do steps 1 to 3. Never ask: if the run is over $1,
   stop and report what it would have cost.
6. After the run, call `log_spend` with the skill (`topic-research`), the
   target (the topic), the estimate, the actual cost if Composio stated one,
   and each slug with its count. Do this for audience-map's calls too, in the
   same line, since this skill ran it.

If a response shows a different price from `references/prices.md`, use the
response and say the table is out of date.

## Tools

All paid calls go through Composio, with `COMPOSIO_MULTI_EXECUTE_TOOL` on the
Composio connector. These run on Composio's instant account. Never call
`COMPOSIO_MANAGE_CONNECTIONS`, and never ask the user for a signup or an API
key.

| Step | Slug |
|---|---|
| Keyword ideas and volumes | `DATAFORSEO_GET_KW_GOOGLE_ADS_KW_FOR_KW_LIVE` |
| Difficulty | `DATAFORSEO_POST_DATAFORSEO_LABS_BULK_KEYWORD_DIFFICULTY_LIVE` |
| 12-month trend and countries | `DATAFORSEO_CREATE_KEYWORDS_DATA_GOOGLE_TRENDS_EXPLORE_TASK`, then `DATAFORSEO_GET_KW_GOOGLE_TRENDS_EXPLORE_TASK_BY_ID` |
| Autocomplete questions | `DATAFORSEO_CREATE_SERP_GOOGLE_AUTOCOMPLETE_TASK`, then `DATAFORSEO_GET_SERP_GOOGLE_AUTOCOMPLETE_TASK_ADVANCED_BY_ID` |
| Top 10 and People Also Ask | `DATAFORSEO_CREATE_SERP_GOOGLE_ORGANIC_TASK_POST`, then `DATAFORSEO_GET_SERP_GOOGLE_ORGANIC_TASK_ADVANCED_BY_ID` |
| Domains AI answers cite | `DATAFORSEO_GET_AI_OPTIMIZATION_LLM_MENTIONS_TOP_DOMAINS_LIVE` |
| ChatGPT answers | `DATAFORSEO_GET_AI_OPTIMIZATION_CHAT_GPT_LLM_RESPONSES_LIVE` |

Also used, at no wallet charge: the seo-research server's `get_spend`,
`log_spend`, `get_snapshots`, `save_topic` and `open_dashboard`, and the
skills named below.

## Steps

Default location is Worldwide and language English, unless the user says
otherwise.

1. **Saved topic.** Read `topics.json`. If the topic isn't there, add it with
   the server's `save_topic` tool, group “Unsorted”.
2. **First reads, together.** Post one organic top-10 task and one autocomplete
   task for the topic, and one Trends explore task (graph and map) for it. Read
   each back by its id.
   - From the top 10, keep the ten rankers (position, domain, URL) and the
     People Also Ask questions.
   - From autocomplete, keep the suggestions. Mark those phrased as questions
     (what, how, why, is, can, does, vs) as `question`, the rest as
     `autocomplete`.
   - From Trends, keep the 12-month series and work out `change_pct` (the
     last three months against the first three). Take the top countries from
     the map.
3. **Volumes.** Call the Google Ads keyword ideas tool once, with the topic and
   up to 19 of the questions and suggestions as seeds. That one task returns
   the topic's monthly searches, the seeds' volumes and the related ideas.
   Keep the 100 highest-volume ideas as `related`. A question Google Ads
   didn't return gets `volume: null` with a `note`, never a zero.
4. **Difficulty.** One bulk difficulty call for the topic and every kept row.
5. **Cluster rankers.** Post top-10 tasks for up to 9 of the highest-volume
   related terms and read them back. Their domains feed audience-map's “Sites
   in this topic” panel.
6. **AI answers.** One LLM mentions top-domains call for the topic. Run 3
   ChatGPT responses: “what is <topic>” and the two highest-volume questions.
   Count which domains each answer cites.
7. **Stages.** Load `moxywolf-skills:market-awareness-analyzer` and its
   `references/keyword-patterns.md` and stage signals. Give each related row
   exactly one stage by those rules. Don't restate or invent stage rules here;
   if a row fits none, say so in the row's `note` and leave it out of the
   strip.
8. **Stage strip.** Total monthly searches per stage. `Unaware` is always
   `null` and shows as “not searchable”. Set
   `"rules": "moxywolf-skills:market-awareness-analyzer"`.
9. **Overall awareness.** Compute it exactly as `references/snapshots.md`
   “Overall awareness” says: Problem aware 2, Solution aware 3, Product aware
   4, Most aware 5, weighted by monthly searches, the stage it rounds to and
   that stage's share. No searchable volume means all three are `null`.
10. **Clusters.** Hand the related list (query and volume) to
    `searchfit-seo:keyword-clustering` and store what it returns under
    `clusters`, with `"source": "searchfit-seo:keyword-clustering"`. Don't
    cluster here.
11. **Audience.** Run the `audience-map` skill for the topic, passing the
    cluster rankers' domains. Put its result in the snapshot's `audience`
    field. Its cost is already in this run's estimate.
12. **Save, compare, commit** as below.

## Where it saves

Write `topics/<topic-slug>/<YYYY-MM-DD>.json` in the seo-research data folder
(`MW Plugins/seo-research-data/` in the MoxyWolfLLC/Projects repo; see
“Finding the folder” in `references/snapshots.md`). A second run that day is
`<YYYY-MM-DD>-2.json`. The shape is the topic snapshot in
`references/snapshots.md`, with `schema` `seo-research/topic/1`.

One addition to that shape: `ai_cited` holds the ChatGPT counts as `rows`
(`domain`, `answers`, `of`) and the top-domains read as `llm_mentions`, its own
list with its own `source`, `read_at` and rows of `domain` and `mentions`.

- Compare with the newest earlier file in the same folder and write
  `changes_since`: searches up or down, difficulty, new or lost questions, a
  stage that moved, new rankers or cited domains. The first run writes
  `{"previous": null, "lines": ["First run"]}`.
- Every number carries `source` (the slug it came from) and `read_at`, at the
  list level at least. A value nobody could read is `null` with a `note`.
- After `log_spend`, commit the files this run wrote in the MoxyWolfLLC/Projects
  repo, with any `topics.json`, `sites.json` or `spend/` changes the server left
  uncommitted. Push, then pull back so the local checkout stays current.

## Reply

A short summary in the chat: searches a month, trend, difficulty, the overall
awareness level and what it means for the first piece of content, the three
biggest surrounding searches, what changed since last time and the run's cost.
Then call `open_dashboard` and point the user to the full report there.
