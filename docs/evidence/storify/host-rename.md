# The host switch: seo-research-mcp to moxywolf-mcp

This file records the switch STO-002 criterion 6 describes, from Vercel's own answers. The switch happened on 2026-12-31 and held.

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

## The switch (2026-12-31)

Done, and it held. The steps ran between 2026-12-31T20:18:33Z and 2026-12-31T20:18:52Z (about 12:18 PM PT), after Dorian's word. Everything below is what Vercel or the server answered. No rollback was needed.

### Before

- Project name `seo-research-mcp`, root `plugins/seo-research/server`, production branch `main`, Node 26.x.
- The deployment that served: `dpl_78rbX4WXMmX8ZMTHH5iF439sMQ2d`, at `seo-research-g6c8ektz6-moxywolf.vercel.app`, built from commit `681cb498cdfcf067c6230a1b542ef7f3cae30fed`.
- Its aliases: `seo-research-mcp-cyan.vercel.app`, `seo-research-mcp-moxywolf.vercel.app`, `seo-research-mcp-git-main-moxywolf.vercel.app`.
- The project's domain: `seo-research-mcp-cyan.vercel.app`.
- At `seo-research-mcp-cyan.vercel.app`: `initialize` answered 200, server `seo-research` 0.4.0, commit `681cb498cdfcf067c6230a1b542ef7f3cae30fed`. `tools/list` answered 200 with 11 tools: `get_job`, `get_snapshots`, `get_spend`, `log_spend`, `open_dashboard`, `run_site_check`, `run_topic_research`, `save_site`, `save_snapshot`, `save_topic`, `suggest_for_site`.

### The steps

1. 2026-12-31T20:18:33Z, the project renamed and its root moved: 200, name `moxywolf-mcp`, root `mcp-host`.
2. 2026-12-31T20:18:36Z, a production deployment created: 200, `dpl_9KGmsKuLCDsFyGTNowKvTxYcJZ88`, at `moxywolf-n4jqsq7ls-moxywolf.vercel.app`.
3. 2026-12-31T20:18:48Z, the production build: `READY`, from commit `681cb498cdfcf067c6230a1b542ef7f3cae30fed`. Its aliases: `seo-research-mcp-cyan.vercel.app`, `moxywolf-mcp-moxywolf.vercel.app`, `moxywolf-mcp-git-main-moxywolf.vercel.app`.
4. 2026-12-31T20:18:49Z, `seo-research-mcp-cyan.vercel.app` after the switch: server `moxywolf-mcp` 0.1.0, commit `681cb498cdfcf067c6230a1b542ef7f3cae30fed`. `tools/list` gave 12 tools: `get_job`, `get_snapshots`, `get_spend`, `log_spend`, `open_dashboard`, `open_story_canvas`, `run_site_check`, `run_topic_research`, `save_site`, `save_snapshot`, `save_topic`, `suggest_for_site`.
5. 2026-12-31T20:18:50Z, `mcp-host/tests/check_host_deployed.py` against that address, with the 11 names above as the tools listed before: exit 0. Its output, line by line:
   - `PASS tools/list shows open_story_canvas: 12 tools`
   - `PASS tools/list keeps every tool listed before the switch: 11 names`
   - `PASS resources/read ui://seo-research/dashboard: text/html;profile=mcp-app, 46028 characters`
   - `PASS resources/read ui://storify/canvas.html: text/html;profile=mcp-app, 16118 characters`
   - `all deployed host checks passed`
6. 2026-12-31T20:18:51Z, `tools/call open_dashboard` on the host: 200, not an error.
7. 2026-12-31T20:18:52Z, a wrong token: 404.

### After

- Project name `moxywolf-mcp`, root `mcp-host`, production branch `main`, Node 26.x.
- The deployment that serves: `dpl_9KGmsKuLCDsFyGTNowKvTxYcJZ88`, at `moxywolf-n4jqsq7ls-moxywolf.vercel.app`, built from commit `681cb498cdfcf067c6230a1b542ef7f3cae30fed`.
- Its aliases: `seo-research-mcp-cyan.vercel.app`, `moxywolf-mcp-moxywolf.vercel.app`, `moxywolf-mcp-git-main-moxywolf.vercel.app`.
- The project's domain: `seo-research-mcp-cyan.vercel.app`.

### What it shows

- The old address, `seo-research-mcp-cyan.vercel.app`, still answers. It is still the project's domain, and the host now answers there as `moxywolf-mcp` 0.1.0. A connector added with that address needs no change. A connector added with one of the two old aliases below was not checked.
- Every one of the 11 tools listed before the switch is listed after it, and `open_story_canvas` is the twelfth.
- Both deployments were built from the same commit of `main`. Between them the project's name and root changed.
- The deployment's aliases changed with the name: `seo-research-mcp-moxywolf.vercel.app`, `seo-research-mcp-git-main-moxywolf.vercel.app` became `moxywolf-mcp-moxywolf.vercel.app`, `moxywolf-mcp-git-main-moxywolf.vercel.app`. Whether the two old aliases still answer was not checked.

## The Workshop call from a client

Not yet recorded. Criterion 7 asks for one Workshop call from a client that opens the story canvas, recorded here with the client's name. Until it is recorded, the announcement of STORIFY waits. It holds the announcement and not the switch: a canvas that doesn't open is recorded here as a gap and is not a reason to roll back.
