---
type: "Rule"
title: "Build the outcome Dorian asked for; supporting work never becomes the project"
x-moxywolf-applies-to: ["build", "design"]
x-moxywolf-outcome: "check"
x-moxywolf-unneeded-when: "no goal can start without naming what its user will be able to do"
x-moxywolf-missed-at: "A cost question inside the goal was turned into its own goal, then a second and a third, before any mapping output existed."
x-moxywolf-source: "\"What the fuck are you talking about a Vercel export? What the fuck are you building that I need to export something from Vercel? You are supposed to be building a mapping system. What the fuck are you doing? / Get back to the fucking mapping project, and ditch all the other bullshit. I don't ever want to hear about it again.\" (2026-12-12); again 2026-12-22: \"The original objective was to build a working ontology engine. Instead, we're now spending multiple engineering cycles perfecting a credential detector inside a release verification utility.\"; again 2026-12-22: \"If two consecutive goal cycles fail to advance a product capability, stop and bring the strategic question back to me before initiating a third.\""
x-moxywolf-prose-home: "_shared-memory/feedback_build_the_outcome_dorian_asked_for_supporting_work_never_becomes_the_project.md"
x-moxywolf-check: "`plugins/gstack-execution/scripts/goal_new.py intake` (a goal's Outcome must say what a person can do when it's done; whether the line is true, and work outside a goal, stay judgment); replay: `plugins/gstack-execution/scripts/test_goal_new.py::GoalIntake.test_a_goal_that_names_nothing_a_person_can_do_is_refused` fails at `35773b8a`"
x-moxywolf-status: "enforced"
---
