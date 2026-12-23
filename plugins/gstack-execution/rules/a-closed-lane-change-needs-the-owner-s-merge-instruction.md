---
type: "Rule"
title: "A closed-lane change needs the owner's merge instruction"
x-moxywolf-applies-to: ["merge", "ask-owner"]
x-moxywolf-outcome: "check"
x-moxywolf-exception-to: ["./the-agent-merges-the-reviewed-head.md"]
x-moxywolf-unneeded-when: "migrations, payments and credentials can be undone as easily as code"
x-moxywolf-terms: ["closed lane"]
x-moxywolf-source: "Peer review contract, release lanes"
x-moxywolf-prose-home: "`plugins/gstack-execution/skills/gstack-execution/references/peer-review-contract.md` (DR-113)"
x-moxywolf-check: "`plugins/gstack-execution/scripts/peer_review.py release` (a closed lane is refused without a recorded merge instruction; an approved goal is one for its own merges, GA-014)"
x-moxywolf-status: "enforced"
---
