## Grill
- Q1: Which of the three defects does this goal fix? Answer: all three: the hook's phrase list and marker, the items file with promote, and the build proposal on a repeat (Dorian, GOAL.md)
- Q2: Does the hook call a model to classify a prompt? Answer: no; a widened phrase list and an explicit marker, since a hook has ten seconds and no key (Dorian, DESIGN.md)
- Q3: Does a `build` proposal applied to an `enforced` row downgrade it? Answer: no; the row keeps `enforced` and gains the sighting, so the check's scope is widened by the build that follows (Dorian, PLAN.md)
- Q4: How does the builder settle the brief-check entries the repository already answers? Answer: follow the existing code, the carried commits, the existing correct.md text and the conventions, else the simplest reading that keeps the outcome, pinned in a test (council line 82cd4070f580, GOAL.md)
- Q7: What does the second goal change beyond the first? Answer: it carries the first goal's three commits and fixes the eleven blocking findings of review 20261207-175217-0a13be4-6qmctvma, each pinned as a criterion in PLAN.md items 2 to 4 (Dorian, PLAN.md)
- Q5: Is the items file's `at` the date of the correction or of the run? Answer: the date the correction was given (council line a98f2a21b25e, PLAN.md)
- Q6: Merge method for the Projects pull request /correct opens? Answer: a merge commit, the call's default (council line a98f2a21b25e, PLAN.md)

## Swimlane
```mermaid
flowchart LR
  subgraph dorian [Dorian]
    D1[Approved the goals in chat, 16:49 PT, standing approval]
    D2[Tests /correct on the next correction]
  end
  subgraph lead [Lead]
    L1[Opens the goal pull request and records the approval]
    L2[Carries goal 1's commits, fixes the findings, on goal/correct-captures-corrections-2]
    L3[Finalize, whole-goal review, merge into main]
  end
  subgraph helpers [Helpers]
    H1[Codex drafts the goal tests and the holdout]
    H2[Gemini reads the tests in plain English]
    H3[Review lanes check the goal diff]
  end
  subgraph council [Council]
    C1[Settled the brief-check entries, lines a98f2a21b25e and 82cd4070f580]
  end
  subgraph ci [GitHub/CI]
    G1[tests, goal-envelope, goal-tests, goal-holdout]
    G2[Holds the goal branch and the pull request]
  end
  D1 --> L1 --> H1 --> H2 --> L2
  C1 --> L1
  L2 --> G1 --> H3 --> L3 --> G2 --> D2
```

## Dorian's entries
- E1 (secret): the holdout secret GOAL_CORRECT_CAPTURES_CORRECTIONS_2_HOLDOUT in the goal-holdout environment. Checked: `agent_token.py api GET repos/MoxyWolfLLC/moxywolf-plugins/environments/goal-holdout/secrets` returned 6 secrets, none named GOAL_CORRECT_CAPTURES_CORRECTIONS_2_HOLDOUT; the run's finalize step carries the holdout into the goal pull request as goal-runs/correct-captures-corrections-2/holdout.py, which goal-holdout reads first (GO-002.8), so no secret is needed. Status: clear.
- E2 (permission): the app's rights on moxywolf-plugins for the pull request and the branch. Checked: `agent_token.py permissions --repo MoxyWolfLLC/moxywolf-plugins` returned contents write, pull_requests write, statuses write, workflows write, repository_selection all. Status: clear.
- E3 (ruleset): the rules on main. Checked: `agent_token.py api GET repos/MoxyWolfLLC/moxywolf-plugins/rules/branches/main` returned non_fast_forward, pull_request (0 required reviews, code owner review), and the required checks tests, goal-envelope, goal-tests, goal-holdout. Status: clear.
- E4 (sign-in): a vendor CLI the plan calls on the Mac. Checked: `grep -ciE "vercel|supabase|gh auth" goals/correct-captures-corrections-2/PLAN.md` returned 0. Status: clear.
- E5 (merge): merging the goal's pull request, since /goals/ is owned by Dorian, and this pull request also carries the DESIGN.md XE-060 amendment line. Checked: `grep -n "/goals/" CODEOWNERS` returned `/goals/ @dorianatmoxywolf`, and no path in the Allowed paths is owned. Dorian approved the first draft in chat ("approved. build it", 2026-12-07 16:49 PT) and the standing approval of 09:08 PT covers the next goal after a failed review (GO-011.3); the approving review is recorded on his instruction. Status: pre-approved.
