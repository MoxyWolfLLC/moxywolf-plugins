# small-model — Governance

This plugin conforms to the MoxyWolf AI Governance Manifesto. See
[`../../PLUGIN-CONFORMANCE-AND-MIGRATION-PLAN.md`](../../PLUGIN-CONFORMANCE-AND-MIGRATION-PLAN.md)
and its five tests for the full standard. Every skill passes each test that applies to it:

1. **Gate sized to stakes** — live calls spend money and send text to a third party, so they are held behind `SMALL_MODEL_LIVE=approved`, which only Dorian sets, and every call needs a `--max-usd` cap.
2. **A named human signs** — Dorian approves going live and names the Gateway key.
3. **Provenance** — output is marked as a small model's draft; the skills tell Claude to check what it relies on.
4. **Anti-rubber-stamp** — items under the confidence threshold or outside the label set are flagged `to_claude`, never acted on silently.
5. **Human above the loop** — neither skill sends, replies, deletes or writes to any customer system. Output goes back to the caller.

Risk tiers: `read-only` | `generate` | `side-effectful-gated` | `high-stakes`.

| Skill | risk_tier | note |
|---|---|---|
| `small-run` | side-effectful-gated | Sends text to the AI Gateway (paid, third party, zero data retention). Held until approved; capped per call. |
| `small-classify` | side-effectful-gated | Same, for a batch. Labels only; low confidence goes to Claude. |
