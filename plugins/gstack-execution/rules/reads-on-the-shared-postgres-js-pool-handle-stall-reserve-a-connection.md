---
type: "Rule"
title: "Reads on the shared postgres.js pool handle stall U+2014 reserve a connection"
x-moxywolf-applies-to: ["write-code"]
x-moxywolf-outcome: "merged"
x-moxywolf-merged-into: ["./serverless-supabase-pool-starvation-defenses.md"]
x-moxywolf-source: "\"pooled-handle reads execute on the server and never resolve in the client; a reserved connection returns in 3ms while every sibling on the pool sits at the deadline.\" (2026-08-04)"
x-moxywolf-prose-home: "`_shared-memory/feedback_postgres_js_pooled_handle_stalls_use_reserve.md`"
x-moxywolf-check: ""
x-moxywolf-status: "prose-only"
---
