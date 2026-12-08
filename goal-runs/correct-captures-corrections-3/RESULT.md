# Goal run: correct-captures-corrections-3

- Outcome: running
- Approved in PR #489 by review 6233678455 at f35d817f1df7, tree 307ab8234616
- Goal tests drafted by gpt, read by gemini
- Builder: claude/claude-fable-5-1
- Goal branch: goal/correct-captures-corrections-3 from 753dc1a4bf73
- Spend: $0 across {}; 0 counted calls

## Items

1. Carry the second goal's work (the branch `goal/correct-captures-corrections-2`, whose six item commits are, oldest first, 6719b7b, 556737d, 2072f14 (the first goal's three, carried), 90c0b96b59270dfb5d2c23b18f5e50d839c6d3ad, fb64ea9cf3f9fb6d3bc40a1c5f30e0e2843dafb8 and bc8091f885e7f9361a45558b8ff2242284be1a85; the finalize commit 0cc339de after them is not carried) - merged
2. The prompt hook logs Dorian's corrections (as carried by item 1; no change in this goal) (existing script `plugins/gstack-execution/scripts/pstack_hooks.py`, run as `python3 pstack_hooks.py prompt` with the hook JSON on stdin: `prompt` holds the text, `session_id` the session, `cwd` the folder) - merged
3. Proposing and applying are code (the script carried by item 1, with the second goal's holdout misses fixed; new script `plugins/gstack-execution/scripts/corrections.py`, Python 3 standard library only, run as `python3 corrections.py <subcommand> ...`) - merged
4. Wiring (the files carried by item 1; `plugins/gstack-execution/commands/correct.md`, `plugins/gstack-execution/skills/gstack-execution/SKILL.md`, `plugins/gstack-execution/README.md`, `plugins/gstack-execution/.claude-plugin/plugin.json` and `.claude-plugin/marketplace.json`; the Allowed paths are GOAL.md's list) - merged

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
- `tests/test_correct_captures.py::Apply.test_unterminated_last_line_gets_lf_appends` (outcome): passed
- `tests/test_correct_captures.py::Propose.test_add_source_line_is_verbatim_with_tabs` (outcome): passed
- `tests/test_correct_captures.py::Apply.test_em_dash_rule_round_trips_to_a_build` (outcome): passed
- `tests/test_correct_captures.py::Apply.test_quote_spaces_survive_the_round_trip` (outcome): passed

## Brief checks

- item 1: 10 entries
  - B1 ambiguous: “python3 -m unittest goals/correct-captures-corrections-2/tests/test_correct_captures.py”: settled, run the goal-3 test file, goals/correct-captures-corrections-3/tests/test_correct_captures.py; no goal-2 copy
  - B2 ambiguous: “(all eleven)”: settled, all fifteen run; the first eleven named in GOAL.md must pass, the four new ones may fail until item 3
  - B3 ambiguous: “the run ids (the `id` field of the JSON line it prints last) are reported by the lead; the builder names them in its final report only”: settled, the lead reports run ids; item 1 is a carry, so one ledger run of the goal tests at its head is enough, no red run
  - B4 ambiguous: “Item 4 specifics:”: settled, only the item 1 steps now; the item 3 and 4 specifics are context; N is 1
  - B5 ambiguous: “a field copied from a table cell is printed as the cell holds it”: settled, table-cell fields are exempt; the rewriting applies to fields from an item or a proposal line only
  - B6 ambiguous: “the `<rule>` printed on a `build` line is the item's rule, trimmed”: settled, item 3 concern: a build line is a propose output line; the items file is JSON as PLAN.md item 3 says
  - B7 ambiguous: “with one pair of surrounding quotes removed”: settled, either character, the same at both ends; a differing pair is not removed
  - B8 ambiguous: “the `Projects` clone is fetched before branching”: settled, item 4 concern; the clone is GitHub/Projects on the Mac; the slug is the first promote line slug, else the date
  - B9 ambiguous: “opened from `origin/main` by `goal_run.py start`”: settled, the lead ran goal_run.py start; the branch exists on origin; the builder never runs start
  - B10 ambiguous: “the plan's bullets now carry the answers”: settled, the plan is goals/correct-captures-corrections-3/PLAN.md in the checkout; its item bullets are the answers
- item 2: 4 entries
  - B1 ambiguous: “`CORRECTION`'s base phrases are the ones the carried script holds”: settled, identical: the base phrases are the ones origin/main holds, which the carried script keeps; the carried script wins where they differ
  - B2 ambiguous: “the run ids (the `id` field of the JSON line it prints last) are reported by the lead; the builder names them in its final report only”: settled, the lead reports them; the builder names them in its final report
  - B3 ambiguous: “edit only the files this item names”: settled, item 2 edits pstack_hooks.py and test_pstack_hooks.py only, and only if a criterion fails after the carry; nothing else
  - B4 ambiguous: “a red run (the tests failing before the code change) and a green run both go through it”: settled, check_ledger.py prints the JSON line with its id for a failing run too and exits with the run code; the builder names the id only
- item 3: 6 entries
  - B1 ambiguous: “the script carried by item 1, with the second goal's holdout misses fixed”: settled, the misses are the criteria of this item that the carried code fails: LF appends after an unterminated last line, verbatim source lines, bytes in and out for feedback files, U+2014 on both sides of rule equality, fields between separators kept unstripped; run the fifteen goal tests and fix what fails
  - B2 ambiguous: “a file that does not end in a newline gets one before a line is appended, and every appended line ends in one newline”: settled, a CRLF table whose last line ends in CRLF gets CRLF appends; a table whose last line has no terminator gets a LF before the first append and LF after each appended line, whatever earlier lines end in
  - B3 ambiguous: “`apply` prints each path it wrote, once each, in the order first written”: settled, proposals are processed in file order; within one promote the order is feedback file, INDEX.md, table; paths are printed once each in the order first written
  - B4 ambiguous: “the run ids (the `id` field of the JSON line it prints last) are reported by the lead; the builder names them in its final report only”: settled, the lead reports them; the builder names the ids it saw in its final report
  - B5 ambiguous: “a JSON list of objects with `rule` and `quote`”: settled, a file that is not a list is cannot read; an element that is not an object or whose rule, quote or at is not a string is bad item index; the first bad element is reported
  - B6 ambiguous: “`add` appends the row `| <rule> | <source> | <prose home> |  | prose-only |` to the table”: settled, add appends anyway; only promote has the exists refusal, as the plan says
- item 4: 4 entries
  - B1 ambiguous: “`<slug>` is the first `promote` line's slug, else the local date `YYYY-MM-DD`”: settled, the first promote line slug; when there is no promote line, the local date YYYY-MM-DD
  - B2 ambiguous: “push with `agent_token.py exec --repo MoxyWolfLLC/Projects -- git push`”: settled, the doc writes git push -u origin correct/<slug>
  - B3 ambiguous: “open the pull request with `agent_token.py api POST repos/MoxyWolfLLC/Projects/pulls`”: settled, title, body, head correct/<slug>, base main, chosen by the agent, as JSON on stdin; the path has no leading slash
  - B4 ambiguous: “the `status` proposal is still written by the agent as the step says today, into its own file `status.txt`”: settled, the formats are the ones correct.md step 3 already states for status lines and the ones corrections.py prints; the doc keeps them

## Digests and escalations

1. 2026-12-08T03:15:44+00:00 digest
   Item 1 merged
   Close calls: none
   Least sure of: the carry applied clean; the carried version 0.137.0 is already one minor above main, so item 4 may have nothing to move
   Against the brief: 1 of 4 items merged; 11 of 15 goal tests passing (tests/test_correct_captures.py::Apply.test_em_dash_rule_round_trips_to_a_build, tests/test_correct_captures.py::Apply.test_quote_spaces_survive_the_round_trip, tests/test_correct_captures.py::Apply.test_unterminated_last_line_gets_lf_appends, tests/test_correct_captures.py::Propose.test_add_source_line_is_verbatim_with_tabs still failing); spend $0, 0 counted calls
2. 2026-12-08T03:16:23+00:00 digest
   Item 2 merged
   Close calls: none
   Least sure of: no code change: the carried hook meets item 2; only the test docstring moved
   Against the brief: 2 of 4 items merged; 11 of 15 goal tests passing (tests/test_correct_captures.py::Apply.test_em_dash_rule_round_trips_to_a_build, tests/test_correct_captures.py::Apply.test_quote_spaces_survive_the_round_trip, tests/test_correct_captures.py::Apply.test_unterminated_last_line_gets_lf_appends, tests/test_correct_captures.py::Propose.test_add_source_line_is_verbatim_with_tabs still failing); spend $0, 0 counted calls
3. 2026-12-08T03:18:18+00:00 digest
   Item 3 merged
   Close calls: none
   Least sure of: esc() leaves an already-escaped pipe alone, so a source line that legitimately holds a backslash before a pipe is printed as it is; the holdout may read that either way
   Against the brief: 3 of 4 items merged; 15 of 15 goal tests passing; spend $0, 0 counted calls
4. 2026-12-08T03:19:00+00:00 digest
   Item 4 merged
   Close calls: none
   Least sure of: the top-level marketplace version waits for finalize (GO-004.1)
   Against the brief: 4 of 4 items merged; 15 of 15 goal tests passing; spend $0, 0 counted calls

## Delivery

- final (PR #None into main)
  - merge: not merged
  - release record: not recorded
