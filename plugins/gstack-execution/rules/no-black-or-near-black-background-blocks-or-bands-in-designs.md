---
type: "Rule"
title: "No black or near-black background blocks or bands in designs"
x-moxywolf-applies-to: ["design"]
x-moxywolf-outcome: "check"
x-moxywolf-unneeded-when: "designs are built only from approved color tokens"
x-moxywolf-forbids: {"in": "file", "path": "\\.(?:css|scss|html?|[jt]sx|vue|svelte)$", "pattern": "(?i)(?<![\\w$-])background(?:-?color)?[\\\"']?\\s*:\\s*[\\\"'`]?(?:/\\s*|(?:[-+]?[\\d.]+(?:%|[a-z]+)?|none|(?:no-)?repeat(?:-[xy])?|round|space|fixed|local|scroll|center|top|bottom|left|right|cover|contain|auto|(?:border|padding|content)-box|[\\w-]+\\((?:[^()]|\\([^()]*\\))*\\))(?:[\\s,]+|(?=/)))*(?:#(?:[0-2]{3}|(?:[0-2][0-9a-f]){3})(?![0-9a-f])|black(?![\\w-])|rgb\\(\\s*(?:(?:[0-9]|[1-3][0-9]|4[0-7])(?:\\.\\d+)?|\\.\\d+%?|(?:[0-9]|1[0-7])(?:\\.\\d+)?%|18(?:\\.0+)?%)\\s*[, ]\\s*(?:(?:[0-9]|[1-3][0-9]|4[0-7])(?:\\.\\d+)?|\\.\\d+%?|(?:[0-9]|1[0-7])(?:\\.\\d+)?%|18(?:\\.0+)?%)\\s*[, ]\\s*(?:(?:[0-9]|[1-3][0-9]|4[0-7])(?:\\.\\d+)?|\\.\\d+%?|(?:[0-9]|1[0-7])(?:\\.\\d+)?%|18(?:\\.0+)?%)\\s*\\))|(?<![^\\s\\\"'`])(?!(?:[^\\s\\\"'`:]+:)*!?dark:)(?:[^\\s\\\"'`:]+:)*!?bg-(?:black|(?:slate|gray|zinc|neutral|stone)-9[05]0)(?![\\w/-])", "at": "/r/x.css", "miss": ".band { background: #0a0a0a; }", "ok": ".band { background: #eaf4fb; color: #111; }", "do": "Use a light brand tint behind the block. For a dark theme, set the color in a custom property inside the theme and name that here."}
x-moxywolf-source: "\"no black/near-black background blocks or bands; use light brand tints instead\" (Dorian's saved preference; date not recorded)"
x-moxywolf-prose-home: "Claude memory, preferences"
x-moxywolf-check: "`plugins/gstack-execution/scripts/rules.py hook` (one shared check on a written or edited stylesheet or page; its pattern and both examples are in this rule's file; a color named through a variable, drawn in an image or set as a gradient isn't seen)"
x-moxywolf-status: "enforced"
---
