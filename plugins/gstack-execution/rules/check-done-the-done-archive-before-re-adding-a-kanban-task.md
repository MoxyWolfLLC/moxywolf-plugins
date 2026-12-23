---
type: "Rule"
title: "Check Done + the done-archive before re-adding a kanban task"
x-moxywolf-applies-to: ["use-service"]
x-moxywolf-outcome: "check"
x-moxywolf-unneeded-when: "the board refuses a duplicate"
x-moxywolf-source: "\"any reconciler that re-derives tasks from live sources (Slack/Gmail/calendar/Drive) and writes them onto `KANBAN_VIEW.md` must dedup against the Done column AND `team-kanban-done-archive.md`, not only the open board.\" (2026-06-24)"
x-moxywolf-prose-home: "`_shared-memory/feedback_kanban_check_tombstones_before_readd.md`"
x-moxywolf-check: "`team-kanban` Step 6 merge/dedup (v0.4.2) and `obsidian-update:personal-os` standup and triage task-add (v2.5.3): three-set dedup plus recency gate before a candidate is written to `KANBAN_VIEW.md` or the Slack Canvas; not `daily-ops`"
x-moxywolf-status: "enforced"
---
