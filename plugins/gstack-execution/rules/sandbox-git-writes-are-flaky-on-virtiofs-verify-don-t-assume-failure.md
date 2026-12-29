---
type: "Rule"
title: "Sandbox .git/ writes are flaky on virtiofs U+2014 verify, don't assume failure"
x-moxywolf-applies-to: ["commit"]
x-moxywolf-outcome: "merged"
x-moxywolf-merged-into: ["./sandbox-git-lockfile-hazard-precautions.md"]
x-moxywolf-source: "\"virtiofs GitHub mounts deny unlink/rename, stranding .git/*.lock and tmp objects with non-fatal `Operation not permitted` warnings.\" (2026-06-22)"
x-moxywolf-prose-home: "`_shared-memory/feedback_sandbox_cannot_write_git_dir.md`"
x-moxywolf-check: ""
x-moxywolf-status: "prose-only"
---
