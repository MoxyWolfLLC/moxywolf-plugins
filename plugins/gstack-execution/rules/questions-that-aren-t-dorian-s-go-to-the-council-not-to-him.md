---
type: "Rule"
title: "Questions that aren't Dorian's go to the council, not to him"
x-moxywolf-applies-to: ["ask-owner"]
x-moxywolf-outcome: "check"
x-moxywolf-unneeded-when: "the model stops asking questions that aren't reserved with the gate switched off"
x-moxywolf-missed-at: "The agent asked the owner whether to do a step it was free to do."
x-moxywolf-forbids: {"in": "message", "pattern": "\\?(?![\\w.%-]+=)(?![*_)\\]\\\"'\\u201d\\u2019]*[ \\t]*\\((?:reserved:\\s*(?:delete|secret|deploy|spend|public|production|release|design|waiver)\\s*|escalated:\\s*[^)\\s][^)]*)\\))", "miss": "Both layouts work. Which one do you prefer?", "ok": "Can I spend $5 past your limit? (reserved: spend)", "do": "Settle it yourself, or ask whoever the project's instructions name (Codex, say), else the decider council. If it is the owner's (one of: delete, deploy, design, production, public, release, secret, spend, waiver), put \"(reserved: <category>)\" right after its \"?\"; if nobody else could settle it, \"(escalated: <id>)\" or \"(escalated: unrun)\".", "skip-fences": true, "skip-quotes": true}
x-moxywolf-source: "\"test every question, card or prose, against the reserved list in `council/scripts/ask_gate.py` (delete, secret, deploy, spend, public, production, release, design, waiver).\" (2026-11-30); again 2026-12-12: \"Why are you not asking these questions to the council?\"; again 2026-12-12: \"These have nothing to do with the output I want, which is the level I should be approving.\"; again 2026-12-16: \"Why are you asking me these design rules? You should be asking the council.\"; again 2026-12-23: \"You’ve got to stop asking me these questions. You should be asking these directly to Codex. You are breaking your own fucking rules.\"; again 2026-12-24: \"No, why the fuck are you asking me and not just doing it? Why do we keep coming back to the same problems you were supposed to have corrected.\""
x-moxywolf-prose-home: "`_shared-memory/feedback_questions_go_to_council.md`"
x-moxywolf-check: "`plugins/council/scripts/ask_gate.py` (question cards, a claude.ai Project's decision cards included, and questions in a session's own reply, and `plugins/gstack-execution/scripts/rules.py hook` for a question in a message posted or edited in a Project); replay: `plugins/council/scripts/test_ask_gate.py::AskGate.test_an_unmarked_project_card_is_denied_through_the_hook` fails at `879e7994`; replay: `plugins/gstack-execution/scripts/test_xe085_rounds.py::NothingTellsTheAgentToAsk.test_no_instruction_still_asks_when_rounds_run_out` fails at `fdef4f6a`"
x-moxywolf-status: "enforced"
x-moxywolf-from: ["5adbfa6b1904", "5f250fec8ab3"]
---
