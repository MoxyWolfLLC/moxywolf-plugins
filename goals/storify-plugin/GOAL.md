## Serves
Twenty-third objective: STORIFY and one host for MCP apps

## Outcome
"Implement STORIFY v0.2.0 as a standalone MoxyWolf storytelling plugin/command in MoxyWolfLLC/moxywolf-plugins. The attached ZIP is the implementation candidate; the methodology, field techniques and public teaching audit are its design and source references. Inspect the current marketplace/plugin conventions before integrating it. Do not start over or modify the 4D Blog Engine." The story canvas app ships in the same goal, for Workshop and Audit, and one host serves it beside the SEO research dashboard: "change the name of seo-research-mcp to moxywolf-mcp and let's put storify there as well". This goal builds DESIGN.md's STO-001 and the part of STO-002 that comes before the switch.

When it's done, a writer can install STORIFY from main and get an evidence-honest draft in Quick, Workshop or Audit mode.

## Non-goals
- any change under plugins/4d-blog-engine
- a Quick screen, a model, a paid call or a store behind the story canvas
- the switch of the Vercel project to moxywolf-mcp, the production deploy and the follow-up change after it (STO-002 criteria 6 and 8), which follow the merge on Dorian's word
- announcing STORIFY
- any change to what the SEO research dashboard does, or to its data
- the STIGViewer partner app
- production: no production deployment, database, address or data

## Scenarios
- Given the plugin folder, then its ten structural checks run and all ten pass
- Given a workshop canvas with six beats and valid evidence labels, then the canvas tool returns that canvas and names the story canvas page
- Given a canvas whose mode is quick, then the canvas tool refuses it and names the field
- Given the host's entry point, then its tool list holds the story canvas tool and every SEO research tool
- Given the SEO research server on its own, then it still lists its dashboard tool
- A story canvas tool that reaches a store, a network address or an environment variable must never happen
- A change under plugins/4d-blog-engine must never happen
- A draft that is published, sent or handed to the 4D Blog Engine by the command must never happen

## Goal tests
- `tests/test_storify_plugin.py::Storify.test_ten_contract_checks_pass` (outcome)
- `tests/test_storify_plugin.py::Storify.test_canvas_tool_returns_the_canvas` (outcome)
- `tests/test_storify_plugin.py::Storify.test_canvas_tool_refuses_quick_mode` (outcome)
- `tests/test_storify_plugin.py::Storify.test_host_lists_both_apps` (outcome)
- `tests/test_storify_plugin.py::Storify.test_seo_server_still_lists_its_dashboard` (invariant)

## Allowed paths
- plugins/storify/.claude-plugin/plugin.json
- plugins/storify/*.md
- plugins/storify/commands/*
- plugins/storify/skills/storify/*
- plugins/storify/references/*
- plugins/storify/tests/*
- plugins/storify/app/*
- mcp-host/*
- mcp-host/api/*
- mcp-host/tests/*
- plugins/seo-research/server/*
- plugins/seo-research/tests/*
- plugins/seo-research/README.md
- plugins/seo-research/.claude-plugin/plugin.json
- docs/evidence/storify/*
- docs/evidence/design/STO-001/*
- README.md
- DESIGN.md
- .claude-plugin/marketplace.json

## Spend cap
$50

## Provider budgets
- openrouter: $50

## Max calls
40

## Max items
5

## Max review rounds per item
3

## Stop conditions
- any goal test regresses
- a change reaches a hooks folder or any other CODEOWNERS path
- the marketplace's top-level version moves on the goal branch
- a deploy to Preview or Production beyond the host's own builds on a push and on the merge into main is Dorian's call
- a change to the Vercel project's name, root or settings is Dorian's call
- 80% of the spend cap or of Max calls is reached
- a file under plugins/4d-blog-engine would have to change to reach the outcome
- the same required check fails after two repair cycles without a resolved cause
- an unreadable gate, budget, or authority record

## Release companion
marketplace

## Pre-mortem
- the ten checks pass because the test file was edited to pass; the plan keeps the candidate's ten checks as they are and the holdout counts them
- the canvas tool passes its test and still reads an environment variable or a store; the plan has a test that runs it with both replaced by objects that fail on any use
- the host lists the canvas tool and drops or renames an SEO research tool; the plan compares the SEO tool names and schemas with the base
- the merge breaks the live dashboard because the old entry point was removed; the plan keeps it until the switch
- the acceptance summary says pass with no run behind it; each row carries the hash of its section in the full record
- the page shows a mode switch or posts a chat message; a test reads the page for both
