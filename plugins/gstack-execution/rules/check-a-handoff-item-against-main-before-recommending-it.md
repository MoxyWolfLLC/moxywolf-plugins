---
type: "Rule"
title: "Check a handoff item against main before recommending it"
x-moxywolf-applies-to: ["report"]
x-moxywolf-outcome: "judgment"
x-moxywolf-unneeded-when: "the handoff is generated from main instead of written"
x-moxywolf-source: "\"`git grep` the item's ID or ticket on `origin/main` and read what it finds before the item reaches a recommendation, a design draft or an approval question; a stale handoff is a list of questions.\" (2026-11-17)"
x-moxywolf-prose-home: "`_shared-memory/feedback_check_handoff_items_on_main.md`"
x-moxywolf-check: ""
x-moxywolf-status: "prose-only"
---
