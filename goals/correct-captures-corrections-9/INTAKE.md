## Grill
- Q1: Which of the three defects does this goal fix? Answer: all three: the hook's phrase list and marker, the items file with promote, and the build proposal on a repeat (Dorian, GOAL.md)
- Q2: Does the hook call a model to classify a prompt? Answer: no; a widened phrase list and an explicit marker, since a hook has ten seconds and no key (Dorian, DESIGN.md)
- Q3: Does a `build` proposal applied to an `enforced` row downgrade it? Answer: no; the row keeps `enforced` and gains the sighting, so the check's scope is widened by the build that follows (Dorian, PLAN.md)
- Q4: How does the builder settle the brief-check entries the repository already answers? Answer: follow the existing code, the carried commits, the existing correct.md text and the conventions, else the simplest reading that keeps the outcome, pinned in a test (council line 82cd4070f580, GOAL.md)
- Q7: What does the second goal change beyond the first? Answer: it carries the first goal's three commits and fixes the eleven blocking findings of review 20261207-175217-0a13be4-6qmctvma, each pinned as a criterion in PLAN.md items 2 to 4 (Dorian, PLAN.md)
- Q8: What does the third goal change beyond the second? Answer: it carries the second goal's six commits and fixes its two holdout misses and the four blocking findings of review 20261207-185300-bc8091f-oaxb28xt, each pinned in PLAN.md items 3 and 4 (Dorian, PLAN.md)
- Q11: What does the fifth goal change beyond the fourth? Answer: it carries the fourth goal's twelve commits and fixes the three blocking findings of review 20261207-200416-2842e43-feo8nmd0: only the terminator is stripped, fields are escaped losslessly (backslash and pipe), and step 5 names agent_token.py absolutely, pushes with an upstream and merges with {} on stdin (Dorian, PLAN.md)
- Q15: What does the ninth goal change beyond the eighth? Answer: it carries the eighth goal's twenty-two commits and runs the carry procedure (start, fetch, cherry-pick, skips, the six-path diff with six arguments) through the check ledger, with a run at the tested head printing those lines for the whole-goal review (Dorian, PLAN.md)
- Q14: What does the eighth goal change beyond the seventh? Answer: it carries the seventh goal's twenty commits and states the empty-source `add` form, `add | <rule> |  | <prose home>` with two spaces between the pipes, which the seventh goal's drafted test read as one (Dorian, PLAN.md)
- Q13: What does the seventh goal change beyond the sixth? Answer: it carries the sixth goal's nineteen commits and fixes the two blocking findings of review 20261207-225233-11413e3-1llu08hf: the frontmatter is the lines between the first `---` line anywhere in the file and the next, with no closing line meaning no frontmatter, and test_corrections.py covers the backslash-pipe promote round trip (Dorian, PLAN.md)
- Q12: What does the sixth goal change beyond the fifth? Answer: it carries the fifth goal's sixteen commits and settles the one blocking finding of review 20261207-215259-f507fac-lz5ue4fh: a content CR in a proposal field becomes one space wherever it sits, the field's end included, and nothing is dropped; the carried files' byte identity is also put on the review surface as a ledger run (Dorian, PLAN.md)
- Q10: What does the fourth goal change beyond the third? Answer: it carries the third goal's nine commits and fixes its one holdout miss, one space per control character (Dorian, PLAN.md)
- Q9: How does an em-dash rule round-trip? Answer: rule equality rewrites U+2014 to the text U+2014 on both sides, so the table's rewritten cell equals the raw rule (Dorian, PLAN.md)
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
    L2[Carries goal 8's commits through the ledger, on goal/correct-captures-corrections-9]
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
- E1 (secret): the holdout secret GOAL_CORRECT_CAPTURES_CORRECTIONS_9_HOLDOUT in the goal-holdout environment. Checked: `agent_token.py api GET repos/MoxyWolfLLC/moxywolf-plugins/environments/goal-holdout/secrets` returned 6 secrets, none named GOAL_CORRECT_CAPTURES_CORRECTIONS_9_HOLDOUT; the run's finalize step carries the holdout into the goal pull request as goal-runs/correct-captures-corrections-9/holdout.py, which goal-holdout reads first (GO-002.8), so no secret is needed. Status: clear.
- E2 (permission): the app's rights on moxywolf-plugins for the pull request and the branch. Checked: `agent_token.py permissions --repo MoxyWolfLLC/moxywolf-plugins` returned contents write, pull_requests write, statuses write, workflows write, repository_selection all. Status: clear.
- E3 (ruleset): the rules on main. Checked: `agent_token.py api GET repos/MoxyWolfLLC/moxywolf-plugins/rules/branches/main` returned non_fast_forward, pull_request (0 required reviews, code owner review), and the required checks tests, goal-envelope, goal-tests, goal-holdout. Status: clear.
- E4 (sign-in): a vendor CLI the plan calls on the Mac. Checked: `grep -ciE "vercel|supabase|gh auth" goals/correct-captures-corrections-9/PLAN.md` returned 0. Status: clear.
- E5 (merge): merging the goal's pull request, since /goals/ is owned by Dorian, and this pull request also carries the DESIGN.md XE-060 amendment line. Checked: `grep -n "/goals/" CODEOWNERS` returned `/goals/ @dorianatmoxywolf`, and no path in the Allowed paths is owned. Dorian approved the first draft in chat ("approved. build it", 2026-12-07 16:49 PT) and the standing approval of 09:08 PT covers the next goal after a failed review (GO-011.3); the approving review is recorded on his instruction. Status: pre-approved.
