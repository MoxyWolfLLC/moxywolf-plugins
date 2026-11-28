# obsidian-skills

Six of Steph Ango's official Obsidian agent skills, vendored into the MoxyWolf marketplace.

## What ships

| Skill | What it does |
|---|---|
| `obsidian-markdown` | Renders wiki-links `[[foo]]`, callouts `> [!note]`, transclusion `![[foo#section]]`, footnotes, and frontmatter correctly. |
| `obsidian-bases` | Writes valid `.base` Bases queries (Obsidian's new query language that replaced Dataview for most use cases). |
| `json-canvas` | Reads and writes JSON Canvas (`.canvas`) files — the open spec for Obsidian's visual boards. |
| `obsidian-cli` | Drives a running Obsidian from the shell with the `obsidian` command that ships with the Obsidian installer (not the unrelated npm `obsidian-cli` package). |
| `defuddle` | Cleans web pages into readable Markdown for vault clipping (replaces Readability). |
| `knap` | Renders Markdown notes from Knap templates and JSON, CSV or Defuddle output, one note or a batch (needs Node.js 20+ and the `knap` CLI). |

## Why vendor instead of installing per-Mac

One marketplace version bump pushes all six skills to every team Mac at once. No drift between machines.

## Upstream

[obsidianmd/obsidian-skills](https://github.com/obsidianmd/obsidian-skills) (formerly kepano/obsidian-skills) — Apache-2.0. Skills live upstream under `plugins/obsidian/skills/`. Last synced from upstream commit `9c9560a` (Nov 2026). Re-sync by pulling that repo and overwriting `skills/` here, with two exceptions:

- `knap` carries one MoxyWolf line after its intro (the vault lives on Google Drive; render locally, check, then write through Drive). Keep it on re-sync.
- `obsidian-headless` is left out on purpose: it drives Obsidian Sync, and the MoxyWolf Vault syncs through Google Drive instead.

## Pairs with

- `vault-skills` — six `vault-*` workflow skills (capture, save, journal, synthesize, MOC, health).
- `vault-code-learn` — extracts code patterns from your repos into `_Shared Knowledge/Code Patterns/`.
- `obsidian-update` — end-of-session knowledge extraction.
