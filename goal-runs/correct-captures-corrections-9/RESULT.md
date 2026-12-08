# Goal run: correct-captures-corrections-9

- Outcome: running
- Approved in PR #501 by review 6237009205 at f609ed2fb90f, tree b8a84fa39be1
- Goal tests drafted by gpt, read by gemini
- Builder: claude/claude-fable-5.1
- Goal branch: goal/correct-captures-corrections-9 from afd508309be7
- Spend: $0 across {}; 0 counted calls

## Items

1. Carry the eighth goal's work (the branch `goal/correct-captures-corrections-8`, whose twenty-two item commits are, oldest first, d3bd974, 7e169ab, 14bd550 (the first goal's three, carried), db5ce6e, 4ae1424, 5553c35 (the second's), 3f8a783, 21e508e, 8691001 (the third's), 461f3a6, c6aaa1e, 12ae61b (the fourth's), 12c4a55, 7e8dd3b, 43344e4, 981e0c0 (the fifth's), 8af0fea, 53a91ea (the sixth's), f5c506b (the seventh's), cec11a5 (an empty commit), a6eaf10 and 520b4a877354f098537a4acb1dcafe1a44d3864f; the finalize commit dbc0b641 after them is not carried) - merged
2. The prompt hook logs Dorian's corrections (as carried by item 1; no change in this goal) (existing script `plugins/gstack-execution/scripts/pstack_hooks.py`, run as `python3 pstack_hooks.py prompt` with the hook JSON on stdin: `prompt` holds the text, `session_id` the session, `cwd` the folder) - merged
3. Proposing and applying are code (the script carried by item 1, which already holds every earlier goal's fixes and tests; this item verifies them and changes nothing unless a criterion below is unmet; new script `plugins/gstack-execution/scripts/corrections.py`, Python 3 standard library only, run as `python3 corrections.py <subcommand> ...`) - merged
4. Wiring (the files carried by item 1, as the eighth goal left them; `plugins/gstack-execution/commands/correct.md`, `plugins/gstack-execution/skills/gstack-execution/SKILL.md`, `plugins/gstack-execution/README.md`, `plugins/gstack-execution/.claude-plugin/plugin.json` and `.claude-plugin/marketplace.json`; the Allowed paths are GOAL.md's list) - merged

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

- item 1: 6 entries
  - B1 ambiguous: “`GOAL_CANDIDATE=<checkout> python3 -m unittest goals/correct-captures-corrections-9/tests/test_correct_captures.py` is run once here (in the worktree, after the picks; a re-run after a fix is fine)”: settled, the brief now says: through the ledger, as bash -c with set -o pipefail and GOAL_CANDIDATE set inside the command string, as the earlier items did
  - B2 unknown_tool: “python3 plugins/gstack-execution/scripts/check_ledger.py run --repo . -- git ...”: settled, the brief now says: check_ledger.py writes GSTACK_HISTORY_DIR/ledger/<repo>/<branch>.jsonl with a receipt per run; it passes the wrapped command exit code and output through, so a conflict shows as a nonzero run and the builder resolves and runs --continue through the ledger
  - B3 ambiguous: “the run ids (the `id` field of the JSON line it prints last) are reported by the lead; the builder names them in its final report only.”: settled, the brief now says: the builder names every run id in its final report only
  - B4 ambiguous: “Commit with GIT_AUTHOR_NAME and GIT_COMMITTER_NAME set to moxywolf-agent[bot] and the matching emails in the environment”: settled, the brief now gives the email 331509232+moxywolf-agent[bot]@users.noreply.github.com; a cherry-pick keeps the original author and the bot is the committer
  - B5 ambiguous: “- Item 3 specifics: a control character is any code point U+0000 to U+001F or U+007F”: settled, the brief now says: item 1 only; the item 3 and 4 paragraphs are context
  - B6 ambiguous: “after the picks (the twenty-two named, minus the empty one skipped) the tree holds `plugins/gstack-execution/scripts/pstack_hooks.py`, `test_pstack_hooks.py`, `corrections.py`, `test_corrections.py`, `commands/correct.md` and `skills/gstack-execution/SKILL.md`”: settled, the brief now lists the six paths: plugins/gstack-execution/scripts/pstack_hooks.py, test_pstack_hooks.py, corrections.py, test_corrections.py under that scripts folder, plugins/gstack-execution/commands/correct.md and plugins/gstack-execution/skills/gstack-execution/SKILL.md
- item 2: 6 entries
  - B1 ambiguous: “`CORRECTION` keeps the phrases it holds on `origin/main` unchanged”: settled, the brief now says: the carried script after item 1 is the base; its phrases are a superset of the origin/main set
  - B2 ambiguous: “`on_prompt` logs a prompt when `CORRECTION` matches it”: settled, the brief now says: matched against the full prompt text; the cut to 500 applies to the logged line only, as the carried code has it
  - B3 ambiguous: “(and `test_pstack_hooks.py Prompt`)”: settled, the brief now says: the same form, check_ledger.py run --repo . -- python3 plugins/gstack-execution/scripts/test_pstack_hooks.py Prompt
  - B4 ambiguous: “the run ids (the `id` field of the JSON line it prints last) are reported by the lead; the builder names them in its final report only”: settled, the brief now says: the builder names the run ids in its final report only; the lead carries them into the goal record
  - B5 ambiguous: “Commit with GIT_AUTHOR_NAME and GIT_COMMITTER_NAME set to moxywolf-agent[bot] and the matching emails in the environment”: settled, the brief now gives the email 331509232+moxywolf-agent[bot]@users.noreply.github.com in GIT_AUTHOR_EMAIL and GIT_COMMITTER_EMAIL
  - B6 ambiguous: “when a line has the same `session` and the same `text` as the line about to be written (the cut text), it writes nothing”: settled, the brief now says: a missing session_id is written as an empty string and two empty sessions compare equal, as the carried code and its test have it
- item 3: 5 entries
  - B1 ambiguous: “an appended line ends with the file's own terminator when its last line has one (CRLF when the last line ends in CRLF, else LF)”: settled, the brief now says: an appended line takes the file own terminator when its last line has one (CRLF stays CRLF) and LF when the last line has none, which is also the newline it gets first; the carried code and tests do this
  - B2 ambiguous: “`at` (a string that is exactly ten characters of the shape `YYYY-MM-DD` and nothing else, checked with `re.fullmatch`; a trailing newline is `bad item`)”: settled, the brief now says: the pattern is ASCII digits [0-9]{4}-[0-9]{2}-[0-9]{2} with fullmatch, no calendar check, as the carried code has it
  - B3 ambiguous: “verbatim (no character of the line changed: tabs, leading and trailing spaces and every other control character stay; only the line terminator is dropped and only U+2014 is rewritten)”: settled, the brief now says: to the text U+2014, at print time in propose and at write time in apply, as the carried code has it
  - B4 ambiguous: “a line whose cells hold only `-` characters and nothing else (a cell holding `:` is not a separator cell)”: settled, the brief now says: a separator cell holds one or more dashes and nothing else; an empty cell is not a separator cell; any cell count; the carried code has it
  - B5 ambiguous: “`add | <rule> | <source> | <prose home>` is printed for each index rule whose title equals no row's `rule` cell”: settled, the brief now says: one add per index line, so equal titles print two; an item equal to an index title prints nothing new for that item; the carried code has it
- item 4: 7 entries
  - B1 ambiguous: “on a clean `origin/main` with no uncommitted changes and no `correct/<slug>` branch yet”: settled, the brief now says: the doc keeps both sentences as the carried text has them: a fetched clone with a clean working tree, and the branch cut from origin/main whatever is checked out; the wording follow-up is in the handoff
  - B2 ambiguous: “the `## Version history` list gains a first entry for the new version naming XE-060”: settled, the brief now says: one entry; the carried entry is renumbered and reworded to name this goal; no second entry
  - B3 ambiguous: “its body lists the promoted rules and the date”: settled, the brief now says: the run local date YYYY-MM-DD, the same as the slug fallback, one line after one line per promoted rule; the carried doc says so
  - B4 ambiguous: “a failed push, a failed pull request call or a `merged` of false stops with a report, never a retry”: settled, the brief now says: any nonzero exit, any response without a number, and any merge response whose merged is not true stops with a report; the carried doc says a failed call stops
  - B5 ambiguous: “the run ids (the `id` field of the JSON line it prints last) are reported by the lead; the builder names them in its final report only”: settled, the brief now says: the lead is the session running the goal, which supervises the build and writes the review packet; the command doc lead is the session running /correct
  - B6 ambiguous: “Commit with GIT_AUTHOR_NAME and GIT_COMMITTER_NAME set to moxywolf-agent[bot] and the matching emails in the environment”: settled, the brief now gives the email 331509232+moxywolf-agent[bot]@users.noreply.github.com; the builder exports both variables
  - B7 ambiguous: “the same correction given twice in one session is one item, and one quote is one item”: settled, the brief now says: one item per distinct quote; the agent judges the rule; two wordings of one rule are two items with one slug, and two dates of one quote keep the earlier; the carried doc says so

## Digests and escalations

1. 2026-12-08T08:54:56+00:00 digest
   Item 1 merged
   Close calls: none
   Least sure of: the empty item-2 commit of the eighth goal stopped the cherry-pick sequence and was skipped through the ledger, as the plan says; twenty-one commits landed
   Against the brief: 1 of 4 items merged; 19 of 19 goal tests passing; spend $0, 0 counted calls
2. 2026-12-08T08:56:10+00:00 digest
   Item 2 merged
   Close calls: none
   Least sure of: nothing changed; the carried hook is what the earlier goals reviewed
   Against the brief: 2 of 4 items merged; 19 of 19 goal tests passing; spend $0, 0 counted calls
3. 2026-12-08T08:58:07+00:00 digest
   Item 3 merged
   Close calls: none
   Least sure of: nothing changed; the carried script meets every criterion and its tests are carried
   Against the brief: 3 of 4 items merged; 19 of 19 goal tests passing; spend $0, 0 counted calls
4. 2026-12-08T08:59:35+00:00 digest
   Item 4 merged
   Close calls: none
   Least sure of: main still holds 0.137.0, so 0.138.0 stays
   Against the brief: 4 of 4 items merged; 19 of 19 goal tests passing; spend $0, 0 counted calls

## Delivery

- final (PR #None into main)
  - merge: not merged
  - release record: not recorded
