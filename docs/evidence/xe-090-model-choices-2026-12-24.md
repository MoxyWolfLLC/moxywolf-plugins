# XE-090: replacement models for the three the gateway doesn't serve

Vercel's AI Gateway doesn't serve three models that research-pipeline used through OpenRouter. This is the outside adviser's answer on what replaces them (XE-090 criterion 3).

| Before | Adviser's choice, and what the plugin uses |
|---|---|
| `perplexity/sonar-pro` | `perplexity/sonar` |
| `deepseek/deepseek-chat` | `deepseek/deepseek-v3.1` |
| `google/gemini-3-pro-preview` | `google/gemini-3.1-pro-preview` |

## How this record was made

- An outside adviser was asked earlier on 2026-12-24, and the plugin was changed to match. That first answer was not kept.
- This answer was asked for afterwards, the same day, because a review of the change found no record of the choice. It is a second answer, not a copy of the first.
- The adviser was `openai/gpt-6-astra`, called once through the gateway. The question did not say which models the plugin already used.
- The candidate list is every language model the gateway listed that day from Perplexity and DeepSeek, and from Google under a Gemini name. Prices are the gateway's list prices.
- The adviser prefers `deepseek/deepseek-v3.1` for continuity. It says `deepseek/deepseek-v4-flash` would be the better choice on cost alone if tests confirm its quality and speed. Nobody has run that test.

## The question, with the candidate list

> A research tool used three models through one provider. It is moving to Vercel's AI Gateway, which does not serve those three. For each one, choose the closest replacement from the gateway's list below. Prefer the same maker and the same product line where one is served.
>
> 1. `perplexity/sonar-pro`: used for live web search with sources.
> 2. `deepseek/deepseek-chat`: used as a cheap, fast, everyday chat model for work on academic literature. It is not used for long reasoning.
> 3. `google/gemini-3-pro-preview`: used for writing abstracts of papers.
>
> For number 2, compare `deepseek/deepseek-v3.1`, `deepseek/deepseek-v3.2` and the DeepSeek v4 models specifically, and say why you prefer your choice to the others.
>
> Give one model id from the list for each, with your reasons and anything lost in the change. Say so if you are unsure of a fact. Start your answer with three lines in this form: `1: <model id>`.
>
> The gateway's language models from these makers today (2026-12-24):
>
> | Model | Released | Context (tokens) | Input $/M | Output $/M |
> |---|---|---|---|---|
> | `perplexity/sonar` | 2025-02-19 | 127000 | 0.25 | 2.50 |
> | `deepseek/deepseek-r1` | 2025-01-20 | 128000 | 1.35 | 5.40 |
> | `deepseek/deepseek-v3.1` | 2025-08-21 | 163840 | 0.25 | 0.95 |
> | `deepseek/deepseek-v3.2` | 2025-12-01 | 128000 | 0.62 | 1.85 |
> | `deepseek/deepseek-v3.2-thinking` | 2025-12-01 | 128000 | 0.62 | 1.85 |
> | `deepseek/deepseek-v4-flash` | 2026-04-23 | 1000000 | 0.13 | 0.26 |
> | `deepseek/deepseek-v4-flash-0731` | 2026-04-23 | 1000000 | 0.13 | 0.26 |
> | `deepseek/deepseek-v4-flash-vision-exp` | 2026-08-21 | 1048576 | 0.22 | 0.65 |
> | `deepseek/deepseek-v4-pro` | 2026-04-23 | 1048600 | 1.32 | 3.96 |
> | `deepseek/deepseek-v4-pro-0813` | 2026-04-23 | 1048600 | 1.32 | 3.96 |
> | `deepseek/deepseek-v4.1-flash` | 2026-09-08 | 1048576 | 0.30 | 1.20 |
> | `deepseek/deepseek-v4.1-flash-1017` | 2026-10-17 | 1048576 | 0.30 | 1.20 |
> | `deepseek/deepseek-v4.1-flash-1017-fast` | 2026-10-17 | 1048576 | 0.60 | 2.40 |
> | `deepseek/deepseek-v4.1-flash-1017-ultrafast` | 2026-11-06 | 1048576 | 1.20 | 4.80 |
> | `deepseek/deepseek-v4.1-flash-1214` | 2026-12-14 | 1048576 | 0.25 | 1.00 |
> | `deepseek/deepseek-v4.1-flash-1214-fast` | 2026-12-14 | 1048576 | 0.50 | 2.00 |
> | `deepseek/deepseek-v4.1-flash-1214-ultrafast` | 2026-12-21 | 1048576 | 0.38 | 1.50 |
> | `deepseek/deepseek-v4.1-flash-fast` | 2026-09-29 | 1048576 | 0.60 | 2.40 |
> | `google/gemini-2.5-flash` | 2025-03-20 | 1000000 | 0.30 | 2.50 |
> | `google/gemini-2.5-flash-image` | 2025-08-26 | 32768 | 0.30 | 2.50 |
> | `google/gemini-2.5-flash-lite` | 2025-06-17 | 1048576 | 0.10 | 0.40 |
> | `google/gemini-2.5-flash-lite-batch` | 2025-06-17 | 1048576 | 0.05 | 0.20 |
> | `google/gemini-2.5-pro` | 2025-03-20 | 1048576 | 1.25 | 10.00 |
> | `google/gemini-3-flash` | 2025-12-17 | 1000000 | 0.50 | 3.00 |
> | `google/gemini-3-flash-batch` | 2025-12-17 | 1000000 | 0.25 | 1.50 |
> | `google/gemini-3-pro-image` | 2025-09-01 | 65536 | 2.00 | 12.00 |
> | `google/gemini-3.1-flash-image` | 2026-05-28 | 131072 | 0.50 | 3.00 |
> | `google/gemini-3.1-flash-lite` | 2026-05-07 | 1000000 | 0.25 | 1.50 |
> | `google/gemini-3.1-flash-lite-batch` | 2026-05-07 | 1000000 | 0.12 | 0.75 |
> | `google/gemini-3.1-flash-lite-image` | 2026-06-30 | 65536 | 0.25 | 1.50 |
> | `google/gemini-3.1-pro-preview` | 2026-02-19 | 1000000 | 2.00 | 12.00 |
> | `google/gemini-3.1-pro-preview-batch` | 2026-02-19 | 1000000 | 1.00 | 6.00 |
> | `google/gemini-3.5-flash` | 2026-05-19 | 1000000 | 1.50 | 9.00 |
> | `google/gemini-3.5-flash-lite` | 2026-07-21 | 1000000 | 0.30 | 2.50 |
> | `google/gemini-3.5-flash-lite-batch` | 2026-07-21 | 1000000 | 0.15 | 1.25 |
> | `google/gemini-3.6-flash` | 2026-07-21 | 1000000 | 0.75 | 3.75 |
> | `google/gemini-3.6-flash-batch` | 2026-07-21 | 1000000 | 0.38 | 1.88 |
> | `google/gemini-3.7-flash` | 2026-08-13 | 1000000 | 0.75 | 3.75 |
> | `google/gemini-3.8-flash` | 2026-09-02 | 1000000 | 0.75 | 3.75 |
> | `google/gemini-4-argon` | 2026-10-13 | 1000000 | 4.00 | 20.00 |
> | `google/gemini-4-carbon` | 2026-11-10 | 1000000 | 4.00 | 20.00 |
> | `google/gemini-4-hydrogen` | 2026-11-12 | 1000000 | 1.50 | 7.50 |
> | `google/gemini-4-neon` | 2026-11-18 | 1000000 | 3.00 | 15.00 |
> | `google/gemini-4-neon-fast` | 2026-11-18 | 1000000 | 6.00 | 30.00 |
> | `google/gemini-helium` | 2026-12-18 | 1048576 | 1.50 | 7.50 |
> | `google/gemini-nano-banana-2.1` | 2026-10-06 | 131072 | 1.50 | 7.50 |
> | `google/gemini-nano-banana-3` | 2026-12-08 | 131072 | 1.50 | 7.50 |
> | `google/gemini-omni-1.2-flash` | 2026-11-05 | 131072 | 1.50 | 9.00 |
> | `google/gemini-omni-flash-preview` | 2026-06-30 | 1000000 | 1.50 | 9.00 |

## The answer, word for word

> 1: perplexity/sonar
> 2: deepseek/deepseek-v3.1
> 3: google/gemini-3.1-pro-preview
>
> I’m using your supplied catalog and prices. It does **not** establish latency, reasoning-mode support, or comparative quality, so those aspects need verification.
>
> ### 1. Sonar Pro → `perplexity/sonar`
>
> **Why:** Same maker and Sonar product line, retaining the search-oriented role rather than substituting an ordinary chat model. This is the closest replacement for live web answers with sources.
>
> **What you lose:** Moving from Pro to the base tier may reduce search depth, answer quality on complex questions, and citation coverage. I cannot establish the exact differences from this table. Also verify how AI Gateway exposes citations and search options; preserving the model’s role does not guarantee an identical response schema.
>
> ### 2. DeepSeek Chat → `deepseek/deepseek-v3.1`
>
> **Why:** My conservative, continuity-first choice for ordinary, non-long-reasoning chat. It is a V3-family general-chat replacement with low listed prices and a substantial context window—not a claim that it is the fastest or cheapest model available.
>
> `deepseek-chat` is a provider alias, not an immutable version identifier; without the original provider’s mapping, I cannot establish its exact underlying model.
>
> | Candidate | Comparison for this workload |
> |---|---|
> | **V3.1 — selected** | **$0.25 input / $0.95 output per million**, with **163,840 tokens** of context. A conservative V3-family choice for routine literature discussion. Confirm that the gateway exposes non-thinking operation. |
> | **V3.2** | **$0.62 / $1.85**, with **128,000 tokens**. It costs more and offers less listed context. It may improve quality, but the supplied information does not establish an improvement worth that premium for this workload. I would not choose the explicit `-thinking` variant. |
> | **V4 Flash / Flash-0731** | **$0.13 / $0.26**, with **1 million tokens**: clearly better on listed price and context. These are strong alternatives, but the table does not establish latency, non-thinking behavior, or migration compatibility. My preference for V3.1 is continuity—not evidence that V4 Flash is slower or worse. |
> | **V4 Pro variants** | **$1.32 / $3.96**. Their substantially higher prices are difficult to justify for a cheap everyday-chat role without demonstrated quality gains. |
> | **V4.1 Flash variants** | Much larger context, but generally higher listed prices than V3.1; `1214` comes close at **$0.25 / $1.00**. “Fast” labels alone do not establish measured latency. The experimental vision variant of V4 Flash also adds no clear benefit for a text-only workload. |
>
> **What you lose:** Exact alias continuity and potentially newer-model capabilities. You also forgo V4 Flash’s substantial price advantage and larger context. **If testing confirms satisfactory non-thinking behavior, latency, and literature-answer quality, V4 Flash would be the better cost-first choice.**
>
> ### 3. Gemini 3 Pro Preview → `google/gemini-3.1-pro-preview`
>
> **Why:** Same maker, same **Pro Preview** line, and the closest named successor. It preserves the intended general-purpose writing tier rather than switching to Flash, an image specialization, or an uncertain Gemini 4 tier.
>
> **What you lose:** Exact output/style continuity and reproducibility against the previous preview. Abstract quality should be checked on representative papers; a newer version does not guarantee better factual fidelity. The listed replacement offers **1 million tokens** at **$2 input / $12 output per million**, but the table does not provide the old model’s prices for comparison.
