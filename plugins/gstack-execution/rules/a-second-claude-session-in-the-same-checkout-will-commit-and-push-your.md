---
type: "Rule"
title: "A second Claude session in the same checkout will commit and push your uncommitted files"
x-moxywolf-applies-to: ["commit"]
x-moxywolf-outcome: "judgment"
x-moxywolf-unneeded-when: "every session gets its own checkout"
x-moxywolf-source: "\"when two sessions share one local checkout, a file you left uncommitted on purpose can be staged, committed and pushed inside the other session's unrelated commit, so leaving a change in the working tree is not a hold.\" (2026-09-18)"
x-moxywolf-prose-home: "`_shared-memory/feedback_concurrent_session_sweeps_working_tree.md`"
x-moxywolf-check: ""
x-moxywolf-status: "prose-only"
---
