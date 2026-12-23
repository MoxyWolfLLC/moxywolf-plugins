---
type: "Rule"
title: "Playwright attachment renames ALL Chrome downloads to GUIDs"
x-moxywolf-applies-to: ["run-command"]
x-moxywolf-outcome: "retire-proposed"
x-moxywolf-unneeded-when: "the browser tool keeps download names"
x-moxywolf-source: "\"while a Playwright/CDP session is attached to the user's real Chrome, every download (including the user's own clicks) saves under an extensionless GUID instead of the page-set filename, and it can persist until Chrome restarts.\" (2026-08-14)"
x-moxywolf-prose-home: "`_shared-memory/feedback_playwright_attachment_guid_downloads.md`"
x-moxywolf-check: ""
x-moxywolf-status: "prose-only"
---
