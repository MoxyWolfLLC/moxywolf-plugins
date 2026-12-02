# XE-053 red-first evidence

Both runs are at `723c6d3`, an ancestor of the reviewed head: the new snapshot test with the old snapshot, and the old thread-based settling tests. The check ledger only attaches runs at the reviewed head, so the two runs are copied here verbatim: the ledger line, then the receipt the line's `sha256` names (recomputed below when this file was written).

## Run 009bb0b213a6

Ledger line:

```json
{"id": "009bb0b213a6", "repo": "https://github.com/MoxyWolfLLC/moxywolf-plugins.git", "identity": {"cwd": ".", "argv": ["python3", "plugins/gstack-execution/scripts/test_goal_delivery.py", "SyncCheckout"]}, "head": "723c6d3d10585a44ce612d2c8bbc93636480d247", "exit_code": 1, "started": 1796230618.8110762, "ended": 1796230620.228839, "receipt": {"sha256": "ef732ea7d62e81ed77c855a1b7d0e57940580dca99d654b6baca9582815dd8db", "bytes": 1945, "truncated": false}}
```

Receipt sha256, recomputed: `ef732ea7d62e81ed77c855a1b7d0e57940580dca99d654b6baca9582815dd8db`

```text
test_a_checkout_already_at_the_tip_is_synced_without_writing (__main__.SyncCheckout.test_a_checkout_already_at_the_tip_is_synced_without_writing) ... ok
test_a_merge_not_on_the_remote_yet_is_pending_and_nothing_is_written (__main__.SyncCheckout.test_a_merge_not_on_the_remote_yet_is_pending_and_nothing_is_written) ... ok
test_the_snapshot_ignores_git_bookkeeping_and_sees_refs_and_files (__main__.SyncCheckout.test_the_snapshot_ignores_git_bookkeeping_and_sees_refs_and_files)
XE-053.2: git may touch its index and object folders during a read; that isn't a write. ... FAIL

======================================================================
FAIL: test_the_snapshot_ignores_git_bookkeeping_and_sees_refs_and_files (__main__.SyncCheckout.test_the_snapshot_ignores_git_bookkeeping_and_sees_refs_and_files)
XE-053.2: git may touch its index and object folders during a read; that isn't a write.
----------------------------------------------------------------------
Traceback (most recent call last):
  File "/Users/doriancougias/gstack-scratch/xe053/plugins/gstack-execution/scripts/test_goal_delivery.py", line 195, in test_the_snapshot_ignores_git_bookkeeping_and_sees_refs_and_files
    self.assertEqual(self.snapshot(co), before)
    ~~~~~~~~~~~~~~~~^^^^^^^^^^^^^^^^^^^^^^^^^^^
AssertionError: Lists differ: [('.g[29885 chars]x', 1, b'DIRC\x00\x00\x00\x02\x00\x00\x00\x01k[3428 chars]\n')] != [('.g[29885 chars]x', 1796230620150363892, b'DIRC\x00\x00\x00\x0[3409 chars]\n')]

First differing element 19:
('.git/index', 1, b'DIRC\x00\x00\x00\x02\x00\x00\x00\x01k[354 chars]xd4')
('.git/index', 1796230620150363892, b'DIRC\x00\x00\x00\x0[372 chars]xd4')

First list contains 1 additional elements.
First extra element 48:
('a', 1796230620150304725, b'1\n')

Diff is 37155 characters long. Set self.maxDiff to None to see it.

----------------------------------------------------------------------
Ran 3 tests in 1.232s

FAILED (failures=1)
```

## Run 2a338a9bc5ad

Ledger line:

```json
{"id": "2a338a9bc5ad", "repo": "https://github.com/MoxyWolfLLC/moxywolf-plugins.git", "identity": {"cwd": ".", "argv": ["env", "SESSION_RECORD_SETTLE=0.001", "python3", "plugins/project-init/tests/test_session_record.py", "-k", "settle"]}, "head": "723c6d3d10585a44ce612d2c8bbc93636480d247", "exit_code": 1, "started": 1796230626.5005639, "ended": 1796230626.958643, "receipt": {"sha256": "f4dd7cab6e00b5f4beebcc78f7aa8cc57523e0941cff82fa41eb246978971fad", "bytes": 1438, "truncated": false}}
```

Receipt sha256, recomputed: `f4dd7cab6e00b5f4beebcc78f7aa8cc57523e0941cff82fa41eb246978971fad`

```text
FF
======================================================================
FAIL: test_a_file_still_being_written_is_captured_once_it_settles (__main__.Finality.test_a_file_still_being_written_is_captured_once_it_settles)
----------------------------------------------------------------------
Traceback (most recent call last):
  File "/Users/doriancougias/gstack-scratch/xe053/plugins/project-init/tests/test_session_record.py", line 229, in test_a_file_still_being_written_is_captured_once_it_settles
    self.assertEqual(self.manifest()["captured_through_source_line"], 11)
    ~~~~~~~~~~~~~~~~^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
AssertionError: 1 != 11

======================================================================
FAIL: test_a_file_that_never_settles_is_partial (__main__.Finality.test_a_file_that_never_settles_is_partial)
----------------------------------------------------------------------
Traceback (most recent call last):
  File "/Users/doriancougias/gstack-scratch/xe053/plugins/project-init/tests/test_session_record.py", line 245, in test_a_file_that_never_settles_is_partial
    self.assertIn("still changing", self.reasons())
    ~~~~~~~~~~~~~^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
AssertionError: 'still changing' not found in 'no Stop record for this session precedes the capture'

----------------------------------------------------------------------
Ran 2 tests in 0.279s

FAILED (failures=2)
```
