---
description: Propose rows for docs/corrections.md, the table of standing rules and the checks that enforce them (XE-051)
allowed-tools: Read, Grep, Glob, AskUserQuestion, Edit
argument-hint: [rule or topic to focus on]
---

XE-051. A correction Dorian has to give twice belongs in something that runs (a hook, a test, a script's refusal), not in another line of prose. This command keeps the table honest; it never builds a check. A build does, through `/gstack-build`.

1. Read `GitHub/Projects/_shared-memory/INDEX.md`. Its rule lines have the shape `- [<title>](<file>.md) <summary>`. Read the `feedback_*.md` files those lines link, as markdown text. Read nothing else.
2. Read `docs/corrections.md` in the moxywolf-plugins repo.
   Also read `corrections-inbox.jsonl`, under `$GSTACK_HISTORY_DIR`, else `$CLAUDE_PLUGIN_DATA`, else `~/.gstack` (XE-056). The `UserPromptSubmit` hook writes one line there each time Dorian's words read as a correction. A correction the inbox shows twice, or one that repeats an index rule, is evidence for a row; one seen once is not.
3. Print proposals, one per line, and nothing that isn't a proposal:
   - `add | <rule> | <source> | <prose home>` for a rule in the index with no row. Add a fifth field, the strongest check that could hold the rule, tried in pstack's order: the code's structure, a type, a lint whose message names the fix, a test, prose last; prove the check would fail on the past mistake before proposing `enforced` (XE-056). One row per index entry; a rule already in the table under another source isn't added again. Write an em dash in a quote as `U+2014`, never the character.
   - `status | <rule> | <old> -> <new> | <check path and scope>` when a row's status is wrong. Give the check part only when `<new>` is `enforced`, and only for a check that the index or a feedback file names as enforcing that rule, with the scope it states. Don't propose `enforced` from your own belief about a check you haven't been given.
   With `$ARGUMENTS`, propose only for rules that match it.
4. Ask once whether to apply them. The question isn't one of Dorian's reserved categories, so the ask gate sends it to the decider council; act on its answer and note the ledger line id. On a yes, append the new rows and change only the named rows' `status` and `check` cells. Edit no other file.
5. Release the edit (XE-052). From `origin/main`, make branch `correct/<slug>` in a scratch worktree, commit only `docs/corrections.md`, push as `moxywolf-agent`, verify `ls-remote`, and open the pull request. Write a packet with `items` empty and an `exclusions` line naming this `/correct` run and the decision that approved it (the council's ledger line id, or Dorian's words), and run `peer_review.py open --accept-narrow-packet`, then `release`. If release reports a lane other than `light`, stop: the edit touched more than the table. Otherwise its first line is `coverage: not_applicable`; merge at the reviewed head through the pull request, run `record-release`, and pull the local clone back.
