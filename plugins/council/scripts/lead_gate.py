#!/usr/bin/env python3
"""DC-005: the lead gate. PreToolUse hook on every tool call (matcher "*").

A session in lead mode may only read, start and message background helpers, and talk to
Dorian. Every other call it makes is denied, and the reason tells it to hand the work to a
helper. Helpers (calls carrying agent_id) are never stopped. Lead mode is the marker file
~/.claude/lead-mode/<session_id>, which this hook writes when that session's lead runs
`true lead-mode on` and deletes on `true lead-mode off`.

Allow = exit 0 with no output. Deny = exit 0 with hookSpecificOutput.permissionDecision
"deny". Input that isn't JSON, or any exception, allows the call (DC-005.3), except while
switching lead mode on, which is denied so it never reports "on" falsely.
GSTACK_LEAD_GATE=off allows every call and refuses to switch lead mode on.
"""
import json
import os
import re
import sys
from pathlib import Path

# DC-005: the one list of what the lead may use. This file is its only home (DC-005.4).
ALLOWED = {
    # reading
    "Read", "Grep", "Glob", "WebSearch", "WebFetch", "ToolSearch", "Skill",
    "ListMcpResourcesTool", "ReadMcpResourceTool", "TaskGet", "TaskList", "McpTaskCheck",
    "ReadNotifications",
    # helpers (Agent only in the background; see decide)
    "Agent", "SendMessage", "TaskStop",
    # talking to Dorian
    "AskUserQuestion", "SendUserMessage", "SendUserFile", "PushNotification",
    "TaskCreate", "TaskUpdate", "mcp__claude-code-remote__send_later",
}
# ponytail: MCP reads are judged by name. A write named like a read passes; add it to a deny
# set here if one turns up.
READ_PREFIXES = ("get_", "list_", "search_", "read_")
WRITE_WORDS = ("create", "update", "delete", "write", "send", "post", "upload", "merge", "push")
SWITCH_ON, SWITCH_OFF = "true lead-mode on", "true lead-mode off"
SAFE_ID = re.compile(r"[A-Za-z0-9-]+")

REASON = """DC-005 lead mode is on for this session: the lead reads, starts and messages helpers, and talks to Dorian. It doesn't make changes itself.

Start a background helper with the Agent tool (run_in_background: true) using the brief in /lead, and wait for its report. To leave lead mode, run: true lead-mode off"""


def marker(session):
    return Path.home() / ".claude" / "lead-mode" / session


def mcp_read(tool):
    if not tool.startswith("mcp__"):
        return False
    last = tool.rsplit("__", 1)[-1]
    return (last.startswith(READ_PREFIXES) or last.endswith("_read")) and not any(w in last for w in WRITE_WORDS)


def switch_on(session):
    """Always a deny; the reason is the only confirmation (DC-005.2)."""
    if os.environ.get("GSTACK_LEAD_GATE") == "off":
        return "lead mode not on: GSTACK_LEAD_GATE=off"
    if not session:
        return "lead mode not on: the hook input has no usable session_id"
    try:
        m = marker(session)
        m.parent.mkdir(parents=True, exist_ok=True)
        m.touch()
    except Exception as e:
        return f"lead mode not on: {type(e).__name__}: {e}"
    return f"lead mode on: {m}. Read plugins/council/commands/lead.md for the brief and report rules."


def decide(hook):
    """Returns None to allow, or the deny reason."""
    tool = hook.get("tool_name") or ""
    ti = hook.get("tool_input") or {}
    if hook.get("agent_id"):
        return None  # a helper; its switch commands change nothing
    sid = hook.get("session_id")
    session = sid if isinstance(sid, str) and SAFE_ID.fullmatch(sid) else None
    cmd = ti.get("command", "").strip() if tool == "Bash" and isinstance(ti.get("command"), str) else None
    if cmd == SWITCH_ON:
        return switch_on(session)
    if cmd == SWITCH_OFF:
        if session:
            marker(session).unlink(missing_ok=True)
        return None
    if os.environ.get("GSTACK_LEAD_GATE") == "off" or not session or not marker(session).exists():
        return None
    if tool == "Agent" and ti.get("run_in_background") is not True:
        return REASON + "\n\nA foreground helper would hold the lead away from Dorian: set run_in_background: true."
    if tool in ALLOWED or mcp_read(tool):
        return None
    return REASON


def main():
    hook = None
    try:
        hook = json.loads(sys.stdin.read())
        if not isinstance(hook, dict):
            raise ValueError("hook input is not a JSON object")
        reason = decide(hook)
    except Exception as e:
        ti = hook.get("tool_input") if isinstance(hook, dict) else None
        cmd = ti.get("command") if isinstance(ti, dict) else None
        if isinstance(cmd, str) and cmd.strip() == SWITCH_ON:  # DC-005.3: switching on fails closed
            reason = f"lead mode not on: {type(e).__name__}: {e}"
        else:  # fail open, loudly
            print(f"lead_gate: allowing the call, the gate failed: {type(e).__name__}: {e}", file=sys.stderr)
            return 0
    if reason:
        print(json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse",
                                                 "permissionDecision": "deny",
                                                 "permissionDecisionReason": reason}}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
