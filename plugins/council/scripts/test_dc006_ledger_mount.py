#!/usr/bin/env python3
"""DC-006 reproduction: the Cowork device mount can refuse an open with EDEADLK (DR-094), and on
2026-11-30 `decider_council.py ask` and `gate` both crashed with a traceback on it. This test makes
every open under the ledger's decisions folder raise that error, the way the mount did, and runs
the script as a subprocess. DC-006.1 wants a typed refusal on stdout and exit 6, not a traceback.

The injection is a sitecustomize module on PYTHONPATH that wraps io.open and os.open for paths
under `<history>/decisions`. Nothing here imports the script."""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

os.environ.pop("GSTACK_HISTORY_DIR", None)   # MR-006: tests never write into the real history folder

HERE = Path(__file__).resolve().parent
SCRIPT = HERE / "decider_council.py"

INJECT = r'''
import builtins, errno, io, os
_ROOT = os.environ["DC006_REFUSE_UNDER"]
def _hit(p):
    try:
        return os.fspath(p).startswith(_ROOT)
    except TypeError:
        return False
def _refuse(p):
    raise OSError(errno.EDEADLK, os.strerror(errno.EDEADLK), os.fspath(p))
class _Guard:
    """An instance, not a function, so pathlib's accessor (which stores io.open as a class
    attribute on Python 3.10) doesn't bind it as a method."""
    def __init__(self, real):
        self.real = real
    def __call__(self, path, *a, **k):
        if _hit(path): _refuse(path)
        return self.real(path, *a, **k)
io.open = builtins.open = _Guard(io.open)
os.open = _Guard(os.open)
'''


class LedgerOnARefusingMount(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.hist = self.root / "history"
        dec = self.hist / "decisions"
        dec.mkdir(parents=True)
        (dec / "202611.jsonl").write_text('{"id": "x", "caller": "ask_gate", "answers": {}, "outcome": null}\n')
        (self.root / "inject").mkdir()
        (self.root / "inject" / "sitecustomize.py").write_text(INJECT)
        (self.root / "in.txt").write_text("context")
        (self.root / "q.json").write_text(json.dumps(
            [{"type": "choice", "name": "lane", "instructions": "Which?", "choices": [{"value": "a"}, {"value": "b"}]}]))

    def tearDown(self):
        self.tmp.cleanup()

    def run_dc(self, *args):
        e = {k: v for k, v in os.environ.items()
             if k not in {"AI_GATEWAY_API_KEY", "GSTACK_AIGATEWAY_ENV", "JEV_ENDPOINT", "GSTACK_DECIDERS", "PYTHONPATH"}}
        e.update(GSTACK_HISTORY_DIR=str(self.hist), DC006_REFUSE_UNDER=str(self.hist / "decisions"),
                 PYTHONPATH=str(self.root / "inject"), AI_GATEWAY_API_KEY="k-test",
                 JEV_ENDPOINT="http://127.0.0.1:9", GSTACK_DECIDERS="typesafe-ai/jev")
        return subprocess.run([sys.executable, str(SCRIPT), *args], capture_output=True, text=True, env=e, timeout=60)

    def assertTypedRefusal(self, r):
        self.assertNotIn("Traceback", r.stderr, "the mount's refusal must not surface as a traceback")
        self.assertEqual(r.returncode, 6, f"exit {r.returncode}; stderr: {r.stderr[-400:]}")
        out = json.loads(r.stdout.strip().splitlines()[-1])
        self.assertEqual(out.get("refused"), "ledger_unreadable")
        self.assertTrue(str(out.get("file", "")).startswith(str(self.hist / "decisions")))
        self.assertEqual(out.get("errno"), "EDEADLK")

    def test_gate_refuses_typed(self):
        self.assertTypedRefusal(self.run_dc("gate", "--caller", "ask_gate"))

    def test_ask_refuses_typed(self):
        self.assertTypedRefusal(self.run_dc("ask", "--caller", "ask_gate", "--ref", "r1",
                                            "--input", str(self.root / "in.txt"), "--questions", str(self.root / "q.json"),
                                            "--timeout-ms", "500"))

    def test_outcome_refuses_typed(self):
        self.assertTypedRefusal(self.run_dc("outcome", "--line", "x", "--result", '{"escalated": true}'))


if __name__ == "__main__":
    unittest.main()
