#!/usr/bin/env python3
"""XE-096: a finding that only says the surface lacked a file stops holding a wide release once a later passing
round's records show every reviewer read the whole file and closed the question about it."""
import contextlib
import copy
import io
import json
import os
import unittest

import test_evidence_links as links
from test_evidence_links import pr
import unknowns

C4 = "XX-001.4. `lib/helper.py` keeps f(1) == 2, as criterion 5 says."
C40 = "XX-001.40. Something else holds."
WHOLE = {"path": "dependencies/0-repo/lib/helper.py", "sent": True, "chars": 20}


class AnsweredGap(unittest.TestCase):
    sh, write, ns = links.LinkTests.sh, links.LinkTests.write, links.LinkTests.ns
    open_review = links.LinkTests.open_review

    def setUp(self):
        links.LinkTests.setUp(self)
        self.commit("lib/helper.py", "def helped():\n    return 1\n")
        self.packet["acceptance_criteria"] = [C4, C40]
        self.packet["repos"][0]["head"] = self.sh("rev-parse", "HEAD")
        self.pfile.write_text(json.dumps(self.packet))

    def commit(self, name, text):
        p = self.repo / name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text)
        self.sh("add", "."); self.sh("commit", "-qm", name)

    def round(self, rid, payload, head=()):
        os.environ["GSTACK_PEER_REVIEW_FAKE_CMD"] = "cat " + str(self.tmp / "reply.json")
        (self.tmp / "reply.json").write_text(json.dumps(payload))
        try:
            return pr.cmd_round(self.ns(review_id=rid, head=list(head)))
        finally:
            os.environ.pop("GSTACK_PEER_REVIEW_FAKE_CMD", None)

    def reviewed(self, question="Does helper.helped keep the rule?", file="lib/helper.py", criterion="XX-001.4",
                 path=WHOLE["path"]):
        """A real two-round review: round 1 lacks a file and asks about it, round 2 passes. The reads are then
        written the way a real round records them, since a fake reviewer reads nothing."""
        met = [{"criterion": c, "met": True, "evidence": "a.py:2"} for c in (C4, C40)]
        gap = {"id": "F2", "severity": "separate", "file": file, "line": 0, "what": "helper is absent from the surface",
               "evidence": "not supplied", "criterion": criterion, "fix": "supply it"}
        rid = self.open_review()
        self.assertEqual(self.round(rid, {
            "verdict": "blocking_findings", "acceptance": met, "blocker_resolutions": [],
            "findings": [dict(links.BLOCKING["findings"][0], criterion=C4), gap],
            "unknowns": [{"question": question, "needs": "repository", "criterion": C4}]}), "blocking_findings")
        self.write(f"def f(x):\n    return x + 1  # {rid}\n"); self.sh("commit", "-qam", "fix")
        pr.cmd_disposition(self.ns(review_id=rid, items=["F1=fixed"]))
        self.assertEqual(self.round(rid, {
            "verdict": "no_blocking_findings", "acceptance": met, "findings": [],
            "blocker_resolutions": [{"id": "F1", "resolved": True, "evidence": "a.py:2"}]},
            head=[f"{self.repo}={self.sh('rev-parse', 'HEAD')}"]), "fixes_verified")
        self.d = pr.rdir(rid)
        self.edit(2, lambda r: r.update(
            examined={"read_tracking": "available", "examined": ["CHANGE.diff", path],
                      "examined_count": 2, "offered_count": 9},
            reviewers=[{"tool": "codex", "family": "gpt", "reasons": ["base"]},
                       {"tool": "aigateway-gemini", "family": "gemini", "reasons": ["risky"],
                        "examined": {"read_tracking": "not_applicable", "sent": {"files": [dict(WHOLE, path=path)]}}}]))
        (self.d / "round-2-raw-2.txt").write_text((self.d / "round-2-raw-1.txt").read_text())   # one answer per reviewer
        return rid

    def edit(self, n, change):
        rec = pr.load(self.d, f"round-{n}.json")
        change(rec)
        (self.d / f"round-{n}.json").write_text(json.dumps(rec))

    def holds(self):
        report = pr.verify_links(self.d)
        self.assertEqual(report["outcome"], "links_unverifiable")   # criterion 5: never reported as checked
        self.assertTrue(any(c["link"].startswith("round 1 F2 ->") and not c["ok"] for c in report["checks"]))
        held = pr.wide_links_hold(report)
        self.assertEqual(held, bool(report.get("answered")))
        return held

    def refused_after(self, n, change):
        before = (self.d / f"round-{n}.json").read_text()
        self.edit(n, change)
        self.assertFalse(self.holds())
        (self.d / f"round-{n}.json").write_text(before)

    def test_a_gap_a_later_round_read_in_full_and_settled_stops_holding(self):
        self.reviewed()
        self.assertTrue(self.holds())
        q = unknowns.current(self.repo, root=pr.review_root())[0]["id"]
        self.assertEqual(pr.verify_links(self.d)["answered"], [{
            "link": "round 1 F2 -> lib/helper.py:0", "round": 1, "finding": "F2", "file": "lib/helper.py",
            "repo": str(self.repo), "answered_by_round": 2, "surface_path": ["dependencies/0-repo/lib/helper.py"], "question": q}])

    def test_any_other_unverifiable_or_stale_check_still_holds(self):
        self.reviewed()
        report = pr.verify_links(self.d)
        other = {"link": "round 1 F9 -> lib/other.py:0", "ok": False, "detail": "", "kind": "unverifiable"}
        self.assertTrue(pr.wide_links_hold(report))
        self.assertFalse(pr.wide_links_hold(dict(report, checks=report["checks"] + [other])))
        self.assertFalse(pr.wide_links_hold(dict(report, outcome="stale_link")))
        altered = [dict(c, kind="link") if not c["ok"] else c for c in report["checks"]]
        self.assertFalse(pr.wide_links_hold(dict(report, checks=altered)))

    def test_every_reviewer_must_have_read_the_whole_file(self):
        self.reviewed()
        self.assertTrue(self.holds())
        second = lambda r: r["reviewers"][1]["examined"]["sent"]["files"][0]
        for change in (
                lambda r: r["examined"].update(examined=["CHANGE.diff"]),
                lambda r: r["examined"].update(read_tracking="unavailable"),
                lambda r: r.update(examined={}),
                lambda r: r.pop("reviewers"),
                lambda r: r.update(reviewers=[]),
                lambda r: r["reviewers"][1].pop("examined"),
                lambda r: second(r).update(sent=False),
                lambda r: second(r).update({"as": "diff_hunks", "whole_chars": 9}),   # sent, but not whole
                lambda r: second(r).update(path="evidence/ledger-0123456789ab.log"),
                lambda r: second(r).update(path="dependencies/1-repo/lib/helper.py")):
            self.refused_after(2, change)
        self.edit(2, lambda r: r.update(examined={"read_tracking": "not_applicable"}, sent={"files": [dict(WHOLE)]}))
        self.assertTrue(self.holds())   # a first reviewer that is sent text

    def test_a_reviewers_answer_cannot_write_its_own_reading_record(self):
        rid = self.reviewed()
        whole = {"read_tracking": "available", "examined": ["dependencies/0-repo/lib/helper.py"]}
        for k in (1, 2):   # each answer as it was stored before anything read it, which no answer could overwrite
            raw = self.d / f"round-2-raw-{k}.txt"
            clean = raw.read_text()
            for forged in ({"examined": whole}, {"sent": {"files": [dict(WHOLE)]}}, {"reviewers": [{"tool": "codex"}]},
                           {"examined": whole, "raw": clean}):
                raw.write_text(json.dumps(dict(json.loads(clean), **forged)))
                self.assertFalse(self.holds(), forged)
            raw.write_text("no answer here")
            self.assertFalse(self.holds())
            raw.unlink()
            self.assertFalse(self.holds())
            raw.write_text("Here is my review:\n```json\n" + clean + "\n```\n")   # read the way a round reads it
            self.assertTrue(self.holds())
            raw.write_text(clean)
        # and at the source: a round keeps its own record of the reads, the roster and the repositories
        reply = dict(json.loads(pr.load(self.d, "round-2.json")["raw"]), blocker_resolutions=[], examined=whole,
                     sent={"files": [dict(WHOLE)]}, reviewers=[], repos=[], reviewer="nobody", unknowns_settled=["x"])
        rid = self.open_review()
        self.assertEqual(self.round(rid, reply), "no_blocking_findings")
        rec = pr.load(pr.rdir(rid), "round-1.json")
        self.assertEqual(rec["examined"]["read_tracking"], "not_applicable")
        self.assertNotIn("sent", rec)
        self.assertEqual((len(rec["reviewers"]), len(rec["repos"]), rec["reviewer"]), (1, 1, rec["reviewers"][0]["tool"]))
        self.assertEqual(rec["unknowns_settled"], [])

    def test_a_round_run_in_lanes_never_counts(self):
        self.reviewed()   # copying the surface for a lane can mark a file opened that no reviewer opened
        self.assertTrue(self.holds())
        self.refused_after(2, lambda r: r.update(lanes=[{"lane": 1}]))

    def test_every_entry_in_the_roster_names_its_reviewer(self):
        self.reviewed()
        self.assertTrue(self.holds())
        for roster in ([{}], [None], [{"tool": ""}], [{"tool": "aigateway-gemini"}], {"tool": "codex"}, "codex"):
            self.refused_after(2, lambda r: r.update(reviewers=roster))
        self.refused_after(2, lambda r: r["reviewers"][1].pop("tool"))
        self.refused_after(2, lambda r: r["reviewers"][1].update(tool="codex"))

    def test_the_answering_round_must_have_passed_on_the_same_repositories(self):
        self.reviewed()
        self.assertTrue(self.holds())
        for change in (lambda r: r.update(outcome="blocking_findings"), lambda r: r.update(outcome="rounds_exhausted"),
                       lambda r: r["repos"][0].update(path="/elsewhere/repo"), lambda r: r.update(repos=[])):
            self.refused_after(2, change)
        state = pr.load(self.d, "state.json")
        (self.d / "state.json").write_text(json.dumps(dict(state, rejected_rounds=[2])))
        self.assertFalse(self.holds())
        (self.d / "state.json").write_text(json.dumps(state))
        self.edit(2, lambda r: r.update(error="refused"))
        self.assertFalse(pr.wide_links_hold(pr.verify_links(self.d)))

    def test_the_file_must_be_the_one_being_released(self):
        self.reviewed()
        self.assertTrue(self.holds())
        self.commit("README.txt", "elsewhere\n")   # a later head with the same file, as after main is merged in
        self.assertTrue(self.holds())
        self.commit("lib/helper.py", "def helped():\n    return 2\n")
        self.assertFalse(self.holds())

    def test_a_deleted_file_or_a_link_never_counts(self):
        self.reviewed()
        self.assertTrue(self.holds())
        for name in ("lib/nothing.py", "lib"):
            before = (self.d / "round-1.json").read_text()
            self.edit(1, lambda r: r["findings"][1].update(file=name))
            self.assertFalse(self.holds(), name)
            (self.d / "round-1.json").write_text(before)
        os.symlink("helper.py", self.repo / "lib" / "alias.py")
        self.sh("add", "."); self.sh("commit", "-qm", "link")
        self.assertIsNone(pr._regular_blob(str(self.repo), "HEAD", "lib/alias.py"))
        self.assertIsNone(pr._regular_blob(str(self.repo), "HEAD", "lib"))
        self.assertIsNone(pr._regular_blob(str(self.repo), "HEAD", "lib/nothing.py"))

    def test_the_question_must_tie_the_two_rounds_together(self):
        self.reviewed()
        self.assertTrue(self.holds())
        ledger = unknowns.path(self.repo, self.sh("rev-parse", "--abbrev-ref", "HEAD"), pr.review_root())
        text = ledger.read_text()
        rows = [json.loads(line) for line in text.splitlines()]
        rid = self.d.name
        for change in ({"state": "open"}, {"review": "another"}, {"needs": "person"}, {"raised_by": f"{rid} round 2"},
                       {"closed_by": f"round:{rid}:1:criterion-0"}, {"closed_by": f"round:{rid}:2:criterion-1"},
                       {"closed_by": f"round:{rid}:2:criterion-9"}, {"closed_by": "file:a.py"}, {"criterion": C40},
                       {"question": "Does it keep the rule?"}, {"question": "Does nothelper keep the rule?"}):
            last = dict(copy.deepcopy(rows[-1]), revision=rows[-1]["revision"] + 1, **change)
            ledger.write_text(text + json.dumps(last) + "\n")
            self.assertFalse(self.holds(), change)
        for order in ((dict(rows[-1], state="open"), rows[-1]), (rows[-1], dict(rows[-1], state="open"))):
            ledger.write_text("".join(json.dumps(r) + "\n" for r in [*rows[:-1], *order]))   # two rows claim one revision
            self.assertFalse(self.holds())
        ledger.write_text(text + "not json\n")
        self.assertFalse(self.holds())
        ledger.write_text(text)
        for n, change in ((1, lambda r: r.update(unknowns_raised=[])), (2, lambda r: r.update(unknowns_settled=[])),
                          (2, lambda r: r["acceptance"][0].update(met=False))):
            self.refused_after(n, change)

    def test_the_criterion_is_matched_whole(self):
        self.reviewed()
        for text, held in ((C4, True), ("XX-001.4: the rule", True), ("XX-001.40", False), ("XX-001", False), ("", False),
                           ("XX-001.4 and XX-001.40", False)):
            self.edit(1, lambda r: r["findings"][1].update(criterion=text))
            self.assertEqual(self.holds(), held, text)

    def test_a_name_two_files_share_does_not_name_one(self):
        self.commit("docs/helper.md", "notes\n")   # `helper` now names two files, `helper.py` one
        self.packet["repos"][0]["head"] = self.sh("rev-parse", "HEAD")
        self.pfile.write_text(json.dumps(self.packet))
        self.reviewed()
        self.assertFalse(self.holds())
        self.reviewed(question="Does helper.py keep the rule?")
        self.assertTrue(self.holds())

    def test_a_question_about_another_path_does_not_name_the_file(self):
        self.commit("helper.py", "x = 1\n")
        self.commit("archive/lib/helper.py", "x = 2\n")
        self.commit("lib/solo.py", "def alone():\n    return 1\n")
        self.commit("docs/solo.test.py", "x = 3\n")
        self.packet["repos"][0]["head"] = self.sh("rev-parse", "HEAD")
        self.pfile.write_text(json.dumps(self.packet))
        for question, held in (("Does archive/lib/helper.py keep the rule?", False), ("Does helper.py keep the rule?", False),
                               ("Does lib/helper.py.bak keep the rule?", False), ("Does lib/helper.py/x keep the rule?", False),
                               ("Does `lib/helper.py` keep the rule?", True), ("Is it kept in ./lib/helper.py:2.", True),
                               ("Does dependencies/0-repo/lib/helper.py keep the rule?", True)):
            self.reviewed(question=question)
            self.assertEqual(self.holds(), held, question)
        for question, held in (("Does solo.alone keep the rule?", True), ("Does solo.py keep the rule?", True),
                               ("Does solo.test.py keep the rule?", False),   # another tracked file
                               ("Does solo.json keep the rule?", False), ("Is solo work kept?", False)):   # no such member; a word
            self.reviewed(question=question, file="lib/solo.py", path="dependencies/0-repo/lib/solo.py")
            self.assertEqual(self.holds(), held, question)
        for spelled in ("helper.py", *(f"{kind}/0-repo/helper.py" for kind in pr.SURFACE_KINDS)):
            self.reviewed(question=f"Does {spelled} keep the rule?", file="helper.py", path="dependencies/0-repo/helper.py")
            self.assertFalse(self.holds(), spelled)   # at the root the path is only a name, and three files have it

    def test_a_path_two_repositories_hold_names_neither(self):
        self.reviewed(question="Does lib/helper.py keep the rule?")
        other = self.tmp / "other"
        links.subprocess.run(["git", "clone", "-q", str(self.repo), str(other)], check=True, capture_output=True)
        git = lambda *c: links.subprocess.run(["git", "-C", str(other), "-c", "user.email=t@t", "-c", "user.name=t", *c],
                                              check=True, capture_output=True, text=True).stdout.strip()

        def two(kind):
            (other / "lib" / "helper.py").unlink()
            if kind == "link":
                os.symlink("../a.py", other / "lib" / "helper.py")
            git("add", "-A"); git("commit", "-qm", kind)
            for n in (1, 2):
                rec = pr.load(self.d, f"round-{n}.json")
                rec["repos"] = [rec["repos"][0], {"path": str(other), "base": git("rev-parse", "HEAD~1"), "head": git("rev-parse", "HEAD")}]
                (self.d / f"round-{n}.json").write_text(json.dumps(rec))
            return bool(pr.answered_gaps(self.d, pr.load(self.d, "state.json"), pr.load(self.d, "packet.json")))

        self.assertFalse(two("link"))   # one is a link, but the path still names a file in both
        self.assertTrue(two("absent"))

    def test_release_lists_what_it_exempted_and_a_repeat_refreshes_it(self):
        rid = self.reviewed()
        state = pr.load(self.d, "state.json")
        state["release_lane"] = dict(state.get("release_lane") or {}, lane="wide")
        (self.d / "state.json").write_text(json.dumps(state))
        args = self.ns(review_id=rid, target="main", observation=[])

        def release():
            with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                try:
                    pr.cmd_release(args)
                except pr.ReviewError as e:
                    if e.outcome != "awaiting_human_release":
                        raise
            return pr.load(self.d, "release.json")["links"]

        rounds = {p.name: p.read_bytes() for p in self.d.glob("round-*.json")}
        got = release()
        self.assertEqual((got["outcome"], [a["finding"] for a in got["answered"]]), ("links_unverifiable", ["F2"]))
        old = pr.load(self.d, "release.json")
        old["links"].pop("answered")   # a handoff an older version wrote
        (self.d / "release.json").write_text(json.dumps(old))
        self.assertEqual([a["finding"] for a in release()["answered"]], ["F2"])
        self.assertEqual(rounds, {p.name: p.read_bytes() for p in self.d.glob("round-*.json")})
        self.edit(2, lambda r: r["examined"].update(examined=[]))
        with self.assertRaises(pr.ReviewError) as e:
            release()
        self.assertEqual(e.exception.outcome, "release_blocked")


if __name__ == "__main__":
    unittest.main()
