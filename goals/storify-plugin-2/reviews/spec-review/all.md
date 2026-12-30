# Spec review: PLAN.md all

_2026-12-30T06:00:09+00:00 · claude-sonnet-5-5 with claude-fable-5-2 advisor (1 calls)_

The advisor call returned nothing usable: its output was cut off at max_tokens. The findings below are therefore the same as my earlier ones. They are my own read of the plan, with no advisor input.

I found no firm contradictions. Each item below is an ambiguity.

- **A1:** item 1 (d) and (a) against item 2's rule that a `draft` in audit mode returns `isError`.
- **A2:** item 3's version bump to 0.5.0 against its rule that no seo-research test assertion is removed or weakened.
- **A3:** item 5's "no file under `commands/`, `skills/` or `references/` changes" against item 1's edits to carried files.
- **A4:** item 2's check order inside a single beat.
- **A5:** which goal branch item 5's installs and SHAs refer to. Item 1 names `goal/storify-plugin-2` and item 5 names `goal/storify-plugin`.
- **A6:** item 4's "the host is merged" Status sentence against item 3's definition of the merge.

```json
{"contradictions": [],
 "ambiguities": [
  {"id": "A1", "requirements": ["item 1 (d) Audit doesn't rewrite unless separately asked", "item 1 (a) canvas opens through open_story_canvas in Workshop and Audit", "item 2 draft in audit mode returns isError"], "question": "If an Audit is separately asked to rewrite, where does the rewrite go, given open_story_canvas refuses a draft in audit mode? Is it shown as text, or is the call made in workshop mode?"},
  {"id": "A2", "requirements": ["item 3 seo-research moves from 0.4.0 to 0.5.0", "item 3 every seo-research test that passes on the base still passes, no assertion removed or weakened"], "question": "If a seo-research or repository test asserts version 0.4.0 or manifest and marketplace parity, may that assertion be updated for the bump?"},
  {"id": "A3", "requirements": ["item 5 this goal changes no file under plugins/storify/commands/, skills/ or references/", "item 1 carried files changed only where a line requires it (sources.md strings, seven statements)"], "question": "Do the carried files already meet every item 1 line, so that no edit is needed? If any doesn't, do the first run's acceptance records still stand?"},
  {"id": "A4", "requirements": ["item 2 fields are checked in the order mode, title, the beats from S to FY, then the optional fields", "item 2 a beat with no text, a missing or unknown evidence label, an optional field of the wrong type"], "question": "What is the order of checks inside one beat (text, evidence, note)? Which path is named when a beat has several invalid fields?"},
  {"id": "A5", "requirements": ["item 1 the goal branch is goal/storify-plugin-2", "item 5 every run is on the goal branch goal/storify-plugin", "item 5 installed-clients installs made from the goal branch"], "question": "Which branch do the installs and the full SHA in the summary refer to, and are the installed-clients installs redone in this goal or do they stand with the first run?"},
  {"id": "A6", "requirements": ["item 4 STO-002 Status line says the host is merged", "item 3 the merge is the goal's pull request merging into main"], "question": "Is the Status sentence 'the host is merged' to be written on the goal branch before the merge, or only at the merge?"}
 ]}
```
