---
type: "Rule"
title: "Check existing secrets before asking to provision new ones"
x-moxywolf-applies-to: ["ask-owner", "use-service"]
x-moxywolf-outcome: "judgment"
x-moxywolf-unneeded-when: "every credential is listed in one place the agent reads first"
x-moxywolf-source: "\"before coding against a new secret name or asking a human to set one in Supabase/GitHub/Vercel, enumerate the platform's existing secrets and grep the repo for consumers; reuse the existing name for the same credential.\" (2026-07-02)"
x-moxywolf-prose-home: "`_shared-memory/feedback_check_existing_secrets_before_provisioning.md`"
x-moxywolf-check: ""
x-moxywolf-status: "prose-only"
---
