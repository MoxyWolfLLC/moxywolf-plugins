---
type: "Rule"
title: "Repos live in the GitHub shared drive, never under iCloud; no git surgery through the Cowork mount"
x-moxywolf-applies-to: ["run-command"]
x-moxywolf-outcome: "check"
x-moxywolf-unneeded-when: "clones no longer live on a Mac that syncs folders to iCloud"
x-moxywolf-forbids: {"in": "command", "pattern": "\\bgit\\s+clone\\b[^\\n;&|]*(?:/Documents/|/Desktop/|com~apple~CloudDocs)", "miss": "git clone https://github.com/o/r ~/Documents/GitHub/r", "ok": "git clone https://github.com/o/r ~/gstack-scratch/r", "do": "Clone into the GitHub shared drive, or a scratch folder under the home folder."}
x-moxywolf-source: "\"`~/Documents` syncs to iCloud; on 2026-09-22, 40 repos under `~/Documents/GitHub` lost their `.git` (a pointer to a missing `.git.nosync`), and iCloud duplicate files (`index 2`, `refs/...\" (2026-10-01)"
x-moxywolf-prose-home: "`_shared-memory/feedback_repos_live_outside_icloud.md`"
x-moxywolf-check: "`plugins/gstack-execution/scripts/rules.py hook` (one shared check; its pattern and both examples are in this rule's file)"
x-moxywolf-status: "enforced"
---
