---
type: "Rule"
title: "Run the next review round, never ask Dorian for it"
x-moxywolf-applies-to: ["ask-owner", "post", "run-review"]
x-moxywolf-outcome: "check"
x-moxywolf-forbids: {"in": "message", "pattern": "(?i)(?:\\A|\\n[ \\t]*\\n)(?=(?:(?!\\n[ \\t]*\\n)[\\s\\S])*?(?:\\?(?![\\w.%-]+=)|\\bif (?:yes|no)\\b|\\bplease (?:reply|answer|say|confirm|type|approve)\\b|\\b(?:tell|let) me\\b|\\byour (?:yes|ok|okay|go-ahead|approval|word)\\b|\\bif you(?: do| still)? want\\b|\\bfor you to\\b|\\bwaits? on you\\b|\\bwaiting (?:on|for) you\\b|\\bneeds you\\b))(?=(?:(?!\\n[ \\t]*\\n)[\\s\\S])*?\\b(?:another|one more|(?:an? |the )?(?:extra|additional|further)|(?:two|three|four|\\d+) more|a (?:third|fourth|fifth|sixth|seventh|eighth|ninth|tenth))\\s+(?:[\\w'-]+\\s+){0,3}?(?:reviews?|rounds?)\\b)", "miss": "Allow one more code review round for the sign-in part? (reserved: waiver)", "ok": "The review found one fault. I fixed it and I'm running another review round now.", "do": "Run it. A review on work the owner asked for needs no question while it fits the approved budget: fix or disprove what is open and open the next review. The review tool stops a change at nine rounds; then change the approach, or report what blocks it. Money past the owner's monthly limit is asked as money, without naming a round.", "skip-fences": true, "skip-quotes": true}
x-moxywolf-source: "\"why ... are you asking me and not just doing it? Why do we keep coming back to the same problems you were supposed to have corrected.\" (2026-12-23)"
x-moxywolf-prose-home: "plugins/gstack-execution/commands/gstack-build.md"
x-moxywolf-check: "`plugins/gstack-execution/scripts/rules.py hook` (known wordings, in a post that asks something) and `peer_review.py`'s nine-round stop; replay: `plugins/gstack-execution/scripts/test_rules.py::AskedInAPost.test_a_question_about_another_review_round_is_refused` fails at `609889bb`"
x-moxywolf-status: "enforced"
x-moxywolf-missed-at: "The rules themselves told the agent to ask when a review ran out of rounds, and it read the round limit in an approved plan as the owner's."
x-moxywolf-unneeded-when: "no post asks the owner for a review round with the check switched off"
---
