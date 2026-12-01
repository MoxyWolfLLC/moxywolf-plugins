# DC-004 build history, 2026-11-30

Written for review `20261130-082942-e120a45-dsecnrwx`, whose round 2 could not see commit order (criterion 1, unknown `2cbaf5568735`). The commits on `build/DC-004-ask-gate` since `main` (`853eb65`), oldest first, from `git log --reverse --format="%h %s" 853eb65..HEAD`, each with the files it changed (`--name-status`):

```
09eebfa design: DC-004 the ask gate

M	DESIGN.md
A	reviews/spec-review/DC-004.json
4d6722b DC-004: the ask gate

M	.claude-plugin/marketplace.json
M	DESIGN.md
A	docs/evidence/ask-gate-probe-2026-11-30.md
M	plugins/council/.claude-plugin/plugin.json
M	plugins/council/README.md
M	plugins/council/commands/decide.md
A	plugins/council/hooks/hooks.json
A	plugins/council/scripts/ask_gate.py
M	plugins/council/scripts/decider_council.py
A	plugins/council/scripts/test_ask_gate.py
M	plugins/council/scripts/test_decider_council.py
M	plugins/project-init/.claude-plugin/plugin.json
M	plugins/project-init/skills/session-end/SKILL.md
A	reviews/spec-review/DC-004.md
e120a45 DC-004: status line, done on merge of #427

M	DESIGN.md
e41619b DC-004: review dsecnrwx fixes (F1 to F3)

A	docs/evidence/dc-004-team-rule.md
M	plugins/council/.claude-plugin/plugin.json
M	plugins/council/scripts/ask_gate.py
M	plugins/council/scripts/test_ask_gate.py
```

`09eebfa` is the design commit (DESIGN.md and the spec-review record only). `4d6722b`, the first build commit, adds `docs/evidence/ask-gate-probe-2026-11-30.md` together with the code, so the probe is recorded in the first build commit, as criterion 1 asks. Dorian chose a third round to settle this ("One more round", 2026-11-30, card marked `reserved:release`).
