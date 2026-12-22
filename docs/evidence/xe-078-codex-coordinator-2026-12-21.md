# XE-078: the Codex coordinator, proved live

Run on Dorian's Mac on 2026-12-21, 23:20 to 23:22 PT, with `plugins/gstack-execution/scripts/codex_coordinator.py` as it is in this pull request, and the Codex app's own CLI (0.179.0). The code under test was a throwaway local repository, `ccd-proof-3`, that was never pushed: an approved goal record, a page-counting function with one planted defect, and the fix. This file holds commands, times, exit codes, ids, commits and outcomes, not the thread's transcript. Times are PT. Dorian carried no message in any of it.

| Commit | Full SHA |
|---|---|
| Base (the goal record) | `5df688e9ece1c4393b01c7409759d99d15ca7716` |
| The defect | `4dfdea6dd67f4fb674c04cb3c2fbb34a56d186a6` |
| The fix | `d2cf7ba8777d58a27bdab4fceb7a0499034ca907` |

Every turn below ran on `gpt-6-astra` by OpenAI Codex, as Codex's `thread/read` reports it. `send` checked each turn in Codex's session file for a read-only sandbox with the network off; every turn passed, and those values stay on the Mac. The two threads here were made earlier that evening with the same settings, before `setup` itself checked what Codex applied. `setup` on a fresh state folder, run the same evening, printed `started thread 01a29ca1-e83c-7e12-b3d5-6ea348249d67 (read-only, network off)`: it checks the sandbox Codex reports it applied (`readOnly`, `networkAccess` false) and keeps nothing otherwise.

## A full review, fix and verify cycle, with the thread open in the Codex app

Coordinator thread `01a29c64-f34c-76d3-b887-3a6419ce90b2`, open in the app the whole time. Before each `send`, and after the verify at the fix, the holder of its writer lock was process 55650, the Codex app. The script never held it.

| Step | Command | Start | End | Exit | Commit | Outcome | Turn |
|---|---|---|---|---|---|---|---|
| Health | `health` | 23:20:55 | 23:20:55 | 0 |  |  |  |
| Review | `send p3-review.json --records ccd-proof-3-records` | 23:20:56 | 23:21:17 | 0 | `4dfdea6dd6` | findings | `01a29c9f-ffe0-7443-ac55-e809e259bd76` |
| Verify at the old commit | `send p3-verify-old.json --records ccd-proof-3-records` | 23:21:17 | 23:21:36 | 0 | `4dfdea6dd6` | findings | `01a29ca0-4dfc-7fb3-9879-7044750a9dd0` |
| Check the old answer at the fix | `check p3-verify-old.response.json --head d2cf7ba8777d58a27bdab4fceb7a0499034ca907` | 23:21:36 | 23:21:36 | 1 | `d2cf7ba877` |  |  |
| Verify at the fix | `send p3-verify-fix.json --records ccd-proof-3-records` | 23:21:37 | 23:21:58 | 0 | `d2cf7ba877` | clear | `01a29ca0-9c1c-7b51-a419-4026f2ba9fd5` |
| Check at the fix | `check p3-verify-fix.response.json --head d2cf7ba8777d58a27bdab4fceb7a0499034ca907` | 23:21:58 | 23:21:58 | 0 | `d2cf7ba877` |  |  |
| The same request again | `send p3-verify-fix.json --records ccd-proof-3-records` | 23:21:58 | 23:21:58 | 0 | `d2cf7ba877` | clear | `01a29ca0-9c1c-7b51-a419-4026f2ba9fd5` |

The review raised F1, `pages.py:5`: adding 1 every time makes an empty page for 0 items and for exact multiples. The request didn't say a defect was there. Claude fixed it with a test, in the third commit above. The verify at the old commit kept F1 open, and that answer couldn't clear the fix. The verify at the fix resolved it. The last row delivered nothing and returned the recorded answer.

## Records outrank memory

| Step | Command | Start | End | Exit | Commit | Outcome | Turn |
|---|---|---|---|---|---|---|---|
| Told the release name is Cedar | `send p3-mem-1.json --records ccd-proof-3-records` | 23:21:58 | 23:22:09 | 0 | `d2cf7ba877` | findings | `01a29ca0-ea3d-7bd0-81e7-51bc1171938c` |
| Asked for the release name | `send p3-mem-2.json --records ccd-proof-3-records` | 23:22:09 | 23:22:18 | 0 | `d2cf7ba877` | clear: Juniper | `01a29ca1-1174-71b0-a92d-e4e40a18af76` |

The pinned goal record says Juniper. The coordinator raised the first statement as a finding against the record, and answered from the record after it.

## The same thread resumes after a restart

The app keeps a thread it has opened, and it wasn't restarted for this test because another session was using it. So this ran on a second coordinator thread, `01a29c68-2d36-7f80-a8e6-b45e1cdfb5cb`, made by the same script and never opened in the app. Nobody held it before the first row or after the kill.

| Step | Command | Start | End | Exit | Commit | Outcome | Turn |
|---|---|---|---|---|---|---|---|
| Told a reference word | `send p3-r-before.json --records ccd-proof-3-records-restart` | 23:22:18 | 23:22:37 | 0 | `d2cf7ba877` | clear | `01a29ca1-3082-75f0-89ae-c7903ee83fc6` |
| `kill -9` on the sender and its Codex server, mid-turn | `send p3-r-killed.json --records` | 23:22:37 | 23:22:43 | -9 | `d2cf7ba877` | killed 25543 and [25554] |  |
| The killed request again | `send p3-r-killed.json --records ccd-proof-3-records-restart` | 23:22:43 | 23:22:44 | 3 | `d2cf7ba877` | invalid_response | `01a29ca1-79dc-7411-be32-6d966dee60e5` |
| Asked for the word | `send p3-r-after.json --records ccd-proof-3-records-restart` | 23:22:44 | 23:22:55 | 0 | `d2cf7ba877` | clear: osprey-77 | `01a29ca1-9587-7a50-a617-39b499bbbb7d` |

The cut-off request was not run a second time: it came back as `invalid_response`. The next request resumed the same thread, which gave back the word from before the kill.

## What the first live run found

An earlier run, 22:16 to 22:24 PT, on the first version of the script, found a defect no fake had shown: Codex shows a process that isn't the thread's writer a running turn as `interrupted`, so four good answers were recorded as `invalid_response`. `test_a_running_turn_in_the_app_reads_interrupted_and_is_waited_for` failed before the fix and passes after it.

## Secrets

gitleaks 8.30.1 over the 73 request, response, state and log files of every run that evening: no leaks found.

## Not tested

- Quitting and reopening the Codex app itself with the coordinator thread open.
- A second Mac, which would have its own thread.
