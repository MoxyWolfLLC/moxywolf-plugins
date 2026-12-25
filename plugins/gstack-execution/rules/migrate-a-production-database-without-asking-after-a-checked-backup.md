---
type: "Rule"
title: "Migrate a production database without asking, after a checked backup"
x-moxywolf-applies-to: ["change-data", "deploy", "ask-owner"]
x-moxywolf-outcome: "judgment"
x-moxywolf-unneeded-when: "a production database can be put back to any moment in one step"
x-moxywolf-terms: ["GA-015"]
x-moxywolf-source: "paraphrased, because this file is public: the owner approved migrating production databases, in every project. The conditions are the agent's reading, not the owner's words: a clean review, passing tests and a backup checked that day, and a migration that erases stored data still goes to them (2026-12-24); their words are in the private approval log, `_gate-log/gate-decisions.jsonl` in the Projects repository, scope `standing:production-migrations`"
x-moxywolf-prose-home: "`plugins/gstack-execution/commands/gstack-build.md` (Step 6, GA-015)"
x-moxywolf-check: ""
x-moxywolf-status: "prose-only"
---
