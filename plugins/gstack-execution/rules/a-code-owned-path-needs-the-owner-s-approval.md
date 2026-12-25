---
type: "Rule"
title: "A code-owned path needs the owner's approval on GitHub"
x-moxywolf-applies-to: ["merge", "ask-owner"]
x-moxywolf-outcome: "check"
x-moxywolf-exception-to: ["./the-agent-merges-the-reviewed-head.md", "./the-owner-s-request-for-work-covers-merging-its-reviewed-changes.md"]
x-moxywolf-unneeded-when: "hooks and workflows can't run with a person's access"
x-moxywolf-terms: ["CODEOWNERS"]
x-moxywolf-source: "`.github/CODEOWNERS`"
x-moxywolf-prose-home: "`plugins/gstack-execution/skills/gstack-execution/references/peer-review-contract.md` (DR-113)"
x-moxywolf-check: "`.github/CODEOWNERS` and the branch rules on GitHub; `.github/test_codeowners.py` holds the paths"
x-moxywolf-status: "enforced"
---
