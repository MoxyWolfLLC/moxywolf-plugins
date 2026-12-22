# SM-015 live run, 2026-12-22

One real handoff from `cowork-moxywolf` to `cowork-opencontrols`, sent from a cloud session with `plugins/project-init/scripts/account_handoff.py`. Times are UTC, read from GitHub. Pull requests are in MoxyWolfLLC/Projects, which is private.

Script at the passing run: moxywolf-plugins `256de4fbe5a1125b0d685c10dc891e34c5022893`, SHA-256 `aea6b33342e8b3053843a1b6a900aa28c076f8eedc0dae6abd6785b3bb251deb`.

| Step | Result |
|---|---|
| First try, script at `32f4b39c`, 16:20:36 | Exit 4. The cloud session's proxy refused the branch write over GitHub's API. Nothing was created. Fixed by pushing the branch with `git`. |
| `send` with a project that doesn't exist, script at `32f4b39c` | Exit 2, nothing written |
| `send`, 16:27:13 to 16:27:22 | Exit 0, [pull request 70](https://github.com/MoxyWolfLLC/Projects/pull/70), message `20261222T162715Z--cowork-moxywolf--handoff--sm015-live-run--f0b1ee` |
| The same `send` again | Exit 2, `already sent`, link to 70 |
| The other account merged 70 | 16:29:09, `47b094e11c98b5334019ee4d0256b5e2a58e1dc0` |
| It claimed the task | 16:29:19, `c0612e18ca22cb8d3622cf0f1f6aa0864075f796` |
| It added the file it was asked for | `b7e47f4d163915d047c48189f4dd32aceeff4d87` on `claude/sm015-live-run`, one file added, nothing else changed |
| It handed the work back | 16:30:15, [pull request 71](https://github.com/MoxyWolfLLC/Projects/pull/71), merged 16:31:18 |

Not shown by this run: a session acting on the short sentence with the skill installed, because the skill isn't released yet; a send from a Mac shell; a handoff from OpenControls to MoxyWolf sent with this script; and what happens when nobody claims a handoff.
