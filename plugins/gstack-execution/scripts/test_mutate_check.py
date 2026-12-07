#!/usr/bin/env python3
"""mutate_check.py fixes from the whole-goal review of goal 100x-ideas (XE-060)."""
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT = str(Path(__file__).resolve().parent / "mutate_check.py")


def repo_with(root, files):
    root = Path(root)
    for name, text in files.items():
        (root / name).write_text(text)
    for cmd in (["init", "-q"], ["add", "-A"], ["-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q", "-m", "x"]):
        subprocess.run(["git", *cmd], cwd=root, check=True, capture_output=True)


def mutate(cwd, *args):
    return subprocess.run([sys.executable, SCRIPT, "run", *args], cwd=cwd, capture_output=True, text=True)


class MutateCheckFixes(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name).resolve()

    def tearDown(self):
        self.tmp.cleanup()

    def test_dropping_an_operand_leaves_the_other_with_one_space(self):
        repo_with(self.root, {"subject.py": "def f(a, b):\n    return a and b\n"})
        r = mutate(self.root, "--file", "subject.py", "--lines", "2-2", "--", "true")
        lines = r.stdout.splitlines()
        self.assertIn("SURVIVED subject.py:2 drop-operand return a and b -> return b", lines, r.stdout + r.stderr)
        self.assertIn("SURVIVED subject.py:2 drop-operand return a and b -> return a", lines, r.stdout + r.stderr)

    def test_a_chain_across_lines_is_judged_per_removed_operand(self):
        src = "def f(a, b, c):\n    return (a and\n            b and\n            c)\n"
        repo_with(self.root, {"subject.py": src})
        r = mutate(self.root, "--file", "subject.py", "--lines", "2-2", "--", "true")
        drops = [l for l in r.stdout.splitlines() if " drop-operand " in l]
        self.assertEqual(len(drops), 1, r.stdout + r.stderr)   # only removing a lies wholly on line 2

    @unittest.skipIf(sys.version_info < (3, 12), "f-string interiors have no reliable positions before 3.12")
    def test_code_inside_an_fstring_is_edited(self):
        repo_with(self.root, {"subject.py": "def f(value):\n    return f'{value < 10}'\n"})
        r = mutate(self.root, "--file", "subject.py", "--lines", "2-2", "--", "true")
        self.assertIn(" compare ", r.stdout, r.stdout + r.stderr)

    def test_an_absolute_file_is_refused_and_left_alone(self):
        other = Path(tempfile.mkdtemp())
        try:
            target = other / "outside.py"
            target.write_text("VALUE = 1\n")
            repo_with(self.root, {"subject.py": "VALUE = 2\n"})
            r = mutate(self.root, "--file", str(target), "--lines", "1-1", "--", "true")
            self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
            self.assertEqual(target.read_text(), "VALUE = 1\n")
        finally:
            target.unlink(missing_ok=True)
            other.rmdir()

    def test_a_symlinked_subject_never_writes_its_target(self):
        other = Path(tempfile.mkdtemp())
        try:
            target = other / "original.py"
            target.write_text("VALUE = 1\n")
            os.symlink(target, self.root / "subject.py")
            repo_with(self.root, {"other.txt": "x\n"})
            mutate(self.root, "--file", "subject.py", "--lines", "1-1", "--", "true")
            self.assertEqual(target.read_text(), "VALUE = 1\n")
        finally:
            target.unlink(missing_ok=True)
            other.rmdir()

    def test_running_from_an_untracked_empty_folder(self):
        repo_with(self.root, {"subject.py": "VALUE = 1\n"})
        (self.root / "scratch").mkdir()
        r = mutate(self.root / "scratch", "--file", "subject.py", "--lines", "1-1", "--", "true")
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertNotIn("Traceback", r.stderr)


if __name__ == "__main__":
    unittest.main()
