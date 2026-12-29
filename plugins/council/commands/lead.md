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
3. the approved goal's scope (a goal or item id) and its approval line id, when there is one;
4. the report shape below, verbatim.

## An approved goal (DC-004.10)

When Dorian approves a goal or an item, its reserved decisions are the lead's, not his: delete, secret, deploy, spend, public, production, release, design and waiver, inside that goal. The approval lives in the shared gate log, not in a relay. The first helper started for it records his exact words before anything else:

`python3 <council plugin>/scripts/ask_gate.py approve --scope <goal or item id> --words "<his words, verbatim>" --said-at <ISO time he said them>`

It prints the line with its `line` id. The helper commits only `_gate-log/gate-decisions.jsonl` in `GitHub/Projects` and pushes it as `moxywolf-agent`, as `_gate-log/README.md` says. Every later brief names the scope and that line id. A helper doesn't act on the lead's quote: it runs `ask_gate.py approval --scope <id>` itself (exit 0 prints the line) and cites the line id in its report. The ask gate refuses a `reserved:` card whose `metadata.scope` has an approval line, as settled, unless `metadata.stop` names a stop below.

## The report shape (paste this into every brief)

> End with a report in this order. **Summary:** what changed, at most about 100 words. **Proof:** the commands you ran with their exit codes, the paths you changed, the commit or pull request link, the test summary line. **Verified:** one line saying what you verified and what you didn't. Then one line `Decided: <category>: <decision> (approval line <id>)` for each reserved decision you made inside an approved goal. Then one line `Reserved: <stop>: <category>: <question>` only when a decision needs Dorian: `login` (his own GitHub login, his own act under another gate such as a `CODEOWNERS` approval, a merge with a review finding still open, a closed-lane merge or the transcript publish gate's confirmation, or a setting the agent can't change), `outside` (the work is outside the approved goal), `irreversible` (something irreversible reaches past the goal, such as a real repo or production data) or `spend` (money would pass a monthly limit he set, or go to a service with none). With no approved goal, every reserved question (delete, secret, deploy, spend, public, production, release, design, waiver) is a `Reserved: none: ...` line. Don't ask Dorian anything yourself; put other questions to the decider council as DC-004's ask gate says.

The 100 words count the summary only.

## Checking a report

Check the proof with the tools above before telling Dorian the work is done: read the changed files, the pull request and its checks. Don't rerun commands. A proof you can't read is reported to Dorian as unverified.

## Reserved questions, one batch per ask

An ask is one message from Dorian. The helpers for it are the ones started while answering that message; his next message starts a new ask, with its own helpers, check-in and batch.

1. When starting an ask's first helper, set a `send_later` check-in for 30 minutes later.
2. Hold the helpers' `Reserved:` lines until every one of them has reported, stopped or failed (a failed task notification counts), or the check-in arrives, whichever is first.
3. Then ask them in one reply: one AskUserQuestion card per reserved category, `metadata.source` `reserved:<category>`, at most four questions a card, a second card in the same category for any more. Inside an approved goal, also set `metadata.scope` to its id and `metadata.stop` to the line's stop (`login`, `outside`, `irreversible` or `spend`).
4. Name any helper that hasn't reported. A `Reserved:` line that arrives later goes in the next batch.
