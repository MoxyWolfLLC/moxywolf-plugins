---
type: "Rule"
title: "Apollo sequence API gotchas"
x-moxywolf-applies-to: ["use-service"]
x-moxywolf-outcome: "retire-proposed"
x-moxywolf-unneeded-when: "the service changes, so read its current documentation instead"
x-moxywolf-source: "\"add_contact_ids on an inactive sequence silently drops contacts (200 + echo, nothing lands); the API cannot activate sequences (UI/browser only); sequences ARE creatable via undocumented emailer_campaigns/steps/touches endpoints; sending sc\" (2026-07-03)"
x-moxywolf-prose-home: "`_shared-memory/reference_apollo_sequence_api_gotchas.md`"
x-moxywolf-check: ""
x-moxywolf-status: "prose-only"
---
