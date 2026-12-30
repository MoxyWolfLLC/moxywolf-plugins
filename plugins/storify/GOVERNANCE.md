# storify: Governance

This plugin conforms to the MoxyWolf AI Governance Manifesto. See
[`../../PLUGIN-CONFORMANCE-AND-MIGRATION-PLAN.md`](../../PLUGIN-CONFORMANCE-AND-MIGRATION-PLAN.md)
and its five tests for the full standard. The command, the skill and the tool pass each test that applies to them:

1. **Gate sized to stakes.** Every output is a draft for the writer, so the gate is the writer's own read: nothing here sends, publishes, spends or writes to another system.
2. **A named human signs.** The writer who asked for the draft decides what happens to it, and STORIFY marks it DRAFT or HOLD and never calls it approved.
3. **Provenance.** Each factual claim is traced to the writer's sources in an evidence ledger, a claim with no evidence is left out or flagged, and current, pilot, planned and hypothetical outcomes stay apart.
4. **Anti-rubber-stamp.** Workshop shows the canvas, the angles and the evidence gaps before it drafts, Audit leaves the draft unchanged, and a material blocker returns HOLD with the missing facts named.
5. **Human above the loop.** STORIFY doesn't publish, send, make a paid call or start the 4D Blog Engine, and a draft enters 4D only when the writer takes it there.

Risk tiers: `read-only` | `generate` | `side-effectful-gated` | `high-stakes`.

| Skill, command or tool | risk_tier | note |
|---|---|---|
| `storify` command | generate | `commands/storify.md`. Reads what the writer gives it and returns a draft in the chat. |
| `storify` skill | generate | `skills/storify/SKILL.md`. The six-beat method in Quick, Workshop and Audit. Drafts only, with no invented customer, anecdote, result or capability. |
| `open_story_canvas` tool | read-only | Shows the story canvas in Workshop and Audit. It returns the canvas it is given and writes nothing. |
