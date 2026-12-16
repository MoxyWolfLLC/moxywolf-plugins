# Map: factory-ideas

## Destination
gstack holds four ideas from the zazencodes software factory as our own code: a concurrency cap the goal runner enforces in code, and a new goal version closing its earlier versions' run PRs; one gate that runs main's copy of the checks before any reviewer and reads the base's ruleset; reviewer models routed by risk from one table; and a cost per job from the subagent transcripts. Nothing merges on its own, and nothing uses the bypass.

## Decisions so far

## Not yet specified
- F1: how a later goal adds an issue queue in front of the runner (the factory's intake), if ever

## Out of scope
- copying any code or text from the factory repository (GPLv3)
- an approver that merges by itself, and any use of the main-gate bypass
- a Fable intake per issue, a GitHub issue queue, and the factory's dashboard
- deploys of any kind

## Tickets
### T1 – Where the runner starts work and tracks running goals
Type: research
Decides: which file and function the concurrency cap and the supersede step live in, and where the cap of 3 is written today
Status: open

### T2 – How a goal version and its run PR are found
Type: research
Decides: how the runner knows `<id>-N` replaces `<id>-(N-1)` and which open PR is that version's run PR
Status: open

### T3 – What repo_gates.py and goal_guard read today
Type: research
Decides: what the one gate script replaces, and the shape of `rules/branches/<base>` it reads
Status: open

### T4 – What "main's copy of the checks" is in moxywolf-plugins
Type: research
Decides: which command the gate runs first, and how it runs main's copy rather than the branch's
Status: open

### T5 – How peer review picks reviewers and models today
Type: research
Decides: where the routing table lives and what it replaces
Status: open

### T6 – Where subagent cost can be read
Type: research
Decides: the transcript path and fields the cost step reads, and how it relates to goal_spend.py
Status: open

### T7 – The cap's value and the protected paths
Type: grilling
Decides: N, and the list of paths a branch can't change
Status: open

### T8 – The DESIGN.md items
Type: task
Decides: the item ids this goal adds under the eleventh objective
Status: open
