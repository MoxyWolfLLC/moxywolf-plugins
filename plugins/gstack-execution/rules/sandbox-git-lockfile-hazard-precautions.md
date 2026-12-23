---
type: "Rule"
title: "Sandbox git lockfile hazard U+2014 precautions"
x-moxywolf-applies-to: ["commit", "run-command"]
x-moxywolf-outcome: "judgment"
x-moxywolf-unneeded-when: "the mounted copy of a repository behaves like a local disk"
x-moxywolf-source: "\"sandbox git can strand .git/*.lock files and emit non-fatal unlink warnings; keep GitHub Desktop's watcher from racing, clear stray locks, and verify each push landed via `ls-remote`.\" (2026-06-22)"
x-moxywolf-prose-home: "`_shared-memory/feedback_sandbox_git_strands_lockfile.md`"
x-moxywolf-check: ""
x-moxywolf-status: "prose-only"
---
