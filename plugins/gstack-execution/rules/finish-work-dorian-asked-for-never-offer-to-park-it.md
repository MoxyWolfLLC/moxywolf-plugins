---
type: "Rule"
title: "Finish work Dorian asked for, never offer to park it"
x-moxywolf-applies-to: ["ask-owner", "post", "report"]
x-moxywolf-outcome: "check"
x-moxywolf-forbids: {"in": "message", "pattern": "(?i)(?:\\A|\\n[ \\t]*\\n)(?=(?:(?!\\n[ \\t]*\\n)[\\s\\S])*?(?:\\?(?![\\w.%-]+=)|\\bif (?:yes|no)\\b|\\bplease (?:reply|answer|say|confirm|type|approve)\\b|\\b(?:tell|let) me\\b|\\byour (?:yes|ok|okay|go-ahead|approval|word)\\b|\\bif you(?: do| still)? want\\b|\\bfor you to\\b|\\bwaits? on you\\b|\\bwaiting (?:on|for) you\\b|\\bneeds you\\b))(?=(?:(?!\\n[ \\t]*\\n)[\\s\\S])*?(?:\\b(?:park(?:ed)?|unfinished|shelved?|abandon)\\b|\\bnothing breaks\\b|\\bif you(?: do| still)? want (?:it|this|that) (?:finished|built|done|completed)\\b))(?!(?:(?!\\n[ \\t]*\\n)[\\s\\S])*?(?-i:\\(escalated:\\s*[^)\\s][^)]*\\)))", "miss": "PR 12 stays parked for now. If you do want it finished, just tell me.", "ok": "The import waits on the vendor's reply. I'm finishing the rest now.", "do": "The owner asked for the work, so finish it, or say what blocks it and what you're doing about it. Don't offer to leave it. If only the owner can say whether to go on, put (escalated: <id>) or (escalated: unrun) in that paragraph, right after its \"?\" when it is a question.", "skip-fences": true, "skip-quotes": true}
x-moxywolf-source: "\"\"if I do want it finished\"? Seriously? Yeah, I asked you to build it so that we can park it and never finish it.\" (2026-12-23)"
x-moxywolf-prose-home: "_shared-memory/feedback_finish_work_dorian_asked_for_never_offer_to_park_it.md"
x-moxywolf-check: "`plugins/gstack-execution/scripts/rules.py hook` (known wordings of the offer, in a Project post, decision card or edited message that asks something); replay: `plugins/gstack-execution/scripts/test_rules.py::AskedInAPost.test_the_post_that_offered_to_leave_it_parked_is_refused` fails at `47fa697e`"
x-moxywolf-status: "enforced"
x-moxywolf-from: ["8f4e5354b044"]
x-moxywolf-missed-at: "The session reached a spending limit it had set for itself, treated it as the owner's, and offered to leave the work parked instead of looking for a way to finish it."
x-moxywolf-unneeded-when: "no post offers to drop work the owner asked for with the check switched off"
---
