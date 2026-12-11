#!/usr/bin/env python3
"""GO-028.7/8: spec review reads a goal's MAP.md. Stubbed transport, no network."""
import contextlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import spec_review as sr  # noqa: E402
from test_goal_new import MAP  # noqa: E402

PLAN = "# Plan\n\n1. Build the report\n   - it prints JSON\n"


def finding(dup=None):
    c = {"id": "C1", "requirements": ["1"], "scenario": "the report format isn't decided",
         "smallest_change": "decide it"}
    if dup:
        c["duplicate_of"] = dup
    return {"contradictions": [c], "ambiguities": []}


class SpecReviewReadsTheMap(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.g = Path(d.name, "goals", "g1")
        self.g.mkdir(parents=True)
        self.plan = self.g / "PLAN.md"
        self.plan.write_text(PLAN)

    def run_review(self, body, with_map=True):
        if with_map:
            (self.g / "MAP.md").write_text(MAP)
        stub = sr.stub_post(body)
        with contextlib.redirect_stdout(io.StringIO()):
            rc = sr.cmd_run(self.plan, post=stub)
        return rc, stub.seen[0]["messages"][0]["content"]

    def record(self):
        return json.loads(sr.record_path(self.plan, "all").read_text())

    def test_the_maps_decisions_and_fog_are_in_the_scope_sent(self):
        _, sent = self.run_review({"contradictions": [], "ambiguities": []})
        self.assertIn("<map>", sent)
        self.assertIn("T1: the report is JSON.", sent)
        self.assertIn("F1: how often it retries.", sent)
        self.assertNotIn("Try the parser", sent, "tickets aren't sent")

    def test_a_restated_decision_is_a_duplicate_and_check_passes(self):
        rc, _ = self.run_review(finding("T1"))
        rec = self.record()
        self.assertEqual(rc, 0)
        self.assertEqual(rec["contradictions"], [])
        self.assertEqual([c["id"] for c in rec["duplicates"]], ["C1"])
        ok, why = sr.check(self.plan)
        self.assertTrue(ok, why)
        self.assertIn("duplicate", why)

    def test_a_duplicate_of_an_id_not_in_the_map_stays_a_contradiction(self):
        rc, _ = self.run_review(finding("T9"))
        self.assertEqual(rc, 2)
        self.assertEqual([c["id"] for c in self.record()["contradictions"]], ["C1"])
        ok, why = sr.check(self.plan)
        self.assertFalse(ok)
        self.assertTrue(why.startswith("spec_review_open"), why)

    def test_a_failing_check_still_lists_the_duplicates(self):
        # review x7byekp7 F1: a duplicate beside an open contradiction is still listed
        body = finding("T1")
        body["contradictions"].append({"id": "C2", "requirements": ["1"], "scenario": "a real clash",
                                       "smallest_change": "fix it"})
        rc, _ = self.run_review(body)
        self.assertEqual(rc, 2)
        ok, why = sr.check(self.plan)
        self.assertFalse(ok)
        self.assertIn("C2", why)
        self.assertIn("C1 duplicate of T1", why)

    def test_an_edited_map_makes_the_record_stale(self):
        self.run_review({"contradictions": [], "ambiguities": []})
        self.assertTrue(sr.check(self.plan)[0])
        m = self.g / "MAP.md"
        m.write_text(m.read_text().replace("the report is JSON.", "the report is YAML."))
        ok, why = sr.check(self.plan)
        self.assertFalse(ok)
        self.assertTrue(why.startswith("spec_review_stale"), why)

    def test_no_map_leaves_the_scope_as_it_was(self):
        _, sent = self.run_review({"contradictions": [], "ambiguities": []}, with_map=False)
        self.assertEqual(sent, f"{sr.ADVISOR_STEER}\n\n<plan>\n{sr.scope(PLAN)[1]}</plan>")
        self.assertNotIn("duplicates", self.record())


if __name__ == "__main__":
    unittest.main()
