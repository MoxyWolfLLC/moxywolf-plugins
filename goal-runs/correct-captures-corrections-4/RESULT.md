# Goal run: correct-captures-corrections-4

- Outcome: running
- Approved in PR #491 by review 6233928718 at 455fa93033e6, tree 9f29afdaccaf
- Goal tests drafted by gpt, read by gemini
- Builder: claude/claude-fable-5-1
- Goal branch: goal/correct-captures-corrections-4 from 085583dd5d9c
- Spend: $0 across {}; 0 counted calls

## Items

1. Carry the third goal's work (the branch `goal/correct-captures-corrections-3`, whose nine item commits are, oldest first, 5cdcea3, f2dc504, 537ee98, d51040a, 1281643, ba57f02 (the second goal's six, carried), 1d23b88d048c61210a92442e86462b27c737d07c, 1b6ed021176f3c84535b798b5c7e6aaca6d18bfb and 00498bcd3c6e904bb2f8e56c12633cccd2dcb5a7; the finalize commit b2f42720 after them is not carried) - merged
2. The prompt hook logs Dorian's corrections (as carried by item 1; no change in this goal) (existing script `plugins/gstack-execution/scripts/pstack_hooks.py`, run as `python3 pstack_hooks.py prompt` with the hook JSON on stdin: `prompt` holds the text, `session_id` the session, `cwd` the folder) - merged
3. Proposing and applying are code (the script carried by item 1, with the third goal's holdout miss fixed; new script `plugins/gstack-execution/scripts/corrections.py`, Python 3 standard library only, run as `python3 corrections.py <subcommand> ...`) - merged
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
- `tests/test_correct_captures.py::Apply.test_each_control_character_becomes_one_space` (outcome): passed

## Brief checks

- item 1: 7 entries
  - B1 ambiguous: “the eleven goal tests, which run the candidate as a subprocess and must pass”: settled, sixteen tests in the goal-4 file; the first fifteen must pass, the sixteenth may fail until item 3
  - B2 ambiguous: “a field copied from a table cell is printed as the cell holds it”: settled, table-cell fields are exempt; the rewriting applies to item and proposal fields only
  - B3 ambiguous: “the picked commit's XE-060 entry is added above them”: settled, the picked commits applied clean onto main last time; on a README conflict keep main lines and add the newest XE-060 entry above them, once
  - B4 ambiguous: “each as its own commit with its message kept”: settled, cherry-pick uses the bot identity through GIT_AUTHOR and GIT_COMMITTER environment variables
  - B5 ambiguous: “0.137.0, one minor above main's 0.136.0, which item 4 keeps or moves”: settled, a conflict is not expected; if one happens keep main lines and item 4 moves the version to one minor above main
  - B6 ambiguous: “a scratch folder the agent chooses (`~/gstack-scratch/correct-<date>/`)”: settled, fixed as the brief names it, with the local date YYYY-MM-DD
  - B7 ambiguous: “the `Projects` clone is fetched before branching”: settled, item 4 concern: the GitHub/Projects clone on the Mac, remote origin, branch correct/<slug> from origin/main
- item 2: 3 entries
  - B1 ambiguous: “`CORRECTION`'s base phrases are the ones the carried script holds”: settled, the carried script, which keeps the base phrases origin/main holds
  - B2 ambiguous: “(and `test_pstack_hooks.py Prompt`)”: settled, python3 plugins/gstack-execution/scripts/check_ledger.py run --repo . -- python3 plugins/gstack-execution/scripts/test_pstack_hooks.py Prompt
  - B3 ambiguous: “the run ids (the `id` field of the JSON line it prints last) are reported by the lead; the builder names them in its final report only”: settled, the lead reports them; the builder names them in its final report
- item 3: 5 entries
  - B1 ambiguous: “the script carried by item 1, with the third goal's holdout miss fixed”: settled, the miss: clean() rewrote a run of control characters to one space; the rule is one space per character; two tabs side by side become two spaces
  - B2 ambiguous: “the run ids (the `id` field of the JSON line it prints last) are reported by the lead; the builder names them in its final report only.”: settled, the lead reports them; the builder names the ids it saw in its final report
  - B3 ambiguous: “appends `; again <at>: "<quote>"` to its `source` cell”: settled, appended as written, so an empty source cell becomes ; again ...; no other separator
  - B4 ambiguous: “an item without `rule`, `quote` or `at`, with an empty `rule` or `quote`, or with `at` not of the shape `YYYY-MM-DD`, exits 2 with `bad item <index>` on stderr”: settled, an element that is not an object, or whose rule, quote or at is not a string, is bad item index; a file that is not a list is cannot read
  - B5 ambiguous: “`at` (a string that is exactly ten characters of the shape `YYYY-MM-DD` and nothing else, checked with `re.fullmatch`”: settled, ASCII digits only, as re.fullmatch of [0-9]{4}-[0-9]{2}-[0-9]{2}; no calendar check
- item 4: 6 entries
  - B1 ambiguous: “the Allowed paths are GOAL.md's list)”: settled, the nine files GOAL.md lists plus DESIGN.md, which GOAL.md also lists; the two bullets agree
  - B2 ambiguous: “the run ids (the `id` field of the JSON line it prints last) are reported by the lead; the builder names them in its final report only.”: settled, the lead reports them; the builder names them in its final report
  - B3 ambiguous: “(title, body, head `correct/<slug>` and base `main` as JSON on stdin)”: settled, the agent writes the title and body; the doc says what they must name: the slug, the rule and the date
  - B4 ambiguous: “merge it with `agent_token.py api PUT repos/MoxyWolfLLC/Projects/pulls/<n>/merge --repo MoxyWolfLLC/Projects --data -` with `{}` on stdin”: settled, the doc says: on a failure or merged false, stop and report; never retry on your own
  - B5 ambiguous: “a dirty clone or an existing branch stops here, reported to the lead, before anything is written”: settled, the lead is the session running the command; the report is the command output to the person
  - B6 ambiguous: “on a clean `origin/main` with no uncommitted changes”: settled, clean is enough; the branch is cut from origin/main whatever is checked out

## Digests and escalations

1. 2026-12-08T03:45:43+00:00 digest
   Item 1 merged
   Close calls: none
   Least sure of: the carry applied clean, versions at 0.137.0 already one minor above main
   Against the brief: 1 of 4 items merged; 15 of 16 goal tests passing (tests/test_correct_captures.py::Apply.test_each_control_character_becomes_one_space still failing); spend $0, 0 counted calls
2. 2026-12-08T03:46:12+00:00 digest
   Item 2 merged
   Close calls: none
   Least sure of: no code change
   Against the brief: 2 of 4 items merged; 15 of 16 goal tests passing (tests/test_correct_captures.py::Apply.test_each_control_character_becomes_one_space still failing); spend $0, 0 counted calls
3. 2026-12-08T03:46:40+00:00 digest
   Item 3 merged
   Close calls: none
   Least sure of: one character; pinned by the goal test and a plugin test
   Against the brief: 3 of 4 items merged; 16 of 16 goal tests passing; spend $0, 0 counted calls
4. 2026-12-08T03:47:04+00:00 digest
   Item 4 merged
   Close calls: none
   Least sure of: the top-level marketplace version waits for finalize
   Against the brief: 4 of 4 items merged; 16 of 16 goal tests passing; spend $0, 0 counted calls

## Delivery

- final (PR #None into main)
  - merge: not merged
  - release record: not recorded
