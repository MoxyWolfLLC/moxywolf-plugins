#!/usr/bin/env python3
"""XE-051: refuse an em dash (U+2014) in prose an agent writes into a project workspace.

PreToolUse hook for Write and Edit. Reads the hook JSON on stdin. Allow = exit 0 with no
output. Deny = exit 0 with hookSpecificOutput.permissionDecision "deny". Only the new text is
checked (Write content, Edit new_string), so a document that already holds em dashes can still
be edited. GSTACK_EMDASH_GATE=off allows everything. Input that isn't JSON, or any exception,
allows the call and writes the error to stderr: a broken gate must not stop a session.

ponytail: one character and one path test; the rest of prose_lint's typography stays in 4d-blog-engine.
"""
import json
import os
import sys

EM_DASH = "—"
REASON = (
    "XE-051: Dorian's voice rule is no em dashes. This file is a project-workspace document, "
    "so use a spaced en dash ( – ) sparingly, or a period, and write it again. "
    "GSTACK_EMDASH_GATE=off switches the gate off."
)


def decide(hook):
    if os.environ.get("GSTACK_EMDASH_GATE") == "off":
        return None
    inp = hook.get("tool_input") or {}
    path = inp.get("file_path") or ""
    if "/GitHub/Projects/" not in path or not path.endswith(".md"):
        return None
    tool = hook.get("tool_name")
    text = inp.get("content") if tool == "Write" else inp.get("new_string") if tool == "Edit" else None
    if text and EM_DASH in text:
        return REASON
    return None


def main():
    try:
        reason = decide(json.loads(sys.stdin.read()))
    except Exception as e:  # fail open, loudly
        print(f"emdash_gate: {e!r}", file=sys.stderr)
        return 0
    if reason:
        print(json.dumps({"hookSpecificOutput": {
            "hookEventName": "PreToolUse",
            "permissionDecision": "deny",
            "permissionDecisionReason": reason,
        }}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
