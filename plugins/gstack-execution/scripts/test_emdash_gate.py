"""XE-051.4: emdash_gate.py, run as a hook subprocess."""
import json
import os
import subprocess
import sys
import unittest

GATE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "emdash_gate.py")
WS = "/Users/x/Library/CloudStorage/G/Shared drives/GitHub/Projects/MW Plugins/06 – Engineering/note.md"
EM = "—"


def run(stdin, env_extra=None):
    env = {k: v for k, v in os.environ.items() if k != "GSTACK_EMDASH_GATE"}
    env.update(env_extra or {})
    return subprocess.run([sys.executable, GATE], input=stdin, capture_output=True, text=True, env=env)


def call(tool, path, **inp):
    return json.dumps({"tool_name": tool, "tool_input": dict(file_path=path, **inp)})


def denied(p):
    if not p.stdout.strip():
        return False
    return json.loads(p.stdout)["hookSpecificOutput"]["permissionDecision"] == "deny"


class EmdashGate(unittest.TestCase):
    def test_workspace_md_write_with_em_dash_denied(self):
        p = run(call("Write", WS, content=f"one {EM} two"))
        self.assertEqual(p.returncode, 0)
        self.assertTrue(denied(p))
        reason = json.loads(p.stdout)["hookSpecificOutput"]["permissionDecisionReason"]
        self.assertIn("en dash", reason)

    def test_same_text_to_py_path_allowed(self):
        p = run(call("Write", WS[:-3] + ".py", content=f"one {EM} two"))
        self.assertFalse(denied(p))

    def test_clean_edit_allowed(self):
        p = run(call("Edit", WS, old_string=f"a {EM} b", new_string="a – b"))
        self.assertFalse(denied(p))

    def test_edit_adding_em_dash_denied(self):
        p = run(call("Edit", WS, old_string="a", new_string=f"a {EM} b"))
        self.assertTrue(denied(p))

    def test_off_switch(self):
        p = run(call("Write", WS, content=f"one {EM} two"), {"GSTACK_EMDASH_GATE": "off"})
        self.assertFalse(denied(p))

    def test_malformed_stdin_allowed_with_stderr(self):
        p = run("not json")
        self.assertEqual(p.returncode, 0)
        self.assertFalse(denied(p))
        self.assertTrue(p.stderr.strip())


if __name__ == "__main__":
    unittest.main()
