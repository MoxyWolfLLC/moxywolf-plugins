---
type: "Rule"
title: "Questions that aren't Dorian's go to the council, not to him"
x-moxywolf-applies-to: ["ask-owner"]
x-moxywolf-outcome: "check"
x-moxywolf-unneeded-when: "the model stops asking questions that aren't reserved with the gate switched off"
x-moxywolf-missed-at: "With the review route blocked, the session treated a technical choice as the owner's and posted a decision card. The gate watched only the other question tool, so nothing ran."
x-moxywolf-source: "\"test every question, card or prose, against the reserved list in `council/scripts/ask_gate.py` (delete, secret, deploy, spend, public, production, release, design, waiver).\" (2026-11-30); again 2026-12-12: \"Why are you not asking these questions to the council?\"; again 2026-12-12: \"These have nothing to do with the output I want, which is the level I should be approving.\"; again 2026-12-16: \"Why are you asking me these design rules? You should be asking the council.\""
x-moxywolf-prose-home: "`_shared-memory/feedback_questions_go_to_council.md`"
x-moxywolf-check: "`plugins/council/scripts/ask_gate.py` (question cards, a claude.ai Project's decision cards included, and questions in a session's own reply; a message posted into a Project is unchecked); replay: `plugins/council/scripts/test_ask_gate.py::AskGate.test_an_unmarked_project_card_is_denied_through_the_hook` fails at `879e7994`"
x-moxywolf-status: "enforced"
---
