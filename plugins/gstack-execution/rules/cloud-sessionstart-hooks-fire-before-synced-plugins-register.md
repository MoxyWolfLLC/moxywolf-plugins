---
type: "Rule"
title: "Cloud SessionStart hooks fire before synced plugins register"
x-moxywolf-applies-to: ["debug"]
x-moxywolf-outcome: "retired"
x-moxywolf-unneeded-when: "plugins register before the session hooks fire"
x-moxywolf-source: "\"a plugin `SessionStart` hook never runs in a cloud (Cowork) session: the runtime fires the event at +4.7 s and registers the synced plugins' hooks at +12.5 s (measured 2026-09-02 in `/tmp/claude-preload.out`).\" (2026-09-02)"
x-moxywolf-prose-home: "`_shared-memory/feedback_cloud_sessionstart_hooks_fire_before_plugins_register.md`"
x-moxywolf-check: "retired: \"Retire all 12\" (2026-12-23)"
x-moxywolf-status: "prose-only"
---
