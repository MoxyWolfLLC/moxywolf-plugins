---
type: "Rule"
title: "Jira issue authoring + Atlassian connector write limits"
x-moxywolf-applies-to: ["use-service"]
x-moxywolf-outcome: "check-to-build"
x-moxywolf-unneeded-when: "the board refuses a ticket without subtasks and acceptance"
x-moxywolf-source: "\"never write `[ ]` checklists into descriptions (each step is a real Subtask, assignee inherited); descriptions carry Context + Acceptance + Notes; \"depends on\" prose becomes a Blocks link (inwardIssue = blocker, outwardIssue = blocked U+2014 ver\" (2026-07-07)"
x-moxywolf-prose-home: "`_shared-memory/feedback_jira_issue_authoring_and_connector_limits.md`"
x-moxywolf-check: ""
x-moxywolf-status: "prose-only"
---
