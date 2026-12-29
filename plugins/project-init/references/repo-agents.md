# [REPO_SUBFOLDER]

[One or two sentences: what this repository is, from its README and the description gathered in section 4.]

Claude and Codex both follow this file: Codex reads it directly, and `CLAUDE.md` imports it. Change rules here, never in `CLAUDE.md`.

## Read first

[One line for each document at the repository's root that governs it, such as DESIGN.md, CONTRACT.md or README.md, and what it decides. Only files that exist.]

## Easy to get wrong

[Rules that apply to this repository only and that its own documents state. Leave the section out if there are none. Never invent one.]

## Check a change

[The build, lint and test commands, from the repository's own scripts. Leave the section out if there are none.]

## Team rules

These live in one place each and aren't repeated here. Paths start at the GitHub shared drive. Without the drive, read the same path on GitHub: the first folder is the repository, under MoxyWolfLLC.

- `Projects/_shared-memory/INDEX.md`: team-wide rules. Read it before you start. It wins over this file.
- `home/AGENTS.md`: voice and behavioral rules.
- `Projects/_shared-memory/feedback_all_coding_via_gstack_build.md`: how every code change is designed, built and reviewed.
- `Projects/_shared-memory/feedback_release_before_merge.md`: what has to pass before a merge, and who merges.
- `moxywolf-plugins/plugins/project-init/references/questions-go-to-codex.md`: which questions go to Dorian. The rest go to Codex. If you are Codex, settle them yourself within the same limits.

A name like `/gstack-build` is a Claude command. In Codex, follow the steps in the file instead. If you can't read one of these files, say which one and don't guess what it says.
