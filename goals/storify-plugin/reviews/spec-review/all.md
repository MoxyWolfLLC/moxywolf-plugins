# Spec review: PLAN.md all

_2026-12-30T01:31:58+00:00 · claude-sonnet-5-5 with claude-fable-5-2 advisor (1 calls)_

The advisor call returned nothing usable (its output was truncated), so these findings are my own reading of the plan. I found no pair that cannot both be satisfied. The plan has no Complexity paragraphs, so XE-050.3 doesn't apply.

Three requirements can't be decided from the plan's text:

- **Check order inside a beat (item 2).** The plan fixes the order `mode`, `title`, then beats S to FY. It doesn't say whether `text` or `evidence` is checked first within a beat. It also doesn't give the dotted path for a beat with no `text`, a wrong-typed `note`, or a bad entry inside `angles`, `gaps` or `audit`.
- **Tool definition metadata (items 2 and 3).** Item 2 says the tool definition has `name`, `description` and `inputSchema`. It doesn't say whether the definition carries `_meta.ui.resourceUri`, as seo-research's `open_dashboard` does. Item 3 requires `tools/list` to show `open_story_canvas`, and a host would find the page from that metadata.
- **Dashboard MIME type (item 3).** Item 3 says the host serves both resources as `text/html;profile=mcp-app`. It also says only the tool count and the second resource change. The base's MIME type for `ui://seo-research/dashboard` isn't stated.

```json
{"contradictions": [],
 "ambiguities": [
  {"id": "A1", "requirements": ["2. The story canvas module and page (STO-001 criteria 7 to 11)"], "question": "Within one beat, is `text` or `evidence` checked first, and what dotted path is named for a beat with no `text`, a wrong-typed `note`, or a bad entry inside `angles`, `gaps` or `audit`?"},
  {"id": "A2", "requirements": ["2. The story canvas module and page (STO-001 criteria 7 to 11)", "3. The host (STO-002 criteria 1 to 5, the part of 7 before the merge, and 9)"], "question": "Does the `open_story_canvas` definition in `tools` carry `_meta.ui.resourceUri`, as `open_dashboard` does, or only `name`, `description` and `inputSchema`? The host's `tools/list` must list it."},
  {"id": "A3", "requirements": ["3. The host (STO-002 criteria 1 to 5, the part of 7 before the merge, and 9)"], "question": "The host serves both resources as `text/html;profile=mcp-app`, but the plan doesn't say what MIME type the base gives the dashboard. If it differs, does that count as a change beyond 'twelve tools and a second resource'?"}
 ]}
```
