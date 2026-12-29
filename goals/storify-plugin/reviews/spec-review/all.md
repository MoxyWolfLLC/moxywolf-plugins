# Spec review: PLAN.md all

_2026-12-29T23:35:30+00:00 · claude-sonnet-5-5 with claude-fable-5-2 advisor (1 calls)_

I checked the advisor's two extra pairs against the plan text. Both are ambiguities, not contradictions, because each can be satisfied in some reachable way. A1 to A3 stand as before.

- A4: STO-001 item 5 bullet 2 (scenario "a claim with no evidence") and bullet 3 (a product fact with no document is left out of the input). The claim has no evidence, so it is probably a product fact with no document. The rule would then drop it, and the scenario couldn't be built. The plan doesn't say whether the claim may be a product fact.
- A5: STO-001 item 2 bullet 10 (capture "with the working tree clean") and the same bullet's "the script that posts the messages is the builder's own and is not committed". An uncommitted script, or the screenshots written under `docs/evidence/` before the commit, would leave the tree dirty. The plan doesn't say where the script and the captures sit during capture.

```json
{"contradictions": [],
 "ambiguities": [
  {"id": "A1", "requirements": ["STO-001 item 2 bullet 4", "STO-001 item 2 bullet 5"], "question": "Inside one beat, is `text` or `evidence` checked first when both are invalid? What dotted path names an invalid nested field in `angles`, `gaps` or `audit.findings`?"},
  {"id": "A2", "requirements": ["STO-001 item 2 bullet 6", "STO-001 item 2 bullet 3"], "question": "Does an empty or whitespace-only `error` string in `structuredContent` count as 'holds error'? If it does, what does the error state show?"},
  {"id": "A3", "requirements": ["STO-001 item 1 bullet 2", "STO-001 item 5 bullet 1"], "question": "Item 5 picks a mode with the command's `--mode quick|workshop|audit` argument. Does item 1 require `commands/storify.md` to accept `--mode`? The command file is carried from the candidate and changed only where a line requires it."},
  {"id": "A4", "requirements": ["STO-001 item 5 bullet 2", "STO-001 item 5 bullet 3"], "question": "The 'claim with no evidence' scenario needs an unsupported claim. A product fact with no document must be left out of the input. May the unsupported claim be a product fact, or must it be a non-product claim?"},
  {"id": "A5", "requirements": ["STO-001 item 2 bullet 10"], "question": "Screenshots are captured 'with the working tree clean', and the posting script is 'not committed'. Where do the script and the captured PNGs live during capture so the tree stays clean?"}
 ]}
```
