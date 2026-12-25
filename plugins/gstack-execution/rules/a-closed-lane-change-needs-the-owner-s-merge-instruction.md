---
type: "Rule"
title: "A closed-lane change needs the owner's merge instruction"
x-moxywolf-applies-to: ["merge", "ask-owner"]
x-moxywolf-outcome: "check"
x-moxywolf-exception-to: ["./the-agent-merges-the-reviewed-head.md", "./the-owner-s-request-for-work-covers-merging-its-reviewed-changes.md"]
x-moxywolf-unneeded-when: "payments, access and erased data can be undone as easily as code"
x-moxywolf-terms: ["closed lane"]
x-moxywolf-source: "Peer review contract, release lanes"
x-moxywolf-prose-home: "`plugins/gstack-execution/skills/gstack-execution/references/peer-review-contract.md` (DR-113)"
x-moxywolf-check: "`plugins/gstack-execution/scripts/peer_review.py release` (a closed lane is refused without a recorded merge instruction; an approved goal is one for its own merges, GA-014, and the owner's request for the work is one for that work's, GA-015; what neither covers still needs it: erased data, payments, access, an app's production deployment)"
x-moxywolf-status: "enforced"
---
