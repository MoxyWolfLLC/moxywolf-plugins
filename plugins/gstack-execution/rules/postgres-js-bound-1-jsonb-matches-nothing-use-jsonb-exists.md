---
type: "Rule"
title: "postgres.js bound `@> $1::jsonb` matches nothing U+2014 use jsonb_exists"
x-moxywolf-applies-to: ["write-code"]
x-moxywolf-outcome: "merged"
x-moxywolf-merged-into: ["./postgres-js-bound-param-jsonb-double-encodes-json-strings-cast-text-js.md"]
x-moxywolf-source: "\"in postgres.js tagged templates, a jsonb-array containment filter written as a bound param cast to jsonb (`col @> ${JSON.stringify([x])}::jsonb`) silently returns zero rows even when raw SQL matches; the sibling scalar filter works, so it l\" (2026-06-30)"
x-moxywolf-prose-home: "`_shared-memory/feedback_postgres_js_jsonb_containment_bind.md`"
x-moxywolf-check: ""
x-moxywolf-status: "prose-only"
---
