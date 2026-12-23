---
type: "Rule"
title: "Edit marketplace.json as text, never reserialize it"
x-moxywolf-applies-to: ["write-code"]
x-moxywolf-outcome: "check"
x-moxywolf-unneeded-when: "the file is stored unescaped"
x-moxywolf-missed-at: "A two-line version change was made by loading and rewriting the whole file."
x-moxywolf-forbids: {"in": "command", "pattern": "(?s)(?=.*marketplace\\.json).*\\bjson\\.dump\\(", "miss": "python3 -c \"import json; d=json.load(open('.claude-plugin/marketplace.json')); json.dump(d, open('.claude-plugin/marketplace.json','w'))\"", "ok": "python3 -c \"import json; print(json.load(open('.claude-plugin/marketplace.json'))['version'])\"", "do": "Replace the text of the one field that changes."}
x-moxywolf-source: "\"`.claude-plugin/marketplace.json` is stored ASCII-escaped; `json.dump(..., ensure_ascii=False)` turned a two-line version bump into a 42-line diff across twenty plugin entries.\" (2026-09-15)"
x-moxywolf-prose-home: "`_shared-memory/feedback_marketplace_json_is_ascii_escaped.md`"
x-moxywolf-check: "`plugins/gstack-execution/scripts/rules.py hook` (one shared check; its pattern and both examples are in this rule's file)"
x-moxywolf-status: "enforced"
---
