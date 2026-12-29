---
type: "Rule"
title: "Parse vault .env files; never source them"
x-moxywolf-applies-to: ["run-command", "use-service"]
x-moxywolf-outcome: "check"
x-moxywolf-unneeded-when: "keys are read by a helper and never from a file"
x-moxywolf-missed-at: "Reading one key was treated as loading a settings file, and a bad line was printed with the key in it."
x-moxywolf-forbids: {"in": "command", "pattern": "(?:^|[;&|(]\\s*)(?:source|\\.|export \\$\\(cat)\\s+[^\\n;&|]*(?:Vault|Agents(?:\\\\? )and(?:\\\\? )Plugins)[^\\n;&|]*\\.env\\b", "miss": "source \"$HOME/MoxyWolf Vault/Agents and Plugins/apollo.env\"", "ok": "python3 read_key.py \"$HOME/MoxyWolf Vault/Agents and Plugins/apollo.env\"", "do": "Parse the file in code, so a bad line is never printed."}
x-moxywolf-source: ""
x-moxywolf-prose-home: "_shared-memory/feedback_parse_vault_env_never_source.md"
x-moxywolf-check: "`plugins/gstack-execution/scripts/rules.py hook` (one shared check; its pattern and both examples are in this rule's file)"
x-moxywolf-status: "enforced"
---
