---
type: "Rule"
title: "Dump the live function body before `create or replace`"
x-moxywolf-applies-to: ["change-data"]
x-moxywolf-outcome: "judgment"
x-moxywolf-unneeded-when: "live functions can only be changed by a migration"
x-moxywolf-source: "\"for any shared DB function whose behavior is composed of multiple in-body pieces (scorers, derivers, ingest fns, e.g.\" (2026-06-30)"
x-moxywolf-prose-home: "`_shared-memory/feedback_replace_function_dump_live_first.md`"
x-moxywolf-check: ""
x-moxywolf-status: "prose-only"
---
