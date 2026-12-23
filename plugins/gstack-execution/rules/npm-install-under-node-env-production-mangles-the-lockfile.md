---
type: "Rule"
title: "npm install under NODE_ENV=production mangles the lockfile"
x-moxywolf-applies-to: ["run-command"]
x-moxywolf-outcome: "check-to-build"
x-moxywolf-unneeded-when: "no shell exports NODE_ENV=production"
x-moxywolf-source: "\"a globally-exported `NODE_ENV=production` forces `omit=dev`, so any `npm install` rewrites package-lock.json with the dev+optional subtree pruned.\" (2026-06-19)"
x-moxywolf-prose-home: "`_shared-memory/feedback_npm_lockfile_node_env_production_prunes_optional.md`"
x-moxywolf-check: ""
x-moxywolf-status: "prose-only"
---
