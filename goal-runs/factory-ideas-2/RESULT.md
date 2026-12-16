# Goal run: factory-ideas-2

- Outcome: running
- Approved in PR #529 by review 6374957722 at 658e10dc006b, tree c5996a35e88e
- Goal tests drafted by gpt, read by gemini
- Builder: claude/claude-opus-5-5
- Goal branch: goal/factory-ideas-2 from 80201a3ccc84
- Spend: $0 across {}; 0 counted calls

## Items

1. Cap the goal runs in progress and close a superseded version's run pull requests (GO-031) - merged
2. Read merge-ready from the base's ruleset (GO-032) - merged
3. Split a run's spend by item (GO-033) - merged

## Goal tests at the last merged head

- `tests/test_factory_ideas.py::RunCap.test_three_in_progress_exits_3` (outcome): passed
- `tests/test_factory_ideas.py::RunCap.test_ended_runs_are_not_counted` (outcome): passed
- `tests/test_factory_ideas.py::Supersede.test_only_earlier_versions_open_prs_are_listed` (outcome): passed
- `tests/test_factory_ideas.py::Ready.test_never_started_check_is_missing` (outcome): passed
- `tests/test_factory_ideas.py::Ready.test_all_required_passed_exits_0` (outcome): passed
- `tests/test_factory_ideas.py::Spend.test_spend_is_split_by_item` (outcome): passed
- `tests/test_factory_ideas.py::Unchanged.test_missing_run_still_refused` (invariant): passed

## Brief checks

- item 1: 7 entries
  - B1 ambiguous: “GSTACK_PEER_REVIEW_DIR=<the vault peer-reviews folder>”: settled, the folder is $GSTACK_PEER_REVIEW_DIR from ~/gstack-work/go029-env.sh, the vault's MW Plugins peer-reviews folder
  - B2 ambiguous: “a callable `close_pr(n, body)` that comments then closes”: settled, carried commit b0cb6fbd and brief section Carrying the first draft (council line 8b8e7828d705): body is the comment text; close_pr raises, and the reason is the exception's text
  - B3 ambiguous: “Each test is seen failing first.”: settled, carried commit b0cb6fbd and brief section Carrying the first draft (council line 8b8e7828d705): the tests were seen failing in the first draft before b0cb6fbd's code was added; carried tests are re-run, not re-reverted
  - B4 ambiguous: “Acceptance criteria restate this item's bullets.”: settled, carried commit b0cb6fbd and brief section Carrying the first draft (council line 8b8e7828d705): behavioural criteria only, as GO-031 in b0cb6fbd
  - B5 ambiguous: “An entry in GSTACK_GOAL_RUN_DIR that isn't a folder, or a folder with no state.json, is skipped.”: settled, carried commit b0cb6fbd and brief section Carrying the first draft (council line 8b8e7828d705): a missing run folder is zero runs; files are read in sorted order and the first unreadable one is named
  - B6 ambiguous: “posts on each one `superseded` lists the comment `Superseded by goal <id>.` and then closes it It never deletes a branch.”: settled, comment, then close, in ascending order (PLAN.md's next bullet)
  - B7 ambiguous: “REFUSED: can't read the open pull requests: <reason>”: settled, carried commit b0cb6fbd and brief section Carrying the first draft (council line 8b8e7828d705): the exception's text, for a failure on any page
- item 2: 7 entries
  - B1 unknown_tool: “through check_ledger.py”: settled, answered by the carried commit and the repository (council line 8b8e7828d705, a citation only): check_ledger.py run --repo <path> -- <argv>, exit code is the command's; the suite command and env -i values are in fi2-build.sh; the carried DESIGN entry stays unless a criterion disagrees; carried tests keep the first draft's failing-first evidence; spend.jsonl is GSTACK_GOAL_RUN_DIR/<id>/spend.jsonl, which goal_spend.py writes during a run's model calls only
  - B2 unknown_tool: “(council line 8b8e7828d705)”: settled, answered by the carried commit and the repository (council line 8b8e7828d705, a citation only): check_ledger.py run --repo <path> -- <argv>, exit code is the command's; the suite command and env -i values are in fi2-build.sh; the carried DESIGN entry stays unless a criterion disagrees; carried tests keep the first draft's failing-first evidence; spend.jsonl is GSTACK_GOAL_RUN_DIR/<id>/spend.jsonl, which goal_spend.py writes during a run's model calls only
  - B3 ambiguous: “the most recently completed one decides: the API's newest”: settled, answered by the carried commit and the repository (council line 8b8e7828d705, a citation only): check_ledger.py run --repo <path> -- <argv>, exit code is the command's; the suite command and env -i values are in fi2-build.sh; the carried DESIGN entry stays unless a criterion disagrees; carried tests keep the first draft's failing-first evidence; spend.jsonl is GSTACK_GOAL_RUN_DIR/<id>/spend.jsonl, which goal_spend.py writes during a run's model calls only
  - B4 ambiguous: “When classic protection and a ruleset both apply, the required list is both, each context once.”: settled, answered by the carried commit and the repository (council line 8b8e7828d705, a citation only): check_ledger.py run --repo <path> -- <argv>, exit code is the command's; the suite command and env -i values are in fi2-build.sh; the carried DESIGN entry stays unless a criterion disagrees; carried tests keep the first draft's failing-first evidence; spend.jsonl is GSTACK_GOAL_RUN_DIR/<id>/spend.jsonl, which goal_spend.py writes during a run's model calls only
  - B5 ambiguous: “and 2 with `cannot read <what>` on stderr when the rules or checks can't be read”: settled, answered by the carried commit and the repository (council line 8b8e7828d705, a citation only): check_ledger.py run --repo <path> -- <argv>, exit code is the command's; the suite command and env -i values are in fi2-build.sh; the carried DESIGN entry stays unless a criterion disagrees; carried tests keep the first draft's failing-first evidence; spend.jsonl is GSTACK_GOAL_RUN_DIR/<id>/spend.jsonl, which goal_spend.py writes during a run's model calls only
  - B6 ambiguous: “Add GO-032 to DESIGN.md under the eleventh objective.”: settled, answered by the carried commit and the repository (council line 8b8e7828d705, a citation only): check_ledger.py run --repo <path> -- <argv>, exit code is the command's; the suite command and env -i values are in fi2-build.sh; the carried DESIGN entry stays unless a criterion disagrees; carried tests keep the first draft's failing-first evidence; spend.jsonl is GSTACK_GOAL_RUN_DIR/<id>/spend.jsonl, which goal_spend.py writes during a run's model calls only
  - B7 ambiguous: “New `test_repo_gates.py` covers passed, failed, pending, missing, no required checks, an unreadable rules file, and `check` falling back to the ruleset. Each test is seen failing first.”: settled, answered by the carried commit and the repository (council line 8b8e7828d705, a citation only): check_ledger.py run --repo <path> -- <argv>, exit code is the command's; the suite command and env -i values are in fi2-build.sh; the carried DESIGN entry stays unless a criterion disagrees; carried tests keep the first draft's failing-first evidence; spend.jsonl is GSTACK_GOAL_RUN_DIR/<id>/spend.jsonl, which goal_spend.py writes during a run's model calls only
- item 3: 12 entries
  - B1 ambiguous: “commands/gstack-goal.md names `goal_run.py runs`, `superseded` and `spend` where the run starts and ends.”: settled, answered by the carried commit and the repository (council line 8b8e7828d705, a citation only): check_ledger.py run --repo <path> -- <argv>, exit code is the command's; the suite command and env -i values are in fi2-build.sh; the carried DESIGN entry stays unless a criterion disagrees; carried tests keep the first draft's failing-first evidence; spend.jsonl is GSTACK_GOAL_RUN_DIR/<id>/spend.jsonl, which goal_spend.py writes during a run's model calls only
  - B2 ambiguous: “`goal_run.py merged` records in that item's result `spend_lines`: the number of lines spend.jsonl holds when merged runs.”: settled, answered by the carried commit and the repository (council line 8b8e7828d705, a citation only): check_ledger.py run --repo <path> -- <argv>, exit code is the command's; the suite command and env -i values are in fi2-build.sh; the carried DESIGN entry stays unless a criterion disagrees; carried tests keep the first draft's failing-first evidence; spend.jsonl is GSTACK_GOAL_RUN_DIR/<id>/spend.jsonl, which goal_spend.py writes during a run's model calls only
  - B3 ambiguous: “`goal_run.py record` includes the same object under `spend_by_item`.”: settled, answered by the carried commit and the repository (council line 8b8e7828d705, a citation only): check_ledger.py run --repo <path> -- <argv>, exit code is the command's; the suite command and env -i values are in fi2-build.sh; the carried DESIGN entry stays unless a criterion disagrees; carried tests keep the first draft's failing-first evidence; spend.jsonl is GSTACK_GOAL_RUN_DIR/<id>/spend.jsonl, which goal_spend.py writes during a run's model calls only
  - B4 ambiguous: “That old item gets no entry in `items`.”: settled, answered by the carried commit and the repository (council line 8b8e7828d705, a citation only): check_ledger.py run --repo <path> -- <argv>, exit code is the command's; the suite command and env -i values are in fi2-build.sh; the carried DESIGN entry stays unless a criterion disagrees; carried tests keep the first draft's failing-first evidence; spend.jsonl is GSTACK_GOAL_RUN_DIR/<id>/spend.jsonl, which goal_spend.py writes during a run's model calls only
  - B5 ambiguous: “`spend_lines` that goes down from one result to the next makes `spend` refuse.”: settled, answered by the carried commit and the repository (council line 8b8e7828d705, a citation only): check_ledger.py run --repo <path> -- <argv>, exit code is the command's; the suite command and env -i values are in fi2-build.sh; the carried DESIGN entry stays unless a criterion disagrees; carried tests keep the first draft's failing-first evidence; spend.jsonl is GSTACK_GOAL_RUN_DIR/<id>/spend.jsonl, which goal_spend.py writes during a run's model calls only
  - B6 ambiguous: “plugin.json and the marketplace entry for gstack-execution move up one minor version, once, in this item.”: settled, answered by the carried commit and the repository (council line 8b8e7828d705, a citation only): check_ledger.py run --repo <path> -- <argv>, exit code is the command's; the suite command and env -i values are in fi2-build.sh; the carried DESIGN entry stays unless a criterion disagrees; carried tests keep the first draft's failing-first evidence; spend.jsonl is GSTACK_GOAL_RUN_DIR/<id>/spend.jsonl, which goal_spend.py writes during a run's model calls only
  - B7 ambiguous: “Add GO-033 to DESIGN.md under the eleventh objective.”: settled, answered by the carried commit and the repository (council line 8b8e7828d705, a citation only): check_ledger.py run --repo <path> -- <argv>, exit code is the command's; the suite command and env -i values are in fi2-build.sh; the carried DESIGN entry stays unless a criterion disagrees; carried tests keep the first draft's failing-first evidence; spend.jsonl is GSTACK_GOAL_RUN_DIR/<id>/spend.jsonl, which goal_spend.py writes during a run's model calls only
  - B8 ambiguous: “Each test is seen failing first.”: settled, answered by the carried commit and the repository (council line 8b8e7828d705, a citation only): check_ledger.py run --repo <path> -- <argv>, exit code is the command's; the suite command and env -i values are in fi2-build.sh; the carried DESIGN entry stays unless a criterion disagrees; carried tests keep the first draft's failing-first evidence; spend.jsonl is GSTACK_GOAL_RUN_DIR/<id>/spend.jsonl, which goal_spend.py writes during a run's model calls only
  - B9 ambiguous: “where the carried code and a criterion disagree, the criterion wins, pinned in a test (council line 8b8e7828d705)”: settled, answered by the carried commit and the repository (council line 8b8e7828d705, a citation only): check_ledger.py run --repo <path> -- <argv>, exit code is the command's; the suite command and env -i values are in fi2-build.sh; the carried DESIGN entry stays unless a criterion disagrees; carried tests keep the first draft's failing-first evidence; spend.jsonl is GSTACK_GOAL_RUN_DIR/<id>/spend.jsonl, which goal_spend.py writes during a run's model calls only
  - B10 unknown_tool: “through check_ledger.py”: settled, answered by the carried commit and the repository (council line 8b8e7828d705, a citation only): check_ledger.py run --repo <path> -- <argv>, exit code is the command's; the suite command and env -i values are in fi2-build.sh; the carried DESIGN entry stays unless a criterion disagrees; carried tests keep the first draft's failing-first evidence; spend.jsonl is GSTACK_GOAL_RUN_DIR/<id>/spend.jsonl, which goal_spend.py writes during a run's model calls only
  - B11 unknown_tool: “GSTACK_PEER_REVIEW_DIR (the vault's MW Plugins peer-reviews folder, from ~/gstack-work/go029-env.sh)”: settled, answered by the carried commit and the repository (council line 8b8e7828d705, a citation only): check_ledger.py run --repo <path> -- <argv>, exit code is the command's; the suite command and env -i values are in fi2-build.sh; the carried DESIGN entry stays unless a criterion disagrees; carried tests keep the first draft's failing-first evidence; spend.jsonl is GSTACK_GOAL_RUN_DIR/<id>/spend.jsonl, which goal_spend.py writes during a run's model calls only
  - B12 unknown_tool: “`goal_run.py runs`, `superseded` and `spend`”: settled, answered by the carried commit and the repository (council line 8b8e7828d705, a citation only): check_ledger.py run --repo <path> -- <argv>, exit code is the command's; the suite command and env -i values are in fi2-build.sh; the carried DESIGN entry stays unless a criterion disagrees; carried tests keep the first draft's failing-first evidence; spend.jsonl is GSTACK_GOAL_RUN_DIR/<id>/spend.jsonl, which goal_spend.py writes during a run's model calls only

## Digests and escalations

1. 2026-12-16T16:07:36+00:00 digest
   Item 1 merged
   Close calls: none
   Least sure of: the cap counts a crashed run with no outcome until someone stops it
   Against the brief: 1 of 3 items merged; 4 of 7 goal tests passing (tests/test_factory_ideas.py::Ready.test_all_required_passed_exits_0, tests/test_factory_ideas.py::Ready.test_never_started_check_is_missing, tests/test_factory_ideas.py::Spend.test_spend_is_split_by_item still failing); spend $0, 0 counted calls
2. 2026-12-16T16:13:59+00:00 digest
   Item 2 merged
   Close calls: none
   Least sure of: a check run and a commit status sharing a name are ordered statuses after runs
   Against the brief: 2 of 3 items merged; 6 of 7 goal tests passing (tests/test_factory_ideas.py::Spend.test_spend_is_split_by_item still failing); spend $0, 0 counted calls
3. 2026-12-16T16:18:55+00:00 digest
   Item 3 merged
   Close calls: none
   Least sure of: an item merged twice sums both ranges under its number
   Against the brief: 3 of 3 items merged; 7 of 7 goal tests passing; spend $0, 0 counted calls

## Delivery

- final (PR #None into main)
  - merge: not merged
  - release record: not recorded
