---
type: "Rule"
title: "A killed serverless isolate cannot report its own death U+2014 bound the run, and never health-check on the completion timestamp"
x-moxywolf-applies-to: ["write-code"]
x-moxywolf-outcome: "judgment"
x-moxywolf-unneeded-when: "job runners record an outside heartbeat by default"
x-moxywolf-source: "\"a step that never returns leaves its log row at status='running' forever while the last row that DID finish reads as current state, so a health query grouped on finished_at is structurally blind to it (a crm source was dead 40 hours and eve\" (2026-07-30)"
x-moxywolf-prose-home: "`_shared-memory/feedback_job_runner_silent_orphan_and_isolate_kill.md`"
x-moxywolf-check: ""
x-moxywolf-status: "prose-only"
---
