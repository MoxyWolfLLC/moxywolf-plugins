---
type: "Rule"
title: "NEVER hard-wrap markdown at a column width"
x-moxywolf-applies-to: ["write-prose"]
x-moxywolf-outcome: "check"
x-moxywolf-unneeded-when: "the model stops wrapping lines with the check switched off"
x-moxywolf-missed-at: "A quote file was wrapped at 80 columns out of code habit, though its only use was copying from it."
x-moxywolf-forbids: {"in": "file", "pattern": "(?:^(?![-*>|#\\s\\d]).{60,110}[a-z,]\\n(?=[a-z(])){2}", "miss": "The working group agreed that every mandate in the document would be mapped to\na role, and that each role would carry one owner who signs off on the wording\nbefore it is published to the site.\n", "ok": "The working group agreed that every mandate in the document would be mapped to a role, and that each role would carry one owner.\n\nIt meets again in May.\n", "do": "Put each paragraph on one line.", "path": "\\.md$", "at": "/r/notes.md", "skip-fences": true}
x-moxywolf-source: "\"no 80-column wrap, no wrap at all, in any markdown Claude writes anywhere ([workspace] deliverables, vault notes, DRs, handoffs, READMEs, specs, memory files).\" (2026-07-28)"
x-moxywolf-prose-home: "`_shared-memory/feedback_never_hard_wrap_markdown.md`"
x-moxywolf-check: "`plugins/gstack-execution/scripts/rules.py hook` (one shared check; its pattern and both examples are in this rule's file)"
x-moxywolf-status: "enforced"
---
