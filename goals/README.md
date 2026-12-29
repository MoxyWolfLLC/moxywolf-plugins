# Goals

Each goal is a folder, `goals/<id>/`, approved by Dorian in one pull request (DESIGN.md, eleventh objective, GO-001).

- `GOAL.md`, the goal brief. Its sections: Serves (the DESIGN.md objective it works under), Outcome, Non-goals, Scenarios, Goal tests, Allowed paths, Spend cap, Provider budgets, Max calls, Max items, Max review rounds per item, Stop conditions, Pre-mortem.
- `PLAN.md`, the items in run order, each with its own acceptance criteria.
- `tests/`, the goal tests, written by a model other than the builder.
- `holdout.sha256`, the hash of the holdout. The holdout itself stays out of the repository until the run finishes, when the finalize step carries it into `goal-runs/<id>/holdout.py` (GO-002.8).

Formats `goal_brief.py check` enforces:

- Serves: exactly one `##` objective heading from `main`'s DESIGN.md.
- Scenarios: `- ` bullets, at least one "Given …, then …" line and one "… must never happen" line.
- Goal tests: `- tests/<file>.py::<Class>.<method> (outcome)` or `(invariant)`, one per line, each naming a unittest method that exists. Each test file starts with `# drafted-by: <family>/<model>` (one family for all), and each test's docstring has a `Scenario:` line copied from the brief. A goal test never imports the candidate: it runs it as a separate program from the checkout in the `GOAL_CANDIDATE` environment variable (for example `subprocess.run([sys.executable, "-m", "tool"], cwd=os.environ["GOAL_CANDIDATE"])`) and checks what it prints or writes outside its checkout (give it a temporary folder for output). A test file that needs the repository to load is refused, and a test that opens anything in the candidate's checkout doesn't run. `goal_brief.py baseline goals/<id>` runs them against `origin/main`: outcome tests must fail there, invariant tests must pass.
- The goal pull request's description has a `## Plain-English reading` section covering every goal test and a `Read by: <family>/<model>` line, from a family other than the drafter's.
- Allowed paths: `- ` bullets of globs. `*` stays inside one folder; `**` spans folders, so it can always reach a protected `hooks/` folder and is refused. No glob may reach a `CODEOWNERS` path, even one that doesn't exist yet.
- Spend cap: `$5` or `5.00`. Provider budgets: `- <provider>: $<amount>`, each positive, summing to no more than the cap. Max items 1 to 10, Max review rounds per item 1 to 3, Max calls a whole number. No other notation.
- PLAN.md: an optional `# ` title, then `1. <item>` lines at column 0, each followed by at least one indented `- <acceptance criterion>`. Any other line is refused.
- Stops (GA-014): the approval of the goal is the instruction to merge it. A PLAN.md line that waits on Dorian ends `Stop: <production|erase|spend|protected|goal-change|acceptance|behavior>` or `Stop: his words "<quote>"`; `goal_new.py read` and `intake` refuse one that doesn't. On an approved plan, `his words` or a reason on a line about merging holds the goal's closed merges. `- Deletes: `path`, `path`` under an item names files already on the base that the goal removes. A plan with migrations needs a Non-goals line starting `production:`; `production: no production deployment, database, address or data` lets the reviewed migrations merge on the approval.
- holdout.sha256: one 64-character lowercase hex SHA-256.
- Base branch (optional, GO-034): one branch name on one line, the branch a local-mode goal works against. No section means `main`. Onboarded goal mode (`goal_run.py`) refuses any base other than `main`.

The check reads DESIGN.md and CODEOWNERS from `origin/main`, never the working tree, and refuses to run if it can't.

An approved goal never changes. `goal_brief.py verify` accepts only the approval of the pull request that adds `goals/<id>/`, so a changed goal is a new folder (for example `<id>-2`) with its own approval.

GO-011.9: a goal that failed its holdout or its whole-goal review is followed by `goals/<id>--s1/`, then `goals/<id>--s2/`. A successor keeps its predecessor's GOAL.md word for word except one paragraph added after the Outcome, starting `Succeeds <predecessor>:`; its plan, Scenarios, Goal tests, Pre-mortem and holdout may be new; every other section stays byte for byte, in the same order. `goal_successor.py check`, inside the required `tests` check, refuses one that changes anything else or touches a path outside its folder, and CODEOWNERS leaves those two names unowned, so a successor merges with no approving review. `goal_brief.py verify` accepts the root goal's approval for it. `--s3` is owned like any goal folder.

A brief only narrows the project charter. `plugins/gstack-execution/scripts/goal_brief.py check goals/<id>` refuses one that doesn't. This folder is a `CODEOWNERS` path, so nothing here changes without Dorian's approving review.
