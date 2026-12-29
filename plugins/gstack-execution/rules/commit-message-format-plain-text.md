---
type: "Rule"
title: "Commit message format U+2014 plain text"
x-moxywolf-applies-to: ["commit"]
x-moxywolf-outcome: "check"
x-moxywolf-unneeded-when: "nobody reads commit messages in a plain-text field"
x-moxywolf-forbids: {"in": "command", "pattern": "\\bcommit\\b[^\\n;&|]*\\s-\\w*m\\s*(?:\\\"(?:\\$\\(cat <<'?\\w+'?\\n)?[^\\\"]*?|'[^']*?)(?:\\*\\*\\w|^#{1,6} \\w|^[-*] \\w)", "miss": "git commit -m \"Fix login\n\n- adds a **retry**\"", "ok": "git commit -m \"Fix login\n\nAdds a retry when the token is stale.\"", "do": "Write the message as plain sentences, with no bullets, bold or headings."}
x-moxywolf-source: "\"commit messages are always plain text, no markdown; the fallback hand-off format is two fenced blocks.\" (date not in index)"
x-moxywolf-prose-home: "`_shared-memory/feedback_github_desktop_commit_copy.md`"
x-moxywolf-check: "`plugins/gstack-execution/scripts/rules.py hook` (one shared check; its pattern and both examples are in this rule's file)"
x-moxywolf-status: "enforced"
---
