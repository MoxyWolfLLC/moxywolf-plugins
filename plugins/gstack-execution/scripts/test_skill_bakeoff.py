#!/usr/bin/env python3
"""skill_bakeoff.py and goal_clock.py fixes from the whole-goal review of goal 100x-ideas (XE-061). Stdlib."""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import goal_clock  # noqa: E402

BAKEOFF = os.path.join(HERE, "skill_bakeoff.py")


def bakeoff(*args):
    return subprocess.run([sys.executable, BAKEOFF, *args], capture_output=True, text=True)


class Bakeoff(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.d = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def briefs(self, *ids):
        f = self.d / "briefs.json"
        f.write_text(json.dumps([{"id": i, "task": "do it"} for i in ids]))
        return str(f)

    def test_a_brief_id_with_a_dot_is_accepted(self):
        r = bakeoff("init", str(self.d / "run"), "--briefs", self.briefs("case.1"), "--seed", "1")
        self.assertEqual(r.returncode, 0, r.stderr)

    def test_a_brief_with_no_outputs_is_reported_incomplete(self):
        run = str(self.d / "run")
        self.assertEqual(bakeoff("init", run, "--briefs", self.briefs("x", "y"), "--seed", "1").returncode, 0)
        r = bakeoff("score", run)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("incomplete x", r.stderr)
        self.assertIn("incomplete y", r.stderr)

    def test_a_malformed_verdict_cannot_hide_a_why_naming_the_arms(self):
        run = self.d / "run"
        runs = run / "runs" / "x"
        runs.mkdir(parents=True)
        (runs / "on.txt").write_text("with")
        (runs / "off.txt").write_text("without")
        self.assertEqual(bakeoff("init", str(run), "--briefs", self.briefs("x"), "--seed", "1").returncode, 0)
        (run / "judge" / "x-1" / "verdict.json").write_text(json.dumps({"pick": "maybe", "why": "the skill answer is better"}))
        r = bakeoff("score", str(run))
        self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
        self.assertIn("refused: x-1", r.stderr)

    def test_an_escaped_arm_name_in_a_rationale_is_refused_with_any_pick(self):
        for pick in ("a", "maybe"):
            with self.subTest(pick=pick):
                tmp = tempfile.TemporaryDirectory()
                try:
                    run = Path(tmp.name) / "run"
                    runs = run / "runs" / "x"
                    runs.mkdir(parents=True)
                    (runs / "on.txt").write_text("with")
                    (runs / "off.txt").write_text("without")
                    b = Path(tmp.name) / "b.json"
                    b.write_text(json.dumps([{"id": "x", "task": "t"}]))
                    self.assertEqual(bakeoff("init", str(run), "--briefs", str(b), "--seed", "1").returncode, 0)
                    (run / "judge" / "x-1" / "verdict.json").write_text(
                        '{"pick": "%s", "why": "the \\u0073kill answer is better"}' % pick)
                    r = bakeoff("score", str(run))
                    self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
                    self.assertIn("refused: x-1", r.stderr)
                finally:
                    tmp.cleanup()


class Clock(unittest.TestCase):
    def test_an_end_inside_the_current_second_is_refused_not_stored_as_empty(self):
        class Fixed(datetime):
            @classmethod
            def now(cls, tz=None):
                return datetime(2026, 12, 7, 12, 0, 0, 400000, tzinfo=timezone.utc)

        tmp = tempfile.TemporaryDirectory()
        old_env, old_dt = os.environ.get("GSTACK_GOAL_RUN_DIR"), goal_clock.datetime
        os.environ["GSTACK_GOAL_RUN_DIR"] = tmp.name
        goal_clock.datetime = Fixed
        try:
            rc = goal_clock.main(["set", "g1", "--until", "2026-12-07T12:00:00.600Z"])
            self.assertEqual(rc, 2)
            self.assertFalse((Path(tmp.name) / "g1" / "clock.json").exists())
        finally:
            goal_clock.datetime = old_dt
            if old_env is None:
                os.environ.pop("GSTACK_GOAL_RUN_DIR")
            else:
                os.environ["GSTACK_GOAL_RUN_DIR"] = old_env
            tmp.cleanup()


if __name__ == "__main__":
    unittest.main()
