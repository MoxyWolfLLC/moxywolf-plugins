# Spec review: PLAN.md all

_2026-12-29T22:08:12+00:00 · claude-sonnet-5-5 with claude-fable-5-2 advisor (1 calls)_

I called the advisor, but its output was truncated and gave me nothing to use. These findings are my own and haven't changed.

Conflicts:
- Item 5 bullet 2 ("no organization's or product's name beyond STORIFY") and Item 5 bullet 2 ("the client and model each run used")

Ambiguities:
- Item 2 bullet 6 ("same name and value as in `dashboard.html`") and Item 2 bullet 6 ("no background color has red, green and blue all below 64"). The plan doesn't say whether `dashboard.html` has a dark background token.
- Item 1 bullet 5 ("Audit doesn't rewrite unless separately asked") and Item 2 bullet 4 ("a `draft` in audit mode returns `isError: true`"). The plan doesn't say where a separately requested audit rewrite is shown.

```json
{"contradictions": [{"id": "C1", "requirements": ["Item 5 (docs/evidence/storify/acceptance-0.2.0.md: no organization's or product's name beyond STORIFY)", "Item 5 (docs/evidence/storify/acceptance-0.2.0.md: names the client and model each run used)"], "scope": "item", "scenario": "The hand-written acceptance record must name the client and the model for each run. Those are product names such as Claude Code, Cowork or a model name. The same record may name no product beyond STORIFY.", "smallest_change": "Allow client and model names in that record as an explicit exception, or move them to installed-clients-0.2.0.md and have the acceptance record refer to runs by neutral run IDs."}],
 "ambiguities": [{"id": "A1", "requirements": ["Item 2 (every color token has the same name and value as in plugins/seo-research/server/dashboard.html, no other token)", "Item 2 (no background color has red, green and blue all below 64)"], "question": "If dashboard.html declares a dark background token (all channels below 64), the page must inherit it and also not use it as a background. Which rule wins, and which tokens may serve as backgrounds?"},
 {"id": "A2", "requirements": ["Item 1 (Audit doesn't rewrite unless separately asked)", "Item 2 (a draft in audit mode returns isError: true)"], "question": "If the writer separately asks for a rewrite after an audit, where is the rewrite shown? Audit mode rejects a draft, so it can't go through open_story_canvas in audit mode. The plan doesn't say whether it appears as text or through a Workshop call."}]}
```
