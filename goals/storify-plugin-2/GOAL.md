## Serves
Twenty-third objective: STORIFY and one host for MCP apps

## Outcome
"Implement STORIFY v0.2.0 as a standalone MoxyWolf storytelling plugin/command in MoxyWolfLLC/moxywolf-plugins. The attached ZIP is the implementation candidate; the methodology, field techniques and public teaching audit are its design and source references. Inspect the current marketplace/plugin conventions before integrating it. Do not start over or modify the 4D Blog Engine." The story canvas app ships in the same goal, for Workshop and Audit, and one host serves it beside the SEO research dashboard: "change the name of seo-research-mcp to moxywolf-mcp and let's put storify there as well". This goal builds DESIGN.md's STO-001 and the part of STO-002 that comes before the switch. This is the second version of the goal: the first run built all five items on the branch goal/storify-plugin and ended at the whole-goal review, which found five things to change; this version carries that work and changes them.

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
- the carried work is taken on trust and a plan line it doesn't meet goes unnoticed; the whole-goal review rules on every line again, with the test receipts attached this time
- a builder's brief adds a rule the plan doesn't have, as the first run's did for a blank error; a brief may only choose where the plan leaves a choice

## Settled by the council

- Item 1, “each checked in both files by keywords the test lists for that statement”: How does a test match a statement the files make in their own words: by keywords, by one exact sentence, or as the builder decides? Settled: By keywords, letter case ignored, one test method per statement. (council line 576cd344d725; jev: keywords; pplx-decider-v1.2: keywords; gpt-6-luna-decisions: keywords)
- Item 2, “with every field the `inputSchema` doesn't name removed”: What happens to an input field the schema doesn't name: refused, removed, or kept? Settled: Removed, at the top level, inside each beat, inside each angle and inside audit. The rest is returned with no default added. (council line 576cd344d725; jev: strip; pplx-decider-v1.2: strip; gpt-6-luna-decisions: keep)
- Item 2, “names the field by its dotted path”: How does an error name a nested field? Settled: By its dotted path, such as beats.S.evidence. (council line 576cd344d725; jev: dotted_path; pplx-decider-v1.2: dotted_path; gpt-6-luna-decisions: dotted_path)
- Item 2, “`angles` is an array of objects, each with `id`, `title` and `pitch`, all text”: Does the plan fix the shapes of angles, gaps, draft, hold_reason, audit and error? Settled: Yes. After the holdout draft was refused twice, the council fixed them: angles is an array of objects with id, title and pitch; gaps is an array of text; audit is an object with excerpt and one finding per beat. This replaces line 576cd344d725's answer, which left them to the builder. (council line 08f5cad751bd; jev: typed_all; pplx-decider-v1.2: typed_all; gpt-6-luna-decisions: audit_only)
- Item 3, “`apps.mjs` exports `apps`, an array of two objects, each with a `name` and a `path`”: Is the app list a list of paths the host loads, or static imports? Settled: A list of names and paths, loaded by one function that refuses duplicates. (council line 576cd344d725; jev: path_list; pplx-decider-v1.2: path_list; gpt-6-luna-decisions: path_list)
- Item 4, “`DESIGN.md` changes only in two Status lines”: What do the two Status lines say in the goal's pull request? Settled: STO-001 is done on the merge; STO-002 is building, with the switch and the follow-up change named as open. (council line 576cd344d725; jev: sto1_done_sto2_building; pplx-decider-v1.2: sto1_done_sto2_building; gpt-6-luna-decisions: sto1_done_sto2_building)
- Item 5, “the builder writes each input from `plugins/storify/tests/acceptance-scenarios.md`”: Who writes the inputs of the acceptance scenarios and road tests? Settled: The builder, from the candidate's scenarios and from workspace and vault documents, naming the document beside each fact. A fact with no document is left out. (council line 576cd344d725; jev: builder_from_documents; pplx-decider-v1.2: builder_from_documents; gpt-6-luna-decisions: builder_from_documents)
- Item 5, “with a `.plugin` zip built from the goal branch's `plugins/storify/` and uploaded through the Claude desktop app”: How is Cowork exercised from the goal branch? Settled: By building the plugin zip from the goal branch, uploading it through the desktop app on the Mac, running one invocation and removing it again. (council line 576cd344d725; jev: upload_zip; pplx-decider-v1.2: upload_zip; gpt-6-luna-decisions: upload_zip)
- Item 5, “the reseller email uses organization-level research signals only: it names no buyer”: Does the plan define organization-level signal, buyer and setup time more tightly than the design? Settled: No. The plan keeps the design's words. (council line 576cd344d725; jev: loose; pplx-decider-v1.2: loose; gpt-6-luna-decisions: loose)
- Item 1, “before the item starts, read the section `### STO-001` of `DESIGN.md`”: The brief check asked for the contents of files the plan names (DESIGN.md, gstack-browse.md, gstack-design.md, AGENTS.md, drive_roots.py, the README's install list, item 2 of the plan). Does the plan copy them in? Settled: No. The plan names each file and the builder reads it in the checkout. (council line d2ba373c63e1; jev: builder_reads_file; pplx-decider-v1.2: builder_reads_file; gpt-6-luna-decisions: builder_reads_file)
- Item 2, “the evidence labels and statuses use them”: Who decides the details the design leaves open: which of a tint and an ink is the background, how a chosen angle is marked, the wording of the unchanged-draft line and of the sentence after `building`, the labels of the other scenarios, where the capture script lives? Settled: The builder, inside the plan's criteria and the design. (council line d2ba373c63e1; jev: builder_decides_within_criteria; pplx-decider-v1.2: builder_decides_within_criteria; gpt-6-luna-decisions: builder_decides_within_criteria)
- Item 2, “the first invalid field is the one named”: Does the plan fix the finer rules of the input check: white-space-only text, the order inside a beat, a missing beats object, an empty error? Settled: No. The builder chooses them and writes them in the test. (council line d2ba373c63e1; jev: builder_decides; pplx-decider-v1.2: builder_decides; gpt-6-luna-decisions: rules_as_listed)
- Item 5, “with the marketplace added from a checkout of the goal branch”: Does the plan name the exact Claude Code, desktop app and Codex commands? Settled: No. The builder takes them from each tool's own help on the Mac and writes the commands it used in the record. (council line d2ba373c63e1; jev: builder_reads_tool_help; pplx-decider-v1.2: builder_reads_tool_help; gpt-6-luna-decisions: builder_reads_tool_help)
- Item 5, “a run's own output shows whether one ran”: Does a record state that no 4D command ran only when the run's output shows it, or always? Settled: Each record states it, as item 5's last line says. The gate hasn't passed yet, so Jev's answer stands over the two voices that would write `not verified` when the output can't show it. (council line d2ba373c63e1; jev: always_state; pplx-decider-v1.2: from_the_run_output; gpt-6-luna-decisions: from_the_run_output)

## Questions for Dorian

- Item 5, “every run is of the command `plugins/storify/commands/storify.md` defines”: The acceptance runs use Claude Code and the Claude desktop app under your Claude login on this Mac, and Codex under its own login, with no API key and no gateway spend; the Cowork check uploads the plugin zip into your desktop app and removes it afterwards. Is that the model access the runs may use? Answered: yes (Dorian, 2026-12-29 2:52 PM PT). (reserved: spend)
