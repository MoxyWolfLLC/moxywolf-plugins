#!/usr/bin/env python3
"""XE-092: a test run through the ledger gets no GSTACK_* setting of this machine's, and a review isn't opened from
scripts that main has moved past."""
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import check_ledger as cl  # noqa: E402
import peer_review as pr  # noqa: E402


class SuiteEnvironment(unittest.TestCase):
    SEEN = "import os; print(sorted(k for k in os.environ if k.startswith('GSTACK_')))\n"

    def ran(self, name):
        with tempfile.TemporaryDirectory() as t, mock.patch.dict(
                os.environ, GSTACK_REVIEWER="aigateway-gemini", GSTACK_PEER_REVIEW_DIR=t):
            Path(t, name).write_text(self.SEEN)
            with open(Path(t, "out"), "wb") as out:
                self.assertEqual(cl._run_teed([sys.executable, str(Path(t, name))], out), 0)
            return Path(t, "out").read_text()

    def test_a_test_run_sees_only_the_review_folder(self):
        for name in ("run_all_tests.py", "test_corrections.py", "test_env-check.v2.py"):
            self.assertEqual(self.ran(name).strip(), "['GSTACK_PEER_REVIEW_DIR']", name)

    def test_any_other_command_keeps_its_settings(self):
        for name in ("coverage.py", "latest_test_.py"):
            self.assertIn("GSTACK_REVIEWER", self.ran(name), name)


class BehindMain(unittest.TestCase):
    def setUp(self):
        self.t = tempfile.TemporaryDirectory()
        self.addCleanup(self.t.cleanup)
        self.main, self.old = Path(self.t.name, "main"), Path(self.t.name, "old")
        self.git(None, "init", "-q", "-b", "main", str(self.main))
        (self.main / "scripts").mkdir()
        shutil.copy2(HERE / "peer_review.py", self.main / "scripts/peer_review.py")
        self.commit("one")
        self.git(None, "clone", "-q", str(self.main), str(self.old))

    def git(self, repo, *a):
        subprocess.run(["git", *(["-C", str(repo)] if repo else []), "-c", "user.name=t", "-c", "user.email=t@example.com", *a],
                       check=True, capture_output=True)

    def commit(self, text, path="scripts/other.py"):
        (self.main / path).write_text(text)
        self.git(self.main, "add", "-A")
        self.git(self.main, "commit", "-qm", text)

    def test_only_a_missing_change_to_the_scripts_counts(self):
        self.assertEqual(pr.behind_main(self.old / "scripts"), 0)
        self.commit("elsewhere", "README.md")
        self.assertEqual(pr.behind_main(self.old / "scripts"), 0)
        self.commit("two")   # the old checkout hasn't fetched it
        self.assertEqual(pr.behind_main(self.old / "scripts"), 1)
        self.git(self.old, "pull", "-q", "--ff-only")
        self.assertEqual(pr.behind_main(self.old / "scripts"), 0)

    def test_a_checkout_of_one_branch_still_sees_main(self):
        self.git(self.main, "branch", "feature")
        one = Path(self.t.name, "one")
        self.git(None, "clone", "-q", "--single-branch", "--branch", "feature", str(self.main), str(one))
        self.commit("two")
        self.assertEqual(pr.behind_main(one / "scripts"), 1)
        shutil.rmtree(self.main)   # offline: main as last fetched
        self.assertEqual(pr.behind_main(one / "scripts"), 1)

    def test_an_installed_copy_has_no_main_to_be_behind(self):
        with tempfile.TemporaryDirectory() as t:
            shutil.copy2(HERE / "peer_review.py", t)
            self.assertEqual(pr.behind_main(Path(t)), 0)

    def test_open_refuses_and_reads_no_packet(self):
        with mock.patch.object(pr, "behind_main", return_value=3), \
                mock.patch.object(pr, "cmd_open") as opened, \
                mock.patch.dict(os.environ, GITHUB_ACTIONS=""), \
                mock.patch.object(sys, "argv", ["peer_review.py", "open", "--builder", "claude", "--packet", "p.json"]):
            with self.assertRaises(SystemExit) as e:
                pr.main()
        self.assertIn("3 commits behind main", str(e.exception))
        opened.assert_not_called()


if __name__ == "__main__":
    unittest.main()
