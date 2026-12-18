---
description: Pre-landing code review with structural checklist
allowed-tools: Read, Grep, Glob, Bash, Edit, Write, Agent
argument-hint: [branch-or-file-path]
---

Run a structured code review on the current branch's changes. Adapted from gstack's `/review` methodology.

Read the gstack-execution skill for context. Then read `references/review-checklist.md` for the full checklist.

## Execution Steps

### Step 0: Detect Environment
Run via Bash:
- `git rev-parse --abbrev-ref HEAD` to get current branch
- `git remote -v` to detect platform (GitHub/GitLab)
- Identify base branch (main/master/develop)
- If $ARGUMENTS contains a file path, scope review to that file

### Step 1: Check for Diff
Run `git diff --stat $(git merge-base HEAD origin/main)..HEAD` (adjust base branch as needed).
If no diff exists, report "Nothing to review — no changes detected on this branch" and stop.

### Step 2: Scope Drift Detection
If plan files exist (TODOS.md, .gstack/plans/, PR descriptions), cross-reference what was requested against what the diff delivers. Flag:
- Work done that wasn't in any plan (scope creep)
- Planned items not present in the diff (incomplete work)

### Step 3: Generate Full Diff
Run `git diff $(git merge-base HEAD origin/main)..HEAD` to get the complete diff.
For large diffs (>2000 lines), break into per-file analysis.

### Step 4: Two-Pass Review

**Pass 1 — CRITICAL (blocking):**
Apply the checklist from `references/review-checklist.md`. Focus on:
- SQL safety (raw queries, string interpolation in SQL)
- Race conditions (concurrent state mutation without locks)
- LLM trust boundaries (user input flowing to system prompts)
- Auth bypass (missing permission checks on new routes)
- Data loss (destructive operations without confirmation)
- Enum/switch completeness (unhandled cases)

**Pass 2 — INFORMATIONAL (non-blocking):**
- Side effects in unexpected places
- Magic numbers without constants
- Dead code introduced by the diff
- Test coverage gaps
- Frontend accessibility issues
- Performance concerns (N+1 queries, unnecessary re-renders)

### Step 5: Test Coverage Analysis
Trace every code path introduced by the diff. For each:
- Is there a test covering the happy path?
- Is there a test covering the error path?
- Are edge cases tested?

Map this as a coverage diagram showing tested vs untested paths.

### Step 6: Produce Findings

Format each finding as:
```
## [CRITICAL|INFO] Finding: {title}

**File:** {path}:{line}
**What:** {description of the issue}
**Why it matters:** {impact on the user or system}
**Fix:** {specific remediation with code example}
```

### Step 6b: Walkthrough for the Release Owner (optional)

If the `archify-pr` skill (tt-a1i/archify, with its core `archify` skill; listed as `archify-pr` or `archify:archify-pr`) is in the session's skill list, run it on the range Step 3 reviewed (`$(git merge-base HEAD origin/main)..HEAD`, the same base and head) and save one walkthrough as `~/.gstack/walkthroughs/<repo>-<branch>-<short-head>.html`, outside the repository's working tree: `<repo>` is the repository directory's name, each `/` in the branch name becomes `-`, and a detached HEAD writes `detached`. The summary's line is `Walkthrough: <that path>`. If the skill is not in the list, the line is `Walkthrough: not built (archify-pr not installed)`. If it does not complete without error with a non-empty HTML file, delete any partial file and the line is `Walkthrough: not built (archify-pr failed)`.

The walkthrough is for the Release Owner only. It is not put in a packet, the reviewer's surface or prompt, a disposition or a release handoff, and it is not evidence for any acceptance criterion. Do not run Archify's `pr attach`: this step posts to no pull request, issue or comment and commits or pushes nothing. It never changes an outcome or blocks a step. Do not copy Archify's text into the report.

### Step 7: Summary

```
REVIEW SUMMARY
══════════════
Branch: {branch} → {base}
Files changed: {N}
Lines: +{added} -{removed}

CRITICAL: {N findings — must fix before merge}
INFO: {N findings — recommended improvements}

Ship readiness: {READY | NEEDS FIXES | BLOCKED}
Walkthrough: {path | not built (<reason>)}
```

Present all findings. Offer to auto-fix mechanical issues (missing null checks, unused imports, missing error handling) if the user approves.

## Restraint layer (ponytail)

Before flagging structure, run `/ponytail-review` to strip over-built code so the review covers only what should exist. See the `ponytail` skill — the YAGNI ladder (does it need to exist; stdlib before custom; native before dependency; one line before fifty), never cutting validation, error handling, security, or accessibility.
