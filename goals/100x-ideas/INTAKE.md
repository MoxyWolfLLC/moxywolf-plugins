## Grill
- Q1: Which of the 100x ideas go in? Answer: all that fit the plugin: planted-bug check, stale proof in the ledger, screen sizes, time budget with wrap-up, six properties, blind bakeoff, and the wiring; no 100x code is copied (Dorian, GOAL.md)
- Q2: What does a builder do about the 40 details the brief check found open in items 1 to 7? Answer: follow the existing code and conventions where they answer it, otherwise take the simplest reading that keeps the item's outcome and pin it in a test (council line 9ba03c59b89d, GOAL.md)
- Q3: What if two PLAN.md lines disagree, as item 5's property-order lines did? Answer: the later round's text was removed so that a property line out of its place is reported as MISSING and the others are still judged (council line 9ba03c59b89d, PLAN.md)
- Q4: May a goal run touch the marketplace's top-level version? Answer: no, only the gstack-execution entry moves, and a move of the top-level version is a stop condition (Dorian, GOAL.md)

## Swimlane
```mermaid
flowchart LR
  subgraph dorian [Dorian]
    D1[Approves the goal pull request]
    D2[Sets the holdout secret]
    D3[Merges the goal pull request into main]
  end
  subgraph lead [Lead]
    L1[Reads the plan and takes the next item]
    L2[Builds one item on a branch]
    L3[Writes the outcome report]
  end
  subgraph helpers [Helpers]
    H1[Codex drafts and reviews the tests]
    H2[Reviewer checks the item against its criteria]
  end
  subgraph council [Council]
    C1[Settles open questions that are not reserved]
  end
  subgraph ci [GitHub/CI]
    G1[Runs the required checks]
    G2[Holds the goal branch and the pull request]
  end
  D1 --> D2 --> L1
  L1 --> L2 --> H1 --> H2
  L2 -.question.-> C1 --> L2
  H2 --> G1 --> G2 --> L3 --> D3
```

## Dorian's entries
- E1 (secret): the holdout secret GOAL_100X_IDEAS_HOLDOUT in the goal-holdout environment. Checked: `agent_token.py api GET repos/MoxyWolfLLC/moxywolf-plugins/environments/goal-holdout/secrets` returned 6 secrets, including GOAL_100X_IDEAS_HOLDOUT. Status: clear.
- E2 (permission): the app's rights on moxywolf-plugins for the pull request and the branch. Checked: `agent_token.py permissions --repo MoxyWolfLLC/moxywolf-plugins` returned contents write, pull_requests write, checks read, statuses write, environments read. Status: clear.
- E3 (ruleset): the rules on main. Checked: `agent_token.py api GET repos/MoxyWolfLLC/moxywolf-plugins/rules/branches/main` returned no deletion, no force push, a pull request with code owner review, and strict required checks. Status: clear.
- E4 (sign-in): a vendor CLI the plan calls on the Mac. Checked: `grep -ciE "vercel|supabase|gh auth" goals/100x-ideas/PLAN.md` returned 0. Status: clear.
- E5 (merge): merging the goal's pull request, since /goals/ is owned by Dorian. Checked: `grep -n "/goals/" .github/CODEOWNERS` returned line 18, `/goals/ @dorianatmoxywolf`, and no path in the Allowed paths is owned. Status: pre-approved.
