---
type: "Rule"
title: "Create or change a secret without asking, and never show its value"
x-moxywolf-applies-to: ["use-service", "ask-owner"]
x-moxywolf-outcome: "judgment"
x-moxywolf-unneeded-when: "no service needs a stored key"
x-moxywolf-source: "paraphrased, because this file is public: the owner approved creating and changing secrets, in every project. The limits are the agent's reading, not the owner's words: never print, log, commit or send a value, and who gets access to what still goes to them (2026-12-24); their words are in the private approval log, `_gate-log/gate-decisions.jsonl` in the Projects repository, scope `standing:secrets`"
x-moxywolf-prose-home: "`_shared-memory/feedback_standing_approvals.md`"
x-moxywolf-check: ""
x-moxywolf-status: "prose-only"
---
