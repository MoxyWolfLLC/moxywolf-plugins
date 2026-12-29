---
type: "Rule"
title: "Never batch-resolve a HITL review queue a human is working"
x-moxywolf-applies-to: ["change-data"]
x-moxywolf-outcome: "judgment"
x-moxywolf-unneeded-when: "the queue locks an item a person has open"
x-moxywolf-source: "\"the human owns every decision in a HITL queue (name mismatches, vetting, dedup, any accept/override surface).\" (2026-07-01)"
x-moxywolf-prose-home: "`_shared-memory/feedback_hitl_queue_no_batch_writes.md`"
x-moxywolf-check: ""
x-moxywolf-status: "prose-only"
---
