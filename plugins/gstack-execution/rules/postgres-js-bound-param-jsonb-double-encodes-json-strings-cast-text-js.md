---
type: "Rule"
title: "postgres.js bound param `::jsonb` double-encodes JSON strings U+2014 cast `::text::jsonb`"
x-moxywolf-applies-to: ["write-code"]
x-moxywolf-outcome: "check"
x-moxywolf-unneeded-when: "the database driver stops encoding a string twice"
x-moxywolf-forbids: {"in": "file", "pattern": "(?s)\\A(?!.*(?:[Pp]risma|\\$(?:query|execute)Raw)).*\\$\\{\\s*JSON\\.stringify\\([^`]{0,200}?\\)\\s*\\}::jsonb\\b", "miss": "await sql`update t set b = ${JSON.stringify(brief)}::jsonb`", "ok": "await sql`update t set b = ${JSON.stringify(brief)}::text::jsonb`", "do": "Cast to ::text::jsonb to store it. To test membership, use jsonb_exists with the plain value.", "path": "\\.[cm]?[jt]sx?$", "at": "/r/src/save.ts"}
x-moxywolf-source: "\"`${JSON.stringify(x)}::jsonb` lands as a jsonb string scalar; a later `\\|\\|` merge turns the column into an array and the UI reads empty while the data sits inside.\" (2026-07-02)"
x-moxywolf-prose-home: "`_shared-memory/feedback_postgres_js_jsonb_param_double_encodes.md`"
x-moxywolf-check: "`plugins/gstack-execution/scripts/rules.py hook` (one shared check; its pattern and both examples are in this rule's file)"
x-moxywolf-status: "enforced"
---
