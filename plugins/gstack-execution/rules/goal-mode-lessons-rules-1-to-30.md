---
type: "Rule"
title: "Goal mode lessons, rules 1 to 30"
x-moxywolf-applies-to: ["run-goal"]
x-moxywolf-outcome: "check"
x-moxywolf-unneeded-when: "goal scripts refuse every one of these mistakes themselves"
x-moxywolf-forbids: {"in": "message", "pattern": "^\\[won't open: ", "miss": "Here is the sheet.\n\n[won't open: map.xlsx: File is not a zip file]", "ok": "Here is the sheet, map.xlsx.", "do": "The attached file is damaged. Write it again, then read it back from its final place before you attach it."}
x-moxywolf-missed-at: "A spreadsheet was handed over twice without anyone opening it after it was written."
x-moxywolf-source: "\"read before any goal-mode or gate work.\" (2026-10-05); again 2026-12-11: \"i tried opening the spreadsheet. it was corrupted\"; again 2026-12-11: \"nope. still doesn't open\""
x-moxywolf-prose-home: "`_shared-memory/feedback_goal_mode_first_run_lessons.md`"
x-moxywolf-check: "`plugins/gstack-execution/scripts/version_bump.py`, run by `.github/workflows/tests.yml` on pull requests (rule 5: a change to a plugin's files moves its version), and `.gitignore` (rule 10: `node_modules` and `__pycache__`), and `plugins/gstack-execution/scripts/rules.py hook` (a Word, PowerPoint or Excel file attached to a Project post must open); the other rules are prose; replay: `plugins/gstack-execution/scripts/test_rules.py::Repeated.test_a_damaged_spreadsheet_is_not_handed_over` fails at `35773b8a`"
x-moxywolf-status: "enforced"
---
