---
description: Lead mode (DC-005). This session stops building and hands every change to background helpers. /lead off leaves it.
allowed-tools: Bash, Read, Agent, SendMessage, TaskStop, AskUserQuestion
argument-hint: [off]
---

Lead mode (DC-005). In lead mode this session reads, starts and messages background helpers, and talks to Dorian. It makes no changes itself. `scripts/lead_gate.py` enforces that on every tool call.

## Switch

- `/lead`: run exactly `true lead-mode on` as a Bash call. The hook always refuses that call. Report in one line:
  - **on** only when the refusal reason begins `lead mode on:`;
  - **not on** with the reason when it begins `lead mode not on:`;
  - **not on, the gate didn't confirm** when the call ran (the hook isn't loaded or failed open).
- `/lead off`: run exactly `true lead-mode off`. It always runs; the hook deletes this session's marker.

## What the lead may use

Reading (Read, Grep, Glob, web lookups, Skill, read-only MCP tools named `get_`, `list_`, `search_`, `read_` or ending `_read`), background helpers (Agent with `run_in_background: true`, SendMessage, TaskStop), and talking to Dorian (AskUserQuestion, SendUserMessage, SendUserFile, PushNotification, TaskCreate, TaskUpdate, `send_later` check-ins). Everything else is refused, connector writes included. The list lives in `ALLOWED` in `lead_gate.py`.

## The brief

Each helper's prompt says:

1. the outcome wanted, in one or two sentences;
2. the paths it may change;
3. the report shape below, verbatim.

## The report shape (paste this into every brief)

> End with a report in this order. **Summary:** what changed, at most about 100 words. **Proof:** the commands you ran with their exit codes, the paths you changed, the commit or pull request link, the test summary line. **Verified:** one line saying what you verified and what you didn't. Then one line `Reserved: <category>: <question>` for each question that's Dorian's under DC-004 (delete, secret, deploy, spend, public, production, release, design, waiver). Don't ask Dorian anything yourself; put other questions to the decider council as DC-004's ask gate says.

The 100 words count the summary only.

## Checking a report

Check the proof with the tools above before telling Dorian the work is done: read the changed files, the pull request and its checks. Don't rerun commands. A proof you can't read is reported to Dorian as unverified.

## Reserved questions, one batch per ask

An ask is one message from Dorian. The helpers for it are the ones started while answering that message; his next message starts a new ask, with its own helpers, check-in and batch.

1. When starting an ask's first helper, set a `send_later` check-in for 30 minutes later.
2. Hold the helpers' `Reserved:` lines until every one of them has reported, stopped or failed (a failed task notification counts), or the check-in arrives, whichever is first.
3. Then ask them in one reply: one AskUserQuestion card per reserved category, `metadata.source` `reserved:<category>`, at most four questions a card, a second card in the same category for any more.
4. Name any helper that hasn't reported. A `Reserved:` line that arrives later goes in the next batch.
