---
description: Propose rows for docs/corrections.md, the table of standing rules and the checks that enforce them (XE-051); promote a session's new corrections and name a build when one repeats (XE-060)
allowed-tools: Read, Grep, Glob, AskUserQuestion, Edit, Bash
argument-hint: [rule or topic to focus on, or the session's corrections]
---

XE-051. A correction Dorian has to give twice belongs in something that runs (a hook, a test, a script's refusal), not in another line of prose. This command keeps the table honest; it never builds a check. A build does, through `/gstack-build`. XE-060: proposing and applying are code (`plugins/gstack-execution/scripts/corrections.py`); the judgment of which rule a correction names stays here, in the items file you write.

1. Read `<GitHub>/Projects/_shared-memory/INDEX.md`, where `<GitHub>` is the GitHub shared drive root. Its rule lines have the shape `- [<title>](<file>.md) <summary>`. Read the `feedback_*.md` files those lines link, as markdown text. Read nothing else.
2. Read `docs/corrections.md` in the moxywolf-plugins repo.
   Also read every `corrections-inbox.jsonl` that exists, not only the first: `$GSTACK_HISTORY_DIR/corrections-inbox.jsonl`, `$CLAUDE_PLUGIN_DATA/corrections-inbox.jsonl` and `~/.gstack/corrections-inbox.jsonl` (XE-056). The `UserPromptSubmit` hook writes one line there each time Dorian's words read as a correction, or carry the marker `[correction]`, or start with `/correct`; a cloud session's inbox is the container's own, so read it from the shell you are in. A correction the inbox shows twice, or one that repeats an index rule, is evidence for a row; one seen once is a promotion (step 3).
3. Write the items file, a JSON list of `{"rule": <title in your words>, "quote": <Dorian's words, verbatim>, "at": <YYYY-MM-DD, the date he said it>}`, one object per distinct quote, from `$ARGUMENTS`, the session's own prompts and the inbox lines. Then run, from the moxywolf-plugins checkout:
   ```bash
   python3 plugins/gstack-execution/scripts/corrections.py propose --index "<GitHub>/Projects/_shared-memory/INDEX.md" --table docs/corrections.md --items <items file>
   ```
   and print its output as the proposals, one per line and nothing that isn't a proposal. It prints:
   - `add | <rule> | <source> | <prose home>` for a rule in the index with no row.
   - `promote | <rule> | <slug> | <quote> (<date>)` for a correction in neither the table nor the index: a new feedback file, an index line and a `prose-only` row.
   - `build | <rule> | <status> | <prose home> | <quote> (<date>)` for a correction that repeats a rule already in the table, an `enforced` one included (its check's scope missed this one).
   Add by hand, to the same proposals file, any `status | <rule> | <old> -> <new> | <check path and scope>` line for a row whose status is wrong. Give the check part only when `<new>` is `enforced`, and only for a check that the index or a feedback file names as enforcing that rule, with the scope it states. Don't propose `enforced` from your own belief about a check you haven't been given. Write an em dash as `U+2014`, never the character. With a rule or topic in `$ARGUMENTS`, propose only for rules that match it.
4. Ask once whether to apply them. The question isn't one of Dorian's reserved categories, so the ask gate sends it to the decider council; act on its answer and note the ledger line id. On a yes:
   ```bash
   python3 plugins/gstack-execution/scripts/corrections.py apply --table docs/corrections.md --shared "<GitHub>/Projects/_shared-memory" --proposals <proposals file>
   ```
   It checks every proposal first and writes nothing on a refusal; on success it prints each path it wrote. Then apply each `status` line by hand: change only that row's `status` and `check` cells. Edit no other file.
5. Release the edit (XE-052). When `apply` wrote under `_shared-memory`: in the `<GitHub>/Projects` clone, make branch `correct/<slug>` from its `origin/main` (`<slug>` is the first proposal's slug, else today's date), commit the paths `apply` printed there, push with `python3 plugins/gstack-execution/scripts/agent_token.py exec --repo MoxyWolfLLC/Projects -- git push -u origin correct/<slug>`, open the pull request with `agent_token.py api POST repos/MoxyWolfLLC/Projects/pulls --repo MoxyWolfLLC/Projects --data -` (title, head, base and body as JSON on stdin; the response's `number` is `<n>`), and merge it with `agent_token.py api PUT repos/MoxyWolfLLC/Projects/pulls/<n>/merge --repo MoxyWolfLLC/Projects --data -` (a merge commit, the call's default). Pull the clone back.
   Then the table: from `origin/main`, make branch `correct/<slug>` in a scratch worktree of moxywolf-plugins, commit only `docs/corrections.md`, push as `moxywolf-agent`, verify `ls-remote`, and open the pull request. Write a packet with `items` empty and an `exclusions` line naming this `/correct` run and the decision that approved it (the council's ledger line id, or Dorian's words), and run `peer_review.py open --accept-narrow-packet`, then `release`. If release reports a lane other than `light`, stop: the edit touched more than the table. Otherwise its first line is `coverage: not_applicable`; merge at the reviewed head through the pull request, run `record-release`, and pull the local clone back.
6. When a `build` proposal was applied, end with one line per applied build, after the release steps: `build: <rule>; next: /gstack-build <rule>`, the rule verbatim. This command builds nothing; `/gstack-build` does, with the row's feedback file as its brief.
