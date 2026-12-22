# archify

[Archify](https://github.com/tt-a1i/archify) by tt-a1i, Apache-2.0, packaged as a plugin so a marketplace update installs it (XE-071).

It turns a plan or a codebase into explorable standalone HTML diagrams (`archify`), and a branch or pull request into a visual walkthrough (`archify-pr`). In a session the skills are named `archify:archify` and `archify:archify-pr`. `/analyze-repo` uses the first for its optional architecture diagram (XE-069), and `/gstack-review` and `/gstack-peer-review` use the second for the Release Owner's walkthrough (XE-070).

## What is in here

`skills/archify` and `skills/archify-pr` are an exact copy of upstream version 3.4.0 at commit `50e924bcff4a9c89feb831b3ba94539e9cd84f72`. `skills/MANIFEST.json` names the source, the commit and the sha256 of every file. Upstream's LICENSE, LICENSE-MIT, NOTICE and THIRD_PARTY_NOTICES.md ship unchanged inside `skills/archify`. Nothing is edited, trimmed or rewritten here; `plugins/gstack-execution/scripts/vendor_sync.py check` fails on any hand edit.

Archify's CLI needs Node 18 or later and has no package dependencies. Its image and video exports need a browser; those are not checked on team machines.

## Refreshing

The copy changes only through a sync from upstream, in a reviewed pull request:

1. Clone tt-a1i/archify and check out the commit you want.
2. Set `commit` in `skills/MANIFEST.json` to that commit.
3. Run `python3 plugins/gstack-execution/scripts/vendor_sync.py sync archify --from <checkout>`, then `vendor_sync.py check`.
4. Bump this plugin's version in `plugin.json`, its marketplace entry and the history below.

## Version history

- **0.2.0**: Archify 3.4.0 at `50e924bcff4a9c89feb831b3ba94539e9cd84f72` (offline Direct Edit, hand-drawn presets, .pptx/.excalidraw export, layout upgrades). Synced with `vendor_sync.py`, no hand edits.
- **0.1.0**: XE-071. Archify 3.3.5 at `e49d268e89f10970039b2e14975a2da39720fa73`.
