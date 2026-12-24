---
type: "Rule"
title: "A review that can't use Codex uses Vercel's AI Gateway"
x-moxywolf-applies-to: ["open-review", "run-review"]
x-moxywolf-outcome: "check"
x-moxywolf-unneeded-when: "opening a review always names a second route, whatever the packet says"
x-moxywolf-missed-at: "The packet was copied from an example that allowed only Claude and Codex. When Codex ran out, the refusal was read as the end of the options, not as a mistake in the packet."
x-moxywolf-terms: ["allowed_tools"]
x-moxywolf-source: "\"If you can't review with codex, I thought the rule was that you would use openrouter?\" (2026-12-23)"
x-moxywolf-from: ["f7489dba17e8"]
x-moxywolf-prose-home: "`plugins/gstack-execution/skills/gstack-execution/references/peer-review-contract.md`"
x-moxywolf-check: "`peer_review.py open` refuses a packet with no AI Gateway route; replay: `plugins/gstack-execution/scripts/test_reviewer_fallback.py::Fallback.test_last_nights_packet_never_opens` fails at `ff13590c`"
x-moxywolf-status: "enforced"
---
