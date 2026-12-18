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


def environment(root):
    env = os.environ.copy()
    env["GSTACK_GOAL_RUN_DIR"] = str(root / "runs")
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    env.pop("GSTACK_GOAL_LEDGER", None)
    env.pop("GSTACK_GOAL_RUN_TOKEN", None)
    (root / "runs").mkdir()
    return env


def invoke(script, *args, env):
    return subprocess.run(
        [sys.executable, script, *map(str, args)],
        cwd=os.environ["GOAL_CANDIDATE"],
        env=env,
        capture_output=True,
        text=True,
        timeout=120,
    )


def write_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value) + "\n", encoding="utf-8")


def seed_run(root, goal_id, outcome=None, results=None):
    run = root / "runs" / goal_id
    write_json(
        run / "state.json",
        {
            "goal": goal_id,
            "outcome": outcome,
            "reason": None if outcome is None else "fixture ended",
            "results": [] if results is None else results,
            "messages": [],
        },
    )
    return run


def snapshot(root):
    return {
        path.relative_to(root).as_posix(): (
            path.read_bytes() if path.is_file() else None
        )
        for path in root.rglob("*")
    }


def assert_json_output(case, result, expected_code, expected):
    diagnostic = (
        f"exit={result.returncode}\n"
        f"stdout:\n{result.stdout}\nstderr:\n{result.stderr}"
    )
    case.assertEqual(result.returncode, expected_code, diagnostic)
    case.assertEqual(result.stderr, "", diagnostic)
    try:
        actual = json.loads(result.stdout)
    except ValueError as exc:
        case.fail(f"Expected one JSON value: {exc}\n{diagnostic}")
    case.assertEqual(actual, expected, diagnostic)


def ready_inputs(root, checks):
    repo = root / "repository"
    repo.mkdir()
    for command in (
        ["git", "init", "--quiet", str(repo)],
        [
            "git", "-C", str(repo), "remote", "add", "origin",
            "https://github.com/goal-test-fixture/project.git",
        ],
    ):
        result = subprocess.run(
            command,
            cwd=str(root),
            capture_output=True,
            text=True,
            timeout=120,
        )
        if result.returncode:
            raise AssertionError(
                f"Could not prepare fixture repository: {result.stderr}"
            )

    rules_file = root / "rules.json"
    checks_file = root / "checks.json"
    write_json(
        rules_file,
        [
            {
                "type": "required_status_checks",
                "parameters": {
                    "strict_required_status_checks_policy": True,
                    "required_status_checks": [
                        {"context": "tests", "integration_id": None},
                        {"context": "goal-tests", "integration_id": None},
                    ],
                },
            }
        ],
    )
    write_json(checks_file, checks)
    return (
        "ready",
        "--repo", repo,
        "--branch", "main",
        "--head", "1234567890abcdef1234567890abcdef12345678",
        "--rules", rules_file,
        "--checks", checks_file,
    )


class RunCap(unittest.TestCase):
    def test_three_in_progress_exits_3(self):
        """Scenario: Given a run folder holding three runs with no outcome, then `goal_run.py runs` names the three and exits 3"""
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            env = environment(root)
            for goal_id in ("zebra", "demo-2", "demo-10"):
                seed_run(root, goal_id)
            (root / "runs" / "unfinished-folder").mkdir()
            before = snapshot(root)

            result = invoke(GOAL_RUN, "runs", env=env)

            assert_json_output(
                self,
                result,
                3,
                {
                    "in_progress": ["demo-10", "demo-2", "zebra"],
                    "cap": 3,
                },
            )
            self.assertEqual(snapshot(root), before)

    def test_ended_runs_are_not_counted(self):
        """Scenario: Given a run folder holding two runs with no outcome and one that ended, then `goal_run.py runs` names the two and exits 0"""
        for outcome in ("complete", "stopped", "exhausted"):
            with self.subTest(outcome=outcome):
                with tempfile.TemporaryDirectory() as temporary:
                    root = Path(temporary)
                    env = environment(root)
                    seed_run(root, "zebra")
                    seed_run(root, "alpha")
                    seed_run(root, "ended", outcome=outcome)
                    before = snapshot(root)

                    result = invoke(GOAL_RUN, "runs", env=env)

                    assert_json_output(
                        self,
                        result,
                        0,
                        {"in_progress": ["alpha", "zebra"], "cap": 3},
                    )
                    self.assertEqual(snapshot(root), before)


class Supersede(unittest.TestCase):
    def test_only_earlier_versions_open_prs_are_listed(self):
        """Scenario: Given open pull requests from `goal/demo`, `goal/demo-2` and `goal/other` into main and a closed one from `goal/demo-3`, then `goal_run.py superseded demo-4` lists only the first two"""
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            env = environment(root)
            prs_file = root / "pull-requests.json"
            write_json(
                prs_file,
                [
                    {
                        "number": 41, "state": "open",
                        "head": "goal/demo", "base": "main",
                    },
                    {
                        "number": 7, "state": "open",
                        "head": "goal/demo-2", "base": "main",
                    },
                    {
                        "number": 13, "state": "open",
                        "head": "goal/other", "base": "main",
                    },
                    {
                        "number": 2, "state": "closed",
                        "head": "goal/demo-3", "base": "main",
                    },
                    {
                        "number": 3, "state": "open",
                        "head": "goal/demo-tools", "base": "main",
                    },
                    {
                        "number": 4, "state": "open",
                        "head": "goal/demo-4", "base": "main",
                    },
                    {
                        "number": 5, "state": "open",
                        "head": "goal/demo-5", "base": "main",
                    },
                    {
                        "number": 6, "state": "open",
                        "head": "goal/demo-3", "base": "develop",
                    },
                    {
                        "number": 8, "state": "open",
                        "head": "goal/demo-1", "base": "main",
                    },
                    {
                        "number": 9, "state": "open",
                        "head": "goal/demo-02", "base": "main",
                    },
                    {
                        "number": 10, "state": "open",
                        "head": "goal/demo-2-extra", "base": "main",
                    },
                ],
            )
            before = snapshot(root)

            result = invoke(
                GOAL_RUN, "superseded", "demo-4", "--prs", prs_file, env=env
            )

            assert_json_output(self, result, 0, [7, 41])
            self.assertEqual(snapshot(root), before)


class Ready(unittest.TestCase):
    def test_never_started_check_is_missing(self):
        """Scenario: Given a ruleset requiring tests and goal-tests and a head where tests passed and goal-tests never started, then `repo_gates.py ready` names goal-tests as missing and exits 1"""
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            env = environment(root)
            args = ready_inputs(
                root,
                [
                    {
                        "name": "tests",
                        "status": "completed",
                        "conclusion": "success",
                    }
                ],
            )

            result = invoke(REPO_GATES, *args, env=env)

            diagnostic = result.stdout + result.stderr
            self.assertEqual(result.returncode, 1, diagnostic)
            self.assertEqual(result.stderr, "", diagnostic)
            self.assertEqual(
                result.stdout.splitlines(),
                ["tests: passed", "goal-tests: missing"],
                diagnostic,
            )

    def test_all_required_passed_exits_0(self):
        """Scenario: Given a ruleset requiring tests and goal-tests and a head where both passed, then `repo_gates.py ready` exits 0"""
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            env = environment(root)
            args = ready_inputs(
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
                    {
                        "name": "optional-check",
                        "status": "completed",
                        "conclusion": "failure",
                    },
                ],
            )

            result = invoke(REPO_GATES, *args, env=env)

            diagnostic = result.stdout + result.stderr
            self.assertEqual(result.returncode, 0, diagnostic)
            self.assertEqual(result.stderr, "", diagnostic)
            self.assertEqual(
                result.stdout.splitlines(),
                ["tests: passed", "goal-tests: passed"],
                diagnostic,
            )


class Spend(unittest.TestCase):
    def test_spend_is_split_by_item(self):
        """Scenario: Given a run whose item 1 merged after two ledger lines and item 2 after five, then `goal_run.py spend` gives item 1 the first two lines' cost and item 2 the next three"""
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            env = environment(root)
            run = seed_run(
                root,
                "spend-demo",
                results=[
                    {
                        "item": 1,
                        "head": "1" * 40,
                        "results": {},
                        "spend_lines": 2,
                    },
                    {
                        "item": 2,
                        "head": "2" * 40,
                        "results": {},
                        "spend_lines": 5,
                    },
                ],
            )
            entries = [
                {
                    "provider": "openrouter",
                    "cost": cost,
                    "transport": "api",
                }
                for cost in ("0.10", "0.20", "1.25", None, "2.35", "0.07")
            ]
            (run / "spend.jsonl").write_text(
                "\n".join(json.dumps(entry) for entry in entries) + "\n",
                encoding="utf-8",
            )
            before = snapshot(root)

            result = invoke(GOAL_RUN, "spend", "spend-demo", env=env)

            assert_json_output(
                self,
                result,
                0,
                {
                    "items": {
                        "1": {"cost": "0.30", "calls": 2},
                        "2": {"cost": "3.60", "calls": 3},
                    },
                    "after_last_item": {"cost": "0.07", "calls": 1},
                    "unattributed_items": [],
                },
            )
            self.assertEqual(snapshot(root), before)


class Unchanged(unittest.TestCase):
    def test_missing_run_still_refused(self):
        """Scenario: Given a run folder with no run of a goal, then `goal_run.py next` for it refuses with `no run of <id>`"""
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            env = environment(root)
            before = snapshot(root)

            result = invoke(GOAL_RUN, "next", "absent-goal", env=env)

            diagnostic = result.stdout + result.stderr
            self.assertEqual(result.returncode, 1, diagnostic)
            self.assertEqual(result.stderr, "", diagnostic)
            self.assertEqual(
                result.stdout.strip(),
                "REFUSED: no run of absent-goal; start it first",
                diagnostic,
            )
            self.assertEqual(snapshot(root), before)


if __name__ == "__main__":
    unittest.main()
