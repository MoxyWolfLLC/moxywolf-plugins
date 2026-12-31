# Design evidence: STO-001

Captured at commit b6f2048a65f29413f4d65ec50eeb88c30724dc38, 2026-12-31.

| Screen | State | 390 | 1440 |
|---|---|---|---|
| Story canvas | empty | empty-390.png | empty-1440.png |
| Story canvas | building | building-390.png | building-1440.png |
| Story canvas | canvas | canvas-390.png | canvas-1440.png |
| Story canvas | draft | draft-390.png | draft-1440.png |
| Story canvas | hold | hold-390.png | hold-1440.png |
| Story canvas | audit | audit-390.png | audit-1440.png |
| Story canvas | error | error-390.png | error-1440.png |
| Story canvas | choice sent | choice-sent-390.png | choice-sent-1440.png |
| Story canvas | choice fallback | choice-fallback-390.png | choice-fallback-1440.png |
| Story canvas | audit asked | audit-asked-390.png | audit-asked-1440.png |
| Story canvas | rewrite asked | rewrite-asked-390.png | rewrite-asked-1440.png |

The screen is `plugins/storify/app/canvas.html`, in headless Chromium driven by Playwright. The commit above is the page's last change, which took the audit control off a hold that shows no draft; the change before it gave the canvas one control each way between Workshop and Audit (criteria 8 and 9 as amended on 2026-12-31). The capture ran with the working tree clean one commit later, at 40b1b2ed, which changed no interface file. Each screenshot is the full page at a viewport 390 or 1440 pixels wide. All twenty-two were captured in the same run. The draft and hold screenshots now show `Audit this draft` under the draft, and the audit screenshot shows `Rewrite with these findings`.

The seven states of criterion 11 are captured with no host, the page opened from its file:

- empty is the page as opened.
- building is the page after a `ui/notifications/tool-input` message alone.
- canvas, draft, hold and audit are the page after a `ui/notifications/tool-result` message carrying what `open_story_canvas` in `plugins/storify/app/canvas.mjs` returned for that state.
- error is the page after a `ui/notifications/tool-result` message carrying the tool's own refusal of a call whose `mode` is outside its two values.

The two choice states and the two asked states are extra to those seven and can't be reached with no host, because the page sends nothing when no host frames it. For them the page sits in a frame of a stand-in host page that the capture script writes. The stand-in answers the page's requests and is not a Claude client.

- choice sent is the canvas state after a real click on the second angle's button, with the stand-in answering `ui/update-model-context` and `ui/message` with an empty result.
- choice fallback is the same click with the stand-in answering `ui/message` with a result whose `isError` is true.
- audit asked is the draft state after a real click on `Audit this draft`, with the stand-in answering both requests with an empty result.
- rewrite asked is the audit state after a real click on `Rewrite with these findings`, with the stand-in answering both requests with an empty result.

In all four, the script saw the page send `ui/update-model-context` and then one `ui/message`, in that order, before it took the screenshot. The error answer and the ten-second wait lead to the same fallback card, and the two controls' fallbacks use the same path as the angle's; these are covered by `plugins/storify/tests/test_canvas_app.py`, not by a screenshot.

Each message was posted to the page's window by the builder's capture script, which is not in the repository. The story shown is made up for the capture and describes no real organization.
