---
type: "Rule"
title: "The agent merges the reviewed head once review and required checks pass"
x-moxywolf-applies-to: ["merge", "ask-owner"]
x-moxywolf-outcome: "check-to-build"
x-moxywolf-unneeded-when: "the merge happens by itself when the review and the checks pass"
x-moxywolf-missed-at: "With the review passed and the checks green, the session treated the merge as the owner's step and asked for it."
x-moxywolf-terms: ["DR-113", "merge instruction"]
x-moxywolf-source: "\"why would I have to do that if the rule is that I set the goal and then test production afterward?\" (2026-12-23)"
x-moxywolf-prose-home: "`plugins/gstack-execution/skills/gstack-execution/references/peer-review-contract.md` (DR-113)"
x-moxywolf-check: ""
x-moxywolf-status: "planned"
---
