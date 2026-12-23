---
type: "Rule"
title: "Role-based email guessing + TrueList needs a catch-all guard"
x-moxywolf-applies-to: ["use-service"]
x-moxywolf-outcome: "retired"
x-moxywolf-unneeded-when: "the service changes, so read its current documentation instead"
x-moxywolf-source: "\"~30% of B2B domains are catch-all and validate every guess; trust only `email_state=valid` on a non-`accept_all` domain, else take one flagged `info@`.\" (2026-07-01)"
x-moxywolf-prose-home: "`_shared-memory/reference_truelist_email_guess_catchall_guard.md`"
x-moxywolf-check: "retired: \"Retire all 12\" (2026-12-23)"
x-moxywolf-status: "prose-only"
---
