---
type: "Rule"
title: "Merge-ready means every required check passed at the head"
x-moxywolf-applies-to: ["merge", "report"]
x-moxywolf-outcome: "judgment"
x-moxywolf-unneeded-when: "the merge button refuses an unchecked head for everyone"
x-moxywolf-source: "\"read the required checks from the base branch's ruleset (`rules/branches/<base>`) and confirm each passed at the head; a missing or never-started check means not ready, and a bypass isn't a pass.\" (2026-12-03)"
x-moxywolf-prose-home: "`_shared-memory/feedback_merge_ready_means_every_required_check_passed.md`"
x-moxywolf-check: ""
x-moxywolf-status: "prose-only"
---
