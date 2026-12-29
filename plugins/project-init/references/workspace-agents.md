# Project workspace

Claude and Codex both follow this file: Codex reads it directly, and `CLAUDE.md` imports it. It only points to the rules, so there is one copy of each to keep current.

Before any work here, read these. Paths start at this folder.

1. `00 – Project Hub/cowork-project-instructions.md`: this project's full instructions, including where files go. It applies to Codex and Claude alike.
2. `00 – Project Hub/project-surfaces.json`: the project's workspace, repositories and task labels.
3. `../_shared-memory/INDEX.md`: team-wide rules. They win over anything here.
4. `../../home/AGENTS.md`: voice and behavioral rules.
5. `../../moxywolf-plugins/plugins/project-init/references/questions-go-to-codex.md`: which questions go to Dorian. The rest go to Codex. If you are Codex, settle them yourself within the same limits.

A name like `/session-start` is a Claude command. In Codex, read the files above instead. If you can't read one, say which one and don't guess what it says.
