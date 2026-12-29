# Spec review: PLAN.md all

_2026-12-29T22:31:10+00:00 · claude-sonnet-5-5 with claude-fable-5-2 advisor (1 calls)_

I found no pair of requirements that cannot both be satisfied, so the contradictions list is empty. The advisor's reply was cut off and returned nothing, so these three ambiguities come from my own read. No item has a Complexity paragraph, and the plan has no map block.

- A1: item 2's colour-token line is ambiguous. It lists nine tokens the dashboard declares, none of them `--ink`, yet it requires `--ink` as the text on sand and bars any other colour token. Whether the dashboard declares `--ink`, and so whether the page may declare it, can't be decided from the text.
- A2: item 2 and item 3 differ on an unknown tool name. Item 2 has `call` return `isError: true` naming the tool. Item 3 has the host fail "as seo-research's `callTool` fails today", which the plan doesn't describe. The plan doesn't say which behaviour a caller of `mcpResponse` sees.
- A3: item 2 makes `audit` optional, but the page in audit mode must show the source excerpt. The plan doesn't say what the page shows when `mode` is `audit` and `audit` is absent.

```json
{"contradictions": [],
 "ambiguities": [
  {"id": "A1", "requirements": ["2 (colour token line)"], "question": "The dashboard's listed tokens omit `--ink`, but the page must use `--ink` and may declare no other colour token. Does the dashboard declare `--ink`, and may the page declare it?"},
  {"id": "A2", "requirements": ["2 (validation line, unknown tool)", "3 (loadApps call, unknown name)"], "question": "For an unknown tool name through `mcpResponse`, is the result the `isError` object that names the tool (item 2) or whatever seo-research's `callTool` does today (item 3)?"},
  {"id": "A3", "requirements": ["2 (call arguments)", "2 (page audit state)"], "question": "`audit` is optional in the tool's arguments, but the audit page must show the source excerpt. What does the page show when `mode` is `audit` and `audit` is absent: an error, an empty excerpt, or the canvas?"}
 ]}
```
