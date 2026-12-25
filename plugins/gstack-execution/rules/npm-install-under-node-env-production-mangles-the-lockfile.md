---
type: "Rule"
title: "npm install under NODE_ENV=production mangles the lockfile"
x-moxywolf-applies-to: ["run-command"]
x-moxywolf-outcome: "check"
x-moxywolf-unneeded-when: "no shell exports NODE_ENV=production"
x-moxywolf-forbids: {"in": "command", "pattern": "(?:\\bexport\\s+(?:(?!NODE_ENV=)\\w+=(?:\\\"[^\\\"]*\\\"|'[^']*'|[^\\s\\\"'])*[ \\t]+)*NODE_ENV=[\\\"']?production\\b(?:(?!\\bNODE_ENV=|\\bunset\\s+NODE_ENV\\b)[\\s\\S])*?|\\bNODE_ENV=[\\\"']?production\\b[\\\"']?[ \\t]+(?:(?!NODE_ENV=)\\w+=(?:\\\"[^\\\"]*\\\"|'[^']*'|[^\\s\\\"'])*[ \\t]+)*)\\bnpm\\b(?!(?:(?![ \\t]#)[^\\n;&|])*[ \\t](?:--include[= ][\\\"']?dev\\b|--location[= ][\\\"']?global\\b|(?:--global|-g|--no-package-lock)(?![\\w-]|[= ][\\\"']?false\\b)|--package-lock[= ][\\\"']?false\\b))(?:[ \\t]+-[\\w-]+(?:=\\S+|[ \\t]+(?!(?:i|install|add)\\b)[^\\s-]\\S*)?)*[ \\t]+(?:i|install|add)\\b", "miss": "export NODE_ENV=production\ncd app && npm install zod", "ok": "export NODE_ENV=production\ncd app && NODE_ENV=development npm install zod", "do": "Put `NODE_ENV=development` right before `npm install`, or the lockfile loses its dev and optional packages and CI fails."}
x-moxywolf-source: "\"a globally-exported `NODE_ENV=production` forces `omit=dev`, so any `npm install` rewrites package-lock.json with the dev+optional subtree pruned.\" (2026-06-19)"
x-moxywolf-prose-home: "`_shared-memory/feedback_npm_lockfile_node_env_production_prunes_optional.md`"
x-moxywolf-check: "`plugins/gstack-execution/scripts/rules.py hook` (one shared check; its pattern and both examples are in this rule's file; it knows an exported `NODE_ENV` from the command, or from its own environment for a command in this session's shell, not from another machine's profile)"
x-moxywolf-status: "enforced"
---
