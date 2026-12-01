"""FF-001.6: board-deck-builder's deck lint reports each rule a broken fixture deck breaks, and passes a
clean one. Rules borrowed as method from Jakeschincariol/seed-skill's seed-deck (MIT)."""
import importlib.util
import os
import subprocess
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPT = os.path.join(os.path.dirname(HERE), "skills", "board-deck-builder", "scripts", "deck_lint.py")
FIX = os.path.join(HERE, "fixtures")

spec = importlib.util.spec_from_file_location("deck_lint", SCRIPT)
deck_lint = importlib.util.module_from_spec(spec)
spec.loader.exec_module(deck_lint)


def run(case):
    d = os.path.join(FIX, case)
    return subprocess.run([sys.executable, SCRIPT, os.path.join(d, "slides.json"), os.path.join(d, "data.json"),
                           "--source", os.path.join(d, "liveplan.json")], capture_output=True, text=True)


class DeckLint(unittest.TestCase):
    def test_clean_deck_passes(self):
        r = run("clean")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_broken_deck_reports_each_rule(self):
        r = run("broken")
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        for rule in ("words", "trace", "funds", "cross-file"):
            self.assertIn(f"[{rule}]", r.stdout, rule)
        self.assertIn("$2.0M", r.stdout)
        self.assertIn("financials.cash", r.stdout)

    def test_title_numbers_and_small_counts_trace(self):
        slides = [{"title": "Revenue $9M", "body": "9 customers in 2026."}]
        found = [m for _, m in deck_lint.lint(slides, {})]
        for n in ("$9M", "9 ", "2026"):
            self.assertTrue(any(n.strip() in m for m in found), (n, found))
        self.assertEqual(len(found), 3)

    def test_rounded_numbers_trace(self):
        data = {"tam": 8520000000, "price": 2.225, "share": 23.9, "year": 2026}
        slides = [{"title": "Market", "body": "TAM $8.5B. Price $2.23. Up 23.9% in 2026."}]
        self.assertEqual(deck_lint.lint(slides, data), [])


if __name__ == "__main__":
    unittest.main()
