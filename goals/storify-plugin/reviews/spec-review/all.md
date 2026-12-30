# Spec review: PLAN.md all

_2026-12-30T01:49:51+00:00 · claude-sonnet-5-5 with claude-fable-5-2 advisor (1 calls)_

I found no contradictions between requirements. I found two ambiguities. The advisor call returned nothing, so this is my own read.

- **A1, item 2 (stripping and error paths):** The plan removes fields the `inputSchema` doesn't name "at the top level, inside each beat, inside each angle and inside `audit`". It doesn't say what happens to unknown keys directly under `beats`, or under `audit.findings`. It also doesn't say whether a missing `audit.findings.<beat>` is an error. The dotted-path naming covers `beats.S.evidence` but not array items such as an angle with a non-text `title`.
- **A2, items 2 and 3 (tool-definition metadata):** Item 2 gives the `open_story_canvas` definition only `name`, `description` and `inputSchema`. Item 3 says only that `open_dashboard`'s definition carries `_meta.ui.resourceUri`. So it can't be decided whether `open_story_canvas`'s definition in `tools` and `tools/list` carries `_meta.ui.resourceUri`. Item 3 requires only the same name and input schema.

```json
{"contradictions": [],
 "ambiguities": [
  {"id": "A1", "requirements": ["2 (canvas module: structuredContent stripping and validation errors)"], "question": "What happens to unknown keys directly under `beats` and under `audit.findings`, and is a missing `audit.findings.<beat>` an error? What dotted path names an invalid element inside `angles` or `gaps`, for example `angles.0.title`?"},
  {"id": "A2", "requirements": ["2 (tools array shape of open_story_canvas)", "3 (host lists tools; open_dashboard carries _meta.ui.resourceUri)"], "question": "Does the open_story_canvas definition in `tools` and in `tools/list` carry `_meta.ui.resourceUri` equal to `ui://storify/canvas.html`, as open_dashboard's does? Item 2 lists only name, description and inputSchema for the definition."}
 ]}
```
