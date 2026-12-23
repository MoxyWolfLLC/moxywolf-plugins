---
type: "Rule"
title: "Council: the Sonnet-5 slot needs far more max_tokens than the config says"
x-moxywolf-applies-to: ["use-service"]
x-moxywolf-outcome: "retired"
x-moxywolf-unneeded-when: "the configuration holds the right number"
x-moxywolf-source: "\"`model-configs.md` says 3000 for the Claude 5-class slot; on a large prompt Sonnet 5 spends all 3000 on reasoning and returns `content: null` while the dispatcher still reports `ok: true`.\" (2026-08-26)"
x-moxywolf-prose-home: "`_shared-memory/reference_council_sonnet5_max_tokens.md`"
x-moxywolf-check: "retired: \"Retire all 12\" (2026-12-23)"
x-moxywolf-status: "prose-only"
---
