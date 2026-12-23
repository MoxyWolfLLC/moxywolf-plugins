---
type: "Rule"
title: "A repo that cannot walk its own history, and the `git add` that repairs nothing"
x-moxywolf-applies-to: ["debug"]
x-moxywolf-outcome: "retired"
x-moxywolf-unneeded-when: "the mounted copy of a repository behaves like a local disk"
x-moxywolf-source: "\"`fatal: bad object HEAD` while `rev-parse HEAD` still prints a SHA means holes in REACHABLE history, not bad refs; `git rev-list --objects --all` failing is the decisive test and it means push, clone and repack are all broken.\" (2026-09-21)"
x-moxywolf-prose-home: "`_shared-memory/feedback_interrupted_repack_holes_and_stat_skipped_add.md`"
x-moxywolf-check: "retired: \"Retire all 12\" (2026-12-23)"
x-moxywolf-status: "prose-only"
---
