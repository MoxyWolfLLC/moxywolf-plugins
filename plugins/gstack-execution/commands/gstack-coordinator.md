---
description: Ask the persistent Codex coordinator thread directly (XE-078) - send a request, get its answer back, verify a fix - without Dorian carrying messages
argument-hint: [setup | send <request.json> | check <response.json> | status | health | stop | start]
---

One Codex thread on this Mac is the coordinator. Claude sends it a request file and gets the answer back in the same call, whether or not the thread is open in the Codex app. Run it from the Mac's own shell, since it needs the Codex CLI and login there:

```bash
CC="${CLAUDE_PLUGIN_ROOT}/scripts/codex_coordinator.py"
python3 "$CC" setup                                    # once per Mac; a second run keeps the thread
python3 "$CC" send request.json --records <folder>     # waits for the answer and records both sides
python3 "$CC" check <folder>/<id>.response.json --head <sha>
python3 "$CC" status --records <folder>
python3 "$CC" health
python3 "$CC" stop                                     # every send refuses until `start`
```

```mermaid
flowchart LR
    D[Dorian] -->|approves one goal| C[Claude]
    R[(Repository records<br/>goal, decisions, pinned commits)] --> C
    C -->|send: codex queue| T[Codex coordinator thread<br/>read-only]
    R -->|git show at the pinned commit| T
    T -->|answer, read by send| C
    C -->|request and response files| R
    C -->|change to review| P[Fresh reviewer session<br/>peer_review.py]
    P -->|findings| C
    C -->|one completion report| D
```

**The loop.** Send a `review` or `decide` request. Fix what it finds, inside the approved scope. Commit, then send a `verify` request whose `head_sha` is the new commit and whose `prior_findings` are the findings from the last response. The finding is closed when `check` passes at that commit. Don't bring any of these messages to Dorian. Bring him the finished result, or a decision that is his.

**The request** is one JSON object: `request_id`, `sender`, `recipient` (`codex-coordinator`), `project`, `goal`, `kind` (`review`, `decide` or `verify`), `repo` (a local path), `base_sha`, `head_sha`, `ask`, `acceptance_criteria`, `exclusions`, `context_refs` (`[{repo, commit, path}]`), `prior_findings`, and `limits` (`{timeout_seconds, max_requests}`). Put the approved goal and decisions in committed files and name them in `context_refs`: the coordinator is told that those records outrank its memory. Keep `<folder>` inside the goal's repository, one folder per goal, and commit it with the work.

**What it is not.** The coordinator never writes, merges or approves, and its answer is not an independent review. `/gstack-peer-review` still opens a fresh session for that, and `release` never reads a coordinator response. Its thread is read-only, but like any reviewer on this Mac it can read files outside the repository, so never point it at credentials or a holdout.

**When it doesn't answer.** Exit 2 is a refusal and nothing was sent. Exit 3 is an answer that can't be used: read the reason, then try again under a new `request_id`. Exit 4 is a delivery failure after three retries: nothing was sent, so send it again. Exit 5 is no answer in time: send the same request again, which looks for the answer and never delivers it twice. If it never turns up, or the turn was cut off (exit 3), use a new `request_id`.

It costs Codex usage on Dorian's ChatGPT plan and nothing metered, and it runs only while a request is open. Each Mac has its own thread.
