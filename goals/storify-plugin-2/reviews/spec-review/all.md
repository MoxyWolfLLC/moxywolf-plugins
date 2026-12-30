# Spec review: PLAN.md all

_2026-12-30T08:21:52+00:00 · claude-sonnet-5-5 with claude-fable-5-2 advisor (1 calls)_

The advisor call returned nothing usable: its output was cut off. These findings are my own reading of the plan.

Pairs that are ambiguous or conflict:

- A1: STO-001 item 1, the `Chris Hewitt` / `independent` test on `SKILL.md` and `references/sources.md` ↔ item 1, no edits under `skills/` or `references/`.
- A2: Item 5, "records … stand and are not made again" ↔ item 5, the bullets that write the full record, the summary and `installed-clients-0.2.0.md`.
- A3: Item 5, "goal branch `goal/storify-plugin`" ↔ item 1, "goal branch is `goal/storify-plugin-2`".
- A4: Item 2, `audit` and `hold_reason` shapes ↔ item 2, the validation order and the error naming.
- A5: Item 2, the error-state rule ↔ item 2, the page's fallback text.

I found no pair that can't both be satisfied, so the contradictions list is empty.

```json
{"contradictions": [],
 "ambiguities": [
  {"id": "A1", "requirements": ["Item 1: test_storify_plugin checks (SKILL.md and references/sources.md each hold Chris Hewitt and a word starting with independent)", "Item 1: this goal changes no file under plugins/storify/skills/ or plugins/storify/references/"], "question": "The plan says the carried commands/storify.md and SKILL.md already name open_story_canvas and state the seven things. It never says the carried SKILL.md and references/sources.md hold 'Chris Hewitt' and a word starting with 'independent'. If they don't, the new test fails and the files can't be edited. Must the carried files already hold them, or may those two files be edited for this?"},
  {"id": "A2", "requirements": ["Item 5: the runs and the records of the first run stand and are not made again; the private full record is not edited", "Item 5: the builder writes the full record, the docs/evidence/storify/acceptance-0.2.0.md summary and installed-clients-0.2.0.md"], "question": "Which parts of item 5 does this goal build, and which are carried? Is installed-clients-0.2.0.md a carried record that stands, or must installs be redone from the new goal branch?"},
  {"id": "A3", "requirements": ["Item 5: every run is on the goal branch goal/storify-plugin; installs are made from the goal branch", "Item 1: the goal branch is goal/storify-plugin-2"], "question": "Does 'the goal branch' in item 5's installs and Codex run mean goal/storify-plugin or goal/storify-plugin-2?"},
  {"id": "A4", "requirements": ["Item 2: audit is an object with excerpt and findings; status hold with hold_reason"], "question": "Are audit.excerpt, every audit.findings key (S, T, O, R, I, FY) and hold_reason (when status is hold) required? Without this the first invalid field named in the error can't be decided."},
  {"id": "A5", "requirements": ["Item 2: error state is shown when isError is true, with the first text item of content when there is no error text"], "question": "What does the page show when isError is true, there is no error field, and content has no text item?"}
 ]}
```
