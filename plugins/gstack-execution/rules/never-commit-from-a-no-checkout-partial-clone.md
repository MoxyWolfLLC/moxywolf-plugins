---
type: "Rule"
title: "NEVER commit from a --no-checkout / partial clone"
x-moxywolf-applies-to: ["commit", "run-command"]
x-moxywolf-outcome: "check"
x-moxywolf-unneeded-when: "git refuses a commit from an empty index"
x-moxywolf-missed-at: "A clone was made without files to save time, and the commit was judged by its diff instead of by the whole tree."
x-moxywolf-forbids: {"in": "command", "pattern": "\\bgit\\b[^\\n;&|]*\\sclone\\b[^\\n;&|]*\\s(?:--no-checkout|-n)\\b", "miss": "git clone --depth 10 --filter=blob:none --no-checkout https://github.com/o/r", "ok": "git clone --depth 1 https://github.com/o/r", "do": "A commit from this clone deletes every file it didn't check out. Use --depth 1 with a full checkout."}
x-moxywolf-source: "\"a no-checkout clone has an EMPTY index; `git checkout ref -- <paths>` stages only those paths, so a commit silently drops every other file from the branch (oc-website main lost 488 of 490 files, 2026-08-14; stigviewer main lost all 300 to a\" (2026-08-14)"
x-moxywolf-prose-home: "`_shared-memory/feedback_partial_clone_commit_drops_tree.md`"
x-moxywolf-check: "`plugins/gstack-execution/scripts/rules.py hook` (one shared check; its pattern and both examples are in this rule's file)"
x-moxywolf-status: "enforced"
---
