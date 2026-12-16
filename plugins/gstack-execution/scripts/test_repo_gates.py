"""GO-032: merge-ready read from the base's ruleset, and `check` falling back to the ruleset."""
import contextlib
import io
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import repo_gates as rg  # noqa: E402

RULES = [{"type": "non_fast_forward"},
         {"type": "required_status_checks", "parameters": {"required_status_checks": [
             {"context": "tests"}, {"context": "goal-tests"}]}}]


def run(**c):
    return {"status": "completed", "conclusion": "success", **c}


class Ready(unittest.TestCase):
    def ready(self, rules, checks):
        d = tempfile.mkdtemp()
        rf, cf = Path(d, "rules.json"), Path(d, "checks.json")
        rf.write_text(rules if isinstance(rules, str) else json.dumps(rules))
        cf.write_text(json.dumps(checks))
        r = subprocess.run([sys.executable, str(HERE / "repo_gates.py"), "ready", "--repo", d, "--branch", "main",
                            "--head", "a" * 40, "--rules", str(rf), "--checks", str(cf)],
                           capture_output=True, text=True, timeout=60)
        return r.returncode, r.stdout, r.stderr

    def test_all_passed_exits_0(self):
        rc, out, _ = self.ready(RULES, [run(name="tests"), run(name="goal-tests"), run(name="x", conclusion="failure")])
        self.assertEqual((rc, out), (0, "tests: passed\ngoal-tests: passed\n"))

    def test_failed_pending_and_missing_are_named(self):
        rc, out, _ = self.ready(RULES, [run(name="tests", conclusion="neutral")])
        self.assertEqual((rc, out), (1, "tests: failed (neutral)\ngoal-tests: missing\n"))
        rc, out, _ = self.ready(RULES, [run(name="tests"), run(name="goal-tests", status="in_progress", conclusion=None)])
        self.assertEqual((rc, out), (1, "tests: passed\ngoal-tests: pending\n"))

    def test_the_latest_completed_run_decides(self):
        rc, out, _ = self.ready(RULES, [run(name="tests", conclusion="failure"), run(name="tests"), run(name="goal-tests")])
        self.assertEqual(rc, 0)
        rc, out, _ = self.ready(RULES, [run(name="tests"), run(name="tests", conclusion="failure"), run(name="goal-tests")])
        self.assertEqual((rc, out.splitlines()[0]), (1, "tests: failed (failure)"))

    def test_no_required_checks_is_never_ready(self):
        rc, out, _ = self.ready([{"type": "non_fast_forward"}], [run(name="tests")])
        self.assertEqual((rc, out), (1, "no required checks on main\n"))

    def test_unreadable_rules_or_checks_exit_2(self):
        rc, _, err = self.ready("{not json", [])
        self.assertEqual((rc, err.strip()), (2, "cannot read rules"))
        rc, _, err = self.ready(RULES, {"not": "a list"})
        self.assertEqual((rc, err.strip()), (2, "cannot read checks"))


class CheckFallsBackToTheRuleset(unittest.TestCase):
    def check(self, answers):
        saved_api, saved_slug = rg.api, rg.slug
        rg.slug = lambda repo: ("o", "r")

        def api(path, token, method="GET", body=None):
            for key, answer in answers.items():
                if key in path:
                    return answer
            return 404, None
        rg.api = api
        out = io.StringIO()
        try:
            with contextlib.redirect_stdout(out):
                rc = rg.cmd_check("/x", "main", "t")
        finally:
            rg.api, rg.slug = saved_api, saved_slug
        return rc, out.getvalue()

    def test_a_ruleset_protected_branch_is_not_reported_unprotected(self):
        rc, out = self.check({"/commits/main": (200, {"sha": "b" * 40}),
                              "/check-runs": (200, {"check_runs": [{"name": "tests"}, {"name": "goal-tests"}]}),
                              "/protection": (404, None), "/rules/branches/": (200, RULES)})
        self.assertNotIn("NO BRANCH PROTECTION", out)
        self.assertIn("required (ruleset): tests, goal-tests", out)
        self.assertEqual(rc, 0)

    def test_a_ruleset_with_no_required_check_is_still_unprotected(self):
        rc, out = self.check({"/commits/main": (200, {"sha": "b" * 40}),
                              "/check-runs": (200, {"check_runs": [{"name": "tests"}]}),
                              "/protection": (404, None), "/rules/branches/": (200, [{"type": "non_fast_forward"}])})
        self.assertIn("NO BRANCH PROTECTION", out)
        self.assertEqual(rc, 2)


class ReviewFixes(unittest.TestCase):
    """Review 20261216-094127-c6bd0e4-vh8ch04e F1 and F2."""
    check = CheckFallsBackToTheRuleset.check

    def test_a_newer_failed_run_outranks_an_older_passing_status(self):
        saved_api, saved_slug = rg.api, rg.slug
        rg.slug = lambda repo: ("o", "r")
        answers = {"/rules/branches/": (200, [RULES[1]]),
                   "/check-runs": (200, {"check_runs": [
                       {"id": 1, "name": "tests", "status": "completed", "conclusion": "failure", "completed_at": "2026-12-16T10:00:00Z"},
                       {"id": 2, "name": "goal-tests", "status": "completed", "conclusion": "success", "completed_at": "2026-12-16T10:00:00Z"}]}),
                   "/statuses": (200, [{"context": "tests", "state": "success", "updated_at": "2026-12-16T09:00:00Z"}])}

        def api(path, token, method="GET", body=None):
            return next((a for k, a in answers.items() if k in path), (404, None))
        rg.api = api
        out = io.StringIO()
        try:
            with contextlib.redirect_stdout(out):
                rc = rg.cmd_ready("/x", "main", "a" * 40, token="t")
        finally:
            rg.api, rg.slug = saved_api, saved_slug
        self.assertEqual((rc, out.getvalue().splitlines()[0]), (1, "tests: failed (failure)"))

    def test_classic_and_ruleset_both_print_the_ruleset_list(self):
        base = {"/commits/main": (200, {"sha": "b" * 40}),
                "/check-runs": (200, {"check_runs": [{"name": "tests"}, {"name": "goal-tests"}]}),
                "/rules/branches/": (200, RULES)}
        rc, out = self.check({**base, "/protection": (200, {"required_status_checks": {"contexts": ["tests", "goal-tests"]}})})
        self.assertIn("required (ruleset): tests, goal-tests", out)
        rc, out = self.check({**base, "/protection": (200, {"required_status_checks": {"contexts": ["lint"]}})})
        self.assertIn("required (ruleset): tests, goal-tests", out)
        self.assertIn("required: lint", out)


class NewestEntryDecides(unittest.TestCase):
    """Spec review of GO-032 (C1): a newer success outranks an older pending status; the newest entry decides."""

    def ready_api(self, statuses, runs):
        saved_api, saved_slug = rg.api, rg.slug
        rg.slug = lambda repo: ("o", "r")
        answers = {"/rules/branches/": (200, [{"type": "required_status_checks", "parameters": {
                       "required_status_checks": [{"context": "tests"}]}}]),
                   "/check-runs": (200, {"check_runs": runs}), "/statuses": (200, statuses)}
        rg.api = lambda path, token, method="GET", body=None: next((a for k, a in answers.items() if k in path), (404, None))
        out = io.StringIO()
        try:
            with contextlib.redirect_stdout(out):
                rc = rg.cmd_ready("/x", "main", "a" * 40, token="t")
        finally:
            rg.api, rg.slug = saved_api, saved_slug
        return rc, out.getvalue().strip()

    def test_a_newer_success_status_outranks_an_older_pending_one(self):
        sts = [{"context": "tests", "state": "success", "updated_at": "2026-12-16T10:05:00Z"},
               {"context": "tests", "state": "pending", "updated_at": "2026-12-16T10:00:00Z"}]   # newest first, as the API lists them
        self.assertEqual(self.ready_api(sts, []), (0, "tests: passed"))

    def test_a_newer_pending_status_makes_it_pending(self):
        sts = [{"context": "tests", "state": "pending", "updated_at": "2026-12-16T10:05:00Z"},
               {"context": "tests", "state": "success", "updated_at": "2026-12-16T10:00:00Z"}]
        self.assertEqual(self.ready_api(sts, []), (1, "tests: pending"))


class EmptyRulesetFirst(unittest.TestCase):
    """Review 20261216-112038-6c0a5f0-k_9xnw01 F3: a ruleset that requires nothing answers before the checks are read."""

    def test_no_required_checks_wins_over_unreadable_checks(self):
        d = tempfile.mkdtemp()
        rf, cf = Path(d, "rules.json"), Path(d, "checks.json")
        rf.write_text(json.dumps([{"type": "non_fast_forward"}])); cf.write_text("{not json")
        r = subprocess.run([sys.executable, str(HERE / "repo_gates.py"), "ready", "--repo", d, "--branch", "main",
                            "--head", "a" * 40, "--rules", str(rf), "--checks", str(cf)], capture_output=True, text=True, timeout=60)
        self.assertEqual((r.returncode, r.stdout), (1, "no required checks on main\n"))


if __name__ == "__main__":
    unittest.main()
