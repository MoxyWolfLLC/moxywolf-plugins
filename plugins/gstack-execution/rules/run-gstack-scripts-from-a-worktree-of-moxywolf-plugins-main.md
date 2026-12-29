---
type: "Rule"
title: "Run gstack scripts from a worktree of moxywolf-plugins main"
x-moxywolf-applies-to: ["run-command"]
x-moxywolf-outcome: "check"
x-moxywolf-unneeded-when: "the scripts refuse to run from a checkout behind main"
x-moxywolf-source: "\"Dorian's local checkout sits on a feature branch without the latest fixes; running coverage from it on 2026-11-15 missed XE-044 and cost prfaq PIPE-003 a review.\" (2026-11-15)"
x-moxywolf-prose-home: "`_shared-memory/feedback_gstack_scripts_from_main_worktree.md`"
x-moxywolf-check: "`plugins/gstack-execution/scripts/peer_review.py open` (refuses when main has changes to these scripts that the checkout running them lacks; the other scripts of the loop run before it and aren't checked themselves)"
x-moxywolf-status: "enforced"
---
