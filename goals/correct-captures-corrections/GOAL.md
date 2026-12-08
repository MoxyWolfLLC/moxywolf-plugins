## Serves
Twentieth objective: trust before throughput

## Outcome
Dorian: "I think we need to fix /correct because I think we could easily have these same problems next time." (2026-12-07, 16:40 PT), then "draft it and build it" and "and merge it to production" (16:41 PT). The same problems: `/correct` ran on 13 corrections from one day and proposed nothing. The prompt hook logged none of them, because its phrase list doesn't match how Dorian corrects. The command had no field for the session's own corrections, so a correction with no feedback file yet couldn't become a row. And a correction given twice never became the build XE-051 says it belongs in. After this goal (DESIGN.md XE-060): the hook logs a correction phrased the way Dorian phrases one, and any prompt carrying `[correction]` or starting `/correct`; `corrections.py propose` reads an items file the agent writes from the session and the inbox and prints `add`, `promote` and `build` lines; `corrections.py apply` writes the feedback file, the INDEX line and the table row for a promotion, and sets a repeated rule's row to `planned` with its new sighting; `/correct` runs on those two commands. The command still builds no check.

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

## Allowed paths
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
40

## Max items
3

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

- Item 1 to 3, “brief-check entries the repository already answers”: How does the builder settle the 16 brief-check entries that ask for text the repository already holds (GOAL.md Scenarios, pstack_hooks.py invocation, agent_token.py exec and api, the _shared-memory path, correct.md step 4 today, the README entry format)? Settled: Follow the existing code, the existing correct.md text and the repository's conventions where they answer the entry; otherwise the simplest reading that keeps the item's outcome, pinned in a test. The builder reads GOAL.md, correct.md, agent_token.py and the README before building. (council line a98f2a21b25e; typesafe-ai/jev: code_and_conventions; perplexity/pplx-decider-v1.2: code_and_conventions; openai/gpt-6-luna-decisions: code_and_conventions)
- Item 3, “the date as `YYYY-MM-DD`”: Is the items file's `at` the date the correction was given, or the date /correct runs? Settled: The date the correction was given (Jev's answer; the gate hasn't passed, so Jev decides). Folded into PLAN.md item 3. (council line a98f2a21b25e; typesafe-ai/jev: correction_date; perplexity/pplx-decider-v1.2: run_date; openai/gpt-6-luna-decisions: run_date)
- Item 3, “merge it with `agent_token.py api PUT repos/MoxyWolfLLC/Projects/pulls/<n>/merge`”: Merge method for the Projects pull request? Settled: A merge commit, the call's default. Folded into PLAN.md item 3. (council line a98f2a21b25e; typesafe-ai/jev: merge; perplexity/pplx-decider-v1.2: squash; openai/gpt-6-luna-decisions: merge)
