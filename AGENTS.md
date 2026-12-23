# moxywolf-plugins

MoxyWolf's plugin marketplace for Claude Code and Cowork. This repository is public: no secrets, customer names or private project details in files, commits or pull requests.

Claude and Codex both follow this file: Codex reads it directly, and `CLAUDE.md` imports it. Change rules here, never in `CLAUDE.md`.

## Read first

- `CHARTER.md`: how MoxyWolf builds software.
- `DESIGN.md`: "Constraints and settled decisions", and the item you're building. It's long, so search it by item ID. No code change without an item that covers it.
- `docs/corrections.md`: corrections already made. Don't repeat one.

## Easy to get wrong

- Change a plugin and its version moves in the same pull request: its `plugin.json`, its entry in `.claude-plugin/marketplace.json` and the marketplace's own version. The `tests` check refuses it otherwise.
- Edit `marketplace.json` as text. Never load it and write it back out.
- `.github/CODEOWNERS` is generated and names the paths that need Dorian's own approval. Never bypass the `main-gate` rules.
- Run gstack scripts from an up-to-date copy of `main`, not from a feature branch.
- A fact or rule has one home. Before changing one, search for its other copies.

## Check a change

Run `python3 plugins/gstack-execution/scripts/run_all_tests.py --jobs 4`. Before the first run, run `npm ci` in `plugins/gstack-execution`.

## Team rules

These live in one place each and aren't repeated here. Paths start at the GitHub shared drive. Without the drive, read the same path on GitHub: the first folder is the repository, under MoxyWolfLLC.

- `Projects/_shared-memory/INDEX.md`: team-wide rules. Read it before you start. It wins over this file.
- `home/AGENTS.md`: voice and behavioral rules.
- `Projects/_shared-memory/feedback_all_coding_via_gstack_build.md`: how every code change is designed, built and reviewed.
- `Projects/_shared-memory/feedback_release_before_merge.md`: what has to pass before a merge, and who merges.
- `moxywolf-plugins/plugins/project-init/references/questions-go-to-codex.md`: which questions go to Dorian. The rest go to Codex. If you are Codex, settle them yourself within the same limits.

A name like `/gstack-build` is a Claude command. In Codex, follow the steps in the file instead. If you can't read one of these files, say which one and don't guess what it says.
