# Goal run: storify-plugin

- Outcome: running
- Approved in PR #580 by review 6554595370 at e1b2f82d2a7e, tree c2ef66a6f0b3
- Goal tests drafted by gpt, read by gemini
- Builder: claude/claude-fable-5-2
- Goal branch: goal/storify-plugin from fc201043eddc
- Spend: $0 across {}; 0 counted calls

## Items

1. The plugin folder, from the candidate, to this repository's conventions (STO-001 criteria 1 to 6 and 15) - merged
2. The story canvas module and page (STO-001 criteria 7 to 11) - merged
3. The host (STO-002 criteria 1 to 5, the part of 7 before the merge, and 9) - merged
4. The marketplace entry and the READMEs (STO-001 criterion 14, STO-002 criterion 8 at the merge) - merged
5. The acceptance records (STO-001 criteria 12 and 13) - merged

## Goal tests at the last merged head

- `tests/test_storify_plugin.py::Storify.test_ten_contract_checks_pass` (outcome): passed
- `tests/test_storify_plugin.py::Storify.test_canvas_tool_returns_the_canvas` (outcome): passed
- `tests/test_storify_plugin.py::Storify.test_canvas_tool_refuses_quick_mode` (outcome): passed
- `tests/test_storify_plugin.py::Storify.test_host_lists_both_apps` (outcome): passed
- `tests/test_storify_plugin.py::Storify.test_seo_server_still_lists_its_dashboard` (invariant): passed

## Brief checks

- item 1: 2 entries
  - B1 ambiguous: “no file in the plugin states a 4D version number”: settled, The brief now says a 4D version number is a version string of the 4D Blog Engine plugin such as 0.24.0, and that a carried sentence holding one is reworded to name 4D with no version.
  - B2 ambiguous: “a table with exactly three rows: the `storify` command at `generate`, the `storify` skill at `generate`, the `open_story_canvas` tool at `read-only`”: settled, The brief now says three data rows under the header row and separator, as in plugins/seo-research/GOVERNANCE.md.
- item 2: 7 entries
  - B1 ambiguous: “returns `isError: true`, `content` holding one text item that names the field by its dotted path (`mode`, `title`, `beats.T`, `beats.S.evidence`, `status`, `audit`, `draft`)”: settled, The brief now gives the dotted paths inside angles, gaps and audit, and the field's own name when a container has the wrong type.
  - B2 ambiguous: “the fields are checked in the order `mode`, `title`, the beats from `S` to `FY`, then the optional fields in the order the bullet above lists them, and the first invalid field is the one named”: settled, The brief now gives the full order of checks, inside a beat, an angle and audit, and where draft-in-audit and a missing audit are named.
  - B3 ambiguous: “a beat with no `text`”: settled, The brief now says an empty or white-space-only title or beat text counts as missing.
  - B4 ambiguous: “each angle the page shows has a button”: settled, The brief now says angles show in the canvas, draft and hold states and never in audit.
  - B5 ambiguous: “its `structuredContent` holds `error`”: settled, The brief now says the error state needs error text with a non-white-space character, or isError true.
  - B6 ambiguous: “building, after a `ui/notifications/tool-input` message and before a result”: settled, The brief now says a tool-input message after a result puts the page back in building.
  - B7 ambiguous: “with at least one test method for each line above this one”: settled, The brief now says a run of fragments is one sentence, the test has a method for each checkable claim, and the screenshot lines are not tested by it.
- item 3: 4 entries
  - B1 ambiguous: “for a name no app owns, returns `isError: true` with one text item that names the tool”: settled, The brief now says an unknown tool gets the base wording, unknown tool <name>.
  - B2 ambiguous: “two tools with one name, or two resources with one URI, make `loadApps()` throw an error whose message holds the `name` of both apps”: settled, The brief now says loadApps takes an optional list, so a test passes two conflicting apps.
  - B3 ambiguous: “a `path` from the repository root”: settled, The brief now says each path resolves against the repository root found from apps.mjs own location, and that mcpResponse is async and awaits one cached loadApps.
  - B4 ambiguous: “has at least one test method for each line above that describes what `apps.mjs`, `loadApps()`, the listed modules, `mcpResponse`, `tokenOk` and the handler do”: settled, The brief now lists the behaviours test_host.py has a method for, including the handler called with stand-in req and res objects.
- item 4: clear
- item 5: 5 entries
  - B1 ambiguous: “pushed as the `moxywolf-agent` app the way this repository's `AGENTS.md` gives for a push”: settled, The brief now says the builder only commits the full record in the fresh Projects clone and the coordinator pushes it as the agent app.
  - B2 ambiguous: “for Cowork, with a `.plugin` zip built from the goal branch's `plugins/storify/` and uploaded through the Claude desktop app on the Mac, as the repository `README.md` describes, and removed again after the invocation, the same four facts”: settled, The brief now says the pending Cowork row is replaced by the coordinator with real facts or not exercised and a reason before the item is pushed.
  - B3 ambiguous: “a mode is chosen with the command's `--mode quick|workshop|audit` argument”: settled, The brief now says the other seven scenarios use no mode argument, with a format argument where the scenario fits one.
  - B4 ambiguous: “the project workspace, with the en dash in the folder name as written”: settled, The brief now says facts are read from the Drive folders drive_roots.py prints and the fresh clone is only where the full record is written.
  - B5 ambiguous: “this summary holds no input or output text and no organization's or product's name other than STORIFY, the 4D Blog Engine in its one statement that no 4D command ran, and the names of the client and the model each run used”: settled, The brief now says the no-names rule applies to the acceptance summary only.

## Digests and escalations

1. 2026-12-30T03:40:56+00:00 digest
   Item 1 merged
   Close calls: none
   Least sure of: The README keeps the candidate wording that calls the plugin a candidate and not yet in the marketplace, which is true at this commit and becomes false when item 4 adds the entry; item 4 rewords it. The statement tests match keywords at file level, as the council settled, so they are weak.
   Against the brief: 1 of 5 items merged; 2 of 5 goal tests passing (tests/test_storify_plugin.py::Storify.test_canvas_tool_refuses_quick_mode, tests/test_storify_plugin.py::Storify.test_canvas_tool_returns_the_canvas, tests/test_storify_plugin.py::Storify.test_host_lists_both_apps still failing); spend $0, 0 counted calls
2. 2026-12-30T04:06:46+00:00 digest
   Item 2 merged
   Close calls: none
   Least sure of: The tool definition carries _meta.ui.resourceUri beside name, description and inputSchema, because an MCP Apps host needs it to open the page; and the angle hand-off wraps the angle as chosen_angle in structuredContent. The screenshots were captured with the Playwright already on the Mac, not through gstack-browse.
   Against the brief: 2 of 5 items merged; 4 of 5 goal tests passing (tests/test_storify_plugin.py::Storify.test_host_lists_both_apps still failing); spend $0, 0 counted calls
3. 2026-12-30T04:36:00+00:00 digest
   Item 3 merged
   Close calls: none
   Least sure of: Whether the deployed function will carry the two pages: the includeFiles glob reaches outside the host folder with ../ and the host cannot be previewed before the switch, so check_host_deployed.py after the switch is the proof. Also plugins/seo-research/tests/check_deployed.py asserts server version 0.3.1 and exactly ten tools, so it cannot pass unedited against the host at the switch.
   Against the brief: 3 of 5 items merged; 5 of 5 goal tests passing; spend $0, 0 counted calls
4. 2026-12-30T04:53:19+00:00 digest
   Item 4 merged
   Close calls: none
   Least sure of: The root README count of MoxyWolf-owned plugin folders went from 56 to 57 as well as the three 57-to-58 counts, since criterion 14 says the plugin counts include the new plugin. One sentence in the storify README about reviewing before adding to the marketplace is now stale and was left as the plan allows no other change.
   Against the brief: 4 of 5 items merged; 5 of 5 goal tests passing; spend $0, 0 counted calls
5. 2026-12-30T05:27:21+00:00 digest
   Item 5 merged
   Close calls: none
   Least sure of: Cowork was not exercised: the zip is built but was not uploaded through the desktop app, which hosted the build session. The Claude Code install was shown in a separate configuration folder that was not signed in, so the invocation fact comes from session-loaded runs. The homepage hero pass is lenient: the limit is offered beside the hero, not inside it. One scenario, the investor pitch, is a gap.
   Against the brief: 5 of 5 items merged; 5 of 5 goal tests passing; spend $0, 0 counted calls

## Delivery

- final (PR #None into main)
  - merge: not merged
  - release record: not recorded

## Spend by item

```json
{
 "spend_by_item": {
  "items": {
   "1": {
    "cost": "0",
    "calls": 0
   },
   "2": {
    "cost": "0",
    "calls": 0
   },
   "3": {
    "cost": "0",
    "calls": 0
   },
   "4": {
    "cost": "0",
    "calls": 0
   },
   "5": {
    "cost": "0",
    "calls": 0
   }
  },
  "after_last_item": {
   "cost": "0",
   "calls": 0
  },
  "unattributed_items": []
 }
}
```
