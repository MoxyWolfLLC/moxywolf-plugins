# frontier-founder — Governance

This plugin conforms to the MoxyWolf AI Governance Manifesto. See
[`../../PLUGIN-CONFORMANCE-AND-MIGRATION-PLAN.md`](../../PLUGIN-CONFORMANCE-AND-MIGRATION-PLAN.md)
and its five tests for the full standard. Every skill/command passes each test that applies to it:

1. **Gate sized to stakes** — a human checkpoint before any high-stakes / irreversible action.
2. **A named human signs** — high-tier output requires one *named* human to approve, recorded.
3. **Provenance** — claim-bearing output carries source + date; no fabricated citations.
4. **Anti-rubber-stamp** — refuses to ship below threshold; oversight is auditable.
5. **Human above the loop** — no autonomous irreversible action; a named human owns the outcome.

Risk tiers: `read-only` | `generate` | `side-effectful-gated` | `high-stakes`.

| Skill / command | risk_tier | note |
|---|---|---|
| `blog-post` (command) | generate | Converts a draft markdown file into a publication-ready Frontier Founder blog post (formatted, JSON-LD, brand-aligned hero image) and **saves both files into the FrontierFounder repo — a local file write, no `git` commit/push**. Output does not auto-ship; a human commits and deploys separately. **Flag:** if this command ever gains a publish/push step (commit, push, deploy, or LinkedIn/Company-Page broadcast), that step is `side-effectful-gated`/`high-stakes` and must route through 4d-blog-engine's nonce-bound Release Owner Gate rather than acting autonomously. |
| `seed-terms` (skill, FF-001) | generate | Copied from seed-skill (MIT). Reads a SAFE or term sheet and does the dilution math locally. Not legal advice. No send. |
| `seed-dataroom` (skill, FF-001) | generate | Copied from seed-skill (MIT). Builds and checks the data room index locally. No send. |
| `seed-coach` (skill, FF-001) | generate | Copied from seed-skill (MIT). Rehearses the investor call locally. No send. |
| `seed-investors` (skill, FF-001) | generate | Copied from seed-skill (MIT). Ranks investors from public sources and makes requests to SEC EDGAR, with a User-Agent from `SEC_USER_AGENT` or a local `seed/config.json`, never committed. Its `outreach.md` drafts investor emails and invites; each send is `high-stakes` (below). |

**Every send is `high-stakes` (FF-001.9).** A send is any investor email (an outreach intro or follow-up, or an investor update) or Calendar invite. Before each batch, Dorian gets an `AskUserQuestion` card marked `reserved:public` holding the exact sender, recipients, subject and body of every message. Only his answer on that card approves it, and the decision is recorded with `record_decision.py --tier high-stakes` and pushed. A typed answer in the chat never approves a send. The sender is dorianc@opencontrols.ai.
