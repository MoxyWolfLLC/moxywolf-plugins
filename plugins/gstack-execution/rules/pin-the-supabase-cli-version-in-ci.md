---
type: "Rule"
title: "Pin the Supabase CLI version in CI"
x-moxywolf-applies-to: ["write-code"]
x-moxywolf-outcome: "check"
x-moxywolf-unneeded-when: "the setup action resolves the latest version with a token"
x-moxywolf-forbids: {"in": "file", "pattern": "supabase/setup-cli(?:[^\\n]*\\n){1,4}?\\s*version:\\s*[\\\"']?latest", "miss": "- uses: supabase/setup-cli@v1\n  with:\n    version: latest\n", "ok": "- uses: supabase/setup-cli@v1\n  with:\n    version: 2.109.0\n", "do": "Name an exact version.", "path": "\\.github/workflows/[^/]+\\.ya?ml$", "at": "/r/.github/workflows/deploy.yml"}
x-moxywolf-source: "\"`supabase/setup-cli` with `version: latest` resolves the newest release via the unauthenticated GitHub API (60/hr, shared); a concurrent deploy matrix blows it → \"Failed to resolve latest Supabase CLI release: rate limit exceeded\".\" (2026-07-01)"
x-moxywolf-prose-home: "`_shared-memory/reference_supabase_cli_pin_in_ci.md`"
x-moxywolf-check: "`plugins/gstack-execution/scripts/rules.py hook` (one shared check; its pattern and both examples are in this rule's file)"
x-moxywolf-status: "enforced"
---
