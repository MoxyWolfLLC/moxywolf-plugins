---
type: "Rule"
title: "Run the moxywolf-plugins suite in a clean environment"
x-moxywolf-applies-to: ["run-command"]
x-moxywolf-outcome: "check-to-build"
x-moxywolf-unneeded-when: "the suite clears its own environment"
x-moxywolf-source: "\"launch `check_ledger.py run … run_all_tests.py` under `env -i` with only HOME, PATH, `TMPDIR=/private/tmp/` and `GSTACK_PEER_REVIEW_DIR`; an exported `GSTACK_OPENROUTER_ENV` fails the routing tests and a missing review dir makes the ledger\" (2026-11-17)"
x-moxywolf-prose-home: "`_shared-memory/feedback_suite_runs_in_clean_env.md`"
x-moxywolf-check: ""
x-moxywolf-status: "prose-only"
---
