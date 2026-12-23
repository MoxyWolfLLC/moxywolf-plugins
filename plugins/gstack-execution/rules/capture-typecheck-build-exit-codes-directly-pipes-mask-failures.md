---
type: "Rule"
title: "Capture typecheck/build exit codes directly U+2014 pipes mask failures"
x-moxywolf-applies-to: ["run-command", "build"]
x-moxywolf-outcome: "check"
x-moxywolf-unneeded-when: "shells report the first failure in a pipe"
x-moxywolf-source: "\"`cmd \\| tail; $?` reads tail's exit, not cmd's; shipped a broken commit mid-incident.\" (2026-07-06)"
x-moxywolf-prose-home: "`_shared-memory/feedback_typecheck_exit_code_pipe_masking.md`"
x-moxywolf-check: "`plugins/gstack-execution/scripts/check_ledger.py` (refuses a piped `-c` script without `set -o pipefail`, for checks run through the ledger)"
x-moxywolf-status: "enforced"
---
