---
type: "Rule"
title: "State what an automated result covered and what it didn't before calling it done"
x-moxywolf-applies-to: ["report"]
x-moxywolf-outcome: "check"
x-moxywolf-unneeded-when: "every report is generated from the run's own record of what it covered"
x-moxywolf-forbids: {"in": "message", "pattern": "(?i)\\A(?![\\s\\S]*\\b(?:search(?:ed|es)?|check(?:ed|s)|read|look(?:ed|s)|cover(?:ed|s)|examined|compared|reviewed|scanned|tested|tried|ran|out of|\\d+ of)\\b)[\\s\\S]*?\\b(?:(?:found|finds|find|returned)[ \\t]+(?:literally[ \\t]+)?(?:no|zero|none|nothing|0)\\b|(?:no|zero|0)[ \\t]+(?:[\\w-]+[ \\t]+){1,4}(?:(?:was|were)[ \\t]+)?(?:found|matched)\\b|(?:nothing|none)[ \\t]+(?:was[ \\t]+|were[ \\t]+)?(?:found|matched)\\b|(?:didn['\\u2019]t|did not)[ \\t]+find[ \\t]+any\\b)", "miss": "The run found zero findings about password management.", "ok": "The run found zero findings about password management. It read section 3.1 only; the other 11 sections weren't part of it.", "do": "Say what the run read or searched, and what it left out, next to the zero.", "skip-fences": true, "skip-quotes": true}
x-moxywolf-missed-at: "A run read one section of a document, and the report gave its zero as the answer for the whole subject."
x-moxywolf-source: "\"You mean to tell me you literally found *zero* STIGs that had anything to do with password management?\" (2026-12-10); again 2026-12-10: \"Why only that section? We need to go through *each and every* action item within each document and find if there are matching STIG findings. Is that *not* what you did?\""
x-moxywolf-prose-home: "_shared-memory/feedback_state_what_an_automated_result_covered_and_what_it_didn_t_before_calling_it_done.md"
x-moxywolf-check: "`plugins/gstack-execution/scripts/rules.py hook` for a Project post that reports finding nothing and never says what was read or searched; whether what it says is complete stays judgment; replay: `plugins/gstack-execution/scripts/test_rules.py::Repeated.test_a_zero_with_no_coverage_is_refused` fails at `35773b8a`"
x-moxywolf-status: "enforced"
---
