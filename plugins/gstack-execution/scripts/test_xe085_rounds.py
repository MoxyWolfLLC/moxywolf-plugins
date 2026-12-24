#!/usr/bin/env python3
"""XE-085: a review out of rounds goes on without a question, up to nine rounds on one change."""
import io
import json
import sys
import tempfile
import unittest
from argparse import Namespace
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import peer_review as pr  # noqa: E402
from test_xe049_review import Repo  # noqa: E402

FINDING = {"id": "F1", "severity": "blocking", "file": "a.py", "line": 2, "what": "f drops zero", "evidence": "a.py:2"}


class RoundsPerChange(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp(prefix="xe085-"))
        patch = mock.patch.object(pr, "REVIEW_DIR", self.root)
        patch.start()
        self.addCleanup(patch.stop)
        self.r = Repo()
        self.head = self.r.commit("one", {"a.py": "def f(x):\n    return 1\n"})

    def repos(self, head=None, base=None):
        return [{"path": str(self.r.d), "base": base or self.r.base, "head": head or self.head}]

    def review(self, rid, head, rounds, sync=0, outcome="rounds_exhausted", last=None):
        d = self.root / rid
        d.mkdir()
        (d / "packet.json").write_text(json.dumps({"repos": self.repos(head)}))
        (d / "state.json").write_text(json.dumps({"rounds_used": rounds, "max_rounds": 3, "sync_rounds": sync, "outcome": outcome,
                                                  "heads": [[head]], "adjudicated_round": rounds}))
        for n in range(1, rounds + 1):
            (d / f"round-{n}.json").write_text(json.dumps({"outcome": last or outcome, "findings": [FINDING]}))

    def refusal(self, repos):
        err = io.StringIO()
        with redirect_stderr(err), self.assertRaises(SystemExit) as e:
            pr.refuse_past_round_limit(repos)
        self.assertEqual(e.exception.code, 2)
        return err.getvalue()

    def test_eight_rounds_go_on_and_nine_stop_naming_what_is_open(self):
        self.review("1", self.head, 3)
        self.review("2", self.head, 3)
        self.review("3", self.head, 2)
        later = self.repos(self.r.commit("two", {"a.py": "def f(x):\n    return 2\n"}))
        pr.refuse_past_round_limit(later)
        self.review("4", later[0]["head"], 1)
        said = self.refusal(later)
        self.assertIn("4 F1: f drops zero", said)
        self.assertIn("9 review rounds", said)
        self.assertIn("Don't ask the owner for another round", said)

    def test_another_change_and_what_the_base_already_holds_do_not_count(self):
        self.review("1", self.head, 9)
        pr.refuse_past_round_limit(self.repos(self.r.commit("next", {"b.py": "1\n"}), base=self.head))
        self.r.sh("checkout", "-q", "-b", "other", self.r.base)
        pr.refuse_past_round_limit(self.repos(self.r.commit("other", {"c.py": "1\n"})))

    def test_a_sync_round_and_a_round_no_reviewer_ran_do_not_count(self):
        self.review("1", self.head, 9, sync=1)
        pr.refuse_past_round_limit(self.repos())
        self.review("2", self.head, 2, last="review_unavailable")
        pr.refuse_past_round_limit(self.repos())

    def test_a_record_that_cannot_be_read_is_named_and_the_rest_still_count(self):
        (self.root / "0").mkdir()
        (self.root / "0" / "state.json").write_text("{")
        self.review("1", self.head, 9)
        self.assertIn("could not read review 0", self.refusal(self.repos()))

    def test_round_refuses_before_it_runs_a_reviewer(self):
        self.review("1", self.head, 8)
        self.review("2", self.head, 1, outcome="blocking_findings")
        packet = {"repos": self.repos()}
        err = io.StringIO()
        with mock.patch.object(pr, "effective_packet", return_value=packet), redirect_stderr(err), \
                redirect_stdout(io.StringIO()), self.assertRaises(SystemExit) as e:
            pr.cmd_round(Namespace(review_id="2", head=[], sync=False))
        self.assertEqual(e.exception.code, 2)
        self.assertIn("9 review rounds", err.getvalue())
        self.assertFalse((self.root / "2" / "round-2.json").exists())

    def test_open_refuses_before_it_makes_a_review(self):
        self.review("1", self.head, 9)
        packet = self.root.parent / f"{self.root.name}.json"
        packet.write_text("{}")
        self.addCleanup(packet.unlink)
        err = io.StringIO()
        with mock.patch.object(pr, "gate_packet"), mock.patch.object(pr, "load_packet", return_value={"repos": self.repos()}), \
                redirect_stderr(err), self.assertRaises(SystemExit) as e:
            pr.cmd_open(Namespace(packet=str(packet), builder="claude", max_rounds=2, timeout=30))
        self.assertEqual(e.exception.code, 2)
        self.assertIn("9 review rounds", err.getvalue())
        self.assertEqual([p.name for p in self.root.iterdir()], ["1"])


class NothingTellsTheAgentToAsk(unittest.TestCase):
    def test_no_instruction_still_asks_when_rounds_run_out(self):
        plugin = HERE.parent
        for name in ("commands/gstack-build.md", "commands/gstack-peer-review.md", "commands/gstack-goal.md", "commands/gstack-ship.md",
                     "skills/gstack-execution/references/peer-review-contract.md", "scripts/peer_review.py"):
            text = (plugin / name).read_text()
            for old in ("fix and run one more round, merge as it stands, or stop", "ask Dorian: fix, merge as it stands",
                        "present it to the user as the exact disagreement", "blocks: present the escalation and stop", "Three blocking review rounds on one item escalate",
                        "ran out with a blocker open: ask the Release Owner"):
                self.assertNotIn(old, text, name)


if __name__ == "__main__":
    unittest.main()
