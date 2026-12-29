---
type: "Rule"
title: "postgres.js timestamptz columns arrive as Date objects, not strings"
x-moxywolf-applies-to: ["write-code"]
x-moxywolf-outcome: "retired"
x-moxywolf-unneeded-when: "the application's types say Date"
x-moxywolf-source: "\"row types say `string` behind `as unknown as` casts, but timestamps come back as Dates; string methods (`.localeCompare` etc.) throw at runtime, and empty tables mask it until real rows land.\" (2026-07-02)"
x-moxywolf-prose-home: "`_shared-memory/feedback_postgres_js_timestamptz_returns_date.md`"
x-moxywolf-check: "retired: \"Retire all 12\" (2026-12-23)"
x-moxywolf-status: "prose-only"
---
