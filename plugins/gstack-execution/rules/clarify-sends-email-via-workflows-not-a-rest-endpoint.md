---
type: "Rule"
title: "Clarify sends email via workflows, not a REST endpoint"
x-moxywolf-applies-to: ["use-service"]
x-moxywolf-outcome: "retired"
x-moxywolf-unneeded-when: "the service changes, so read its current documentation instead"
x-moxywolf-source: "\"the public REST API (api.getclarify.ai/v1, swagger at /swagger) has NO send-email operation; sending goes through the workflow engine: trigger `on:clarify:automation-webhook` → action `clarify:send:email` (full plugin enum in the workflow s\" (2026-07-02)"
x-moxywolf-prose-home: "`_shared-memory/reference_clarify_send_email_via_workflows.md`"
x-moxywolf-check: "retired: \"Retire all 12\" (2026-12-23)"
x-moxywolf-status: "prose-only"
---
