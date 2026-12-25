# SM-015 live runs, 2026-12-22

Real handoffs from `cowork-moxywolf` to `cowork-opencontrols`, sent from a cloud session with `plugins/project-init/scripts/account_handoff.py`. Times are UTC, read from GitHub or the shell's clock. The pull requests and commits are in MoxyWolfLLC/Projects, which is private.

## The run that counts: the script as released

Script SHA-256: `4131325ec6d343a8c00935572414817009eba79afcf6f976352400b92a2d57aa`.

Identity, measured in the sending session just before the send: `gh api user` answered `dorianatmoxywolf`, and `github:` is `dorianatmoxywolf` on both cards, `cowork-moxywolf.md` and `cowork-opencontrols.md`.

| Step | Time | Result |
|---|---|---|
| `send` with a project that doesn't exist | | Exit 2, nothing written |
| `send` | 16:54:34 to 16:54:44 | Exit 0, [pull request 72](https://github.com/MoxyWolfLLC/Projects/pull/72), message `20261222T165435Z--cowork-moxywolf--handoff--sm015-live-run-2--ef57c7` |
| The same `send` again | | Exit 2, `already sent`, with the link to 72 |
| The other account merged 72 | 16:55:59 | [`6ff9ff0c`](https://github.com/MoxyWolfLLC/Projects/commit/6ff9ff0c3fd5094986adda7c175ace340120e23c) |
| It claimed the task | 16:56:09 | [`e5a45529`](https://github.com/MoxyWolfLLC/Projects/commit/e5a45529056552ea9a31936def4da299c147b1ee), message `20261222T165608Z--cowork-opencontrols--claim--sm015-live-run-2--42f039` |
| It changed the file it was asked to change | | [`bffea463`](https://github.com/MoxyWolfLLC/Projects/commit/bffea463886ddc41767ae253bfa708d5062ab984) |
| It handed the work back | 16:56:46 | [pull request 73](https://github.com/MoxyWolfLLC/Projects/pull/73), message `20261222T165641Z--cowork-opencontrols--result--sm015-live-run-2--b2ad27` |
| This side merged 73 | 16:57:49 | [`006f9aa3`](https://github.com/MoxyWolfLLC/Projects/commit/006f9aa3ee1e5353e02ce9a2263050851eed1cc5) |

One part wasn't done as asked. The task named an existing branch, `claude/sm015-live-run`. The receiving prompt always puts file changes on a new branch, so the commit is on `claude/sm015-live-run-2`, cut from the commit the message named. The rule stays, and the skill now tells the sender to ask for a new branch.

## Earlier runs, before the script changed

- 16:20:36, script at `32f4b39c`: exit 4. The cloud session's proxy refused the branch write over GitHub's API, and nothing was created. The script now pushes the branch with `git`.
- 16:27:13, script SHA-256 `aea6b33342e8b3053843a1b6a900aa28c076f8eedc0dae6abd6785b3bb251deb`: a full round trip, [pull request 70](https://github.com/MoxyWolfLLC/Projects/pull/70) out and [pull request 71](https://github.com/MoxyWolfLLC/Projects/pull/71) back at 16:30:15, with the file added in [`b7e47f4d`](https://github.com/MoxyWolfLLC/Projects/commit/b7e47f4d163915d047c48189f4dd32aceeff4d87).

## Not shown

A session acting on the short sentence with the skill installed, because the skill isn't released yet; a send from a Mac shell; a handoff from OpenControls to MoxyWolf sent with this script; and what happens when nobody claims a handoff.
