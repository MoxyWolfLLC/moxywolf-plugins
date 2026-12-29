---
type: "Rule"
title: "Apply migrations before the function deploy that calls them"
x-moxywolf-applies-to: ["deploy"]
x-moxywolf-outcome: "judgment"
x-moxywolf-unneeded-when: "migrations and functions deploy as one step"
x-moxywolf-source: "\"function deploys are automated on push but migrations are manual; sync-all's 20:31 UTC cycle called `crm.advance_customer_direct()` ~40 min before migration 136 existed, and the source's catch logged blank error_detail so the failure was in\" (2026-07-24)"
x-moxywolf-prose-home: "`_shared-memory/feedback_migration_before_function_deploy.md`"
x-moxywolf-check: ""
x-moxywolf-status: "prose-only"
---
