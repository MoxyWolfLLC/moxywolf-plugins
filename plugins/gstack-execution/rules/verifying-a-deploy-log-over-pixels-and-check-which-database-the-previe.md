---
type: "Rule"
title: "Verifying a deploy: log over pixels, and check which database the preview reads"
x-moxywolf-applies-to: ["deploy", "report"]
x-moxywolf-outcome: "judgment"
x-moxywolf-unneeded-when: "deploys report the version and database they serve"
x-moxywolf-source: "\"Vercel previews can point at a DIFFERENT Supabase project, so a green preview build proves nothing about a migration-dependent page (crm-web's preview DB had drifted 16 migrations); and Chrome serves stale renders of force-dynamic pages, so\" (2026-08-04)"
x-moxywolf-prose-home: "`_shared-memory/feedback_verify_deploys_log_over_pixels.md`"
x-moxywolf-check: ""
x-moxywolf-status: "prose-only"
---
