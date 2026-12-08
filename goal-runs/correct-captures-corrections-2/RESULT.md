# Goal run: correct-captures-corrections-2

- Outcome: running
- Approved in PR #485 by review 6233234091 at 699e11bfcbae, tree d04db30348a2
- Goal tests drafted by gpt, read by gemini
- Builder: claude/claude-fable-5-1
- Goal branch: goal/correct-captures-corrections-2 from a99480855d7c
- Spend: $0 across {}; 0 counted calls

## Items

1. Carry the first goal's work (the branch `goal/correct-captures-corrections`, whose three item commits are, oldest first, 0908fb97a48496de04d9ace4a5f44bce1880def1, ea3eefaadc4c2992dffb44f9ac5e36e1888c3d5d and 0a13be4f547b6fe9b5982fa446c8044897d39ae5; the finalize commit 10863ab4 after them is not carried) - merged
2. The prompt hook logs Dorian's corrections (as carried by item 1, with one fix) (existing script `plugins/gstack-execution/scripts/pstack_hooks.py`, run as `python3 pstack_hooks.py prompt` with the hook JSON on stdin: `prompt` holds the text, `session_id` the session, `cwd` the folder) - merged
3. Proposing and applying are code (the script carried by item 1, with the first goal's review findings fixed; new script `plugins/gstack-execution/scripts/corrections.py`, Python 3 standard library only, run as `python3 corrections.py <subcommand> ...`) - merged
4. Wiring (the files carried by item 1, with one fix; `plugins/gstack-execution/commands/correct.md`, `plugins/gstack-execution/skills/gstack-execution/SKILL.md`, `plugins/gstack-execution/README.md`, `plugins/gstack-execution/.claude-plugin/plugin.json` and `.claude-plugin/marketplace.json`; the Allowed paths are GOAL.md's list) - merged

## Goal tests at the last merged head

- `tests/test_correct_captures.py::Hook.test_dorians_corrections_are_logged` (outcome): passed
- `tests/test_correct_captures.py::Hook.test_plain_prompts_are_not_logged` (invariant): passed
- `tests/test_correct_captures.py::Propose.test_new_rule_is_promoted` (outcome): passed
- `tests/test_correct_captures.py::Propose.test_repeated_rule_is_a_build` (outcome): passed
- `tests/test_correct_captures.py::Propose.test_nothing_to_propose_prints_nothing` (invariant): passed
- `tests/test_correct_captures.py::Apply.test_promote_writes_feedback_index_and_row` (outcome): passed
- `tests/test_correct_captures.py::Apply.test_build_sets_planned_and_keeps_check` (outcome): passed
- `tests/test_correct_captures.py::Apply.test_never_overwrites_a_feedback_file_or_writes_an_em_dash` (invariant): passed
- `tests/test_correct_captures.py::Propose.test_two_items_with_one_new_rule_are_two_promotes` (outcome): passed
- `tests/test_correct_captures.py::Apply.test_crlf_lines_stay_byte_for_byte` (outcome): passed
- `tests/test_correct_captures.py::Hook.test_correct_prefix_prints_nothing` (outcome): passed

## Brief checks

- item 1: 10 entries
  - B1 ambiguous: “the eight tests the first goal passed still pass; the three new tests may fail until item 2”: settled, the eight are the test names in the GOAL.md Goal tests list up to Apply.test_never_overwrites; the three new ones follow them; run the file and read the names
  - B2 ambiguous: “onto this goal's branch, in that order”: settled, cherry-pick onto item/ccc2-1 and push HEAD to the goal branch; the picks keep their author, the committer is the bot via git -c
  - B3 ambiguous: “carrying the README's XE-060 entry”: settled, the XE-060 entry sits above the newest entry from main, wording kept; it is renumbered only in item 4
  - B4 ambiguous: “otherwise take the simplest reading that keeps the item's outcome and pin it in a test”: settled, the builder chooses, pins it in a test, and names the choice in its final report
  - B5 unknown_tool: “Settled by the council (line 82cd4070f580)”: settled, the council line is a recorded decision; its rule is the one sentence given; nothing more
  - B6 ambiguous: “the rewriting applies wherever a field from an item or a proposal is printed or written; a field copied from a table cell is printed as the cell holds it”: settled, control-character rewriting applies to item and proposal fields only; a field copied from a table cell is printed as the cell holds it; a table cell is a cell of docs/corrections.md
  - B7 ambiguous: “the `<rule>` printed on a `build` line is the item's rule, trimmed”: settled, a build line is a propose output line, item 3 concern, not item 1; trimmed means surrounding whitespace removed
  - B8 ambiguous: “the `Projects` clone is fetched before branching and a dirty clone or an existing branch stops that step with a report”: settled, item 4 concern, not item 1: the GitHub/Projects clone on the Mac; the report goes to the lead
  - B9 ambiguous: “`~/gstack-scratch/correct-<date>/`”: settled, YYYY-MM-DD, local Pacific date; item 4 concern
  - B10 ambiguous: “`test_pstack_hooks.py Prompt`”: settled, Prompt is the unittest class name passed as the script argument
- item 2: 6 entries
  - B1 ambiguous: “The prompt hook logs Dorian's corrections (as carried by item 1, with one fix)”: settled, the one fix is the resume-check line: a logged prompt returns None before RESUME_GOAL; the rest is in the checkout from item 1
  - B2 ambiguous: “the carried files as they are after item 1”: settled, the worktree from origin/goal/correct-captures-corrections-2 holds item 1 work; no cherry-pick in item 2
  - B3 ambiguous: “it starts with `/correct` followed by the end of the text or a whitespace character”: settled, case-insensitive, as the carried MARKER regex has it; whitespace per Python re default, which is Unicode
  - B4 ambiguous: “the word `again` followed by a literal `?` as the last non-whitespace characters of the text (no `\b` after the `?`)”: settled, the question mark immediately after again, only whitespace after it; as the carried regex has it
  - B5 ambiguous: “`i`, then optionally `'ve` or ` have` (apostrophe straight, curly or absent), then optionally ` already`, then ` approved`”: settled, as the carried regex has it: i, optional ve with straight, curly or no apostrophe, or have; then optional already; then approved
  - B6 ambiguous: “otherwise take the simplest reading that keeps the item's outcome and pin it in a test”: settled, the rule stands on its own; the builder chooses and pins the reading in a test
- item 3: 5 entries
  - B1 ambiguous: “the script carried by item 1, with the first goal's review findings fixed”: settled, the findings are the eleven criteria in this item and item 2 and 4: CRLF kept, first duplicate row, exact at, dash-only separator, verbatim source, paths as given, one promote per item, cleaning only at print time, unescape in equality, a four-cell test row
  - B2 ambiguous: “the U+2014 and control-character rewriting happens only when a field is printed or written”: settled, the rewriting applies to every printed and written field, index-derived add fields included; the control-character rule applies the same way
  - B3 ambiguous: “`promote | <rule> | <slug> | <quote> (<at>)` is printed for each item whose rule equals no row's `rule` cell”: settled, every printed rule is trimmed of surrounding whitespace: the item rule on promote and build, the index title on add
  - B4 ambiguous: “the number 1-based from the top of the file”: settled, a line is text split on LF only, with a CR before the LF kept as part of the terminator; never splitlines
  - B5 ambiguous: “the frontmatter is the lines between the file's first `---` line and the next `---` line”: settled, a dash line equals three hyphens after stripping a trailing CR and whitespace; the first must be the first line of the file
- item 4: 4 entries
  - B1 ambiguous: “the files carried by item 1, with one fix;”: settled, the one fix is the status.txt file in correct.md step 3 and 4; the version and README and DESIGN.md lines are the other bullets of this item
  - B2 ambiguous: “open the pull request with `agent_token.py api POST repos/MoxyWolfLLC/Projects/pulls`”: settled, the doc writes the call with --repo and --data - and says title, head, base and body as JSON on stdin, as the carried doc already does in step 5
  - B3 ambiguous: “`<GitHub>/Projects` is the local clone of `MoxyWolfLLC/Projects` under the GitHub shared drive”: settled, the session resolves GitHub with drive_roots.py at session start, as the project instructions say; the doc keeps the placeholder
  - B4 ambiguous: “the run ids (the `id` field of the JSON line it prints last) are reported by the lead; the builder names them in its final report only.”: settled, the lead reports them; the builder names them in its final report and may put them in the commit message

## Digests and escalations

1. 2026-12-08T02:27:17+00:00 digest
   Item 1 merged
   Close calls: none
   Least sure of: the carry resolved three version conflicts by keeping main; the carried README entry still says 0.135.0 until item 4 renumbers it
   Against the brief: 1 of 4 items merged; 8 of 11 goal tests passing (tests/test_correct_captures.py::Apply.test_crlf_lines_stay_byte_for_byte, tests/test_correct_captures.py::Hook.test_correct_prefix_prints_nothing, tests/test_correct_captures.py::Propose.test_two_items_with_one_new_rule_are_two_promotes still failing); spend $0, 0 counted calls
2. 2026-12-08T02:29:26+00:00 digest
   Item 2 merged
   Close calls: none
   Least sure of: nothing: one line, pinned by a test
   Against the brief: 2 of 4 items merged; 9 of 11 goal tests passing (tests/test_correct_captures.py::Apply.test_crlf_lines_stay_byte_for_byte, tests/test_correct_captures.py::Propose.test_two_items_with_one_new_rule_are_two_promotes still failing); spend $0, 0 counted calls
3. 2026-12-08T02:31:52+00:00 digest
   Item 3 merged
   Close calls: none
   Least sure of: lines_of splits on LF only, so a lone CR in a file is part of a line; the reviewer may want that said in the docstring
   Against the brief: 3 of 4 items merged; 11 of 11 goal tests passing; spend $0, 0 counted calls
4. 2026-12-08T02:32:52+00:00 digest
   Item 4 merged
   Close calls: none
   Least sure of: the top-level marketplace version stays at main until finalize bumps it, so version_bump reports the top-level line as FAIL on the goal branch until then, by design (GO-004.1)
   Against the brief: 4 of 4 items merged; 11 of 11 goal tests passing; spend $0, 0 counted calls

## Delivery

- final (PR #None into main)
  - merge: not merged
  - release record: not recorded
