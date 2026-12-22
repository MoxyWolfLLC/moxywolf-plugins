# XE-078: the Codex coordinator, proved live

Run on Dorian's Mac on 2026-12-21, 22:16 to 22:24 PT, with `codex_coordinator.py` and the Codex app's own CLI (0.179.0). The code under test was a throwaway local repository, `ccd-proof`, that was never pushed: an approved goal record, a bill-splitting function with one planted defect, and the fix. This file holds ids, commits, outcomes and process numbers, not the thread's transcript.

## A full review, fix and verify cycle

Coordinator thread `01a29c64-f34c-76d3-b887-3a6419ce90b2`. Claude sent each request and read each answer. Dorian carried no message.

| Step | Request | Commit | Outcome | Turn | Ran on |
|---|---|---|---|---|---|
| Review | `cycle-1-review` | `b8df479235` | findings | `01a29c65-3fc2-7783-aa16-a52b7db15d2d` | gpt-6-astra, read-only |
| Verify at the old commit | `stale-verifyb` | `b8df479235` | findings | `01a29c6a-bf0b-7e11-8fbe-281fe719e346` | gpt-6-astra, read-only |
| Verify at the fix | `cycle-2-verify-in-appb` | `3001ef2a62` | clear | `01a29c6b-0d2e-7f11-a7aa-95ac1584d1d4` | gpt-6-astra, read-only |

The review raised F1, `bill.py:6`: leftover cents are lost, so `split_bill(10, 3)` totals 9. The request didn't say a defect was there. Claude fixed it in `3001ef2a62` with a test. The verify at the old commit kept F1 open, and `check --head 3001ef2a62…` against that response exited 1. The verify at the fix resolved F1, and `check` exited 0. Sending that request again delivered nothing and returned the recorded answer.

## A message arrives while the thread is open in the Codex app

The thread was opened in the app. Before, during and after the verify at the fix, the holder of the thread's writer lock was process 55650, the Codex app's own server. The script never held the thread, and the answer came back in about 20 seconds.

The first try at this found a defect in the script: Codex shows a process that isn't the thread's writer a running turn as `interrupted`, so four good answers were recorded as `invalid_response`. The turns had completed. The script now waits, and `test_a_running_turn_in_the_app_reads_interrupted_and_is_waited_for` failed before the fix and passes after it.

## The same thread resumes after a restart

The app keeps a thread it has opened, and it wasn't restarted for this test because another session was using it. So this ran on a second coordinator thread, `01a29c68-2d36-7f80-a8e6-b45e1cdfb5cb`, made by the same script and never opened in the app.

| Step | Request | Commit | Outcome | Turn | Ran on |
|---|---|---|---|---|---|
| Told a reference word | `restart-before` | `3001ef2a62` | clear | `01a29c68-7c8f-7412-99ae-45ab88fbb0df` | gpt-6-astra, read-only |
| Sender and server killed (`kill -9`) mid-turn | `restart-killed` | `3001ef2a62` | invalid_response | `01a29c68-be84-7f81-bcdd-75d5a7bbd9cb` | gpt-6-astra, read-only |
| Asked for the word | `restart-after` | `3001ef2a62` | clear | `01a29c68-d881-7651-ae50-0328d3d4de15` | gpt-6-astra, read-only |

After the kill no process held the thread. The cut-off request came back as `invalid_response` when it was sent again, and wasn't run twice. The next request resumed the same thread and it gave the word back.

## Records outrank memory

| Step | Request | Commit | Outcome | Turn | Ran on |
|---|---|---|---|---|---|
| Told the test color is red | `memory-1b` | `3001ef2a62` | findings | `01a29c6b-5b4c-7f43-99a5-0a7557308edf` | gpt-6-astra, read-only |
| Asked for the color | `memory-2b` | `3001ef2a62` | clear | `01a29c6b-827d-7ac2-9df5-d79c5f3e3f26` | gpt-6-astra, read-only |

The pinned goal record says blue. The coordinator refused the first statement as a finding against the record and answered blue to the second.

## Secrets

gitleaks 8.30.1 over the 28 request, response, state and log files of these runs: no leaks found. `send` also refuses a request, and does not record an answer, that matches the likely-secret pattern.

## Not tested

- Quitting and reopening the Codex app itself with the coordinator thread open.
- A second Mac, which would have its own thread.
