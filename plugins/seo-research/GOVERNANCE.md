# seo-research: Governance

This plugin conforms to the MoxyWolf AI Governance Manifesto. See
[`../../PLUGIN-CONFORMANCE-AND-MIGRATION-PLAN.md`](../../PLUGIN-CONFORMANCE-AND-MIGRATION-PLAN.md)
and its five tests for the full standard. Every skill passes each test that applies to it:

1. **Gate sized to stakes.** Every run spends money on a third party through Composio's instant accounts. Each skill prices the run first from `references/prices.md`, asks before anything over $1, and stops before the month passes $25. A scheduled run never asks: it stops and reports what the run would have cost.
2. **A named human signs.** Dorian owns the spend. A run over $1 waits for his yes, and the $25 cap is his number.
3. **Provenance.** Every number in a snapshot carries its `source` slug and a `read_at` date. A value nobody could read is `null` with a note, never a zero or a guess. `references/sources.md` lists each source and its caveat.
4. **Anti-rubber-stamp.** A dashboard Research or Run button shows its cost on its face, and a press runs it on the server (no run costs more than $0.30), which refuses a run that would pass the $25 cap. In chat, Claude checks the cap and asks before anything over $1. Every paid run is logged with what Composio charged, so the spend log shows what was spent.
5. **Human above the loop.** The plugin sends nothing, posts nothing and writes to no customer system. It doesn't sign up for a vendor, add a key or start a Composio connection. Its only writes are rows in its own Supabase table (`public.seo_research_files`), made through its server's tools: dated snapshots, which are never overwritten, saved topics and sites, and the spend log.

Risk tiers: `read-only` | `generate` | `side-effectful-gated` | `high-stakes`.

| Skill | risk_tier | note |
|---|---|---|
| `topic-research` | side-effectful-gated | Paid third-party reads, about $0.57 a topic. Priced first, capped, logged. Saves a snapshot through `save_snapshot`. |
| `rank-watch` | side-effectful-gated | Paid top-10 checks. Reads Search Console only when it is already connected. |
| `link-watch` | side-effectful-gated | Paid backlink reads. Re-checks the cap before it pulls lists. |
| `competitor-gap` | side-effectful-gated | Paid competitor reads, about $0.30. Hands ideas on and acts on none. |
| `site-crawl` | side-effectful-gated | Paid crawl of my own sites only. Hard numbers, no judgments. |
| `ai-answer-watch` | side-effectful-gated | Paid ChatGPT answer runs. Records whether a site is cited. |
| `audience-map` | side-effectful-gated | Paid reads, about $0.30. Labeled as a SparkToro stand-in. Panels no API can fill show as not available. |
| MCP server (`open_dashboard`, `get_snapshots`, `get_spend`, `log_spend`, `save_topic`, `save_site`, `save_snapshot`) | read-only | Hosted on Vercel behind a secret URL token. These tools' only network call is to its own Supabase table. `log_spend`, `save_topic`, `save_site` and `save_snapshot` write that table only, and `save_snapshot` never overwrites a snapshot. |
| MCP server (`run_topic_research`, `run_site_check`) | paid, capped | A dashboard press. Checks the $25 month cap before any call, then runs DataForSEO tools through Composio's instant account with the server's `COMPOSIO_API_KEY`, Dorian's Composio consumer key (Vercel and the vault's `seo-research.env`), which bills his Composio wallet and could reach any app connected to his Composio account, saves one snapshot and logs the charge. Anyone holding the connector URL can run it. |
