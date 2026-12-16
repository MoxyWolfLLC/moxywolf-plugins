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
    return {
        path.relative_to(root).as_posix(): (
            None if path.is_dir() else path.read_bytes()
        )
        for path in root.rglob("*")
    }


def invoke(root, script, *arguments, unset_run_dir=False):
    env = {
        "PATH": os.environ.get("PATH", os.defpath),
        "HOME": str(root),
        "TMPDIR": str(root),
        "GSTACK_PEER_REVIEW_DIR": str(root / "reviews"),
        "PYTHONDONTWRITEBYTECODE": "1",
        "PYTHONIOENCODING": "utf-8",
    }
    if not unset_run_dir:
        env["GSTACK_GOAL_RUN_DIR"] = str(root / "runs")
    if arguments and arguments[0] == "start":
        env["GITHUB_TOKEN"] = "holdout-fixture-not-a-real-token"
        env["GSTACK_GOAL_RUN_TOKEN"] = "1"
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


def required_rule(*contexts):
    return {
        "type": "required_status_checks",
        "parameters": {
            "required_status_checks": [
                {"context": context} for context in contexts
            ]
        },
    }


def check(name, status="completed", conclusion="success"):
    return {"name": name, "status": status, "conclusion": conclusion}


def ready_fixture(root, rules, checks):
    config = root / "repo" / ".git" / "config"
    config.parent.mkdir(parents=True, exist_ok=True)
    config.write_text(
        '[core]\n'
        '\trepositoryformatversion = 0\n'
        '\tbare = false\n'
        '[remote "origin"]\n'
        '\turl = https://github.com/example/holdout-fixture.git\n'
        '\tfetch = +refs/heads/*:refs/remotes/origin/*\n',
        encoding="utf-8",
    )
    return (
        "ready",
        "--repo", root / "repo",
        "--branch", "main",
        "--head", "a" * 40,
        "--rules", write_json(root / "rules.json", rules),
        "--checks", write_json(root / "checks.json", checks),
    )


def ledger_text(costs):
    return "".join(
        json.dumps(
            {"provider": "openrouter", "cost": cost, "transport": "api"}
        ) + "\n"
        for cost in costs
    )


class Holdout(unittest.TestCase):
    def assert_result(self, result, code, stdout=None, stderr=""):
        self.assertEqual(result.returncode, code, diagnostic(result))
        if stdout is not None:
            self.assertEqual(result.stdout, stdout, diagnostic(result))
        self.assertEqual(result.stderr, stderr, diagnostic(result))

    def test_run_cap_and_invalid_state_refuse_before_start_work(self):
        for count in (2, 3, 4):
            with self.subTest(count=count), tempfile.TemporaryDirectory() as folder:
                root = Path(folder)
                ids = ["zeta", "run-2", "run-10", "alpha"][:count]
                for goal_id in ids:
                    seed_run(root, goal_id)
                for index, outcome in enumerate(("complete", "stopped", "", False)):
                    seed_run(root, f"ended-{index}", outcome=outcome)
                (root / "runs" / "not-a-run").mkdir()
                before = snapshot(root)

                result = invoke(root, GOAL_RUN, "runs")
                self.assert_result(result, 0 if count < 3 else 3)
                self.assertEqual(
                    json.loads(result.stdout),
                    {"in_progress": sorted(ids), "cap": 3},
                )
                self.assertEqual(snapshot(root), before)

                if count >= 3:
                    result = invoke(
                        root, GOAL_RUN, "start", "fresh-goal",
                        "--pr", "987654", "--builder", "holdout/model",
                        "--repo", "example/holdout-fixture",
                    )
                    self.assert_result(
                        result,
                        1,
                        f"REFUSED: {count} goal runs are in progress: "
                        + ", ".join(sorted(ids)) + "\n",
                    )
                    self.assertEqual(snapshot(root), before)

        for raw in ("[]\n", "null\n", '"state"\n', "{}\n", "{broken\n"):
            with self.subTest(state=raw), tempfile.TemporaryDirectory() as folder:
                root = Path(folder)
                seed_run(root, "valid")
                state = root / "runs" / "broken" / "state.json"
                state.parent.mkdir()
                state.write_text(raw, encoding="utf-8")
                before = snapshot(root)
                commands = (
                    ("runs",),
                    (
                        "start", "fresh-goal", "--pr", "987654",
                        "--builder", "holdout/model",
                        "--repo", "example/holdout-fixture",
                    ),
                )
                for arguments in commands:
                    with self.subTest(command=arguments[0]):
                        result = invoke(root, GOAL_RUN, *arguments)
                        self.assert_result(
                            result, 1, f"REFUSED: cannot read {state}\n"
                        )
                        self.assertEqual(snapshot(root), before)

        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            before = snapshot(root)
            result = invoke(root, GOAL_RUN, "runs", unset_run_dir=True)
            self.assert_result(result, 1)
            self.assertRegex(result.stdout, r"\AREFUSED: [^\n]+\n?\Z")
            self.assertEqual(snapshot(root), before)

    def test_superseded_uses_exact_version_grammar_and_sorted_numbers(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            rows = [
                (90, "open", "goal/demo", "main"),
                (20, "open", "goal/demo-2", "main"),
                (70, "open", "goal/demo-3", "main"),
                (5, "open", "goal/demo-2-2", "main"),
                (6, "open", "goal/demo-2-3", "main"),
                (1, "open", "goal/demo-1", "main"),
                (2, "open", "goal/demo-02", "main"),
                (3, "open", "goal/demo-tools", "main"),
                (4, "open", "goal/demo-20", "main"),
                (8, "OPEN", "goal/demo", "main"),
                (9, "closed", "goal/demo-2", "main"),
                (10, "open", "goal/demo-2", "develop"),
                (11, "open", "demo-2", "main"),
                (12, "open", "goal/pilot", "main"),
                (13, "open", "goal/demo-0", "main"),
            ]
            prs = write_json(
                root / "prs.json",
                [
                    {"number": number, "state": state, "head": head, "base": base}
                    for number, state, head, base in rows
                ],
            )
            cases = (
                ("demo", []),
                ("demo-tools", []),
                ("demo-0", []),
                ("demo-1", []),
                ("pilot-1", []),
                ("demo-02", []),
                ("demo-2", [90]),
                ("demo-4", [20, 70, 90]),
                ("demo-2-3", [5, 20]),
            )
            before = snapshot(root)
            for goal_id, expected in cases:
                with self.subTest(goal_id=goal_id):
                    result = invoke(
                        root, GOAL_RUN, "superseded", goal_id, "--prs", prs
                    )
                    self.assert_result(result, 0)
                    self.assertEqual(json.loads(result.stdout), expected)
                    self.assertEqual(snapshot(root), before)

            bad = root / "bad.json"
            bad.write_text("[not-json", encoding="utf-8")
            for path in (bad, root / "absent.json"):
                with self.subTest(unreadable=path.name):
                    before = snapshot(root)
                    result = invoke(
                        root, GOAL_RUN, "superseded", "demo-4", "--prs", path
                    )
                    self.assert_result(
                        result, 1, f"REFUSED: cannot read {path}\n"
                    )
                    self.assertEqual(snapshot(root), before)

    def test_ready_resolves_duplicates_in_rule_order_and_uses_error_streams(self):
        rules = [
            {"type": "required_signatures"},
            required_rule("zeta", "alpha", "zeta"),
            required_rule("beta", "alpha", "gamma"),
        ]
        cases = (
            (
                "all-passed",
                [
                    check("gamma"), check("beta"), check("alpha"), check("zeta"),
                    check("unrequired", conclusion="failure"),
                ],
                0,
                "zeta: passed\nalpha: passed\nbeta: passed\ngamma: passed\n",
            ),
            (
                "latest-completed",
                [
                    check("zeta"),
                    check("zeta", conclusion="failure"),
                    check("alpha", conclusion="failure"),
                    check("alpha"),
                    check("beta", conclusion="neutral"),
                    check("gamma", conclusion="skipped"),
                ],
                1,
                "zeta: failed (failure)\nalpha: passed\n"
                "beta: failed (neutral)\ngamma: failed (skipped)\n",
            ),
            (
                "pending-overrides-completed",
                [
                    check("zeta", "queued", None), check("zeta"),
                    check("alpha"), check("alpha", "in_progress", None),
                    check("beta", conclusion=None),
                ],
                1,
                "zeta: pending\nalpha: pending\nbeta: pending\ngamma: missing\n",
            ),
            (
                "other-status-is-pending",
                [
                    check("zeta", "waiting", "success"),
                    check("alpha", conclusion="cancelled"),
                    check("beta", conclusion="timed_out"),
                    check("gamma", conclusion="action_required"),
                ],
                1,
                "zeta: pending\nalpha: failed (cancelled)\n"
                "beta: failed (timed_out)\ngamma: failed (action_required)\n",
            ),
        )
        for label, checks, code, expected in cases:
            with self.subTest(case=label), tempfile.TemporaryDirectory() as folder:
                root = Path(folder)
                arguments = ready_fixture(root, rules, checks)
                result = invoke(root, REPO_GATES, *arguments)
                self.assert_result(result, code, expected)

        for empty_rules in (
            [],
            [{"type": "required_signatures"}],
            [required_rule()],
        ):
            with self.subTest(rules=empty_rules), tempfile.TemporaryDirectory() as folder:
                root = Path(folder)
                arguments = ready_fixture(root, empty_rules, [check("tests")])
                result = invoke(root, REPO_GATES, *arguments)
                self.assert_result(result, 1, "no required checks on main\n")

        for what in ("rules", "checks"):
            for mode in ("missing", "invalid-json"):
                with self.subTest(what=what, mode=mode), tempfile.TemporaryDirectory() as folder:
                    root = Path(folder)
                    arguments = ready_fixture(
                        root, [required_rule("tests")], [check("tests")]
                    )
                    path = root / f"{what}.json"
                    if mode == "missing":
                        path.unlink()
                    else:
                        path.write_text("{invalid", encoding="utf-8")
                    result = invoke(root, REPO_GATES, *arguments)
                    self.assert_result(
                        result, 2, "", f"cannot read {what}\n"
                    )

    def test_spend_merge_order_repeated_items_legacy_results_and_record(self):
        cases = (
            (
                "repeated-and-legacy",
                [
                    {"item": 9},
                    {"item": 4, "spend_lines": 2},
                    {"item": 8},
                    {"item": 2, "spend_lines": 4},
                    {"item": 4, "spend_lines": 5},
                    {"item": 6, "spend_lines": 5},
                    {"item": 3},
                ],
                "\n" + ledger_text(["0.10", None])
                + " \t\n" + ledger_text(["0.20", "0.03", "0.40", "0.007"]),
                {
                    "items": {
                        "4": {"cost": "0.50", "calls": 3},
                        "2": {"cost": "0.23", "calls": 2},
                        "6": {"cost": "0", "calls": 0},
                    },
                    "after_last_item": {"cost": "0.007", "calls": 1},
                    "unattributed_items": [3, 8, 9],
                },
            ),
            (
                "only-legacy",
                [{"item": 7}, {"item": 2}],
                ledger_text([None, "0.10", "0.20"]),
                {
                    "items": {},
                    "after_last_item": {"cost": "0.30", "calls": 3},
                    "unattributed_items": [2, 7],
                },
            ),
            (
                "empty-ledger",
                [{"item": 5, "spend_lines": 0}],
                "",
                {
                    "items": {"5": {"cost": "0", "calls": 0}},
                    "after_last_item": {"cost": "0", "calls": 0},
                    "unattributed_items": [],
                },
            ),
            (
                "null-only",
                [{"item": 1, "spend_lines": 2}],
                ledger_text([None, None, None]),
                {
                    "items": {"1": {"cost": "0", "calls": 2}},
                    "after_last_item": {"cost": "0", "calls": 1},
                    "unattributed_items": [],
                },
            ),
        )
        for label, results, ledger, expected in cases:
            with self.subTest(case=label), tempfile.TemporaryDirectory() as folder:
                root = Path(folder)
                state_path = seed_run(root, "accounting", results=results)
                (state_path.parent / "spend.jsonl").write_text(
                    ledger, encoding="utf-8"
                )
                before = snapshot(root)
                result = invoke(root, GOAL_RUN, "spend", "accounting")
                self.assert_result(result, 0)
                self.assertEqual(json.loads(result.stdout), expected)
                self.assertEqual(snapshot(root), before)

                state = {
                    "goal": "accounting",
                    "outcome": None,
                    "reason": None,
                    "pr": 123,
                    "review_id": "fixture-review",
                    "approved_head": "a" * 40,
                    "tree": "b" * 40,
                    "drafted_by": ["fixture-drafter"],
                    "read_by": "fixture-reader",
                    "builder": "fixture-builder/model",
                    "branch": "goal/accounting",
                    "main_at_start": "c" * 40,
                    "items": [],
                    "done": [],
                    "tests": [],
                    "results": [
                        dict(entry, results={}, head="d" * 40)
                        for entry in results
                    ],
                    "merge": None,
                    "calls": [],
                }
                write_json(state_path, state)
                brief = state_path.parent / "goal" / "GOAL.md"
                brief.parent.mkdir()
                brief.write_text(
                    "# Accounting fixture\n\n"
                    "## Spend cap\n$50\n\n"
                    "## Provider budgets\n- openrouter: $50\n\n"
                    "## Max calls\n50\n",
                    encoding="utf-8",
                )
                result = invoke(root, GOAL_RUN, "record", "accounting")
                self.assert_result(result, 0)

                objects = []
                decoder = json.JSONDecoder()
                for index, character in enumerate(result.stdout):
                    if character != "{":
                        continue
                    try:
                        value, _ = decoder.raw_decode(result.stdout[index:])
                    except ValueError:
                        continue
                    if isinstance(value, dict) and "spend_by_item" in value:
                        objects.append(value["spend_by_item"])
                self.assertEqual(objects, [expected], diagnostic(result))

    def test_spend_rejects_bad_costs_physical_line_numbers_and_decreasing_ranges(self):
        bad_lines = (
            "{broken",
            "[]",
            "null",
            "{}",
            '{"cost": 0.25}',
            '{"cost": 0}',
            '{"cost": true}',
            '{"cost": []}',
            '{"cost": {}}',
            '{"cost": ""}',
            '{"cost": "not-a-number"}',
            '{"cost": "NaN"}',
            '{"cost": "sNaN"}',
            '{"cost": "Infinity"}',
            '{"cost": "-Infinity"}',
            '{"cost": "-0.01"}',
        )
        for bad_line in bad_lines:
            with self.subTest(line=bad_line), tempfile.TemporaryDirectory() as folder:
                root = Path(folder)
                state = seed_run(
                    root, "bad-spend",
                    results=[{"item": 1, "spend_lines": 1}],
                )
                (state.parent / "spend.jsonl").write_text(
                    ledger_text(["0.10"]) + "\n \t\n" + bad_line + "\n",
                    encoding="utf-8",
                )
                before = snapshot(root)
                result = invoke(root, GOAL_RUN, "spend", "bad-spend")
                self.assert_result(result, 1)
                self.assertRegex(
                    result.stdout,
                    r"\AREFUSED: spend\.jsonl line 4: [^\n]+\n?\Z",
                )
                self.assertEqual(snapshot(root), before)

        for results in (
            [{"item": 1, "spend_lines": 2}, {"item": 2, "spend_lines": 1}],
            [
                {"item": 1, "spend_lines": 2},
                {"item": 9},
                {"item": 2, "spend_lines": 1},
            ],
        ):
            with self.subTest(results=results), tempfile.TemporaryDirectory() as folder:
                root = Path(folder)
                state = seed_run(root, "backwards", results=results)
                (state.parent / "spend.jsonl").write_text(
                    ledger_text(["0.10", "0.20", None]), encoding="utf-8"
                )
                before = snapshot(root)
                result = invoke(root, GOAL_RUN, "spend", "backwards")
                self.assert_result(result, 1)
                self.assertRegex(result.stdout, r"\AREFUSED: [^\n]+\n?\Z")
                self.assertEqual(snapshot(root), before)

        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            seed_run(root, "no-ledger")
            before = snapshot(root)
            result = invoke(root, GOAL_RUN, "spend", "no-ledger")
            self.assert_result(result, 1)
            self.assertRegex(result.stdout, r"\AREFUSED: [^\n]+\n?\Z")
            self.assertEqual(snapshot(root), before)


if __name__ == "__main__":
    unittest.main()
