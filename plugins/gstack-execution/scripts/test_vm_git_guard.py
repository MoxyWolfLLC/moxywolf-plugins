"""XE-057: vm_git_guard.py, run as a hook subprocess, the way Cowork runs it.

Criteria 1 to 6. The cases run against the real guard and, as a positive control, against a
guard stubbed to allow everything, which must fail on criterion 2's three commands (EV-001).
"""
import json
import os
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
PLUGIN = os.path.dirname(HERE)
GUARD = os.path.join(HERE, "vm_git_guard.py")
MATCHER = "mcp__remote-devices__device_bash"

# Criterion 2's three denials come first; the positive control names them.
CRIT2_DENY = [
    "cd $HOME/mnt/GitHub/Projects && git status",
    "git -C ~/mnt/GitHub/moxywolf-plugins commit -m x",
    "git -C /sessions/abc/mnt/GitHub/home fetch",
]
CASES = [(c, True) for c in CRIT2_DENY] + [
    ("git -C /tmp/x commit -m x && ls $HOME/mnt/GitHub", False),                       # 2
    ("git --no-optional-locks -C $HOME/mnt/GitHub/Projects status", False),             # 3
    ("ls $HOME/mnt/GitHub", False),                                                       # 3
    ("git -C /tmp/x commit -m x", False),                                                 # 3
    ("cd $HOME/mnt/GitHub/Projects && git -C /tmp/x commit -m x", False),                 # 3
    ("git --no-optional-locks -C $HOME/mnt/GitHub/Projects log && git -C $HOME/mnt/GitHub/Projects add .", True),  # 3
    ("git --no-optional-locks -C $HOME/mnt/GitHub/Projects branch", True),                # 3: not on the list
    ("git --no-optional-locks -C $HOME/mnt/GitHub/Projects ls-remote", True),             # 3: not on the list
    ("git -C $HOME/mnt/GitHub/Projects rev-parse HEAD", True),                            # 3/7: no flag
    ('git -C "$HOME/mnt/GitHub/moxywolf-plugins" rev-parse HEAD', True),                  # 7's command
    ("cd $HOME/mnt/GitHub && git -C Projects commit -m x", True),                         # 2: relative -C
    ("cd /tmp && git -C Projects commit -m x", False),                                    # 2: relative, not a mount
    ("git -C /tmp/x add $HOME/mnt/GitHub/Projects/f", True),                              # 2: path argument
    ("cd $HOME/mnt/GitHub/Projects\ngit commit -m x", True),                              # 2: newline separates
    ("echo hi; git status", False),                                                       # no path of its own
    # review 20261202-184711-54eac70-i9ezqnf0, round 1
    ("git -C/sessions/abc/mnt/GitHub/home fetch", True),                                  # F1: attached -C
    ("git 2>/dev/null -C /sessions/abc/mnt/GitHub/home fetch", True),                     # F2: redirection mid-command
    ("printf '%s\\n' ';' git -C /sessions/abc/mnt/GitHub/home status", False),            # F2: a quoted ; isn't a separator
    ("cd /sessions/abc && git -C ./mnt/GitHub/home fetch", True),                         # F3: dot component
    ("cd /sessions/abc/x && git -C ../mnt/GitHub/home fetch", True),                      # F3: leaving and entering
    ("git -C /tmp/x commit -m '$HOME/mnt/GitHub/Projects'", False),                       # F4: a message, not a path
    ("git -C /tmp/x commit --message=$HOME/mnt/GitHub/Projects", False),                  # F4: attached message
]


def read(*parts):
    with open(os.path.join(*parts)) as f:
        return f.read()


def run(stdin, env_extra=None, guard=GUARD):
    env = {k: v for k, v in os.environ.items() if k != "GSTACK_VM_GIT_GUARD"}
    env.update(env_extra or {})
    return subprocess.run([sys.executable, guard], input=stdin, capture_output=True, text=True, env=env)


def call(command):
    return json.dumps({"tool_name": MATCHER, "tool_input": {"command": command}})


def denied(p):
    if not p.stdout.strip():
        return False
    return json.loads(p.stdout)["hookSpecificOutput"]["permissionDecision"] == "deny"


def failures(guard):
    """The cases the guard gets wrong, as (command, expected_deny)."""
    return [(c, want) for c, want in CASES if denied(run(call(c), guard=guard)) != want]


class VmGitGuard(unittest.TestCase):
    def test_hooks_json_entry(self):                                    # criterion 1
        hooks = json.loads(read(PLUGIN, "hooks", "hooks.json"))["hooks"]["PreToolUse"]
        entry = [h for h in hooks if h.get("matcher") == MATCHER]
        self.assertEqual(len(entry), 1, "one PreToolUse entry for device_bash")
        cmd = entry[0]["hooks"][0]
        self.assertEqual(cmd["command"], 'python3 "${CLAUDE_PLUGIN_ROOT}/scripts/vm_git_guard.py"')
        self.assertEqual(cmd["timeout"], 5)
        manifest = json.loads(read(PLUGIN, ".claude-plugin", "plugin.json"))
        self.assertNotIn("hooks", manifest, "DR-089: plugin.json doesn't re-declare hooks/hooks.json")

    def test_cases(self):                                               # criteria 2 and 3
        print(f"ran {len(CASES)} cases against vm_git_guard.py")
        self.assertGreater(len(CASES), 0, "zero cases examined nothing (EV-001)")
        self.assertEqual(failures(GUARD), [])

    def test_reason_text(self):                                         # criterion 4
        p = run(call(CRIT2_DENY[0]))
        self.assertTrue(denied(p))
        reason = json.loads(p.stdout)["hookSpecificOutput"]["permissionDecisionReason"]
        for s in ("XE-057", "Desktop Commander", "start_process", "drive_roots.py", "GSTACK_VM_GIT_GUARD=off"):
            self.assertIn(s, reason)

    def test_broken_input_allowed(self):                                # criterion 5
        p = run("not json")
        self.assertEqual(p.returncode, 0)
        self.assertFalse(denied(p))
        self.assertTrue(p.stderr.strip())
        p = run(json.dumps({"tool_name": MATCHER, "tool_input": {}}))   # no command string
        self.assertEqual(p.returncode, 0)
        self.assertFalse(denied(p))

    def test_off_switch(self):                                          # criterion 5
        p = run(call(CRIT2_DENY[0]), {"GSTACK_VM_GIT_GUARD": "off"})
        self.assertEqual(p.returncode, 0)
        self.assertFalse(denied(p))

    def test_positive_control(self):                                    # criterion 6
        with tempfile.TemporaryDirectory() as d:
            stub = os.path.join(d, "allow_all.py")
            with open(stub, "w") as f:
                f.write("import sys; sys.stdin.read()\n")
            wrong = {c for c, _ in failures(stub)}
        print(f"positive control: the allow-all stub got {len(wrong)} of {len(CASES)} cases wrong")
        for c in CRIT2_DENY:
            self.assertIn(c, wrong)


if __name__ == "__main__":
    unittest.main()
