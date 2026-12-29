---
type: "Rule"
title: "Mounted repos can refuse reads, writes AND packing (EDEADLK / SIGBUS)"
x-moxywolf-applies-to: ["commit"]
x-moxywolf-outcome: "merged"
x-moxywolf-merged-into: ["./sandbox-git-lockfile-hazard-precautions.md"]
x-moxywolf-source: "\"a file under `~/Documents/GitHub/<repo>` through a Cowork mount can answer `Resource deadlock avoided` to BOTH reads and writes, so `git update-ref -d` and overwriting the file both fail; `mv` is the only operation that works, because renam\" (2026-09-11)"
x-moxywolf-prose-home: "`_shared-memory/feedback_mounted_repo_reads_edeadlk.md`"
x-moxywolf-check: ""
x-moxywolf-status: "prose-only"
---
