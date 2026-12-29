---
type: "Rule"
title: "Jira issue authoring + Atlassian connector write limits"
x-moxywolf-applies-to: ["use-service"]
x-moxywolf-outcome: "check"
x-moxywolf-unneeded-when: "the board refuses a ticket without subtasks and acceptance"
x-moxywolf-forbids: {"in": "ticket", "pattern": "^[ \\t>]*(?:[-*+]|\\d+[.)])?[ \\t]*\\[[ xX]?\\](?:[ \\t]|$)|(?<![A-Za-z0-9])(?i:depends\\s+on|blocked\\s+by)(?![A-Za-z0-9])[\\s:*_`(<>\\[-]*(?:(?:\\[(?:\\\\.|[^\\[\\]\\\\]|\\[[^\\[\\]]*\\])*(?:\\]\\(\\s*<?|\\|))?(?=[A-Za-z0-9/.?#])(?:[^\\s\\[\\]()>|]|\\([^\\s()]*\\))*?(?:/browse/|/issues/|selectedIssue=))?(?!(?:UTF|SHA|AES|ISO|RFC|GPT)-)[A-Z][A-Z0-9_]+-\\d+(?![A-Za-z0-9])", "miss": "## Acceptance\n- [ ] The export opens in Excel\n- [ ] The totals match", "ok": "## Context\nThe export drops the last row.\n\n## Acceptance\n- The export opens in Excel [see the sample](https://example.com)\n- The totals match", "do": "Make each step a real Subtask of the ticket, and each dependency a Blocks link (`createIssueLink`: inwardIssue is the blocker, outwardIssue is the blocked one), and leave both out of the description."}
x-moxywolf-source: "\"never write `[ ]` checklists into descriptions (each step is a real Subtask, assignee inherited); descriptions carry Context + Acceptance + Notes; \"depends on\" prose becomes a Blocks link (inwardIssue = blocker, outwardIssue = blocked U+2014 ver\" (2026-07-07)"
x-moxywolf-prose-home: "`_shared-memory/feedback_jira_issue_authoring_and_connector_limits.md`"
x-moxywolf-check: "`plugins/gstack-execution/scripts/rules.py hook` for a ticket made or edited through a Jira connector: a checklist, or a named ticket it depends on, in the description; whether it has Context, Acceptance and Notes, and a ticket written through Jira's website or REST, stay judgment"
x-moxywolf-status: "enforced"
---
