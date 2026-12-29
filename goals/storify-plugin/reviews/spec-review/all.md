# Spec review: PLAN.md all

_2026-12-29T22:33:18+00:00 · claude-sonnet-5-5 with claude-fable-5-2 advisor (1 calls)_

The advisor call returned nothing usable (its output was truncated), so these findings are my own analysis. I found no contradictions and the plan has no Complexity paragraphs to check against. Three ambiguities remain.

- **A1, Item 2, validation order inside a beat.** The plan fixes the order across beats (`S` to `FY`). It doesn't fix the order between a beat's `text`, `evidence` and `note`. A beat with no `text` and a bad `evidence` label could be named as `beats.S.text` or `beats.S.evidence`. The plan also needs separate error paths for a missing beat and a beat with no `text`.
- **A2, Item 2, nested unknown fields.** The input is filtered "at the top level and inside each beat" only. The plan doesn't say what happens to unknown fields inside `angles`, `gaps` and `audit`, whose shapes the builder chooses.
- **A3, Item 3, throwing store and runner.** A call to `open_story_canvas` through `mcpResponse` must work with a store and runner that throw on any use. The plan doesn't say whether `mcpResponse` touches them before it dispatches a `tools/call`. This also relates to the requirement that `mcpResponse` keep the meaning it has in seo-research today.

```json
{"contradictions": [],
 "ambiguities": [
  {"id": "A1", "requirements": ["2 (call validation order and error paths)"], "question": "Within a single beat, which field is checked first (text, evidence, note), and which dotted path is returned when a beat has both a missing text and an invalid evidence label? Is a missing beat distinct from a beat with no text?"},
  {"id": "A2", "requirements": ["2 (valid call structuredContent filtering)"], "question": "Are unknown fields inside angles, gaps and audit kept or removed from structuredContent? The plan only states removal at the top level and inside each beat."},
  {"id": "A3", "requirements": ["3 (mcpResponse call through throwing store and runner)", "3 (mcpResponse signature and meaning as in seo-research today)"], "question": "Does mcpResponse touch the store or runner for any tools/call before dispatch? If it does, open_story_canvas cannot pass the throwing-store test, so the plan must say mcpResponse leaves them unused for tools it doesn't own."}
 ]}
```
