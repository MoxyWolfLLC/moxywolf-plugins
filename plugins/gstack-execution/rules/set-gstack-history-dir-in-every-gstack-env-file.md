---
type: "Rule"
title: "Set GSTACK_HISTORY_DIR in every gstack env file"
x-moxywolf-applies-to: ["use-service"]
x-moxywolf-outcome: "check"
x-moxywolf-unneeded-when: "the variable has a safe default"
x-moxywolf-source: "\"the model-selection, decisions and model-routing ledgers live under it (MR-006), so an env file without it starts empty ledgers and the route, quorum and council gates refuse.\" (2026-11-23)"
x-moxywolf-prose-home: "`_shared-memory/feedback_history_dir_in_env_files.md`"
x-moxywolf-check: "the route, quorum and council gates (`model_select.mjs` route and quorum modes, `decider_council.py gate`) refuse with `insufficient_history` while it's unset; `run_all_tests.py` strips it from every suite (XE-048)"
x-moxywolf-status: "enforced"
---
