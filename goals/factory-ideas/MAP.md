# Map: factory-ideas

## Destination
gstack holds four ideas from the zazencodes software factory as our own code: a concurrency cap the goal runner enforces in code, and a new goal version closing its earlier versions' run PRs; one gate that runs main's copy of the checks before any reviewer and reads the base's ruleset; reviewer models routed by risk from one table; and a cost per job from the subagent transcripts. Nothing merges on its own, and nothing uses the bypass.

## Decisions so far
- T1: no limit on goals running at once exists; one run per goal id and swarm width are already enforced in code, so the cap is a new cross-goal check in goal_run.py start
- T2: a version is `<id>-<n>`, its run PR is the open PR whose head is `goal/<id>` into main, so supersede is a close-and-comment in goal_run.py start
- T3: goal_guard.py is a CODEOWNERS path and stays as is; repo_gates.py reads classic protection only, and the app token can read `rules/branches/main`
- T4: protected paths are already enforced by goal-envelope and CODEOWNERS; the required checks on main are tests, goal-envelope, goal-tests and goal-holdout
- T5: peer review picks cross-vendor reviewers above model floors (XE-013), so a Haiku tier by risk would break the floors
- T6: goal_spend.py, a CODEOWNERS path, already ledgers metered reviewer cost; the factory's own docs say the transcript format isn't a documented interface

## Not yet specified
- F1: how a later goal adds an issue queue in front of the runner (the factory's intake), if ever

## Out of scope
- copying any code or text from the factory repository (GPLv3)
- an approver that merges by itself, and any use of the main-gate bypass
- a Fable intake per issue, a GitHub issue queue, and the factory's dashboard
- deploys of any kind
- editing any CODEOWNERS path, including goal_guard.py, goal_spend.py and run_all_tests.py

## Tickets
### T1 – Where the runner starts work and tracks running goals
Type: research
Decides: which file and function the concurrency cap and the supersede step live in, and where the cap of 3 is written today
Status: resolved
Resolution: goal_run.py start refuses a second run of the same goal id and swarm.py caps width (WIDTH_CAP 10, three with a Hard cap). Nothing counts runs across goals. The cap of 3 in text is GO-028's research-helper cap in commands/gstack-goal-new.md, an agent rule, not a run cap.

### T2 – How a goal version and its run PR are found
Type: research
Decides: how the runner knows `<id>-N` replaces `<id>-(N-1)` and which open PR is that version's run PR
Status: resolved
Resolution: versions are named `<id>-<n>` (correct-captures-corrections-2 to -9); finalize opens the run PR from `goal/<id>` into main. The run token holds pull_requests, so start can close them.

### T3 – What repo_gates.py and goal_guard read today
Type: research
Decides: what the one gate script replaces, and the shape of `rules/branches/<base>` it reads
Status: resolved
Resolution: repo_gates.py check reads `branches/<b>/protection` and prints NO BRANCH PROTECTION. `rules/branches/main` returns a required_status_checks rule (strict, contexts tests, goal-envelope, goal-tests, goal-holdout) and the app token reads it. goal_guard.checks_green already names its checks and is owned.

### T4 – What "main's copy of the checks" is in moxywolf-plugins
Type: research
Decides: which command the gate runs first, and how it runs main's copy rather than the branch's
Status: resolved
Resolution: tests.yml runs run_all_tests.py; goal-envelope refuses a goal change outside its Allowed paths and CODEOWNERS paths need Dorian. The factory's protected-paths idea is already in place.

### T5 – How peer review picks reviewers and models today
Type: research
Decides: where the routing table lives and what it replaces
Status: resolved
Resolution: peer_review.py REVIEWER_ORDER and per-family model floors (gpt-6, gemini-3), with FALLBACK_CHAIN. Reviewers are other vendors' frontier models by rule.

### T6 – Where subagent cost can be read
Type: research
Decides: the transcript path and fields the cost step reads, and how it relates to goal_spend.py
Status: resolved
Resolution: goal_spend.py records each metered call into the run's ledger. Subagent transcripts live under ~/.claude/projects on the machine that ran them, not on a cloud session's Mac.

### T7 – The cap's value
Type: grilling
Decides: N, the most goal runs in progress at once
Status: open

### T8 – The DESIGN.md items
Type: task
Decides: the item ids this goal adds under the eleventh objective
Status: open

### T9 – The goal's scope after research
Type: grilling
Decides: which of the four ideas this goal builds, given T3 to T6
Status: open
