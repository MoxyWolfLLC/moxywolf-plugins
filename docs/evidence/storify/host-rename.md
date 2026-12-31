# The host switch: seo-research-mcp to moxywolf-mcp

This file records the switch STO-002 criterion 6 describes, from Vercel's own answers. The switch has not happened yet.

## Before the switch: the host on a preview (2026-12-31)

- Built with `vercel build` (Vercel CLI 69.8.0) from a checkout of `main` at `a12909eb86f99131cd5ea33d818d7a092dbd3e97`, with the local project settings naming `mcp-host/` as the root. No setting of the Vercel project was changed.
- With the `includeFiles` pattern as merged, `../plugins/{seo-research/server/dashboard.html,storify/app/canvas.html}`, the built function held neither page, in three builds. With `plugins/{seo-research/server/dashboard.html,storify/app/canvas.html}` it held both, in three builds. Vercel reads the pattern from the repository root.
- That second build was deployed as a preview to the project `seo-research-mcp`. Against the preview, with the project's own token:
  - `initialize`: 200, server `moxywolf-mcp` 0.1.0. The commit is empty, because a build made outside Vercel has no Git metadata.
  - `tools/list`: 200, 12 tools: `get_job`, `get_snapshots`, `get_spend`, `log_spend`, `open_dashboard`, `open_story_canvas`, `run_site_check`, `run_topic_research`, `save_site`, `save_snapshot`, `save_topic`, `suggest_for_site`.
  - `resources/read ui://seo-research/dashboard`: 200, `text/html;profile=mcp-app`, 46028 characters.
  - `resources/read ui://storify/canvas.html`: 200, `text/html;profile=mcp-app`, 16118 characters.
  - `tools/call open_story_canvas` with a mode outside its two values: refused, naming `mode`.
  - `tools/call open_dashboard`: 200, not an error.
  - A wrong token: 404.
- Not shown by this preview: Vercel's own build of `main` with the project's root set to `mcp-host/`, which first happens at the switch, and a client opening the story canvas.

## The switch

Not done. It waits for Dorian's word.
