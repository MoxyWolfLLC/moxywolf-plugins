---
type: "Rule"
title: "High-stakes gate decisions are logged to the shared gate log"
x-moxywolf-applies-to: ["run-goal"]
x-moxywolf-outcome: "check"
x-moxywolf-unneeded-when: "the gate writes the log itself"
x-moxywolf-source: "\"when a high-stakes / side-effectful-gated Release Owner gate is signed/stopped/overridden/edited, record one row via `GitHub/Projects/_gate-log/record_decision.py` (moved from [workspace] 2026-10-24, SM-008), then commit only `gate-decisions.js\" (2026-06-22)"
x-moxywolf-prose-home: "`_shared-memory/feedback_high_stakes_gate_decisions_logged.md`"
x-moxywolf-check: "`GitHub/Projects/_gate-log/record_decision.py` (refuses an approver who isn't a named human; logging each decision is prose)"
x-moxywolf-status: "enforced"
---
