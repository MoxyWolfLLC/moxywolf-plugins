## Grill
- Q1: Does the story canvas app ship with the command? Answer: yes, in this goal, for Workshop and Audit (Dorian, DESIGN.md)
- Q2: Does the app have a Quick mode? Answer: no, Quick stays in the command (Dorian, DESIGN.md)
- Q3: Which server hosts the story canvas? Answer: the Vercel project seo-research-mcp, renamed moxywolf-mcp at the switch, which is after this goal and on his word (Dorian, DESIGN.md)
- Q4: Who merges the finished work into main? Answer: the agent, on a clean review; promotion is the announcement and the host switch, and both wait for his word (Dorian, DESIGN.md)
- Q5: How does a test match a statement the files make in their own words? Answer: by keywords, letter case ignored (council line 576cd344d725, PLAN.md)
- Q6: What happens to an input field the canvas tool's schema doesn't name? Answer: it is removed, at the top level and inside each beat (council line 576cd344d725, PLAN.md)
- Q7: How does an error name a nested field? Answer: by its dotted path (council line 576cd344d725, PLAN.md)
- Q8: Does the plan fix the shapes of angles, gaps and audit? Answer: yes, after the holdout draft was refused twice: angles is an array of objects with id, title and pitch, gaps is an array of text, audit is an object with excerpt and one finding per beat (council line 08f5cad751bd, PLAN.md)
- Q9: Is the host's app list a list of paths or static imports? Answer: names and paths, loaded by one function that refuses duplicates (council line 576cd344d725, PLAN.md)
- Q10: What do the two Status lines say in the goal's pull request? Answer: STO-001 done on the merge, STO-002 building with the switch and the follow-up change open (council line 576cd344d725, PLAN.md)
- Q11: Who writes the inputs of the acceptance scenarios and road tests? Answer: the builder, from the candidate's scenarios and from workspace and vault documents named beside each fact (council line 576cd344d725, PLAN.md)
- Q12: How is Cowork exercised from the goal branch? Answer: the plugin zip is built from the goal branch, uploaded through the desktop app on the Mac, run once and removed again (council line 576cd344d725, PLAN.md)
- Q13: Does the plan define the reseller email's terms more tightly than the design? Answer: no, it keeps the design's words (council line 576cd344d725, PLAN.md)
- Q14: Does the plan copy in the files it names, such as DESIGN.md, gstack-browse.md, gstack-design.md and AGENTS.md? Answer: no, the builder reads each in the checkout (council line d2ba373c63e1, GOAL.md)
- Q15: Who decides the presentation details the design leaves open? Answer: the builder, inside the plan's criteria and the design (council line d2ba373c63e1, GOAL.md)
- Q16: Does the plan fix the finer rules of the input check? Answer: no, the builder chooses them and writes them in the test (council line d2ba373c63e1, GOAL.md)
- Q17: Does the plan name the exact client commands? Answer: no, the builder takes them from each tool's own help and writes the commands it used in the record (council line d2ba373c63e1, GOAL.md)
- Q18: Does each record state that no 4D command ran? Answer: yes, with the run's own output as what shows it (council line d2ba373c63e1, GOAL.md)
- Q19: Which model access may the acceptance runs use? Answer: Claude Code and the Claude desktop app under his Claude login on the Mac, and Codex under its own login, with no API key and no gateway spend; the Cowork check uploads the plugin zip into his desktop app and removes it afterwards (Dorian, GOAL.md)
- Q20: Why is there a second goal for STORIFY? Answer: the whole-goal review of storify-plugin ended with five blocking findings, that goal ended, and he said yes to a draft of storify-plugin-2 on 2026-12-29 at 9:56 PM PT (Dorian, GOAL.md)
- Q21: What happens to the work the first run built? Answer: this goal's first act merges the branch goal/storify-plugin at commit 182a0ee7 into its own goal branch, and each item then changes only what its lines still need (Dorian, PLAN.md)
- Q22: What do the five findings change? Answer: an error that is present counts even when it is blank, an empty title or beat text is refused, both footer checks ignore letter case, the deployed check names a failed step on any unexpected answer, and the screenshots are captured with a Playwright script (Dorian, PLAN.md)
- Q23: Do the first run's acceptance runs get made again? Answer: no, they stand, because this goal changes no file under the plugin's commands, skills or references (Dorian, PLAN.md)
- Q24: What does the agent do when the holdout draft is refused with no plan line named? Answer: run it once more, then one Codex draft with the checker's findings sealed, fix only the lines Codex calls a plan problem, and run it again; that named two lines, and the holdout was then written (council line fde43d28a100, PLAN.md)

## Swimlane
```mermaid
flowchart LR
  subgraph dorian [Dorian]
    D1[Said yes to a second goal after the first one's review blocked]
    D2[Approving review on the goal pull request]
    D3[Tests STORIFY from main]
    D4[Gives the word for the host switch and the announcement]
  end
  subgraph lead [Lead]
    L1[Brief, plan and intake on build/goal-storify-plugin-2]
    L2[Opens the goal pull request and records the approval]
    L3[Merges the first run's branch, then builds the five fixes onto goal/storify-plugin-2]
    L4[Finalize, whole-goal review, merge into main]
    L5[Tells Dorian it is on main and ready to test]
  end
  subgraph helpers [Helpers]
    H1[Codex drafts the goal tests and the holdout]
    H2[Gemini checks the holdout and reads the tests in plain English]
    H3[Review lanes check the goal diff]
  end
  subgraph council [Council]
    C1[Settled the plan's open questions and the holdout refusals, last line fde43d28a100]
  end
  subgraph ci [GitHub/CI]
    G1[tests, goal-envelope, goal-tests, goal-holdout]
    G2[Holds the goal branch and the pull requests]
  end
  D1 --> L1 --> H1 --> H2 --> L2 --> D2 --> L3
  C1 --> L1
  L3 --> G1 --> H3 --> L4 --> G2 --> L5 --> D3 --> D4
```

## Dorian's entries
- E1 (secret): the holdout secret GOAL_STORIFY_PLUGIN_2_HOLDOUT in the goal-holdout environment. Checked: `agent_token.py api GET repos/MoxyWolfLLC/moxywolf-plugins/environments/goal-holdout/secrets` returned 6 secrets, none named GOAL_STORIFY_PLUGIN_2_HOLDOUT; the run's finalize step carries the holdout into the goal pull request as goal-runs/storify-plugin-2/holdout.py, which goal-holdout reads first (GO-002.8), so no secret is needed. Status: clear.
- E2 (permission): the app's rights on moxywolf-plugins for the goal branch and the pull requests. Checked: `agent_token.py permissions --repo MoxyWolfLLC/moxywolf-plugins` returned contents write, pull_requests write, statuses write, workflows write, repository_selection all. Status: clear.
- E3 (permission): the app's rights on the private Projects repository, where item 5 commits the full acceptance record. Checked: `agent_token.py permissions --repo MoxyWolfLLC/Projects` returned contents write, pull_requests write, repository_selection all. Status: clear.
- E4 (ruleset): the rules on main. Checked: `agent_token.py api GET repos/MoxyWolfLLC/moxywolf-plugins/rules/branches/main` returned non_fast_forward, pull_request (0 required reviews, code owner review), and the required checks tests, goal-envelope, goal-tests, goal-holdout. Status: clear.
- E5 (sign-in): Claude Code on the Mac, for the acceptance runs and the Claude Code install check. Checked: `claude auth status` returned loggedIn true, authMethod claude.ai. Status: clear.
- E6 (sign-in): Codex on the Mac, for the Codex check. Checked: `codex login status` returned Logged in using ChatGPT. Status: clear.
- E7 (sign-in): Docker on the Mac, for the goal tests and the holdout. Checked: `docker info` returned exit 0. Status: clear.
- E8 (sign-in): a vendor CLI the plan calls on the Mac. Checked: `grep -ciE "vercel (whoami|deploy|link)|supabase |gh auth" goals/storify-plugin-2/PLAN.md` returned 0; the host switch on Vercel is outside this goal. Status: clear.
- E9 (ruleset): the deployment environments a goal push could reach. Checked: `agent_token.py api GET repos/MoxyWolfLLC/moxywolf-plugins/environments` returned goal-holdout alone. Status: clear.
- E10 (merge): merging the goal's pull request, since /goals/ is owned by Dorian. Checked: `grep -n "/goals/" .github/CODEOWNERS` returned `18:/goals/ @dorianatmoxywolf`, and no path in the Allowed paths is owned or in the closed lane. Dorian said "the merge to main is yours" on 2026-12-29 (2:01 PM PT) and said yes to this second goal at 9:56 PM PT; the goal pull request still needs his approving review on GitHub. Status: pre-approved.
