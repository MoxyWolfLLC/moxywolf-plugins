# Spec review: PLAN.md all

_2026-12-30T00:07:04+00:00 · claude-sonnet-5-5 with claude-fable-5-2 advisor (1 calls)_

No contradictions found. Two ambiguities:

- XE ambiguity A1 (STO-001 item 2, criterion 7 validation bullet): the plan doesn't say how the tool reports a malformed inner field. This covers a wrong-typed `angles` entry field, a missing `audit.excerpt`, a missing key in `audit.findings`, and a wrong-typed beat `note`. The dotted paths it lists don't settle whether the error names `angles`, `angles.0.pitch` or `audit.findings.T`.
- Item 1 (d) against item 2 (the `draft` in audit mode rule): Audit may rewrite when separately asked, but `open_story_canvas` rejects a `draft` in audit mode. The plan doesn't say where such a rewrite is shown.

The advisor call returned nothing usable (its output was cut off), so this review is mine alone. The plan has no Complexity paragraphs, so nothing was checked against those.

```json
{"contradictions": [],
 "ambiguities": [
  {"id": "A1", "requirements": ["Item 2: validation bullet (isError, dotted path, field order)", "Item 2: call() argument-shape bullet (angles, audit.findings)"], "question": "Which dotted path is named when an inner field is invalid: an angle's id, title or pitch with the wrong type, audit.excerpt missing, a missing key in audit.findings, or a beat's optional note with the wrong type? Is a missing finding for a beat an error at all?"},
  {"id": "A2", "requirements": ["Item 1: statement (d), Audit doesn't rewrite unless separately asked", "Item 2: validation bullet, a draft in audit mode returns isError"], "question": "When the writer separately asks for a rewrite in Audit, where is the rewrite shown, given that open_story_canvas rejects a draft in audit mode? Is it plain text outside the canvas, or a second call in workshop mode?"}
 ]}
```
