## Grill
- Q1: Which of the factory's ideas does this goal build? Answer: the run cap with superseded run PRs closed, merge-ready from the ruleset, and spend per item from the existing ledger; reviewers by risk is held for its own goal (Dorian, GOAL.md)
- Q2: How many goal runs may be in progress at once? Answer: 3 (council line 0245ff182f8f, PLAN.md)
- Q3: What happens to an earlier version's open run PR when a new version starts? Answer: closed with a comment naming the new goal; its branch is never deleted, so it can be reopened (Dorian, PLAN.md)
- Q4: How does the builder settle the brief-check entries the repository already answers? Answer: follow the existing code, DESIGN.md's item format and the repository's conventions, pinned in a test (council line ab61977eaa68, GOAL.md)
- Q6: Is this draft approved? Answer: yes, a second draft carrying the first draft's three commits with the suite run in a clean environment (Dorian, GOAL.md)
- Q5: Does cost come from Claude Code transcripts? Answer: no; per item from the spend ledger goal_spend.py already writes, with goal_spend.py unchanged (Dorian, GOAL.md)
- Q7: How does the builder settle this draft's brief-check entries? Answer: follow the carried commits, the existing code and the conventions, changing only what a criterion needs, the criterion winning where they disagree (council line 8b8e7828d705, GOAL.md)

## Swimlane
```mermaid
flowchart LR
  subgraph dorian [Dorian]
    D1[Approved the goal at 07:43 MST, the scope at 07:54 and this draft at 08:42]
    D2[Approving review on the goal PR]
    D3[Tests the run cap, merge-ready and spend report]
  end
  subgraph lead [Lead]
    L1[Intake and brief on build/goal-factory-ideas-2]
    L2[Opens the goal PR and records the approval]
    L3[Carries items 1 to 3 onto goal/factory-ideas-2, suite under env -i]
    L4[Finalize, whole-goal review, merge into main]
  end
  subgraph helpers [Helpers]
    H1[Codex drafts the goal tests and the holdout]
    H2[Gemini reads the tests in plain English]
    H3[Review lanes check the goal diff]
  end
  subgraph council [Council]
    C1[Settled the cap and the brief-check entries, lines 0245ff182f8f and ab61977eaa68]
  end
  subgraph ci [GitHub/CI]
    G1[tests, goal-envelope, goal-tests, goal-holdout]
    G2[Holds the goal branch and the pull requests]
  end
  D1 --> L1 --> H1 --> H2 --> L2 --> D2 --> L3
  C1 --> L1
  L3 --> G1 --> H3 --> L4 --> G2 --> D3
```

## Dorian's entries
- E1 (secret): the holdout secret GOAL_FACTORY_IDEAS_2_HOLDOUT in the goal-holdout environment. Checked: `agent_token.py api GET repos/MoxyWolfLLC/moxywolf-plugins/environments/goal-holdout/secrets` returned 6 secrets, none named GOAL_FACTORY_IDEAS_2_HOLDOUT; the run's finalize step carries the holdout into the goal pull request as goal-runs/factory-ideas-2/holdout.py, which goal-holdout reads first (GO-002.8), so no secret is needed. Status: clear.
- E2 (permission): the app's rights on moxywolf-plugins for the branch, the pull requests and closing superseded run pull requests. Checked: `agent_token.py permissions --repo MoxyWolfLLC/moxywolf-plugins` returned contents write, pull_requests write, statuses write, workflows write, repository_selection all. Status: clear.
- E3 (ruleset): the rules on main. Checked: `agent_token.py api GET repos/MoxyWolfLLC/moxywolf-plugins/rules/branches/main` returned non_fast_forward, pull_request (0 required reviews, code owner review), and the required checks tests, goal-envelope, goal-tests, goal-holdout. Status: clear.
- E4 (sign-in): a vendor CLI the plan calls on the Mac. Checked: `grep -ciE "vercel|supabase|gh auth" goals/factory-ideas-2/PLAN.md` returned 0. Status: clear.
- E5 (merge): merging the goal's pull request, since /goals/ is owned by Dorian. Checked: `grep -n "/goals/" .github/CODEOWNERS` returned `/goals/ @dorianatmoxywolf`, and no path in the Allowed paths is owned. Dorian approved the goal in chat ("I approve the goal. You have full authority to build this to production and merge to main.", 2026-12-16 07:43 MST, and "Yes" to this draft at 08:42 MST); the goal PR still needs his approving review on GitHub. Status: pre-approved.
