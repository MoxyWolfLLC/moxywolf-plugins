---
description: Run one design item with a local CAO crew on this Mac, a supervisor and up to five Claude Code workers (DC-007)
allowed-tools: Bash, Read, mcp__remote-devices__Desktop_Commander__start_process, mcp__remote-devices__Desktop_Commander__read_process_output
argument-hint: <item-id> <repo path> [workers 1-5]
---

DC-007. A helper started by a lead (DC-005) can hand one build item to a crew instead of working alone. Everything below runs in the Mac's own shell (Desktop Commander `start_process`), never `device_bash` and never a cloud shell. With no Mac shell, say "No Mac shell here, so no crew: I'll build this item alone." and stop.

1. **Workers.** Take the count from `$ARGUMENTS`; default 2. More than 5: refuse in one line ("a crew is at most five workers (DC-007)") and stop.
2. **Setup.** Run `bash <council>/scripts/crew_setup.sh`. Exit 2 means this isn't a Mac; anything else non-zero, report its line and stop.
3. **Worktrees.** For worker `n` from 1 to the count, `git -C <repo> worktree add -b crew/<item-id>-<n> ~/gstack-scratch/crew-<item-id>/w<n> origin/main` (a goal run uses its goal branch). Never a worktree on the shared drive.
4. **Server.** If `curl -s http://localhost:9889/health` doesn't answer `"status":"ok"`, start `cao-server` with `nohup` and note that you started it.
5. **Crew.** `cao launch --agents mw-supervisor --headless --auto-approve --session-name crew-<item-id> --working-directory ~/gstack-scratch/crew-<item-id> "<brief>"`. The brief names the item, its acceptance criteria verbatim, and the worktree paths from step 3, one per worker. Poll with `cao info` or `cao fleet`; don't narrate.
6. **Teardown.** When the supervisor reports, `cao shutdown --session crew-<item-id>`, which ends the supervisor and the workers it assigned, since they run in its session. Never `cao shutdown --all`: other crews or sessions on this server keep running. Then stop `cao-server` only if step 4 started it. `tmux ls` must list no `cao-crew-<item-id>` session (CAO prefixes session names with `cao-`).
7. **Hand back.** Merge the workers' branches into the item's `build/<item-id>-<slug>` branch, then continue `/gstack-build` from Step 4 (push as `moxywolf-agent`, pull request, review). Workers never push. Report in DC-005's shape, carrying every `Reserved:` line up unchanged.

Remove the worktrees (`git worktree remove`) once the item's pull request is merged.
