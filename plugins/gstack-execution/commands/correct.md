---
description: Propose rows for docs/corrections.md, the table of standing rules and the checks that enforce them (XE-051)
allowed-tools: Read, Grep, Glob, AskUserQuestion, Edit
argument-hint: [rule or topic to focus on]
---

XE-051. A correction Dorian has to give twice belongs in something that runs (a hook, a test, a script's refusal), not in another line of prose. This command keeps the table honest; it never builds a check. A build does, through `/gstack-build`.

1. Read `GitHub/Projects/_shared-memory/INDEX.md`. Its rule lines have the shape `- [<title>](<file>.md) <summary>`. Read the `feedback_*.md` files those lines link, as markdown text. Read nothing else.
2. Read `docs/corrections.md` in the moxywolf-plugins repo.
3. Print proposals, one per line, and nothing that isn't a proposal:
   - `add | <rule> | <source> | <prose home>` for a rule in the index with no row. One row per index entry; a rule already in the table under another source isn't added again. An entry whose file states several rules is one row ending `(bundle)`. Write an em dash in a quote as `U+2014`, never the character.
   - `status | <rule> | <old> -> <new> | <check path and scope>` when a row's status is wrong. Give the check part only when `<new>` is `enforced`, and only for a check that the index or a feedback file names as enforcing that rule, with the scope it states. Don't propose `enforced` from your own belief about a check you haven't been given.
   With `$ARGUMENTS`, propose only for rules that match it.
4. Ask once whether to apply them (AskUserQuestion). On a yes, append the new rows and change only the named rows' `status` and `check` cells. Edit no other file.
