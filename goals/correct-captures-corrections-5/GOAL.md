## Serves
Twentieth objective: trust before throughput

## Outcome
Dorian: "I think we need to fix /correct because I think we could easily have these same problems next time." (2026-12-07, 16:40 PT), then "draft it and build it" and "and merge it to production" (16:41 PT). The same problems: `/correct` ran on 13 corrections from one day and proposed nothing. The prompt hook logged none of them, because its phrase list doesn't match how Dorian corrects. The command had no field for the session's own corrections, so a correction with no feedback file yet couldn't become a row. And a correction given twice never became the build XE-051 says it belongs in. This goal is the second draft: the first, correct-captures-corrections (#481, run to #483), built all three items and passed its goal tests and holdout, and its whole-goal review 20261207-175217-0a13be4-6qmctvma blocked on eleven findings in corrections.py, the hook and the command doc (CRLF lines rewritten, the last of two duplicate rows taken, a date with a trailing newline accepted, the separator test accepting colons, a stripped verbatim source, `./` dropped from printed paths, a three-cell test fixture, cleaning applied before rule equality, a second item with the same new rule folded, the status lines put where apply refuses them, and the `/correct` prefix also printing the goal-resume context). The second, correct-captures-corrections-2 (#485, run to #487), carried those three commits, fixed the eleven findings, passed its eleven goal tests, and failed its holdout on two readings of the plan: a table whose last line has no terminator and holds CRLF elsewhere got CRLF on its appended rows (the plan says LF when the last line has no terminator), and an `add` source line with tabs had its tabs rewritten to spaces (the plan says verbatim). Its whole-goal review 20261207-185300-bc8091f-oaxb28xt added four blocking findings: feedback files still read with newline translation, an em-dash rule printed rewritten and then not found by apply, a quote's own spaces stripped on the round trip, and the command doc checking for a clean clone after apply had already written there. The third, correct-captures-corrections-3 (#489, run to #490), carried those six commits, fixed those six, passed its fifteen goal tests, and failed its holdout on one character: a run of two control characters in a quote became one space, where the plan says each control character becomes one space. The fourth, correct-captures-corrections-4 (#491, run to #492), carried those nine commits, fixed that one, passed its sixteen goal tests and its holdout, and its whole-goal review 20261207-200416-2842e43-feo8nmd0 blocked on three findings: a content CR before a line terminator stripped with it; an item quote holding a literal backslash-pipe losing its backslash on the round trip; and the command doc's step 5 naming agent_token.py by a path relative to the wrong checkout, pushing with no upstream and merging with nothing on stdin. This goal carries the fourth goal's twelve commits and fixes those three. After this goal (DESIGN.md XE-060): the hook logs a correction phrased the way Dorian phrases one, and any prompt carrying `[correction]` or starting `/correct`; `corrections.py propose` reads an items file the agent writes from the session and the inbox and prints `add`, `promote` and `build` lines; `corrections.py apply` writes the feedback file, the INDEX line and the table row for a promotion, and sets a repeated rule's row to `planned` with its new sighting; `/correct` runs on those two commands. The command still builds no check.

## Non-goals
- a classifier or any model call inside the hook
- writing a cloud session's inbox to the Mac's history dir
- building any check: a `build` proposal ends with `/gstack-build` named as the next step
- changing the columns of `docs/corrections.md` or the inbox line shape
- editing any file under a `hooks/` folder, `.github/` or any other CODEOWNERS path

## Scenarios
- Given the prompt `What part of I approved everything and you need to push all of this into main and production for me to test? Did you miss?`, then the hook writes one inbox line holding it
- Given the prompt `You've GOT to stop this bullshit of stopping and asking for me to approve PRs.`, then the hook writes one inbox line holding it
- Given the prompts `how's it going?`, `what's going on?` and `We ready to close this?`, then the hook writes nothing
- Given an items file naming a rule that is in neither the index nor the table, then propose prints one `promote` line for it with its slug, quote and date
- Given an items file naming a rule that already has a table row, then propose prints one `build` line for it with the row's status and prose home
- Given no items and an index whose every rule has a row, then propose prints nothing and exits 0
- Given two items with different quotes and the same new rule, then propose prints two `promote` lines, one per item, with the same slug
- Given a table whose lines end in CRLF and a `build` proposal applied, then every untouched line keeps its CRLF bytes and only the edited row changes
- Given the prompt `/correct resume the GO-030 goal`, then the hook writes one inbox line and prints nothing to stdout
- Given a table whose last line has no terminator and whose earlier lines end in CRLF, then an appended row is preceded by `\n` and ends in `\n`, and the earlier lines keep their CRLF
- Given a feedback file whose dated quoted line holds tabs and trailing spaces, then the `add` line's source field is that line with its tabs and spaces intact
- Given a table row whose rule holds the text `U+2014` and an item whose rule holds the em dash character in that place, then propose prints a `build` line and apply finds that row
- Given an item whose quote starts and ends with two spaces, then the `promote` line and the feedback file carry those spaces
- Given an item whose quote holds two tab characters side by side, then the `promote` line and the feedback file hold two spaces in their place, one per character
- Given a feedback file whose dated quoted line ends in a CR before its LF terminator, then the `add` line's source field ends in one space in that CR's place and nothing else is lost
- Given an item whose quote holds the two characters backslash and pipe, then the feedback file and the INDEX line hold those two characters, and the table cell holds backslash, backslash, pipe
- Given a `promote` proposal applied, then the shared folder holds a new feedback file, INDEX.md gained its line, and the table gained a `prose-only` row for it
- Given a `build` proposal applied, then that row's status is `planned`, its source cell ends with the new sighting, and its check cell is unchanged
- A feedback file that already exists being overwritten by apply must never happen
- An em dash character written into the table or a feedback file by apply must never happen

## Goal tests
- `tests/test_correct_captures.py::Hook.test_dorians_corrections_are_logged` (outcome)
- `tests/test_correct_captures.py::Hook.test_plain_prompts_are_not_logged` (invariant)
- `tests/test_correct_captures.py::Propose.test_new_rule_is_promoted` (outcome)
- `tests/test_correct_captures.py::Propose.test_repeated_rule_is_a_build` (outcome)
- `tests/test_correct_captures.py::Propose.test_nothing_to_propose_prints_nothing` (invariant)
- `tests/test_correct_captures.py::Apply.test_promote_writes_feedback_index_and_row` (outcome)
- `tests/test_correct_captures.py::Apply.test_build_sets_planned_and_keeps_check` (outcome)
- `tests/test_correct_captures.py::Apply.test_never_overwrites_a_feedback_file_or_writes_an_em_dash` (invariant)
- `tests/test_correct_captures.py::Propose.test_two_items_with_one_new_rule_are_two_promotes` (outcome)
- `tests/test_correct_captures.py::Apply.test_crlf_lines_stay_byte_for_byte` (outcome)
- `tests/test_correct_captures.py::Hook.test_correct_prefix_prints_nothing` (outcome)
- `tests/test_correct_captures.py::Apply.test_unterminated_last_line_gets_lf_appends` (outcome)
- `tests/test_correct_captures.py::Propose.test_add_source_line_is_verbatim_with_tabs` (outcome)
- `tests/test_correct_captures.py::Apply.test_em_dash_rule_round_trips_to_a_build` (outcome)
- `tests/test_correct_captures.py::Apply.test_quote_spaces_survive_the_round_trip` (outcome)
- `tests/test_correct_captures.py::Apply.test_each_control_character_becomes_one_space` (outcome)
- `tests/test_correct_captures.py::Apply.test_content_cr_before_the_terminator_survives` (outcome)
- `tests/test_correct_captures.py::Apply.test_backslash_pipe_in_a_quote_round_trips` (outcome)

## Allowed paths
- DESIGN.md
- plugins/gstack-execution/scripts/pstack_hooks.py
- plugins/gstack-execution/scripts/test_pstack_hooks.py
- plugins/gstack-execution/scripts/corrections.py
- plugins/gstack-execution/scripts/test_corrections.py
- plugins/gstack-execution/commands/correct.md
- plugins/gstack-execution/skills/gstack-execution/SKILL.md
- plugins/gstack-execution/README.md
- plugins/gstack-execution/.claude-plugin/plugin.json
- .claude-plugin/marketplace.json

## Spend cap
$50

## Provider budgets
- openrouter: $50

## Max calls
50

## Max items
4

## Max review rounds per item
3

## Stop conditions
- any goal test regresses
- a change reaches a hooks folder or any other CODEOWNERS path
- the marketplace's top-level version moves on the goal branch

## Pre-mortem
- the widened phrase list matches the two quoted prompts and nothing else Dorian says, so next time's correction is missed again
- propose matches an item to a row by a loose rule, so a new correction is reported as a repeat of an unrelated row, or a repeat is promoted as new
- apply appends a row that breaks the table's column count, so the next propose can't read it
- apply writes the feedback file but not the INDEX line, so the index and the table disagree
- the hook dedupes on text alone, so the same words from a second session are dropped
- the command doc names the script but the trigger row and README don't, so a reader never finds it

## Settled by the council

- Item 1 to 4, “brief-check entries the repository already answers”: How does the builder settle the brief-check entries that ask for text the repository already holds (goal_run.py, the goal branch and worktree, the carried script, GOAL.md Scenarios, propose and apply shapes, the drive root)? Settled: Jev (the gate has not passed, so Jev decides): expand the plan. PLAN.md carries the answers as bullets; where a bullet still leaves a reading open, the existing code and conventions decide, pinned in a test. (council line 063ba918bca9; typesafe-ai/jev: expand_plan; perplexity/pplx-decider-v1.2: code_and_conventions; openai/gpt-6-luna-decisions: code_and_conventions)
