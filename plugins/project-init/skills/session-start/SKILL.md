---
name: session-start
description: This skill should be used when the user says "start a session for [project]", "resume [project]", "load [project] context", "/session-start", "open [project] in Cowork", "pick up where I left off on [project]", or any request to begin or resume work on an existing MoxyWolf project. It assumes the project has already been initialized via /init-project (i.e. has a saved cowork-project-instructions.md in its `00 – Project Hub/`). It mounts the two roots every project needs (MoxyWolf Vault and GitHub, found on each Mac by `drive_roots.py`), reads the project's saved Project Instructions, and surfaces a briefing — project-scoped tasks, recent decisions, open PRs/issues — so the session can pick up immediately.
---

# Session Start

Start or resume a Cowork session for an existing MoxyWolf project. Mount the two roots (MoxyWolf Vault and GitHub) for this session, read the project's saved Project Instructions to learn its workspace (org-shared `GitHub/Projects`, or the vault) and GitHub repo(s), bring an org-shared project's local clones up to date, then surface a focused briefing — project-scoped P0/P1 tasks, recent decisions, open GitHub PRs and issues — so the user can dive straight into work.

## When to use

Trigger when the user is starting or resuming a Cowork session on an existing MoxyWolf project. Common triggers:

- `/session-start [project-name]`
- "start a session for [project]"
- "resume [project]"
- "load [project] context"
- "open [project] in Cowork"
- "pick up where I left off on [project]"

The skill assumes the project has already been initialized via `/init-project` and has a saved `cowork-project-instructions.md` in its `00 – Project Hub/`. If no such file exists, route the user to `/init-project` first instead of inventing a config.

## Standard mounted roots

Every MoxyWolf Cowork project needs two roots, and no other (SM-012). Each is stored as a **tail**, the part under the Google Drive account folder that's the same on every Mac:

1. **MoxyWolf Vault**: `Shared drives/MoxyWolf Shared Files/MoxyWolf Vault`
2. **GitHub**: `Shared drives/GitHub`

**Never request a root by a hardcoded absolute path.** Google Drive for Desktop names the account folder differently from Mac to Mac (`GoogleDrive-<email>`, `GoogleDrive-<email>-<account number>`, under a macOS username that may differ), and Cowork folder grants are per Mac. Resolve the absolute paths on the Mac you're on, every session:

- Run `python3 "<project-init>/scripts/drive_roots.py"` on the Mac through Desktop Commander's `start_process`, where `<project-init>` is this plugin's installed folder. It lists `~/Library/CloudStorage/GoogleDrive-*`, skips any folder whose name ends `@gtempaccount.com`, keeps the folders that hold both tails, and, when more than one is left, keeps the one with `GitHub/Projects/_shared-memory/INDEX.md`. It prints JSON: `{"status": "ok", "github": "<abs>", "vault": "<abs>"}`, or `ambiguous` with `candidates`, or `not_found` with `reason`.
- `ok`: use `github` and `vault` as the absolute roots for every step below.
- `ambiguous`: list the candidates and ask the user once with `AskUserQuestion`, then use the one they pick.
- `not_found`: say Google Drive isn't signed in on this Mac, or the shared drives haven't synced, and name the account to check. Keep going: the briefing still runs through the Reader order (SM-011).
- No Desktop Commander: ask the user to **Add folder** for the two roots, naming each tail, and take the absolute paths from `connectedFolders` once they're added.

## Folder access — works online (cloud) or offline (on-computer)

Cowork runs either **online** (in the cloud — the `mcp__remote-devices__*` bridge is present) or **offline** (on the user's computer via the desktop app — folders are on the local filesystem). Folder access differs, and you may not know the mode up front. **Do not hard-depend on any one mount tool.** Detect each capability by whether its tool is present, and always keep a filesystem-probe fallback that works in both modes. These three steps govern every mount/pick below.

**Step A — detect which roots are available (mode-agnostic).** For each standard root, decide available vs missing using the first method that works:

1. If `mcp__remote-devices__get_device_info` is present (online), call it — `connectedFolders` is the authoritative mounted-path list; match each resolved root by exact path or prefix. A connected folder that ends with a root's tail is that root, even before `drive_roots.py` has run.
2. Otherwise (offline), **probe the path directly** — list the root with whatever filesystem tool is available (`ls`/Read on-computer, `mcp__remote-devices__device_list_dir` online). A successful listing = available; an error/empty = missing.

The probe in (2) is the universal fallback: it never depends on a mount tool existing, so it works in either mode even if tool names change.

**Step B — get a missing root mounted (auto-mount first, ask only as fallback).**

- **Online (cloud): auto-mount is the default action, not a fallback.** If `mcp__remote-devices__device_request_folder_access` is present, proactively request every currently-missing root in **one call** — pass each missing root's resolved absolute path (from `drive_roots.py`) together, so the user gets a single approval dialog covering all of them rather than one prompt per root. The folder-access request *is* the mount; there is no separate "wait for the user to add it themselves" step to try first. After the call returns, re-run Step A to confirm what got granted.
- **On-computer: unchanged.** If `mcp__cowork__request_cowork_directory` is present, call it with the explicit `path` to mount/grant the root (no-op if already mounted). This remains the on-computer picker/mount path.
- **Fallback only.** Fall back to asking the user manually — in one line, each root's tail — **only** when: the remote-devices bridge is unavailable (no connected device, or the tool isn't present) on cloud, or `request_cowork_directory` isn't present on-computer, or the user declined the request/approval. The manual ask is: **online**, the **Add folder** button in the Claude desktop app; **offline**, **Cowork → Folders → Add**. Then pause. A system-reminder announces newly connected folders (online) or re-probe the path (offline), then re-run Step A to confirm before continuing.
- If the user doesn't add it, or the request is refused or times out, mark it "not mounted" and keep going. Don't wait on the answer: reads go through the **Reader order** below, so a missing mount changes which source reads a file, never whether a briefing section runs (SM-011).

**Step C — Reader order (SM-011).** Read every project file in this order, moving to the next source when one fails. Don't stop at the first failure, and don't wait on a mount:

1. **Desktop Commander on the user's computer** (any `*Desktop_Commander__*` or `*desktop-commander__*` tool: `read_file`, `list_directory`, `start_search`), at the file's absolute path under the root. It needs no prompt.
2. **The mounted root**, when this session already has it (`device_bash` or `device_list_dir` online, the local filesystem on-computer).
3. **The GitHub connector**, for files in an org-shared workspace or in `_shared-memory/`: `get_file_contents` on `MoxyWolfLLC/Projects` at the workspace-relative path (`<NAME>/00 – Project Hub/...`, `_shared-memory/INDEX.md`). List a folder the same way to find `DR-*.md` files.
4. **The claude.ai Project copy**, via `project_read`, for the instructions, `project-surfaces.json`, the handoff and the team `INDEX.md` (SM-008 mirrors them there).
5. **The Google Drive connector**, for vault files (the MOC index and vault decision records).

A file is unavailable only when every source that applies to it failed. Say which were tried.

**Step C — pick a subfolder under an available root (used by project-init).**

- If `mcp__cowork__request_cowork_directory` is present, call it with **no `path`** for the native picker; take the basename of the resolved path.
- Otherwise, enumerate the root's immediate subfolders (`device_list_dir` online, `ls` offline) and present them via `AskUserQuestion` chips (the user clicks, never types), with a free-text "Other" fallback.

Net: nothing here requires `request_cowork_directory`; it's used when present and cleanly replaced by detect-probe-and-prompt when absent — so the same skill runs online or offline.

## Steps

### Step 1: Resolve which project

This skill **never shows a project picker.** It resolves the project on its own and announces the choice in the briefing. The only question the skill asks the user is Step 6's "what to focus on first", scoped to the resolved project.

**Resolution order** (use the first method that yields a project):

1. **Explicit slash-command argument** — if the user invoked `/session-start SAMS`, use `SAMS`. **An argument that describes a task rather than naming a project doesn't replace the briefing (SM-011).** Take any project name in it, otherwise resolve by methods 2 and 3, run the full briefing, and make the task Step 6's first focus option, in the user's words. Start the task only after the briefing is shown. **Lead mode (DC-005.5).** If the argument contains the words `lead mode`, take them out before resolving the project (so `/session-start SAMS lead mode` resolves SAMS) and remember to switch lead mode on in Step 6. An explicit argument always wins. If the argument doesn't match any project folder, don't ask — fall through to method 3 and note the unmatched argument in the briefing.

2. **Auto-detect from the launch directory.** Inspect the user's selected folder path from the session environment and parse it for a project segment:
   - `.../GitHub/Projects/<NAME>/...` where `<NAME>` is not `Directory Template` → project is `<NAME>` (org-shared)
   - `.../MoxyWolf Vault/Projects/<NAME>/...` → project is `<NAME>`
   - `.../GitHub/<REPO>/...` → look up which project's `cowork-project-instructions.md` lists `<REPO>` as an active GitHub repo; if exactly one match, use it.

   If a project is detected, announce it in the briefing as: *"Detected project from launch directory: **<NAME>**."* and skip to Step 2. This is the expected path — Dorian's normal workflow is to launch Cowork from inside a project folder, so auto-detection should succeed most of the time.

3. **Fall back to auto-selecting the most recently active project** when neither (1) nor (2) produces a project (e.g. the user launched from the vault root or the GitHub root). Do **not** ask the user which project — pick it automatically:

   a. Scan `GitHub/Projects/` (org-shared projects) and `MoxyWolf Vault/Projects/` (vault-only projects) for subfolders that contain `00 – Project Hub/cowork-project-instructions.md`. Skip `GitHub/Projects/Directory Template/`.

   b. Rank the candidates by recency of activity: the most recent `cowork-session-handoff.md` (`session_ended` timestamp) wins; for projects with no handoff, fall back to the modification time of the saved instructions file. The single most-recently-active project is the resolved project.

   c. Use that project directly and skip to Step 2. Announce it at the top of the briefing as: *"No project named in the launch path — resumed the most recently active project: **<NAME>** (last session <DATE>). Say another project name if you meant a different one."* That announced line is the only correction surface — there is no picker, and the user switches projects simply by naming a different one.

### Step 2: Read the saved Project Instructions

Read `[WORKSPACE]/00 – Project Hub/cowork-project-instructions.md`, where `[WORKSPACE]` is the folder Step 1 resolved: `GitHub/Projects/[PROJECT_NAME]` for an org-shared project, or `MoxyWolf Vault/Projects/[PROJECT_NAME]` for a vault-only one. Every later step that reads the handoff, `04 – Backlog & Sprints/` or DRs uses the same `[WORKSPACE]`.

Parse to extract:

- The workspace type: **org-shared** when the project resolved under `GitHub/Projects/` (or its *Project Setup* has a `Workspace:` line naming `GitHub/Projects`), otherwise vault-only
- The list of active GitHub repos (subfolder names + descriptions) — there may be 0, 1, or many
- The **Jira label(s)** — the `Jira label(s):` bullet in the *Project Setup* block: the exact label or labels this project's issues carry on the team Jira board (MOXY), or `none`. Record whether it is present, `none`, or absent — Step 4b uses it to scope the board query, as written. Also record the `Kanban project tag(s):` value for display only. A label is never derived from the `#project/` tag or from any name: MOXY carries both `moxywolf-plugins` and `project-moxywolf-crm`, so no mapping rule is right for every project (SM-002).
- Any `## Project-Specific Overrides` block at the bottom

If the file doesn't exist, abort with: *"No saved Project Instructions found for [PROJECT_NAME]. Run `/init-project` first to set this project up."*

### Step 3: Ensure the required roots are available

Follow the **Folder access — works online (cloud) or offline (on-computer)** convention above; it's mode-agnostic, so the same procedure runs either way.

The required roots are the MoxyWolf Vault and GitHub, resolved for this Mac by `drive_roots.py` (see *Standard mounted roots*). There is no third root.

1. **Detect (Step A).** For each required root, decide available vs missing — `get_device_info` → `connectedFolders` when that tool is present (online), else probe the path directly by listing it (offline). Don't assume the mode; use whichever detector is available.
2. **Get missing roots mounted (Step B) — auto-mount first.** **Online:** if `mcp__remote-devices__device_request_folder_access` is present, proactively request every missing root's resolved absolute path in **one call** (single approval dialog for all of them) — this is the default action, not something to try only after asking the user. **On-computer:** if `mcp__cowork__request_cowork_directory` is present, mount each missing root with it (explicit `path`, parallel calls so approval prompts surface together, no-op if already mounted). **Fallback only** — if neither tool is present, or the user declines the request/approval: list the still-missing roots and ask the user, in one line, to add each root, naming its tail (**online:** the desktop app's **Add folder** button; **offline:** Cowork → Folders → Add), then wait for the system-reminder (online) or re-probe (offline) and re-run detection.

Record each root in the briefing as "already available", "newly mounted (auto-requested)", or — if still missing after the fallback prompt — "not mounted (user hasn't added it)". If a root stays unmounted, note it and continue. A missing mount never drops a section: Step 4 reads through the Reader order (Step C), and the team-shared `GitHub/Projects/_shared-memory/INDEX.md` comes from Desktop Commander, the GitHub connector or the Project copy.

### Step 3b: Bring local clones up to date

**Every project type fast-forwards `GitHub/Projects` and `GitHub/home`**, because the team-shared rules live in the first (SM-007) and the master copy of the voice and behavioral rules lives in the second, `home/AGENTS.md` (SM-014; its upstream is `MoxyWolfLLC/home` main): run the steps below on those two clones alone for a vault-only project, before Step 4f reads them. A clone that can't be fast-forwarded is reported and read as it is. **Org-shared projects also update every listed repo.** Every session on an org-shared project starts from current clones, because teammates push to the same repos. Do this before Step 4, so the handoff, backlog and DRs are read from the latest commit.

The clones to update are `GitHub/Projects` (the workspace repo, always), `GitHub/home` (always) plus every active GitHub repo listed in the instructions. For each, on the user's Mac itself: Desktop Commander's `start_process` (`zsh -lc`, at the clone's absolute path) online, plain bash on-computer. **Don't run git in `device_bash`.** It's a Linux VM with the folders mounted, not the Mac, and it has no GitHub login, so a fetch or pull there fails with `could not read Username` and a commit there strands `.git/index.lock` (SM-011, 2026-11-10). Use `device_bash` for git only when Desktop Commander isn't present, and report an authentication failure there as `skipped: no GitHub login in device_bash`, not as a problem with the clone:

1. `git fetch`, then check the state: current branch, upstream, `git status --porcelain`, and ahead/behind counts.
2. **Clean, on a branch with an upstream, and only behind:** `git pull --ff-only`. Use the same auth as pushes, `agent_token.py exec -- git pull --ff-only` (GA-005), when plain git can't authenticate.
3. **Anything else, leave it alone and report it:** uncommitted changes, ahead or diverged, detached HEAD, no upstream, or a failed fetch. Never stash, reset, rebase, merge or force to make a pull work. Local work outranks freshness.
4. Read the result from git's own exit status, unpiped (check 3). A pull that printed nothing isn't proof it ran.

If git fails with `Operation not permitted` on a `.lock` file, the GitHub folder hasn't been allowed deletes yet. Ask once with `device_request_delete_permission` for the GitHub root, then retry. If declined, report the clones as not updated and carry on.

Record one line per clone for the briefing: `updated <old>..<new> (N commits)`, `already current`, or `skipped: <reason>` (with no Mac to run git on, as in a cloud session with no Desktop Commander, that's `skipped: no Mac shell`). This step never blocks the session.

### Step 3c: Hand the Step 4 reads to Haiku (ME-002)

Run Step 3b yourself, in this session, before this step: it is the only write, and its rules (git on the Mac through Desktop Commander, never in `device_bash`; fast-forward only; ask once for delete permission on a `.lock` failure) need this session's tools and approvals. A helper got this wrong on 2026-11-25: it ran git in `device_bash` and left a half-applied pull and a stranded `index.lock`.

Steps 4a-4f are reads only, and they are most of the session's tokens. Don't spend the main model on them. Dispatch the `project-init:session-gatherer` agent (it runs on Haiku) in one Agent call, in the foreground, and pass it: the absolute path of this `SKILL.md`, the project name, the workspace path, the vault project folder if known, the `Jira label(s):` value exactly as written in Step 2, the repo list, and which roots Step 3 mounted.

The agent returns raw lists, one per section, each naming the sources tried. Use them as the results of Steps 4a-4f. Then run 4g and 4h yourself: they read this session's own context and settings, which the agent can't see. Write the Step 5 briefing yourself from the agent's lists. Ranking the work, the STALE cross-check in 4f and the Step 6 focus options are judgment, and stay with this session.

**Fallback.** If the Agent tool isn't available, the agent isn't listed, or it returns without a section, run that step inline as written below. A section the agent marked `unavailable` keeps that status; don't re-run it inline unless you have a reader the agent didn't try. Never drop a section (SM-011). The Shared services block must carry the `Gathering:` line saying which happened: `Gathering: Haiku (session-gatherer)` or `Gathering: inline (<reason>)`. Don't omit it.

### Step 4: Gather context (parallel)

In a single message, run these reads in parallel:

a. **Session handoff (highest priority)** — Read `[project]/00 – Project Hub/cowork-session-handoff.md` if it exists. This is the canonical handoff written by `/session-end` at the end of the previous session. Parse the handoff's frontmatter (`session_ended` timestamp, plus the optional `author` and `for` fields — both lowercase first names) and these sections:
   - `## What landed this session`
   - `## Open work, in priority order`
   - `## Commit & push state` (older handoffs may title this `## Uncommitted code` — accept either)
   - `## Procedural reminders for next-Claude`
   - `## Suggested opening line`

   The `author` and `for` frontmatter fields tell next-Claude who wrote the handoff and whether it was an explicit baton-pass. They're optional — older handoffs predating the auto-write feature won't have them; treat the absence as "author unknown, no explicit baton-pass" and surface that in the briefing rather than guessing.

   Stale-detection: if `session_ended` is more than 14 days old, flag the handoff as **stale** in the briefing. The user may want to skip the suggested-opening-line and focus on current kanban state instead.

   If the file doesn't exist, that's fine — older projects predating `/session-end` won't have one. Note "no handoff from previous session" in the briefing and continue.

b. **Project task board (project-scoped, dual-source)** — Surface only tasks that belong to *this* project. There are two sources; both are scoped to the resolved project, and the skill never shows another project's tasks.

   **Source 1 — the project's own backlog folder (primary).** Scan the project's `04 – Backlog & Sprints/` folder (its `Backlog/`, `Sprint Logs/`, and `Retrospectives/` subfolders) for `.md` files. These are inherently project-scoped — they live inside the project's own directory. For each file, read its frontmatter `title` and `status`; skip anything marked `done` or `archived`. Surface the open ones as the project's backlog. If the folder is empty or missing, note "no project backlog files" and move on — many projects keep granular tasks only in the kanban.

   **Source 2 — the team Jira board (MOXY), strictly filtered (backup).** The single canonical task board is Jira, project **MOXY** (https://moxywolf.atlassian.net) — shared by *every* MoxyWolf project. Query it via the Atlassian MCP (`searchJiraIssuesUsingJql`), scoped to this project's Jira **label**, and pull — from the in-scope issues only — the top 3 P0, top 3 P1, and all Blocked/Waiting items. (There is no vault `KANBAN_VIEW.md` anymore — it was retired 2026-07-16 when Jira became the single board.)

   **Strict project filter (fail-closed).** The in-scope label set is exactly the `Jira label(s):` value from Step 2, used as written. Never derive a label from the `#project/` tag, the project name or a repo name.

   1. **Labels declared** — Step 2 found a `Jira label(s):` value that is not `none`: the label set is exactly those labels.
   2. **Declared `none`** — the project has no board presence. Surface zero items, note "this project declares no kanban scope", and skip the board query entirely. Do not filter, do not fall back.
   3. **Not declared** — the instructions carry a `#project/` tag but no `Jira label(s):` line, or neither. Skip the board query and add this one line to the briefing: *"No Jira label declared — add a `Jira label(s):` line with the exact label from MOXY to `00 – Project Hub/cowork-project-instructions.md`."* Don't guess: a guessed label that matches nothing reads as an empty backlog.

   Then run the query, fail-closed on the label: `project = MOXY AND labels IN (<label-set>) AND statusCategory != Done ORDER BY priority DESC, updated DESC`. An issue is **in scope only if** it carries a project label in the set. Every other issue is out of scope — including issues with no label at all (cross-cutting, personal, or company-wide) and issues whose project label isn't in the set. When in doubt, exclude.

   The skill must **never** widen to "show the whole board" because the filter matched nothing. An empty result is a correct result — if zero issues match, write "no MOXY issues labeled for this project" on one line and move on. A shared board can only be made safe by showing an issue *only* when it is positively labeled for the resolved project; that fail-closed rule is the entire point of this step. On the MOXY line, print the label(s) queried and how many issues came back, so a label that matches nothing reads as a wrong label rather than an empty backlog. If the Atlassian MCP isn't connected, note that and rely on the project's backlog folder (Source 1).

c. **Project map (MOC) + recent decision records** — The durable front door to a project is its vault Map of Content; the recent-DR list is the fresh slice on top of it. Read both.

   First resolve the **vault project folder**, which may not match the workspace project name (e.g. workspace `MW Plugins` ↔ vault `Moxywolf Plugins`). Read `memory.path` from `[WORKSPACE]/00 – Project Hub/project-surfaces.json` when it exists. Otherwise, if a `project-memory.md` pointer exists in `[WORKSPACE]/00 – Project Hub/`, read it — it names the vault folder and the MOC path. Otherwise match `MoxyWolf Vault/Projects/<name>/` by best name match. Record the mapping if it isn't 1:1.

   - **MOC index** — read `MoxyWolf Vault/Projects/[VAULT_PROJECT]/00-Hub/[VAULT_PROJECT] Index.md`. Capture what the project is (one line) plus its newest 2-3 Recent Activity entries. If it doesn't exist yet, note "no MOC index yet" and continue.
   - **Recent decision records** — search the vault project folder (and `[WORKSPACE]`) for `DR-*.md` modified in the last 14 days; title + one-line summary from each frontmatter, cap at 5 items.

d. **Open GitHub PRs and recent issues** — For each repo in the parsed GitHub repo list, query the GitHub MCP for:
   - All open PRs (title, author, last-updated)
   - Top 5 most-recently-updated open issues (title, author, last-updated)

e. **Shared team services probe** — Check the team-shared OpenRouter API key file at `MoxyWolf Vault/_Shared Knowledge/Agents and Plugins/openrouter.env`. The canonical setup is documented in [[DR-010-openrouter-key-vault-file]]; it's read by Council, research-pipeline, and product-orchestrator. Surface one of four states in the briefing:

   - **resolved** — file exists and contains a value matching `^sk-or-v1-` (real OpenRouter key prefix). Status line: `OpenRouter key: ✓ resolved from vault`.
   - **placeholder** — file exists but the value is still `REPLACE_WITH_TEAM_SHARED_KEY` (or any value containing `REPLACE` / `PLACEHOLDER`). Status line: `OpenRouter key: ⚠ placeholder — ask Dorian for the real key`.
   - **malformed** — file exists but no `OPENROUTER_API_KEY=` line, or value doesn't match the `sk-or-v1-` prefix. Status line: `OpenRouter key: ⚠ file present but key value looks wrong — check format`.
   - **missing** — file doesn't exist at the canonical path. Status line: `OpenRouter key: ⚠ not found — see DR-010 for the canonical location`.

   Probe implementation (run via `mcp__workspace__bash`, in the same parallel batch as the other reads):

   ```bash
   KEY_FILE="$(ls -d /sessions/*/mnt/MoxyWolf\ Vault 2>/dev/null | head -1)/_Shared Knowledge/Agents and Plugins/openrouter.env"
   if [ ! -f "$KEY_FILE" ]; then
       echo "missing"
   else
       VAL=$(grep -E '^[[:space:]]*(export[[:space:]]+)?OPENROUTER_API_KEY[[:space:]]*=' "$KEY_FILE" \
           | head -1 | sed -E 's/^[^=]*=[[:space:]]*//; s/^["'\'']//; s/["'\'']$//')
       if [ -z "$VAL" ]; then echo "malformed"
       elif echo "$VAL" | grep -qE 'REPLACE|PLACEHOLDER'; then echo "placeholder"
       elif echo "$VAL" | grep -qE '^sk-or-v1-'; then echo "resolved"
       else echo "malformed"; fi
   fi
   ```

   This probe is project-agnostic — the OpenRouter key is shared infrastructure that every council/research-pipeline/product-orchestrator invocation needs regardless of which project session-start was called from. The cost is one bash call and a few-line file read, so run it unconditionally. The probe doesn't read or echo the key value itself — only the resolution status — so the key never leaves the file via the briefing.

f. **Team-shared behavioral memory (authoritative rules)** — Read `GitHub/Projects/_shared-memory/INDEX.md` and parse the entries listed under each section heading. This directory is the canonical source for cross-plugin team-wide behavioral rules — Git/commit workflow, lockfile precautions, plain-text commit-message formatting, the moxywolf-plugins-Claude-authors-commit rule, etc. Surface the parsed entries in the Step 5 briefing under a "Team-shared rules in effect" section so next-Claude SEES the rules rather than having to remember to look them up.

   **Then cross-check the handoff's "Procedural reminders for next-Claude" section against the INDEX.** If a handoff reminder cites a memory file that is no longer in the INDEX (renamed, deleted) or whose current content reverses the reminder's claim, mark the reminder as **STALE** in the briefing's reminders list. Stale-handoff propagation is the documented failure mode this step exists to prevent — see the 2026-06-02 case where a 2026-05-21 handoff carried forward a "never run git from the sandbox" reminder that had actually been reversed on 2026-05-20, and next-session Claude (me) followed the stale handoff instead of the current memory. The cross-check at session-start is the second line of defense — `/session-end` does its own cross-check at write time (belt and braces).

   If the INDEX file is missing entirely at the expected path, capture that as a critical anomaly in the briefing's Shared services line and treat the project's procedural-reminder situation as undefined — but still proceed with the rest of the briefing.

   **Then read the Home Repo's rules (SM-014).** The master copy of the voice and behavioral rules is `home/AGENTS.md`, at `<github>/home/AGENTS.md`, where `<github>` is the GitHub root `drive_roots.py` returned (the same lookup that finds the INDEX above). Read it through the Reader order, the one the INDEX read uses, stopping at the first source that works: Desktop Commander at that absolute path; the mounted GitHub root; the GitHub connector's `get_file_contents` on `MoxyWolfLLC/home` at `AGENTS.md`; the claude.ai Project copy via `project_read`, when one exists. A source works only when the file has all three headings, `## Voice and behavioral rules`, `## Shared docs` and `## Other Repos`; one that opens without them counts as failed, naming the missing heading, and the read goes on to the next. If every source fails, use the voice and behavioral rules mirror in the project's own instructions, already read at Step 2 (or, for a project with none, say there's no mirror), and never apply Home's rules in part.

   - Apply `## Voice and behavioral rules` for the rest of the run. Where a rule there and the project's mirror differ, Home's wording wins.
   - Use `## Other Repos` to find a repo's local path and clone URL, and `## Shared docs` to find a shared doc's path. They're used, not printed: the briefing gives their counts, not their lists.
   - Read each Home rule against the INDEX entries above. Where one contradicts an INDEX entry, the INDEX wins, for the rest of the run, and the briefing flags it under **Team-shared rules in effect**, naming the Home rule and the INDEX file. Don't settle the conflict any other way.
   - Report one line in Shared services (Step 5): `Home rules: loaded from <source> (...)` or `Home rules: unavailable (...); using this project's mirror`. A clone Step 3b left alone is read as it is and can still say `loaded`; the Clones block already says why it wasn't updated.

g. **Behavioural hook liveness** — Some plugins inject a ruleset at session start rather than waiting to be invoked: gstack-execution's verification discipline, and ponytail's restraint layer. They are the rules most likely to fail *silently*, because a hook that does not fire looks exactly like one that fired and had nothing to say.

   This probe costs nothing — it reads what is already in this session's context, not the disk:

   - **active** — a `VERIFICATION DISCIPLINE ACTIVE — gstack-execution` block is in this session's context. Status line: `Verification discipline: ✓ active`. Note *where* it arrived: at session start, or attached to the first user prompt. In cloud (Cowork) sessions the second is normal — the runtime fires SessionStart before the synced plugins have registered their hooks (measured 2026-09-02: SessionStart at +0.0s, hooks registered at +7.8s), so gstack-execution ≥ 0.9.0 and ponytail ≥ 0.2.0 deliver their block on the first prompt instead. Either placement is ✓; say which.
   - **not loaded** — no such block is present anywhere in context, including the first prompt. Status line: `Verification discipline: ⚠ NOT LOADED — the checks are not in context`, followed by the remedy below.

   Report what is actually in context. Do not infer the hook fired because the plugin is installed, because a previous session had it, or because it ought to — that inference is the exact failure this line exists to catch, and a false ✓ is worse than no line at all, because it retires the question.

   On **not loaded**, call `ListPlugins` and report gstack-execution's installed version in the same line, then give the remedy in order:
   1. Version below 0.9.0 — this build cannot reach a cloud session (0.8.0 had only the SessionStart hook, which fires before synced plugins register; below 0.8.0 there is no hook at all). Refresh the marketplace (Cowork's **Refresh**, or `claude plugin marketplace update moxywolf-plugins`) so the synced snapshot picks up 0.9.0, then start a fresh session — the block should arrive with the first prompt.
   2. Version 0.9.0 or above and still nothing — on-computer, a `hooks` key added to an already-installed plugin may need a reinstall to register: `claude plugin uninstall gstack-execution` then `claude plugin install gstack-execution@moxywolf-plugins`. In the cloud, read the runtime's own log first: `/tmp/claude-preload.out` carries `Registered N hooks from M plugins` and any `hook-load-failed` lines, and says whether the hook was registered at all.
   3. Still nothing after that and a fresh session — the wiring is wrong, not the install. Say so plainly rather than repeating the remedy.

   Whatever the state, the checks themselves are always readable: `gstack-execution/skills/gstack-execution/references/verification-checks.md` inside the plugin's install directory (the synced snapshot lives under `~/.claude/plugins/synced/<id>/`). When the line reads NOT LOADED, read that file in the same turn so the checks are in force for this session regardless.

   Apply the same two states to ponytail if its activation block is present or absent; report it on the same line. Never gate the session on either — this is a heads-up, exactly like the OpenRouter probe.

h. **Model economy (ME-001)**. Dorian's standing rule (2026-11-02): a cheaper main model with a stronger advisor, never the strongest model running throughout. Read `model` and `advisorModel` from `~/.claude/settings.json`, then from the project's `.claude/settings.json` if it exists; the project's value wins. In a cloud session, read the files where the session runs. A file that's missing or unreadable counts as unset for that key.

   - **set**: `model` is `sonnet` or a Sonnet model ID, and `advisorModel` is `fable` or `opus`. Status line: `Model economy: sonnet main + <advisor> advisor`, naming the advisor actually set (`fable` in the usual case).
   - **not set**: anything else. Status line: `Model economy: NOT SET (main=<x>, advisor=<y>)`, using the values read (`unset` when a key is absent), then the remedy on its own line: `run /model sonnet, then /advisor fable (first time: /model fable once to accept the usage-credits consent, then back to /model sonnet)`.

   If `DISABLE_TELEMETRY` or `CLAUDE_CODE_DISABLE_ADVISOR_TOOL` is set in the environment, add to the same line that the advisor is off regardless of the setting, and name the variable.

   A session can't switch its own model, so this step reports and nothing more. It never gates the session and never edits a settings file.

   Whatever the line says, apply the gstack-build economy for the rest of this session: reading and mapping go to the `explore` and `docs` agents on Haiku; consult the advisor before committing to an approach and before declaring an item done; don't spend the main model on `grep | head`.

**No section is skipped to save time or to stay on a task (SM-011).** Every Step 4 read runs through the Reader order (Step C). Jira (4b) and the GitHub pull requests and issues (4d) go through their connectors and never depend on a mount. If a source is still unavailable after every applicable reader failed (file missing, connector not connected), the section appears in the briefing as `unavailable: <reason>`, naming the sources tried. Never abort, and never leave a section out.

### Step 5: Display the briefing

Output a structured briefing in chat. The session handoff (if found) is the most important section because it's the freshest source of state. Use these sections in this order:

```
## Project: [PROJECT_NAME]

**Mounted folders**
- MoxyWolf Vault — [already mounted | newly mounted (auto-requested) | newly mounted (user added)]
- GitHub — [already mounted | newly mounted (auto-requested) | newly mounted (user added)]

**Active subfolders**
- [GitHub/Projects/[PROJECT_NAME] (org-shared) | MoxyWolf Vault/Projects/[PROJECT_NAME]]

**Clones** (Step 3b; every project type)
- GitHub/Projects: [updated abc1234..def5678 (N commits) | already current | skipped: <reason>]
- GitHub/home: [same]
[Org-shared projects only, the listed repos:]
- GitHub/[repo-1]: [same]
- GitHub/[repo-1] — [description]
- GitHub/[repo-2] — [description]   (if applicable)

**Last session ended:** YYYY-MM-DD HH:MM PT  [— stale (>14 days)]   (if handoff found)
**Authored by:** [author, title-cased]   [— **explicit baton-pass to [for, title-cased]**]   (skip the "explicit baton-pass…" suffix if no `for`; skip the whole line if no `author`)

**Last session left off with**
[the "What landed this session" paragraph from the handoff, verbatim]

**Top of next-session stack** (from the handoff's "Open work, in priority order")
1. [title of first open-work item from handoff]
2. [title of second open-work item from handoff]
3. [title of third open-work item from handoff, if applicable]

**Suggested opening line from previous session**
> *"[the handoff's suggested-opening-line, verbatim]"*

[If the handoff lists local commits awaiting push:]
**Commits awaiting push**
- [N] commits recorded in last session's handoff. If any are still unpushed, push them via `git` as the `moxywolf-agent` GitHub App (`agent_token.py exec`, GA-005). See handoff §Commit & push state.

[If no handoff was found, replace the four sections above with:]
**Last session left off with**
- _(no handoff from previous session — pre-`/session-end` project, or first session)_

**Project tasks** (scoped to [PROJECT_NAME])
- Backlog files: [open files in 04 – Backlog & Sprints/, or "none"]
- MOXY P0: …   (label `[label]`: N issues)
- MOXY P1: …
- MOXY Blocked/Waiting: …
[If no Jira label is declared, add the one-line "No Jira label declared…" note here. If it is `none`, write "this project declares no kanban scope" here instead.]

**Project map** (durable front door)
- MOC: `Projects/[VAULT_PROJECT]/00-Hub/[VAULT_PROJECT] Index.md` — [one line: what the project is, from the MOC]. Open it for the full map, or ask "what do we know about X here?" for a scoped memory search.
- Latest: [top 2-3 Recent Activity highlights from the MOC]
[If a `project-memory.md` pointer was found, add: "- Memory pointer present in the project hub."]
[If no MOC index exists yet, replace this whole block with: "**Project map** — _(no MOC index yet in 00-Hub — consider creating one)_".]

**Recent decisions (last 14 days)**
- [DR title] — [one-line summary]

**Open PRs**
- [repo-name]
  - #123 [title] — [author], updated [date]

**Open issues** (top 5 per repo)
- [repo-name]
  - #456 [title] — [author], updated [date]

**Team-shared rules in effect** (from `GitHub/Projects/_shared-memory/INDEX.md`)
- [Rule title from INDEX] ([filename]) — [the INDEX entry's one-line summary]
- ...
- ⚠ Home conflict: [Home rule, quoted] contradicts [INDEX file]; the INDEX wins   (one per conflict Step 4f found; omit when none)
[If the file at the canonical path is missing, write: "⚠ Team-shared memory INDEX not found at expected path — procedural-rule situation is undefined for this session." and skip the rules list.]

**Procedural reminders from handoff** (cross-checked against team-shared memory)
- ✓ [Handoff reminder verbatim] — aligned with current `[file]`
- ⚠ STALE [Handoff reminder verbatim] — cites `[file]` which doesn't exist in current INDEX (or has been revised); follow `[current-file]` instead
- ✓ session-specific: [Handoff reminder verbatim]
[If the handoff had no procedural-reminders section, write "_(none in handoff)_".]
[If the team-shared INDEX is missing, downgrade this section to plain transcription of the handoff's reminders, with a note that no cross-check was possible.]

**Shared services**
- OpenRouter key: [✓ resolved from vault | ⚠ placeholder — ask Dorian for the real key | ⚠ file present but key value looks wrong — check format | ⚠ not found — see DR-010 for the canonical location]
- Verification discipline: [✓ active | ⚠ NOT LOADED — gstack-execution [version] — [remedy]]   ·   Ponytail: [✓ active | ⚠ not loaded]
- Model economy: [✓ sonnet main + [advisor] advisor | ⚠ NOT SET (main=[x], advisor=[y]), remedy on the next line][, advisor off: [env var] is set]
- Gathering: [Haiku (session-gatherer) | inline ([reason])]
- Home rules: [loaded from <source> (voice and behavioral rules; <n> repos; <m> shared docs) | unavailable (<each source tried: reason>); using this project's mirror]
```

Keep each line tight. This is a briefing, not a report.

If a section had no findings (e.g. "no DRs in last 14 days", "no open PRs in [repo]", "no kanban items tagged for this project"), say so on one line rather than omitting the section silently.

### Step 6: Ask what to work on first

**Lead mode first, if asked (DC-005.5).** When Step 1 took the words `lead mode` out of the argument, run exactly `true lead-mode on` as a Bash call now, after the briefing is shown and before the focus question, then read `council/commands/lead.md` for the brief, report and batching rules. The hook refuses the call: report lead mode **on** only when the reason begins `lead mode on:`; otherwise say it isn't on and why (or that the gate didn't confirm, when the call ran). From here on the session is the lead. Without those words, don't run either switch command; a session already in lead mode stays in it. In a session already in lead mode, Steps 1 to 5 run with the lead's allowed tools, and a step whose shell call is refused shows `unavailable: lead mode` like any source the briefing couldn't reach. The focus question goes through DC-004 exactly as before.

End with a single AskUserQuestion: *"What do you want to focus on first?"* Every option must come from a **project-scoped** source — the handoff, the project's `04 – Backlog & Sprints/` folder, or the project-filtered kanban from Step 4b. Never offer a task that wasn't scoped to the resolved project. Pull options in this order of priority:

- The handoff's first open-work item (if a handoff was found and not stale)
- The handoff's second open-work item (if applicable)
- Top 1 P0 from the project-filtered kanban (if any, and not duplicating a handoff item); if there is no in-scope P0, use the top open backlog file or the top in-scope P1 instead
- "Just brief me — I'll decide"

Do not exceed 4 options total.

If the handoff was stale (>14 days old), drop the handoff items from the focus options and fall back to the project-filtered kanban and backlog folder only — stale handoffs probably don't reflect current priorities.

If no handoff was found, options pull from the project-scoped task board only:

- Top 1–2 in-scope P0 items (if any)
- Top 1–2 in-scope P1 items (if any)
- "Just brief me — I'll decide"
- "Something else" (free-text fallback)

## Output

- Required roots confirmed mounted (Vault and GitHub, at the paths `drive_roots.py` resolved for this Mac) (or, for any missing, the user prompted to Add folder / approve the mount per the Folder access convention)
- A structured briefing in chat covering the project's current state
- A focus question to start the work

## Edge cases

- **No saved Project Instructions for this project.** Stop and route to `/init-project`. Do not invent a config.
- **No `cowork-session-handoff.md` file.** Treat as "no previous handoff" and skip the handoff sections of the briefing. The task-board / DRs / GitHub MCP sections still surface project state. This is normal for projects predating `/session-end` or for a project's first session.
- **`cowork-session-handoff.md` is malformed (can't parse expected sections).** Surface the parse failure in the briefing as a one-line warning ("handoff file at [path] couldn't be parsed; falling back to task-board / DRs / GitHub state"). Continue with the rest of the briefing. Don't try to fix the file — let the user reconcile it.
- **`cowork-session-handoff.md` is stale (`session_ended` > 14 days old).** Surface the staleness in the "Last session ended" line and drop the handoff's open-work items from the focus options in Step 6. The kanban is the more current source of priorities at that point.
- **One of the required roots isn't mounted.** Cloud: try `device_request_folder_access` first (auto-mount, single dialog for all missing roots) — only fall back to asking the user to click Add folder if the bridge is unavailable or they decline. On-computer: `request_cowork_directory` mounts it if present; otherwise ask the user. If it's still missing, note it in the briefing's "Mounted folders" section as "not mounted" and keep going. Every section still runs, through the Reader order (Step C).
- **GitHub MCP not connected.** Show the open-PRs and open-issues sections as `unavailable: GitHub connector not connected` and suggest connecting it.
- **Atlassian MCP not connected (can't reach the MOXY board).** Show the Jira portion of the project-tasks section as `unavailable: Atlassian connector not connected` and continue with the project's backlog folder (Source 1).
- **A task was passed as the argument.** Brief first, then offer the task as the first focus option (Step 1, method 1). Never trade the briefing for the task.
- **No Jira label declared in the Project Instructions.** Don't query the board and never widen to it. Add the one-line "No Jira label declared" note (Step 4b case 3). Never infer a label from the project or repo names.
- **Jira label declared as `none`.** The project has no kanban presence. Surface zero kanban items with a one-line note; the project's `04 – Backlog & Sprints/` folder and the handoff carry the task state instead.
- **Project's `04 – Backlog & Sprints/` folder is empty or missing.** Normal — many projects track granular tasks only in the kanban. Note "no project backlog files" and rely on the project-filtered kanban.
- **Project name passed with slash command doesn't match any folder.** Don't show a picker. Fall back to Step 1 method 3 — auto-select the most recently active project — and note the unmatched argument in the briefing so the user can correct it by naming a project explicitly.
- **Org-shared project (workspace in `GitHub/Projects`).** Read everything from `GitHub/Projects/[PROJECT_NAME]/`. Run Step 3b before reading anything.
- **A clone can't fast-forward** (dirty, ahead, diverged, detached, no upstream, fetch failed). Leave it exactly as it is, show `skipped: <reason>` in the Clones line, and read from it as it stands. Tell the user what git reported; don't fix it unasked.
- **Vault-only project.** Read the Project Instructions from `MoxyWolf Vault/Projects/[PROJECT_NAME]/00 – Project Hub/cowork-project-instructions.md` instead. Look for the handoff and the `04 – Backlog & Sprints/` folder at the same vault path.
- **Project Instructions file is malformed (can't parse the workspace or GitHub repo list).** Surface the parse failure to the user and ask them to either edit the file by hand or rerun `/init-project`. Don't proceed with a guessed config.
- **Verification discipline reports `NOT LOADED`.** Surface it and carry on — it is a heads-up, not a gate. But do not quietly drop the line on later sessions if it stays absent: a warning that decays into silence is how the original problem returns. The checks themselves live in `gstack-execution`'s `skills/gstack-execution/references/verification-checks.md`; if the hook cannot be made to fire, read that file directly rather than working without them.
- **OpenRouter key probe returns `placeholder` or `missing`.** Surface the warning in the Shared services line but do not block the session — most projects don't use OpenRouter on every task. If the user invokes anything that touches Council, research-pipeline, or product-orchestrator later, those skills do their own preflight check (`python3 plugins/council/scripts/openrouter_key.py --where`) and will halt with an actionable error then. The session-start briefing is a heads-up, not a gate.
- **OpenRouter key probe returns `resolved` but a council/research-pipeline/product-orchestrator skill still errors out later in the session.** The probe only verifies the file exists at the canonical path with a valid-looking value. It doesn't verify the key is actually accepted by OpenRouter (no network call — that would slow down session-start and cost tokens). If the resolved key gets rejected by OpenRouter (rotated, revoked), the user should ask Dorian to update `MoxyWolf Vault/_Shared Knowledge/Agents and Plugins/openrouter.env` per DR-010.

## Notes

- This skill complements `/init-project` and `/session-end`. `/init-project` configures a project once; `/session-end` writes the per-session handoff at the end of each session; `/session-start` reads that handoff to brief next-session Claude in one step.
- The briefing is intentionally short. Detailed exploration is a follow-up task within the session.
- The skill reads but does not write, with one exception: Step 3b fast-forwards the local `GitHub/Projects` and `GitHub/home` clones for every project type, because the team rules live there (SM-007, SM-014), and an org-shared project's listed repos as well, and only when that can't touch local work. It does not modify the kanban, the project instructions, the session handoff, or any decision records. End-of-session writing is `/session-end`'s job (project-scoped handoff) and `/obsidian-update`'s job (cross-project knowledge to vault).
- The team board is Jira project **MOXY** — a single board shared by every project (the vault `KANBAN_VIEW.md` was retired 2026-07-16). session-start only ever surfaces MOXY issues positively labeled with the resolved project's declared Jira label — an unlabeled issue, or one labeled for a different project, is never shown. See Step 4b.
- The standard roots are constants by tail, never by absolute path. Don't ask the user to confirm which roots to mount — always the MoxyWolf Vault and GitHub, resolved on this Mac by `drive_roots.py`.
- The skill never shows a project picker. When the launch directory names a project (or an explicit argument is given) it uses that; otherwise it auto-resumes the most recently active project and announces the choice. The user switches projects by naming a different one — see Step 1. The only question the skill asks is Step 6's "what to focus on first", scoped to the resolved project.
- The handoff file path is fixed: `[project]/00 – Project Hub/cowork-session-handoff.md`. Don't fall back to other filenames (`continuation-prompt-*.md`, etc.) — those are free-form, written before this contract existed, and not parseable. If the user wants those surfaced too, they can ask explicitly.
