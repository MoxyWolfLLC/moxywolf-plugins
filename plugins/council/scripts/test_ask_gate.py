#!/usr/bin/env python3
"""DC-004.7: ask_gate.py run as the hook runs it, a subprocess reading hook JSON on stdin."""
import json
import os
import subprocess
import sys
import unittest
from pathlib import Path

GATE = Path(__file__).with_name("ask_gate.py")
sys.path.insert(0, str(GATE.parent))
from ask_gate import RESERVED  # noqa: E402


def card(source=None, metadata=True):
    ti = {"questions": [{"question": "Which file layout?", "header": "Layout", "multiSelect": False,
                         "options": [{"label": "flat"}, {"label": "nested"}]}]}
    if metadata is not True:
        if metadata is not None:
            ti["metadata"] = metadata
    else:
        ti["metadata"] = {} if source is None else {"source": source}
    return {"hook_event_name": "PreToolUse", "tool_name": "AskUserQuestion", "tool_input": ti}


def run(stdin, **env):
    e = {k: v for k, v in os.environ.items() if k != "GSTACK_ASK_GATE"}
    e.update(env)
    return subprocess.run([sys.executable, str(GATE)], input=stdin, capture_output=True, text=True, env=e, timeout=30)


class AskGate(unittest.TestCase):
    def assertAllowed(self, r):
        self.assertEqual((r.returncode, r.stdout), (0, ""), r.stderr)

    def assertDenied(self, r):
        self.assertEqual(r.returncode, 0, r.stderr)
        out = json.loads(r.stdout)["hookSpecificOutput"]
        self.assertEqual((out["hookEventName"], out["permissionDecision"]), ("PreToolUse", "deny"))
        return out["permissionDecisionReason"]

    def test_each_reserved_category_is_allowed(self):
        self.assertEqual(sorted(RESERVED), sorted(["delete", "secret", "deploy", "spend", "public",
                                                   "production", "release", "design", "waiver"]))
        for c in RESERVED:
            with self.subTest(c):
                self.assertAllowed(run(json.dumps(card(f"reserved:{c}"))))

    def test_an_unmarked_card_is_denied_and_routed_to_the_council(self):
        reason = self.assertDenied(run(json.dumps(card())))
        # F1 (review dsecnrwx): every command is runnable as written, through the one path variable
        self.assertIn('export DC="$G/GitHub/moxywolf-plugins/plugins/council/scripts/decider_council.py"', reason)
        self.assertIn('python3 "$DC" ask --caller ask_gate', reason)
        self.assertIn('python3 "$DC" gate --caller ask_gate', reason)
        self.assertIn('python3 "$DC" outcome --line <id> --result \'{"escalated": true}\'', reason)
        self.assertIn('python3 "$DC" outcome --line <id> --result \'{"chosen": {"q1": "<his pick>"}, "reversed": true}\'', reason)
        for cmd in ("ask", "gate", "outcome"):
            self.assertNotIn(f" decider_council.py {cmd}", reason, "a bare command the shell can't find")
        self.assertIn("escalated:<line id>", reason)

    def test_the_reason_sends_the_council_to_the_mac_shell_first(self):
        # DC-006.2: the Mac's own shell first, device_bash only as the fallback, ledger_unreadable named
        reason = self.assertDenied(run(json.dumps(card())))
        mac, dev = reason.find("Mac's own shell"), reason.find("use device_bash")
        self.assertGreaterEqual(mac, 0, "the reason names the Mac's own shell")
        self.assertGreater(dev, mac, "device_bash comes after the Mac shell, as the fallback")
        self.assertIn("Desktop Commander", reason)
        self.assertIn('"refused": "ledger_unreadable"', reason)
        self.assertIn("run the same command once in the Mac shell", reason)
        self.assertIn('for d in "$HOME"/Library/CloudStorage/GoogleDrive-*/"Shared drives"', reason)

    def test_an_unknown_category_is_denied(self):
        self.assertDenied(run(json.dumps(card("reserved:convenience"))))
        self.assertDenied(run(json.dumps(card("reserved:"))))
        self.assertDenied(run(json.dumps(card("other-thing"))))

    def test_escalated_needs_an_id(self):
        self.assertAllowed(run(json.dumps(card("escalated:20261130-ab12"))))
        self.assertAllowed(run(json.dumps(card("escalated:unrun"))))
        self.assertDenied(run(json.dumps(card("escalated:"))))
        self.assertDenied(run(json.dumps(card("escalated:   "))))

    def test_a_card_with_no_metadata_or_a_bad_one_is_unmarked(self):
        self.assertDenied(run(json.dumps(card(metadata=None))))
        self.assertDenied(run(json.dumps(card(metadata="reserved:design"))))
        self.assertDenied(run(json.dumps(card(metadata={"source": 7}))))

    def test_malformed_input_is_allowed_with_stderr(self):
        for bad in ["", "not json", "[1, 2]"]:
            with self.subTest(bad):
                r = run(bad)
                self.assertAllowed(r)
                self.assertIn("ask_gate: allowing the card", r.stderr)

    def test_the_switch_turns_the_gate_off(self):
        self.assertAllowed(run(json.dumps(card()), GSTACK_ASK_GATE="off"))
        self.assertDenied(run(json.dumps(card()), GSTACK_ASK_GATE="on"))

    def test_the_hook_is_declared_on_the_card_tool(self):
        h = json.loads((GATE.parent.parent / "hooks" / "hooks.json").read_text())["hooks"]["PreToolUse"]
        ask = [x for x in h if x["matcher"] == "AskUserQuestion"]  # DC-005.4: the lead gate sits beside it
        self.assertEqual(len(ask), 1)
        self.assertIn("scripts/ask_gate.py", ask[0]["hooks"][0]["command"])
        # F3 (review dsecnrwx): the loader auto-loads hooks/hooks.json; declaring it logs a duplicate (README)
        m = json.loads((GATE.parent.parent / ".claude-plugin" / "plugin.json").read_text())
        self.assertNotIn("hooks", m)


if __name__ == "__main__":
    unittest.main()
