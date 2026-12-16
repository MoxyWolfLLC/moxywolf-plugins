# drafted-by: gpt/gpt-6-astra
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


GOAL_RUN = "plugins/gstack-execution/scripts/goal_run.py"
REPO_GATES = "plugins/gstack-execution/scripts/repo_gates.py"


def write_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value) + "\n", encoding="utf-8")
    return path


def seed_run(root, goal_id, outcome=None, results=None):
    return write_json(
        root / "runs" / goal_id / "state.json",
        {
            "goal": goal_id,
            "outcome": outcome,
            "results": [] if results is None else results,
        },
    )


def snapshot(root):
    """Observe only the temporary fixture tree, never the candidate checkout."""
    return {
        path.relative_to(root).as_posix(): (
            None if path.is_dir() else path.read_bytes()
        )
        for path in root.rglob("*")
    }


def invoke(root, script, *arguments):
    # Start clean so a parent goal's ledger and credentials cannot leak in.
    env = {
        "PATH": os.environ.get("PATH", os.defpath),
        "HOME": str(root),
        "TMPDIR": str(root),
        "GSTACK_GOAL_RUN_DIR": str(root / "runs"),
        "GSTACK_PEER_REVIEW_DIR": str(root / "reviews"),
        "PYTHONDONTWRITEBYTECODE": "1",
        "PYTHONIOENCODING": "utf-8",
    }
    return subprocess.run(
        [sys.executable, "-B", script, *map(str, arguments)],
        cwd=os.environ["GOAL_CANDIDATE"],
        env=env,
        capture_output=True,
        text=True,
        timeout=120,
    )


def diagnostic(result):
    return (
        f"exit={result.returncode}\n"
        f"stdout:\n{result.stdout}\n"
        f"stderr:\n{result.stderr}"
    )


def ready_fixture(root, checks):
    repo = root / "repo"
    (repo / ".git").mkdir(parents=True)
    (repo / ".git" / "config").write_text(
        '[core]\n'
        '\trepositoryformatversion = 0\n'
        '\tbare = false\n'
        '[remote "origin"]\n'
        '\turl = https://github.com/example/goal-fixture.git\n'
        '\tfetch = +refs/heads/*:refs/remotes/origin/*\n',
        encoding="utf-8",
    )
    rules = write_json(
        root / "rules.json",
        [
            {
                "type": "required_status_checks",
                "parameters": {
                    "strict_required_status_checks_policy": True,
                    "required_status_checks": [
                        {"context": "tests"},
                        {"context": "goal-tests"},
                    ],
                },
            }
        ],
    )
    checks_file = write_json(root / "checks.json", checks)
    return (
        "ready",
        "--repo", repo,
        "--branch", "main",
        "--head", "a" * 40,
        "--rules", rules,
        "--checks", checks_file,
    )


class RunCap(unittest.TestCase):
    def test_three_in_progress_exits_3(self):
        """Scenario: Given a run folder holding three runs with no outcome, then `goal_run.py runs` names the three and exits 3"""
        with tempfile.TemporaryDirectory(prefix="factory-ideas-") as folder:
            root = Path(folder)
            for goal_id in ("run-z", "run-2", "run-10"):
                seed_run(root, goal_id)
            before = snapshot(root)

            result = invoke(root, GOAL_RUN, "runs")

            self.assertEqual(result.returncode, 3, diagnostic(result))
            self.assertEqual(
                json.loads(result.stdout),
                {"in_progress": ["run-10", "run-2", "run-z"], "cap": 3},
            )
            self.assertEqual(snapshot(root), before)

    def test_ended_runs_are_not_counted(self):
        """Scenario: Given a run folder holding two runs with no outcome and one that ended, then `goal_run.py runs` names the two and exits 0"""
        for outcome in ("complete", "stopped", "exhausted"):
            with self.subTest(outcome=outcome):
                with tempfile.TemporaryDirectory(prefix="factory-ideas-") as folder:
                    root = Path(folder)
                    seed_run(root, "zeta")
                    seed_run(root, "alpha")
                    seed_run(root, "ended", outcome=outcome)
                    (root / "runs" / "not-a-run").mkdir()
                    before = snapshot(root)

                    result = invoke(root, GOAL_RUN, "runs")

                    self.assertEqual(result.returncode, 0, diagnostic(result))
                    self.assertEqual(
                        json.loads(result.stdout),
                        {"in_progress": ["alpha", "zeta"], "cap": 3},
                    )
                    self.assertEqual(snapshot(root), before)


class Supersede(unittest.TestCase):
    def test_only_earlier_versions_open_prs_are_listed(self):
        """Scenario: Given open pull requests from `goal/demo`, `goal/demo-2` and `goal/other` into main and a closed one from `goal/demo-3`, then `goal_run.py superseded demo-4` lists only the first two"""
        with tempfile.TemporaryDirectory(prefix="factory-ideas-") as folder:
            root = Path(folder)
            prs = write_json(
                root / "prs.json",
                [
                    {"number": 42, "state": "open",
                     "head": "goal/demo", "base": "main"},
                    {"number": 17, "state": "open",
                     "head": "goal/demo-2", "base": "main"},
                    {"number": 3, "state": "open",
                     "head": "goal/other", "base": "main"},
                    {"number": 8, "state": "closed",
                     "head": "goal/demo-3", "base": "main"},
                    {"number": 9, "state": "open",
                     "head": "goal/demo-tools", "base": "main"},
                    {"number": 10, "state": "open",
                     "head": "goal/demo-4", "base": "main"},
                    {"number": 11, "state": "open",
                     "head": "goal/demo-5", "base": "main"},
                    {"number": 12, "state": "open",
                     "head": "goal/demo-2", "base": "develop"},
                    {"number": 13, "state": "open",
                     "head": "goal/demo-1", "base": "main"},
                    {"number": 14, "state": "open",
                     "head": "goal/demo-02", "base": "main"},
                ],
            )
            before = snapshot(root)

            result = invoke(
                root, GOAL_RUN, "superseded", "demo-4", "--prs", prs
            )

            self.assertEqual(result.returncode, 0, diagnostic(result))
            self.assertEqual(json.loads(result.stdout), [17, 42])
            self.assertEqual(snapshot(root), before)


class Ready(unittest.TestCase):
    def test_never_started_check_is_missing(self):
        """Scenario: Given a ruleset requiring tests and goal-tests and a head where tests passed and goal-tests never started, then `repo_gates.py ready` names goal-tests as missing and exits 1"""
        with tempfile.TemporaryDirectory(prefix="factory-ideas-") as folder:
            root = Path(folder)
            arguments = ready_fixture(
                root,
                [
                    {
                        "name": "tests",
                        "status": "completed",
                        "conclusion": "success",
                    }
                ],
            )

            result = invoke(root, REPO_GATES, *arguments)

            self.assertEqual(result.returncode, 1, diagnostic(result))
            self.assertEqual(
                result.stdout.splitlines(),
                ["tests: passed", "goal-tests: missing"],
            )

    def test_all_required_passed_exits_0(self):
        """Scenario: Given a ruleset requiring tests and goal-tests and a head where both passed, then `repo_gates.py ready` exits 0"""
        with tempfile.TemporaryDirectory(prefix="factory-ideas-") as folder:
            root = Path(folder)
            arguments = ready_fixture(
                root,
                [
                    {
                        "name": "goal-tests",
                        "status": "completed",
                        "conclusion": "success",
                    },
                    {
                        "name": "tests",
                        "status": "completed",
                        "conclusion": "success",
                    },
                ],
            )

            result = invoke(root, REPO_GATES, *arguments)

            self.assertEqual(result.returncode, 0, diagnostic(result))
            self.assertEqual(
                result.stdout.splitlines(),
                ["tests: passed", "goal-tests: passed"],
            )


class Spend(unittest.TestCase):
    def test_spend_is_split_by_item(self):
        """Scenario: Given a run whose item 1 merged after two ledger lines and item 2 after five, then `goal_run.py spend` gives item 1 the first two lines' cost and item 2 the next three"""
        with tempfile.TemporaryDirectory(prefix="factory-ideas-") as folder:
            root = Path(folder)
            state = seed_run(
                root,
                "demo",
                results=[
                    {"item": 1, "head": "1" * 40, "spend_lines": 2},
                    {"item": 2, "head": "2" * 40, "spend_lines": 5},
                ],
            )
            ledger = state.parent / "spend.jsonl"
            ledger.write_text(
                '{"provider":"openrouter","cost":"0.10","transport":"api"}\n'
                '{"provider":"openrouter","cost":"0.20","transport":"api"}\n'
                '{"provider":"openrouter","cost":"1.25","transport":"api"}\n'
                '{"provider":"openrouter","cost":null,"transport":"api"}\n'
                '{"provider":"openrouter","cost":"2.50","transport":"api"}\n'
                '{"provider":"openrouter","cost":"0.05","transport":"api"}\n',
                encoding="utf-8",
            )
            before = snapshot(root)

            result = invoke(root, GOAL_RUN, "spend", "demo")

            self.assertEqual(result.returncode, 0, diagnostic(result))
            self.assertEqual(
                json.loads(result.stdout),
                {
                    "items": {
                        "1": {"cost": "0.30", "calls": 2},
                        "2": {"cost": "3.75", "calls": 3},
                    },
                    "after_last_item": {"cost": "0.05", "calls": 1},
                    "unattributed_items": [],
                },
            )
            self.assertEqual(result.stderr, "")
            self.assertEqual(snapshot(root), before)


class Unchanged(unittest.TestCase):
    def test_missing_run_still_refused(self):
        """Scenario: Given a run folder with no run of a goal, then `goal_run.py next` for it refuses with `no run of <id>`"""
        with tempfile.TemporaryDirectory(prefix="factory-ideas-") as folder:
            root = Path(folder)
            (root / "runs").mkdir()
            before = snapshot(root)

            result = invoke(root, GOAL_RUN, "next", "absent-goal")

            self.assertEqual(result.returncode, 1, diagnostic(result))
            self.assertIn("REFUSED: no run of absent-goal", result.stdout)
            self.assertEqual(snapshot(root), before)


if __name__ == "__main__":
    unittest.main()
