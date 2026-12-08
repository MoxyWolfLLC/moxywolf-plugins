# Usability: 100x ideas in gstack (goal 100x-ideas)

Sheet: https://claude.ai/artifact/UjFRTCX3jk2VV396SHtYKq (7 tasks, answered 2026-12-08 13:29 PT, Done pressed).
No Preview: the goal changed plugin tools (gstack-execution 0.137.0), not a website.

| # | Task | Mark | Triage |
|---|------|------|--------|
| 1 | Planted-bug check on goal_clock.py | broken | Tool works and found real gaps (48 of 56 edits survived: goal_clock.py has no test file of its own). Friction was the environment (Drive read deadlock, scratch copy needed .github/CODEOWNERS). Next goal: add test_goal_clock.py and make the copy self-contained. |
| 2 | Check ledger status | broken | Fix now: no checks recorded prints nothing and exits 0; say so in words. The required GSTACK_PEER_REVIEW_DIR is by design. |
| 3 | Screen sizes in QA | broken | Not a product defect: Claude in Chrome was not connected. Re-test. |
| 4 | Time budget | broken | It worked (clock set, state running). Gap: it prints only running/wrap-up/over, not time left. Changes what the product shows: next goal. |
| 5 | Six properties | broken | Fix now: an item with no Properties: line is skipped silently; print a skipped line. Task also chose an item that has none. |
| 6 | Blind bakeoff | worked | none |
| 7 | Goes wrong on purpose | broken | Both errors checked by hand and are clear (`unreadable file: ... No such file`, `no such item ZZ-999`, exit 2). The task gave no line range, so it never ran. Sheet error. Re-test. |

Sheet defects (mine): tasks named no setup (environment variables, line ranges, a file that exists). The re-test sheet fixes this.

What became a goal: not yet drafted (needs Dorian, /gstack-goal-new).
What was fixed: task 2 as XE-065 in pull request #505 (review id in the pull request). Task 5 (XE-066, the property check's skipped line) is deferred to a later pull request.
Production decision: none; nothing to release to Production for a plugin goal.
