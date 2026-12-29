---
type: "Rule"
title: "Report times in Pacific Time, never UTC"
x-moxywolf-applies-to: ["post", "report"]
x-moxywolf-outcome: "check"
x-moxywolf-unneeded-when: "the app shows every time in the reader's zone"
x-moxywolf-missed-at: "A timestamp was copied from a query result into a message without changing its zone."
x-moxywolf-forbids: {"in": "message", "pattern": "^(?![^\\n]*\\bP[SD]?T\\b)[^\\n]*\\b\\d{1,2}:\\d{2}(?::\\d{2})? ?(?:UTC|GMT)\\b", "miss": "The import finished in the 00:00 UTC run.", "ok": "The import finished at 4:00 PM PT (00:00 UTC).", "do": "Give the time in Pacific Time.", "skip-fences": true}
x-moxywolf-source: "\"every time shown to a person (chat, SendUserMessage, handoff, a scheduled task's name or report) is in PT, written as people say it; convert Supabase, pg_cron, GitHub and PostHog UTC before writing.\" (2026-11-17)"
x-moxywolf-prose-home: "`_shared-memory/feedback_report_times_in_pacific.md`"
x-moxywolf-check: "`plugins/gstack-execution/scripts/rules.py hook` (one shared check; its pattern and both examples are in this rule's file)"
x-moxywolf-status: "enforced"
---
