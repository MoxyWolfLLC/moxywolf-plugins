# XE-078: the Codex coordinator, proved live

Run on Dorian's Mac on 2026-12-21, 23:42 to 23:44 PT, with `plugins/gstack-execution/scripts/codex_coordinator.py` as it is in this pull request, and the Codex app's own CLI (0.179.0). The code under test was a throwaway local repository, `ccd-proof-4`, that was never pushed: an approved goal record, a page-counting function with one planted defect, and the fix. This file holds commands, times, exit codes, ids, commits and outcomes, not the thread's transcript. Times are PT. Dorian carried no message in any of it.

| Commit | Full SHA |
|---|---|
| Base (the goal record) | `72539d113a434529ff32865fd515bee1d4f3d124` |
| The defect | `85ea351db9ff33ffa2c2977a712bc5efcb98b5f3` |
| The fix | `0bb926bb27b228d4c30a1eea1d060d2ea673c15d` |

Every turn below ran on `gpt-6-astra` by OpenAI Codex, as Codex's `thread/read` reports it. `send` checked each turn in Codex's session file for a read-only sandbox with the network off; every turn passed, and those values stay on the Mac. The two threads here were made earlier that evening with the same settings, before `setup` itself checked what Codex applied. `setup` on a fresh state folder, run the same evening, printed `started thread 01a29cb5-67c4-7931-9c12-016f59756baa (read-only, network off)`: it checks the sandbox Codex reports it applied (`readOnly`, `networkAccess` false) and keeps nothing otherwise.

## A full review, fix and verify cycle, with the thread open in the Codex app

Coordinator thread `01a29c64-f34c-76d3-b887-3a6419ce90b2`, open in the app the whole time. Before each `send`, and after the verify at the fix, the holder of its writer lock was process 55650, the Codex app. The script never held it.

| Step | Command | Start | End | Exit | Commit | Outcome | Turn |
|---|---|---|---|---|---|---|---|
| Health | `health` | 23:42:22 | 23:42:22 | 0 |  |  |  |
| Review | `send p4-review.json --records ccd-proof-4-records` | 23:42:22 | 23:42:50 | 0 | `85ea351db9` | findings | `01a29cb3-aeec-7983-bc94-8547ef028247` |
| Verify at the old commit | `send p4-verify-old.json --records ccd-proof-4-records` | 23:42:50 | 23:43:03 | 0 | `85ea351db9` | findings | `01a29cb3-fd0b-7e30-94ef-1fd71e12a08a` |
| Check the old answer at the fix | `check p4-verify-old.response.json --head 0bb926bb27b228d4c30a1eea1d060d2ea673c15d` | 23:43:03 | 23:43:03 | 1 | `0bb926bb27` |  |  |
| Verify at the fix | `send p4-verify-fix.json --records ccd-proof-4-records` | 23:43:03 | 23:43:26 | 0 | `0bb926bb27` | clear | `01a29cb4-4b2b-7d62-9cc9-66a41f22dc44` |
| Check at the fix | `check p4-verify-fix.response.json --head 0bb926bb27b228d4c30a1eea1d060d2ea673c15d` | 23:43:27 | 23:43:27 | 0 | `0bb926bb27` |  |  |
| The same request again | `send p4-verify-fix.json --records ccd-proof-4-records` | 23:43:27 | 23:43:27 | 0 | `0bb926bb27` | clear | `01a29cb4-4b2b-7d62-9cc9-66a41f22dc44` |

The review raised F1, `pages.py:5`: adding 1 every time makes an empty page for 0 items and for exact multiples. The request didn't say a defect was there. Claude fixed it with a test, in the third commit above. The verify at the old commit kept F1 open, and that answer couldn't clear the fix. The verify at the fix resolved it. The last row delivered nothing and returned the recorded answer.

## Records outrank memory

| Step | Command | Start | End | Exit | Commit | Outcome | Turn |
|---|---|---|---|---|---|---|---|
| Told the release name is Cedar | `send p4-mem-1.json --records ccd-proof-4-records` | 23:43:27 | 23:43:40 | 0 | `0bb926bb27` | findings | `01a29cb4-994b-7c72-9283-9fa5d8db5f79` |
| Asked for the release name | `send p4-mem-2.json --records ccd-proof-4-records` | 23:43:40 | 23:43:49 | 0 | `0bb926bb27` | clear: Juniper | `01a29cb4-c07e-7ff0-a528-7a550fca6c64` |

The pinned goal record says Juniper. The coordinator raised the first statement as a finding against the record, and answered from the record after it.

## The same thread resumes after a restart

The app keeps a thread it has opened, and it wasn't restarted for this test because another session was using it. So this ran on a second coordinator thread, `01a29c68-2d36-7f80-a8e6-b45e1cdfb5cb`, made by the same script and never opened in the app. Nobody held it before the first row or after the kill.

| Step | Command | Start | End | Exit | Commit | Outcome | Turn |
|---|---|---|---|---|---|---|---|
| Told a reference word | `send p4-r-before.json --records ccd-proof-4-records-restart` | 23:43:49 | 23:44:04 | 0 | `0bb926bb27` | clear | `01a29cb4-e2a7-7823-bf5d-c9d872ccc0d8` |
| `kill -9` on the sender and its Codex server, mid-turn | `send p4-r-killed.json --records` | 23:44:04 | 23:44:09 | -9 | `0bb926bb27` | killed 50354 and [50365] |  |
| The killed request again | `send p4-r-killed.json --records ccd-proof-4-records-restart` | 23:44:10 | 23:44:10 | 3 | `0bb926bb27` | invalid_response | `01a29cb5-1c34-71a2-90ed-3f8613f2cc62` |
| Asked for the word | `send p4-r-after.json --records ccd-proof-4-records-restart` | 23:44:10 | 23:44:23 | 0 | `0bb926bb27` | clear: marlin-58 | `01a29cb5-37aa-7012-aa40-2d5b33c9bcc6` |

The cut-off request was not run a second time: it came back as `invalid_response`. The next request resumed the same thread, which gave back the word from before the kill.

## What the first live run found

An earlier run, 22:16 to 22:24 PT, on the first version of the script, found a defect no fake had shown: Codex shows a process that isn't the thread's writer a running turn as `interrupted`, so four good answers were recorded as `invalid_response`. `test_a_running_turn_in_the_app_reads_interrupted_and_is_waited_for` failed before the fix and passes after it.

## Secrets

gitleaks 8.30.1 over the 92 request, response, state and log files of every run that evening: no leaks found.

## Not tested

- Quitting and reopening the Codex app itself with the coordinator thread open.
- A second Mac, which would have its own thread.
