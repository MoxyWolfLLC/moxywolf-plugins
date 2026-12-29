---
type: "Rule"
title: "Come back to Dorian only with output for him to test"
x-moxywolf-applies-to: ["ask-owner", "report"]
x-moxywolf-outcome: "check"
x-moxywolf-unneeded-when: "the owner's list of allowed interruptions is enforced on messages as well as cards"
x-moxywolf-source: "\"The only time you should be coming back to me, at this point, is when you want me to test the output. / Let me know when the fucking mapping thing is ready for me to test. That's the next fucking thing I want to hear from you.\" (2026-12-12); again 2026-12-21: \"This is bullshit. I approve a goal and you do the rest until its time for me to review the finished product.\"; again 2026-12-23: \"why would I have to do that if the rule is that I set the goal and then test production afterward?\""
x-moxywolf-prose-home: "_shared-memory/feedback_come_back_to_dorian_only_with_output_for_him_to_test.md"
x-moxywolf-check: "`plugins/gstack-execution/scripts/goal_guard.py` (`goal_authority`: an approved goal's reviewed merges into main need no second word) and `goal_new.py read` and `intake` (refuse a plan that waits on Dorian with no `Stop:` reason); questions asked outside a goal's merges and plan are not covered; replay: `plugins/gstack-execution/scripts/test_ga014_goal_authority.py::Replay.test_a_stage_with_migrations_merges_on_the_goals_approval` fails at `879e7994`"
x-moxywolf-status: "enforced"
---
