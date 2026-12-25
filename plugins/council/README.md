# Council — Multi-Model AI Deliberation

Four AI models debate so you get a better answer, the system gets smarter every time you use it, and now it remembers what it learned.

Council gives any Cowork user access to structured multi-model deliberation. Instead of relying on a single model's response, Council collects independent answers from multiple LLMs, has them peer-review each other anonymously, and synthesizes the best insights into one authoritative answer.

The smart router learns which questions actually benefit from full deliberation. The autoresearch loop systematically improves deliberation prompts from your actual usage data. And starting in v0.6.0, the Obsidian vault integration means Council reads organizational context before deliberating and writes decision records back to the vault afterward. Verification becomes institutional knowledge.

No backend required. Council dispatches directly to AI Gateway through its OpenAI-compatible API from within Cowork's bash sandbox.

## Setup

1. Install the plugin in Cowork.
2. Make sure the team-shared AI Gateway key file exists in the MoxyWolf Vault at
   `_Shared Knowledge/Agents and Plugins/aigateway.env` with a single line:
   ```
   AI_GATEWAY_API_KEY=vck_...
   ```
   Ask Dorian if the placeholder is still in the file. The vault must be mounted
   in your Cowork session. Council's `scripts/gateway_key.py` auto-discovers
   the file in either the Cowork bash sandbox mount or a native macOS Google
   Drive mount — no shell-rc edits required.
3. Run `/deliberate` with any question.

**Lookup order** when the dispatch script resolves the key:

1. `AI_GATEWAY_API_KEY` env var, if you've exported it for the session.
2. File at `$AIGATEWAY_KEY_FILE`, then `$GSTACK_AIGATEWAY_ENV`, if set.
3. `$MOXYWOLF_VAULT/_Shared Knowledge/Agents and Plugins/aigateway.env`.
4. Cowork bash sandbox vault mount (`/sessions/*/mnt/MoxyWolf Vault/...`).
5. macOS Google Drive vault mount (`~/Library/CloudStorage/GoogleDrive-*/Shared drives/MoxyWolf Shared Files/MoxyWolf Vault/...`).

If none of those yield a key, Council halts with a message listing every path it
tried.

**Quick sanity check** from any bash call:

```bash
python3 "${COUNCIL_PLUGIN}/scripts/gateway_key.py" --where
```

prints the source label and path the loader resolved.

## Commands

| Command | Description |
|---------|-------------|
| `/deliberate <question>` | Run a multi-model deliberation (always uses full council) |
| `/council-config` | View or modify model lineup, router mode, and settings |
| `/council-stats` | View performance metrics, routing accuracy, and deliberation history |
| `/council-optimize` | Disabled by DR-140 until the case store (CC-002) and a new optimizer exist |
| `/decide <question>` | Ask the decider council one typed question (predicate, `--choices`, or `--levels`) and see each voice, the majority and the ledger receipt |

### /deliberate Options

```
/deliberate What's the best approach to implementing RBAC for multi-tenant SaaS?

/deliberate --size small Should I use Postgres or DynamoDB for this use case?

/deliberate --fast --budget 0.05 Explain the difference between OAuth and OIDC

/deliberate --thorough Compare microservices vs monolith for an early-stage startup
```

| Flag | Values | Default | Effect |
|------|--------|---------|--------|
| `--size` | small, medium, large | medium | 2, 4, or 6 models |
| `--fast` | flag | off | Skip peer review (collect + synthesize only) |
| `--deep` | flag | off | MoA two-round collection — models see all Round 1 responses before re-answering |
| `--thorough` | flag | off | Add Collective Improvement round |
| `--template` | name | none | Use a pre-built template (code-review, architecture, writing-critique, research-synthesis, compliance-check, business-strategy) |
| `--models` | comma-separated IDs | from config | Override model selection |
| `--budget` | dollar amount | 0.15 | Max cost for this deliberation |

### /council-config Options

```
/council-config show                              # View current settings
/council-config set analyst meta/llama-3.3-70b  # Swap a model
/council-config set router always_deliberate      # Change router mode
/council-config rebuild-router                    # Manually rebuild routing rules
/council-config reset-router                      # Clear routing rules (keep history)
/council-config estimate --size large --deep      # Estimate cost for a deliberation
/council-config templates                         # List available deliberation templates
```

### /council-optimize

Disabled by DR-140. Every run, with any flag, prints the reason and stops.

## Skills

| Skill | Phase | Description |
|-------|-------|-------------|
| deliberation-engine | 6 (Active) | Core 3-stage pipeline with vault context injection, smart-router gate, MoA deep mode, templates, autoresearch, and post-deliberation vault writes |
| pattern-memory | 6 (Active) | Persistent learning with vault sync — logs outcomes, tracks value-added, detects self-preference bias, stores optimization experiments, syncs to Obsidian vault every 5th deliberation |
| smart-router | 5 (Active) | Learned routing — heuristic fallback → data-driven rules after 20+ deliberations |

## The decider council (DC-001)

The deliberation council above puts language models in a room over an open question. The decider council is its sibling for typed questions: yes or no (`predicate`, answered as a probability), pick one (`choice`), or rate against ordered levels (`score`). Three decision models from three vendors answer, so no vendor grades its own work: `typesafe-ai/jev`, `perplexity/pplx-decider-v1.2` and `openai/gpt-6-luna-decisions`, the `DECIDERS` constant in `scripts/decider_council.py` (`GSTACK_DECIDERS` overrides it). One request body is serialized once and sent to each slug on the AI Gateway's OpenAI-compatible `POST /v1/decisions` with only the leading `model` member different, concurrently, each voice bounded by one `DECIDER_TIMEOUT_MS` (8000) deadline covering the connection and the body read. The live probe of 2026-10-18 (`docs/evidence/decision-quorum-probe-2026-10-18.md`) saw all three answer in the documented shape at about $0.00002, $0.000008 and $0.00009 per call.

**Majority wins** (Dorian, 2026-10-18). For a choice, the value more than half the available voices picked; for a predicate or a score, the median. No majority (a three-way split, or fewer than two voices) is returned as `tie`, never as a pick. Availability is a property of answers, not of HTTP: a voice that times out, errors, refuses, or answers out of shape (a malformed envelope included) is `unavailable` for that question and is not counted. `quorum` is `full` when every question has at least two available voices, `degraded` when every question has one, `unavailable` when any question has none. Appends and outcome writes share one file lock, so concurrent callers on one host lose nothing. The lock holds per host only: on the Cowork mount a VM and the Mac don't exclude each other (DC-006).

**Code decides what an answer means.** The script returns probabilities and the majority and carries no bar, tier or policy. The caller's rule table turns answers into an action, and registers the function that scores an outcome in `OUTCOME_RULES` (today: `model_select`, gstack-execution's builder-tier selector, the first caller).

**Every call is on one ledger**, `$GSTACK_HISTORY_DIR/decisions/<YYYYMM>.jsonl` (else `$GSTACK_PEER_REVIEW_DIR/decisions/`, else `~/.gstack/decisions/`; MR-006: `gate` refuses with `insufficient_history` and `history: "unset"` when `GSTACK_HISTORY_DIR` is unset, so it never reads one item's slice of the history): caller, ref, each voice's answer verbatim, the majority, cost, latency, and an `outcome` the caller fills later with `decider_council.py outcome --line <id> --result '<json>'`. `decider_council.py score [--caller <name>]` prints, per caller, calls, lines with an outcome, questions agreed and ties; per voice, calls, answers, unavailable answers, agreement with the majority (n of d), ties (n of answers), mean cost, median latency, and over lines with an outcome how often the voice was right by the caller's rule; and the majority's own right-of-scored. Zeros print as zeros. `decider_council.py gate --caller <name>` exits 0 only when the caller has 20 lines with outcomes in which every question had at least two available voices, and the majority, scored over something, is at least as right as Jev alone; until then callers act on Jev's answer, as they did before. A decider that has not been scored watches before it steers.

```bash
# from any plugin, by path
python3 plugins/council/scripts/decider_council.py ask --caller my_plugin --ref item-7 --input facts.txt \
  --questions '[{"type":"choice","name":"lane","instructions":"Which lane?","choices":[{"value":"closed"},{"value":"narrow"},{"value":"wide"}]}]'
```

The output is JSON: `id` and `ledger` (the receipt), `voices` (model, status, latency, cost, `unavailable`), `answers` (per question: `majority`, `agreed`, `tie`, `available`, `by_voice`), and `quorum` (`full`, `degraded`, `unavailable`). Tests: `scripts/test_decider_council.py`, against a stub `/v1/decisions` that answers per slug.

**Where to run it (DC-006).** In a cloud session, run `decider_council.py` in the Mac's own shell (Desktop Commander), with the variables set to the Drive paths. Use the device shell only when no Mac shell is available. The Cowork mount can refuse to open a ledger file with `EDEADLK` (DR-094). Then every command prints `{"refused": "ledger_unreadable", "file": ..., "errno": "EDEADLK" | "EIO", "hint": ...}` and exits 6, never a traceback, and there's no retry. Run the same command once in the Mac shell. Test: `scripts/test_dc006_ledger_mount.py`.

## The ask gate (DC-004)

A question card (`AskUserQuestion`) reaches Dorian only when it's his to answer or the council can't settle it. `hooks/hooks.json` runs `scripts/ask_gate.py` before every card. A card passes when its `metadata.source` is `reserved:<category>`, one of `delete`, `secret`, `deploy`, `spend`, `public`, `production`, `release`, `design` and `waiver` (the one list is `RESERVED` in `ask_gate.py`), or `escalated:<line id>`. Every other card is denied, and the deny reason tells the session what to do instead:

1. Put the card's questions to the decider council as `choice` questions, the option labels as the choices, with `decider_council.py ask --caller ask_gate`. In a cloud session that runs in the Mac's own shell (Desktop Commander), the device shell only as a fallback, and once more in the Mac shell on `ledger_unreadable` (DC-006).
2. Act on Jev's answer until `decider_council.py gate --caller ask_gate` passes, then on the majority, and tell Dorian in one line what was decided and the ledger line id.
3. Re-send the card as `escalated:<line id>` only when the answer it would act on is a tie or unavailable, or as `escalated:unrun` when `ask` can't run at all, quoting any refusal.

The `ask_gate` outcome is `{"chosen": {...}, "reversed": true|false}`: what was finally done, Dorian's pick when he reversed the council. `/session-end` writes `reversed: false` on the session's open lines and lists the decisions in the handoff. A card mixing reserved and routine questions is sent as two cards. Questions asked in prose follow the same test under the team rule `_shared-memory/feedback_questions_go_to_council.md`. `GSTACK_ASK_GATE=off` turns the gate off.

**An approved goal covers its own reserved decisions (DC-004.10).** Inside a goal Dorian approved, the nine categories are the lead's call: it decides, the work goes on, and the end report lists each decision. The approval is a line in the shared gate log, `GitHub/Projects/_gate-log/gate-decisions.jsonl` (skill `council:lead`, decision `signed`, his words verbatim in `note`, the scope in `target`), written by `ask_gate.py approve --scope <id> --words "<his words>" --said-at <time>` through `record_decision.py`. Helpers check it themselves with `ask_gate.py approval --scope <id>` and cite its line id, the first 12 hex digits of the line's sha256. His last `council:lead` line for the scope decides: a later `stopped` line revokes the approval. A `reserved:` card with that scope in `metadata.scope` is refused as settled, citing the line, unless `metadata.stop` is `login` (his own GitHub login, his own act under another gate such as a `CODEOWNERS` approval, a merge with a review finding still open, a closed-lane merge or the transcript publish gate's confirmation, or a setting the agent can't change), `outside` (work outside the goal), `irreversible` (something irreversible past the goal) or `spend` (money past the spend stop). With no approval line, or no log (`GSTACK_GATE_LOG`, else the Drive folder, else `~/mnt/`), cards pass as before. Spend limits, release lanes and the other repo gates don't change. Known limit: the hook trusts the marker, so a routine card marked `reserved:` passes; the handoff's council list and `decider_council.py score --caller ask_gate` are where that shows. Test: `scripts/test_ask_gate.py`.

**Questions in a reply (DC-009).** A `Stop` hook runs `ask_gate.py stop` when a turn ends. It reads the turn's last assistant message, and each question in it (a sentence ending in `?` outside code and quotes) needs a visible tag right after its `?`: `(reserved: <category>)` from the same list, or `(escalated: <line id>)` (`unrun` when `ask` couldn't run). A tag covers only the question it follows. A reply with an untagged question is held once, with the council steps a denied card gets; the second stop always goes through, and a broken gate lets the stop through. Inside an approved goal the prose check reads only the tags. `GSTACK_ASK_GATE=off` turns it off too.

In a claude.ai Project the card is `request_decision`, or `ask_decision` in the project chat, and the same gate runs on it (DC-010). That card has no metadata field, so mark it at the end of the question text: `(reserved: <category>)` or `(escalated: <line id>)`. A question posted as a Project message needs the same tag: gstack-execution's rules hook refuses the post without it (XE-084).

## Lead mode (DC-005)

A session in lead mode reads, starts and messages background helpers, and talks to Dorian; it makes no changes itself. `hooks/hooks.json` runs `scripts/lead_gate.py` before every tool call (matcher `*`). In a session with a marker at `~/.claude/lead-mode/<session_id>`, a call from the lead (no `agent_id` in the hook input) passes only when its tool is in `ALLOWED` (reading, background helpers, talking to Dorian) or is a read-only MCP tool by name (`get_`, `list_`, `search_`, `read_`, or ending `_read`, with no write word in it). A foreground `Agent` call is refused. Everything else is denied, with a reason that says to hand the work to a helper. Helpers' calls are never stopped.

`/lead` runs `true lead-mode on`: the hook writes the marker for that session only and refuses the call with a reason beginning `lead mode on:`, which is the only confirmation (`lead mode not on:` says why it didn't). `/lead off` runs `true lead-mode off`, which deletes the marker. `/session-start ... lead mode` switches it on after the briefing. Helpers end with a summary of at most about 100 words, a proof block, a verified line, `Decided:` lines for reserved decisions made inside an approved goal and `Reserved: <stop>: <category>: <question>` lines only for DC-004.10's stops; the lead batches reserved questions per ask, as `commands/lead.md` says. `GSTACK_LEAD_GATE=off` turns the gate off. Known limits: it routes work and doesn't contain it (a lead can start a helper to do anything), it fails open, and MCP reads are judged by name. Test: `scripts/test_lead_gate.py`.

## Crews (DC-007)

A helper a lead starts can hand one build item to a local crew on a Mac: a supervisor and up to five Claude Code workers under awslabs' CLI Agent Orchestrator (CAO, pinned in `crew/CAO_VERSION`). `scripts/crew_setup.sh` installs tmux (Homebrew) and CAO (uv) if missing and installs the two profiles, `crew/mw-supervisor.md` and `crew/mw-developer.md`; it refuses off macOS with exit 2, and a second run changes nothing. `/crew <item-id> <repo> [workers]` refuses more than five workers, gives each worker its own git worktree under `~/gstack-scratch/crew-<item-id>/`, starts `cao-server` only if it isn't answering, runs the supervisor with `--auto-approve` (Dorian, 2026-12-01), names its CAO session `crew-<item-id>` and shuts down only that session (never `--all`), and stops the server only if it started it. Workers hold no GitHub credential and never push: the helper pushes and opens the pull request through `/gstack-build`. Each person runs crews on their own Mac and their own Claude plan. Test: `scripts/test_crew.py`, a full handoff on CAO's mock provider in a temporary HOME, so it spends nothing.

## How It Works

**Routing:** Before anything runs, the smart router evaluates your query. Simple factual questions go to a single model (~$0.01). Complex decisions, comparisons, and strategy questions go to the full council (~$0.08-0.12). The router starts conservative (deliberate on everything) and learns from outcomes.

**Stage 1 — Collect:** Four models answer your question independently, each with a different perspective (Analyst, Strategist, Challenger, Synthesist).

**Stage 2 — Peer Review:** Each model reviews the other three responses anonymously. The review protocol adapts by query type: voting for reasoning questions, consensus for knowledge questions.

**Stage 3 — Synthesize:** The highest-ranked model becomes chairman and synthesizes all insights into one unified answer, flagging where models agreed (high confidence) and disagreed (needs your judgment).

**Learning:** Every outcome is logged — model rankings, deliberation value-added, routing decisions, and your feedback. After 20+ deliberations, the router builds data-driven rules that get smarter over time.

**Templates:** Pre-built context wrappers for common scenarios — code review, architecture decisions, writing critique, research synthesis, compliance checks, and business strategy. Each template frames the question and suggests optimal flags.

**Self-Improvement:** disabled by DR-140. The legacy `/council-optimize` loop worked from rating fields alone, which aren't replayable cases. A new optimizer will use the CC-002 case store.

## Cost

- **Full deliberation (medium, 4 models):** ~$0.08-0.12
- **Full deliberation (fast mode):** ~$0.05
- **Full deliberation (deep mode):** ~$0.14-0.20
- **Full deliberation (thorough mode):** ~$0.12-0.16
- **Full deliberation (deep + thorough):** ~$0.20-0.32
- **Single-model shortcut:** ~$0.005-0.02
- **Optimization experiment:** ~$0.08-0.12 per benchmark query

The router automatically reduces cost by routing simple queries to single models once it has enough data to make confident decisions. Use `/council-config estimate` to preview cost for any flag combination.

## Default Model Lineup

| Slot | Model ID | Provider |
|------|----------|----------|
| Analyst | `openai/gpt-4o` | OpenAI |
| Strategist | `anthropic/claude-sonnet-5` | Anthropic |
| Challenger | `google/gemini-2.5-flash` | Google |
| Synthesist | `spacexai/grok-4.3` | xAI |

Customize via `/council-config set analyst meta/llama-3.3-70b` or any AI Gateway model ID. The router also learns which models perform best for different query categories and adjusts recommendations automatically.

## Router Modes

| Mode | Set via | Behavior |
|------|---------|----------|
| `learned` (default) | `/council-config set router learned` | Smart routing: heuristics → learned rules |
| `always_deliberate` | `/council-config set router always_deliberate` | Every query gets full council |
| `always_shortcut` | `/council-config set router always_shortcut` | Every query goes to single best model |

## Roadmap

- **Phase 1** ✅: Core deliberation pipeline with 3 commands
- **Phase 2** ✅: Persistent pattern memory — outcomes logged, model performance tracked, self-preference bias detected
- **Phase 3** ✅: Smart routing — learns when deliberation helps vs. single model suffices, dynamic model selection, routing accuracy tracking
- **Phase 4** ✅: Marketplace polish — templates, `--deep` MoA layering, cost estimator
- **Phase 5** ✅: Autoresearch — plugin's own prompts self-improve from usage data via `/council-optimize`
- **Phase 6** ✅ (current): Vault integration — reads organizational context before deliberation, writes decision records to Obsidian vault, syncs model performance and routing intelligence to vault for cross-session learning

## Replay cases (CC-002, DR-140)

A rated deliberation can be saved as a redacted replay case, only by opt-in, for a future optimizer to replay. `scripts/council_cases.py` (stdlib) does all of it:

- **Publish gate.** `stage` redacts (secrets via `session_record.py`'s patterns, emails, phone and account numbers, listed names) into owner-only staging. `scan` runs gitleaks on `case.md`. `confirm` is run by the person who staged the case, on that device, with the store's audience word for word, the `12m-rule` retention and their own words. `publish` checks all of that, scans the final manifest a second time, writes an `add` request, and then copies the case into `council-cases/<project>/<case-id>/`. A missing gitleaks binary refuses; it never passes.
- **Audience.** Until `init --audience … --approved-by … --words …` records Dorian's approval, no save question is asked and `publish` refuses with `audience not approved`. OpenControls projects (cki, living-lexicon, mwe-ner and any project whose `project-surfaces.json` names OpenControls) are excluded. Access is shared-drive membership; organizers can open even a limited-access folder.
- **One writer.** Drive has no atomic append, so only the device named in `store.json` runs `apply`. It applies inbox requests in order, and writes the ledger and index to temp files renamed into place. Every other device only drops requests.
- **Retention.** Proposal cases expire 12 months after publication. Held-out cases have no date until retired, then 12 months. `exclude` takes effect for readers as soon as it's requested. People delete folders; `delete-record` and `cleared` record each remaining copy. The store never deletes.
- **Readers** go through `lookup <case-id>`, which overlays pending excludes on the index. `init` needs a readable projects root, so every OpenControls project is found, and `--backup` names each backup that must be `cleared` after a deletion. `apply` holds a lock on the writer device.
- **verify** detects accidental and incomplete changes (hashes, the ledger chain, the writer id, Drive conflict copies). It is not tamper evidence.
- **Readiness.** `status --project <slug>` exits 0 at 15 eligible proposal and 5 eligible held-out cases, else 3. The thresholds are an operational starting point.

The store is found on the workspace or Google Drive mount, or given with `--store`. There is no Drive API writer.

## Version History

- **0.27.1**: GA-015. The reserved categories no longer cover creating a secret, a reviewed migration with a checked backup, spending inside the monthly limits, or a merge the owner's request for the work covers. Test: `scripts/test_ask_gate.py`.
- **0.27.0**: XE-090. Council runs on Vercel's AI Gateway instead of OpenRouter, with no OpenRouter fallback. `openrouter_dispatch.py` and `openrouter_key.py` are now `gateway_dispatch.py` and `gateway_key.py`, the key is `AI_GATEWAY_API_KEY` from the vault's `aigateway.env`, and saved `x-ai/` and `meta-llama/` model names still resolve. `load-openrouter-key.sh` is gone. Tests: `scripts/test_gateway_dispatch.py`.
- **0.26.1**: XE-085. The `spend` category is a purchase or a cost past a limit the owner set, never another review round. `release` covers a merge with a review finding still open in place of a rounds exception. Test: `scripts/test_ask_gate.py`.
- **0.26.0**: XE-086. The ask gate also runs on the project chat's decision card (`mcp__hearthbot__ask_decision`). Test: `scripts/test_ask_gate.py`.
- **0.25.1**: XE-084. The `release` category covers a merge only when no approved goal does. Test: `scripts/test_ask_gate.py`.
- **0.25.0**: DC-010. The ask gate runs on a claude.ai Project's decision card (`mcp__hearthbot__request_decision`), which it never saw before. The card has no metadata, so its mark is `(reserved: <category>)` or `(escalated: <line id>)` at the end of the question. Test: `scripts/test_ask_gate.py`, fired through `hooks.json`.
- **0.24.0**: DC-009. The ask gate reads a reply's prose questions: a `Stop` hook runs `ask_gate.py stop`, which holds a reply once when a question in it has no `(reserved: <category>)` or `(escalated: <line id>)` tag. Test: `scripts/test_ask_gate.py` (`StopGate`).
- **0.23.0**: DC-004.10. An approved goal covers its own reserved decisions. `ask_gate.py approve` writes Dorian's approval of a scope as a `council:lead` line in the shared gate log (through `record_decision.py`), `ask_gate.py approval` reads it back with its line id, and a `reserved:` card inside a recorded scope is refused as settled unless `metadata.stop` names one of the four stops. `lead.md`'s brief carries the scope and line id; its report shape adds `Decided:` lines and keeps `Reserved:` for the stops.
- **0.22.0**: DC-007. `/crew`, `scripts/crew_setup.sh` and the `mw-supervisor` and `mw-developer` CAO profiles: one build item on a local crew of up to five Claude Code workers, each in its own worktree. Test: `scripts/test_crew.py`.
- **0.21.0**: DC-006. Every ledger open in `decider_council.py` goes through one helper, and a refused open (`EDEADLK` or `EIO`, the Cowork mount's DR-094) answers `ledger_unreadable`, exit 6, instead of a traceback. The ask gate's reason runs the council in the Mac's own shell first. Test: `scripts/test_dc006_ledger_mount.py`.
- **0.20.0**: DC-005. Lead mode: `scripts/lead_gate.py` on every tool call allows a session in lead mode only reading, background helpers and talking to Dorian; `/lead` switches it. Test: `scripts/test_lead_gate.py`.
- **0.19.0**: XE-050. `design_clarify` joins `OUTCOME_RULES` with the ask gate's rule: design clarifications the council settles count toward its track record.
- **0.18.0**: GO-027. `goal_brief` joins `ask_gate` in `OUTCOME_RULES`, scored by the same rule: goal-draft questions the council settles count toward its track record.
- **0.17.0**: DC-004. The ask gate: a PreToolUse hook on `AskUserQuestion` sends any card not marked `reserved:<category>` to the decider council, and `decider_council.py` scores the `ask_gate` caller against what was finally done. Test: `scripts/test_ask_gate.py`.
- **0.16.0**: MR-006. The decisions ledger resolves under `GSTACK_HISTORY_DIR` when set, and `gate` refuses with `insufficient_history` and `history: "unset"` without it.
- **0.15.0**: DC-003. `decider_council.py ask --budget <file> --run <id>` checks a run's budget before each call and spends only through a dedicated, capped AI Gateway key bound to the run; `budget init|show|recover` manage the file. Bounded, not guaranteed: Vercel's budget is a soft cap. Tests: `scripts/test_dc003_*.py`.

- **0.14.0**: CC-002. Opt-in, redacted Council replay cases in the vault by project: `council_cases.py` with the publish gate, approved audience, single writer, retention, `verify` and readiness `status`. `/deliberate` asks for a rating and then, only when allowed, whether to save a case. `/council-stats cases` reports readiness. Test: `scripts/test_council_cases.py`.

- **0.13.1**: CC-001. `/council-optimize` is disabled by DR-140: it stops before any step with every flag, including `--dry-run`, and prints why. `/council-stats optimization` shows `optimizer: disabled (DR-140)`. The legacy loop's references carry a disabled line. It stays off until the case store (CC-002) and a new optimizer item exist.

- **0.13.0**: ME-004. `openrouter_dispatch.py` sends top-level `cache_control` on `anthropic/` jobs (a job's `"cache": false` opts out) and records `cache: {read, write}` from OpenRouter's `usage.prompt_tokens_details` in each result and in `_summary.json`, `null` with a reason when the fields are absent, plus `cache.requested`, so a job that never asked for caching is reported as caching not requested and not as a miss. Kept to measure whether caching pays on one-shot council calls; whether to turn it off is Dorian's call. Test: `scripts/test_openrouter_dispatch.py`.

## License

MIT — MoxyWolf LLC

The Jev router's choice margin and the calibration figures it cites come from [wuyoscar/jev-skill](https://github.com/wuyoscar/jev-skill) (MIT). The idea and the measurement are credited here; no code was copied.

The router's check that a Jev answer is well formed (an offered label, probabilities in [0, 1] that sum to 1) comes from [browser-use/jev-ultrafast](https://github.com/browser-use/jev-ultrafast) (MIT), re-expressed; no code was copied. The prompt optimizer keeps full experiment traces and reads them before proposing a change, following Meta-Harness (Lee, Nair, Zhang, Lee, Khattab and Finn, [arXiv 2603.28052](https://arxiv.org/abs/2603.28052), 2026, CC BY 4.0). The idea is re-expressed from the paper; no code was copied.

## Composio fallback

For apps with no native MCP connector, this plugin can reach them through Composio's Tool Router when the Composio connector is installed. See the `composio` plugin.
