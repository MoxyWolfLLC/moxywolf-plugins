---
type: "Rule"
title: "PostgREST caps every response at 1,000 rows"
x-moxywolf-applies-to: ["write-code"]
x-moxywolf-outcome: "check"
x-moxywolf-unneeded-when: "the database interface reports a cut-off response as an error"
x-moxywolf-forbids: {"in": "file", "pattern": "(?s)\\.from\\([^)]*\\)\\s*\\.select\\((?:(?!\\.from\\().){0,400}?\\.limit\\(\\s*(?:[2-9]\\d{3}|1[1-9]\\d\\d|10[1-9]\\d|100[1-9]|\\d{5,})", "miss": "await db.from('nouns').select('id').limit(5000)", "ok": "await db.from('nouns').select('id').order('id').limit(1000)", "do": "The server returns 1,000 rows whatever the limit says. Page in a fixed order until the count is reached.", "path": "\\.[cm]?[jt]sx?$", "at": "/r/src/load.ts"}
x-moxywolf-source: "\"`db.max-rows` is enforced server-side and a larger `limit` is silently ignored; an unordered query returns a *different* arbitrary 1,000 each call.\" (2026-08-30)"
x-moxywolf-prose-home: "`_shared-memory/feedback_postgrest_caps_responses_at_1000_rows.md`"
x-moxywolf-check: "`plugins/gstack-execution/scripts/rules.py hook` (one shared check; its pattern and both examples are in this rule's file)"
x-moxywolf-status: "enforced"
---
