---
description: Start or resume a Cowork session on an existing MoxyWolf project — mount the standard folders, load Project Instructions, read the previous session's handoff, surface kanban tasks, recent decisions, and open GitHub PRs/issues.
---

Run the session-start skill to begin or resume a Cowork session on an existing MoxyWolf project.

**Load the standing operating rule first.** Read the canonical verification
guidance at `gstack-execution/skills/gstack-execution/references/verification-checks.md`
from the resolved gstack-execution installation, or from
`plugins/gstack-execution/skills/gstack-execution/references/verification-checks.md`
in an available moxywolf-plugins checkout. Apply its "Standing operating rule:
verify before recommending commitment" throughout this session. Installation
alone is not proof it was loaded; if neither source can be read, report
`Standing operating rule: not loaded` and do not claim it was applied. Do not
install or reconfigure plugins as part of this read.

The skill's existing hook-liveness probe and fallback remain in force. An old
activation block is not proof the updated rule was loaded: read the current file.
In the briefing, name the source actually read or state that it was unavailable.

**Load the question-routing rule next (SM-016), before asking anything.** Read this plugin's `references/questions-go-to-codex.md` for every project, whether or not its own instructions carry the rule, and apply it to this command's own questions and for the rest of the session: questions go to Codex, not Dorian, except the few the file names. The briefing prints `Questions go to Codex: loaded` or `Questions go to Codex: not loaded` with the reason. Skill Step 0 has the details.

The skill assumes the project was already set up via `/init-project` and has a saved `cowork-project-instructions.md` in its `00 – Project Hub/` folder. If the previous session ended with `/session-end`, it will also have a `cowork-session-handoff.md` in the same folder — that's the freshest source of state, and the briefing surfaces its open-work and suggested-opening-line at the top.

Steps 4-7 below are reads and run in the `project-init:session-gatherer` agent on Haiku (ME-002, skill Step 3c), which returns raw lists; this session runs the rest, including the clone update in 2b, and writes the briefing from those lists. If the agent can't run, the steps run inline.

It then:

1. Resolves which project — without ever showing a picker. It uses the argument after `/session-start` if provided, otherwise auto-detects the project from the launch directory, and failing that auto-resumes the most recently active project (by most recent session handoff). It announces the resolved project; the user switches by naming a different one.
2. Reads the project's saved `cowork-project-instructions.md` to learn its workspace and the active GitHub repo(s). Org-shared projects live in `GitHub/Projects/<NAME>/`; vault-only projects in `MoxyWolf Vault/Projects/<NAME>/`.
2b. Brings `GitHub/Projects` up to date for every project, because the team-shared rules live in `GitHub/Projects/_shared-memory/` (SM-007). For an org-shared project, every listed repo also gets `git fetch` and a fast-forward-only pull. A clone with local changes, local commits, or no upstream is left untouched and reported, never stashed, reset or forced.
3. Ensures the two roots, MoxyWolf Vault and GitHub, are mounted for this session. It finds their absolute paths on this Mac with `scripts/drive_roots.py` (by tail, skipping `@gtempaccount.com` folders; SM-012), never from a hardcoded path. It detects what's mounted via `mcp__remote-devices__get_device_info` (cloud) or by probing the paths directly (on-computer). For any root that's missing, it auto-mounts first: in the cloud it proactively requests all missing roots in one `mcp__remote-devices__device_request_folder_access` call (a single approval dialog); on-computer it mounts via `mcp__cowork__request_cowork_directory` (the user approves each). Only if that tool is unavailable, or the user declines, does it fall back to asking the user to **Add folder** manually.
4. Reads the previous session's handoff at `[project]/00 – Project Hub/cowork-session-handoff.md` if it exists. Parses the canonical sections (What landed / Open work / Commit & push state / Procedural reminders / Suggested opening line). Flags the handoff as stale if `session_ended` is more than 14 days old.
5. Reads the project's own `04 – Backlog & Sprints/` folder and the team Jira board (project MOXY), strictly filtering the board to the exact Jira label(s) declared in the project's instructions (`Jira label(s):`, used as written, never derived; no label declared means no board query) — so only this project's tasks surface, never another project's. (Jira is the single board; the vault `KANBAN_VIEW.md` was retired 2026-07-16.)
6. Surfaces recent (≤14 days) decision records (`DR-*.md`) from the project folder.
7. Lists open PRs and recent open issues from each of the project's GitHub repo(s) via the GitHub MCP.
8. Checks that the session-start hooks actually fired — gstack-execution's verification discipline and ponytail's restraint layer inject their rulesets at session start, and a hook that silently fails to fire looks exactly like one that fired with nothing to say. Reports active / NOT LOADED in the briefing's Shared services line, with the remedy when absent. Never gates the session.
8b. Checks the model economy (ME-001, Dorian 2026-11-02): the standing rule is a cheaper main model with a stronger advisor, never the strongest model running throughout. Read `model` and `advisorModel` from `~/.claude/settings.json` and from the project's `.claude/settings.json` if present (project wins). Expected: `model` is `sonnet` (or a Sonnet model ID) and `advisorModel` is `fable` or `opus`. Report one line in Shared services: `Model economy: sonnet main + fable advisor` when both hold; `Model economy: NOT SET (main=<x>, advisor=<y>)` otherwise, followed by the remedy on its own line: `run /model sonnet, then /advisor fable (first time: /model fable once to accept the usage-credits consent, then back to /model sonnet)`. A session cannot switch its own model, so this reports; it never gates and never edits the settings file. If `DISABLE_TELEMETRY` or `CLAUDE_CODE_DISABLE_ADVISOR_TOOL` is set in the environment, say so: the advisor is off regardless of the setting. Whatever the setting says, apply the gstack-build economy inside this session: reading and mapping go to the `explore` and `docs` agents on Haiku; consult the advisor before committing to an approach and before declaring an item done; do not spend the main model on `grep | head`.
9. Displays a structured briefing in chat with mounted folders, active subfolders, last-session handoff (open work + suggested opening line), top kanban tasks, recent decisions, and open PRs/issues.
10. Asks the user what to focus on first, with options pulled from the handoff's open work first (if found and not stale), falling back to the project-scoped backlog folder and the project-filtered kanban — never an unscoped task.

If the argument contains the words `lead mode`, they come out before the project is resolved, and lead mode (DC-005) switches on after the briefing, before the focus question; without them lead mode isn't touched. If the user passed a project name as an argument, use it directly. If the argument describes a task instead, run the full briefing first and offer the task as the first focus option; a task never replaces the briefing (SM-011). Every briefing section runs or shows `unavailable: <reason>` naming the sources tried, and reads never wait on a folder mount: Desktop Commander, the mounted root, the GitHub connector, the claude.ai Project copy and the Google Drive connector are tried in that order. With no argument, the skill auto-resolves the project (launch directory, then most recently active) without asking. If no saved Project Instructions exist for the resolved project, the skill stops and routes the user to `/init-project` first. If no handoff file exists, the briefing simply omits the handoff sections — the rest of the briefing is still useful.

Pairs with `/session-end`, which writes the canonical-named handoff at the end of each session.
