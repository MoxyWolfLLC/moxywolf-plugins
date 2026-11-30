#!/usr/bin/env python3
"""XE-050: spec before plan, blocking clarifications, the complexity gate, and tests seen failing first."""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import check_ledger  # noqa: E402
import peer_review as pr  # noqa: E402
import spec_review as sr  # noqa: E402

OLD = "### OLD-001 – an item from before\n\n**Status:** done.\n\n1. it works\n"
GOOD = ("### NEW-001 – a new item\n\n**Status:** planned.\n\n**Spec:** Dorian gets a quicker answer because the "
        "council settles routine questions.\n\n**Complexity:** No future-proofing. Direct use: the decider "
        "council. Interfaces: none new.\n\n1. `tool.py` prints the answer\n")


def git(cwd, *a):
    return subprocess.run(["git", "-C", str(cwd), *a], check=True, capture_output=True, text=True).stdout.strip()


class Practices(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.repo = Path(self.tmp.name, "repo"); self.repo.mkdir()
        git(self.repo, "init", "-q", "-b", "build/x")
        git(self.repo, "config", "user.email", "t@t"); git(self.repo, "config", "user.name", "t")
        self.doc = self.repo / "DESIGN.md"

    def tearDown(self):
        self.tmp.cleanup()

    def write(self, *items):
        self.doc.write_text("# Design\n\n## Items and acceptance criteria\n\n" + "\n".join(items))

    def commit(self, msg="c"):
        git(self.repo, "add", "-A"); git(self.repo, "commit", "-q", "-m", msg)
        return git(self.repo, "rev-parse", "HEAD")

    def problem(self, item):
        return sr.practices_problem(self.doc, self.doc.read_text(), item)

    # ---- B: blocking clarifications ----
    def test_a_marker_blocks_check_and_a_quoted_one_does_not(self):
        self.write(OLD.replace("1. it works", "1. it works [NEEDS CLARIFICATION: which format?]"))
        ok, why = sr.check(self.doc, ["OLD-001"])
        self.assertFalse(ok)
        self.assertTrue(why.startswith("spec_review_open: OLD-001 has 1 open clarification(s)"), why)
        self.write(OLD.replace("1. it works", "1. it explains `[NEEDS CLARIFICATION: x]` markers"))
        self.assertIsNone(self.problem("OLD-001"))

    # ---- A and C: opt-in, legacy, paragraphs ----
    def test_a_doc_without_a_legacy_file_is_exempt(self):
        self.write(OLD, GOOD.replace("**Spec:**", "Spec:"))
        self.assertIsNone(self.problem("NEW-001"))

    def test_legacy_opts_in_once_and_exempts_what_it_lists(self):
        self.write(OLD); self.commit()
        self.assertEqual(sr.cmd_legacy(self.doc), 0)
        self.assertEqual(json.loads(sr.legacy_path(self.doc).read_text())["items"], ["OLD-001"])
        with self.assertRaises(sr.Refused):
            sr.cmd_legacy(self.doc)
        self.write(OLD, GOOD)
        self.assertIsNone(self.problem("OLD-001"))
        self.assertIsNone(self.problem("NEW-001"))

    def test_a_new_item_needs_both_paragraphs_and_a_spec_without_code(self):
        self.write(OLD); self.commit(); sr.cmd_legacy(self.doc)
        self.write(OLD, GOOD.replace("**Spec:**", "Spec:"))
        self.assertEqual(self.problem("NEW-001")[0], "spec_review_missing")
        self.assertIn("no **Spec:** paragraph", self.problem("NEW-001")[1])
        self.write(OLD, GOOD.replace("**Complexity:**", "Complexity:"))
        self.assertIn("no **Complexity:** paragraph", self.problem("NEW-001")[1])
        for leak in ("`plugins/x/tool.py`", "tool.py", "/gstack-build", "`ask_gate.RESERVED`"):
            with self.subTest(leak):
                self.write(OLD, GOOD.replace("Dorian gets", f"Dorian gets {leak} and"))
                self.assertIn("names a path or command", self.problem("NEW-001")[1])
        self.write(OLD, GOOD)
        self.assertIsNone(self.problem("NEW-001"))

    def test_regenerate_refuses_on_main_and_keeps_what_the_file_held(self):
        self.write(OLD); self.commit()
        git(self.repo, "branch", "main")
        sr.cmd_legacy(self.doc)
        git(self.repo, "checkout", "-q", "main")
        with self.assertRaises(sr.Refused):
            sr.cmd_legacy(self.doc, regenerate=True)

    # ---- D: tests seen failing first ----
    def packet(self, red_first=None, docs_only=False, items=("NEW-001",)):
        p = {"items": list(items), "repos": [{"path": str(self.repo), "head": git(self.repo, "rev-parse", "HEAD")}],
             "model_selection": {"booleans": {"docs_only": docs_only}}, "tests": {}}
        if red_first:
            p["tests"]["red_first"] = red_first
        return p

    def ledger(self, runs):
        root = self.repo / "review-root"      # review_root() wants a path inside a repository (EV-009)
        (self.repo / ".git" / "info" / "exclude").write_text("review-root/\n")
        f = check_ledger.ledger_path(str(self.repo), "build/x", root); f.parent.mkdir(parents=True, exist_ok=True)
        rid = check_ledger.repo_id(str(self.repo))
        f.write_text("".join(json.dumps(dict(r, repo=rid, identity={"cwd": ".", "argv": r.get("argv", ["t"])}))
                             + "\n" for r in runs))
        self.saved = getattr(self, "saved", pr.REVIEW_DIR)
        pr.REVIEW_DIR = type(self.saved)(root) if self.saved is not None else root   # read once at import

    def refused(self, packet):
        why = pr.red_first_gate(packet)
        self.assertIsNotNone(why)
        return why

    def test_red_first_is_required_and_checked(self):
        self.write(OLD); self.commit(); sr.cmd_legacy(self.doc)
        self.write(OLD, GOOD.replace("1. `tool", "2. the test\n1. `tool")); red = self.commit("tests")
        (self.repo / "tool.py").write_text("print(1)\n"); green = self.commit("code")
        try:
            self.assertIn("red_first_missing", str(self.refused(self.packet())))
            self.ledger([{"id": "r1", "head": red, "exit_code": 1}, {"id": "g1", "head": green, "exit_code": 0}])
            self.assertIsNone(pr.red_first_gate(self.packet("r1")))                # the valid one opens
            self.assertIn("red_first_unknown", str(self.refused(self.packet("nope"))))
            self.ledger([{"id": "r1", "head": red, "exit_code": 0}, {"id": "g1", "head": green, "exit_code": 0}])
            self.assertIn("red_first_not_red", str(self.refused(self.packet("r1"))))
            self.ledger([{"id": "r1", "head": green, "exit_code": 1}, {"id": "g1", "head": green, "exit_code": 0}])
            self.assertIn("red_first_at_reviewed_head", str(self.refused(self.packet("r1"))))
            git(self.repo, "checkout", "-q", "--orphan", "side"); (self.repo / "s").write_text("s"); side = self.commit("side")
            git(self.repo, "checkout", "-q", "build/x")
            self.ledger([{"id": "r1", "head": side, "exit_code": 1}, {"id": "g1", "head": green, "exit_code": 0}])
            self.assertIn("red_first_not_ancestor", str(self.refused(self.packet("r1"))))
            self.ledger([{"id": "r1", "head": red, "exit_code": 1}, {"id": "g1", "head": green, "exit_code": 0, "argv": ["other"]}])
            self.assertIn("red_first_no_green", str(self.refused(self.packet("r1"))))
            # exempt: docs-only, a legacy item, a goal item, a doc that hasn't opted in
            self.assertIsNone(pr.red_first_gate(self.packet(docs_only=True)))
            self.assertIsNone(pr.red_first_gate(self.packet(items=("OLD-001",))))
            self.assertIsNone(pr.red_first_gate(self.packet(items=("g1/1",))))
            sr.legacy_path(self.doc).unlink()
            self.assertIsNone(pr.red_first_gate(self.packet()))
        finally:
            pr.REVIEW_DIR = getattr(self, "saved", pr.REVIEW_DIR)


class DesignClarify(unittest.TestCase):
    def test_design_clarify_is_scored_by_the_ask_gate_rule(self):
        sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "council" / "scripts"))
        import decider_council as dc
        self.assertIs(dc.OUTCOME_RULES["design_clarify"], dc.OUTCOME_RULES["ask_gate"])


if __name__ == "__main__":
    unittest.main()
