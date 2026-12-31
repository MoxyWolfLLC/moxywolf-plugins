---
type: "Rule"
title: "Come back to Dorian only with output for him to test"
x-moxywolf-applies-to: ["run-goal", "merge", "ask-owner"]
x-moxywolf-outcome: "check-to-build"
x-moxywolf-unneeded-when: "the owner's list of allowed interruptions is enforced on messages as well as cards"
x-moxywolf-source: "\"The only time you should be coming back to me, at this point, is when you want me to test the output. / Let me know when the fucking mapping thing is ready for me to test. That's the next fucking thing I want to hear from you.\" (2026-12-12); again 2026-12-21: \"This is bullshit. I approve a goal and you do the rest until its time for me to review the finished product.\"; again 2026-12-23: \"why would I have to do that if the rule is that I set the goal and then test production afterward?\"; again 2026-12-22: \"This is bullshit. I approve a goal and you do the rest until its time for me to review the finished product.\"; again 2026-12-30: \"Check the rules – you do not need me for a PR. I have already approved the goal, which means that I don’t have to do anything until I have to check everything that you merged into Main.\""
x-moxywolf-prose-home: "_shared-memory/feedback_come_back_to_dorian_only_with_output_for_him_to_test.md"
x-moxywolf-check: "`plugins/gstack-execution/scripts/goal_guard.py` (`goal_authority`: an approved goal's reviewed merges into main need no second word) and `goal_new.py read` and `intake` (refuse a plan that waits on Dorian with no `Stop:` reason); questions asked outside a goal's merges and plan are not covered; replay: `plugins/gstack-execution/scripts/test_ga014_goal_authority.py::Replay.test_a_stage_with_migrations_merges_on_the_goals_approval` fails at `879e7994`"
x-moxywolf-status: "planned"
x-moxywolf-from: ["1d164aff0695", "79ee53176015"]
x-moxywolf-missed-at: "The agent waited for the owner on a pull request that belonged to a goal he had already approved."
---
