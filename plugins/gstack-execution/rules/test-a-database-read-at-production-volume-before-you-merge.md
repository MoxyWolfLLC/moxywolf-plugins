---
type: "Rule"
title: "Test a database read at production volume before you merge"
x-moxywolf-applies-to: ["merge", "change-data"]
x-moxywolf-outcome: "judgment"
x-moxywolf-source: "Before you merge a change to a database read, or a change that adds many rows, run the read on production at its largest size. Mocked tests pass while the real read passes the statement timeout."
x-moxywolf-prose-home: "_shared-memory/feedback_probe_database_reads_at_production_volume.md"
x-moxywolf-check: ""
x-moxywolf-status: "prose-only"
x-moxywolf-missed-at: "A changed database read passed its mocked tests and then timed out on production-sized data."
x-moxywolf-unneeded-when: "the test database holds production-sized data"
---
