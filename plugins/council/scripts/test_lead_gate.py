#!/usr/bin/env python3
"""DC-005.8: lead_gate.py run as the hook runs it, a subprocess reading hook JSON on stdin."""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

GATE = Path(__file__).with_name("lead_gate.py")
LEAD = "319dbf51-67a6-5287-aa76-a1f5430b652a"
OTHER = "7a1c0e22-0000-4000-8000-000000000001"


def call(tool, tool_input=None, session=LEAD, agent_id=None):
    h = {"session_id": session, "hook_event_name": "PreToolUse", "tool_name": tool,
         "tool_input": tool_input or {}}
    if agent_id:
        h["agent_id"], h["agent_type"] = agent_id, "general-purpose"
    return h


def bash(cmd, **kw):
    return call("Bash", {"command": cmd}, **kw)


class LeadGate(unittest.TestCase):
    def setUp(self):
        self.home = tempfile.TemporaryDirectory()
        self.addCleanup(self.home.cleanup)

    def marker(self, session=LEAD):
        return Path(self.home.name, ".claude", "lead-mode", session)

    def run_gate(self, hook, raw=None, **env):
        e = {k: v for k, v in os.environ.items() if k != "GSTACK_LEAD_GATE"}
        e.update(env, HOME=self.home.name)
        stdin = raw if raw is not None else json.dumps(hook)
        return subprocess.run([sys.executable, str(GATE)], input=stdin, capture_output=True,
                              text=True, env=e, timeout=30)

    def assertAllowed(self, r):
        self.assertEqual((r.returncode, r.stdout), (0, ""), r.stderr)

    def assertDenied(self, r):
        self.assertEqual(r.returncode, 0, r.stderr)
        out = json.loads(r.stdout)["hookSpecificOutput"]
        self.assertEqual((out["hookEventName"], out["permissionDecision"]), ("PreToolUse", "deny"))
        return out["permissionDecisionReason"]

    def lead_on(self):
        reason = self.assertDenied(self.run_gate(bash("true lead-mode on")))
        self.assertTrue(reason.startswith("lead mode on:"), reason)

    def test_no_marker_allows_bash(self):
        self.assertAllowed(self.run_gate(bash("ls")))

    def test_switch_on_writes_this_sessions_marker_only(self):
        self.lead_on()
        self.assertTrue(self.marker().is_file())
        self.assertFalse(self.marker(OTHER).exists())
        self.assertAllowed(self.run_gate(bash("ls", session=OTHER)))

    def test_marked_session_build_calls_are_denied(self):
        self.lead_on()
        for hook in (bash("ls"), call("Edit", {"file_path": "/x"}), call("mcp__Github__push_files")):
            with self.subTest(hook["tool_name"]):
                reason = self.assertDenied(self.run_gate(hook))
                self.assertIn("Agent tool", reason)
                self.assertIn("true lead-mode off", reason)

    def test_marked_session_allowed_tools(self):
        self.lead_on()
        for hook in (call("Read", {"file_path": "/x"}),
                     call("Agent", {"prompt": "p", "run_in_background": True}),
                     call("AskUserQuestion", {"questions": []}),
                     call("mcp__Github__get_file_contents"),
                     call("mcp__Github__pull_request_read")):
            with self.subTest(hook["tool_name"]):
                self.assertAllowed(self.run_gate(hook))

    def test_foreground_agent_and_write_shaped_mcp_reads_are_denied(self):
        self.lead_on()
        for hook in (call("Agent", {"prompt": "p"}), call("mcp__Vercel__get_or_create_drive")):
            with self.subTest(hook["tool_name"]):
                self.assertDenied(self.run_gate(hook))

    def test_helper_call_allowed_in_marked_session(self):
        self.lead_on()
        self.assertAllowed(self.run_gate(bash("ls", agent_id="ad79409e3aae2d17a")))

    def test_helper_switch_on_leaves_no_marker(self):
        self.assertAllowed(self.run_gate(bash("true lead-mode on", agent_id="ad79409e3aae2d17a")))
        self.assertFalse(self.marker().exists())

    def test_switch_on_with_gate_off_is_refused_with_reason(self):
        reason = self.assertDenied(self.run_gate(bash("true lead-mode on"), GSTACK_LEAD_GATE="off"))
        self.assertTrue(reason.startswith("lead mode not on:"), reason)
        self.assertFalse(self.marker().exists())

    def test_gate_off_allows_marked_session(self):
        self.lead_on()
        self.assertAllowed(self.run_gate(bash("ls"), GSTACK_LEAD_GATE="off"))

    def test_switch_off_removes_marker(self):
        self.lead_on()
        self.assertAllowed(self.run_gate(bash("true lead-mode off")))
        self.assertFalse(self.marker().exists())
        self.assertAllowed(self.run_gate(bash("ls")))

    def test_session_id_with_a_slash_is_allowed(self):
        self.assertAllowed(self.run_gate(bash("ls", session="../evil")))

    def test_session_id_with_a_trailing_newline_is_not_a_session(self):
        # review 7v_4ja1x F1: `$` matched before a final newline
        reason = self.assertDenied(self.run_gate(bash("true lead-mode on", session=LEAD + "\n")))
        self.assertTrue(reason.startswith("lead mode not on:"), reason)
        self.assertFalse(Path(self.home.name, ".claude", "lead-mode").exists())

    def test_malformed_stdin_allows_and_writes_stderr(self):
        r = self.run_gate(None, raw="not json")
        self.assertAllowed(r)
        self.assertIn("lead_gate", r.stderr)


if __name__ == "__main__":
    unittest.main()
