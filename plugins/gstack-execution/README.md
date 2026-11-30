# gstack Execution Plugin

**Author:** MoxyWolf LLC
**Based on:** [gstack](https://github.com/garrytan/gstack) by Garry Tan (MIT License), with adversarial-review framing from OpenAI's [codex-plugin-cc](https://github.com/openai/codex-plugin-cc) (Apache-2.0)
**Version:** see `.claude-plugin/plugin.json` — deliberately not restated here, because a version in prose has nothing keeping it true. This README sat at 0.5.0 through sixteen minor releases.
**Requires:** Git. Optional but load-bearing: a reviewer CLI of a different model family than the builder (`codex`, `gemini`), Claude in Chrome for the browser commands, and Node with the scorer's dependency installed (`npm ci` in this directory) and a gateway key (see XE-014 below) for the packet coverage scorer.

## What this is

The factory floor. Product Orchestrator decides what to build; this plugin builds, reviews, and ships it — and, more than anything else it does, it refuses to let a change claim more than it has earned.

Adapted from Garry Tan's gstack. The adaptation that matters is not the command list: it is that every gate here reports what it examined, and a gate that examined nothing fails instead of passing.

## The rule the rest of it serves

> A check reports its coverage. A pass over zero input is a failure. Skipped is not passed.

Three of this plugin's own checks once shipped as false passes of exactly that kind — green lines over input they had never looked at. The whole verification discipline in `skills/gstack-execution/references/verification-checks.md` exists because of that, and it is injected at session start rather than left as documentation.

## The loop

`/gstack-design-doc` → `/gstack-build` → cross-tool peer review at a checkpoint → human merge.

An item is declared in `DESIGN.md` before it is built. Several items form one checkpoint, reviewed together. The review is dispatched, not blocked on. A non-pass outcome stops the loop; it never becomes a merge.

## Commands

| Command | Description | Tools Used |
|---------|-------------|-----------|
| `/gstack-design-doc` | Create or refresh `DESIGN.md` as an editable artifact; approval writes it to the repo and the project workspace mirror, commits, pushes, pulls back | Artifact + Git |
| `/gstack-build` | The coding loop: design doc gate → build one item → push + verify + pull back → cross-tool review until clean → human release handoff → record merge before done | Git + `codex`/`claude` CLI |
| `/gstack-goal-new` | Draft a goal (GO-007): brief and plan by the agent, goal tests and holdout by the gpt family, the plain-English reading by the gemini family; opens the goal pull request for Dorian's approval | Git + `codex` CLI + OpenRouter |
| `/gstack-viewer` | Opens or closes the agent-flow viewer for the goal swarm that's running (GO-025): `swarm.py goal-run` finds the run, `swarm.py viewer-start` gives the address. `always-on`, `always-off` and `always-status` install, remove or check an always-on viewer for every local session on this Mac (GO-026). Mac with `npx` only | Bash |
| `/gstack-goal` | Run an approved goal (GO-003): each plan item through `/gstack-build` onto `goal/<id>`, then one goal pull request into `main` | Git + the other tool's CLI for the reviews |
| `/gstack-review` | Structural code review with two-pass checklist | Git + Grep |
| `/gstack-plan-review` | Pre-code plan-hardening loop over PLAN.md (real Codex or fresh-context Claude critic) | Git + Grep + `codex` CLI (optional) |
| `/gstack-peer-review` | Bounded cross-tool review loop at an implementation checkpoint (Codex ↔ Claude Code), fixed contract, explicit outcomes | Git + the other tool's CLI (`codex` or `claude`) |
| `/gstack-codex-review` | Compatibility alias for `/gstack-peer-review --builder claude` | Same |
| `/gstack-verify` | Post-build check of the implementation against its plan/spec (claim table + drift report) | Git + Grep + Read |
| `/gstack-investigate` | Root cause debugging with hypothesis testing | Git + Grep + Read |
| `/gstack-cso` | Security audit: OWASP + STRIDE + supply chain + secrets | Grep + Bash |
| `/gstack-ship` | Test → review → PR pipeline, worktree-isolated with a safe-fix/escalate contract; the Ship Report carries required Verified / Unverified lines | Git + Bash |
| `/gstack-design` | Design system audit and component generation | Read + Write |
| `/gstack-qa` | Browser QA testing with bug fixing | Claude in Chrome |
| `/gstack-browse` | Quick page verification and health check | Claude in Chrome |

## Scripts

| Script | What it does |
|--------|--------------|
| `peer_review.py` | The review dispatcher: reviewer routing by model family, surface construction, content-bound findings, dispatch/collect, explicit outcomes |
| `check_ledger.py` | Runs a check with no shell and records its real exit code in a per-branch ledger under the review root (XE-034). A failure stays open until the same check, in the same directory with the same arguments, passes; `open-issues` lists what's open and what was retired. `retire` (XE-040) closes one open failure of a check that was wrong, keeping the reason and the Release Owner's words. The idea is from WXK-AI/jev-opus at `6b6b0f8` (MIT); no code copied |
| `unknowns.py` | Keeps a reviewer's open questions as revisioned ledger lines under the review root (EV-011): `record`, `update` (refused on a stale revision, nothing written), `close` (only by evidence that exists and carries enough authority: a round finding, a CI run at the head, a passed `check_ledger` run, or an observation a person entered on a release handoff), `list`; each write is one locked read-check-append. `peer_review.py round` writes one for each entry the reviewer declares in its `unknowns` list (falling back to `could not determine` / `could not verify` / `not verified` in unmet-row evidence only when it declared nothing), one line per question per review, closes a `repository` line when a later round meets its criterion, and `release` lists what's open; `close-all` closes a review's lines against one recorded observation, reachable as `peer_review.py unknowns close-all` too (EV-012); the observation may sit on any review of the same branch (EV-013). A question is never settled in the round that raised it. From morluto/rea at `7a6defa` (MIT); no code copied |
| `packet_coverage.mjs` | Scores each acceptance criterion declared for an item against the review packet, so a packet narrower than the item it claims is caught before the review opens. Typed boolean scoring through TypeSafe AI's Jev on the Vercel AI Gateway |
| `model_select.mjs` | Asks the decider council (`council/scripts/decider_council.py`: Jev, Perplexity Decider and OpenAI's decision model on the gateway's `/v1/decisions` wire, DC-001) five typed questions about an item and a rule table with asymmetric confidence bars maps the answers to a builder tier (`floor`, `standard`, `light`), written into the packet as `model_selection`; `record-release` appends the outcome beside it in a per-repository ledger, `score` prints agreement, and `route` mode is refused with `insufficient_history` until 20 scored lines at 0.90 (MR-001) |
| `release-lanes.json` (references) | The lane table GA-010 reads at `open`: `closed` paths and effects (migrations, payment, credentials, the agent's identity, workflows, deletions), `wide` ones (shared code, renames, many callers), everything else `contained`. A repository's `.gstack/release-lanes.json` replaces it whole. The closed lane never opens on its own |
| `agent_token.py` | Acts on GitHub as the `moxywolf-agent` app (GA-005): mints a one-hour token per command and passes it through the environment, never argv, output or a file. No fallback to a person's token. `permissions [--repo owner/name]` prints what that installation actually grants, which is the only thing that separates a permission the app never declared from one it declared and the installation has not accepted (GA-007) |
| `review_host.sh` | Stands up a shell where a dispatched review survives between calls. Use it whenever a review has timed out once |
| `ci_log_receipt.py` | Shortens a failed CI job's log to quotes a cheaper model picked, and keeps the receipt only if every quote is in the log byte for byte (XE-027). `peer_review.py ci-log` and the review surface use it. The idea comes from NVlabs/SoL-Pi's evidence-preserving reducer (MIT); no code is copied |
| `run_all_tests.py` | The repository's own gate. Discovers every `test_*.py` and `--selftest`, names what it examined, and **fails when it discovers none** |
| `tool_rung.py` | Answers "is there a connector for this service?" by looking. Connector → CLI → REST → browser |
| `task_graph.py` | Executable task graphs with frozen inputs, an undeclared-write sweep, a read-side fake-edge report, and a bounded in-run retry for one failed `worker` or `checker` node that opts in with `on_failure: "retry"` (XE-036): at most three dispatches per execution signature, the next attempt carries a correction packet, green siblings never move |
| `endform_workflow.py` | The E2E gate and its preflight: proves the gate *can* run before anything is pushed |
| `repo_gates.py` | Reads and configures branch protection; reports which checks actually gate a merge |
| `governance.py` | Capability grants that name what they permit rather than who may act |
| `agentflow_autostart.sh` | `install`, `uninstall` or `status` for a LaunchAgent that starts the agent-flow viewer at login on 127.0.0.1:61469 (or `AGENT_FLOW_PORT`), watching every Claude Code session under `$HOME` (GO-026). It shows local sessions only, never cloud ones, and any account on the same Mac can reach 127.0.0.1, so install it only on a Mac where that is acceptable. Rerun `install` after a Node upgrade |
| `measure.py` | Records what each gstack run cost (builder tokens from the session transcript, counted once per message; reviewer tokens as each CLI reports them) as an Obsidian note, and scores XE-012's predictions per vocabulary version. `release` calls it when `GSTACK_MEASURE_DIR` is set |
| `vocab_check.py` | Checks that DESIGN.md's item statuses and the contracts use the vocabulary in `references/vocabulary.json`, the one home for every outcome, status and round shape the dispatcher enforces |

## Agents

| Agent | Model | Tools | What it returns |
|---|---|---|---|
| `explore` | Haiku | Read, Glob, Grep | Where a symbol is defined, who calls it, which files an area touches: `path:line` and a verbatim quote, with a count of what it opened. No shell, no judgement |
| `docs` | Haiku | WebFetch, WebSearch, Read | The passage from a reference, changelog or spec, quoted, with its URL and version. No recommendation |

Reading is the cheap half of a build and the expensive half of a context window. Both agents run on Haiku with no shell because an agent that can loop on `grep \| head` burns tokens examining everything and reporting nothing. `/gstack-build` sends its mapping to them before it edits. The department agents in other plugins stay on the session's model: they produce judgements, which is the part that needs it.

## Which model builds an item (MR-001)

`model_select.mjs recommend <packet> DESIGN.md` asks the decider council (`plugins/council/scripts/decider_council.py`, DC-001) five typed questions about the item, verbatim as the script lists them. Three voices answer on one wire, `typesafe-ai/jev`, `perplexity/pplx-decider-v1.2` and `openai/gpt-6-luna-decisions`, and every voice's answers, the tier the table would give each, cost and latency are recorded in `model_selection.quorum`, with the council's ledger line id. The rule table reads Jev's answers in `shadow` and `route`, and the majority's in `quorum`:

| Question | True when |
|---|---|
| `trust_boundary` | the item changes code on a trust boundary: authentication, authorization, payment, credentials or secrets, the agent's GitHub token or app, a repository ruleset, a CI workflow, or anything that decides what an agent may do |
| `cross_file` | building it needs reasoning across more than one source file at once |
| `docs_only` | it is documentation, configuration, a status line or a version move only |
| `has_tests` | its criteria name executable tests the build must add or make pass |
| `risky` | it changes code that touches production data, money, credentials or secrets, or an irreversible action: a migration, a deletion of tracked files, a send, a payment, a merge to a protected branch (MR-002) |

A rule table in the script, not the model, maps the answers to a tier, first row that holds. Each answer is read against its own bar, and the bars are asymmetric (MR-002): spending more needs 0.30, spending less needs 0.60, because a wrong cheap pick costs a failed build and a wrong dear pick costs a few cents.

| Rule | Condition | Tier |
|---|---|---|
| `risky` | risky at or above 0.70 (`RISKY_BAR`) | `floor` (Opus 5 or higher) |
| `trust_boundary` | trust_boundary at or above 0.30 (`UPGRADE_BAR`) | `floor` |
| `cross_file` | cross_file at or above 0.30 (`UPGRADE_BAR`) | `floor` |
| `docs_only` | docs_only at or above 0.60 (`DOWNGRADE_BAR`) and has_tests below 0.50 | `light` (Sonnet) |
| `default` | anything else | `standard` (Sonnet with an Opus advisor) |

The bars are printed with the recommendation and recorded as `model_selection.thresholds`.

Three modes. `shadow`, the default: the build runs on the floor and the recommendation is only recorded; `open` refuses an item packet without a checked one. `route`, with `GSTACK_MODEL_ROUTING=route`: the tier is the one the build is told to run on, refused with `insufficient_history` until the ledger holds 20 scored shadow lines at agreement 0.90. `quorum`, with `GSTACK_MODEL_ROUTING=quorum` (DC-001.7): the table reads the majority of the three voices instead of Jev, refused with `insufficient_history` until `decider_council.py gate --caller model_select` passes (20 council lines with outcomes and at least two voices each, the majority at least as right as Jev alone); with one voice left the record is `rule: quorum_tie` and the tier is the dearest any voice gave, because a tie is not a decision. Jev unavailable is `unusable`, as before, with the other voices still on the record. `record-release` writes the release outcome onto the council line too, so `decider_council.py score --caller model_select` reads every voice against it. `record-release` appends each released item's outcome beside its recommendation in `$GSTACK_PEER_REVIEW_DIR/model-selection/<owner>-<repo>.jsonl`; `model_select.mjs score --repo <path>` prints per-tier counts, a per-rule row (how many items each rule fired for and how many cleared), overridden and routed lines apart, how many open or abandoned reviews it skipped, and `agreement` (the share of `standard` and `light` recommendations whose item cleared in at most two rounds with no blocking finding). A person's `model_selection.override: {tier, reason}` wins in both modes. Nothing here changes which model reviews.

## What a review is, and is not

Reviewer routing is a table of `{family, model, floor}`. **A reviewer sharing the builder's model family is refused before it runs** — a harness swap is not an independent mind, and a record that cannot tell the two apart is worth less than no record. A fallback to a second reviewer is permitted only across families, and is recorded *as* a fallback, because a fallback nobody recorded is a silent downgrade.

The reviewer receives the diff, the files it changes, and the code that references them — not the repository tree. Handing over the tree made reviews spend their budget reading the repository; bounding the surface took a review that had been timing out down to 67 seconds. The surface names the **callers the change did not touch**, because a change is not finished when the file it edits is consistent, but when the files depending on it still hold.

A round records which files the reviewer opened and how many it was offered. A review reporting no findings is two different events — it looked and found nothing, or it barely looked — and without the denominator they are indistinguishable. Where the filesystem cannot report reads, the round says so rather than claiming the reviewer examined nothing.

Peer-review records are written to a directory you name. There is no silent default: the old one wrote to a session-local home, so review IDs cited as evidence in this repository's own design document resolved to nothing.

## Two ways to buy a pass, and why neither is allowed

When a review will not fit the time available, the tempting fixes are to pick a faster model or to trim acceptance criteria until one completes. Both buy a pass rather than earning it, and the second is worse: criteria narrower than the declared item let a review approve something unfinished. That happened here — an item passed 13/13 with one of its criteria never built.

Move the shell instead. That is what `review_host.sh` is for.

The second one is now gated rather than trusted. Before a review opens, `packet_coverage.mjs` reads
the criteria the item declared in `DESIGN.md`, reads the packet the review would be handed, and scores
each criterion for whether the packet covers it. A criterion scoring below the floor blocks the open.
`--accept-narrow-packet` proceeds anyway and the record says so, because an override that reads like a
pass is the failure this gate exists to prevent.

Three properties of the gate matter more than the scorer behind it:

- **The score may raise a gate and never lower one.** A model that says "ship it" cannot open a door
  that was closed; it can only close one that was open. A scoring step wired the other way turns every
  miscalibration into a merge.
- **A scorer that did not run is recorded as not run.** No key, no Node, no network: the record reads
  `not_run` or `unavailable`, never `coverage verified`. This was wrong once — an unavailable scorer
  set `coverage_checked` to true — and the fix is the only reason the field means anything.
- **An unchecked review doesn't release** (XE-014). The record has four states besides `checked`:
  `not_run` (no report), `unavailable` (no key on any path), `unusable` (a key that didn't work) and
  `broken` (the scorer couldn't start). `release` refuses all four unless the Release Owner's words go
  in `--coverage-exception`, and the handoff and `SURFACE.md` both lead with the status. The key is
  read from `AI_GATEWAY_API_KEY`, then the file `GSTACK_AIGATEWAY_ENV` names, then the vault's
  `aigateway.env` on a Mac. Install the scorer with `npm ci` in this directory.
- **Scoring stays out of the dispatcher.** `coverage_verdict` reads a report and never produces one,
  so the gate can be audited, replayed and tested without a network call.

The scorer found two criteria that had been declared and never built, in items that had already passed
review. It also, once, reported zero problems over 16 of 19 criteria because a regex anchor borrowed
from Python silently dropped the last criterion of every item — which is check #1 of the verification
discipline applied to the gate itself: a pass over input it never read is a failure, whoever produced it.

The open refuses one more shape of packet (XE-025). A criterion about a place the reviewer can't see, such as the Release Owner's Mac, the vault or a local run, has to name a repository file at the reviewed head that carries its evidence, usually `docs/evidence/<item>.md`. Otherwise the open fails as `unevidenced_off_repo_criterion`. `tests.results` doesn't count, because it's the builder's own account. `--accept-off-repo-criterion` proceeds anyway and the record says so.

And one more (XE-034). If a check run through `check_ledger.py` failed on the branch and the same check hasn't passed since, the open fails as `open_check_failure` and names each one. `--accept-open-failure "<reason>"` proceeds and records the reason word for word. `state.json` and the first line of `SURFACE.md` carry `ledger_status`: `clear`, `overridden`, or `none` for a branch that never used the ledger, which opens but shows it. The rule that only the same check can clear a failure comes from WXK-AI/jev-opus at `6b6b0f8` (MIT); no code was copied.

Two more things the surface carries (EV-010, EV-011). `PROVENANCE.json` names, for every file the reviewer is handed, where its bytes came from (`repository`, `ci_log`, `handler_output`, `fetched`, or `executor` for the dispatcher's own notes) and whether it is untrusted content; the builder writes it from each file's origin and the surface is `unusable` if any entry is missing. The reviewer reports a directive found inside untrusted content as a finding with `category: embedded_instruction` and does not follow it; the dispatcher refuses to let such a finding block. And the second line of `SURFACE.md` shows how many unknowns are open on the branch and how many embedded instructions the prior round reported; the open questions' own text is in `UNKNOWNS.md`, labelled untrusted, because a reviewer wrote it. Both ideas are from morluto/rea at `7a6defa` (MIT); no code was copied.

And one about what the reviewer is shown (XE-035). A file an acceptance criterion names by exact path always reaches the reviewer. On disk it sits outside the 25-file cap and takes no caller slot. An API reviewer, which is sent the surface as text under a 400,000-character cap, gets the diff, the changed files, the named files and then callers, in that order. If the cap would still drop a named file, changed files over 40,000 characters go as their hunks in `CHANGE.diff`, largest first, and the round record's `sent` list marks each one `as: diff_hunks`. If that isn't enough, or a named file can't be read, the review opens as `unusable`, names the file and takes no round. The round checks again against the reviewer that actually runs, so a fallback to an API reviewer is caught there. An API reviewer still isn't sent `dirs/`, `evidence/`, or the `dependencies/` files no criterion names.

## Licence and provenance

MIT, following gstack. Adversarial-review framing adapted from codex-plugin-cc (Apache-2.0). The verification discipline, the peer-review contract, the review surface and the gates are MoxyWolf's.

## Text the loop didn't write (TB-002)

Reviewer output, CI logs, pull request and issue bodies, fetched pages and retrieved memory go into
prompts inside one enclosure, defined once in
`skills/gstack-execution/references/untrusted-enclosure.md` and written by `scripts/enclosure.py`.
`test_untrusted_enclosure.py` fails if the rule gets a second home or an ingesting place stops
loading it.

**What it's worth:** it marks the boundary, it doesn't enforce it. The one number available, from the
external response's revised edition (2026-09-20), is executed adversarial actions falling from 60% to
30% on a synthetic benchmark whose traces and harness weren't published. That's a speed bump on
unverified evidence. TB-001 and TB-003 are the controls.

## Task context and artifact relationships

Optional versioned context now complements the existing executable workflows. Nodes select the artifacts they need, require accepted inputs, and refuse stale inputs or blocking questions before dispatch. Reports retain portable handoff digests and artifact relationships support transitive impact queries. An artifact that declares `attest` is checked against its source file at its revision before dispatch; one that does not remains a declaration. Unscoped nodes receive an empty-selection handoff, not `None`. See [Versioned decision context](skills/gstack-execution/references/task-graph-contract.md#versioned-decision-context) for the schema and `scripts/graph_context.py` commands. These records carry evidence, not approval authority; context changes conservatively invalidate packet-dependent work.

## Version history

- **0.121.0**: GO-027. Drafting a goal sends open questions that aren't reserved under DC-004 to the decider council (caller `goal_brief`). `goal_new.py brief-check --council` writes `## Settled by the council` into `GOAL.md`, and `--dorian` takes only reserved or escalated entries. `/gstack-goal-new` gains *Open questions*.
- **0.120.2**: the goal sandbox image gains python3-pytest (pinned, by apt), so a goal test may run the candidate's pytest suites inside the sandbox; `goal_sandbox.Dockerfile` amended, new image name. Authorized by Dorian 2026-11-25 (16:15 PT, "ask codex") on Codex's pick (a).
- **0.119.1**: SM-013: Taskade is retired; paths that pointed into Taskade now point at the project's GitHub/Projects folder.
- **0.119.0**: XE-049. Reviews get two rounds and a later round blocks only on what it was checking; an item is marked done in its own pull request; a goal is its brief and one pull request, with the run record and versions on the goal branch and no automatic successor; a `light` lane merges status-line, version, docs and existing-test changes on green CI; goals go as wide as their independent items (up to 10), tests run in parallel (`run_all_tests.py --jobs`), and a whole-goal review runs in parallel lanes.
- **0.118.0**: GO-026. `agentflow_autostart.sh` and `/gstack-viewer always-on|always-off|always-status` install an always-on agent-flow viewer per Mac as a LaunchAgent, for local Claude Code sessions only.
- **0.117.0**: XE-048. `run_all_tests.py` starts every suite without `GSTACK_HISTORY_DIR`, so a test that isolates itself with a temporary review folder can't write fixtures into the real history folder.
- **0.116.0**: XE-047 and MR-006. Tests that pretend no reviewer is installed also hide `GSTACK_OPENROUTER_ENV`. The model-selection ledger resolves under `GSTACK_HISTORY_DIR` when set, `route` and `quorum` refuse with `insufficient_history` and `history: "unset"` without it, and `review_host.sh` carries the variable.
- **0.115.0**: XE-046 and MR-005. The verification hook skips its block on a fresh `startup` when the session already has it, and re-sends it after compaction. The route gate counts standard and light recommendations toward its 20.
- **0.114.0**: GO-025. `/gstack-viewer [stop] [<goal-id>]` starts or stops the swarm's agent-flow viewer without the caller knowing the run folder. `swarm.py goal-run [<id>]` prints the swarm folder of the one goal running a swarm, or of a named goal (ended or not); several running or none is refused, naming the ids, and it writes nothing. It runs from the installed plugin; `goal_run.py` is unchanged.
- **0.112.1**: GO-024. `/gstack-goal-new` step 2 recommends up to 30 workers for an ordinary goal whose plan has enough independent work, where it said 20. The default stays three, an omitted `max_workers` means three, a goal with a `## Hard cap` section is still refused above three, and the host ceiling still holds a run at its recorded limit. `swarm.py` is unchanged. A new test in `test_swarm.py` shows a host record of 20 holds a width of 30 at 20.
- **0.112.0**: SR-003. `spec_review.py` reserves each scope's worst case in a local spend ledger before its first request and refuses (`budget_refused`) when the reservation would pass `stop_usd`; it settles once from `usage.iterations`, keeps the full reservation when accounting is uncertain, and stops the run (`budget_overrun`) after a scope that cost more than it reserved. `budget init` and `budget show` manage the ledger; rates live in `spec_review_prices.json`. `dispose` records that a contradiction is disproved, bound to the record file's sha256, on Dorian's quoted words; `check` sets it aside until the next run. Records carry a `review_id`.
- **0.111.0**: GR-004. `review_reconcile.py score` reports `manifest_sha256` as the hash of the manifest's core, with `width` removed, by the one rule GR-001's `manifest` already uses (`review_run.core_sha`), so one manifest run at width 3 and at width 5 names one value and `compare` can reach AC2's rule instead of refusing. A file that is not a manifest object with a width is refused.
- **0.110.0**: GR-002. `review_reconcile.py` dedupes findings from many review lanes by cited clause and class, scores them one to one against a pre-labeled key (matches, repeats, misses, false blockers) by each finding's own evidence (never pooled across findings) with no model, and compares two runs by AC2's stated rule, refusing reports with different manifests or limits, or whose `meta.decision_sound` is not true (soundness is set upstream by GR-001's acceptance check). A Council dispute goes out only when GR-001's ledger accepts the dispatch; with the gate closed the finding stays open in the packet. (0.108.0 is reserved for GR-001, which merges first.)
- **0.109.0**: GR-001. `scripts/review_run.py` holds a multi-lane review's limits in one ledger (1 fan-out and 2 rechecks, 10 Codex calls, 2 Council disputes, $1.00, a 90-minute deadline; a flag only lowers a limit, a Council dispatch is refused until the ledger's `council_gate` is opened by a named ruling), fixes its jobs in a manifest that may differ between runs only in `width`, and runs each lane as a process group under `timeout`, stopped and confirmed gone at the deadline. `peer_review.py` gains `codex_argv`, the one Codex command builder both use; its behavior is unchanged.
- **0.108.0**: GR-003. `review_lessons.py` turns a closed review finding into a lesson. `capture` keeps a finding that closed with verified evidence (a verified false alarm too; an unresolved objection or a consensus is refused) as a row in `review-lessons.md`, which uses `mistake_ledger.py`'s eight columns and its validation, plus a replay-case file with the evidence sha256 values, a deterministic check, a revalidate-by date and a retire condition. `preflight` loads only lessons that are not stale, not retired, still match their evidence and are recorded verified, lists each skipped lesson with its reason, runs each loaded check first, and rebuts a "text changed" claim only when the object's sha256 is equal at both heads; a behavior claim still goes to review. `capture` refuses a check or retire rule that could not run; `preflight` re-validates every saved case with the same rule and skips an invalid one with its reason, needs `--old`, and a checked file absent at either head is skipped, never reported equal. It prints its report, writes no file and writes no bytecode. Tests: `test_review_lessons.py`.
- **0.107.1**: `/gstack-goal-new` step 2 says to set `max_workers` explicitly for ordinary goals that can use more than three workers (up to 20 on the current Cowork host); omitted means three, and the runner still respects the host's effective limit.
- **0.107.0**: An approved ordinary goal can explicitly opt into more than three workers. Three remains the default. Opted-in runs recheck dispatch before sending and back off when the host refuses a launch. No retest or successor changes.
- **0.106.0**: GO-017. Parallel builds: a goal approved with `DEPS.json` beside `PLAN.md` builds independent items together (up to three workers, one coordinator, `scripts/swarm.py`) and integrates them in dependency order; `goal_run.py next` hands the coordinator every unmerged item and `merged` refuses an item whose integration prerequisites haven't merged. A goal without `DEPS.json` runs serially as before. The swarm's budget is a dispatch budget, not a spend cap: each worker's full reservation stays charged, and a goal that needs a hard dollar cap is refused. Protected review and security work stays out of the swarm.
- **0.105.0**: GA-012. A release on the Release Owner's coverage exception is in force as `closed` in every lane: `release` writes the handoff (in the wide lane the exception answers only the coverage gate; ledger, links and unknowns still refuse), its instruction quotes the exception and says only the owner merges, and `record-release` records the owner's merge as `human_merge_recorded` and any agent merge of it as `agent_merge_out_of_lane`. Found when PR #348 was refused in the wide lane.
- **0.104.1**: ST-003. `/gstack-design-doc` and `/gstack-goal-new` end their report with one `asd-ste100: <n> rewritten, <m> kept as-is` line (or `not installed`), so a reader can tell the pass ran.
- **0.104.0**: ST-002. `/gstack-design-doc` runs the `asd-ste100` skill over each new or changed item before the two-reviewer step (criteria in Strict mode, other text STE-flavored), and `/gstack-goal-new` runs it over `PLAN.md`'s criteria. Text that quotes Dorian, and a goal's outcome and never-do's, are never rewritten. Advice only: nothing gates on it, and a missing skill is reported, not fatal.
- **0.103.0**: XE-045. `peer_review.py goldfish <packet> --builder claude|codex` runs one fresh process of the builder's own tool over the review surface before `open` and records, per criterion, whether the surface alone shows it is met. It only advises: `open` records `goldfish: ran_at_head | ran_earlier | absent` from the pre-passes since the previous `open`, appends its own marker, and never refuses on it, and nothing in `round`, `collect`, `release` or `record-release` reads it. `peer_review.py goldfish-count --repo <path>` quotes the field for one repository's reviews and names the drop condition when it holds. Idea from google/elephant-goldfish-model (Apache-2.0), no code copied.
- **0.102.1**: XE-044. The coverage scorer reads four-letter item ids (`PIPE-002`), amending XE-037.2; five letters stay outside the grammar.
- **0.102.0**: GO-011.9, successor goals. A goal whose holdout fails or whose whole-goal review blocks is followed by `goals/<id>--s1/` (then `--s2/`) with no approval from Dorian: `goal_new.py successor` starts it with the brief copied word for word plus one `Succeeds <goal>:` paragraph; `goal_successor.py`, a step of the required `tests` check, refuses one that changes any section of the brief but Scenarios, Goal tests and Pre-mortem, or anything outside its folder; CODEOWNERS leaves the two successor folder names unowned; `goal_brief.py verify` accepts the root goal's approval for it; `goal_run.py review-failed` ends a run whose whole-goal review blocked after finalize and names the successor.
- **0.101.6**: `peer_review.py open` no longer skips the `data_use` rule for a packet with no owner: a policy that denies repository or history access, lacks a classification or doesn't allow the reviewer is refused first (`refused: data_use: denied: ...`, exit 2); only the owner comparison is left to today's `malformed_packet` refusal. Whole-goal review of review-packet-ready-6, F1.
- **0.101.5**: goal review-packet-ready-6, item 5. `commands/gstack-peer-review.md` and `peer-review-contract.md` list the refusals `open` and `round` make before dispatch, their messages and exit code 2, and say the surface reads the head commit, never the working tree.
- **0.101.4**: goal review-packet-ready-6, item 4. `changed_files` reads `git diff --name-only -z` and splits on NUL, so a changed file named with a space, tab or newline is surfaced whole with its head bytes and an escaping link so named is still refused.
- **0.101.3**: goal review-packet-ready-6, item 3 (MOXY-159). The review surface reads every changed file, caller, dependency and criterion-named file from the reviewed head with `git ls-tree`/`git show`, never the working tree, so a review opened from a checkout on another branch carries the head's bytes; a path the head lacks is surfaced as `(deleted at head <sha>)`. A symlink is judged by the link the head commits (mode 120000) and still refused when it escapes the repository. Two `test_criterion_files.py` tests that expected a named file removed only from the checkout to be unusable now expect the head's bytes (Dorian's call #3, option b, in review-packet-ready-3).
- **0.101.2**: goal review-packet-ready-6, item 2. `peer_review.py open` refuses a packet with no attached coverage report (`refused: coverage: not attached`) unless given `--accept-narrow-packet`, and a `tests.ledger_runs` run whose recorded commit isn't the packet's head (`refused: tests.ledger_runs: run <id> is at <sha|none>, head is <sha>`, full SHAs); `round` makes the ledger check for the runs its `--ledger-run` names, against the head after its `--head`. Each refusal is on standard error, exit 2, before a review id, folder, reviewer call or recorded round. Order at `open`: `data_use`, coverage, ledger, then today's checks. `task_graph.py` peer nodes open with `--accept-narrow-packet` and an exclusion saying why. Fixtures without coverage gain a scored report; four `test_ledger_evidence.py` tests that expected a recorded rejected round for a stale named run now expect the refusal (Dorian's call #1, option b).
- **0.101.1**: goal review-packet-ready-6, item 1. `peer_review.py open` refuses a packet with no `data_use` block, an empty one, or one that denies the reviewer it would choose, before it makes a review id, a folder or a reviewer call: `refused: data_use: missing` or `refused: data_use: denied: <reason>` on standard error, exit 2. A missing block used to surface only at the first round, after the review existed. The fixture packets in `test_check_ledger.py`, `test_criterion_files.py` and `test_off_repo_criterion.py` gain the block; their assertions are unchanged. Test: `test_peer_review.py`.
- **0.101.0**: SR-002. `spec_review.py run|check <doc> --constraints` reviews the Goal and Constraints sections alone and keeps `reviews/spec-review/constraints.json`. Each contradiction carries a `scope`; while the constraints record is clean, an item's contradiction scoped `constraints` (none of its requirements names the item) is listed by `check` and doesn't fail the item. With that record missing, stale or open, it blocks as before, and so does an entry with no `scope` or one naming the item. Five reviews of ME-002 to ME-004 had each stopped on a different clash between two existing constraints.
- **0.100.0**: ME-002 and ME-003. `spec_review.py` sends top-level `cache_control` on every request, so `pause_turn` resumes and the advisor reminder read the cached prompt, and its record gains `cache: {read, write}` summed from the API's usage (`null` with `cache_reason` when any response lacks the fields). Its default advisor is `claude-fable-5-2`. `peer_review.py`'s Claude reviewer launches with `--advisor` (`GSTACK_CLAUDE_ADVISOR`, default `fable`; `off` drops it); a requested advisor that `DISABLE_TELEMETRY` or `CLAUDE_CODE_DISABLE_ADVISOR_TOOL` turns off is `review_unavailable`, and the round record carries `reviewer_advisor` with `seen` read from `modelUsage`, or `null` with the reason. Test: `test_claude_advisor.py`.
- **0.99.4**: XE-043. The wide lane's link gate takes a finding citing `dirs/<i>-<repo>/<n>.txt`, the bundle the dispatcher writes when a criterion names a directory (XE-033), when a round of the review recorded writing it. Two passing reviews of one item were refused `release_blocked` on follow-up findings that cited the bundle. A `dirs/` path no round wrote, a stale link, a missing record or any other unverifiable check still fails the gate.
- **0.99.3**: The GitHub root is `Shared drives/GitHub` on the MoxyWolf Google shared drive (loader-stub spec v9, D5). `/gstack-build`'s pull-back and `/gstack-design-doc`'s repo fallback name it instead of `~/GitHub`.
- **0.99.2**: MR-001 fix. `model_select.mjs` bounds each named file's head by characters (`FILE_HEAD_CHARS`, 8000) as well as lines, and marks a cut with `head_truncated_at_chars`. A one-line 243 KB fixture had passed the 60-line cap whole, so Jev answered HTTP 400 and every item naming that file was `unusable` and couldn't open a review. MR-001.7 amended: an override below `floor` for a trust-boundary or risky item is refused with `override_below_floor`, in a quorum tie too (any answering voice's bars count). Unchanged here and where MR-001's other parts live: `plugins/gstack-execution/commands/gstack-build.md` (Step 3), `plugins/gstack-execution/scripts/goal_run.py` and `plugins/gstack-execution/scripts/task_graph.py` (routing carried to a launcher), `plugins/gstack-execution/skills/gstack-execution/references/peer-review-contract.md` (the questions, table, modes and score).
- **0.99.1**: XE-042. The wide lane's link gate takes a finding citing `evidence/ci-<run id>.json`, the run record the dispatcher wrote for a run the round read, as it takes CI logs and summaries (GO-016.2). Review `20261104-142043-5d5739c-ms_slbcz` (#283) ended `fixes_verified` and was refused on one follow-up finding citing that file.
- **0.99.0**: SR-001. Before an item is built, `spec_review.py` checks its requirements against each other and against Goal and Constraints: one Claude API call, a Sonnet 5.5 executor consulting a Fable 5.1 advisor, over the item's section with status lines dropped, so a status move doesn't invalidate it. An item is a `### ID` section or a table row in the design-doc template's format. Each item gets its own record, `reviews/spec-review/<id>.json`, carrying the sha of exactly the text sent, so a batch passes when each of its items does; a turn that never consults the advisor writes no record; `check` refuses `spec_review_missing`, `spec_review_stale` or `spec_review_open`. `/gstack-plan-review` runs it as Round 0, `/gstack-build` Step 2 sends a contradiction down the amendment path, and `peer_review.py open` refuses an item packet without a passing check. The credential is the vault file `GSTACK_ANTHROPIC_ENV` names, and nothing else. Vocabulary 1.13.0.
- **0.98.0**: GA-011. Into a goal branch the closed lane is deferred: `release --target goal/<id>` records `lane_in_force: wide` and checks the wide gates, so a migration item merges on a clean review, and `record-release` records the agent's merge as autonomous. The goal pull request into main is reviewed over the whole goal's diff, decides closed, and `goal_guard.final_merge_allowed` refuses it until the Release Owner's merge-instruction is on it: one instruction per goal, where the change reaches main. Before this, the gate sat on every item and the goal pull request into main had none. Vocabulary 1.12.0 adds `lane_in_force`. Also: `check_ledger.py retire` (XE-040); `goal_run.py may` exits 2 on a malformed call instead of escalating (GO-013); `goal_calls` no longer reads code as hostnames or env vars; a holdout that only missed a package says so; the coverage scorer installs `ai` into `~/.gstack/scorer/` when the installed plugin has none; drafted tests may not patch `socket`; the wide lane takes CI-log-only unverifiable links.
- **0.97.0**: GO-012. The delivery record (`state["delivery"]`) is written by `goal_run.py start` from the approval it verifies, with `final` and the brief's declared `## Release companion` and `## Required checkouts`; `propose` and `may merge main` bind the finalized head, pull request and review into it, and `complete` records the merge while only `resume` ends the run once the release record, the companion and every required checkout are observed. One function, `goal_guard.release_relationship`, holds the reviewed-head rule; the merge gate, delivery planning, `complete` and `record-release` read it. Carries the preserved delivery implementation (`goal_delivery.py`, `graph_context.py`, bounded recovery, checkout synchronization) and the review-161517 fixes, which never reached `main` through goals through-merge 1 to 5 and completion 1 to 3.
- **0.96.0**: SM-010. `references/verification-checks.md` opens with the standing operating rule, verify before recommending commitment; the six checks follow under `## Checks`, unchanged. The verification-discipline hook injects the file verbatim, so the rule reaches every session it already reached.
