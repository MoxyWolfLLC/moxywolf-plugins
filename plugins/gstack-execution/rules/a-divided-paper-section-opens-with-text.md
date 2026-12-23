---
type: "Rule"
title: "A divided paper section opens with text"
x-moxywolf-applies-to: ["write-prose"]
x-moxywolf-outcome: "check"
x-moxywolf-unneeded-when: "the paper pipeline writes each section's opening"
x-moxywolf-missed-at: "Subsections were drafted one at a time, so nothing was ever asked to write the section's opening."
x-moxywolf-forbids: {"in": "file", "pattern": "^(#{1,4}) [^\\n]+\\n\\s*^\\1# ", "miss": "# 4. Results\n\n## 4.1 Recall\n\nText.\n", "ok": "# 4. Results\n\nThis section reports two measures.\n\n## 4.1 Recall\n\nText.\n", "do": "Open the section with a paragraph before its first subsection.", "path": "/[Pp]apers?/.*\\.md$", "at": "/r/Papers/x.md", "skip-fences": true}
x-moxywolf-source: "\"every numbered section with subsections gets a lead-in paragraph before its first subsection, and heading levels match the house paper (sections Heading 1, subsections Heading 2); check word counts per heading before building the .docx (202\" (2026-10-13)"
x-moxywolf-prose-home: "`_shared-memory/feedback_paper_divided_sections_need_lead_in.md`"
x-moxywolf-check: "`plugins/gstack-execution/scripts/rules.py hook` (one shared check; its pattern and both examples are in this rule's file)"
x-moxywolf-status: "enforced"
---
