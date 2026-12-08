# Goal run: correct-captures-corrections

- Outcome: running
- Approved in PR #481 by review 6232487603 at 64de0f9a6643, tree 1022a5899cc1
- Goal tests drafted by gpt, read by gemini
- Builder: claude/claude-fable-5-1
- Goal branch: goal/correct-captures-corrections from f87953c2a4a3
- Spend: $0 across {}; 0 counted calls

## Items

1. The prompt hook logs Dorian's corrections (existing script `plugins/gstack-execution/scripts/pstack_hooks.py`, run as `python3 pstack_hooks.py prompt` with the hook JSON on stdin: `prompt` holds the text, `session_id` the session, `cwd` the folder) - merged
2. Proposing and applying are code (new script `plugins/gstack-execution/scripts/corrections.py`, Python 3 standard library only, run as `python3 corrections.py <subcommand> ...`) - merged
3. Wiring (the files `plugins/gstack-execution/commands/correct.md`, `plugins/gstack-execution/skills/gstack-execution/SKILL.md`, `plugins/gstack-execution/README.md`, `plugins/gstack-execution/.claude-plugin/plugin.json` and `.claude-plugin/marketplace.json`; the Allowed paths are GOAL.md's list) - merged

## Goal tests at the last merged head

- `tests/test_correct_captures.py::Hook.test_dorians_corrections_are_logged` (outcome): passed
- `tests/test_correct_captures.py::Hook.test_plain_prompts_are_not_logged` (invariant): passed
- `tests/test_correct_captures.py::Propose.test_new_rule_is_promoted` (outcome): passed
- `tests/test_correct_captures.py::Propose.test_repeated_rule_is_a_build` (outcome): passed
- `tests/test_correct_captures.py::Propose.test_nothing_to_propose_prints_nothing` (invariant): passed
- `tests/test_correct_captures.py::Apply.test_promote_writes_feedback_index_and_row` (outcome): passed
- `tests/test_correct_captures.py::Apply.test_build_sets_planned_and_keeps_check` (outcome): passed
- `tests/test_correct_captures.py::Apply.test_never_overwrites_a_feedback_file_or_writes_an_em_dash` (invariant): passed

## Brief checks

- item 1: 5 entries
  - B1 ambiguous: “their run ids go in the item record”: settled, brief edited: run ids come from the run field of check_ledger.py's last JSON line; the lead reports them to goal_run.py merged
  - B2 unknown_tool: “push only after `goal_run.py may correct-captures-corrections --action vcs.push --resource goal/correct-captures-corrections` allows it”: settled, brief edited: full path of goal_run.py named, exit 0 allows, exit 1 denies and the builder stops and reports, exit 2 is a malformed call
  - B3 ambiguous: “the word `again` followed by a literal `?` as the last non-whitespace characters of the text”: settled, brief edited: again then the question mark immediately, only whitespace after it, word boundary before again, case-insensitive
  - B4 ambiguous: “a git worktree of `goal/correct-captures-corrections` (its fetched head) under `~/gstack-scratch/`”: settled, brief edited: worktree path ~/gstack-scratch/ccc-item-1 and the fetch and worktree add commands named
  - B5 ambiguous: “the hook prints nothing to stdout for a logged correction and exits 0”: settled, brief edited: stdout empty and exit 0 for a logged, a duplicate and a non-correction prompt, as today
- item 2: 7 entries
  - B1 ambiguous: “`build` finds the first row whose `rule` cell equals `<rule>` in the table as it is on disk before any proposal is applied, appends `; again <at>: "<quote>"` to its `source` cell”: settled, brief: two build lines for one rule append in order to the same row; build matches the table as on disk before the run
  - B2 ambiguous: “`promote | <rule> | <slug> | <quote> (<at>)` is printed for each item whose rule equals no row's `rule` cell, no index title and no frontmatter `name` of a feedback file the index links”: settled, brief: one promote per distinct rule, first item wins
  - B3 ambiguous: “a JSON list of objects with `rule` and `quote` (non-empty strings)”: settled, brief: whitespace-only is empty; control characters become one space
  - B4 ambiguous: “`description: <quote>`”: settled, brief: description is a YAML double-quoted string via json.dumps; add reads it back unquoted
  - B5 ambiguous: “`GitHub/Projects/_shared-memory/INDEX.md`”: settled, brief: index path on the Mac named, as an example only; tests use temporary copies
  - B6 ambiguous: “The hook is run as `python3 plugins/gstack-execution/scripts/pstack_hooks.py prompt` with JSON on stdin”: settled, brief: the hook line is item 1's; ignored for item 2
  - B7 ambiguous: “Commit on the worktree as `moxywolf-agent[bot] <331509232+moxywolf-agent[bot]@users.noreply.github.com>`”: settled, brief: git -c user.name and user.email on commit
- item 3: 7 entries
  - B1 ambiguous: “the first line of `plugins/gstack-execution/README.md` that holds the plugin's version after the word `Version` or `version` each move from their own value on `origin/main`”: settled, brief: the README's only change is the version-history entry; no README line holds the number
  - B2 ambiguous: “their run ids (the `id` field of the JSON line check_ledger.py prints last) are reported by the lead”: settled, brief: the lead reports run ids; the builder names them in its final report only
  - B3 ambiguous: “push only after `python3 plugins/gstack-execution/scripts/goal_run.py may correct-captures-corrections --action vcs.push --resource goal/correct-captures-corrections` allows it”: settled, brief: push HEAD to origin goal/correct-captures-corrections, no pull request, no item branch on the remote
  - B4 ambiguous: “GOAL_CANDIDATE=<checkout>”: settled, brief: the absolute path of the worktree
  - B5 unknown_tool: “`agent_token.py api POST repos/MoxyWolfLLC/Projects/pulls`”: settled, brief: agent_token.py is at plugins/gstack-execution/scripts/agent_token.py; api takes the JSON body on stdin with --data -, prints the response JSON, and the number is its number field; exec needs no extra flags
  - B6 unknown_tool: “`corrections.py apply --table docs/corrections.md --shared "<GitHub>/Projects/_shared-memory" --proposals <file>`”: settled, brief: apply prints each path it wrote one per line and exits 0; the command doc reads those paths to know what to commit under _shared-memory
  - B7 unknown_tool: “`drive_roots.py`”: settled, brief: only the placeholder is written; drive_roots.py is not run

## Digests and escalations

1. 2026-12-08T01:21:02+00:00 digest
   Item 1 merged
   Close calls: none
   Least sure of: the widened regex is a phrase list still; a correction phrased a fourth way is still missed, and only the marker is certain
   Against the brief: 1 of 3 items merged; 4 of 8 goal tests passing (tests/test_correct_captures.py::Apply.test_build_sets_planned_and_keeps_check, tests/test_correct_captures.py::Apply.test_promote_writes_feedback_index_and_row, tests/test_correct_captures.py::Propose.test_new_rule_is_promoted, tests/test_correct_captures.py::Propose.test_repeated_rule_is_a_build still failing); spend $0, 0 counted calls
2. 2026-12-08T01:33:12+00:00 digest
   Item 2 merged
   Close calls: none
   Least sure of: the table reader skips the first pipe line as the header; a table whose first pipe line isn't the header would misread
   Against the brief: 2 of 3 items merged; 8 of 8 goal tests passing; spend $0, 0 counted calls
3. 2026-12-08T01:35:32+00:00 digest
   Item 3 merged
   Close calls: none
   Least sure of: the command doc is prose an agent follows; nothing runs it end to end, so step 5's Projects release is checked only by the next real /correct run
   Against the brief: 3 of 3 items merged; 8 of 8 goal tests passing; spend $0, 0 counted calls

## Delivery

- final (PR #None into main)
  - merge: not merged
  - release record: not recorded
