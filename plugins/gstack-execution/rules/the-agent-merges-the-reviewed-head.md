---
type: "Rule"
title: "The agent merges the reviewed head once review and required checks pass"
x-moxywolf-applies-to: ["merge", "ask-owner"]
x-moxywolf-outcome: "check"
x-moxywolf-unneeded-when: "the merge happens by itself when the review and the checks pass"
x-moxywolf-missed-at: "A question in a post to the project asked for money, listed the merge as part of the yes, and offered to leave the work unfinished as the other choice. The hook read the post, but no rule told it what to look for."
x-moxywolf-terms: ["DR-113", "merge instruction"]
x-moxywolf-forbids: {"in": "message", "pattern": "(?i)(?:\\A|\\n[ \\t]*\\n)(?=(?:(?!\\n[ \\t]*\\n)[\\s\\S])*?(?:\\?(?![\\w.%-]+=)|\\bif (?:yes|no)\\b|\\bplease (?:reply|answer|say|confirm|type|approve)\\b|\\b(?:tell|let) me\\b|\\byour (?:yes|ok|okay|go-ahead|approval|word)\\b|\\bif you(?: do| still)? want\\b|\\bfor you to\\b|\\bwaits? on you\\b|\\bwaiting (?:on|for) you\\b|\\bneeds you\\b))(?=(?:(?!\\n[ \\t]*\\n)[\\s\\S])*?(?:\\b(?:merges?|unmerged)\\b))(?!(?:(?!\\n[ \\t]*\\n)[\\s\\S])*?(?-i:\\(reserved:\\s*release\\s*\\)))", "miss": "Can I spend $5 to finish PR 12? (reserved: spend) If yes: one review, then the merge.", "ok": "PR 12's review is clean, so I merge it now.\n\nCan I spend $5 past your limit? (reserved: spend)", "do": "Merge it yourself once the review and the required checks pass, and leave the merge out of the question. Only a merge that is still the owner's stays (a protected file's approval, or a closed lane that no approved goal covers): put (reserved: release) in that paragraph, right after its \"?\" when it is a question.", "skip-fences": true, "skip-quotes": true}
x-moxywolf-source: "\"why would I have to do that if the rule is that I set the goal and then test production afterward?\" (2026-12-23); again 2026-12-23: \"Again, *why* are you asking me to merge? I thought we corrected this?\""
x-moxywolf-prose-home: "`plugins/gstack-execution/skills/gstack-execution/references/peer-review-contract.md` (DR-113)"
x-moxywolf-check: "`plugins/gstack-execution/scripts/goal_guard.py` (`goal_authority`, GA-014), for an approved goal's merges into main; a pull request outside a goal is not covered; replay: `plugins/gstack-execution/scripts/test_ga014_goal_authority.py::Replay.test_a_stage_with_migrations_merges_on_the_goals_approval` fails at `879e7994`; and `plugins/gstack-execution/scripts/rules.py hook` for a Project post, decision card or edited message that asks the owner something and names a merge in the same paragraph; replay: `plugins/gstack-execution/scripts/test_rules.py::AskedInAPost.test_the_post_that_asked_for_money_and_named_the_merge_is_refused` fails at `47fa697e`"
x-moxywolf-status: "enforced"
---
