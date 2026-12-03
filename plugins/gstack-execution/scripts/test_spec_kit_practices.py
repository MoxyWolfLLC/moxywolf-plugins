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
            # a red run filed on another branch's ledger doesn't count for this branch
            other = check_ledger.ledger_path(str(self.repo), "build/other", pr.review_root())
            other.write_text(json.dumps({"id": "r9", "repo": check_ledger.repo_id(str(self.repo)),
                                         "identity": {"cwd": ".", "argv": ["t"]}, "head": red, "exit_code": 1}) + "\n")
            self.assertIn("red_first_unknown", str(self.refused(self.packet("r9"))))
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


class ThroughCheck(unittest.TestCase):
    """Review bpwgqta3 F5: the practices through spec_review.check with a real (stub-transport) record."""
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
        self.doc = Path(self.tmp.name, "DESIGN.md")

    def check(self, body, item):
        self.doc.write_text("# Design\n\n## Items and acceptance criteria\n\n" + body)
        sr.seed_clean(self.doc, [item])
        return sr.check(self.doc, [item])

    def test_markers_paragraphs_and_quoted_labels(self):
        ok, why = self.check(OLD.replace("1. it works", "1. it works [NEEDS CLARIFICATION: which format?]"), "OLD-001")
        self.assertTrue(why.startswith("spec_review_open: OLD-001 has 1 open clarification"), why)
        self.assertTrue(self.check(OLD, "OLD-001")[0])                            # settled: passes
        self.doc.write_text("# Design\n\n## Items and acceptance criteria\n\n" + OLD)
        Path(sr.legacy_path(self.doc)).parent.mkdir(parents=True, exist_ok=True)
        sr.legacy_path(self.doc).write_text(json.dumps({"commit": None, "items": ["OLD-001"]}))
        self.assertTrue(self.check(OLD + "\n" + GOOD, "NEW-001")[0])               # both paragraphs: passes
        self.assertTrue(self.check(OLD, "OLD-001")[0])                            # legacy: passes without them
        quoted = GOOD.replace("**Spec:** Dorian", "Spec: Dorian").replace(
            "1. `tool.py` prints the answer", "1. Show `**Spec:**` and `**Complexity:**` labels")
        ok, why = self.check(OLD + "\n" + quoted, "NEW-001")
        self.assertTrue(why.startswith("spec_review_missing: NEW-001 has no **Spec:** paragraph"), why)
        ok, why = self.check(OLD + "\n" + GOOD.replace("Dorian gets", "Dorian runs `tool.py` and gets"), "NEW-001")
        self.assertIn("names a path or command", why)
        # review 95o0_z49 F2: a Windows path is a path
        for win in ("`C:\\Exports`", "C:\\Exports", "`exports\\daily`"):
            with self.subTest(win):
                ok, why = self.check(OLD + "\n" + GOOD.replace("Dorian gets", f"Dorian finds {win} and gets"), "NEW-001")
                self.assertIn("names a path or command", why)
        # review p8bhah08 F7: a continuation line that is all code still belongs to the Spec
        ok, why = self.check(OLD + "\n" + GOOD.replace("Dorian gets a quicker answer", "Dorian gets clearer results from\n`src/tool.py`, a quicker answer"), "NEW-001")
        self.assertIn("names a path or command", why)
        ok, why = self.check(OLD + "\n" + GOOD.replace("**Complexity:**", "Complexity:"), "NEW-001")
        self.assertTrue(why.startswith("spec_review_missing: NEW-001 has no **Complexity:** paragraph"), why)
        # round 2 F4: labels inside a fenced example are an example, not the item's paragraphs
        fenced = ("### NEW-001 – a new item\n\n**Status:** planned.\n\n```\n**Spec:** Example prose\n\n"
                  "**Complexity:** Example answers\n```\n\n1. it works\n")
        ok, why = self.check(OLD + "\n" + fenced, "NEW-001")
        self.assertTrue(why.startswith("spec_review_missing: NEW-001 has no **Spec:** paragraph"), why)
        # review p8bhah08 F2: labels inside a multi-line inline code span are an example too
        inline = ("### NEW-001 – a new item\n\n**Status:** planned.\n\nExample `\n**Spec:** Example only\n"
                  "**Complexity:** Example only\nend`\n\n1. it works\n")
        ok, why = self.check(OLD + "\n" + inline, "NEW-001")
        self.assertTrue(why.startswith("spec_review_missing: NEW-001 has no **Spec:** paragraph"), why)

    def test_a_whole_doc_check_blocks_on_a_marker(self):
        self.doc.write_text("# Plan\n\n1. one [NEEDS CLARIFICATION: which one?]\n")
        sr.seed_clean(self.doc)
        ok, why = sr.check(self.doc)
        self.assertTrue(why.startswith("spec_review_open: DESIGN.md has 1 open clarification"), why)
        self.doc.write_text("# Plan\n\n1. one, as `[NEEDS CLARIFICATION: x]` shows\n")
        sr.seed_clean(self.doc)
        self.assertTrue(sr.check(self.doc)[0])

    def test_review_iedpk484_edge_cases(self):
        # F2: a marker quoted with two backticks, or across a line, is a mention
        self.doc.write_text("# Plan\n\n1. one, as ``[NEEDS CLARIFICATION: x]`` shows, and `[NEEDS\nCLARIFICATION: y]`\n")
        sr.seed_clean(self.doc)
        self.assertTrue(sr.check(self.doc)[0], sr.check(self.doc)[1])
        # review t4268n0u F1: an escaped backtick doesn't open a span, so the marker after it stands
        self.doc.write_text("# Plan\n\n1. one \\` [NEEDS CLARIFICATION: which format?] `example`\n")
        sr.seed_clean(self.doc)
        self.assertTrue(sr.check(self.doc)[1].startswith("spec_review_open"), sr.check(self.doc)[1])
        # review p8bhah08 F1: a backslash inside a code span is literal, so `C:\` closes and the marker stands
        self.doc.write_text("# Plan\n\n1. `C:\\` [NEEDS CLARIFICATION: which format?] `example`\n")
        sr.seed_clean(self.doc)
        self.assertTrue(sr.check(self.doc)[1].startswith("spec_review_open"), sr.check(self.doc)[1])
        # review 95o0_z49 F1: a span never crosses a blank line, so a later paragraph's backtick doesn't close it
        self.doc.write_text("# Plan\n\n1. Describe a literal ` character.\n\n2. [NEEDS CLARIFICATION: which format?]\n\n3. Render `example`.\n")
        sr.seed_clean(self.doc)
        self.assertTrue(sr.check(self.doc)[1].startswith("spec_review_open"), sr.check(self.doc)[1])
        # review 95o0_z49 round 2 F1: adjacent list items, no blank line, can't pair backticks around a marker
        self.doc.write_text("# Plan\n\n1. Describe a literal ` character.\n2. [NEEDS CLARIFICATION: which format?]\n3. Render `example`.\n")
        sr.seed_clean(self.doc)
        self.assertTrue(sr.check(self.doc)[1].startswith("spec_review_open"), sr.check(self.doc)[1])
        # an unclosed backtick is text, and the marker after it stands
        self.assertEqual(sr.unquoted("a ` b [NEEDS CLARIFICATION: q]"), "a ` b [NEEDS CLARIFICATION: q]")
        # F3: a slash command after punctuation is still a command in a Spec
        sr.legacy_path(self.doc).parent.mkdir(parents=True, exist_ok=True)
        sr.legacy_path(self.doc).write_text(json.dumps({"commit": None, "items": ["OLD-001"]}))
        ok, why = self.check(OLD + "\n" + GOOD.replace("Dorian gets", "Dorian runs (/gstack-build) and gets"), "NEW-001")
        self.assertIn("names a path or command", why)
        self.assertTrue(self.check(OLD + "\n" + GOOD.replace("Dorian gets", "Dorian reads https://github.com/x and gets"), "NEW-001")[0])
        # F1: a whole-doc check of an opted-in doc holds every new item to the paragraphs
        self.doc.write_text("# Design\n\n## Items and acceptance criteria\n\n" + OLD + "\n" + GOOD.replace("**Complexity:**", "Complexity:"))
        sr.seed_clean(self.doc)
        ok, why = sr.check(self.doc)
        self.assertTrue(why.startswith("spec_review_missing: NEW-001 has no **Complexity:** paragraph"), why)

    def test_review_jtflv90x_bare_ids_count_as_items(self):
        self.doc.write_text("# D\n\n### R – an old one\n\n1. x\n\n| ID | Item |\n|---|---|\n| T-001 | y |\n")
        self.assertEqual(sr.item_ids(self.doc.read_text()), ["R", "T-001"])
        self.doc.write_text(self.doc.read_text() + "\n### S – a new one\n\n1. z\n")
        sr.legacy_path(self.doc).parent.mkdir(parents=True, exist_ok=True)
        sr.legacy_path(self.doc).write_text(json.dumps({"commit": None, "items": ["R", "T-001"]}))
        sr.seed_clean(self.doc)
        ok, why = sr.check(self.doc)
        self.assertTrue(why.startswith("spec_review_missing: S has no **Spec:** paragraph"), why)

    def test_the_prompt_names_the_complexity_contradiction(self):
        self.assertIn("A criterion of that item that breaks one of its own Complexity answers is a contradiction", sr.SYSTEM)


import test_governed_review as _tgr  # noqa: E402


class ThroughOpen(unittest.TestCase):
    """Review bpwgqta3 F5: `peer_review.py open`, the real dispatcher in a subprocess, never reaching a reviewer."""
    setUp, git, call = _tgr.GovernedReview.setUp, _tgr.GovernedReview.git, _tgr.GovernedReview.call

    def opened(self, items, red_first=None, docs_only=False):
        self.packet["items"] = items
        self.packet["model_selection"] = {"status": "checked", "mode": "shadow", "booleans": {"docs_only": docs_only}}
        self.packet["coverage"] = {"status": "checked", "criteria": [{"item": i, "criterion_no": 1, "declared": "fixture", "probability": 0.9} for i in items]}
        self.packet["tests"] = {"red_first": red_first} if red_first else {}
        self.packet_file.write_text(json.dumps(self.packet))
        return self.call("open", "--builder", "claude", "--packet", str(self.packet_file))

    def test_red_first_gates_a_new_item_and_exempts_the_rest(self):
        (self.repo / ".git" / "info" / "exclude").write_text("DESIGN.md\nreviews/\n")
        doc = self.repo / "DESIGN.md"
        doc.write_text("# Fixture\n\n## Goal\n\nChange the value.\n\n" + OLD.replace("OLD-001", "FX-001").replace("it works", "value is after"))
        sr.legacy_path(doc).parent.mkdir(parents=True, exist_ok=True)
        sr.legacy_path(doc).write_text(json.dumps({"commit": self.base, "items": ["FX-001"]}))
        doc.write_text(doc.read_text() + "\n" + GOOD.replace("NEW-001", "FX-002").replace("1. `tool.py` prints the answer", "1. value is after"))
        sr.seed_clean(doc, ["FX-001", "FX-002"])
        r = self.opened(["FX-001"]); self.assertEqual(r.returncode, 0, r.stderr)           # legacy: no red_first needed
        r = self.opened(["FX-002"], docs_only=True); self.assertEqual(r.returncode, 0, r.stderr)   # docs-only
        r = self.opened(["FX-002"])
        self.assertNotEqual(r.returncode, 0); self.assertIn("red_first_missing", r.stderr + r.stdout)
        # a red run at the base, a green run of the same command at the reviewed head: opens
        root = Path(self.env["GSTACK_PEER_REVIEW_DIR"])
        f = check_ledger.ledger_path(str(self.repo), check_ledger.branch_of(str(self.repo)) or "main", root)
        f.parent.mkdir(parents=True, exist_ok=True)
        rid = check_ledger.repo_id(str(self.repo)); ident = {"cwd": ".", "argv": ["python3", "t.py"]}
        f.write_text(json.dumps({"id": "r1", "repo": rid, "identity": ident, "head": self.base, "exit_code": 1}) + "\n"
                     + json.dumps({"id": "g1", "repo": rid, "identity": ident, "head": self.head, "exit_code": 0}) + "\n")
        r = self.opened(["FX-002"], red_first="r1"); self.assertEqual(r.returncode, 0, r.stderr)
        r = self.opened(["FX-002"], red_first="g1")
        self.assertNotEqual(r.returncode, 0); self.assertIn("red_first_not_red", r.stderr + r.stdout)
        # round 2 F5: a goal item opens without red_first (its plan has its own baseline)
        (self.repo / ".git" / "info" / "exclude").write_text("DESIGN.md\nreviews/\ngoals/\n")
        plan = self.repo / "goals" / "g1" / "PLAN.md"; plan.parent.mkdir(parents=True); plan.write_text("1. one\n")
        sr.seed_clean(plan)
        r = self.opened(["g1/1"]); self.assertEqual(r.returncode, 0, r.stderr)
        # a doc that hasn't opted in: the new item opens without red_first
        sr.legacy_path(doc).unlink()
        r = self.opened(["FX-002"]); self.assertEqual(r.returncode, 0, r.stderr)


if __name__ == "__main__":
    unittest.main()
