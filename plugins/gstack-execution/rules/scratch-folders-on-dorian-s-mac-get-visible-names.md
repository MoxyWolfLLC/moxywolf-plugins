---
type: "Rule"
title: "Scratch folders on Dorian's Mac get visible names"
x-moxywolf-applies-to: ["run-command"]
x-moxywolf-outcome: "check"
x-moxywolf-unneeded-when: "scratch folders are removed automatically"
x-moxywolf-forbids: {"in": "command", "pattern": "\\bmkdir\\b[^\\n;&|]*\\s[\\\"']?(?:~|\\$HOME|/Users/[^/\\s]+)/(?:[^\\s;&|]*/)?\\.(?!claude|codex|config|ssh|github|vscode|cache|local|agents)\\w", "miss": "mkdir -p ~/GitHub/.wt/fix", "ok": "mkdir -p ~/GitHub/_scratch-fix", "do": "Finder hides names that start with a dot. Use a visible name."}
x-moxywolf-source: "\"Finder hides dot-prefixed folders, so temp work on his computer goes in a visibly named folder outside any repo, deleted when done.\" (2026-10-31)"
x-moxywolf-prose-home: "`_shared-memory/feedback_visible_scratch_folders.md`"
x-moxywolf-check: "`plugins/gstack-execution/scripts/rules.py hook` (one shared check; its pattern and both examples are in this rule's file)"
x-moxywolf-status: "enforced"
---
