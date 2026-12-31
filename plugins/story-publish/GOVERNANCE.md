# story-publish: Governance

This plugin conforms to the MoxyWolf AI Governance Manifesto. See
[`../../PLUGIN-CONFORMANCE-AND-MIGRATION-PLAN.md`](../../PLUGIN-CONFORMANCE-AND-MIGRATION-PLAN.md)
and its five tests for the full standard. The command and the skill pass each test:

1. **Gate sized to stakes.** A publish is public, and on Substack it can email every subscriber. So each platform has its own approval card, and nothing is published without the approver's answer on it.
2. **A named human signs.** The card names the approver and its approve answer reads "approve as" with that name. The skill refuses a name that is not a person's.
3. **Provenance.** The proof comes from STORIFY's ledger and Audit report, or from 4D's signed gate, and the plugin publishes nothing without it. It verifies no claim itself. A story or image built from a session file is refused.
4. **Anti-rubber-stamp.** The skill refuses a story with no proof, a failed proof or a placeholder, and stops when the draft differs from the story in a word. Every card answer, not only an approval, goes to the gate log with the time the card was shown. An answer the recorder could not write is printed in the final report.
5. **Human above the loop.** The skill never signs in, never answers a human check, never repeats a publish it cannot confirm, and never changes the story's words. The gate log is a record for people to read and it holds nothing back.

Risk tiers: `read-only` | `generate` | `side-effectful-gated` | `high-stakes`.

| Skill or command | risk_tier | note |
|---|---|---|
| `story-publish` command | high-stakes | `commands/story-publish.md`. Takes the story, its proof and the approver's name, and hands them to the skill. |
| `story-publish` skill | high-stakes | `skills/story-publish/SKILL.md`. Publishes to Substack and then Medium in the writer's own Chrome, each on a named approval card. |
