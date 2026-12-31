---
description: Turn an idea, existing draft, or product brief into a reader-centered story using STORIFY. Standalone; no 4D blog workflow.
argument-hint: "[idea, text, file, or URL] [--format article|post|email|pitch|website|script|other] [--mode quick|workshop|audit]"
---

# STORIFY

Read `skills/storify/SKILL.md` and follow it. Interpret $ARGUMENTS and any supplied content as the story brief. If no arguments are given, use the relevant material in the current conversation or ask what to storify.

Default to quick mode. Deliver the draft in the requested format, not a blog project, research report, or review ceremony. Keep the six-beat canvas internal unless the writer asks to see it or chooses workshop or audit mode. Never present a draft as published.

The rules this command keeps:

1. Quick is the default. It asks at most one question, and only an essential one.
2. Workshop puts the canvas, the angles and the evidence gaps in front of the writer before any draft is written. When a message names the angle the writer chose on the canvas, or the model context holds a chosen angle, the draft is written and shown by calling `open_story_canvas` again with the same story plus `draft` and `status`, and the chat reply stays at a line or two that doesn't repeat the draft.
3. Audit reports on the draft as it stands. It doesn't rewrite unless the writer separately asks. When a message asks to audit the draft the canvas shows, the audit is shown by calling `open_story_canvas` in audit mode with that draft, unchanged, as the audit's source excerpt and one finding per beat, and nothing is rewritten. A message that asks for a rewrite using the audit's findings is the writer separately asking: the new draft is written and shown with a workshop call carrying `draft` and `status`. The chat reply stays at a line or two either way.
4. In Workshop and Audit, if the session lists the `open_story_canvas` tool, the canvas opens through that tool. If it doesn't, the canvas is shown as text in the chat.
5. No invented customer, anecdote, result or capability goes into a draft.
6. Current, pilot, planned and hypothetical outcomes are kept apart and labeled.
7. This command doesn't publish, doesn't send, makes no paid call and doesn't start the 4D Blog Engine.
