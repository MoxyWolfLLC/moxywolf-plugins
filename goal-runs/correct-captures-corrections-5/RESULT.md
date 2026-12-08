# Goal run: correct-captures-corrections-5

- Outcome: running
- Approved in PR #493 by review 6234283047 at a8888943d2b5, tree 9e57308aa8cf
- Goal tests drafted by gpt, read by gemini
- Builder: claude/claude-fable-5-1
- Goal branch: goal/correct-captures-corrections-5 from f4a64440850f
- Spend: $0 across {}; 0 counted calls

## Items

1. Carry the fourth goal's work (the branch `goal/correct-captures-corrections-4`, whose twelve item commits are, oldest first, e902cd4, 16742db, d7f3195, 0f2c8f7, 4ad712c, 0bf93a8, 9787254, cd3ea92, 2585c1e (the third goal's nine, carried), cc884bb, a9e38863a15dfb9364fa13b85e29f13f396022bd and 2842e431fa4deed1aa798d9472bfa9f1ce6da140; the finalize commit b65991ee after them is not carried) - merged
2. The prompt hook logs Dorian's corrections (as carried by item 1; no change in this goal) (existing script `plugins/gstack-execution/scripts/pstack_hooks.py`, run as `python3 pstack_hooks.py prompt` with the hook JSON on stdin: `prompt` holds the text, `session_id` the session, `cwd` the folder) - merged
3. Proposing and applying are code (the script carried by item 1, with the fourth goal's review findings fixed; new script `plugins/gstack-execution/scripts/corrections.py`, Python 3 standard library only, run as `python3 corrections.py <subcommand> ...`) - merged
4. Wiring (the files carried by item 1, with the fourth goal's review findings on the command doc fixed; `plugins/gstack-execution/commands/correct.md`, `plugins/gstack-execution/skills/gstack-execution/SKILL.md`, `plugins/gstack-execution/README.md`, `plugins/gstack-execution/.claude-plugin/plugin.json` and `.claude-plugin/marketplace.json`; the Allowed paths are GOAL.md's list) - merged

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
- `tests/test_correct_captures.py::Apply.test_each_control_character_becomes_one_space` (outcome): passed
- `tests/test_correct_captures.py::Apply.test_content_cr_before_the_terminator_survives` (outcome): passed
- `tests/test_correct_captures.py::Apply.test_backslash_pipe_in_a_quote_round_trips` (outcome): passed

## Brief checks

- item 1: 7 entries
  - B1 ambiguous: “the eleven goal tests, which run the candidate as a subprocess and must pass”: settled, eighteen tests in the goal-5 file; the first sixteen must pass, the two after may fail until item 3
  - B2 ambiguous: “a field copied from a table cell is printed as the cell holds it”: settled, table-cell fields are exempt; the rewriting applies to item and proposal fields only
  - B3 ambiguous: “which item 4 keeps or moves”: settled, leave 0.137.0; a conflict is not expected; if one happens keep main lines and item 4 sets one minor above main
  - B4 ambiguous: “are reported by the lead; the builder names them in its final report only”: settled, the lead reports them; the builder names them in its final report and may put them in the commit message
  - B5 ambiguous: “a scratch folder the agent chooses (`~/gstack-scratch/correct-<date>/`)”: settled, fixed path, local date YYYY-MM-DD, item 4 concern
  - B6 ambiguous: “`<slug>` falls back to the date `YYYY-MM-DD` when there is no proposal”: settled, the first promote line slug, item 4 concern
  - B7 ambiguous: “the `Projects` clone is fetched before branching”: settled, item 4 concern: GitHub/Projects on the Mac, remote origin, branch correct/<slug> from origin/main
- item 2: 5 entries
  - B1 ambiguous: “The prompt hook logs Dorian's corrections (as carried by item 1; no change in this goal)”: settled, the carried script already holds all of that; item 2 changes nothing unless a criterion fails on it
  - B2 ambiguous: “`CORRECTION`'s base phrases are the ones the carried script holds”: settled, the carried script keeps the base phrases origin/main holds; the carried script is the source
  - B3 ambiguous: “the run ids (the `id` field of the JSON line it prints last) are reported by the lead; the builder names them in its final report only”: settled, the lead reports them; the builder names them in its final report
  - B4 ambiguous: “the same prompt sent twice with the same `session_id` writes one line; the same prompt with another `session_id` writes a second line”: settled, any prompt the hook logs; the carried tests use the GOAL.md prompts
  - B5 ambiguous: “The `<GitHub>` placeholder stays literal in the command doc, as the other commands write it; `drive_roots.py` is not run.”: settled, not item 2 concern; the placeholder is in commands/correct.md, item 4
- item 3: 7 entries
  - B1 ambiguous: “the script carried by item 1, with the fourth goal's review findings fixed”: settled, the three findings this item names: only the terminator stripped, lossless backslash and pipe escaping, and the carried fixes stay; run the eighteen goal tests and fix what fails
  - B2 ambiguous: “an appended line ends with the file's own terminator when its last line has one (CRLF when the last line ends in CRLF, else LF)”: settled, the file own terminator when the last line has one, CRLF for CRLF; LF when the last line has none; one newline means one terminator of that kind
  - B3 ambiguous: “a file that does not end in a newline gets one before a line is appended, and every appended line ends in one newline”: settled, LF only when the last line has no terminator; otherwise the file own terminator; the bullets agree read together
  - B4 ambiguous: “a JSON list of objects with `rule` and `quote`”: settled, a file that is not a list is cannot read; an element that is not an object is bad item index
  - B5 ambiguous: “`add | <rule> | <source> | <prose home>` is printed for each index rule whose title equals no row's `rule` cell”: settled, the index title trimmed, then escaped like other printed fields (backslash, pipe) with U+2014 rewritten; no control-character rewriting on an index title
  - B6 ambiguous: “a line whose cells hold only `-` characters and nothing else”: settled, a separator row has every cell non-empty and made only of hyphens; anything else is a row and must have five cells
  - B7 ambiguous: “an empty slug (a rule of only an em dash, say) exits 2 with `bad item <index>` on stderr”: settled, readability is checked first (cannot read), then items in order, the first bad item reported
- item 4: 5 entries
  - B1 ambiguous: “the same correction given twice in one session is one item, and one quote is one item”: settled, the same correction in different words is one item with the quote the agent picks as clearest; the agent decides
  - B2 ambiguous: “the pull request title names `/correct` and the slug, its body lists the promoted rules and the date”: settled, title correct: <slug>; body one line per promoted rule then the local date; the agent writes it
  - B3 ambiguous: “`at` the date the correction was given as `YYYY-MM-DD` (the inbox line's date, or the session's)”: settled, the local Pacific date of the correction; the session is the one running the command
  - B4 ambiguous: “the run ids (the `id` field of the JSON line it prints last) are reported by the lead; the builder names them in its final report only”: settled, the lead reports them; the builder names them in its final report
  - B5 ambiguous: “with the fourth goal's review findings on the command doc fixed”: settled, the three named in the Amendments text, and only those

## Digests and escalations

1. 2026-12-08T04:30:29+00:00 digest
   Item 1 merged
   Close calls: none
   Least sure of: the carry applied clean
   Against the brief: 1 of 4 items merged; 16 of 18 goal tests passing (tests/test_correct_captures.py::Apply.test_backslash_pipe_in_a_quote_round_trips, tests/test_correct_captures.py::Apply.test_content_cr_before_the_terminator_survives still failing); spend $0, 0 counted calls
2. 2026-12-08T04:30:43+00:00 digest
   Item 2 merged
   Close calls: none
   Least sure of: no code change
   Against the brief: 2 of 4 items merged; 16 of 18 goal tests passing (tests/test_correct_captures.py::Apply.test_backslash_pipe_in_a_quote_round_trips, tests/test_correct_captures.py::Apply.test_content_cr_before_the_terminator_survives still failing); spend $0, 0 counted calls
3. 2026-12-08T04:36:32+00:00 digest
   Item 3 merged
   Close calls: none
   Least sure of: a field trailing CR is dropped rather than spaced, the goal test reading of the plan; the holdout may read it the other way
   Against the brief: 3 of 4 items merged; 18 of 18 goal tests passing; spend $0, 0 counted calls
4. 2026-12-08T04:37:50+00:00 digest
   Item 4 merged
   Close calls: none
   Least sure of: the doc says the scratch folder paths by name; the holdout may expect the exact names in another place
   Against the brief: 4 of 4 items merged; 18 of 18 goal tests passing; spend $0, 0 counted calls

## Delivery

- final (PR #None into main)
  - merge: not merged
  - release record: not recorded
