---
type: "Rule"
title: "Scope a revert by what the write did, never by the reason it was wrong"
x-moxywolf-applies-to: ["change-data"]
x-moxywolf-outcome: "judgment"
x-moxywolf-unneeded-when: "every write can be reversed by its own id"
x-moxywolf-source: "\"undo a bad write by selecting the rows that write touched (its `returning` list, its `updated_at` stamp, its audit rows), never by a predicate that merely correlates with why it was wrong.\" (2026-08-28)"
x-moxywolf-prose-home: "`_shared-memory/feedback_scope_a_revert_by_what_the_write_did.md`"
x-moxywolf-check: ""
x-moxywolf-status: "prose-only"
---
