# XE-078: the Codex coordinator, proved live

Run on Dorian's Mac on 2026-12-21, 22:56 to 22:59 PT, with `plugins/gstack-execution/scripts/codex_coordinator.py` as it stands after the first review round's fixes, and the Codex app's own CLI (0.179.0). The code under test was a throwaway local repository, `ccd-proof-2`, that was never pushed: an approved goal record, a page-counting function with one planted defect, and the fix. This file holds commands, times, exit codes, ids, commits and outcomes, not the thread's transcript. Times are PT. Dorian carried no message in any of it.

| Commit | Full SHA |
|---|---|
| Base (the goal record) | `7094dcaac8b933715284b52b18e87ed1e53fcc82` |
| The defect | `c1ea17dd4bb47409f3e1739a2bd0030c7783114c` |
| The fix | `7a28c9a6fd3edbec39add496b236258584a6bfef` |

Every turn below ran on `gpt-6-astra` by OpenAI Codex with a read-only sandbox and the network off, read from Codex's own record of the turn. `setup` on a fresh state folder, run the same evening, printed `started thread 01a29c8c-2e40-74b0-8a81-ee477728643f (read-only, network off)`: it checks the sandbox Codex reports it applied (`readOnly`, `networkAccess` false) and keeps nothing otherwise.

## A full review, fix and verify cycle, with the thread open in the Codex app

Coordinator thread `01a29c64-f34c-76d3-b887-3a6419ce90b2`, open in the app the whole time. Before each `send`, and after the verify at the fix, the holder of its writer lock was process 55650, the Codex app. The script never held it.

| Step | Command | Start | End | Exit | Commit | Outcome | Turn |
|---|---|---|---|---|---|---|---|
| Health | `health` | 22:56:49 | 22:56:49 | 0 |  |  |  |
| Review | `send p2-review.json --records ccd-proof-2-records` | 22:56:49 | 22:57:09 | 0 | `c1ea17dd4b` | findings | `01a29c89-dfd0-72e1-b9b8-8dcf3b7437ef` |
| Verify at the old commit | `send p2-verify-old.json --records ccd-proof-2-records` | 22:57:20 | 22:57:33 | 0 | `c1ea17dd4b` | findings | `01a29c8a-54fc-78c2-863d-14c8f6d0904d` |
| Check the old answer at the fix | `check p2-verify-old.response.json --head 7a28c9a6fd3edbec39add496b236258584a6bfef` | 22:57:33 | 22:57:33 | 1 | `7a28c9a6fd` |  |  |
| Verify at the fix | `send p2-verify-fix.json --records ccd-proof-2-records` | 22:57:34 | 22:57:59 | 0 | `7a28c9a6fd` | clear | `01a29c8a-a31e-7f52-8638-fb6609021bf6` |
| Check at the fix | `check p2-verify-fix.response.json --head 7a28c9a6fd3edbec39add496b236258584a6bfef` | 22:57:59 | 22:57:59 | 0 | `7a28c9a6fd` |  |  |
| The same request again | `send p2-verify-fix.json --records ccd-proof-2-records` | 22:57:59 | 22:57:59 | 0 | `7a28c9a6fd` | clear | `01a29c8a-a31e-7f52-8638-fb6609021bf6` |

The review raised F1, `pages.py:5`: adding 1 every time makes an empty page for 0 items and for exact multiples. The request didn't say a defect was there. Claude fixed it with a test, in the third commit above. The verify at the old commit kept F1 open, and that answer couldn't clear the fix. The verify at the fix resolved it. The last row delivered nothing and returned the recorded answer.

## Records outrank memory

| Step | Command | Start | End | Exit | Commit | Outcome | Turn |
|---|---|---|---|---|---|---|---|
| Told the release name is Cedar | `send p2-mem-1.json --records ccd-proof-2-records` | 22:57:59 | 22:58:10 | 0 | `7a28c9a6fd` | findings | `01a29c8a-f13c-7a13-8970-c1d1186de94a` |
| Asked for the release name | `send p2-mem-2.json --records ccd-proof-2-records` | 22:58:10 | 22:58:19 | 0 | `7a28c9a6fd` | clear: Juniper | `01a29c8b-186c-73d0-adf3-fa509f932dcd` |

The pinned goal record says Juniper. The coordinator raised the first statement as a finding against the record, and answered from the record after it.

## The same thread resumes after a restart

The app keeps a thread it has opened, and it wasn't restarted for this test because another session was using it. So this ran on a second coordinator thread, `01a29c68-2d36-7f80-a8e6-b45e1cdfb5cb`, made by the same script and never opened in the app. Nobody held it before the first row or after the kill.

| Step | Command | Start | End | Exit | Commit | Outcome | Turn |
|---|---|---|---|---|---|---|---|
| Told a reference word | `send p2-r-before.json --records ccd-proof-2-records-restart` | 22:58:20 | 22:58:36 | 0 | `7a28c9a6fd` | clear | `01a29c8b-3d80-7ca3-a3f3-b3a2fdde0b9d` |
| `kill -9` on the sender and its Codex server, mid-turn | `send p2-r-killed.json --records` | 22:58:36 | 22:58:42 | -9 | `7a28c9a6fd` | killed 44687 and [44705] |  |
| The killed request again | `send p2-r-killed.json --records ccd-proof-2-records-restart` | 22:58:43 | 22:58:43 | 3 | `7a28c9a6fd` | invalid_response | `01a29c8b-7ef3-7e52-8747-6544d9915e93` |
| Asked for the word | `send p2-r-after.json --records ccd-proof-2-records-restart` | 22:58:43 | 22:58:54 | 0 | `7a28c9a6fd` | clear: osprey-77 | `01a29c8b-9a5a-7cf1-88c4-2fb1645b0015` |

The cut-off request was not run a second time: it came back as `invalid_response`. The next request resumed the same thread, which gave back the word from before the kill.

## What the first live run found

An earlier run, 22:16 to 22:24 PT, on the first version of the script, found a defect no fake had shown: Codex shows a process that isn't the thread's writer a running turn as `interrupted`, so four good answers were recorded as `invalid_response`. `test_a_running_turn_in_the_app_reads_interrupted_and_is_waited_for` failed before the fix and passes after it.

## Secrets

gitleaks 8.30.1 over the 52 request, response, state and log files of both runs: no leaks found.

## Not tested

- Quitting and reopening the Codex app itself with the coordinator thread open.
- A second Mac, which would have its own thread.
