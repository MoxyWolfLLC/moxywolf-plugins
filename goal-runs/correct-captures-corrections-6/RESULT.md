# Goal run: correct-captures-corrections-6

- Outcome: running
- Approved in PR #496 by review 6235291840 at 6e884556caa6, tree 5a9f0fdf8de8
- Goal tests drafted by gpt, read by gemini
- Builder: claude/claude-fable-5.1
- Goal branch: goal/correct-captures-corrections-6 from 375560a86938
- Spend: $0 across {}; 0 counted calls

## Items

1. Carry the fifth goal's work (the branch `goal/correct-captures-corrections-5`, whose sixteen item commits are, oldest first, 09a42d8, f9af900, 518c500 (the first goal's three, carried), 73b9df5, f67cbdf, e4fbc39 (the second's), b8ed27b, 8cf9264, 86edf99 (the third's), 621fd23, 7f03fb1, 5a8dc0b (the fourth's), 13ca627, a8c5fe5, a6f5ad9 and f507facfb94159418efb950343cf0a75a3376242; the finalize commit b27cf0d8 after them is not carried) - merged
2. The prompt hook logs Dorian's corrections (as carried by item 1; no change in this goal) (existing script `plugins/gstack-execution/scripts/pstack_hooks.py`, run as `python3 pstack_hooks.py prompt` with the hook JSON on stdin: `prompt` holds the text, `session_id` the session, `cwd` the folder) - merged
3. Proposing and applying are code (the script carried by item 1, with the fifth goal's review finding fixed; new script `plugins/gstack-execution/scripts/corrections.py`, Python 3 standard library only, run as `python3 corrections.py <subcommand> ...`) - merged
4. Wiring (the files carried by item 1, as the fifth goal left them; `plugins/gstack-execution/commands/correct.md`, `plugins/gstack-execution/skills/gstack-execution/SKILL.md`, `plugins/gstack-execution/README.md`, `plugins/gstack-execution/.claude-plugin/plugin.json` and `.claude-plugin/marketplace.json`; the Allowed paths are GOAL.md's list) - merged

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

- item 1: 3 entries
  - B1 ambiguous: “Commit with GIT_AUTHOR_NAME and GIT_COMMITTER_NAME set to moxywolf-agent[bot] and the matching emails in the environment”: settled, the brief now gives both emails, 331509232+moxywolf-agent[bot]@users.noreply.github.com, and says a cherry-pick keeps the original author (plain git cherry-pick keeps it) while the committer is the bot
  - B2 ambiguous: “seventeen of the eighteen tests pass; `Apply.test_content_cr_before_the_terminator_survives` may fail until item 3”: settled, the brief now says: seventeen passes and that one failure is the expected result; eighteen passes is reported, not a stop; any other failing test stops the item with a report
  - B3 ambiguous: “the run ids (the `id` field of the JSON line it prints last) are reported by the lead; the builder names them in its final report only”: settled, the brief now says: the builder names every run id, the diff run included, in its final report and nowhere else; the ledger line printed by the diff run is where the id is read
- item 2: 6 entries
  - B1 ambiguous: “The prompt hook logs Dorian's corrections (as carried by item 1; no change in this goal)”: settled, the brief now says the behaviour is already in the carried commits (item 1 carried the first goal item 1 and the second goal item 2); this item verifies it against the Scenarios and changes nothing
  - B2 ambiguous: “`CORRECTION`'s base phrases are the ones the carried script holds”: settled, the brief now says: the carried script after item 1 is the base; origin/main holds the pre-goal phrases, and the carried set is a superset of them
  - B3 ambiguous: “the run ids (the `id` field of the JSON line it prints last) are reported by the lead; the builder names them in its final report only”: settled, the brief now says: the builder names the run ids in its final report only, nowhere else
  - B4 ambiguous: “Commit with GIT_AUTHOR_NAME and GIT_COMMITTER_NAME set to moxywolf-agent[bot] and the matching emails in the environment”: settled, the brief now gives both emails, 331509232+moxywolf-agent[bot]@users.noreply.github.com, and says the builder exports them
  - B5 ambiguous: “edit only the files this item names”: settled, the brief now says: only pstack_hooks.py and test_pstack_hooks.py may change in this item; the rest is read-only, and nothing else changes
  - B6 ambiguous: “otherwise take the simplest reading that keeps the item's outcome and pin it in a test”: settled, the brief now says: the simplest reading is the one the existing tests already pin; a new pin goes in class Prompt of test_pstack_hooks.py; one builder builds this item
- item 3: 4 entries
  - B1 ambiguous: “(so a verbatim source line holding `A \| B` prints as `A \\| B`)”: settled, the brief now says: the rule wins and the parenthesis is an earlier goal example; the carried code prints A backslash backslash backslash pipe B, and test_corrections.py pins it (test_goal_3_fixes); nothing changes here
  - B2 ambiguous: “`apply` prints each path it wrote, once each, in the order first written”: settled, the brief now says: files are written as proposals are processed, in proposal order, and within one promote the feedback file, then INDEX.md, then the table; each path prints once at its first write; the carried code does this
  - B3 ambiguous: “an item without `rule`, `quote` or `at`, with an empty `rule` or `quote`, or with `at` not of the shape `YYYY-MM-DD`, exits 2 with `bad item <index>`”: settled, the brief now says: an items file that is JSON but not a list, an element that is not an object, or a field that is not a string is bad item <index> (index 0 for the file itself); the carried code does this
  - B4 ambiguous: “Commit with GIT_AUTHOR_NAME and GIT_COMMITTER_NAME set to moxywolf-agent[bot] and the matching emails in the environment”: settled, the brief now gives both emails: 331509232+moxywolf-agent[bot]@users.noreply.github.com
- item 4: 5 entries
  - B1 ambiguous: “the Allowed paths are GOAL.md's list”: settled, the brief now says: GOAL.md lists DESIGN.md first among its ten Allowed paths, so the Amendments edit is in bounds; nine of them are plugin files
  - B2 ambiguous: “the `## Version history` list gains a first entry for the new version naming XE-060”: settled, the brief now says: one entry; it is the entry item 1 carried, renumbered and reworded to name this goal, placed above main newest entry; no second entry
  - B3 ambiguous: “Commit with GIT_AUTHOR_NAME and GIT_COMMITTER_NAME set to moxywolf-agent[bot] and the matching emails in the environment”: settled, the brief now gives both emails: 331509232+moxywolf-agent[bot]@users.noreply.github.com, exported by the builder
  - B4 ambiguous: “the pull request title names `/correct` and the slug, its body lists the promoted rules and the date”: settled, the brief now says: the title is /correct: <slug>, the body is one line per promoted rule plus the local date YYYY-MM-DD of the run; the doc says so
  - B5 ambiguous: “with `$AT` set to the absolute path of `plugins/gstack-execution/scripts/agent_token.py` in the moxywolf-plugins checkout (the doc says so, since these commands run in the Projects clone)”: settled, the brief now says: the moxywolf-plugins checkout the session runs the command from (the doc says: the checkout you ran propose from, with its absolute path from pwd); the doc names no fixed path

## Digests and escalations

1. 2026-12-08T06:25:53+00:00 digest
   Item 1 merged
   Close calls: none
   Least sure of: the README conflict resolution: one XE-060 entry in f507fac wording above main XE-064 entry, amended into the last pick; the plan may read each pick as its own resolution
   Against the brief: 1 of 4 items merged; 17 of 18 goal tests passing (tests/test_correct_captures.py::Apply.test_content_cr_before_the_terminator_survives still failing); spend $0, 0 counted calls
2. 2026-12-08T06:27:25+00:00 digest
   Item 2 merged
   Close calls: none
   Least sure of: nothing changed; the carried hook is what the fifth goal reviewed
   Against the brief: 2 of 4 items merged; 17 of 18 goal tests passing (tests/test_correct_captures.py::Apply.test_content_cr_before_the_terminator_survives still failing); spend $0, 0 counted calls
3. 2026-12-08T06:29:21+00:00 digest
   Item 3 merged
   Close calls: none
   Least sure of: the plan example A backslash backslash pipe B for a verbatim source line is an older wording; the code and test follow the escaping rule
   Against the brief: 3 of 4 items merged; 18 of 18 goal tests passing; spend $0, 0 counted calls
4. 2026-12-08T06:31:00+00:00 digest
   Item 4 merged
   Close calls: none
   Least sure of: main carries a 0.135.0 line labelled XE-060 that is really XE-062 text; it is kept as main has it, not corrected
   Against the brief: 4 of 4 items merged; 18 of 18 goal tests passing; spend $0, 0 counted calls

## Delivery

- final (PR #None into main)
  - merge: not merged
  - release record: not recorded
