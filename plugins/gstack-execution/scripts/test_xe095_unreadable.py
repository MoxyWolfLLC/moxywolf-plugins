#!/usr/bin/env python3
"""XE-095: a side note may name no criterion, the surface names only files it holds, and a change's first two
unreadable rounds don't count toward its nine."""
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import test_xe085_rounds as xe085
from test_xe085_rounds import pr

PACKET = {"acceptance_criteria": ["f(1) == 2"]}


def finding(**kw):
    return dict({"id": "F1", "severity": "separate", "file": "a.py", "line": 2, "what": "w", "evidence": "e",
                 "criterion": "", "fix": "x", "category": "general"}, **kw)


def answer(*findings):
    blocked = any(f["severity"] == "blocking" for f in findings)
    return {"verdict": "blocking_findings" if blocked else "no_blocking_findings",
            "acceptance": [{"criterion": "f(1) == 2", "met": True, "evidence": "a.py:2"}],
            "findings": list(findings), "blocker_resolutions": []}


def read(*findings):
    return pr.validate(json.dumps(answer(*findings)), PACKET)


class EmptyCriterion(unittest.TestCase):
    def refused(self, *findings):
        with self.assertRaises(pr.ReviewError) as e:
            read(*findings)
        self.assertEqual(e.exception.outcome, "malformed_output")

    def test_a_side_note_may_name_no_criterion(self):
        for severity in ("separate", "follow_up"):
            self.assertEqual(read(finding(severity=severity))["verdict"], "no_blocking_findings")

    def test_a_blocker_must_name_one_and_every_other_field_stays_required(self):
        self.refused(finding(severity="blocking"))
        self.refused(finding(severity="blocking", criterion="  "))
        self.refused(finding(criterion=None))
        self.refused({k: v for k, v in finding().items() if k != "criterion"})
        for field in ("what", "evidence", "fix", "file"):
            self.refused(finding(**{field: ""}))

    def test_a_note_raised_to_blocking_takes_the_blockers_criterion_in_either_order(self):
        note, blocker = answer(finding()), answer(finding(severity="blocking", criterion="f(1) == 2"))
        for outs in ((note, blocker), (blocker, note)):
            outs = [pr.validate(json.dumps(o), PACKET) for o in outs]
            for merge in (pr.combine_reviews, pr.merge_lane_outputs):
                merged = pr.validate(json.dumps(merge(outs)), PACKET)
                self.assertEqual([(f["severity"], f["criterion"]) for f in merged["findings"]], [("blocking", "f(1) == 2")])


class FindingId(unittest.TestCase):
    def test_the_rule_stands_and_the_reviewer_is_told_it(self):
        read(finding(id="a" * 16))
        with self.assertRaises(pr.ReviewError):
            read(finding(id="a" * 17))
        for schema in (pr.OUTPUT_SCHEMA, pr.STRICT_SCHEMA):
            self.assertEqual(schema["properties"]["findings"]["items"]["properties"]["id"]["pattern"], pr.FINDING_ID.pattern)
        told = pr.contract_sections()
        self.assertIn("1 to 16 characters", told)
        self.assertIn("may be empty when a finding that isn't blocking bears on no criterion", told)


class SurfaceNamesWhatItHolds(unittest.TestCase):
    def surface(self, unknowns):
        r = xe085.Repo()
        head = r.commit("one", {"a.py": "def f(x):\n    return 1\n"})
        with mock.patch.object(pr, "REVIEW_DIR", Path(tempfile.mkdtemp(prefix="xe095-"))):
            surf, _ = pr.build_surface([{"path": str(r.d), "base": r.base, "head": head}], Path(tempfile.mkdtemp()),
                                       unknowns_open=unknowns, review_id="mine")
        return (surf / "SURFACE.md").read_text(), (surf / pr.UNKNOWNS_FILE).exists()

    def unknown(self, review):
        return {"id": "u1", "revision": 1, "needs": "repository", "question": "q?", "review": review, "raised_by": f"{review} round 1"}

    def test_the_file_is_named_exactly_when_it_is_there(self):
        for unknowns, held in ((None, False), ([], False), ([self.unknown("other")], False),
                               ([self.unknown("mine")], True), ([self.unknown("mine"), self.unknown("other")], True)):
            text, exists = self.surface(unknowns)
            self.assertEqual((exists, pr.UNKNOWNS_FILE in text), (held, held), unknowns)

    def test_another_reviews_questions_are_counted_and_not_handed_over(self):
        text, _ = self.surface([self.unknown("other")])
        self.assertIn("1 from review other", text)
        self.assertIn("nothing here for you to settle", text)
        self.assertNotIn("q?", text)


class UnreadableRounds(xe085.RoundsPerChange):
    """Runs XE-085's own tests too: none of them changes."""

    def test_the_first_two_do_not_count_and_the_third_does(self):
        self.review("1", self.head, 8)
        for n, outcome in enumerate(("malformed_output", "output_truncated")):
            self.review(f"2{n}", self.head, 1, outcome=outcome)
            pr.refuse_past_round_limit(self.repos())
        self.review("3", self.head, 1, outcome="empty_output")
        said = self.refusal(self.repos())
        self.assertIn("9 review rounds", said)
        self.assertIn("2 more", said)

    def test_nine_read_rounds_stop_whatever_else_was_unreadable(self):
        self.review("1", self.head, 9)
        self.review("2", self.head, 1, outcome="malformed_output")
        self.assertIn("9 review rounds", self.refusal(self.repos()))

    def test_a_new_head_does_not_renew_the_two(self):
        self.review("1", self.head, 1, outcome="malformed_output")
        self.review("2", self.head, 1, outcome="malformed_output")
        later = self.repos(self.r.commit("two", {"a.py": "def f(x):\n    return 2\n"}))
        self.review("3", later[0]["head"], 1, outcome="malformed_output")
        self.review("4", later[0]["head"], 7)
        pr.refuse_past_round_limit(later)
        self.review("5", later[0]["head"], 1)
        self.refusal(later)

    def test_an_unreadable_sync_round_is_left_out_once(self):
        self.review("1", self.head, 2, sync=1, outcome="malformed_output")
        (self.root / "1" / "round-1.json").write_text(json.dumps({"outcome": "no_blocking_findings", "findings": []}))
        self.review("2", self.head, 7)
        pr.refuse_past_round_limit(self.repos())   # 1 read + 7
        self.review("3", self.head, 1)
        self.refusal(self.repos())                 # 9 read: the sync round took nothing off
        self.assertNotIn("more", self.refusal(self.repos()).split("Open in")[0])

    def test_a_change_with_unreadable_rounds_still_needs_a_passing_review(self):
        self.review("1", self.head, 1, outcome="malformed_output")
        with mock.patch.object(pr, "load_packet", return_value={"repos": self.repos()}), \
                mock.patch.object(pr, "effective_packet", return_value={"repos": self.repos()}), \
                self.assertRaises(pr.ReviewError) as e:
            pr.passing_review(self.root / "1")
        self.assertIn("review has not passed", str(e.exception))


if __name__ == "__main__":
    unittest.main()
