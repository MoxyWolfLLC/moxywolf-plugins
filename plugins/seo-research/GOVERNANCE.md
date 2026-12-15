# seo-research: Governance

This plugin conforms to the MoxyWolf AI Governance Manifesto. See
[`../../PLUGIN-CONFORMANCE-AND-MIGRATION-PLAN.md`](../../PLUGIN-CONFORMANCE-AND-MIGRATION-PLAN.md)
and its five tests for the full standard. Every skill passes each test that applies to it:

1. **Gate sized to stakes.** Every run spends money on a third party through Composio's instant accounts. Each skill prices the run first from `references/prices.md`, asks before anything over $1, and stops before the month passes $25. A scheduled run never asks: it stops and reports what the run would have cost.
2. **A named human signs.** Dorian owns the spend. A run over $1 waits for his yes, and the $25 cap is his number.
3. **Provenance.** Every number in a snapshot carries its `source` slug and a `read_at` date. A value nobody could read is `null` with a note, never a zero or a guess. `references/sources.md` lists each source and its caveat.
4. **Anti-rubber-stamp.** The dashboard never spends. A Research or Run press shows the cost and sends a chat message. Claude then checks the cap and asks again before anything over $1. Every paid call is logged with `log_spend`, so the spend log shows what was approved.
5. **Human above the loop.** The plugin sends nothing, posts nothing and writes to no customer system. It doesn't sign up for a vendor, add a key or start a Composio connection. Its only writes are dated JSON files in the seo-research data folder of the MoxyWolfLLC/Projects repo, which the skills commit and push.

Risk tiers: `read-only` | `generate` | `side-effectful-gated` | `high-stakes`.

| Skill | risk_tier | note |
|---|---|---|
| `topic-research` | side-effectful-gated | Paid third-party reads, about $0.57 a topic. Priced first, capped, logged. Writes a snapshot and commits it. |
| `rank-watch` | side-effectful-gated | Paid top-10 checks. Reads Search Console only when it is already connected. |
| `link-watch` | side-effectful-gated | Paid backlink reads. Re-checks the cap before it pulls lists. |
| `competitor-gap` | side-effectful-gated | Paid competitor reads, about $0.30. Hands ideas on and acts on none. |
| `site-crawl` | side-effectful-gated | Paid crawl of my own sites only. Hard numbers, no judgments. |
| `ai-answer-watch` | side-effectful-gated | Paid ChatGPT answer runs. Records whether a site is cited. |
| `audience-map` | side-effectful-gated | Paid reads, about $0.30. Labeled as a SparkToro stand-in. Panels no API can fill show as not available. |
| MCP server (`open_dashboard`, `get_snapshots`, `get_spend`, `log_spend`, `save_topic`, `save_site`) | read-only | Opens no network connection and holds no key. `log_spend`, `save_topic` and `save_site` edit local snapshot files only. |
