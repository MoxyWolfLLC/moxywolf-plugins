## Serves
Fifth objective: session memory

## Outcome
In Dorian's words: "stop work getting stranded between the two Projects clones and get it working", "so that we don't have those problems again."

In practice: no change sits uncommitted in one Projects clone while sessions commit from the other, and when it happens anyway, the next session start or session end names it instead of leaving it for someone to trip over. On 2026-12-02 a `DESIGN-cki.md` mirror left uncommitted in the Drive clone and five UCF extractions left uncommitted in `~/GitHub/Projects` since 2026-11-19 each stopped a clone from updating, and `repo-sync` reported both to a status file nothing reads. The rules that cover this (commit what you write in the same turn, pull back after every push, check a commit's shape before pushing) are prose-only in `docs/corrections.md`; this goal makes them checks that run.

## Non-goals
- changing `plugins/gstack-execution/scripts/agent_token.py` or any other CODEOWNERS path (a guard inside it is a DESIGN.md amendment, not a goal)
- changing `~/.moxywolf/bin/repo-sync.sh`, which lives outside every repository
- committing, moving or deleting anyone's stranded work; naming it is the job, deciding what happens to it is Dorian's
- guarding a push run straight through `agent_token.py exec -- git push`

## Scenarios
- Given a file under the folder passed to `clone_census.py --folder` is modified or untracked in either of two clones, then `clone_census.py --strict` prints the file with the clone that holds it and exits 3
- Given a repo-sync status file holding `DIRTY`, `FF-FAIL`, `UNPUSHED` or `DIVERGED` lines, then `clone_census.py --status-file` prints each of those lines prefixed `repo-sync: `
- Given the same repository cloned under two roots passed with `--root`, then `clone_census.py` prints one `duplicate` line naming both clones
- Given a commit range that deletes a file, then `safe_push.py` exits 5, names the deleted file on stderr and pushes nothing
- Given a workspace clone with a local bare remote, then `mirror_design.py --push-with git` commits only the mirror file, the remote holds that commit, and the clone ends clean and level with the remote
- `clone_census.py` stashing, resetting, deleting, committing or overwriting anything in a clone it examines must never happen
- A clean clone being reported as anything but clean, or `clone_census.py --strict` exiting non-zero on clean clones, must never happen
- `agent_token.py --selftest` failing must never happen

## Goal tests
- `tests/test_no_stranded_work.py::NoStrandedWork.test_census_names_stranded_file_with_its_clone_and_exits_3` (outcome)
- `tests/test_no_stranded_work.py::NoStrandedWork.test_census_repeats_repo_sync_problem_lines` (outcome)
- `tests/test_no_stranded_work.py::NoStrandedWork.test_census_names_both_clones_of_one_origin` (outcome)
- `tests/test_no_stranded_work.py::NoStrandedWork.test_safe_push_refuses_a_range_that_deletes_a_file` (outcome)
- `tests/test_no_stranded_work.py::NoStrandedWork.test_mirror_commits_only_the_mirror_and_pulls_back` (outcome)
- `tests/test_no_stranded_work.py::NoStrandedWork.test_census_leaves_every_clone_unchanged` (outcome)
- `tests/test_no_stranded_work.py::NoStrandedWork.test_census_reports_clean_clones_clean_and_exits_0` (outcome)
- `tests/test_no_stranded_work.py::NoStrandedWork.test_agent_token_selftest_still_passes` (invariant)

## Allowed paths
- plugins/project-init/scripts/clone_census.py
- plugins/project-init/scripts/test_clone_census.py
- plugins/project-init/skills/session-start/SKILL.md
- plugins/project-init/skills/session-end/SKILL.md
- plugins/project-init/.claude-plugin/plugin.json
- plugins/gstack-execution/scripts/safe_push.py
- plugins/gstack-execution/scripts/test_safe_push.py
- plugins/gstack-execution/scripts/mirror_design.py
- plugins/gstack-execution/scripts/test_mirror_design.py
- plugins/gstack-execution/commands/gstack-build.md
- plugins/gstack-execution/.claude-plugin/plugin.json
- .claude-plugin/marketplace.json

## Spend cap
$8

## Provider budgets
- openrouter: $8

## Max calls
40

## Max items
6

## Max review rounds per item
2

## Stop conditions
- any goal test regresses
- spend reaches 80% of the cap
- a change reaches a hooks folder or any other CODEOWNERS path
- a change touches a path outside Allowed paths
- the marketplace's top-level version moves on the goal branch
- the repository reports a deployment environment other than goal-holdout; any deploy is Dorian's call

## Pre-mortem
- the census reads only `~/GitHub` and misses the Drive clone, so the 2026-12-02 case still passes unseen; the tests pass two roots, but the skills must pass both resolved GitHub folders too
- the census counts untracked files under the whole repository instead of the `--folder` given, so every session end in the shared Projects repo reports other projects' scratch as stranded and people learn to ignore it
- the census fetches to compute ahead/behind and so needs the network, or changes refs; the tests run with no network
- `safe_push.py` computes its range from a remote-tracking ref that a sparse or shallow clone lacks and passes an empty range as clean
- `safe_push.py` refuses deletions but not paths outside the caller's list, or the reverse
- `mirror_design.py` stages with `git add -A` or commits the whole index, carrying someone's unrelated staged change into the mirror commit
- the skill text says to run the census but the briefing or handoff never shows its lines, so the scripts pass while sessions behave as before
- a goal test calls the network or a real GitHub remote; every test uses local bare repositories in a temporary folder

## Settled by the council

- Item 2, “The block starts with the line `Stranded work:`, and every case writes under that one line (`none`, `no GitHub folder found`, a failure, or the census lines).”: Item 2 (/session-start Stranded work block): 'The block starts with the line `Stranded work:`, and every case writes under that one line.' Is the content on the same line as the header or beneath it? Settled: Single-line cases on the same line (`Stranded work: none`); multi-line content beneath the header (council line f1fd894ac9cf; typesafe-ai/jev: Single-line cases on the same line (`Stranded work: none`); multi-line content beneath the header; perplexity/pplx-decider-v1.2: Header line `Stranded work:` alone; every case's content on the lines beneath it (e.g. `none` on the next line); openai/gpt-6-luna-decisions: Header line `Stranded work:` alone; every case's content on the lines beneath it (e.g. `none` on the next line))
- Item 2, “Step 3b checks existence on the Mac in the same `start_process` command, with `test -d`.”: Item 2: how many Desktop Commander start_process calls does Step 3b use for drive_roots.py, the `test -d` existence checks and the census? Settled: One zsh -lc command that runs drive_roots.py, the test -d checks, the realpath dedupe and the census in sequence (council line f1fd894ac9cf; typesafe-ai/jev: One zsh -lc command that runs drive_roots.py, the test -d checks, the realpath dedupe and the census in sequence; perplexity/pplx-decider-v1.2: One zsh -lc command that runs drive_roots.py, the test -d checks, the realpath dedupe and the census in sequence; openai/gpt-6-luna-decisions: One zsh -lc command that runs drive_roots.py, the test -d checks, the realpath dedupe and the census in sequence)
- Item 2, “When both paths resolve to the same folder after `~` expansion and symlinks, Step 3b passes one.”: Item 2: when the drive_roots.py github path and ~/GitHub resolve to the same folder, which spelling is passed as --root, and how is resolution done? Settled: Pass the drive_roots.py github path; resolve both with `realpath` inside the same command (council line f1fd894ac9cf; typesafe-ai/jev: Pass the drive_roots.py github path; resolve both with `realpath` inside the same command; perplexity/pplx-decider-v1.2: Pass the drive_roots.py github path; resolve both with `realpath` inside the same command; openai/gpt-6-luna-decisions: Pass the drive_roots.py github path; resolve both with `realpath` inside the same command)
- Item 2, “Step 3b runs the census with a 120-second timeout and stderr redirected to a temporary file, so stdout and stderr stay apart. On a timeout Step 3b stops the process”: Item 2: how does Step 3b apply the 120-second census timeout and detect it? Settled: Use start_process's timeout_ms of 120000; when it returns still running, call force_terminate and report `census failed: timed out` (council line f1fd894ac9cf; typesafe-ai/jev: Use start_process's timeout_ms of 120000; when it returns still running, call force_terminate and report `census failed: timed out`; perplexity/pplx-decider-v1.2: Use start_process's timeout_ms of 120000; when it returns still running, call force_terminate and report `census failed: timed out`; openai/gpt-6-luna-decisions: Wrap the census in the command itself (`perl -e 'alarm 120; exec @ARGV'` or equivalent, no new dependency); exit 142 means timed out and is reported as `census failed: timed out`)
- Item 2, “the block shows `census failed: exit <code>` (or `census failed: could not start`) and the last 20 lines of stderr”: Items 2 and 3: which census failures read `could not start` and which read `exit <code>` when it runs through zsh -lc? Settled: `could not start` only when start_process itself fails to launch zsh; every exit code from zsh (127, 2, 128+N for a signal) reads `census failed: exit <code>` (council line f1fd894ac9cf; typesafe-ai/jev: `could not start` only when start_process itself fails to launch zsh; every exit code from zsh (127, 2, 128+N for a signal) reads `census failed: exit <code>`; perplexity/pplx-decider-v1.2: `could not start` for 126 and 127 (command not runnable/not found) as well as a launch failure; every other code reads `exit <code>`; openai/gpt-6-luna-decisions: `could not start` only when start_process itself fails to launch zsh; every exit code from zsh (127, 2, 128+N for a signal) reads `census failed: exit <code>`)
- Item 3, “right after a `git fetch origin`”: Item 3 (/session-end): if `git fetch origin` before the handoff push fails, what happens? Settled: Skip safe_push.py; the report says `handoff not pushed: fetch failed: exit <code>` with git's stderr; the handoff commit stays local (council line f1fd894ac9cf; typesafe-ai/jev: Skip safe_push.py; the report says `handoff not pushed: fetch failed: exit <code>` with git's stderr; the handoff commit stays local; perplexity/pplx-decider-v1.2: Skip safe_push.py; the report says `handoff not pushed: fetch failed: exit <code>` with git's stderr; the handoff commit stays local; openai/gpt-6-luna-decisions: Skip safe_push.py; the report says `handoff not pushed: fetch failed: exit <code>` with git's stderr; the handoff commit stays local)
- Item 3, “`<status code> <repository path> (<clone path>)`”: Item 3: in the handoff's `Uncommitted in a clone` list, how is the two-letter porcelain code written? Settled: Exactly as the census prints it, leading space included (e.g. ` M`, `??`), inside backticks so the space shows (council line f1fd894ac9cf; typesafe-ai/jev: Exactly as the census prints it, leading space included (e.g. ` M`, `??`), inside backticks so the space shows; perplexity/pplx-decider-v1.2: Trimmed of spaces (e.g. `M`, `??`); openai/gpt-6-luna-decisions: Exactly as the census prints it, leading space included (e.g. ` M`, `??`), inside backticks so the space shows)
- Item 3, “the report says `handoff not pushed: exit <code>`, with `safe_push.py`'s stderr on the lines after it, next to any census lines”: Item 3: placement of the push-failure lines in the report, and wording if safe_push.py cannot start at all. Settled: Push lines after the census lines; a launch failure reads `handoff not pushed: could not start` (council line f1fd894ac9cf; typesafe-ai/jev: Push lines after the census lines; a launch failure reads `handoff not pushed: could not start`; perplexity/pplx-decider-v1.2: Push lines after the census lines; a launch failure reads `handoff not pushed: could not start`; openai/gpt-6-luna-decisions: Push lines after the census lines; a launch failure reads `handoff not pushed: could not start`)
- Item 4, “The script resolves the top level with `git rev-parse --show-toplevel` and matches paths against it.”: Item 4 (safe_push.py): with DIR a subfolder of the work tree, are globs matched against paths relative to the top level, and where do git commands run? Settled: Globs match paths relative to the top level; git commands run with cwd set to the top level (council line f1fd894ac9cf; typesafe-ai/jev: Globs match paths relative to the top level; git commands run with cwd set to the top level; perplexity/pplx-decider-v1.2: Globs match paths relative to the top level; git commands run with cwd set to the top level; openai/gpt-6-luna-decisions: Globs match paths relative to the top level; git commands run with cwd set to the top level)
- Item 4, “Where these criteria leave output order or wording open (never a format an earlier item already fixed), the builder picks one form, and the tests this item adds pin it.”: Item 4: the shared rule says a builder may not choose 'a format an earlier item already fixed'. Item 4 has no earlier item. What does the rule mean for it? Settled: Nothing is pre-fixed for item 4; its own criteria are the only fixed formats, and the builder picks the rest and pins them with its tests (council line f1fd894ac9cf; typesafe-ai/jev: Nothing is pre-fixed for item 4; its own criteria are the only fixed formats, and the builder picks the rest and pins them with its tests; perplexity/pplx-decider-v1.2: Nothing is pre-fixed for item 4; its own criteria are the only fixed formats, and the builder picks the rest and pins them with its tests; openai/gpt-6-luna-decisions: Nothing is pre-fixed for item 4; its own criteria are the only fixed formats, and the builder picks the rest and pins them with its tests)
- Item 5, “The usage lines are the generic synopses above with each script's repository path (`plugins/gstack-execution/scripts/safe_push.py`, `plugins/gstack-execution/scripts/mirror_design.py`), with `REF`, `GLOB` and `<git push arguments>` left as placeholders for the push being made, and no `--push-with` (the default applies).”: Item 5 (gstack-build.md): in the usage lines, do FILE, DIR and PATH stay as placeholders? Settled: Fill FILE with DESIGN.md and DIR with the workspace clone path; keep the rest as placeholders (council line f1fd894ac9cf; typesafe-ai/jev: Fill FILE with DESIGN.md and DIR with the workspace clone path; keep the rest as placeholders; perplexity/pplx-decider-v1.2: All of REF, GLOB, FILE, DIR, PATH and <git push arguments> stay as placeholders; the text says what each is; openai/gpt-6-luna-decisions: All of REF, GLOB, FILE, DIR, PATH and <git push arguments> stay as placeholders; the text says what each is)
- Item 3, “`<status code> <repository path> (<clone path>)`”: Items 2 and 3: when a census line or stderr tail is shown in the briefing or handoff, is it shown verbatim in a code block or as plain text? Settled: Verbatim inside a fenced code block, so spacing and status codes survive (council line f1fd894ac9cf; typesafe-ai/jev: Verbatim inside a fenced code block, so spacing and status codes survive; perplexity/pplx-decider-v1.2: Verbatim inside a fenced code block, so spacing and status codes survive; openai/gpt-6-luna-decisions: Verbatim inside a fenced code block, so spacing and status codes survive)
