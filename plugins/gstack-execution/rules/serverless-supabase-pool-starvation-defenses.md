---
type: "Rule"
title: "Serverless + Supabase pool-starvation defenses"
x-moxywolf-applies-to: ["write-code"]
x-moxywolf-outcome: "judgment"
x-moxywolf-unneeded-when: "the applications stop using a shared pool from serverless functions"
x-moxywolf-source: "\"from the 2026-07-06 crm outage: deadline-guard every page-level fetch + cap maxDuration; run the pg_cron ClientRead-zombie janitor; Supavisor transaction mode rejects postgres.js startup params; STOP retrying during starvation; external DB\" (2026-07-06)"
x-moxywolf-prose-home: "`_shared-memory/feedback_serverless_supabase_pool_starvation_defenses.md`"
x-moxywolf-check: ""
x-moxywolf-status: "prose-only"
---
