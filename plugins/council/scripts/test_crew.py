"""DC-007.1 and DC-007.3: crew_setup.sh refuses off macOS; a full CAO handoff runs on the mock provider.

The handoff test calls CAO directly, never crew_setup.sh (macOS only). It installs mw-developer.md with
the provider overridden to mock_cli, in a temporary HOME, on a free port and its own tmux socket, so it
spends nothing and touches no real CAO state. When `cao` isn't on PATH it installs the pinned version
into a temporary venv; only when that also fails does it skip, saying why, and the run then exits 3, so
run_all_tests.py reports it as a failure: a skip is not a pass.

ponytail: mock_cli below reimplements the prompt-and-echo protocol of CAO's test fixture
(awslabs/cli-agent-orchestrator v2.5.5, Apache-2.0, test/providers/fixtures/bin/mock_cli); idea only.
"""
import json
import os
import platform
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import unittest
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
CREW = os.path.join(os.path.dirname(HERE), "crew")
SETUP = os.path.join(HERE, "crew_setup.sh")

MOCK_CLI = r"""#!/usr/bin/env bash
PROMPT=$'\xe2\x9d\xaf '
[ "${1:-}" = "--version" ] && { echo "mock_cli 0.1.0"; exit 0; }
echo "MockCli ready."; printf '%s' "$PROMPT"
while IFS= read -r line; do
  line="${line#$'\x1b[200~'}"; line="${line%$'\x1b[201~'}"
  case "$line" in /exit|/quit) exit 0;; "") ;; *) sleep 0.05; echo "> MOCK: $line";; esac
  printf '%s' "$PROMPT"
done
"""


def free_port():
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    return port


def find_cao(tmp):
    if shutil.which("cao") and shutil.which("cao-server"):
        return os.path.dirname(shutil.which("cao"))
    version = open(os.path.join(CREW, "CAO_VERSION")).read().strip()
    venv = os.path.join(tmp, "venv")
    for py in ("python3.12", "python3.13", "python3.11", "python3"):
        exe = shutil.which(py)
        if not exe:
            continue
        if subprocess.run([exe, "-m", "venv", venv], capture_output=True).returncode:
            continue
        pip = subprocess.run([os.path.join(venv, "bin", "pip"), "install", "-q", f"cli-agent-orchestrator=={version}"],
                             capture_output=True, text=True)
        if pip.returncode == 0:
            return os.path.join(venv, "bin")
    return None


class SetupRefusesOffMac(unittest.TestCase):
    def test_refuses_with_one_line_and_exit_2(self):
        if platform.system() == "Darwin":
            self.skipTest("on macOS crew_setup.sh installs for real; its refusal is tested on Linux CI")
        r = subprocess.run(["bash", SETUP], capture_output=True, text=True)
        self.assertEqual(r.returncode, 2)
        self.assertEqual(len((r.stdout + r.stderr).strip().splitlines()), 1)


class MockHandoff(unittest.TestCase):
    def test_full_handoff_on_mock_cli(self):
        tmp = tempfile.mkdtemp(prefix="crew-test-")
        bindir = find_cao(tmp)
        if not shutil.which("tmux") or not bindir:
            print(f"SKIPPED: test_crew handoff: {'tmux' if not shutil.which('tmux') else 'CAO'} unavailable here")
            self.skipTest("tmux or CAO unavailable")
        mock_dir = os.path.join(tmp, "mockbin")
        os.makedirs(mock_dir)
        with open(os.path.join(mock_dir, "mock_cli"), "w") as f:
            f.write(MOCK_CLI)
        os.chmod(os.path.join(mock_dir, "mock_cli"), 0o755)
        port = free_port()
        env = {"HOME": tmp, "PATH": f"{mock_dir}:{bindir}:/usr/bin:/bin:/usr/local/bin:/opt/homebrew/bin",
               "CAO_HOME_DIR": os.path.join(tmp, "cao"), "CAO_API_PORT": str(port),
               "TMUX_TMPDIR": tmp, "LANG": "en_US.UTF-8"}
        run = lambda *a, **k: subprocess.run(list(a), env=env, capture_output=True, text=True, **k)
        inst = run("cao", "install", os.path.join(CREW, "mw-developer.md"), "--provider", "mock_cli")
        self.assertEqual(inst.returncode, 0, inst.stdout + inst.stderr)
        server = subprocess.Popen(["cao-server"], env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        try:
            for _ in range(60):
                try:
                    if json.loads(urllib.request.urlopen(f"http://127.0.0.1:{port}/health", timeout=1).read())["status"] == "ok":
                        break
                except Exception:
                    time.sleep(0.5)
            else:
                self.fail("cao-server never answered ok")
            work = os.path.join(tmp, "work")
            os.makedirs(work)
            h = run("cao", "agent", "handoff", "mw-developer", "hello crew", "--working-directory", work,
                    "--timeout", "90", timeout=150)
            self.assertEqual(h.returncode, 0, h.stdout + h.stderr)
            self.assertIn("mock_cli", h.stdout)
            self.assertIn("output:\nhello crew\n", h.stdout)   # CAO strips the "> MOCK:" prefix
            # F2: /crew names its session and shuts down only that one; another session survives
            for name in ("crew-dc007-test", "someone-else"):
                l = run("cao", "launch", "--agents", "mw-developer", "--provider", "mock_cli", "--headless",
                        "--auto-approve", "--session-name", name, "--working-directory", work, timeout=120)
                self.assertEqual(l.returncode, 0, l.stdout + l.stderr)
            sd = run("cao", "shutdown", "--session", "crew-dc007-test")
            self.assertEqual(sd.returncode, 0, sd.stdout + sd.stderr)
            names = run("tmux", "ls", "-F", "#{session_name}").stdout.split()
            self.assertNotIn("cao-crew-dc007-test", names)   # CAO prefixes session names with cao-
            self.assertIn("cao-someone-else", names)
        finally:
            run("cao", "shutdown", "--all")
            server.terminate()
            server.wait(timeout=10)
        left = run("tmux", "ls")
        run("tmux", "kill-server")   # the test's own socket under TMUX_TMPDIR only
        self.assertEqual(left.stdout.strip(), "", "a tmux session outlived the handoff: " + left.stdout)


if __name__ == "__main__":
    result = unittest.main(exit=False).result
    if any(t.id().endswith("test_full_handoff_on_mock_cli") for t, _ in result.skipped):
        print("SKIPPED is not a pass: the crew handoff never ran here (DC-007.3)")
        sys.exit(3)
    sys.exit(0 if result.wasSuccessful() else 1)
