---
name: account-handoff
description: Hands the current work to Dorian's other Cowork account. Use when he says "hand this to opencontrols", "hand this to moxywolf", "send this to my other account", "give this to the other account", or runs /session-end with --handoff-to set to one of those accounts. It works out the project, task, commits and message from the session, then opens the pull request that wakes the other account. Not for a baton-pass to a teammate (Dorian, Michael, Dorian C, Steven), which /session-end does.
---

# Hand this to the other account

The person's sentence is the whole request. Work out everything else from the session, send it once, and give them the link. Don't hand them steps, a form or a draft to approve.

1. **Which work.** Hand over what they pointed at. With nothing named, it's the task in hand; from `/session-end`, it's the first open-work item in the handoff just written. If two unrelated tasks are open and nothing says which, ask that one question. If they named no account, it's the one this session isn't in; ask if you can't tell which that is, or if there are more than two.
2. **Push it first.** The other account sees only what's on GitHub. Commit and push unfinished work to its feature branch by the project's usual rules. Never push to `main` for this. If something can't be pushed, say so in *Access* instead of leaving it out.
3. **Write the message** to a scratch file, with these five sections, none empty: `## Goal`, `## Done so far`, `## Next step`, `## Access`, `## Watch out for`. The reader has none of this conversation. Write it yourself; never paste from a session file or captured record. Say what done looks like, name the first action, give full repository paths, and list in *Access* any connector, folder or computer the work needs. The other account puts file changes on a new branch, never on one that exists, so ask for a new branch cut from a commit in `refs`. Put decisions Dorian already made in his own words. No secrets, tokens or customer data. Approvals don't travel: say what still needs his word.
4. **Send it** from a shell whose `gh` is signed in as Dorian:

   ```bash
   python3 <project-init>/scripts/account_handoff.py send --to opencontrols --project "<top-level folder in GitHub/Projects>" \
     --task <short-slug> --body <file> --ref <owner/repo>:<branch>:<full commit SHA>
   ```

   Repeat `--ref` for each repository. The script finds the sender, checks everything before it writes, and never merges. A cloud session needs push access to `MoxyWolfLLC/Projects` first (`add_repo`). If `gh` there is signed in as someone else, use the Mac through Desktop Commander.
5. **Exit 2** means nothing was sent. Fix what it names and send again; an `already sent` refusal means just that, so give that link. **Exit 4** means GitHub failed part-way: report what it says was created. If that's a pull request, the handoff was sent. If it's only a branch, or nothing, send again. If it's unknown, look before you resend.
6. **Report** the pull request link in one line, and that the other account starts by itself if its handoff task is on. Then stop working on what was handed over, so two sessions don't both do it.
