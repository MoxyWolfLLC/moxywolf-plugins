"""XE-074: a risky or trust-boundary packet gets a second reviewer from another family."""
import json
import os
import tempfile
import sys
import unittest
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import peer_review as pr  # noqa: E402

ALL = list(pr.REVIEWER_ORDER)


def packet(risky=None, trust=None, tools=ALL):
    b = {k: v for k, v in (("risky", risky), ("trust_boundary", trust)) if v is not None}
    p = {"repos": [], "acceptance_criteria": ["c1"], "release_owner": "o",
         "data_use": {"owner": "o", "classification": "internal", "allow_repository": True, "allow_history": True,
                      "allowed_tools": tools, "allowed_commands": [], "output_roots": []}}
    if b:
        p["model_selection"] = {"booleans": b}
    return p


def out(findings=(), met=True, resolutions=()):
    blocking = any(f["severity"] == "blocking" for f in findings)
    return {"verdict": "blocking_findings" if blocking or not met else "no_blocking_findings",
            "acceptance": [{"criterion": "c1", "met": met, "evidence": "e"}], "findings": list(findings),
            "blocker_resolutions": list(resolutions), "regressions_from_fixes": [], "notes": "n", "unknowns": []}


def f(fid, file, line, sev="follow_up"):
    return {"id": fid, "severity": sev, "file": file, "line": line, "what": "w", "evidence": "e",
            "criterion": "c1", "fix": "x", "category": "general"}


class Reasons(unittest.TestCase):
    def test_reasons_come_from_the_recorded_answers(self):
        self.assertEqual(pr.second_review_reasons(packet()), [])
        self.assertEqual(pr.second_review_reasons({}), [])
        self.assertEqual(pr.second_review_reasons(packet(risky=False, trust=False)), [])
        self.assertEqual(pr.second_review_reasons(packet(risky=True)), ["risky"])
        self.assertEqual(pr.second_review_reasons({"acceptance_criteria": ["a.sql can't change or erase data already stored"]}), ["migration"])   # GA-014
        self.assertEqual(pr.second_review_reasons(packet(trust=True)), ["trust_boundary"])
        self.assertEqual(pr.second_review_reasons(packet(risky=True, trust=True)), ["risky", "trust_boundary"])


class ChooseSecond(unittest.TestCase):
    def choose(self, installed, p=None, first="codex", floor_ok=lambda t, m: True):
        with mock.patch.object(pr, "installed", lambda t: t in installed), mock.patch.object(pr, "model_ok", floor_ok):
            return pr.choose_second_reviewer("claude", first, p or packet(risky=True))

    def test_first_installed_third_family(self):
        self.assertEqual(self.choose(set(ALL))[0], "aigateway-gemini")
        self.assertEqual(self.choose({"codex", "aigateway-gemini", "aigateway-deepseek"})[0], "aigateway-gemini")

    def test_only_builder_and_first_families_is_a_shortfall(self):
        second, tried = self.choose({"codex", "aigateway-gpt", "claude"})
        self.assertIsNone(second)
        self.assertEqual(tried, ["deepseek", "gemini"])

    def test_configured_below_the_floor_is_not_eligible(self):
        second, tried = self.choose({"codex", "gemini"}, floor_ok=lambda t, m: t != "gemini")
        self.assertIsNone(second)
        self.assertIn("gemini", tried)

    def test_a_tool_the_grant_leaves_out_is_not_eligible(self):
        self.assertEqual(self.choose(set(ALL), packet(risky=True, tools=["codex", "aigateway-gemini"]))[0],
                         "aigateway-gemini")


class Combine(unittest.TestCase):
    def test_findings_merge_and_the_stronger_severity_wins(self):
        m = pr.combine_reviews([out([f("F1", "a.py", 3)]), out([f("F1", "a.py", 3, "blocking"), f("F2", "b.py", 1)])])
        self.assertEqual([(x["id"], x["file"], x["severity"]) for x in m["findings"]],
                         [("F1", "a.py", "blocking"), ("F2", "b.py", "follow_up")])
        self.assertEqual(m["verdict"], "blocking_findings")

    def test_a_criterion_is_met_only_when_every_reviewer_says_so(self):
        m = pr.combine_reviews([out(), out(met=False)])
        self.assertEqual([r["met"] for r in m["acceptance"]], [False])
        self.assertEqual(m["verdict"], "blocking_findings")
        self.assertEqual(pr.combine_reviews([out(), out()])["verdict"], "no_blocking_findings")

    def test_a_blocker_is_resolved_only_when_every_reviewer_resolves_it(self):
        yes = {"id": "F1", "resolved": True, "evidence": "a.py:1"}
        no = {"id": "F1", "resolved": False, "evidence": "still there"}
        m = pr.combine_reviews([out(resolutions=[yes]), out(resolutions=[no])])
        self.assertEqual([(r["id"], r["resolved"]) for r in m["blocker_resolutions"]], [("F1", False)])
        self.assertEqual(m["verdict"], "blocking_findings")
        m = pr.combine_reviews([out(resolutions=[yes]), out(resolutions=[yes])])
        self.assertEqual([(r["id"], r["resolved"]) for r in m["blocker_resolutions"]], [("F1", True)])


class Round(unittest.TestCase):
    """The round's step: who ran, why, and the raw the round goes on to validate."""

    def run_step(self, p, installed, second_raw=None, fail=None):
        ran = []

        def call(tool):
            ran.append(tool)
            if fail:
                raise pr.ReviewError(fail, f"{tool} failed")
            return second_raw, "model-2"
        record = {}
        with mock.patch.object(pr, "installed", lambda t: t in installed), \
                mock.patch.object(pr, "model_ok", lambda t, m: True):
            raw = pr.add_second_reviewer(record, p, "claude", "codex", call, json.dumps(out()), None, {})
        return record, raw, ran

    def test_no_risk_runs_one_reviewer(self):
        record, raw, ran = self.run_step(packet(), set(ALL))
        self.assertEqual(ran, [])
        self.assertEqual(record["reviewers"], [{"tool": "codex", "family": "gpt", "reasons": ["base"]}])
        self.assertNotIn("shortfall", record)
        self.assertEqual(json.loads(raw)["verdict"], "no_blocking_findings")

    def test_risky_runs_two(self):
        bad = json.dumps(out([f("F1", "a.py", 1, "blocking")]))
        record, raw, ran = self.run_step(packet(risky=True), set(ALL), bad)
        self.assertEqual(ran, ["aigateway-gemini"])
        self.assertEqual([(r["tool"], r["reasons"]) for r in record["reviewers"]],
                         [("codex", ["base"]), ("aigateway-gemini", ["risky"])])
        self.assertEqual(pr.validate(raw, packet(risky=True))["verdict"], "blocking_findings")

    def test_trust_boundary_runs_two_and_both_reasons_are_listed(self):
        record, _, ran = self.run_step(packet(trust=True), set(ALL), json.dumps(out()))
        self.assertEqual((ran, record["reviewers"][1]["reasons"]), (["aigateway-gemini"], ["trust_boundary"]))
        record, _, _ = self.run_step(packet(risky=True, trust=True), set(ALL), json.dumps(out()))
        self.assertEqual(record["reviewers"][1]["reasons"], ["risky", "trust_boundary"])

    def test_shortfall_runs_one_and_records_it(self):
        record, raw, ran = self.run_step(packet(risky=True), {"codex", "claude"})
        self.assertEqual(ran, [])
        self.assertEqual(len(record["reviewers"]), 1)
        self.assertEqual(record["shortfall"], {"reasons": ["risky"], "families_tried": ["deepseek", "gemini"]})
        self.assertEqual(json.loads(raw)["verdict"], "no_blocking_findings")

    def test_a_second_reviewer_that_fails_fails_the_round(self):
        with self.assertRaises(pr.ReviewError) as e:
            self.run_step(packet(risky=True), set(ALL), fail="timeout")
        self.assertEqual(e.exception.outcome, "timeout")



class Round1Fixes(unittest.TestCase):
    """Review 20261216-155625-8ff167d-m5klto_6: F1 ids in a fix round, F2 roster on failure, F3 each reviewer examined."""
    PRIOR = {"findings": [f("F1", "a.py", 1, "blocking"), f("F2", "b.py", 1, "blocking")]}
    DISP = {"F1": "fixed", "F2": "fixed"}

    def res(self, fid, ok):
        return {"id": fid, "resolved": ok, "evidence": "e"}

    def test_a_retained_prior_blocker_keeps_its_id(self):
        a = out([f("F2", "b.py", 1, "blocking")], resolutions=[self.res("F1", True), self.res("F2", False)])
        b = out([f("F2", "b.py", 1, "blocking"), f("F3", "c.py", 2, "blocking")],
                resolutions=[self.res("F1", True), self.res("F2", False)])
        m = pr.validate(json.dumps(pr.combine_reviews([a, b])), packet(risky=True), self.PRIOR, self.DISP)
        self.assertEqual(sorted((x["id"], x["file"]) for x in m["findings"]), [("F2", "b.py"), ("F3", "c.py")])
        self.assertEqual({r["id"]: r["resolved"] for r in m["blocker_resolutions"]}, {"F1": True, "F2": False})

    def test_one_reviewer_keeping_a_blocker_keeps_it_blocking(self):
        a = out(resolutions=[self.res("F1", True), self.res("F2", True)])
        b = out([f("F1", "a.py", 1, "blocking")], resolutions=[self.res("F1", False), self.res("F2", True)])
        m = pr.validate(json.dumps(pr.combine_reviews([a, b])), packet(risky=True), self.PRIOR, self.DISP)
        self.assertEqual([(x["id"], x["severity"]) for x in m["findings"]], [("F1", "blocking")])
        self.assertEqual(m["verdict"], "blocking_findings")

    def test_a_new_finding_never_takes_a_prior_blockers_id(self):
        a = out([f("F1", "z.py", 9, "blocking")], resolutions=[self.res("F1", False)])
        b = out([f("F1", "a.py", 1, "blocking"), f("F2", "y.py", 4)], resolutions=[self.res("F1", False)])
        ids = [x["id"] for x in pr.combine_reviews([a, b])["findings"]]
        self.assertEqual(len(ids), len(set(ids)))
        self.assertEqual(ids.count("F1"), 1)

    def test_a_failed_second_reviewer_is_on_the_roster(self):
        record = {}

        def call(tool):
            raise pr.ReviewError("timeout", "slow")
        with mock.patch.object(pr, "installed", lambda t: True), mock.patch.object(pr, "model_ok", lambda t, m: True):
            with self.assertRaises(pr.ReviewError):
                pr.add_second_reviewer(record, packet(risky=True), "claude", "codex", call, json.dumps(out()), None, {})
        self.assertEqual([(r["tool"], r["model"]) for r in record["reviewers"][1:]], [("aigateway-gemini", None)])

    def test_a_second_reviewer_that_opened_nothing_fails_the_round(self):
        nothing = {"read_tracking": "measured", "offered_count": 3, "examined_count": 0, "examined": []}
        with mock.patch.object(pr, "installed", lambda t: True), mock.patch.object(pr, "model_ok", lambda t, m: True), \
                mock.patch.object(pr, "examined_nothing", lambda ex: ex is nothing):
            with self.assertRaises(pr.ReviewError) as e:
                pr.add_second_reviewer({}, packet(risky=True), "claude", "codex", lambda t: (json.dumps(out()), "m"),
                                       json.dumps(out()), None, {}, examine=lambda tool, run: (run(), nothing))
        self.assertEqual(e.exception.outcome, "examined_nothing")


class Round2Fixes(unittest.TestCase):
    """Review 20261216-155625-8ff167d-m5klto_6 round 2, F3: the round names its weaker reviewer's coverage."""

    def step(self, first_ex, second_ex):
        record = {"examined": first_ex}
        with mock.patch.object(pr, "installed", lambda t: True), mock.patch.object(pr, "model_ok", lambda t, m: True):
            pr.add_second_reviewer(record, packet(risky=True), "claude", "codex", lambda t: (json.dumps(out()), "m"),
                                   json.dumps(out()), None, {}, examine=lambda tool, run: (run(), second_ex))
        return record

    def test_the_weaker_coverage_is_the_rounds(self):
        full = {"read_tracking": "available", "examined_count": 4, "offered_count": 4}
        part = {"read_tracking": "available", "examined_count": 1, "offered_count": 4}
        record = self.step(full, part)
        self.assertEqual(record["weakest_coverage"], {"tool": "aigateway-gemini", "examined": 1, "offered": 4})
        self.assertEqual(self.step(part, full)["weakest_coverage"], {"tool": "codex", "examined": 1, "offered": 4})

    def test_an_api_reviewers_sent_surface_counts(self):
        full = {"read_tracking": "available", "examined_count": 4, "offered_count": 4}
        sent = {"read_tracking": "not_applicable", "sent": {"sent_count": 2, "offered_count": 4}}
        self.assertEqual(self.step(full, sent)["weakest_coverage"], {"tool": "aigateway-gemini", "examined": 2, "offered": 4})

    def test_unmeasurable_coverage_is_said_so(self):
        na = {"read_tracking": "unavailable"}
        self.assertEqual(self.step(na, na)["weakest_coverage"], {"tool": None, "examined": None, "offered": None,
                                                                  "why": "no reviewer's reads could be measured"})


class Round3Fixes(unittest.TestCase):
    """Review 20261216-155625-8ff167d-m5klto_6 round 3, F3: an api reviewer run as lanes reports what its lanes were sent."""

    def test_lanes_sent_list_is_the_second_reviewers(self):
        lanes_sent = [{"path": "a.py", "sent": True}, {"path": "b.py", "sent": False}]
        with mock.patch.object(pr, "LAST_SENT_SURFACE", [{"path": "stale.py", "sent": True}]):
            _, ex = pr.examine_reviewer("aigateway-gemini", lambda: ("raw", "m", {}, lanes_sent, None, []), None)
            self.assertEqual((ex["sent"]["sent_count"], ex["sent"]["offered_count"]), (1, 2))
            _, ex = pr.examine_reviewer("aigateway-gemini", lambda: ("raw", "m"), None)
            self.assertEqual((ex["sent"]["sent_count"], ex["sent"]["offered_count"]), (1, 1))


class Xe075(unittest.TestCase):
    """XE-075: two-reviewer rounds that finish."""
    PRIOR = {"findings": [f("F1", "a.py", 1, "blocking"), f("F2", "b.py", 1, "blocking")]}
    DISP = {"F1": "fixed", "F2": "fixed"}

    def test_a_criterion_matches_after_normalizing(self):
        crit = "Run `x --y` with \u201cquotes\u201d  now."
        p = dict(packet(), acceptance_criteria=[crit])
        row = {"criterion": 'Run x --y with "quotes" now.', "met": True, "evidence": "e"}
        out1 = dict(out(), acceptance=[row])
        self.assertEqual(pr.validate(json.dumps(out1), p)["acceptance"][0]["criterion"], crit)
        two = dict(out(), acceptance=[row, dict(row, criterion=crit)])
        with self.assertRaises(pr.ReviewError):
            pr.validate(json.dumps(two), p)

    def test_two_criteria_that_normalize_alike_need_an_exact_match(self):
        a, b = "Use `x`.", "Use x."
        p = dict(packet(), acceptance_criteria=[a, b])
        rows = [{"criterion": "Use  x.", "met": True, "evidence": "e"}, {"criterion": b, "met": True, "evidence": "e"}]
        with self.assertRaises(pr.ReviewError):
            pr.validate(json.dumps(dict(out(), acceptance=rows)), p)
        rows[0]["criterion"] = a
        pr.validate(json.dumps(dict(out(), acceptance=rows)), p)

    def test_a_lane_fix_round_keeps_blocker_ids(self):
        res = [{"id": "F1", "resolved": True, "evidence": "e"}, {"id": "F2", "resolved": False, "evidence": "e"}]
        lane1 = out([f("F2", "b.py", 1, "blocking")], resolutions=res)
        lane2 = out([f("F1", "c.py", 7)])
        m = pr.validate(json.dumps(pr.merge_lane_outputs([lane1, lane2])), packet(), self.PRIOR, self.DISP)
        self.assertEqual(sorted((x["id"], x["file"]) for x in m["findings"]), [("F2", "b.py"), ("F3", "c.py")])

    def test_the_second_reviewer_gets_its_own_surface(self):
        import tempfile
        surf = Path(tempfile.mkdtemp()) / "surface"
        surf.mkdir()
        (surf / "CHANGE.diff").write_text("d")
        self.assertIsNone(pr.second_surface(surf, packet()))
        copy = pr.second_surface(surf, packet(risky=True))
        try:
            (surf / "last.txt").write_text("first review")
            self.assertEqual(sorted(x.name for x in copy.iterdir()), ["CHANGE.diff"])
        finally:
            import shutil
            shutil.rmtree(copy.parent, ignore_errors=True)

    def test_raw_output_is_saved_before_the_combine_step_raises(self):
        saved = {}
        with mock.patch.object(pr, "installed", lambda t: True), mock.patch.object(pr, "model_ok", lambda t, m: True):
            with self.assertRaises(pr.ReviewError):
                pr.add_second_reviewer({}, packet(risky=True), "claude", "codex", lambda t: ("not json", "m"),
                                       json.dumps(out()), None, {}, save=lambda k, raw: saved.setdefault(k, raw))
        self.assertEqual(saved, {2: "not json"})

    def test_the_retired_gemini_tool_is_out_of_the_automatic_order(self):
        self.assertNotIn("gemini", pr.REVIEWER_ORDER)
        self.assertNotIn("gemini", pr.FALLBACK_CHAIN)
        self.assertIn("aigateway-gemini", pr.REVIEWER_ORDER)
        self.assertIn("gemini", pr.REVIEWERS)


class Xe075Round(unittest.TestCase):
    """XE-075 review 20261218-094733-ccee263-ah3syioo F1 and F2: a real round, in process, with a fake codex
    on PATH as the first reviewer and aigateway-gemini (its transport mocked) as the second."""
    CLEAN = json.dumps({"verdict": "no_blocking_findings", "acceptance": [{"criterion": "c", "met": True, "evidence": "e"}],
                        "findings": [], "blocker_resolutions": []})

    def setUp(self):
        import subprocess, tempfile
        import test_dispatch_collect as tdc
        self.tmp = Path(tempfile.mkdtemp())
        bin_dir = tdc.fake_codex(self.tmp, self.CLEAN)
        repo = self.tmp / "repo"; repo.mkdir()
        for c in (["git", "init", "-q"], ["git", "config", "user.email", "t@t"], ["git", "config", "user.name", "t"]):
            subprocess.run(c, cwd=repo, check=True, capture_output=True)
        (repo / "a.txt").write_text("one\n")
        subprocess.run(["git", "add", "-A"], cwd=repo, check=True, capture_output=True)
        subprocess.run(["git", "commit", "-qm", "base"], cwd=repo, check=True, capture_output=True)
        base = subprocess.run(["git", "rev-parse", "HEAD"], cwd=repo, capture_output=True, text=True).stdout.strip()
        (repo / "a.txt").write_text("two\n")
        subprocess.run(["git", "commit", "-qam", "head"], cwd=repo, check=True, capture_output=True)
        head = subprocess.run(["git", "rev-parse", "HEAD"], cwd=repo, capture_output=True, text=True).stdout.strip()
        pkt = {"outcome": "o", "acceptance_criteria": ["c"], "changed_behavior": "b", "exclusions": [],
               "tests": {"commands": [], "results": "r", "environment": "e"}, "release_owner": "dorianatmoxywolf",
               "coverage": {"status": "checked", "criteria": [{"item": "fixture", "criterion_no": 1, "declared": "fixture", "probability": 1.0}]},
               "prior_findings": [], "repos": [{"path": str(repo), "base": base, "head": head}],
               "model_selection": {"booleans": {"risky": True}},
               "data_use": {"owner": "dorianatmoxywolf", "classification": "internal", "allow_repository": True,
                            "allow_history": True, "allowed_tools": ["codex", "aigateway-gemini"], "no_fallback": "fixture",
                            "allowed_commands": [], "output_roots": [str(self.tmp)]}}
        (self.tmp / "packet.json").write_text(json.dumps(pkt))
        self.env = mock.patch.dict(os.environ, {"GSTACK_PEER_REVIEW_DIR": str(self.tmp),
                                                "PATH": f"{bin_dir}:{os.environ['PATH']}"})
        self.env.start()
        self.dir = mock.patch.object(pr, "REVIEW_DIR", self.tmp)   # read at import; the round runs in process
        self.dir.start()
        for k in ("GSTACK_PEER_REVIEW_SESSION", "GSTACK_REVIEWER"):
            os.environ.pop(k, None)
        rc, out = tdc.run(["open", "--builder", "claude", "--packet", str(self.tmp / "packet.json")], dict(os.environ))
        self.assertEqual(rc, 0, out)
        self.rid = out["review_id"]

    def tearDown(self):
        self.dir.stop()
        self.env.stop()

    def cli(self, argv):
        import contextlib, io
        buf = io.StringIO()
        err = io.StringIO()
        with mock.patch.object(sys, "argv", ["peer_review.py"] + argv), contextlib.redirect_stdout(buf), \
                contextlib.redirect_stderr(err):
            try:
                pr.main()
            except SystemExit as e:
                err.write(f"\nexit: {e.code}")
        self.last_err = err.getvalue()
        text = buf.getvalue()
        return json.loads(text[text.index("{"):]) if "{" in text else {}

    def round(self, **patches):
        with mock.patch.object(pr, "installed", lambda t: t in ("codex", "aigateway-gemini")), \
                mock.patch.object(pr, "run_aigateway", lambda *a, **k: (self.CLEAN, "google/gemini-3.1-pro-preview")), \
                mock.patch.multiple(pr, **patches):
            return self.cli(["round", self.rid]), self.tmp / self.rid

    def test_raw_output_is_on_disk_after_the_combine_step_raises(self):
        def boom(outs):
            raise pr.ReviewError("malformed_output", "forced")
        out, d = self.round(combine_reviews=boom)
        self.assertEqual(out.get("outcome"), "malformed_output", (out, self.last_err[-800:]))
        self.assertEqual(json.loads((d / "round-1-raw-1.txt").read_text()), json.loads(self.CLEAN))
        self.assertEqual((d / "round-1-raw-2.txt").read_text(), self.CLEAN)

    def test_a_truncated_answer_is_on_disk_beside_the_first_reviewers(self):   # XE-095.5
        def cut(*a, **k):
            raise pr.ReviewError("output_truncated", "stopped at its ceiling", ["{\"verdict\": "])
        out, d = self.round(run_aigateway=cut)
        self.assertEqual(out.get("outcome"), "output_truncated", (out, self.last_err[-800:]))
        self.assertEqual(json.loads((d / "round-1-raw-1.txt").read_text()), json.loads(self.CLEAN))
        self.assertEqual((d / "round-1-raw-2.txt").read_text(), "{\"verdict\": ")
        self.assertEqual(json.loads((d / "state.json").read_text())["outcome"], "output_truncated")

    def test_the_second_copy_is_made_before_the_first_reviewers_read_baseline(self):
        calls, real_age, real_surface = [], pr._age_atimes, pr.second_surface
        out, d = self.round(_age_atimes=lambda surf: (calls.append("age"), real_age(surf))[1],
                            second_surface=lambda s, p: (calls.append("copy"), real_surface(s, p))[1])
        self.assertEqual(calls[:2], ["copy", "age"], calls)
        self.assertEqual([r["tool"] for r in out.get("reviewers", [])], ["codex", "aigateway-gemini"], out)
        self.assertEqual(json.loads((d / "round-1-raw-2.txt").read_text()), json.loads(self.CLEAN))

if __name__ == "__main__":
    unittest.main()
