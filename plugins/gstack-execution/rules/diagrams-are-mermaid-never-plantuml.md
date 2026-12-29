---
type: "Rule"
title: "Diagrams are Mermaid, never PlantUML"
x-moxywolf-applies-to: ["write-prose"]
x-moxywolf-outcome: "check"
x-moxywolf-unneeded-when: "the model never chooses PlantUML with the check switched off"
x-moxywolf-forbids: {"in": "file", "pattern": "^\\s*@start(?:uml|mindmap|wbs)\\b", "miss": "@startuml\nA -> B\n@enduml\n", "ok": "flowchart LR\n  A --> B\n", "do": "Draw it in Mermaid, left to right.", "at": "/r/flow.md"}
x-moxywolf-source: "\"all MoxyWolf diagrams (mindmaps, flowcharts, trees, swimlanes, message maps) are authored in Mermaid; PlantUML is retired; convert legacy blocks.\" (2026-06-17) and \"Any swimlane diagram he gets must come with its Mermaid code\" (Dorian's saved preference; date not recorded)"
x-moxywolf-prose-home: "`_shared-memory/feedback_mermaid_not_plantuml.md`"
x-moxywolf-check: "`plugins/gstack-execution/scripts/rules.py hook` (one shared check; its pattern and both examples are in this rule's file)"
x-moxywolf-status: "enforced"
---
