---
description: Draft a goal (GO-007) — brief and plan by the agent, goal tests and holdout by another model family, the plain-English reading by a third — and open the one pull request Dorian approves before /gstack-goal can run it
allowed-tools: Read, Grep, Glob, Bash, Edit, Write
argument-hint: <goal-id> "<the outcome, in Dorian's words>"
---

A goal is `goals/<id>/`: `GOAL.md`, `PLAN.md`, `tests/` and `holdout.sha256` (GO-001). `goals/README.md` holds every format `goal_brief.py check` enforces. Read it before drafting. This command drafts the folder and opens its pull request. It never approves, never merges and never starts a run.

The goal id is lowercase words joined by hyphens. An approved goal never changes, so a changed goal is a new id (`<id>-2`).

Work in a checkout of the governed repository, on a branch `build/goal-<id>` made from `origin/main`, and run the scripts from that checkout: `python3 plugins/gstack-execution/scripts/<script> ...`. Every exit but 0 means stop and fix what it names.

1. **The outcome, co-authored (GO-011.1).** Dorian gives the outcome in a few sentences. Draft the brief as a live doc he can edit and comment on (Claude Docs; load the docs skill first): his outcome in his words, what it must never do, the Scenarios in plain words, and the plan items one line each. Send him the link once. Read his edits and comments and fold them in. Anything his edits leave open goes through **Open questions** below first: only a reserved one is asked, in the doc, not in chat. One the council settles is noted in the doc as settled, with its ledger line id, and isn't posted as a question. Go on only when he says the draft is right. Pick the one DESIGN.md objective it serves. If it needs the charter loosened, stop. That's a DESIGN.md amendment for him, not a goal (GO-001.5).
2. **Brief and plan.** Turn the agreed doc into `GOAL.md` and `PLAN.md` in the README's formats, keeping his wording for the outcome and the never-do's. A brief that changes anything he agreed goes back to the doc first. When items can be built independently, add `DEPS.json` beside `PLAN.md` (GO-017; format in `scripts/swarm.py`): one entry per numbered item with a stable `id`, the `writes` it owns, `start_after` (blocks dispatch), `integrate_after` (blocks only the merge) and pinned `contracts`. Leave `max_workers` out and the swarm is as wide as the items that can start together (no `start_after`, no overlapping `writes`), at most 10 (XE-049.10); set it only to go above 10 (up to 30, GO-024) or to hold a goal narrower. A goal with a `## Hard cap` section stays at three. The runner still respects the host’s effective limit. `swarm.py check goals/<id>` must pass before the pull request opens: it refuses cycles, missing prerequisites and overlapping writes without an order. It is approved and frozen with the goal like every other file in the folder. Leave it out and the plan runs serially.
   - **Scenarios and Goal tests.** Each goal test has its own Scenario. At least one test is an `outcome` test and one an `invariant`.
   - **Allowed paths.** These are the files the items change, plus the touched plugins' `plugin.json` and `.claude-plugin/marketplace.json`. Never a `CODEOWNERS` path.
   - **Spend cap.** $50 unless Dorian names another figure (XE-049.14, his ruling of 2026-11-23), with Provider budgets that sum to no more than it. The 80% stop still applies.
   - **Stop conditions.** Include "the marketplace's top-level version moves on the goal branch" (GO-004.1). Name every deployment environment the repository reports other than `goal-holdout` (`agent_token.py api GET repos/<owner>/<repo>/environments`; on a Vercel repository that's `Preview` and `Production`) as Dorian's call, for example "a deploy to Preview or Production beyond the host's own builds on a push and on the merge into main". `goal_run.py start` refuses a goal whose stop conditions leave one out, and an approved goal can't be edited, so a miss costs a new goal folder. When merging into `main` deploys (Vercel's Git integration does), name Production as Dorian's call after his usability sign-off, for example "attaching wfa.opencontrols.ai is Dorian's call; main deploys to the project's vercel.app addresses", and check it with him in the doc (GO-011.6).
   - **Pre-mortem.** List the ways the tests could pass while the goal fails. The holdout is drafted against them.
   - **Plan items.** Each item's criteria say which output stream each message goes to and every exit code.
   - **Plain criteria (ST-002).** Load the `asd-ste100` skill and rewrite `PLAN.md`'s item criteria in its Strict mode. `GOAL.md`'s outcome and never-do's are Dorian's words and are never rewritten, and nor is any text that quotes him. The skill's suggestions and `ste-lint.py`'s findings are advice and never gate design, review, merge or release. The message to Dorian at step 7 ends with one line: `asd-ste100: <n> rewritten, <m> kept as-is` (counts combined across this run), then upstream's `Kept as-is:` line for each kept phrase; or `asd-ste100: not installed` when the skill is missing, and go on. Leave the line out when the run never reached the pass (ST-003). It goes in that message, not in the pull request body.
   - **Brief check (XE-049.16).** `goal_new.py brief-check goals/<id>` gives each `PLAN.md` item's brief to a fresh model and prints what it finds ambiguous or which named tool it can't use. Settle each entry in `PLAN.md` or `GOAL.md` where the design or the tool's own text answers it, and run it again. Every entry left open goes through **Open questions** below. Record what the council settled with `goal_new.py brief-check goals/<id> --council <file>` (`## Settled by the council`) and what stays his with `--dorian <file>` (`## Questions for Dorian`), so he sees both in the brief he approves, not as a separate stop. Fold his answers into the brief before step 7.
3. **Goal tests.** `goal_new.py tests goals/<id>` asks the gpt family (Codex, read-only) for exactly the tests the brief names and writes them with its `drafted-by` line. Never edit a drafted test by hand: that makes you a co-drafter. If one is wrong, fix the brief or plan and run `tests` again.
4. **Holdout.** `goal_new.py holdout goals/<id>` asks the same family for the holdout. It writes the file to `~/.goal-holdouts/<id>.py` (mode 600, outside every repository), writes only its hash to `holdout.sha256`, and prints the file path. The file stays there until the run's finalize step, which code (never the agent) reads, checks against the approved hash and carries into the goal pull request (GO-002.8). Never open, print or copy the holdout file.
5. **Check.** `goal_brief.py check goals/<id>`, then `goal_brief.py baseline goals/<id>`. Outcome tests must fail on `main` and invariant tests must pass. A test on the wrong side means the brief or plan was unclear: fix it and redo steps 3 and 4.
6. **Reading.** `goal_new.py read goals/<id>` asks the gemini family for the plain-English reading of every goal test. It prints the `## Plain-English reading` section with its `Read by:` line. The builder of the run will be neither family (GO-003.3), so it builds as `claude`.
7. **Pull request.** Commit `goals/<id>/` alone with the trailer `Co-Authored-By: Dorian C <dorianc@moxywolf.com>` (the brief is his as much as yours), push as the bot (`agent_token.py exec -- git push`), and open the pull request into `main` titled `Goal: <outcome in a few words> (<id>)`.
   - **The body.** The outcome, the plan's items in one line each, the spend cap, the live doc's link, a line saying the brief was co-authored with Dorian, and the reading from step 6 as printed.
   - **What to tell Dorian, in one message:** the pull request link, that it needs his approving review, and one line `council settled <n>, <m> for you`, where `<n>` counts the entries in `## Settled by the council` and `<m>` those in `## Questions for Dorian` (GO-027.5). The body carries `## Settled by the council` as written. Nothing else is his to do: there is no secret to set.
8. **After he approves:** merge the goal pull request on his instruction, pinned to the approved head. For each `## Settled by the council` entry, write the outcome (GO-027.6): `python3 "$DC" outcome --line <id> --result '{"chosen": {"q1": "<answer>"}, "reversed": false}'` when the approved head's `GOAL.md` or `PLAN.md`, wherever the answer was folded, still says it and no review comment of his changes it; otherwise `reversed: true` with what the approved head says. Then `/gstack-goal <id> --pr <N>`. Leave the holdout file where step 4 put it; the run's finalize step needs it.

## Open questions (GO-027)

Drafting a goal asks Dorian only what is his. Every open question, from his doc edits or from the brief check, goes through this, in order:

1. **Reserved?** Test it against `RESERVED` in `plugins/council/scripts/ask_gate.py` (DC-004), the one list: `delete`, `secret`, `deploy`, `spend`, `public`, `production`, `release`, `design`, `waiver`. In a goal, the spend cap and provider budgets are `spend`, the deployment environments named as his call in the stop conditions are `deploy`, and anything that loosens the charter is `design`. A reserved question is his: ask it in the doc, or record it with `--dorian` and `"reserved": "<category>"`.
2. **Otherwise, the council answers.** Draft 2 to 4 candidate answers from the design and the brief, and put the question to the decider council as caller `goal_brief`, the same way the ask gate's deny reason gives (in a cloud session through the device shell, where the gateway key is):
   ```bash
   export GSTACK_AIGATEWAY_ENV="$HOME/mnt/MoxyWolf Vault/_Shared Knowledge/Agents and Plugins/aigateway.env"
   export GSTACK_HISTORY_DIR="$HOME/mnt/GitHub/Projects/MW Plugins/06 – Engineering/peer-reviews"
   export DC="$HOME/mnt/GitHub/moxywolf-plugins/plugins/council/scripts/decider_council.py"
   python3 "$DC" ask --caller goal_brief --ref <goal id> --input <file> --questions <file>
   python3 "$DC" gate --caller goal_brief
   ```
   Settle it on Jev's answer until the gate passes and on the majority after. Fold the answer into `GOAL.md` or `PLAN.md`, and record it with `--council` (`item`, `quote`, `question`, `answer`, `line`, `votes`).
3. **The council can't settle it.** When the answer you'd act on is a tie or unavailable, record it with `--dorian` and `"escalated": "<line id>"` plus the `votes`. When `ask` can't run, use `"escalated": "unrun"`; when the question can't be put as 2 to 4 choices, `"escalated": "not_choice"`; either with a `reason`.

`brief-check --dorian` refuses an entry that is neither reserved nor escalated, so a question the council can settle can't land in his section.

## Successor goals (retired)

GO-011.9's successor goals are retired (XE-049.6, Dorian 2026-11-23). A goal whose holdout or whole-goal review failed ends, and its next goal is drafted with Dorian through steps 1 to 8 and approved like any goal. `goal_new.py successor` refuses, `goal_successor.py` refuses a successor folder inside `tests`, and `goal_run.py start` refuses a successor id.

Goals come from Dorian, from the open work under each objective, from the session handoff, from the project's Jira label, from a failed holdout or whole-goal review (GO-011.3, XE-049.6) and from usability findings that change what the product does (GO-011.5). Drafting one asks Dorian nothing beyond the live doc in step 1 and the approval in step 7.

## Any repository: local mode (GO-010)

Goal mode runs in any GitHub repository the moxywolf-agent app can reach, with no onboarding. If `goal_ready.py` reports the repository isn't set up, don't stop and don't ask Dorian for setup: draft the goal in local mode. Everything above holds except where the scripts run:

- Run every script from the moxywolf-plugins checkout, never from the target repository, and pass the target's paths: `goal_new.py tests <target>/goals/<id>`, `goal_new.py holdout <target>/goals/<id>`, `goal_new.py read <target>/goals/<id>`.
- Step 5 becomes `goal_local.py brief <target> <id>`, then `goal_local.py baseline <target> <id> --goal-dir <target>/goals/<id>`. The baseline runs the goal tests in the goal-tests container against the target's `origin/main`, with npm or pnpm dependencies installed in their own container.
- Allowed paths never include `.github/`, `goals/` or `goal-runs/`; local mode treats those as the gate.
- Push and open the pull request with `agent_token.py exec --repo <owner>/<repo>`. Dorian's approval of that pull request is the approval of the goal.

Tell Dorian once, in the pull request message, that this repository runs in local mode: the checks run on his Mac, and the goal's final pull request merges when they and the whole-goal review pass (GO-011.2), as it would in a set-up repository.
