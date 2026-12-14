"""XE-072: a rewrite is checked against the version before it, and nothing approved goes missing.

ponytail: synthetic documents shaped like the 2026-12-14 Gravity and Gates rewrite; the real one stays out.
"""
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
GUARD = HERE / "rewrite_guard.py"

IDEAS = ["Semantic gravity anchors meaning", "Ontology guided extraction",
         "Evidence sufficiency replaces retrieval", "Stop modeling everything",
         "Agentic applications need a semantic layer", "Knowledge graph health"]

BEFORE = "# Gravity and Gates\n\n" + "".join(
    f"## {idea}\n\n{idea} is one of Yu's six ideas. " + "Fanghua Yu explains why this matters for every source of facts. " * 6 + "\n\n"
    for idea in IDEAS) + "## Yu's material\n\n" + "Yu's playbook covers ledgers, layers and drift across models. " * 8 + "\n"

SKELETON = "# Gravity and Gates\n\nProblem 1 is moving facts. Problem 2 is drift. Problem 3 is fitness for use.\n"

MAP = "# Approved content map\n\n" + "".join(f"- {idea}\n" for idea in IDEAS) + "- Yu's playbook: ledgers and layers\n"

# The same content under new headings, in a new order.
RESTRUCTURED = "# Gravity and Gates\n\n## Problem 1\n\n" + "".join(
    f"### Idea {i + 1}\n\n{idea} is one of Yu's six ideas. " + "Fanghua Yu explains why this matters for every source of facts. " * 6 + "\n\n"
    for i, idea in enumerate(reversed(IDEAS))) + "## Background\n\n" + "Yu's playbook covers ledgers, layers and drift across models. " * 8 + "\n"


def run(*args):
    return subprocess.run([sys.executable, str(GUARD), *map(str, args)], capture_output=True, text=True)


class RewriteGuard(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp())
        self.before = self.dir / "before.md"
        self.before.write_text(BEFORE)
        self.map = self.dir / "map.md"
        self.map.write_text(MAP)

    def after(self, text):
        p = self.dir / "after.md"
        p.write_text(text)
        return p

    def test_skeleton_fails_on_the_map_and_on_length(self):
        r = run("check", self.before, self.after(SKELETON), "--map", self.map)
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        for idea in IDEAS:
            self.assertIn(idea, r.stdout)
        self.assertIn("shorter", r.stdout)

    def test_restructured_passes_and_lists_moved_headings(self):
        r = run("check", self.before, self.after(RESTRUCTURED), "--map", self.map)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("moved or renamed", r.stdout)
        self.assertIn("Yu's material", r.stdout)

    def test_missing_map_item_fails_even_at_full_length(self):
        text = RESTRUCTURED.replace("Stop modeling everything", "Model less") + "Padding words here. " * 40
        r = run("check", self.before, self.after(text), "--map", self.map)
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn("Stop modeling everything", r.stdout)

    def test_approved_trim_passes_and_prints_the_words(self):
        r = run("check", self.before, self.after(SKELETON), "--trim-approved", "Cut it to a one-paragraph summary")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("Cut it to a one-paragraph summary", r.stdout)

    def test_save_copies_exactly_and_refuses_a_taken_name(self):
        r = run("save", self.before)
        self.assertEqual(r.returncode, 0, r.stderr)
        copy = Path(r.stdout.strip())
        self.assertEqual(copy.parent, self.dir / "versions")
        self.assertTrue(copy.name.startswith("before (before rewrite "))
        self.assertEqual(copy.read_bytes(), self.before.read_bytes())
        again = run("save", self.before)
        if again.returncode == 0:  # the clock crossed a minute between the two saves; take the second as the first
            r, again = again, run("save", self.before)
        self.assertEqual(again.returncode, 2, again.stdout)

    def test_quotation_marks_around_a_kept_phrase_are_not_a_cut(self):
        before = self.after("The phrase semantic gravity anchors meaning.\n")
        quoted = self.dir / "quoted.md"
        quoted.write_text("The phrase ‘semantic gravity’ anchors meaning.\n")
        m = self.dir / "m.md"
        m.write_text("- Semantic gravity\n")
        r = run("check", before, quoted, "--map", m)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_a_wrapped_map_item_is_checked_whole(self):
        text = "Semantic gravity alone here and nothing else at all.\n"
        before = self.after(text)
        m = self.dir / "m.md"
        m.write_text("- Semantic gravity and\n  ontology guided extraction\n")
        r = run("check", before, before, "--map", m)
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn("ontology", r.stdout)

    def test_save_refuses_a_missing_file(self):
        self.assertEqual(run("save", self.dir / "nope.md").returncode, 2)


if __name__ == "__main__":
    unittest.main()
