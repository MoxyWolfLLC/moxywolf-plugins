---
type: "Rule"
title: "Run the release step before you merge"
x-moxywolf-applies-to: ["merge"]
x-moxywolf-outcome: "check"
x-moxywolf-unneeded-when: "the merge step runs the release step itself"
x-moxywolf-source: "\"run `peer_review.py release` on the reviewed head before any merge and do what its instruction says about who merges.\" (2026-11-25)"
x-moxywolf-prose-home: "`_shared-memory/feedback_release_before_merge.md`"
x-moxywolf-check: "`plugins/gstack-execution/scripts/peer_review.py record-release` (refuses a merge made before the handoff)"
x-moxywolf-status: "enforced"
---
