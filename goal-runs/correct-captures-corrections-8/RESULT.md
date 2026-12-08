# Goal run: correct-captures-corrections-8

- Outcome: running
- Approved in PR #499 by review 6236186102 at f324ffd97643, tree 3f3a1095a7cb
- Goal tests drafted by gpt, read by gemini
- Builder: claude/claude-fable-5.1
- Goal branch: goal/correct-captures-corrections-8 from 7d13e8cea18a
- Spend: $0 across {}; 0 counted calls

## Items

1. Carry the seventh goal's work (the branch `goal/correct-captures-corrections-7`, whose twenty item commits are, oldest first, cbbd254, 564c369, fa4d633 (the first goal's three, carried), f82d566, 9d47a85, 433369d (the second's), 34cfc93, 7ec58f6, 6c9a0c0 (the third's), 9d311fb, a471ade, 82b88ce (the fourth's), 4815d7c, dc34f35, 8b56f6a, abdff2c (the fifth's), 9cb6035, 0094d19 (the sixth's), 948e2c1 (an empty commit) and 9adda221349134bb0623df751ed8221f1128afb1; the seventh goal stopped before its item 4, so there is no finalize commit) - merged
2. The prompt hook logs Dorian's corrections (as carried by item 1; no change in this goal) (existing script `plugins/gstack-execution/scripts/pstack_hooks.py`, run as `python3 pstack_hooks.py prompt` with the hook JSON on stdin: `prompt` holds the text, `session_id` the session, `cwd` the folder) - merged
3. Proposing and applying are code (the script carried by item 1, which already holds the sixth goal's review fixes; this item verifies them and pins the empty-source form; new script `plugins/gstack-execution/scripts/corrections.py`, Python 3 standard library only, run as `python3 corrections.py <subcommand> ...`) - merged
4. Wiring (the files carried by item 1, as the seventh goal left them; `plugins/gstack-execution/commands/correct.md`, `plugins/gstack-execution/skills/gstack-execution/SKILL.md`, `plugins/gstack-execution/README.md`, `plugins/gstack-execution/.claude-plugin/plugin.json` and `.claude-plugin/marketplace.json`; the Allowed paths are GOAL.md's list) - merged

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
- `tests/test_correct_captures.py::Propose.test_frontmatter_is_between_the_first_and_next_delimiter` (outcome): passed

## Brief checks

- item 1: 5 entries
  - B1 ambiguous: “is run once here (in the worktree, after the picks; a re-run after a fix is fine), and all nineteen tests pass (the seventh goal's item 3 is carried, so no test waits on item 3; a failure stops the item with a report)”: settled, the brief now says: a failing goal test stops the item with a report; a re-run is for a pick redone after a conflict resolution, not for a code fix; no file outside the picks changes here
  - B2 ambiguous: “only a conflict in `plugin.json`, the marketplace entry or the README's version history is resolved by keeping main's lines and carrying the README's XE-060 entry”: settled, the brief now says: main version value and main line win for the whole conflicting hunk in plugin.json and the marketplace entry; item 4 then moves the value
  - B3 ambiguous: “one entry, added by fa4d633 and reworded by later picks; 0094d19's wording is the one kept”: settled, the brief now says: 948e2c1 is empty and 9adda22 does not touch the README, so the 0094d19 wording stands; if a later pick conflicted on the entry, the latest pick wording is kept; added above means directly above the newest main entry
  - B4 ambiguous: “the rewriting applies wherever a field from an item or a proposal is printed or written; a field copied from a table cell is printed as the cell holds it”: settled, the brief now says: a field copied from a table cell is printed as the cell holds it and is exempt from the rewriting; the rewriting is for fields from an item or a proposals file
  - B5 ambiguous: “# Item 1”: settled, the brief now says: build only item 1; the item 3 and item 4 specifics are context for the later items, not work here
- item 2: 10 entries
  - B1 ambiguous: “The prompt hook logs Dorian's corrections (as carried by item 1; no change in this goal)”: settled, the brief now says: the whole hook and its tests are already in the carried commits; this item verifies them against the Scenarios and changes nothing
  - B2 ambiguous: “`CORRECTION` keeps the phrases it holds on `origin/main` unchanged”: settled, the brief now says: the carried script after item 1 is the base; its phrases are a superset of the origin/main set
  - B3 ambiguous: “the two Scenario prompts are the first two `Given the prompt ...` lines of GOAL.md's Scenarios”: settled, the brief now says: the quoted text only, between the backticks of the Given the prompt line, copied literally
  - B4 ambiguous: “after leading whitespace of any kind, it starts with `/correct`”: settled, the brief now says: whitespace as Python regex backslash-s and str.lstrip read it, Unicode included, as the carried regex has it
  - B5 ambiguous: “followed within 120 characters of any kind, newlines included, by `did you miss` or `don't you get`”: settled, the brief now says: 0 to 120 characters inclusive, the single spaces around the gap being part of the gap, as the carried regex has it
  - B6 ambiguous: “the run ids (the `id` field of the JSON line it prints last) are reported by the lead; the builder names them in its final report only”: settled, the brief now says: the builder names the run ids in its final report only
  - B7 ambiguous: “Commit with GIT_AUTHOR_NAME and GIT_COMMITTER_NAME set to moxywolf-agent[bot] and the matching emails in the environment”: settled, the brief now gives both emails, 331509232+moxywolf-agent[bot]@users.noreply.github.com, in GIT_AUTHOR_EMAIL and GIT_COMMITTER_EMAIL
  - B8 ambiguous: “edit only the files this item names”: open
  - B9 unknown_tool: “`agent_token.py` is `plugins/gstack-execution/scripts/agent_token.py`: `exec --repo <owner/repo> -- <command>` runs the command with the app's token in the environment”: open
  - B10 unknown_tool: “`plugins/gstack-execution/scripts/run_all_tests.py` (it discovers every `test_*.py` beside it)”: open
- item 3: 6 entries
  - B1 ambiguous: “the script carried by item 1, which already holds the sixth goal's review fixes; this item verifies them and pins the empty-source form; new script `plugins/gstack-execution/scripts/corrections.py`”: settled, the brief now says: corrections.py exists from the picks; this item verifies it against the criteria and adds the empty-source test; the carried code wins where it already meets the plan
  - B2 ambiguous: “verbatim (no character of the line changed: tabs, leading and trailing spaces and every other control character stay; only the line terminator is dropped and only U+2014 is rewritten)”: settled, the brief now says: propose prints U+2014 as the text U+2014 in every field it prints, an add source included; apply rewrites control characters when it writes a field it read from the proposals file; the carried code does both
  - B3 ambiguous: “`apply` prints each path it wrote, once each, in the order first written”: settled, the brief now says: proposals are processed line by line; a promote writes the feedback file, then INDEX.md, then the table; each path prints once at its first write; the carried code does this
  - B4 ambiguous: “the text after `description:` on that line, trimmed”: settled, the brief now says: a key line is matched after trimming leading whitespace, the key before the first colon trimmed; a repeated key keeps the last value; the carried code does this
  - B5 ambiguous: “GIT_AUTHOR_NAME and GIT_COMMITTER_NAME set to moxywolf-agent[bot] and the matching emails in the environment”: settled, the brief now gives the email: 331509232+moxywolf-agent[bot]@users.noreply.github.com
  - B6 ambiguous: “an item without `rule`, `quote` or `at`, with an empty `rule` or `quote`, or with `at` not of the shape `YYYY-MM-DD`, exits 2 with `bad item <index>`”: settled, the brief now says: JSON of the wrong shape is bad item <index> (0 for the file itself), as the carried code has it
- item 4: 9 entries
  - B1 ambiguous: “the Allowed paths are the nine files GOAL.md lists under `## Allowed paths` plus `DESIGN.md`”: settled, the brief now says: GOAL.md lists DESIGN.md first among its ten Allowed paths; the Amendments edit is in bounds
  - B2 ambiguous: “the clone is fetched and the working tree clean, and the branch is cut from `origin/main` whatever is checked out”: settled, the brief now says: the doc keeps both sentences as the carried text has them: a fetched clone with a clean working tree, and the branch cut from origin/main whatever is checked out; the wording follow-up is in the handoff
  - B3 ambiguous: “the same correction given twice in one session is one item, and one quote is one item”: settled, the brief now says: one item per distinct quote; two wordings of one rule are two items, which propose prints as two promote lines with one slug; the carried doc says so
  - B4 ambiguous: “`<slug>` is the first `promote` line's slug, else the local date `YYYY-MM-DD`”: settled, the brief now says: a promote line is promote | <rule> | <slug> | <quote> (<at>); the slug is the third field; the carried doc shows the shapes
  - B5 unknown_tool: “the `status` proposal is still written by the agent as the step says today, into its own file `status.txt`”: settled, the brief now says: status | <rule> | <old> -> <new> | <check path and scope>, applied by editing that row status and check cells; the carried doc shows it
  - B6 ambiguous: “with `$AT` set to the absolute path of `plugins/gstack-execution/scripts/agent_token.py` in the moxywolf-plugins checkout (the doc says so, since these commands run in the Projects clone)”: settled, the brief now says: the moxywolf-plugins checkout the reader ran propose from, its absolute path from pwd; the doc names no scratch path
  - B7 ambiguous: “its body lists the promoted rules and the date”: settled, the brief now says: the run local date YYYY-MM-DD, one line, after one line per promoted rule; the carried doc says so
  - B8 ambiguous: “`commands/correct.md` ends with: when a `build` proposal was applied, the command's last output is one line per applied build”: settled, the brief now says: it is the last step of the doc, after the moxywolf-plugins steps; nothing is printed when no build was applied; the rule is verbatim; the carried doc has it
  - B9 ambiguous: “the `/correct` line of the command table in `README.md` says the command promotes a new correction to a feedback file, an index line and a row, and proposes a build when a correction repeats”: settled, the brief now says: the README row paraphrases, naming the feedback file, the index line, the row and the build proposal; the carried row already does

## Digests and escalations

1. 2026-12-08T07:47:09+00:00 digest
   Item 1 merged
   Close calls: none
   Least sure of: the seventh goal empty item-2 commit was skipped as the plan says for an empty pick; nineteen commits landed
   Against the brief: 1 of 4 items merged; 19 of 19 goal tests passing; spend $0, 0 counted calls
2. 2026-12-08T07:48:23+00:00 digest
   Item 2 merged
   Close calls: none
   Least sure of: nothing changed; the carried hook is what the sixth goal reviewed
   Against the brief: 2 of 4 items merged; 19 of 19 goal tests passing; spend $0, 0 counted calls
3. 2026-12-08T07:49:46+00:00 digest
   Item 3 merged
   Close calls: none
   Least sure of: no code changed in this item; the carried script met the criteria and only the test was added, so there is no red run for it
   Against the brief: 3 of 4 items merged; 19 of 19 goal tests passing; spend $0, 0 counted calls
4. 2026-12-08T07:51:13+00:00 digest
   Item 4 merged
   Close calls: none
   Least sure of: main still holds 0.137.0, so 0.138.0 stays; a main move before merge needs a sync
   Against the brief: 4 of 4 items merged; 19 of 19 goal tests passing; spend $0, 0 counted calls

## Delivery

- final (PR #None into main)
  - merge: not merged
  - release record: not recorded
