# AI Gateway Multi-Model Swarm Configuration

## API Basics

```
Endpoint: https://ai-gateway.vercel.sh/v1/chat/completions
Auth: Bearer token (AI_GATEWAY_API_KEY)
```

## Model Roster

### Tier 1: Always Use

| Model | ID | Why | Cost (input/output per M tokens) |
|-------|-----|-----|------|
| Perplexity Sonar | `perplexity/sonar` | Live web search. The gateway has no Sonar Pro. The URLs come only in the answer text: the reply has no `citations` field. In a one-prompt check on 2026-12-24, all 5 URLs existed, but only 2 of the 5 sources were on the exact topic, so judge relevance. | $0.25/$2.50 plus a search fee |

### Tier 2: Pair with Perplexity

| Model | ID | Why | Cost |
|-------|-----|-----|------|
| Google Gemini 2.5 Flash | `google/gemini-2.5-flash` | Fast, strong on government/standards docs. Use Flash not Pro — Pro burns tokens on reasoning before output. | $0.30/$2.50 |
| Anthropic Claude Sonnet | `anthropic/claude-sonnet-5` | Deep reasoning, honest about uncertainty, strong cross-domain connections. Good complement to Perplexity. | $2/$10 |
| DeepSeek V3.1 | `deepseek/deepseek-v3.1` | Cheap, fast, good at academic literature. Default DeepSeek pick for everyday use; switch to R1 when deep reasoning is worth the latency. | $0.25/$0.95 |

### Models to Avoid

| Model | ID | Why |
|-------|-----|-----|
| OpenAI GPT-4o | `openai/gpt-4o` | **Fabricates URLs.** Every URL it returned in testing was `example.com`. Cannot be trusted for source discovery. |
| DeepSeek R1 | `deepseek/deepseek-r1` | Slower than chat variants — reasoning phase routinely runs 30-90s. Usable now that the dispatch helper has a 180s timeout, but default to `deepseek/deepseek-v3.1` unless reasoning depth matters. |
| Google Gemini 2.5 Pro | `google/gemini-2.5-pro` | Spends most of its 3000-token budget on internal reasoning, hits max_tokens before generating output. Use Flash. |

### Tier 3: Specialist (Use for Specific Needs)

| Model | ID | Why | Cost |
|-------|-----|-----|------|
| Meta Llama 4 Scout | `meta/llama-4-scout` | 128K context on the gateway. Use for comparing several standards at once; for a very large document use Gemini 2.5 Flash (1M). | $0.17/$0.66 |

## Prompt Variants

### Claude 5-class parameter exception

The request templates below include `temperature`. **For any `anthropic/claude-*-5*` slug (claude-sonnet-5, claude-fable-5), omit `temperature` entirely** – Anthropic's API refuses non-default sampling parameters on Claude 5-class models. The gateway accepts them, but Sonnet 5 seems to ignore them. Also give the Claude slot ~30% more `max_tokens` than the template value: Sonnet 5's adaptive thinking counts against `max_tokens` and its tokenizer runs denser. All other providers use the templates as written.

### Standard Discovery Prompt

For initial topic-first discovery. Optimized for breadth.

```json
{
  "model": "{model_id}",
  "messages": [
    {
      "role": "user",
      "content": "You are a research discovery agent. Find ALL significant sources — academic papers, government publications, industry whitepapers, blog posts, conference talks, and standards documents — on this topic:\n\nTOPIC: {topic}\nCONTEXT: {description}\n\nFor each source provide:\n1. Title (exact)\n2. Authors\n3. Year\n4. Type: academic | government | industry | blog | standard | book\n5. URL or DOI (real only, never fabricate)\n6. 2-3 sentence description\n7. Why it's relevant\n\nFind at least 15 sources. Prioritize: seminal works, recent publications (last 3 years), government standards (NIST, DISA, DoD), practitioner perspectives, and contrarian viewpoints.\n\nFormat as JSON array: [{\"title\": \"...\", \"authors\": \"...\", \"year\": 2024, \"type\": \"academic\", \"url\": \"...\", \"doi\": \"...\", \"description\": \"...\", \"relevance\": \"...\"}]"
    }
  ],
  "temperature": 0.3,
  "max_tokens": 4000
}
```

### Gap-Filling Prompt

For targeted expansion when specific gaps are identified.

```json
{
  "model": "{model_id}",
  "messages": [
    {
      "role": "system",
      "content": "You are a research gap analyst. The user has an existing research library and needs sources covering specific missing areas."
    },
    {
      "role": "user",
      "content": "RESEARCH TOPIC: {topic}\n\nEXISTING COVERAGE (themes already well-covered):\n{list_of_covered_themes}\n\nIDENTIFIED GAPS:\n{list_of_gaps}\n\nFind 5-10 sources specifically addressing each gap. Focus on the gaps, not the already-covered themes.\n\nFormat as JSON array with an additional field: \"fills_gap\": \"name of gap this addresses\""
    }
  ],
  "temperature": 0.3,
  "max_tokens": 4000
}
```

### Deep-Dive Prompt

For finding everything on a narrow sub-topic.

```json
{
  "model": "{model_id}",
  "messages": [
    {
      "role": "user",
      "content": "Find every significant source you can on this SPECIFIC sub-topic:\n\nSUB-TOPIC: {narrow_topic}\nBROADER CONTEXT: {library_topic}\n\nI need exhaustive coverage — even obscure sources, conference presentations, working papers, and draft standards. Include sources from outside the US if relevant.\n\nFormat as JSON array."
    }
  ],
  "temperature": 0.4,
  "max_tokens": 6000
}
```

## Merge Algorithm

### Step 1: Normalize

For each source from each model:
- Lowercase and strip punctuation from title
- Extract DOI if embedded in URL (e.g., `doi.org/10.1234/...` → `10.1234/...`)
- Normalize author names to `Surname, Initial.` format
- Parse year as integer

### Step 2: Match

Two sources are considered the same if:
- DOI match (exact, case-insensitive) — highest confidence
- URL match (exact after stripping protocol and trailing slash)
- Title similarity > 85% (Levenshtein ratio on normalized titles)
  AND year matches (±1 year tolerance)

### Step 3: Merge Metadata

When merging duplicates:
- Prefer DOI from any source that has one
- Prefer URL from Perplexity (most likely to be current/valid)
- Prefer abstract/description from the longest version
- Combine `discovered_by` arrays
- Keep the most specific `type` classification

### Step 4: Confidence Score

```
sources_found_by = count of unique models that found this source

confidence:
  3+ models → "high" (almost certainly real)
  2 models  → "medium" (likely real, worth including)
  1 model   → "low" (validate URL before including)
```

### Step 5: Validate Low-Confidence

For sources found by only 1 model:
- If it has a DOI → validate via CrossRef API
- If it has a URL → HEAD request to check for 404
- If neither validates → mark as "unverified" but still present to user
  with a warning flag

## Rate Limits and Parallelism

AI Gateway handles rate limiting per-model. Dispatch all models in one batch
via Council's `scripts/gateway_dispatch.py`:

```bash
python3 "${COUNCIL_PLUGIN}/scripts/gateway_dispatch.py" \
    --jobs swarm-jobs.json --out swarm/ --timeout 180 --max-workers 6
```

The helper's 180s default timeout and 6-worker pool comfortably handles 2-3 models
in parallel. Failed models write `ok: false` to their `{id}.json` — read the
`_summary.json` for the per-model picture and proceed with whichever returned.

## Example Cost

One Perplexity Sonar call that returned 5 sources cost $0.003 through the gateway (2026-12-24). A full run with two or
three models should stay under $0.10. For the actual figure, add up `response.usage.cost` in the result files.
