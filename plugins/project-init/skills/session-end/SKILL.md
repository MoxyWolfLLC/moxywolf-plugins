---
name: session-end
description: This skill should be used when the user says "session-end", "end session", "wrap session", "save handoff", "/session-end", "we're done", "sign off", or any request to wrap up a Cowork session and persist what was done plus what's next for the following session. It scans the conversation for what landed, what's still open, and the commit/push state of the active repo(s), asks who authored this handoff and whether it's a baton-pass to a teammate, then writes a canonical-named handoff document (with `author` and optional `for` frontmatter fields auto-populated) to the project's `00 – Project Hub/cowork-session-handoff.md`. Supports `--author=<name>`, `--handoff-to=<name>`, and `--solo` flags to skip the prompts. Step 5c keeps each writable GitHub repo's README.md current against the canonical 16-section structure. The companion `/session-start` skill reads the handoff file to brief next-session Claude.
---

# Session End

Wrap a Cowork session by extracting what was done plus what's queued for next time, and persisting it to a canonical-named handoff document. The companion `/session-start` skill reads that exact file to brief next-session Claude in one step.

## When to use

Trigger when the user is wrapping a Cowork session and wants the work persisted in a way the next session can pick up. Common triggers:

- `/session-end [project-name]`
- `/session-end [project-name] --author=<name>` *(skip the author prompt)*
- `/session-end [project-name] --handoff-to=<name>` *(skip the baton-pass prompt; implies an active handoff)*
- `/session-end [project-name] --handoff-to=opencontrols` *(or `moxywolf`: hand the next task to Dorian's other Cowork account, Step 5a)*
- `/session-end [project-name] --solo` *(skip the baton-pass prompt; writes no `for:` field)*
- `/session-end [project-name] --archive` *(also write a dated archive copy)*
- "session-end" / "end session" / "wrap session"
- "save handoff" / "save the handoff for tomorrow"
- "we're done for the day"
- "sign off"
- "write the continuation prompt"

The skill assumes the project has been initialized via `/init-project` and has a saved `cowork-project-instructions.md` in its `00 – Project Hub/`. If not, route the user to `/init-project` first.

## Standard handoff filename

The canonical path is **`[project]/00 – Project Hub/cowork-session-handoff.md`**. Single file. Overwritten each session-end. Drive versioning preserves history.

This filename is **fixed**. `/session-start` reads exactly this path. Don't add date suffixes, don't write to a different location, don't split into multiple files. Free-form continuation prompts can still live in `06 – Engineering/` or wherever for project-specific use, but the canonical handoff is at this fixed path.

If the user wants an explicit dated archive in addition to the canonical file, the `--archive` flag writes a copy to `00 – Project Hub/Session Handoffs/handoff-YYYY-MM-DD-HHMM.md`. The canonical file is still written; the archive is an additional copy.

## Steps

### Step 0: Leave lead mode

Before any other step, run exactly `true lead-mode off` as a Bash call (DC-005.11). The lead gate always lets that command run and deletes this session's lead-mode marker, so it's harmless when lead mode is off, and the handoff, README and vault writes below aren't refused. Don't report it unless it fails. `/session-end` never switches lead mode back on.

### Step 1: Resolve which project

If the user passed a project name with the slash command (e.g. `/session-end Nexus`), use it directly. Otherwise, in order:

a. Check the currently-mounted folders. If exactly one project folder is mounted (e.g. `GitHub/Projects/MW Plugins`), assume that's the project. Confirm via a single AskUserQuestion before proceeding.

b. If none is obviously mounted, scan `GitHub/Projects/` (org-shared; skip `Directory Template`) and `MoxyWolf Vault/Projects/` for subfolders that contain `00 – Project Hub/cowork-project-instructions.md`. Sort by recency of modification of the saved instructions file. Present the top ~6 candidates via AskUserQuestion.

c. If the user passes a name that doesn't match any folder, list available project folders and ask them to pick (don't create new ones — that's `/init-project`'s job).

### Step 2: Read the saved Project Instructions (for context)

Read `[WORKSPACE]/00 – Project Hub/cowork-project-instructions.md`, where `[WORKSPACE]` is `GitHub/Projects/[PROJECT_NAME]` for an org-shared project, or `MoxyWolf Vault/Projects/[PROJECT_NAME]` for a vault-only one. Every handoff path below uses the same `[WORKSPACE]`.

This gives you:

- The workspace (org-shared or vault-only)
- The list of active GitHub repo(s)
- Any project-specific overrides

You'll cite specific repo names in the handoff's "Commit & push state" section so next-session Claude knows where to look.

### Step 3: Scan the session for extractable handoff content

Review the full Cowork conversation. Identify items in each of the canonical handoff sections:

#### a. What landed this session

One short paragraph (3–6 sentences) summarizing what shipped, what state changed in production data, and what production rows / counts moved. Concrete numbers where possible. No lists in this section — it's the elevator-pitch context.

Examples:
- "Multi-axis classifier shipped end-to-end. 3,233/3,323 nouns now carry real entity_type values. Browse pages render the live distribution. PostgREST 1000-row cap workaround landed."
- "Wrote the Strike Graph reseller v4 contract. Added MSA addendum for the 70/30 split. Filed both in 01 – Admin & Legal."

Link the session review from Step 3.7 by its folder path, and a published session record too if one exists (SM-004, SM-006). In a cloud session, link the vault path of the copy `read` checked, since the staging path is gone once the session ends, or say the review wasn't kept. Link them; never restate what they say.

#### b. Open work, in priority order

A numbered list. Each item gets:

- Title
- 1–3 sentence description of what it is and why it's queued
- The exact commands (if applicable) to run, in fenced code blocks
- Any inspection criteria for "done"

Items should be ordered by what next-session Claude should do **first**. Pushing any local-but-unpushed commits typically goes first because most other work depends on it.

#### c. Commit & push state

Per the team-shared rule `GitHub/Projects/_shared-memory/feedback_repos_writable_commits_via_github_desktop.md`, **Claude commits directly** during the session — so by session-end the working tree is normally clean and the session's work already sits in atomic local commits. This section records the **push state**, not draft commit messages:

- List the commits made AND pushed this session (short hash + summary line each), and name the repo, so next-session Claude knows what landed. Claude commits and pushes directly via `git` as the `moxywolf-agent` GitHub App (`agent_token.py exec`, GA-005) — nothing is left for the human to push.
- If the working tree still has genuinely uncommitted changes (rare — e.g. a change Claude deliberately left for the human to commit, or a repo not writable from the sandbox), write a full commit block for it: file list, plain-text summary line (under ~72 chars, imperative), description body in a fenced block, ready for the fallback hand-off path.
- Before declaring the repo pushable, confirm `find <repo>/.git -name "*.lock"` returns nothing.

If everything is committed and pushed, write `_(none — all commits pushed, working tree clean as of session end)_` and skip the rest.

#### d. Procedural reminders for next-Claude

A bulleted list of cross-session memory references and project-specific gotchas. **Every general behavioral reminder MUST cite a currently-existing team-shared memory file by exact filename**, or be explicitly tagged `(session-specific)`. Free-form recollections without a memory citation are how stale rules propagate session-to-session — don't do that.

Source order, applied in this order:

1. **Team-shared memory INDEX (authoritative).** Read `GitHub/Projects/_shared-memory/INDEX.md` first. Any general behavioral rule the next session should follow must already exist as a file in that directory. If a rule belongs in team-shared memory but isn't there yet, write the file at Step 6 BEFORE citing it in the handoff. Never cite a memory file that doesn't currently exist, has been renamed, or whose content has been revised away from the rule you're transcribing.
2. **Cross-check stale handoff reminders.** Compare the previous handoff's procedural reminders (if any) against the current team-shared INDEX. If a reminder cited a file that no longer exists, or cites a rule that has been reversed since the prior handoff was written, DROP it. Don't propagate it forward. Stale-reminder propagation is the failure mode this step exists to prevent.
3. **Local Cowork session-memory** (`feedback_*` and `reference_*` files Claude wrote to its own per-Mac memory) — fine to cite as secondary sources, but team-shared wins on conflict.
4. **The vault's Operating Norms folder** — for project-process rules.
5. **This-session-specific traps** — short context the next session can't infer otherwise. Mark with `(session-specific)` rather than a memory citation. Examples: "FileMaker import is dead — don't propose running it" / "Sandbox can't run tsx — execute on Mac".

Don't repeat universal rules (the `cowork-project-instructions.md` covers those). Capture the project-specific gotchas next-session Claude wouldn't otherwise know.

**Why this matters:** the procedural-reminders section is what next-session Claude reads via `/session-start`'s briefing. A stale rule transcribed from a months-old handoff can override the canonical team-shared memory if next-Claude trusts the handoff blindly. The cross-check at session-end is where the stale-reminder propagation gets stopped — `/session-start` does its own cross-check too (belt and braces), but stopping it at the write-side is cheaper.

#### e. Suggested opening line

A short quoted paragraph the user can paste into a fresh Cowork chat as the first message. Should orient next-session Claude in 1–3 sentences: what state we're in, what to do first.

**Always end this paragraph with a final sentence pointing to the full handoff file's path**, so next-Cowork knows where to read the full detail rather than working from the opening-line alone. Use the path relative to the mounted Cowork roots:

- Org-shared project: `GitHub/Projects/[PROJECT_NAME]/00 – Project Hub/cowork-session-handoff.md`
- Vault-only project: `MoxyWolf Vault/Projects/[PROJECT_NAME]/00 – Project Hub/cowork-session-handoff.md`

The pointer sentence should be formatted exactly as: *"The full handoff is at `[WORKSPACE]/00 – Project Hub/cowork-session-handoff.md`."* (backticks around the path). This wording is what `/session-start` looks for — keep it predictable.

Example: *"Picking up after the multi-axis classifier landed. Two commits to push (Bloom's importer + term-def backfill), then run the term-def backfill, then we can spec variant morphology. The full handoff is at `GitHub/Projects/Nexus/00 – Project Hub/cowork-session-handoff.md`."*

### Step 3.5: Capture the handoff author and (optional) baton-pass target

Every handoff carries an `author` field, and any explicit baton-pass to a teammate is captured as a `for` field. These were previously hand-added to the frontmatter; this step auto-writes them.

Ask both questions in a **single `AskUserQuestion` call** so the user only sees one prompt. Don't ask if the answers are already supplied via flags (see "Flag overrides" below).

Question 1 — **"Who authored this handoff?"** (header: "Author")
Options, in this order:
- `Dorian`
- `Michael`
- `Dorian C`
- `Steven`

Question 2 — **"Is this a baton-pass to a teammate, or are you just stopping for the day?"** (header: "Handoff target")
Options, in this order:
- `Just stopping for the day` *(default — writes no `for` field)*
- `Dorian`
- `Michael`
- `Dorian C`
- `Steven`

Normalize both answers to lowercase names (`dorian`, `michael`, `dorian-c`, `steven`). `Dorian C` is a different person from `Dorian` and normalizes to `dorian-c`, never to `dorian` (SM-009). Store them as `AUTHOR` and `FOR`. If the user answered "Just stopping for the day" to Question 2, leave `FOR` unset — the `for:` key is omitted entirely from the frontmatter in that case (it is NOT written as `for: null` or `for: ""`).

If the user picks the same person for both Question 1 and Question 2, treat that as "just stopping for the day" — you don't baton-pass to yourself. Drop the `FOR` value silently; no need to re-prompt.

#### Flag overrides

The slash command accepts three optional flags that skip the prompt:

- `--author=<name>` — sets the author without asking. Example: `/session-end Nexus --author=michael`.
- `--handoff-to=<name>` — sets the baton-pass target without asking. Example: `/session-end Nexus --handoff-to=dorian-c`. Implies an active baton-pass.
- `--solo` — explicitly marks a non-handoff session. Skips Question 2 (writes no `for` field) but still asks Question 1 unless `--author` is also passed.

Combining flags is fine: `/session-end Nexus --author=dorian --handoff-to=michael` skips both prompts. If `--handoff-to` isn't one of the four names, run `python3 <project-init>/scripts/account_handoff.py accounts`. If that fails, say why, leave `FOR` unset and send nothing. A name it prints is Dorian's other Cowork account, not a teammate: skip Question 2, leave `FOR` unset, give no Slack reminder, and do Step 5a. If a flag value is in neither list, fall back to asking the corresponding question rather than writing a bad value.

#### When to remind the user to ping Slack

If `FOR` is set (a baton-pass happened), include a one-line reminder in the Step 8 final report: *"Baton passed to **[FOR]** — ping them in Slack so they know to pick this up."* Per the marketplace README's handoff protocol, the Slack ping is required when explicitly handing off; if you're just stopping for the day, no ping needed.

### Step 3.6: Turn this session's mistakes into checks or rules (SM-003)

A lesson written down is not a lesson applied: a rule read once at session start is not in front of the agent when the mistake recurs. So a mistake is kept only as a check that fails on a recurrence, or as a rule in the file loaded at that moment.

1. **Gather from evidence, not recall.** Examine: review rounds opened this session (`$GSTACK_PEER_REVIEW_DIR`) whose outcome was not `no_blocking_findings` or `fixes_verified`, or which carried findings; test and CI runs this session that failed; and turns where the user corrected you. Print one coverage line per source with its record count. A source you could not reach is `SKIP <reason>`, never zero. Zero mistakes from examined sources is printed as zero.
2. **One entry per mistake:** a sentence on what happened, `caught_by` (`user`, `reviewer`, `test`, `ci`, `self`), and an evidence ref (review ID, run ID, or the date and a short quote of the correction).
3. **One disposition per entry.** `became_check` names the test or check that now fails on a recurrence, or the planned `DESIGN.md` item that will build it (declare it with the user's approval if it does not exist). `became_rule` names the file the rule went into, and that file must be loaded at the point of action: a skill, command, a reference it cites, or the shared team rules. Never the handoff or a session-start memory file. `one_off` stays in the handoff only. `evaluation_case` names the regression case that now fails on a recurrence; a repeated failure should become one where it can (SM-004).
4. **Before writing a rule, look for it.** Search the target file, the project's memory files and `GitHub/Projects/_shared-memory/`. Update a matching rule in place and name it; do not add a near-duplicate.
5. **A repeat escalates.** If the mistake repeats a ledger entry, write `repeats: <id>`. It cannot be `one_off`, and it cannot be `became_rule` into the same file again: that rule did not hold, so move it to a check or a different point of action.
6. **No mistakes found.** Still run the command below with an empty rows file. It exits 3: it creates the ledger with its header if the project has none, writes no rows, and reports 0 rows as not a pass. Exit 3 does not block the handoff; write the handoff line with the coverage counts (see the template) and carry on.
7. **Validate, then write.** Otherwise put the new rows in a scratch file and run `python3 <project-init>/scripts/mistake_ledger.py "MoxyWolf Vault/Projects/<project>/11-Knowledge/mistake-ledger.md" --append <rows.md>`. It validates the existing ledger and the new rows together and writes the ledger only if the whole is clean, creating it with the header row if absent. On any `FAIL` the ledger is left unchanged: fix the rows and rerun before writing the handoff. Never edit the ledger by hand around the check. A worked example is `references/mistake-ledger-seed.md`, the Moxywolf Plugins ledger as SM-003 seeded it.

```
| id | date | what | caught_by | evidence | disposition | target | repeats |
|---|---|---|---|---|---|---|---|
```

### Step 3.7: Review this session with code (SM-006)

Run the session review exactly as `commands/session-review.md` steps 1 to 4 describe, with no prompt from the person: `session_record.py capture --from-hook <session_id>` (the capture hook fired when `/session-end` was typed, so the record ends there), then `review-prompt`, then the review draft in staging, then `review-finalize`. In a local session, never run `publish-prepare` or `publish` here; publishing stays a separate step on the person's word.

**In a cloud session**, staging is deleted with the session, so this review is too. Keep it without asking: Dorian's standing instruction (SM-009, 2026-10-24) covers every project, so publish it with `--standing-consent SM-009` and copy the published folder into the project's vault folder `11-Knowledge/session-records/` exactly as `commands/session-review.md` describes under *In a cloud session*, then run `session_record.py read` on the copy on the linked computer. With no computer linked, say the review stays in this session and is lost when it ends.

- Keep the review folder path and its `validation_status` for the handoff and the Step 8 report.
- If the session was already captured, the capture is reused and says the line it ends at; say that the review covers the session only up to that line.
- If the capture or finalize refuses (no hook record, no user messages, a validation failure), put its reason in one line in the Step 8 report and carry on. The handoff is still written; a failed review never blocks it.

### Step 3.8: Close this session's council decisions (DC-004.5)

The ask gate sent this session's routine question cards to the decider council as caller `ask_gate`. For each `ask_gate` line this session wrote (match its `ref`) that still has no outcome, write what was done, from the same shell the session used for `ask` (the device shell in a cloud session, with `GSTACK_HISTORY_DIR` set to `GitHub/Projects/MW Plugins/06 – Engineering/peer-reviews` as MR-006 says):

```bash
python3 "<moxywolf-plugins>/plugins/council/scripts/decider_council.py" outcome --line <id> --result '{"chosen": {"q1": "<the answer acted on>"}, "reversed": false}'
```

A line Dorian reversed already has `reversed: true` with his pick; an escalated line already has `{"escalated": true}`. Leave both alone. Then list the session's council decisions in the handoff (Step 4, *Council decisions*): line id, the question, what was decided, and whether it was reversed or escalated, plus each card re-sent as `escalated:unrun` with its reason. No `ask_gate` lines this session: write _(none)_.

### Step 4: Compose the handoff document

Use this exact structure. The frontmatter format is fixed so `/session-start` can parse it.

Once the handoff is drafted, load the `asd-ste100` skill (ST-003) and rewrite its "Open work" and "Procedural reminders" sections in the skill's STE-flavored mode. Leave "What landed", "Mistakes" and the suggested opening line as written. Text that quotes Dorian or a user's answer stays verbatim. The skill's suggestions and `ste-lint.py`'s findings are advice and never gate design, review, merge or release.

```markdown
---
title: "Session Handoff — [Project Name]"
date: YYYY-MM-DD
session_ended: YYYY-MM-DDTHH:MM:SS-08:00
project: [Project Name]
type: session-handoff
status: active
author: [AUTHOR from Step 3.5]
for: [FOR from Step 3.5]   # OMIT THIS LINE ENTIRELY if FOR is unset
---

# Session Handoff — [Project Name]

**Session ended:** YYYY-MM-DD HH:MM PT
**Author:** [AUTHOR, title-cased]   [— **baton-passed to [FOR, title-cased]**]   (drop the "— baton-passed…" suffix if no FOR)

## What landed this session

[paragraph]

## Open work, in priority order

### 1. [Task title]

[description + commands]

### 2. [Task title]

[description + commands]

[...]

## Commit & push state

**[repo name]** — commits made and pushed this session (Claude pushes directly via `git` as the `moxywolf-agent` GitHub App (`agent_token.py exec`, GA-005)):

- `[short hash]` [commit summary line]
- `[short hash]` [commit summary line]

[If a genuinely uncommitted change was deliberately left for the human — fallback hand-off path — give it a plain-text commit block:]

Summary:
\`\`\`
[commit summary line]
\`\`\`

Description:
\`\`\`
[commit description body]
\`\`\`

[If everything is committed and pushed, write _(none — all commits pushed, working tree clean as of session end)_]

## Mistakes this session

- [M-00N]: [disposition] -> [target] (ledger: `MoxyWolf Vault/Projects/[PROJECT_NAME]/11-Knowledge/mistake-ledger.md`)
[If none: _(none found in N review rounds, M test/CI runs and the conversation)_]

## Council decisions

- [line id]: [question] -> [what was decided] ([acted on | reversed | escalated])
[If none: _(none)_]

## Procedural reminders for next-Claude

- **[Reminder title]:** [body]. (Memory: `GitHub/Projects/_shared-memory/feedback_xxx.md` — verified present at session-end.)
- **[Reminder title — no current team-shared file applies]:** [body]. (session-specific)
- ...

## Suggested opening line

> *"[one- to three-sentence orientation paragraph]. The full handoff is at `GitHub/Projects/[PROJECT_NAME]/00 – Project Hub/cowork-session-handoff.md`."*
```

(For vault-only projects, substitute `MoxyWolf Vault/Projects/[PROJECT_NAME]/00 – Project Hub/cowork-session-handoff.md`.)

### Step 5: Write the handoff file

Use the `Write` tool to write the composed document to:

```
[WORKSPACE]/00 – Project Hub/cowork-session-handoff.md
```

For org-shared projects that's `GitHub/Projects/[PROJECT_NAME]/00 – Project Hub/cowork-session-handoff.md`. For vault-only projects: `MoxyWolf Vault/Projects/[PROJECT_NAME]/00 – Project Hub/cowork-session-handoff.md`.

**Org-shared projects: commit and push the handoff.** It lives in the `MoxyWolfLLC/Projects` repo, so teammates only see it once it's pushed. Stage that project's folder only (`git add "[PROJECT_NAME]/"`, never `git add -A` at the repo root, since other projects share the repo), commit, push as the `moxywolf-agent` GitHub App (`agent_token.py exec`, GA-005), verify with `git ls-remote`, then pull back so the local clone matches. Run git on the Mac itself, through Desktop Commander's `start_process` (session-start Step 3b): `device_bash` is a Linux VM with no GitHub login. If the push is rejected because a teammate pushed first, `git pull --ff-only` can't help: pull with rebase only when the rebase touches nothing but this project's folder; otherwise stop and report. Report the handoff commit's hash in the end-of-session summary.

Always overwrite. Drive versioning preserves the previous version. Don't ask the user to confirm overwrite — the canonical file is meant to be replaced each session.

### Step 5a: Send it to the other account (SM-015)

Only when `--handoff-to` named an account. Once the handoff is pushed, load the `account-handoff` skill and follow it for the first open-work item. Put the pull request link in the Step 8 report. If it refuses or fails, report the reason; the project handoff is already saved, so carry on.

### Step 5b: (Optional) Write the dated archive copy

If the user passed `--archive` (e.g. `/session-end Nexus --archive`), also write a copy to:

```
[WORKSPACE]/00 – Project Hub/Session Handoffs/handoff-YYYY-MM-DD-HHMM.md
```

Create the `Session Handoffs/` subfolder if it doesn't exist. Use the user's local time for the filename timestamp.

The archive copy has identical content to the canonical file; it's just a dated record for cases where Drive versioning isn't trusted.

### Step 5c: Update each writable GitHub repo's README.md if warranted

For every GitHub repo flagged **READ/WRITE** in the project's saved `cowork-project-instructions.md`, keep that repo's `README.md` as a living document. The point: never have to remember to update a repo's GitHub landing page by hand. Each session-end pass scans for changes that should propagate to README, drafts the edits, writes the file, and surfaces the change as a separate commit block in the handoff.

Read-only repos are skipped entirely, even if the session referenced their code.

#### Trigger criteria

Propose a README diff when the session touched any of:

- **package.json scripts** — new `npm run …` commands, renamed scripts, removed scripts
- **Schema migrations** — new files under `supabase/migrations/`, `prisma/migrations/`, or equivalent; new/dropped tables, columns, enums
- **Environment variables** — new keys in `.env.*.example`, new required env in code, renamed env vars
- **Dependencies** — new top-level `dependencies` / `devDependencies` (lockfile-only changes don't count); new internal workspace packages
- **Version bumps** — `package.json` `version` field changed, or a workspace package's version changed
- **Key features** — a feature shipped this session that materially changes what the repo does (new pipeline, new classifier axis, new route family, new auth posture)
- **Routes** — net-new `app/**/page.tsx` (or framework equivalent), or removed routes
- **Architecture shifts** — engine extraction, adapter rewrite, store-contract changes, deployment-target changes

If the session is purely bug fixes, test additions, comment edits, or no-op cleanups, **skip** Step 5c. Don't fabricate a README diff to fill space.

#### Canonical README structure

When updating (or initializing) a repo's README, it must carry these 16 sections in this order. The structure is canonical; the content within each section is repo-specific.

1. **Header + badges + one-liner** — repo name, short subtitle, status/version/framework badges, one-sentence description of what the repo is.
2. **Table of contents** — anchor links to every following section.
3. **Environments** — table of environments the repo supports (local dev, rehearsal, staging, production Vercel/AWS if applicable). Include how to point at each (env file, project ref, etc.).
4. **Quick Start** — prereqs table (tools + versions), commands reference table (every `npm run` / `make` target), local-dev runbook.
5. **Architecture** — Mermaid diagram showing the high-level system (e.g. Next.js App Router → Supabase → engine package). State whether the system is internal-only or a public API. Include a sequence diagram for any non-obvious flow (import, classify, deploy, etc.).
6. **Database Schema** — table of core tables with one-line purpose each, plus a Mermaid ERD covering the main relationships. For workbench/UI repos that don't own the schema, point at the source-of-truth project and note the type-regeneration command.
7. **Data Initialization** — every importer / seed / backfill script the repo ships. Mark dry-run posture per script. Where data comes from.
8. **Key Features** — bulleted list of what the repo actually does. Lead with the load-bearing ones. Reference concrete production state where possible (row counts, latest milestones).
9. **API / Server Actions** — table of routes, server actions, or endpoints. If the repo is a UI workbench reading directly from Supabase / a backing store with no API surface, **say so explicitly** in this section (don't omit it).
10. **Common Workflows** — common operator tasks step-by-step: re-running a classifier, paging through records, regenerating types, etc. Curl examples for APIs; npm-script invocations for tools.
11. **Troubleshooting** — table mapping symptom → cause/fix. Always include known operational gotchas: PostgREST 1000-row cap (if Supabase), Cowork sandbox unlink limitation (if applicable), agent push-flow note (the `moxywolf-agent` app, key and `github-app.env` in the vault, GA-005), env-var missing errors.
12. **Security** — RLS posture for the database, service-role-key vs anon-key separation, secret hygiene rules, any auth flow. Use a small table for control + status + implementation.
13. **Technology Stack** — table of category → technology → version. Pin to the vault's current **TECH-STACK** reference (highest-versioned `MoxyWolf Vault/_Shared Knowledge/Tech Stack/TECH-STACK-V*.md`; V4.7 as of 2026-07) — don't hardcode a version here, read the file; only deviate when the repo legitimately uses something newer/older and explain why.
14. **Project Structure** — `text`-fenced tree of top-level directories with one-line purpose each. Don't enumerate every file — show the shape.
15. **Deployment** — current deployment state (local-only, Vercel preview, AWS prod, etc.), env-var configuration, rollback path. If not yet deployed, say so honestly and describe the planned target.
16. **License** — license name and pointer to the LICENSE file. If license is TBD, say so.

Optional 17th section if the repo has unusual contributor conventions: **Contributing & Commit Workflow** (direct-to-main vs PRs, push step, commit-message rules, npm-scope rules).

#### How to update

1. **Read the current `README.md`** in the writable repo.
2. **Identify the exact sections that need updating.** Resist rewriting untouched sections.
3. **Apply minimal edits via the Edit tool.** Preserve voice, structure, section ordering, badge style, and table conventions already in place.
4. **Cascade derived sections.** If a new script lands in the Commands Reference table, check Data Initialization, Common Workflows, Project Structure, and Key Features for cascade edits. If a migration lands, refresh the Database Schema migrations list and the ERD if a table was added/dropped.
5. **Bump version badges** if a real version bump landed.
6. **Commit AND push the README change directly.** Claude commits and pushes the README refresh directly via `git` as the `moxywolf-agent` GitHub App (`agent_token.py exec`, GA-005); a repo the app isn't installed on is reported as a gap, never pushed with a person's token — make an atomic commit ordered **after** the session's substantive code commits (the README documents the code, so code lands first), then push it with the rest and verify via `ls-remote`.

#### Surface the README change in the handoff

In the handoff's `## Commit & push state` section, list the README commit alongside the session's other pushed commits (short hash + summary line) so next-session Claude and the user know it's part of what needs pushing. A sample commit message for the README refresh:

````markdown
Summary:
```
docs: surface dedup migration + dedup:nouns scripts in README
```

Description:
```
Add migration 20260511180000_lexicon_noun_lemma_key_unique.sql to the
migrations table. Add lexicon_dedup_review_queue to Database Schema. Add
migrate-noun-dedup.ts to Data Initialization with dry-run and production
npm scripts. Note the partial-unique index posture on
lexicon_nouns.lemma_key.
```
````

#### Initializing a README for a repo that doesn't have one yet

If a writable repo has no README (or just a create-next-app boilerplate), and the session involved substantive changes, treat that as a signal to author a fresh README using the 16-section canonical structure. Don't fabricate content — pull from the repo's actual code, package.json, schema, env files, and the project's cowork-project-instructions.md. If the session didn't produce enough material to fill the structure responsibly, flag "Author initial README" as a follow-up task in the handoff's Open work section and continue.

#### Edge cases

- **Multiple writable repos changed this session.** Update each one independently. Each repo's README commit is its own atomic commit, listed under that repo in the handoff's "Commit & push state" section.
- **README diff would be huge.** If the README needs a substantial restructure (not just additive edits), don't try to do it inside session-end. Flag it as a follow-up task in the handoff and let the next session schedule a dedicated rewrite.
- **Session changed code that no README section covers.** That's a signal of a README gap. Add a short new section if the change is small; otherwise flag the gap as follow-up work.
- **Project has no writable GitHub repos listed.** Skip Step 5c entirely. Don't ask the user to point at a repo — the project instructions are the source of truth.

### Step 6: Update Cowork session-memory (if warranted)

If the session produced significant new context that future Claude sessions should know without reading the handoff (operating norms, durable architecture decisions, gotchas that apply across all projects), update the Cowork session-memory layer:

- New `feedback_*.md` for behavioral rules surfaced this session
- New `project_*.md` for project-state changes
- New `reference_*.md` for durable references
- Update `MEMORY.md` index

- A rule the whole team should follow goes in `GitHub/Projects/_shared-memory/` with `scope: team-shared` and a one-line entry in its `INDEX.md`. Then, on the user's computer: commit only `_shared-memory/` in `GitHub/Projects`, push as the `moxywolf-agent` app (`agent_token.py exec -- git push`), check that `git ls-remote origin refs/heads/main` equals `git rev-parse HEAD`, and pull back. Teammates see a rule only once it is on the remote (SM-007). If the push doesn't land, say so in the handoff and the Step 8 report: the rule is local only, not shared.

Before writing a new or edited `feedback_*.md` or shared-memory rule file, rewrite its rule text with the `asd-ste100` skill's Strict mode (ST-003). Text that quotes Dorian or a user's answer stays verbatim. The skill's suggestions and `ste-lint.py`'s findings are advice and never gate design, review, merge or release.

This step is optional — only do it if the handoff alone won't carry the weight. Most session-end runs don't need a memory update.

### Step 7: Run `/obsidian-update` to persist cross-project knowledge to the vault

After the handoff is written, **always invoke the `/obsidian-update:obsidian-update` skill** to capture the session's durable knowledge into the MoxyWolf Obsidian vault.

Invocation: call the `Skill` tool with `skill: "obsidian-update:obsidian-update"`. The skill scans the current conversation for decisions made, research findings, meeting discussions, cross-project insights, action items, and new contacts, then writes properly formatted, cross-linked Markdown notes into the vault.

This is the layer above the project-scoped handoff:

- **Handoff (Step 5)** is project-scoped — lives in the project's `00 – Project Hub/` and tells next-session Claude how to resume *this* project specifically.
- **Cowork session-memory (Step 6)** is Claude-scoped — lives in Claude's own memory system and applies across all future Cowork sessions.
- **Obsidian vault (Step 7)** is organization-scoped — lives in `MoxyWolf Vault/_Shared Knowledge/`, daily notes, project notes, and people notes. Surfaces cross-project patterns and durable institutional knowledge that `/session-start` won't necessarily look at but humans and search will.

All three layers run together at session-end so the wrap-up is one command, not three.

If `/obsidian-update` finds nothing extractable (quick clarification session, casual chat), it will say so honestly and produce no notes — that's fine. Pass it through; don't suppress.

If the `obsidian-update` skill is unavailable in this Cowork install (rare — both plugins ship in the MoxyWolf marketplace), log a one-line warning in the final report and continue. Don't abort the session-end wrap-up because the vault update step is unavailable.

### Step 7b: Mirror the project files to the claude.ai Project

Run this last, after every step that can change a mirrored file (Step 5's handoff, Step 5c's README notes in the handoff, Step 6's team rules and INDEX, Step 7's vault update), so the Project holds the session's final copies.

Write four files into the claude.ai Project attached to this session, with the Projects tool's `project_write`, each at the workspace-relative path the loader stub names, so a session with no disk mount (a scheduled run, a phone or web session, a Mac that's asleep) can still read them (SM-008):

- `<WORKSPACE>/00 – Project Hub/cowork-project-instructions.md`
- `<WORKSPACE>/00 – Project Hub/project-surfaces.json` (vault-only: `MoxyWolf Vault/Projects/<PROJECT_NAME>/00-Hub/project-surfaces.json`, where `/init-project` writes it and the loader stub reads it)
- `<WORKSPACE>/00 – Project Hub/cowork-session-handoff.md`
- `GitHub/Projects/_shared-memory/INDEX.md`

`<WORKSPACE>` is `GitHub/Projects/<PROJECT_NAME>` for an org-shared project, or `MoxyWolf Vault/Projects/<PROJECT_NAME>` for a vault-only one. Pass `local_path` for a file in the session workspace (stage it from the computer first if that's where it lives), otherwise `content`. A file that doesn't exist is skipped and named. With no Project attached (no Projects tool in the session), write nothing and report `not mirrored: no Project attached`. The copies are one-way: never write a Project copy back to disk, because disk wins whenever both are readable.

### Step 7c: Sweep the loop's scratch (SS-001)

Run this after the Project mirror; it changes no mirrored file. Count before characterizing: nothing here is called clean, small or safe until its size is printed.

1. **Measure**, from the macOS shell (Desktop Commander, not `device_bash`, which runs in the Linux VM and can't see the Mac's `/tmp` or `~/Library`):

   ```
   du -sh ~/review-host ~/Library/Caches/ms-playwright /tmp/gstack-ship-* /tmp/qa-* /tmp/*.log 2>/dev/null | sort -h; docker system df 2>/dev/null; du -sh ~/Library/Application\ Support/Claude/vm_bundles 2>/dev/null
   ```

2. **Decide what's a candidate.** Only the loop's own disposables:
   - `/tmp/gstack-ship-*` worktrees that no `git worktree list` still names. Remove, then run `git worktree prune` in that repo.
   - `/tmp/qa-*` captures a report already quotes.
   - `/tmp/<suite>.log` files whose `run-record.json` exists.
   - `~/review-host/node_modules`. The branch checkout stays; `review_host.sh` reinstalls on the next review.

   Docker images and the Playwright cache go on a separate line and are never swept by default: a pruned pinned stack rebuilds on the next suite run and outlasts a single call's timeout, the failure the gstack-build harness note warns about.

3. **Never touch** `GSTACK_PEER_REVIEW_DIR`, `tests/container/results/`, any repository clone, or the Cowork VM bundle. The first two are evidence, and a review ID whose record is gone reads like a claim with nothing behind it.

4. **Ask, then remove.** In a local session, one AskUserQuestion lists each candidate with its size, plus Docker and Playwright as their own option; remove only what the person picks. In a cloud session, remove nothing: report the sizes and leave them.

5. **Report** one line for Step 8: `Scratch: freed <n> GB (<what>); left <m> GB (<what>, why)`. If the sweep couldn't run (no Desktop Commander, the Mac unreachable, the person declined), the line is `Scratch: not measured (<reason>)`, never clean.

### Step 8: Report what was written

Output a short summary in chat. Its last line is `asd-ste100: <n> rewritten, <m> kept as-is` (counts combined across this run), then upstream's `Kept as-is:` line for each kept phrase; or `asd-ste100: not installed` when the skill is missing, and go on. Leave the line out when the run never reached the pass (ST-003), counting Steps 4 and 6 together.

```
## Session handoff saved

✅ [project]/00 – Project Hub/cowork-session-handoff.md

Author: [AUTHOR, title-cased]   [→ baton-passed to [FOR, title-cased]]

Top of stack for next session:
1. [first open-work item title]
2. [second open-work item title]
3. [third open-work item title, if applicable]

[N] local commits this session — pushed / awaiting push (state in the handoff).
[N] procedural reminders captured.

[If FOR is set (baton-pass):]
🪝 **Ping [FOR, title-cased] in Slack** so they know to pick this up.

[If Step 5c wrote README updates:]
README updates written + committed:
- [repo-name]/README.md — [one-line summary of what changed]
(Committed and pushed directly via `git` as the `moxywolf-agent` GitHub App (`agent_token.py exec`, GA-005).)

Project mirror: [the four paths written, or `not mirrored: no Project attached`, or the files skipped and why]

Scratch: [freed <n> GB (<what>); left <m> GB (<what>, why) | not measured (<reason>)]

[If --archive was used:]
Archive: [project]/00 – Project Hub/Session Handoffs/handoff-YYYY-MM-DD-HHMM.md

## Session reviewed

[The Step 3.7 review folder (in a cloud session, the vault path of the checked copy, or that it wasn't kept), its validation status, and its proposals listed by id and one line each for Dorian. Nothing was promoted. Nothing was published unless the person confirmed it; then name the publication and the vault path `read` checked. Or the one-line reason the review didn't run.]

## Vault updated via /obsidian-update

[Summary that /obsidian-update returned: N decision notes, N research notes, N daily-journal entries, N people notes, etc. — or "nothing extractable" if that's what came back.]

Run `/session-start [project]` next time to pick up.
```

Keep it factual. Dorian can open the file in Obsidian to review the full handoff if he wants the detail.

## Edge cases

- **No saved Project Instructions for this project.** Stop and route to `/init-project` first. Don't write a handoff for a project that doesn't have a config.
- **Existing `cowork-session-handoff.md` from a previous session.** Overwrite. Drive versioning preserves the prior version. The canonical file is meant to reflect "the most recent handoff," not an append-only log.
- **Session had no extractable handoff content.** This happens — quick clarifications, casual chat, no work shipped. Say so honestly: "This session didn't produce work that needs a handoff. Nothing to write." Don't manufacture content.
- **Conversation referenced multiple projects.** Pick the dominant one and write the handoff there. If genuinely cross-project (rare), ask the user which project's handoff this should be. Don't write multiple handoffs from one session-end run.
- **Mounting issues — the project's workspace root isn't currently available.** Works online or offline: detect availability via `mcp__remote-devices__get_device_info` → `connectedFolders` when present, else probe the path by listing it. To get it mounted, auto-mount first: **online**, if `mcp__remote-devices__device_request_folder_access` is present, proactively request the root's absolute path, resolved on this Mac by `drive_roots.py` as in session-start's *Standard mounted roots* (batch with any other missing roots in one call for a single approval dialog) — this is the default action, not a fallback; **on-computer**, call `mcp__cowork__request_cowork_directory` with the explicit path if present. Only fall back to asking the user to add the root manually, naming its tail (**online:** the desktop app's **Add folder** button; **offline:** Cowork → Folders → Add) if the relevant tool is unavailable or the user declines — then wait for the system-reminder / re-probe, then write. Don't hard-depend on any one mount tool.
- **User pasted an `/obsidian-update` mid-session, then runs `/session-end`.** Fine. `/session-end` invokes `/obsidian-update` again at Step 7. The second run is idempotent on already-captured content — it'll find less to extract since the mid-session run already wrote the bulk of it. No deduplication needed; obsidian-update handles "I've already seen this" itself.
- **`/obsidian-update` skill unavailable in this Cowork install.** Skip Step 7 with a one-line warning in the final report ("Vault update skipped: obsidian-update skill not available"). Don't abort — the handoff (Step 5) is the load-bearing artifact.
- **No writable GitHub repos listed in project instructions.** Skip Step 5c entirely — don't ask the user to nominate a repo. Project instructions are the source of truth for repo posture.
- **Writable repo's README would need from-scratch authoring.** Step 5c can initialize a README using the canonical 16-section structure if the session produced substantive material. If the session didn't, flag "Author initial README" as Open work and continue.
- **User declined or canceled the Step 3.5 prompt.** Default to `author: dorian` and no `for:` field. Mention the fallback in the Step 8 report (*"Author defaulted to Dorian — pass `--author=<name>` next time to override."*) so the user knows it happened. Don't block the handoff write on a missing answer; the handoff itself is the load-bearing artifact.
- **Flag value isn't one of the four known names.** For `--author` (e.g. `--author=mike`), fall back to asking the question. For `--handoff-to`, first look the value up with `account_handoff.py accounts` (Step 3.5): an account it prints goes to Step 5a, and only a value on neither list (e.g. `--handoff-to=dorianc`) falls back to asking. Don't silently rewrite a value: a person is one of the four canonical lowercase names (`dorian`, `michael`, `dorian-c`, `steven`), so the user needs to confirm.
- **Author and baton-pass target are the same person.** Treat as "just stopping for the day"; drop the `FOR` and omit the `for:` field. Don't re-prompt.

## Why this filename, why this shape

- **Canonical filename `cowork-session-handoff.md`** — `/session-start` reads exactly this path. If we let session-end pick filenames freely, session-start can't find the handoff reliably. One canonical file, always at the same path, is the contract between the two skills.
- **`00 – Project Hub/`** — the same folder that holds `cowork-project-instructions.md` (the stable project config). Handoffs sit next to instructions; both are project-level metadata.
- **Standard sections in the handoff** — `/session-start` parses this structure to surface "Open work" and "Suggested opening line" in its briefing. Deviating from the section names breaks that parse.
- **Drive versioning as audit trail** — Google Drive auto-versions every save. The previous handoff is one click away in Drive's version history. Explicit dated archives (`--archive`) are available when you want a dated file in the filesystem; they're not the default.

## Notes

- This skill complements `/session-start` (read the handoff next time) and bundles `/obsidian-update` (extract durable knowledge to the vault) as a final step. One wrap-up command writes the project-scoped handoff AND captures cross-project knowledge in the vault — no need to remember to run two commands.
- The handoff is intentionally project-scoped. Cross-project knowledge belongs in the vault via `/obsidian-update`, which now runs automatically at Step 7.
- Claude commits AND pushes its code changes directly during the session and at session-end (the README refresh in Step 5c included) via `git` as the `moxywolf-agent` GitHub App (`agent_token.py exec`, GA-005); a repo the app isn't installed on is reported as a gap, never pushed with a person's token, verifying each push via `ls-remote`. The handoff's "Commit & push state" section records which commits landed this session.
- Step ordering matters: handoff (Step 5) before Cowork session-memory (Step 6) before vault update (Step 7). The handoff is the load-bearing artifact for tomorrow; memory is Claude's own context; the vault is the long-term institutional record. If anything fails, the earlier steps stand on their own.
