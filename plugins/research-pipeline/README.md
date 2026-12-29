# Research Pipeline Plugin

End-to-end research-to-publication pipeline for Cowork. Start with a topic — not
a file. Everything runs in conversation, from literature discovery through published
article with bibliography.

## What It Does

Takes you from a research question to a published, voice-injected article:

1. **Discover** — Search academic + industry + government sources via API engine AND multi-model swarm (Perplexity, Gemini, DeepSeek via AI Gateway)
2. **Verify** — 4-layer citation verification (DOI, arXiv, semantic, LLM relevance)
3. **Synthesize** — Build Mermaid thematic maps + define your writing perspective
4. **Write** — Sorkin DOB narrative arc + MoxyWolf voice + voice injection interview + Chicago bibliography
5. **Import** (optional) — Add your own collected BibTeX references on top

## Quick Start

Just say: **"I want to research STIG automation"**

The pipeline discovers sources, verifies them, builds a thematic map, defines your
writing perspective, interviews you for voice, and produces a publication-ready article
with Sorkin's Desire-Obstacle-Battle narrative structure and a full bibliography.

## Components

### Skills

| Skill | Purpose |
|-------|---------|
| `research-pipeline` | Orchestrator — coordinates the full workflow |
| `literature-discovery` | Multi-source search + multi-model swarm — the entry point |
| `citation-verifier` | 4-layer reference validation |
| `research-synthesizer` | Thematic analysis + perspective building |
| `content-writer` | Sorkin DOB narrative + MoxyWolf voice + voice injection + bibliography |
| `import-bibtex` | BibTeX parsing + abstract enrichment (alternative entry point) |
| `research-evaluator` | Claim-level grounding check — does the article follow from its sources? |

### Commands

| Command | Description |
|---------|-------------|
| `/discover-literature` | Search for sources on a topic (new or existing library) |
| `/verify-citations` | Run citation verification on a library |
| `/synthesize-research` | Build thematic maps and perspectives |
| `/write-article` | Write a research-backed article with DOB narrative + voice injection |
| `/import-bibtex` | Import a BibTeX file (alternative to discovery) |
| `/research-status` | Show library stats and health |
| `/research-eval` | Grade a finished article's claims against its cited sources |

### Two levels of rigor

`/verify-citations` asks whether the sources exist — DOI resolves, arXiv ID is real, the abstract is topically relevant. `/research-eval` asks the harder question: whether each sentence citing a source actually follows from it. A citation can pass every check in the first and still be doing no work in the second, and quiet overstatement — a hedge dropped, a "suggests" upgraded to a "shows" — is the failure that survives everything else and gets caught in public. Run the eval before anything goes out.

### Deep research

`/discover-literature` runs one flat round by default. Ask it to go deep and it runs the bounded recursive loop instead: each level distills what it found into a learnings digest, and the digest generates the next level's queries, so the search follows the corpus instead of the opening guess. Defaults are breadth 4, depth 2 — it declares the estimated spend before running and records the actuals into the library. Protocol in `skills/literature-discovery/references/deep-research-loop.md`.

## Setup

Already done. The Supabase project `research-pipeline` is live at
`https://xoiazflgpfeuxmwhmsbv.supabase.co` with all tables and functions deployed.

### Required Connections

- **Supabase MCP** — already connected
- **Google Drive MCP** — for file uploads
- **Mermaid MCP** — for diagram validation/rendering
- **AI Gateway API key** — for the multi-model literature swarm. Stored as a team-shared `.env` file in the vault at `MoxyWolf Vault/_Shared Knowledge/Agents and Plugins/aigateway.env` (one line, `AI_GATEWAY_API_KEY=vck_...`). research-pipeline delegates to Council's `scripts/gateway_dispatch.py` and `scripts/gateway_key.py`, both of which auto-discover the file in the Cowork bash sandbox vault mount or a native macOS Google Drive mount — no shell-rc edits needed. Requires Council v0.27.0+ installed alongside.
- Built-in **WebSearch** + **WebFetch** for general web; **Apify** MCP for heavier scraping if needed

## Architecture

```
"I want to research [topic]"
  |
  v
/discover-literature
  |-- API Engine: OpenAlex + Semantic Scholar + arXiv + Web Search
  |-- Multi-Model Swarm: Perplexity + Gemini + DeepSeek (via AI Gateway)
  |-- Merge, deduplicate, score by cross-model agreement
      |-- Creates library -> Ingests approved sources
          |
          |-->  /verify-citations
          |      |-- CrossRef + arXiv + Semantic matching + LLM relevance
          |
          |-->  /synthesize-research
          |      |-- Theme inventory -> Mermaid diagram -> Perspective architect
          |
          |-->  /write-article
          |      |-- Voice injection interview (8 questions)
          |      |-- Sorkin DOB arc: Desire -> Obstacle -> Battle -> Unresolved
          |      |-- MoxyWolf voice + anti-detection checklist
          |      |-- Chicago bibliography with URLs
          |
          |-->  /discover-literature (again, to expand)
                 |-- Citation chaining, gap-driven search, temporal expansion

All data -> Supabase (citations, thematic_maps, research_perspectives)
All files -> Google Drive
```

## Composio fallback

For apps with no native MCP connector, this plugin can reach them through Composio's Tool Router when the Composio connector is installed. See the `composio` plugin.

## Version history

- **0.5.0**: XE-094. The n8n workflow is gone. `scripts/import_bibtex.py` does its work, and `/import-bibtex` runs it. Abstracts now come from CrossRef, OpenAlex or arXiv, or from a summary of the linked page. They're no longer written from a paper's title.
- **0.4.0**: XE-090. The literature swarm, BibTeX enrichment and the n8n workflow use Vercel's AI Gateway instead of OpenRouter. The gateway has no `perplexity/sonar-pro`, `deepseek/deepseek-chat` or `google/gemini-3-pro-preview`, so they are now `perplexity/sonar`, `deepseek/deepseek-v3.1` and `google/gemini-3.1-pro-preview`. The choices and their reasons are in `docs/evidence/xe-090-model-choices-2026-12-24.md`.
