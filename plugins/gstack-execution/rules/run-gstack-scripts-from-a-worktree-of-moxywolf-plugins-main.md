---
type: "Rule"
title: "Run gstack scripts from a worktree of moxywolf-plugins main"
x-moxywolf-applies-to: ["run-command"]
x-moxywolf-outcome: "check-to-build"
x-moxywolf-unneeded-when: "the scripts refuse to run from a checkout behind main"
x-moxywolf-source: "\"Dorian's local checkout sits on a feature branch without the latest fixes; running coverage from it on 2026-11-15 missed XE-044 and cost prfaq PIPE-003 a review.\" (2026-11-15)"
x-moxywolf-prose-home: "`_shared-memory/feedback_gstack_scripts_from_main_worktree.md`"
x-moxywolf-check: ""
x-moxywolf-status: "prose-only"
---
