---
name: ai-answer-watch
description: >-
  Runs each of my sites' AI prompts from sites.json through real ChatGPT
  answers, and once a month reads which domains AI answers cite for the site's
  topic. Logs whether my site is mentioned or cited and who shows up instead,
  writes a dated snapshot and hands the result to searchfit-seo's
  ai-visibility. About $0.22 for 10 prompts, on Composio's instant account.
  One model, sampled, so it swings run to run. Use when the user says “do AI
  answers mention me”, “AI visibility”, “check ChatGPT for my site”, “AI
  answer watch”, “who does ChatGPT recommend for”, “am I cited in AI
  answers”, or asks to track a prompt for a site.
argument-hint: "[domain | all] [--citations]"
---

# ai-answer-watch

Real answers instead of guesses. It measures one model on a sample, so a
single run can swing; the trend across runs is what counts. Say so in the
reply.

`references/` below is this plugin's references folder
(`${CLAUDE_PLUGIN_ROOT}/references/`).

## Cost first

Before any paid call:

1. Estimate the run from `references/prices.md`: $0.01 a prompt, plus $0.12 for
   the top-domains read when it runs. Ten prompts with the top-domains read is
   about $0.22.
2. Call the seo-research server's `get_spend` tool. If it isn't there, add up
   this month's `spend/<YYYY-MM>.jsonl` the way `references/snapshots.md` says.
3. If this month's spend plus the estimate would pass $25, stop. Say how much
   is left and what the run needs.
4. If the run is over $1, state the total and the calls behind it and wait for
   a yes.
5. In a scheduled run, still do steps 1 to 3. Never ask: if the run is over $1,
   stop and report what it would have cost.
6. After the run, call `log_spend` with the skill (`ai-answer-watch`), the
   target, the estimate, the actual cost if Composio stated one, and each slug
   with its count.

## Tools

All calls go through Composio, with `COMPOSIO_MULTI_EXECUTE_TOOL` on the
Composio connector. These run on Composio's instant account. Never call
`COMPOSIO_MANAGE_CONNECTIONS`, and never ask the user for a signup or an API
key.

- `DATAFORSEO_GET_AI_OPTIMIZATION_CHAT_GPT_LLM_RESPONSES_LIVE`, one call per
  prompt
- `DATAFORSEO_GET_AI_OPTIMIZATION_LLM_MENTIONS_TOP_DOMAINS_LIVE`, once a month
  per site, or when asked (`--citations`)

## Steps

1. Read `sites.json`. Take the site named, or every site for `all`, with each
   site's `prompts`. A site with no prompts is skipped and named in the reply.
2. Run each prompt through ChatGPT responses. For each answer, record whether
   the site is `mentioned` (named in the text) and which domains it cites.
3. If no top-domains read for this site is in this month's snapshots, or the
   user asked, run one for the site's main keyword (its first tracked keyword).
   Note where the site falls in that list, or that it's absent.
4. Hand the result to `searchfit-seo:ai-visibility` for what to do about it.
5. Save, compare, commit as below.

## Where it saves

Write `sites/<domain>/ai/<YYYY-MM-DD>.json` in the seo-research data folder
(`MW Plugins/seo-research-data/` in the MoxyWolfLLC/Projects repo; see
“Finding the folder” in `references/snapshots.md`). A second run that day is
`<YYYY-MM-DD>-2.json`. The shape is the ai snapshot in
`references/snapshots.md`, with `schema` `seo-research/site-ai/1` and
`"handed_to": "searchfit-seo:ai-visibility"`. A top-domains read goes in a
`top_domains` list with its own `source` and `read_at`.

- Compare with the newest earlier file in the same folder and write
  `changes_since`: prompts that started or stopped mentioning the site, and
  domains that newly show up instead. The first run writes
  `{"previous": null, "lines": ["First run"]}`.
- Every number carries `source` (the slug it came from) and `read_at`, at the
  list level at least. A value nobody could read is `null` with a `note`.
- After `log_spend`, commit the files this run wrote in the MoxyWolfLLC/Projects
  repo, with any `topics.json`, `sites.json` or `spend/` changes the server left
  uncommitted. Push, then pull back so the local checkout stays current.

## Reply

Per site: mentioned in how many of the prompts, who shows up instead most
often, what changed, and one line that this is one model, sampled. Then the
run's cost.
