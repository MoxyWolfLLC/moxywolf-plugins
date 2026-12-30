# Design evidence: STO-001

Captured at commit 243f586a74cdd1cceb0384de4c97b87a711e72f2, 2026-12-29.

| Screen | State | 390 | 1440 |
|---|---|---|---|
| Story canvas | empty | empty-390.png | empty-1440.png |
| Story canvas | building | building-390.png | building-1440.png |
| Story canvas | canvas | canvas-390.png | canvas-1440.png |
| Story canvas | draft | draft-390.png | draft-1440.png |
| Story canvas | hold | hold-390.png | hold-1440.png |
| Story canvas | audit | audit-390.png | audit-1440.png |
| Story canvas | error | error-390.png | error-1440.png |

The screen is `plugins/storify/app/canvas.html`, opened from its file with no host, in headless Chromium driven by Playwright, with the working tree clean at the commit above. Each screenshot is the full page at a viewport 390 or 1440 pixels wide.

- empty is the page as opened.
- building is the page after a `ui/notifications/tool-input` message alone.
- canvas, draft, hold and audit are the page after a `ui/notifications/tool-result` message carrying what `open_story_canvas` in `plugins/storify/app/canvas.mjs` returned for that state.
- error is the page after a `ui/notifications/tool-result` message carrying the tool's own refusal of a call whose `mode` is outside its two values.

Each message was posted to the page's window by the builder's capture script, which is not in the repository. The story shown is made up for the capture and describes no real organization.
