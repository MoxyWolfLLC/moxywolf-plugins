## Serves
Eleventh objective: goal mode

## Outcome
Dorian: "I approve the goal. You have full authority to build this to production and merge to main." (2026-12-16, 07:43 MST), then "Let's go with ideas 1, 2, and 4. Hold writing idea 3 for a separate goal." (07:54 MST). The ideas come from the zazencodes software factory, taken as ideas only, with none of its GPLv3 code or text. After this goal: `goal_run.py start` refuses a new run while 3 goal runs are in progress, and starting a goal version `<id>-<n>` closes the open run pull requests of its earlier versions with a comment naming the new one, never deleting a branch (DESIGN.md GO-031); `repo_gates.py ready` reads the base's ruleset and names every required check that is missing, pending or failed at a head, so merge-ready means every required check passed (GO-032); and a run records how many ledger lines it had when each item merged, so `goal_run.py spend` and the run record give what each item spent from the ledger goal_spend.py already writes (GO-033).

## Non-goals
- reviewers or reviewer models chosen by risk (held for its own goal)
- reading Claude Code transcripts for cost
- an issue queue, an intake model per issue or a dashboard
- any merge by the agent outside the existing gates, or any use of the main-gate bypass
- copying any code or text from the zazencodes factory repository
- editing any CODEOWNERS path, including goal_guard.py, goal_spend.py and run_all_tests.py

## Scenarios
- Given a run folder holding three runs with no outcome, then `goal_run.py runs` names the three and exits 3
- Given a run folder holding two runs with no outcome and one that ended, then `goal_run.py runs` names the two and exits 0
- Given open pull requests from `goal/demo`, `goal/demo-2` and `goal/other` into main and a closed one from `goal/demo-3`, then `goal_run.py superseded demo-4` lists only the first two
- Given a ruleset requiring tests and goal-tests and a head where tests passed and goal-tests never started, then `repo_gates.py ready` names goal-tests as missing and exits 1
- Given a ruleset requiring tests and goal-tests and a head where both passed, then `repo_gates.py ready` exits 0
- Given a run whose item 1 merged after two ledger lines and item 2 after five, then `goal_run.py spend` gives item 1 the first two lines' cost and item 2 the next three
- Given a run folder with no run of a goal, then `goal_run.py next` for it refuses with `no run of <id>`
- A run pull request of a goal that isn't an earlier version being closed must never happen
- A required check reported as passed when it never started must never happen

## Goal tests
- `tests/test_factory_ideas.py::RunCap.test_three_in_progress_exits_3` (outcome)
- `tests/test_factory_ideas.py::RunCap.test_ended_runs_are_not_counted` (outcome)
- `tests/test_factory_ideas.py::Supersede.test_only_earlier_versions_open_prs_are_listed` (outcome)
- `tests/test_factory_ideas.py::Ready.test_never_started_check_is_missing` (outcome)
- `tests/test_factory_ideas.py::Ready.test_all_required_passed_exits_0` (outcome)
- `tests/test_factory_ideas.py::Spend.test_spend_is_split_by_item` (outcome)
- `tests/test_factory_ideas.py::Unchanged.test_missing_run_still_refused` (invariant)

## Allowed paths
- DESIGN.md
- plugins/gstack-execution/scripts/goal_run.py
- plugins/gstack-execution/scripts/test_goal_run.py
- plugins/gstack-execution/scripts/repo_gates.py
- plugins/gstack-execution/scripts/test_repo_gates.py
- plugins/gstack-execution/commands/gstack-goal.md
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
3

## Max review rounds per item
3

## Stop conditions
- any goal test regresses
- a change reaches a hooks folder or any other CODEOWNERS path
- the marketplace's top-level version moves on the goal branch
- closing any pull request other than an earlier version's open run pull request

## Pre-mortem
- the cap counts a crashed run with no outcome forever, so goals stop starting until someone ends it by hand
- `superseded` matches on a prefix, so starting `demo-4` closes `demo-tools`'s run pull request
- a goal id that ends in a number but isn't a version, such as `pilot-1`, is read as version 1 of `pilot`
- `ready` reads a check that passed on an earlier head as passed at this head
- `ready` treats an empty ruleset as nothing required and exits 0 on a branch that is in fact unprotected
- the spend split is computed from a ledger line count taken after the merge's own review calls, so calls land on the wrong item
- start closes the earlier pull requests before its own checks pass, so a refused start still closes them

## Settled by the council

- Item 1, “`goal_run.py start` refuses with exit 1 and `REFUSED: 3 goal runs are in progress: <ids>`”: The brief never says how `start` is invoked: its arguments, how it receives the goal id, or what its existing fetch, verify and write steps are. I need the current `goal_run.py` CLI and the start flow to place the cap check and the PR closing correctly. Settled: Follow the existing code, DESIGN.md's item format and the repository's conventions, pinned in a test (the same kind of question earlier goals' councils settled). (council line ab61977eaa68; typesafe-ai/jev: code_and_conventions; perplexity/pplx-decider-v1.2: code_and_conventions; openai/gpt-6-luna-decisions: code_and_conventions)
- Item 1, “as the other subcommands do”: What are the other subcommands, and what exactly is their existing REFUSED output and exit-code convention (stdout vs stderr, wording for an unset GSTACK_GOAL_RUN_DIR)? Settled: Follow the existing code, DESIGN.md's item format and the repository's conventions, pinned in a test (the same kind of question earlier goals' councils settled). (council line ab61977eaa68; typesafe-ai/jev: code_and_conventions; perplexity/pplx-decider-v1.2: code_and_conventions; openai/gpt-6-luna-decisions: code_and_conventions)
- Item 1, “through the GitHub REST API with the run's own token”: Which token is 'the run's own token', and where does it come from (env var, state, config)? Which repository (owner/name) does start talk to, and how is it determined? Is there an existing HTTP helper or client to reuse, or do I write one? Settled: Follow the existing code, DESIGN.md's item format and the repository's conventions, pinned in a test (the same kind of question earlier goals' councils settled). (council line ab61977eaa68; typesafe-ai/jev: code_and_conventions; perplexity/pplx-decider-v1.2: code_and_conventions; openai/gpt-6-luna-decisions: code_and_conventions)
- Item 1, “Add GO-031 to DESIGN.md under the eleventh objective, with its spec, complexity, links and acceptance criteria.”: What is the DESIGN.md entry format: how are objectives and items laid out, what scale does 'complexity' use, and what 'links' should point to? I would need an example entry. Settled: Follow the existing code, DESIGN.md's item format and the repository's conventions, pinned in a test (the same kind of question earlier goals' councils settled). (council line ab61977eaa68; typesafe-ai/jev: code_and_conventions; perplexity/pplx-decider-v1.2: code_and_conventions; openai/gpt-6-luna-decisions: code_and_conventions)
- Item 1, “Each test is seen failing first.”: Which test runner and command does the repo use for `test_goal_run.py` (pytest, unittest)? Also, how is 'seen failing first' to be evidenced? Settled: Follow the existing code, DESIGN.md's item format and the repository's conventions, pinned in a test (the same kind of question earlier goals' councils settled). (council line ab61977eaa68; typesafe-ai/jev: code_and_conventions; perplexity/pplx-decider-v1.2: code_and_conventions; openai/gpt-6-luna-decisions: code_and_conventions)
- Item 1, “page by page”: What page size (per_page) should be used, and what ends the pagination: an empty page, a short page, or the Link header? Should the request filter with base=main and state=open server-side? Settled: Follow the existing code, DESIGN.md's item format and the repository's conventions, pinned in a test (the same kind of question earlier goals' councils settled). (council line ab61977eaa68; typesafe-ai/jev: code_and_conventions; perplexity/pplx-decider-v1.2: code_and_conventions; openai/gpt-6-luna-decisions: code_and_conventions)
- Item 2, “Add GO-032 to DESIGN.md under the eleventh objective.”: What exactly should the GO-032 entry say, and in what format? How is the eleventh objective identified in DESIGN.md, and do I copy the style of the neighbouring GO entries? Settled: Follow the existing code, DESIGN.md's item format and the repository's conventions, pinned in a test (the same kind of question earlier goals' councils settled). (council line ab61977eaa68; typesafe-ai/jev: code_and_conventions; perplexity/pplx-decider-v1.2: code_and_conventions; openai/gpt-6-luna-decisions: code_and_conventions)
- Item 2, “A commit status maps to a check run: its context is the name, `success` is completed with conclusion success, `pending` is in progress, and `failure` or `error` is completed with that conclusion.”: Does this mapping apply only to statuses fetched from the API, or also to entries in a --checks file? Should the file be assumed to already be in {name,status,conclusion} form? Which API endpoints are used for check runs and for statuses, and how are paginated results handled? Settled: Follow the existing code, DESIGN.md's item format and the repository's conventions, pinned in a test (the same kind of question earlier goals' councils settled). (council line ab61977eaa68; typesafe-ai/jev: code_and_conventions; perplexity/pplx-decider-v1.2: code_and_conventions; openai/gpt-6-luna-decisions: code_and_conventions)
- Item 2, “`check` prints `required (ruleset): <contexts>` where it printed the classic list”: How are the contexts joined (comma, space, one per line)? Is it the same separator the classic list uses? Does ruleset order apply here, and are duplicates removed? Settled: Follow the existing code, DESIGN.md's item format and the repository's conventions, pinned in a test (the same kind of question earlier goals' councils settled). (council line ab61977eaa68; typesafe-ai/jev: code_and_conventions; perplexity/pplx-decider-v1.2: code_and_conventions; openai/gpt-6-luna-decisions: code_and_conventions)
- Item 2, “`repo_gates.py ready --repo <path> --branch <base> --head <sha> [--rules <file>] [--checks <file>]`”: I haven't seen repo_gates.py. Where does it live, how is it structured, and how does it call the GitHub API (gh CLI, urllib, a token)? What does its existing `check` subcommand do and how is it tested? Settled: Follow the existing code, DESIGN.md's item format and the repository's conventions, pinned in a test (the same kind of question earlier goals' councils settled). (council line ab61977eaa68; typesafe-ai/jev: code_and_conventions; perplexity/pplx-decider-v1.2: code_and_conventions; openai/gpt-6-luna-decisions: code_and_conventions)
- Item 2, “The repository's owner and name come from the checkout's origin, as `check` already reads them.”: Which existing function or helper in repo_gates.py parses owner and name from origin, and can `ready` reuse it? How does it handle --repo <path>? Settled: Follow the existing code, DESIGN.md's item format and the repository's conventions, pinned in a test (the same kind of question earlier goals' councils settled). (council line ab61977eaa68; typesafe-ai/jev: code_and_conventions; perplexity/pplx-decider-v1.2: code_and_conventions; openai/gpt-6-luna-decisions: code_and_conventions)
- Item 2, “run_all_tests.py, unedited, discovers it.”: What is run_all_tests.py's discovery rule (file name pattern, directory, unittest vs pytest)? Where must test_repo_gates.py be placed, and which test framework should it use? Settled: Follow the existing code, DESIGN.md's item format and the repository's conventions, pinned in a test (the same kind of question earlier goals' councils settled). (council line ab61977eaa68; typesafe-ai/jev: code_and_conventions; perplexity/pplx-decider-v1.2: code_and_conventions; openai/gpt-6-luna-decisions: code_and_conventions)
- Item 3, “`goal_run.py merged` records in that item's result `spend_lines`”: How do I run `goal_run.py merged`: what arguments does it take, where does it store item results, and what does a result look like? Where is spend.jsonl, and how is it found for a run? Settled: Follow the existing code, DESIGN.md's item format and the repository's conventions, pinned in a test (the same kind of question earlier goals' councils settled). (council line ab61977eaa68; typesafe-ai/jev: code_and_conventions; perplexity/pplx-decider-v1.2: code_and_conventions; openai/gpt-6-luna-decisions: code_and_conventions)
- Item 3, “`goal_run.py record` includes the same object under `spend_by_item`.”: What does `goal_run.py record` do, what does it output or write, and how is it invoked? What should it do when `spend` would refuse, for example when there is no ledger or a line is malformed: refuse, omit `spend_by_item`, or put an error in it? Settled: Follow the existing code, DESIGN.md's item format and the repository's conventions, pinned in a test (the same kind of question earlier goals' councils settled). (council line ab61977eaa68; typesafe-ai/jev: code_and_conventions; perplexity/pplx-decider-v1.2: code_and_conventions; openai/gpt-6-luna-decisions: code_and_conventions)
- Item 3, “names `goal_run.py runs`, `superseded` and `spend`”: What do `goal_run.py runs` and `superseded` do? I need to know their purpose and syntax to document them correctly. Settled: Follow the existing code, DESIGN.md's item format and the repository's conventions, pinned in a test (the same kind of question earlier goals' councils settled). (council line ab61977eaa68; typesafe-ai/jev: code_and_conventions; perplexity/pplx-decider-v1.2: code_and_conventions; openai/gpt-6-luna-decisions: code_and_conventions)
- Item 3, “commands/gstack-goal.md names `goal_run.py runs`, `superseded` and `spend` where the run starts and ends.”: Which exact places in commands/gstack-goal.md count as where the run starts and ends? Which command goes in which place, and what wording is wanted? Settled: Follow the existing code, DESIGN.md's item format and the repository's conventions, pinned in a test (the same kind of question earlier goals' councils settled). (council line ab61977eaa68; typesafe-ai/jev: code_and_conventions; perplexity/pplx-decider-v1.2: code_and_conventions; openai/gpt-6-luna-decisions: code_and_conventions)
- Item 3, “Add GO-033 to DESIGN.md under the eleventh objective.”: What should the GO-033 entry contain, and in what format? How is the eleventh objective identified in DESIGN.md? Settled: Follow the existing code, DESIGN.md's item format and the repository's conventions, pinned in a test (the same kind of question earlier goals' councils settled). (council line ab61977eaa68; typesafe-ai/jev: code_and_conventions; perplexity/pplx-decider-v1.2: code_and_conventions; openai/gpt-6-luna-decisions: code_and_conventions)
- Item 3, “README.md's version history gains one entry for GO-031 to GO-033.”: What version number and wording should the entry have? Where does it go, and how does it relate to the plugin.json bump? Settled: Follow the existing code, DESIGN.md's item format and the repository's conventions, pinned in a test (the same kind of question earlier goals' councils settled). (council line ab61977eaa68; typesafe-ai/jev: code_and_conventions; perplexity/pplx-decider-v1.2: code_and_conventions; openai/gpt-6-luna-decisions: code_and_conventions)
- Item 3, “plugin.json and the marketplace entry for gstack-execution move up one minor version, once, in this item.”: What are the file paths, and what are the current versions? Does 'once' mean exactly one minor bump even though the entry covers GO-031 to GO-033, or that the bump must not repeat if the file is already bumped? Settled: Follow the existing code, DESIGN.md's item format and the repository's conventions, pinned in a test (the same kind of question earlier goals' councils settled). (council line ab61977eaa68; typesafe-ai/jev: code_and_conventions; perplexity/pplx-decider-v1.2: code_and_conventions; openai/gpt-6-luna-decisions: code_and_conventions)
