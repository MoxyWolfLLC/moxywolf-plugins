# project-init

Cowork project lifecycle for MoxyWolf projects — scaffold once with `/init-project`, start every session with `/session-start`, end every session with `/session-end`.

## What it does

This plugin handles three phases of a MoxyWolf Cowork project:

### `/init-project` — first-time setup

When you start a new Cowork project, run `/init-project` to scaffold the Project Instructions. It assumes these two MoxyWolf roots are mounted in Cowork → Folders (team rules live in `GitHub/Projects/_shared-memory/`):

1. **MoxyWolf Vault** (`Shared drives/MoxyWolf Shared Files/MoxyWolf Vault`)
2. **GitHub** (`Shared drives/GitHub`)

Project files store each root by that tail. `scripts/drive_roots.py` finds the absolute path on whichever Mac you're on, because Google Drive names the account folder differently from Mac to Mac (SM-012).

It asks for your project name and whether the project is org-shared (`GitHub/Projects/<NAME>/`) or vault-only, then opens the **native Finder picker** so you can select each active GitHub repo (no typing folder names). Then it generates tailored Project Instructions following the canonical MoxyWolf template.

The filled-in instructions are saved to the project's `00 – Project Hub/cowork-project-instructions.md` for future reference and displayed in chat for you to paste into Cowork → Settings → Project Instructions.

### `/session-start` — every-session resume

When you open a new Cowork session on an already-configured project, run `/session-start [project-name]`. It:

- Resolves which project (uses the argument or lists candidates)
- Reads the saved `cowork-project-instructions.md` to learn the workspace and GitHub repo(s)
- Ensures the two roots are mounted for this session. It resolves their absolute paths on this Mac with `scripts/drive_roots.py` (skipping `@gtempaccount.com` folders), then requests any missing one: on-computer via `mcp__cowork__request_cowork_directory`, in the cloud in one `device_request_folder_access` call
- **Reads `cowork-session-handoff.md`** (written by the previous session's `/session-end`) and surfaces its "What landed", "Open work", and "Suggested opening line" at the top of the briefing
- Surfaces a focused briefing: handoff state, kanban P0/P1 tasks, recent decisions, open GitHub PRs and issues
- Asks what you want to focus on first, with options pulled from the handoff first (then kanban)

You go from "fresh Cowork window" to "loaded and oriented" in one step.

### “Hand this to opencontrols” — move work to the other Cowork account

Say it at any point in a session. Claude pushes the work, writes the message, opens the pull request that wakes the other account, and gives you the link. It works the other way with “hand this to moxywolf”.

### `/session-end` — every-session wrap-up

When you're done for the day (or wrapping a focused session), run `/session-end [project-name]`. It:

- Resolves which project (argument, mounted-folder inference, or picker)
- Scans the conversation for what shipped, what's still open, the commit/push state of the active repo(s), and procedural reminders
- Composes a canonical-structured handoff document
- **Refreshes each writable GitHub repo's `README.md`** against a canonical 16-section structure (Header + badges, TOC, Environments, Quick Start, Architecture with Mermaid, Database Schema with ERD, Data Initialization, Key Features, API / Server Actions, Common Workflows, Troubleshooting, Security, Technology Stack, Project Structure, Deployment, License). Read-only repos are skipped. The README refresh is committed directly as its own atomic commit so it pushes alongside the code it documents.
- Writes it to **`[project]/00 – Project Hub/cowork-session-handoff.md`** — fixed filename, overwritten each session, Drive versioning preserves history
- Optionally (`--archive` flag) also writes a dated copy to `00 – Project Hub/Session Handoffs/handoff-YYYY-MM-DD-HHMM.md`
- **Automatically runs `/obsidian-update`** at the end to capture durable knowledge — decisions, research findings, meeting discussions, cross-project insights, action items, new contacts — into the MoxyWolf vault. You no longer need to remember to run `/obsidian-update` separately.

The next time you run `/session-start [project-name]`, that handoff is the first thing the briefing surfaces.

### `/refresh-project-instructions` — migrate or re-stamp an existing project

Run this once per existing project to move it to the loader-stub model, or any time the vault stub spec changes. It:

- Reads the canonical spec `MoxyWolf Vault/_Shared Knowledge/Agents and Plugins/project-instructions-loader-stub.md` (the single source of truth — skeleton + on-disk fixes)
- Applies the spec's surgical on-disk reconciliation directives to this project's `cowork-project-instructions.md` (idempotent; preserves customizations; never regenerates the file)
- Emits this project's loader stub for pasting into Cowork → Settings → Project Instructions

Because the content lives in the vault spec, changing a project-instruction rule is a vault edit + a per-project run of this command — no plugin update. Safe to re-run, including across machines.

### `/init-goal-mode` — is a repository ready for goal mode?

Checks one repository against the seven things goal mode needs in its own `main` (GO-008): the bot's access and a `main` default branch, a `DESIGN.md` with objectives, Dorian on the gate paths in `CODEOWNERS`, the pinned `tests` and goal workflows, the goal-mode scripts, `main`'s rules and the `goal-holdout` environment. It prints `ready`, `missing` or `unknown` for each and says who closes each gap. Read-only. Another repository becomes ready through its onboarding pull request: its own check pins (GO-005.7), the goal workflows and scripts, and its ruleset and environment.

## How to use

**To set up a new project:** type `/init-project` or say "set up a new project", "init a new Cowork project", "configure project instructions". The skill walks through the rest interactively with Finder pickers for folder selection.

**To resume an existing project:** type `/session-start [project-name]` or say "resume [project]", "start a session for [project]", "load [project] context". The skill mounts the standard roots and surfaces the briefing.

**To end a session:** type `/session-end [project-name]` or say "session-end", "end session", "wrap session", "save handoff". The skill writes the handoff that `/session-start` will read tomorrow.

**To migrate or refresh a project's instructions:** type `/refresh-project-instructions` in that project, or say "refresh the project instructions", "migrate this project to the loader stub". The command reads the vault spec, fixes the on-disk file surgically, and emits the stub to paste.

## What gets generated

A filled-in Project Instructions document covering:

- **Mounted roots** — MoxyWolf Vault and GitHub, by tail, for every project
- **Project Setup** — declares the workspace and active GitHub repo subfolder(s) for *this* project
- **Directory model** — the workspace (read/write), MoxyWolf Vault (read for shared knowledge), GitHub repo(s)
- **File-write override** — prevents the project-name/project-name nesting bug Cowork sometimes produces
- **Numbered-folder routing** — PRDs go to `02 – Product Strategy`, sprint specs to `04 – Backlog & Sprints`, papers to `11 – Project Knowledge/Papers/`, and so on
- **Publication artifacts override** — content-creation skills (editorial-forge, blog-content-ecosystem, etc.) that scaffold elsewhere must move publishable artifacts into the project's workspace before completion
- **Voice for literature rule** — read the Dorian voice profile (`MoxyWolf Vault/_Shared Knowledge/Brand and Voice/dorian-cougias.md`) before drafting prose
- **Behavioral rules** — no time estimates in weeks, MoxyWolf is a small team not a solo founder, never fabricate names

## Requirements

- The MoxyWolf Vault must contain the canonical template at `_Templates/Cowork Project Instructions Template.md`. If it's missing, the skill stops and asks you to recreate it from a known-good project.
- The MoxyWolf Vault and GitHub roots should be mounted in Cowork → Folders. If either is missing the skill still generates the instructions, but flags the missing mount.

## Why shared knowledge routes to the vault

The end-of-session **obsidian-update** workflow extracts session knowledge into the MoxyWolf Vault. The template explicitly directs all cross-project knowledge writes there. The plugin preserves this routing — it doesn't let per-project instructions override the vault destination for shared knowledge, because that breaks obsidian-update.

If a specific project genuinely needs a different routing for its own knowledge, the skill will write that as a "Project-Specific Overrides" addendum at the bottom of the filled-in instructions instead of mutating the core routing rules.

## Version history

- **0.56.0**: SM-015. Say “hand this to opencontrols” (or “moxywolf”) in any session and the new `account-handoff` skill works out the project, task, commits and message, then `scripts/account_handoff.py` opens the one pull request that wakes the other Cowork account. It checks everything before it writes, and never merges. `/session-end --handoff-to=opencontrols` does the same for the first open-work item. Test: `tests/test_account_handoff.py`.
- **0.55.2**: XE-090. `/session-start` checks for the team AI Gateway key (`aigateway.env`) instead of the OpenRouter one.
- **0.55.1**: the check that no plugin names a retired workspace reads the source line of a standing rule as history, so a quote stays word for word (XE-082). Text and commands are unchanged.
- **0.55.0**: SM-017. `/init-project` gives Claude and Codex one shared rules file: `AGENTS.md` plus a one-line `CLAUDE.md` that imports it, in the org-shared workspace and, by pull request, in each repo that has neither. Text: `references/workspace-agents.md` and `references/repo-agents.md`. Test: `tests/test_shared_rules_files.py`.
- **0.54.0**: SM-016. Questions go to Codex, not Dorian, in every project. The rule's text is `references/questions-go-to-codex.md`. `/session-start` reads it before it asks anything and prints `Questions go to Codex: loaded` or `not loaded`; `/init-project` puts it in the instructions and loader stub it writes; `/refresh-project-instructions` adds it to an existing project. Test: `tests/test_questions_go_to_codex.py`.
- **0.52.0**: DC-005.11. `/session-end` runs `true lead-mode off` as its Step 0, before any other step, so a session in lead mode can write its handoff, README and vault files. The lead gate always lets that command run, so it's harmless when lead mode is off. `/session-end` never switches lead mode back on. `tests/test_session_end_leaves_lead_mode.py` fails if the skill or the command loses the step or moves it after Step 1.
- **0.48.1**: SM-013: test_taskade_paths.py also checks that no file under plugins/ names Taskade or an absolute Drive path; test_session_record.py's fixture folder is renamed.
- **0.48.0**: SM-012. Each Mac finds its own Drive roots. Project files store the two roots by tail (`Shared drives/GitHub`, `Shared drives/MoxyWolf Shared Files/MoxyWolf Vault`), and the new `scripts/drive_roots.py` resolves the absolute paths on the Mac it runs on: it skips `@gtempaccount.com` accounts, keeps the account holding both, prefers the one with the team-rules INDEX, and says `ambiguous` or `not_found` rather than guess. Taskade is retired: `/init-project`, `/session-start`, `/session-end` and `/refresh-project-instructions` have two roots and two workspace types (org-shared, vault-only), and `/refresh-project-instructions` rewrites an old absolute root to its tail. Test: `tests/test_drive_roots.py`.
- **0.47.0**: ST-003. `/session-end` runs the `asd-ste100` skill over the handoff's Open work and Procedural reminders (STE-flavored) and over new or edited rule files (Strict), never over Dorian's words. Advisory only; the Step 8 report ends with one `asd-ste100:` summary line.
- **0.46.1**: SM-011 criterion 9. `/session-start` Step 3b, `/session-end`'s handoff push and `/init-project`'s scaffold push run git on the Mac itself through Desktop Commander's `start_process`. `device_bash` is a Linux VM with the folders mounted and no GitHub login: git there fails with `could not read Username` and leaves `.git/index.lock` behind. It's used for git only when Desktop Commander isn't present.
- **0.46.0**: SM-011. `/session-start` never drops a briefing section. Reads follow a fixed order (Desktop Commander, the mounted root, the GitHub connector on `MoxyWolfLLC/Projects`, the claude.ai Project copy, the Google Drive connector) and never wait on a folder mount, so a refused or unanswered folder prompt changes which source reads a file, not whether the section runs. Jira and pull requests and issues never depend on a mount. A section that can't be read shows `unavailable: <reason>` with the sources tried. A task passed as the argument is briefed first and offered as the first focus option. Test: `tests/test_briefing_never_skipped.py`.
- **0.45.1**: The GitHub root moved again, from `~/GitHub` to the MoxyWolf shared drive, `.../Shared drives/GitHub` (first applied in CKI, 2026-11-03). `/init-project` and `/session-start` list the new root, and loader-stub spec v9 adds directive D5 so `/refresh-project-instructions` rewrites any project file still on the old root. `tests/test_github_root.py` keeps the old root out of every plugin's skills, commands, scripts and manifest, and the root README.
- **0.45.0**: ME-001. `/session-start` reads `model` and `advisorModel` from the user and project settings (project wins) and reports one Model economy line in Shared services: `sonnet main + <advisor> advisor` when the main model is Sonnet and the advisor Fable or Opus, `NOT SET` with the remedy otherwise, and a note when an environment variable turns the advisor off. It never gates and never edits settings, and the session applies the gstack-build economy either way. SS-001: `/session-end` measures the loop's scratch on the Mac (review-host, Playwright cache, gstack-ship worktrees, qa captures, suite logs, Docker, the VM bundle) before calling it anything, removes only the loop's own disposables on the person's word in a local session, never touches review evidence, clones or the VM bundle, and reports one `Scratch:` line, or `not measured` with the reason.
- **0.44.0**: SM-010. `/init-project` and `/session-start` read the standing operating rule, verify before recommending commitment, from gstack-execution's `references/verification-checks.md` (installed plugin first, then a moxywolf-plugins checkout) and report `Standing operating rule: not loaded` when neither can be read. `/session-start` names the source it read; generated Project Instructions point at the file rather than copying it.
- **0.43.0**: SM-009. `/session-end`'s author and handoff lists name Dorian, Michael, Dorian C (`dorian-c`, a different person from Dorian) and Steven; Phil is gone. In a cloud session, `/session-end` and `/session-review` keep the review without asking, on Dorian's standing instruction for every project: `session_record.py publish --standing-consent SM-009` records `consent: standing` beside the approval digest, `read` and `list` report it, and gitleaks still refuses any finding. Tests: `tests/test_session_end_roster.py` and `StandingConsent` in `tests/test_session_record.py`.
- **0.42.0**: SM-008. `/session-end` (Step 7b, last before the report) and `/refresh-project-instructions` (STEP 4b) write `cowork-project-instructions.md`, `project-surfaces.json`, `cowork-session-handoff.md` and the team `INDEX.md` into the attached claude.ai Project with `project_write`, so the loader stub's no-mount fallback reads real copies; with no Project attached they report `not mirrored: no Project attached`. `/session-start`'s write-policy note and `GOVERNANCE.md` now say Step 3b fast-forwards `GitHub/Projects` for every project type. `tests/test_taskade_paths.py` keeps both old Taskade paths out of the repo.
- **0.40.0**: Org-shared projects live in `GitHub/Projects/<NAME>/` (the `MoxyWolfLLC/Projects` repo) and never get stored in Taskade. `/init-project` asks which of the three workspace types a project is (org-shared, personal Taskade, vault-only), scaffolds org-shared projects from `Directory Template`, writes `project-surfaces.json`, then commits, pushes and pulls back the new folder. `/session-start`, `/session-end` and `/refresh-project-instructions` resolve and write org-shared projects there, and `/session-start` Step 3b fast-forwards every org-shared clone (`GitHub/Projects` plus each listed repo) at the start of every session; a clone with local changes, local commits or no upstream is left alone and reported. Pairs with loader-stub spec v8 (section 2b).
- **0.39.0**: `/init-goal-mode` treats Node repositories as installable (GO-002.7) and flags builds that fetch from the network.
- **0.38.0**: `/init-goal-mode` names the repository's check pin file (GO-005.7) and the Preview-variables rule for hosted previews (GO-005.8).
- **0.37.0**: `/init-goal-mode <owner>/<repo>` checks whether a repository is ready for goal mode (GO-008) and says who closes each gap. Read-only.

- **0.34.1**: The GitHub root moved out of iCloud: `~/Documents/GitHub` is now `~/GitHub` (2026-10-01, loader-stub directive D4).
- **0.31.0**: `/session-end` Step 3.6 (SM-003): mistakes are gathered from evidence (review rounds, failed runs, user corrections), each becomes a check or a rule at the point of action or is marked one-off, a repeat escalates, and `scripts/mistake_ledger.py` validates the per-project ledger.
- **0.30.0**: Session start and end push as the `moxywolf-agent` GitHub App (GA-005), through `gstack-execution/scripts/agent_token.py`, never with a person's token. A repo the app isn't installed on is reported as a gap.
- **0.29.0**: The board label is declared, never derived (SM-002). `/session-start` queries MOXY with the exact label(s) on the instructions' `Jira label(s):` line and prints the label and count; with no label declared it skips the board and says so rather than guessing. `/init-project` asks for the exact label. The `project-<slug>` mapping is removed, because MOXY carries both `moxywolf-plugins` and `project-moxywolf-crm`.
- **0.28.0** — The hook-liveness probe learns the **cloud case**. Its first live run (2026-09-02, OpenControls) reported `NOT LOADED` exactly as designed, and the runtime's own log showed why: SessionStart fired at +0.0s, the synced plugins' hooks registered at +7.8s. Neither remedy in 0.27.0's ladder could have fixed that. gstack-execution 0.9.0 and ponytail 0.2.0 now deliver on the first user prompt in that case, so Step 4g accepts the block wherever it arrived and reports which; the remedy ladder now runs refresh-to-≥0.9.0 → reinstall on-computer / read `/tmp/claude-preload.out` in the cloud → the wiring is wrong; the canonical checks path is corrected (`skills/gstack-execution/references/verification-checks.md`, not `references/…`); and on NOT LOADED the skill reads that file in the same turn so the checks are in force regardless.
- **0.27.0** — `/session-start` gains a **behavioural hook liveness** probe (Step 4g). gstack-execution's verification discipline and ponytail's restraint layer inject their rulesets at session start, and a hook that silently fails to fire looks exactly like one that fired with nothing to say — there was no detector for that. The briefing's Shared services line now reports `Verification discipline: ✓ active` or `⚠ NOT LOADED`, with the installed version via `ListPlugins` and an ordered remedy (refresh the marketplace → reinstall the plugin → the wiring is wrong, say so). The probe reads what is in this session's context, not the disk, and is explicitly forbidden from inferring a ✓ from the plugin merely being installed. Never gates the session. The checks themselves are NOT duplicated here — they live in gstack-execution's `references/verification-checks.md`, and this only reports whether they arrived.
- **0.19.0** — The stub skeleton and the on-disk reconciliation directives move **out of the plugin into a vault spec** — `MoxyWolf Vault/_Shared Knowledge/Agents and Plugins/project-instructions-loader-stub.md` — that both `/init-project` and the new **`/refresh-project-instructions`** command read at run time. `/refresh-project-instructions` migrates or re-stamps an existing project from that spec: it applies the spec's surgical on-disk fixes (idempotent; preserves customizations) and emits the project's loader stub for pasting. The point: changing a project-instruction rule is now a **vault edit + a per-project command run**, never a plugin update or reinstall. The plugin holds the process; the vault holds the content.
- **0.18.0** — `/init-project` switches to the **loader-stub model** (DR-010). The full instructions are saved on disk (`00 – Project Hub/cowork-project-instructions.md`) as the single source of truth; the Cowork → Settings → Project Instructions field gets only a thin **loader stub** — mounts, the file-write-path override, and an imperative to read the on-disk file + `_shared-memory/INDEX.md` first. The embedded copy can no longer drift out of sync with the file (paste once, never re-paste). Fixes the failure mode where the on-disk instructions get updated but the pasted Cowork copy keeps a stale rule (e.g. the clipboard-vs-vault PAT method that lingered in pasted copies after DR-011). The canonical Project Instructions template's commit-and-push section was also corrected to read the PAT from the vault file, not the clipboard.
- **0.17.0** — Moved the classic PAT off the clipboard into the **vault file** `MoxyWolf Vault/_Shared Knowledge/Agents and Plugins/github-pat.env` (DR-011), loaded by the sandbox like `openrouter.env`. Commit+push authenticate with a per-URL auth header and **verify the push landed via `git ls-remote`** (a SHA match vs `git rev-parse HEAD`). The token is never echoed or committed. See `reference_github_pat_vault`.
- **0.16.0** — Switched the commit/push model to **sandbox `git` + a classic PAT**: Claude now commits AND pushes directly, with no GitHub Desktop in the loop. Reads still go through the official GitHub MCP connector (`https://api.githubcopilot.com/mcp/`), but its OAuth can't write to org repos (`403 Resource not accessible by integration`), so writes use the account-wide classic PAT (token now in the vault file `github-pat.env` per DR-011; originally clipboard-provided). `/session-end` now records the commits that *landed* this session rather than commits awaiting a human push. See `reference_github_pat_vault` and `feedback_repos_writable_commits_via_github_desktop`.
- **0.12.0** — Updated `/session-end` and `/session-start` for the direct-commit workflow (team-shared rule revised 2026-05-20). Claude now commits its code changes directly during the session and at session-end — the Step 5c README refresh is committed directly as its own atomic commit, not left for next session. The handoff's `Uncommitted code` section is renamed `Commit & push state` and records local commits awaiting push rather than draft messages to paste; `/session-start` accepts either title. The plain-text commit-message format is retained as the fallback hand-off path for when Claude can't commit directly. Claude never pushes — the human still reviews and pushes via GitHub Desktop.
- **0.7.0** — `/session-end`'s "Suggested opening line" now always ends with an explicit pointer to the full handoff file's path (e.g. *"The full handoff is at `Taskade/Nexus/00 – Project Hub/cowork-session-handoff.md`."*). When the user pastes the opening line into a fresh Cowork chat, next-Cowork can immediately read the full handoff instead of working from the one-paragraph orientation alone.
- **0.6.0** — `/session-end` now automatically invokes `/obsidian-update:obsidian-update` as its final step. The wrap-up is now one command: write the project-scoped handoff, update the Cowork session-memory if warranted, then capture cross-project durable knowledge into the MoxyWolf Obsidian vault. No more remembering to run two commands at the end of every session.
- **0.5.0** — Added `/session-end` skill for wrapping a session. Writes a canonical-named handoff at `[project]/00 – Project Hub/cowork-session-handoff.md` covering what landed, open work in priority order, uncommitted code with full commit messages drafted, procedural reminders, and a suggested opening line for next session. `/session-start` now reads that handoff and surfaces it at the top of the briefing — including handoff items as the first focus options. Stale handoffs (>14 days) are flagged. Optional `--archive` flag on `/session-end` also writes a dated copy under `00 – Project Hub/Session Handoffs/`.
- **0.4.0** — Added `/session-start` skill for resuming work on an already-configured project. Mounts the three standard roots, reads the saved Project Instructions, surfaces a briefing (kanban P0/P1, recent decisions, open GitHub PRs/issues).
- **0.3.0** — `/init-project` now uses the native macOS Finder picker for selecting the active Taskade subfolder and each GitHub repo. No more typing folder names.
- **0.2.0** — Standardized on three mounted roots (MoxyWolf Vault, GitHub, Taskade). Project Instructions now declare *which subfolder* of each is active, instead of asking for full paths each time.
- **0.1.0** — Initial release with per-project primary working folder + full GitHub repo path collection.

## Session records (SM-004)

`/session-review` captures this session with code (`scripts/session_record.py`), reviews what the code wrote, and proposes changes for Dorian without promoting any. The capture is the observable trajectory: messages, tool calls, results, errors and approvals. Model reasoning is excluded by policy, never inspected or counted. Everything is built in owner-only staging (`~/.moxywolf/session-staging`) and leaves only through a confirmed publish.

- **Hooks.** `hooks/hooks.json` adds a `UserPromptExpansion` hook matched on `project-init:session-review` (identity, and where the file ended), and `Stop` and `SubagentStop` hooks that store a hash of the last reply, never its text. A hook never fails the session.
- **Publishing depends on gitleaks** (pinned to 8.30.1, configuration `scripts/gitleaks.toml`). Without it, publishing is refused. Install it with `brew install gitleaks`.
- **Credit.** The shape of the export follows yussufs/export-md (MIT) and GunitBindal/claude-transcript-exporter. No code is copied.
