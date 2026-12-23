#!/usr/bin/env python3
"""EV-002 and EV-004 acceptance: findings are bound to content, links are re-resolved,
and the approver's reconstruction has a field it can be written in.

The failure these pin is silent by construction. A finding keeps a file and a line; the
file changes; the name still resolves; the report stays complete, internally consistent,
and wrong about its subject. Nothing throws. So each test here changes the world under a
finished review and asserts that the review notices.
"""
import argparse, contextlib, io, json, os, shutil, subprocess, sys, tempfile, unittest
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import peer_review as pr

BLOCKING = {
    "verdict": "blocking_findings",
    "acceptance": [{"criterion": "f(1) == 2", "met": True, "evidence": "a.py:2"}],
    "findings": [{"id": "F1", "severity": "blocking", "file": "a.py", "line": 2,
                  "what": "off by one", "evidence": "a.py:2 returns x + 2", "criterion": "f(1) == 2", "fix": "return x + 1"}],
    "blocker_resolutions": [],
}


class LinkTests(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="ev2-"))
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        self.repo = self.tmp / "repo"; self.repo.mkdir()
        self.sh("init", "-q"); self.sh("config", "user.email", "t@t"); self.sh("config", "user.name", "t")
        self.write("def f(x):\n    return x\n"); self.sh("add", "."); self.sh("commit", "-qm", "base")
        self.base = self.sh("rev-parse", "HEAD")
        self.write("def f(x):\n    return x + 2\n"); self.sh("commit", "-qam", "head")
        self.head = self.sh("rev-parse", "HEAD")
        self.packet = {
            "outcome": "f adds one", "acceptance_criteria": ["f(1) == 2"],
            "repos": [{"path": str(self.repo), "base": self.base, "head": self.head}],
            "changed_behavior": "f returns x+1", "exclusions": [],
            "tests": {"commands": [], "results": "", "environment": "test"}, "release_owner": "fixture-human",
            "data_use": {"owner": "fixture-human", "classification": "test", "allow_repository": True,
                         "allow_history": True, "allowed_tools": ["codex", "claude"], "no_fallback": "fixture"},
            # XE-014: release refuses an unchecked review, so a fixture meant to release carries a scored report
            "coverage": {"status": "checked", "criteria": [{"item": "FX-001", "criterion_no": 1, "declared": "fixture", "probability": 0.9}]},
        }
        self.pfile = self.tmp / "packet.json"; self.pfile.write_text(json.dumps(self.packet))
        pr.REVIEW_DIR = self.tmp / "reviews"
        pr._SELFTEST = True

    def sh(self, *c):
        return subprocess.run(["git", "-C", str(self.repo), *c], check=True, capture_output=True, text=True).stdout.strip()

    def write(self, text):
        (self.repo / "a.py").write_text(text)

    def ns(self, **k):
        return argparse.Namespace(**k)

    def open_review(self, max_rounds=3):
        return pr.cmd_open(self.ns(builder="claude", packet=str(self.pfile), max_rounds=max_rounds, timeout=30))["review_id"]

    def fake_round(self, rid, payload=None):
        os.environ["GSTACK_PEER_REVIEW_FAKE_CMD"] = "cat " + str(self.tmp / "reply.json")
        (self.tmp / "reply.json").write_text(json.dumps(payload or BLOCKING))
        try:
            return pr.cmd_round(self.ns(review_id=rid, head=[]))
        finally:
            os.environ.pop("GSTACK_PEER_REVIEW_FAKE_CMD", None)

    def reviewed(self):
        """A finished round with one blocking finding bound to content."""
        rid = self.open_review()
        self.assertEqual(self.fake_round(rid), "blocking_findings")
        return rid, pr.rdir(rid)

    # ---- binding ----

    def test_round_binds_each_finding_to_content_at_the_reviewed_head(self):
        _, d = self.reviewed()
        subjects = pr.load(d, "round-1.json")["subjects"]
        s = subjects["F1"]
        self.assertTrue(s["bound"])
        self.assertEqual(s["head"], self.head)
        self.assertEqual(s["blob"], self.sh("rev-parse", f"{self.head}:a.py"))
        self.assertTrue(s["span"], "a finding must carry a content hash, not only a name")
        self.assertTrue(s["line_exists"])

    def test_snapshot_prefixed_and_repo_relative_paths_bind_to_one_subject(self):
        """Codex reports '0-repo/a.py'; Claude reports 'a.py'. Both name the same code,
        so both must bind to the same content or the binding proves nothing."""
        repos = self.packet["repos"]
        a = pr.bind_subjects([dict(BLOCKING["findings"][0], file="a.py")], repos)["F1"]
        b = pr.bind_subjects([dict(BLOCKING["findings"][0], file=f"0-{self.repo.name}/a.py")], repos)["F1"]
        self.assertTrue(a["bound"] and b["bound"])
        self.assertEqual((a["blob"], a["span"]), (b["blob"], b["span"]))

    def test_surface_prefixed_paths_bind_to_the_same_subject(self):
        """XE-007: a reviewer reading the review surface reports 'changed/<repo>/a.py' or
        'callers/<repo>/a.py'. Without these, every finding from a surface-based review binds to
        nothing and the EV-002 guarantee degrades silently instead of failing loudly."""
        repos = self.packet["repos"]
        base = pr.bind_subjects([dict(BLOCKING["findings"][0], file="a.py")], repos)["F1"]
        for kind in pr.SURFACE_KINDS:          # the format comes from the producer, never restated here
            spelling = pr.surface_prefix(0, repos[0], kind) + "a.py"
            got = pr.bind_subjects([dict(BLOCKING["findings"][0], file=spelling)], repos)["F1"]
            self.assertTrue(got["bound"], f"{spelling} must bind")
            self.assertEqual((base["blob"], base["span"]), (got["blob"], got["span"]), spelling)

    def test_a_line_past_the_end_of_the_file_is_not_a_resolved_subject(self):
        s = pr.bind_subjects([dict(BLOCKING["findings"][0], line=400)], self.packet["repos"])["F1"]
        self.assertFalse(s["line_exists"], "a finding pointing past the end of the file never resolved")

    def test_a_path_no_repository_holds_is_not_bound(self):
        s = pr.bind_subjects([dict(BLOCKING["findings"][0], file="nowhere/missing.py")], self.packet["repos"])["F1"]
        self.assertFalse(s["bound"])
        self.assertIn("no packet repository", s["why"])

    # ---- verification ----

    def test_verify_passes_while_nothing_has_moved(self):
        rid, d = self.reviewed()
        pr.cmd_disposition(self.ns(review_id=rid, items=["F1=fixed"]))
        report = pr.verify_links(d)
        self.assertEqual(report["outcome"], "links_verified", report["checks"])
        self.assertGreater(report["examined"], 0)

    def test_subject_changing_under_an_undisposed_finding_is_a_stale_link(self):
        """The failure the whole command exists for: the name still resolves, the
        content behind it is different, and nothing else in the record disagrees."""
        _, d = self.reviewed()
        self.write("def f(x):\n    return x + 1  # rewritten\n"); self.sh("commit", "-qam", "moved on")
        report = pr.verify_links(d)
        self.assertEqual(report["outcome"], "stale_link")
        broken = [c for c in report["checks"] if not c["ok"]]
        self.assertTrue(any("no longer describes the code" in c["detail"] for c in broken), broken)

    def deferred(self):
        """A round whose one finding is a follow-up, disposed deferred."""
        rid = self.open_review()
        f = dict(BLOCKING["findings"][0], severity="follow_up")
        self.fake_round(rid, dict(BLOCKING, verdict="no_blocking_findings", findings=[f]))
        pr.cmd_disposition(self.ns(review_id=rid, items=["F1=deferred"]))
        return rid, pr.rdir(rid)

    def test_unchanged_lines_that_moved_are_not_stale(self):
        """EV-002.3: lines added above a deferred finding move its lines without changing them."""
        rid, d = self.deferred()
        self.write("import os\n\n\ndef g():\n    pass\n\n\ndef f(x):\n    return x + 2\n"); self.sh("commit", "-qam", "lines above")
        report = pr.verify_links(d)
        self.assertEqual(report["outcome"], "links_verified", [c for c in report["checks"] if not c["ok"]])
        self.assertTrue(any("moved to line 9" in c["detail"] for c in report["checks"]), report["checks"])

    def test_lines_that_moved_and_changed_are_stale(self):
        rid, d = self.deferred()
        self.write("import os\n\n\ndef f(x):\n    return x + 3\n"); self.sh("commit", "-qam", "moved and changed")
        self.assertEqual(pr.verify_links(d)["outcome"], "stale_link")

    def test_expected_drift_under_a_fixed_finding_is_not_stale(self):
        """A finding disposed `fixed` SHOULD read differently now. Treating that as
        drift would make the check cry wolf on every successful repair."""
        rid, d = self.reviewed()
        pr.cmd_disposition(self.ns(review_id=rid, items=["F1=fixed"]))
        self.write("def f(x):\n    return x + 1\n"); self.sh("commit", "-qam", "fix")
        report = pr.verify_links(d)
        self.assertEqual(report["outcome"], "links_verified", [c for c in report["checks"] if not c["ok"]])

    # ---- EV-013: a fixed finding that mis-cited its line ----

    def mis_cited(self, disposition=None):
        """A round whose one blocking finding names line 400 of a two-line file, then the disposition."""
        rid = self.open_review()
        self.assertEqual(self.fake_round(rid, dict(BLOCKING, findings=[dict(BLOCKING["findings"][0], line=400)])), "blocking_findings")
        d = pr.rdir(rid)
        self.assertFalse(pr.load(d, "round-1.json")["subjects"]["F1"]["line_exists"])
        if disposition:
            pr.cmd_disposition(self.ns(review_id=rid, items=[f"F1={disposition}"]))
        return rid, d

    def test_a_fixed_finding_whose_line_never_existed_is_unverifiable_and_releases(self):
        rid, d = self.mis_cited("fixed")
        report = pr.verify_links(d)
        self.assertEqual(report["outcome"], "links_unverifiable", [c for c in report["checks"] if not c["ok"]])
        self.assertEqual(report["mis_cited_fixed"], 1)
        c = [c for c in report["checks"] if c["link"].startswith("round 1 F1")][0]
        self.assertEqual(c["kind"], "unverifiable"); self.assertIn("400", c["detail"]); self.assertIn("2 lines", c["detail"])
        # a fix round verifies it, and release proceeds carrying the count
        self.write("def f(x):\n    return x + 1\n"); self.sh("commit", "-qam", "fix")
        clean = {"verdict": "no_blocking_findings", "acceptance": [{"criterion": "f(1) == 2", "met": True, "evidence": "a.py:2"}],
                 "findings": [], "blocker_resolutions": [{"id": "F1", "resolved": True, "evidence": "a.py:2"}]}
        os.environ["GSTACK_PEER_REVIEW_FAKE_CMD"] = "cat " + str(self.tmp / "reply.json")
        (self.tmp / "reply.json").write_text(json.dumps(clean))
        try:
            self.assertEqual(pr.cmd_round(self.ns(review_id=rid, head=[f"{self.repo}={self.sh('rev-parse', 'HEAD')}"])), "fixes_verified")
        finally:
            os.environ.pop("GSTACK_PEER_REVIEW_FAKE_CMD", None)
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            with self.assertRaises(pr.ReviewError) as cm:
                pr.cmd_release(self.ns(review_id=rid, target="main", coverage_exception=None, observation=None))
        self.assertEqual(cm.exception.outcome, "awaiting_human_release", cm.exception)
        rel = pr.load(d, "release.json")
        self.assertEqual((rel["links"]["outcome"], rel["links"]["mis_cited_fixed"]), ("links_unverifiable", 1))

    def test_a_mis_cited_finding_with_any_other_disposition_stays_a_stale_link(self):
        for disposition in ("disproved:the line is fine, see a.py:1", None):   # a blocker can't be deferred through this CLI
            _, d = self.mis_cited(disposition)
            report = pr.verify_links(d)
            self.assertEqual(report["outcome"], "stale_link", (disposition, [c for c in report["checks"] if not c["ok"]]))
            self.assertEqual(report["mis_cited_fixed"], 0)

    def test_a_fixed_finding_with_an_existing_changed_line_is_unchanged_behaviour(self):
        rid, d = self.reviewed()
        pr.cmd_disposition(self.ns(review_id=rid, items=["F1=fixed"]))
        self.write("def f(x):\n    return x + 1\n"); self.sh("commit", "-qam", "fix")
        report = pr.verify_links(d)
        self.assertEqual((report["outcome"], report["mis_cited_fixed"]), ("links_verified", 0))

    def test_the_next_surface_names_the_prior_rounds_mis_citation(self):
        rid, d = self.mis_cited("fixed")
        prior = pr.load(d, "round-1.json")
        mis = [{"id": fid, "file": s["path"], "line": s["line"], "file_lines": s["file_lines"]}
               for fid, s in prior["subjects"].items() if s.get("bound") and not s.get("line_exists", True)]
        surf, _ = pr.build_surface(self.packet["repos"], Path(tempfile.mkdtemp()), mis_cited=mis)
        text = (surf / "SURFACE.md").read_text()
        self.assertIn("F1: `a.py:400`, the file had 2 lines at the reviewed head", text)
        self.assertIn("must exist in the file at the reviewed head", pr.build_prompt(self.packet, 1, None, {}))

    def test_an_altered_record_is_detected_at_the_reviewed_head(self):
        """Run directories are ordinary writable files. A record that no longer matches
        the commit it claims to describe is reported rather than trusted."""
        _, d = self.reviewed()
        rec = pr.load(d, "round-1.json")
        rec["subjects"]["F1"]["span"] = "0" * 16
        pr.save(d, "round-1.json", rec, "external_text", examined_by="unexamined")
        report = pr.verify_links(d)
        self.assertEqual(report["outcome"], "stale_link")
        self.assertTrue(any("record altered" in c["detail"] for c in report["checks"] if not c["ok"]))

    def test_a_disposition_naming_no_finding_is_reported(self):
        """cmd_disposition refuses an unknown id, so this can only arrive by a hand
        edit of the run directory, which is exactly what the contract says those files
        are: writable evidence, not tamperproof storage."""
        rid, d = self.reviewed()
        pr.save_map(d, "dispositions.json", {"F1": "fixed", "F9": "deferred"})
        report = pr.verify_links(d)
        self.assertTrue(any(c["link"].startswith("disposition F9") and not c["ok"] for c in report["checks"]))
        self.assertEqual(report["outcome"], "incomplete_record")

    def test_a_missing_disposition_is_an_incomplete_record_not_a_stale_link(self):
        """An absent entry and a link that resolved to the wrong thing are different
        failures. One outcome name for both would blur the finding this work reports."""
        _, d = self.reviewed()
        report = pr.verify_links(d)
        self.assertEqual(report["outcome"], "incomplete_record")
        self.assertTrue(all(c["kind"] == "record" for c in report["checks"] if not c["ok"]))

    def test_a_blocking_finding_without_a_disposition_is_reported(self):
        _, d = self.reviewed()
        report = pr.verify_links(d)
        self.assertTrue(any("disposition for blocking F1" in c["link"] and not c["ok"] for c in report["checks"]))

    def test_a_review_that_predates_binding_is_unverifiable_not_verified(self):
        """An old record cannot be re-resolved. That is a third answer, and folding it
        into either of the other two would be the false pass this work is about."""
        _, d = self.reviewed()
        rec = pr.load(d, "round-1.json"); rec.pop("subjects"); pr.save(d, "round-1.json", rec, "external_text", examined_by="unexamined")
        self.assertEqual(pr.verify_links(d)["outcome"], "links_unverifiable")

    def _unseen_file_finding(self, severity):
        """XE-017: the contract's own spelling for 'I needed a file I was not shown'."""
        return dict(BLOCKING, verdict="no_blocking_findings" if severity == "separate" else "blocking_findings",
                    findings=[{"id": "F1", "severity": severity, "file": "a.py", "line": 0,
                               "what": "a.py was not in the surface", "evidence": "absent",
                               "criterion": "f(1) == 2", "fix": "include a.py"}])

    def test_a_separate_finding_about_an_unseen_file_is_unverifiable_not_stale(self):
        rid = self.open_review()
        self.assertEqual(self.fake_round(rid, self._unseen_file_finding("separate")), "no_blocking_findings")
        report = pr.verify_links(pr.rdir(rid))
        self.assertEqual(report["outcome"], "links_unverifiable")
        broken = [c for c in report["checks"] if not c["ok"]]
        self.assertTrue(broken and all(c["kind"] == "unverifiable" for c in broken), broken)
        self.assertTrue(any("did not carry; not checked" in c["detail"] for c in broken), broken)

    def test_a_blocking_finding_at_line_zero_still_has_to_resolve(self):
        rid = self.open_review()
        self.assertEqual(self.fake_round(rid, self._unseen_file_finding("blocking")), "blocking_findings")
        self.assertEqual(pr.verify_links(pr.rdir(rid))["outcome"], "stale_link")

    def test_release_accepts_a_passing_review_that_names_an_unseen_file(self):
        rid = self.open_review()
        self.assertEqual(self.fake_round(rid, self._unseen_file_finding("separate")), "no_blocking_findings")
        with self.assertRaises(pr.ReviewError) as caught:
            pr.cmd_release(self.ns(review_id=rid, target="main", observation=None))
        self.assertEqual(caught.exception.outcome, "awaiting_human_release")
        self.assertEqual(pr.load(pr.rdir(rid), "release.json")["links"]["outcome"], "links_unverifiable")

    def test_an_unchecked_finding_does_not_hide_a_missing_record_entry(self):
        """Review F1: release accepts links_unverifiable, so a missing record entry must still refuse it."""
        rid = self.open_review()
        self.fake_round(rid, self._unseen_file_finding("separate"))
        d = pr.rdir(rid)
        rec = pr.load(d, "round-1.json"); rec.pop("origin")
        (d / "round-1.json").write_text(json.dumps(rec))
        self.assertTrue(any(c["kind"] == "record" and not c["ok"] for c in pr.verify_links(d)["checks"]))
        with self.assertRaises(pr.ReviewError) as caught:
            pr.cmd_release(self.ns(review_id=rid, target="main", observation=None))
        self.assertEqual(caught.exception.outcome, "incomplete_record")

    def test_an_older_record_without_subjects_still_names_each_unseen_file(self):
        """Review F2: the no-subjects shortcut must not swallow the per-file report."""
        rid = self.open_review()
        payload = self._unseen_file_finding("separate")
        payload["findings"].append(dict(payload["findings"][0], id="F2", file="b.py"))
        self.fake_round(rid, payload)
        d = pr.rdir(rid)
        rec = pr.load(d, "round-1.json"); rec.pop("subjects")
        pr.save(d, "round-1.json", rec, "external_text", examined_by="unexamined")
        details = [c["detail"] for c in pr.verify_links(d)["checks"] if not c["ok"]]
        for name in ("a.py", "b.py"):
            self.assertTrue(any(f"names {name}," in x for x in details), details)

    def test_verifying_nothing_is_not_a_pass(self):
        """EV-001 applied to the verifier itself."""
        _, d = self.reviewed()
        pr.save(d, "packet.json", dict(self.packet, repos=[]), "gate_output")
        pr.save(d, "state.json", dict(pr.load(d, "state.json"), rounds_used=0), "gate_output")
        pr.save_map(d, "dispositions.json", {})
        self.assertEqual(pr.verify_links(d)["outcome"], "examined_nothing")

    # ---- the human edge ----

    def test_release_records_what_the_approver_can_check_and_verify_re_runs_it(self):
        rid, d = self.reviewed()
        pr.cmd_disposition(self.ns(review_id=rid, items=["F1=fixed"]))
        self.write("def f(x):\n    return x + 1\n"); self.sh("commit", "-qam", "fix")
        clean = {"verdict": "no_blocking_findings",
                 "acceptance": [{"criterion": "f(1) == 2", "met": True, "evidence": "a.py:2"}],
                 "findings": [], "blocker_resolutions": [{"id": "F1", "resolved": True, "evidence": "a.py:2"}]}
        os.environ["GSTACK_PEER_REVIEW_FAKE_CMD"] = "cat " + str(self.tmp / "reply.json")
        (self.tmp / "reply.json").write_text(json.dumps(clean))
        try:
            self.assertEqual(pr.cmd_round(self.ns(review_id=rid, head=[f"{self.repo}={self.sh('rev-parse', 'HEAD')}"])), "fixes_verified")
        finally:
            os.environ.pop("GSTACK_PEER_REVIEW_FAKE_CMD", None)
        with self.assertRaises(pr.ReviewError) as caught:
            pr.cmd_release(self.ns(review_id=rid, target="main", observation=["the suite ran clean :: git -C %s log -1 --format=%%H" % self.repo]))
        self.assertEqual(caught.exception.outcome, "awaiting_human_release")
        release = pr.load(d, "release.json")
        claims = [o["claim"] for o in release["observations"]]
        self.assertTrue(any("is the reviewed head" in c for c in claims), claims)
        self.assertIn("the suite ran clean", claims)
        self.assertIn("not evidence that a person read", release["observations_note"])
        self.assertEqual(pr.verify_links(d)["outcome"], "links_verified")

    def test_a_review_names_the_vocabulary_version_and_verify_reports_drift(self):
        """XE-011 criterion 5: a record written against another vocabulary version is visible,
        and it is a report, not a failure."""
        rid, d = self.reviewed()
        self.assertEqual(pr.load(d, "packet.json")["vocabulary_version"], pr.VOCAB_VERSION)
        self.assertEqual(pr.load(d, "round-1.json")["vocabulary_version"], pr.VOCAB_VERSION)
        clean = pr.verify_links(d)
        self.assertEqual(clean["vocabulary_drift"], [])
        rec = pr.load(d, "round-1.json"); rec["vocabulary_version"] = "0.9.0"; pr.save(d, "round-1.json", rec, "external_text", examined_by="unexamined")
        drifted = pr.verify_links(d)
        self.assertEqual(drifted["vocabulary_drift"], ["round 1: 0.9.0"])
        self.assertEqual(drifted["outcome"], clean["outcome"])
        import contextlib, io
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            try:   # this fixture's review has an undisposed blocker, so verify also raises; the print is what is tested
                pr.cmd_verify(argparse.Namespace(review_id=rid, json=False))
            except pr.ReviewError:
                pass
        self.assertIn("round 1: 0.9.0", out.getvalue())

    def test_an_observation_that_no_longer_holds_is_caught_by_verify(self):
        rid, d = self.reviewed()
        pr.save(d, "release.json", {"observations": [
            {"claim": "head is what I checked", "command": f"git -C {self.repo} rev-parse HEAD",
             "output_digest": "deadbeefdeadbeef", "automatic": True}]}, "gate_output")
        report = pr.verify_links(d)
        self.assertTrue(any("head is what I checked" in c["link"] and not c["ok"] for c in report["checks"]))

    def test_release_refuses_while_an_evidential_link_is_stale(self):
        """A passing review plus moved code is exactly the document a person signs."""
        rid, d = self.reviewed()
        state = pr.load(d, "state.json"); state["outcome"] = "no_blocking_findings"; pr.save(d, "state.json", state, "gate_output")
        rec = pr.load(d, "round-1.json")
        rec["subjects"]["F1"]["span"] = "0" * 16
        pr.save(d, "round-1.json", rec, "external_text", examined_by="unexamined")
        with self.assertRaises(pr.ReviewError) as caught:
            pr.cmd_release(self.ns(review_id=rid, target="main", observation=[]))
        self.assertIn(caught.exception.outcome, {"stale_link", "release_blocked"})


class ReviewRegressions(unittest.TestCase):
    """Blockers from review 20260912-122421-80159e3-_lrr97ak (codex/gpt-6-astra)."""

    setUp = LinkTests.setUp
    sh, write, ns = LinkTests.sh, LinkTests.write, LinkTests.ns
    open_review, fake_round, reviewed = LinkTests.open_review, LinkTests.fake_round, LinkTests.reviewed

    def test_f1_a_dot_prefixed_path_still_binds(self):
        """lstrip('./') removed the leading dot, so findings in .claude-plugin and
        .github bound as unresolvable and every check on them was skipped."""
        (self.repo / ".claude-plugin").mkdir()
        (self.repo / ".claude-plugin" / "marketplace.json").write_text('{"a": 1}\n')
        self.sh("add", "."); self.sh("commit", "-qm", "hidden dir")
        repos = [dict(self.packet["repos"][0], head=self.sh("rev-parse", "HEAD"))]
        for reported in (".claude-plugin/marketplace.json", f"0-{self.repo.name}/.claude-plugin/marketplace.json", "./.claude-plugin/marketplace.json"):
            with self.subTest(path=reported):
                s = pr.bind_subjects([dict(BLOCKING["findings"][0], file=reported, line=1)], repos)["F1"]
                self.assertTrue(s["bound"], f"{reported} must bind")
                self.assertEqual(s["path"], ".claude-plugin/marketplace.json")

    def test_f2_a_missing_round_record_is_not_a_verified_review(self):
        """The state claimed a round ran; its record was gone; the verifier examined no
        findings and reported success. That is the failure this command is for."""
        _, d = self.reviewed()
        (d / "round-1.json").unlink()
        report = pr.verify_links(d)
        self.assertEqual(report["outcome"], "incomplete_record")
        self.assertTrue(any("round 1 record exists" in c["link"] and not c["ok"] for c in report["checks"]))

    def test_f2_a_round_carrying_only_an_outcome_does_not_verify(self):
        """The first repair caught a wholly missing round. A record with an outcome and
        nothing else still contributed no checks and verified by being empty, which is
        the same defect one layer in."""
        _, d = self.reviewed()
        pr.save(d, "round-1.json", {"round": 1, "outcome": "no_blocking_findings"}, "external_text", examined_by="unexamined")
        report = pr.verify_links(d)
        self.assertEqual(report["outcome"], "incomplete_record")
        self.assertTrue(any("record is complete" in c["link"] and not c["ok"] for c in report["checks"]))

    def test_f2_a_round_field_of_the_wrong_shape_does_not_verify(self):
        """Third pass. The fields were checked for presence, not for shape, so a record
        could carry the right keys holding the wrong things and still verify."""
        for field, value in (("findings", "not a list"), ("acceptance", 5), ("repos", {}), ("subjects", [])):
            with self.subTest(field=field):
                _, d = self.reviewed()
                rec = pr.load(d, "round-1.json"); rec[field] = value; pr.save(d, "round-1.json", rec, "external_text", examined_by="unexamined")
                report = pr.verify_links(d)
                self.assertNotEqual(report["outcome"], "links_verified")
                self.assertTrue(any("record is complete" in c["link"] and not c["ok"] for c in report["checks"]),
                                f"{field} of the wrong shape must fail the completeness check")

    def test_f2_a_finding_that_is_not_an_object_does_not_verify(self):
        _, d = self.reviewed()
        rec = pr.load(d, "round-1.json"); rec["findings"] = ["just a string"]; pr.save(d, "round-1.json", rec, "external_text", examined_by="unexamined")
        report = pr.verify_links(d)
        self.assertTrue(any("findings are well formed" in c["link"] and not c["ok"] for c in report["checks"]))

    def test_f2_a_round_whose_acceptance_drops_a_criterion_does_not_verify(self):
        _, d = self.reviewed()
        rec = pr.load(d, "round-1.json"); rec["acceptance"] = []; pr.save(d, "round-1.json", rec, "external_text", examined_by="unexamined")
        report = pr.verify_links(d)
        self.assertTrue(any("acceptance covers every criterion" in c["link"] and not c["ok"] for c in report["checks"]))

    def test_f2_a_round_that_failed_honestly_is_a_complete_record(self):
        """review_unavailable is a legitimate round with no findings. Demanding fields
        it cannot have would make the check cry wolf on every honest failure."""
        _, d = self.reviewed()
        pr.save(d, "round-1.json", {"round": 1, "outcome": "review_unavailable", "error": "codex CLI not installed on PATH"}, "external_text", examined_by="unexamined")
        report = pr.verify_links(d)
        self.assertTrue(any("record is complete" in c["link"] and c["ok"] for c in report["checks"]))

    def test_f3_a_finding_repointed_away_from_its_subject_is_caught(self):
        """Verification re-hashed the subject's own stored path, which says nothing
        about the finding that cites it."""
        _, d = self.reviewed()
        rec = pr.load(d, "round-1.json")
        rec["findings"][0]["file"] = "nonexistent.py"; rec["findings"][0]["line"] = 999999
        pr.save(d, "round-1.json", rec, "external_text", examined_by="unexamined")
        report = pr.verify_links(d)
        self.assertEqual(report["outcome"], "stale_link")
        self.assertTrue(any("no longer names the subject" in c["detail"] for c in report["checks"] if not c["ok"]))

    def test_f4_a_blocker_resolved_in_a_later_round_still_needs_its_disposition(self):
        """Checking only the final round excused exactly the blockers that were acted on."""
        rid, d = self.reviewed()
        pr.cmd_disposition(self.ns(review_id=rid, items=["F1=fixed"]))
        self.write("def f(x):\n    return x + 1\n"); self.sh("commit", "-qam", "fix")
        clean = {"verdict": "no_blocking_findings",
                 "acceptance": [{"criterion": "f(1) == 2", "met": True, "evidence": "a.py:2"}],
                 "findings": [], "blocker_resolutions": [{"id": "F1", "resolved": True, "evidence": "a.py:2"}]}
        os.environ["GSTACK_PEER_REVIEW_FAKE_CMD"] = "cat " + str(self.tmp / "reply.json")
        (self.tmp / "reply.json").write_text(json.dumps(clean))
        try:
            pr.cmd_round(self.ns(review_id=rid, head=[f"{self.repo}={self.sh('rev-parse', 'HEAD')}"]))
        finally:
            os.environ.pop("GSTACK_PEER_REVIEW_FAKE_CMD", None)
        self.assertEqual(pr.verify_links(d)["outcome"], "links_verified")
        pr.save_map(d, "dispositions.json", {})
        report = pr.verify_links(d)
        self.assertTrue(any("disposition for blocking F1 (round 1)" in c["link"] and not c["ok"] for c in report["checks"]),
                        "the round-one blocker's disposition must still be required after a later round resolves it")
        self.assertNotEqual(report["outcome"], "links_verified")

    def test_f6_a_repository_path_with_spaces_produces_a_usable_observation(self):
        """Formatting a command string and splitting it apart again tore every path
        containing a space into pieces, and these repositories live under
        "MoxyWolf Shared Files"."""
        spaced = self.tmp / "repo with spaces"
        shutil.copytree(self.repo, spaced)
        head = subprocess.run(["git", "-C", str(spaced), "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
        obs = pr.human_observations({"repos": [{"path": str(spaced), "head": head}]}, [])
        self.assertTrue(obs[0]["supported"])
        self.assertIn("repo with spaces", obs[0]["command"])
        self.assertEqual(obs[0]["output_head"], head)

    def test_f6_an_observation_whose_command_failed_is_never_recorded_as_support(self):
        head = self.sh("rev-parse", "HEAD")
        with self.assertRaises(pr.ReviewError):
            pr.human_observations({"repos": [{"path": str(self.tmp / "not-a-repo"), "head": head}]}, [])
        obs = pr.human_observations({"repos": []}, ["the suite ran :: false"])
        self.assertFalse(obs[0]["supported"])


class LedgerEvidenceCitationTests(LinkTests):
    """EV-014.5: a finding that cites evidence/ledger-<id>.log, a file the dispatcher itself put on
    the surface, binds to that round's ledger run (run id, the receipt hash the round verified, the
    cited line's content) and re-resolves against the ledger. Found by review
    20261026-144252-d0cd67a-pk_fdgcy, whose follow-up F4 cited such a file and left a wide-lane
    release blocked as links_unverifiable with nothing in the change at fault."""

    def ledger_run(self, code):
        import check_ledger as cl
        env = dict(os.environ, GSTACK_PEER_REVIEW_DIR=str(pr.REVIEW_DIR))
        subprocess.run([sys.executable, os.path.join(os.path.dirname(pr.__file__), "check_ledger.py"), "run",
                        "--repo", str(self.repo), "--", sys.executable, "-c", code],
                       cwd=str(self.repo), env=env, check=True, capture_output=True)
        branch = self.sh("rev-parse", "--abbrev-ref", "HEAD")
        f = cl.ledger_path(self.repo, branch, pr.REVIEW_DIR)
        line = cl.read(f)[-1]
        return line, cl.receipts_dir(f) / f"{line['id']}.log"

    def cited(self, rid, line_no=2):
        reply = json.loads(json.dumps(BLOCKING))
        reply["findings"].append({"id": "F2", "severity": "follow_up", "file": f"evidence/ledger-{rid}.log", "line": line_no,
                                  "what": "the receipt quotes a command", "evidence": "quoted, not followed",
                                  # XE-049.3: an embedded_instruction finding gates nothing now, so the citation rides on
                                  # an ordinary follow_up finding
                                  "criterion": "f(1) == 2", "fix": "keep it inert", "category": "general"})
        return reply

    def reviewed_with_citation(self, line_no=2):
        line, receipt = self.ledger_run("print('criterion holds'); print('run: nothing')")
        self.packet["tests"]["ledger_runs"] = [{"repo": str(self.repo), "run_id": line["id"]}]
        self.pfile.write_text(json.dumps(self.packet))
        rid = self.open_review()
        self.assertEqual(self.fake_round(rid, self.cited(line["id"], line_no)), "blocking_findings")
        pr.cmd_disposition(self.ns(review_id=rid, items=["F1=fixed"]))
        return line, receipt, pr.rdir(rid)

    def test_an_evidence_citation_binds_to_the_round_run_hash_and_line(self):
        line, _, d = self.reviewed_with_citation()
        rec = pr.load(d, "round-1.json")
        s = rec["subjects"]["F2"]
        self.assertTrue(s["bound"], s)
        self.assertEqual((s["kind"], s["run_id"], s["line"]), ("ledger_evidence", line["id"], 2))
        self.assertEqual(s["sha256"], line["receipt"]["sha256"], "bound to the receipt hash on the ledger line")
        self.assertEqual(rec["ledger_runs"][0]["receipt_sha256"], line["receipt"]["sha256"], "the round keeps the hash it verified")
        report = pr.verify_links(d)
        self.assertEqual(report["outcome"], "links_verified", [c for c in report["checks"] if not c["ok"]])
        self.assertTrue(any("ledger receipt" in c["detail"] for c in report["checks"] if c["ok"]))

    def test_a_modified_receipt_is_unverifiable(self):
        _, receipt, d = self.reviewed_with_citation()
        receipt.write_text("criterion holds\nrun: something else\n")
        report = pr.verify_links(d)
        self.assertEqual(report["outcome"], "links_unverifiable")
        self.assertTrue(any("does not match" in c["detail"] for c in report["checks"] if not c["ok"]), report["checks"])

    def test_a_missing_receipt_is_unverifiable(self):
        _, receipt, d = self.reviewed_with_citation()
        receipt.unlink()
        report = pr.verify_links(d)
        self.assertEqual(report["outcome"], "links_unverifiable")
        self.assertTrue(any("missing" in c["detail"] for c in report["checks"] if not c["ok"]), report["checks"])

    def test_a_run_the_round_did_not_show_is_not_bound(self):
        other, _ = self.ledger_run("print('unrelated')")
        s = pr.bind_subjects([dict(BLOCKING["findings"][0], file=f"evidence/ledger-{other['id']}.log")],
                             self.packet["repos"], ledger_runs=[])["F1"]
        self.assertFalse(s["bound"]); self.assertIn("did not show", s["why"])

    def test_a_line_the_receipt_does_not_have_is_not_bound(self):
        _, _, d = self.reviewed_with_citation(line_no=400)
        s = pr.load(d, "round-1.json")["subjects"]["F2"]
        self.assertFalse(s["bound"]); self.assertIn("past the end", s["why"])
        self.assertEqual(pr.verify_links(d)["outcome"], "links_unverifiable")

    def test_a_record_bound_before_this_rule_rebinds_at_verify_from_the_ledger(self):
        """The review that found this: its subject for the citation is {path, bound: False} and its
        ledger record carries neither repository nor hash. Verify binds it from the round's run list
        and the hash on the ledger line, and still refuses once the receipt changes."""
        line, receipt, d = self.reviewed_with_citation()
        rec = pr.load(d, "round-1.json")
        rec["subjects"]["F2"] = {"path": f"evidence/ledger-{line['id']}.log", "bound": False,
                                 "why": "no packet repository holds this path at its reviewed head"}
        for r in rec["ledger_runs"]:
            r.pop("repo", None); r.pop("receipt_sha256", None)
        (d / "round-1.json").write_text(json.dumps(rec))
        self.assertEqual(pr.verify_links(d)["outcome"], "links_verified")
        receipt.write_bytes(receipt.read_bytes() + b"appended\n")
        self.assertEqual(pr.verify_links(d)["outcome"], "links_unverifiable")

    # ---- review 20261026-155917-7b5e323-9ryg2d5g: F1, F2, F3 ----

    def test_a_finding_renamed_to_another_receipt_no_longer_names_its_subject(self):
        """F1: the stored subject is not the evidence; the finding's own citation must still name it."""
        _, _, d = self.reviewed_with_citation()
        rec = pr.load(d, "round-1.json")
        rec["findings"][1]["file"] = "evidence/ledger-deadbeefdead.log"
        (d / "round-1.json").write_text(json.dumps(rec))
        report = pr.verify_links(d)
        self.assertNotEqual(report["outcome"], "links_verified")
        self.assertTrue(any("no longer names the ledger subject" in c["detail"] for c in report["checks"] if not c["ok"]), report["checks"])

    def test_round_ledger_metadata_that_disagrees_with_the_subject_is_not_verified(self):
        """F1: the subject must agree with the round's own ledger record (run, hash)."""
        _, _, d = self.reviewed_with_citation()
        rec = pr.load(d, "round-1.json")
        rec["ledger_runs"][0]["receipt_sha256"] = "0" * 64
        (d / "round-1.json").write_text(json.dumps(rec))
        self.assertNotEqual(pr.verify_links(d)["outcome"], "links_verified")
        rec["ledger_runs"][0]["receipt_sha256"] = pr.load(d, "round-1.json")["subjects"]["F2"]["sha256"]
        rec["ledger_runs"][0]["receipt_verified"] = False
        (d / "round-1.json").write_text(json.dumps(rec))
        self.assertNotEqual(pr.verify_links(d)["outcome"], "links_verified")

    def test_a_withheld_receipt_cannot_be_cited_as_evidence_the_reviewer_saw(self):
        """F2: a receipt withheld for a likely secret never reached the surface; a citation of it binds to nothing."""
        line, _ = self.ledger_run("print('key=' + 'sb_' + 'secret_' + 'A' * 30)")
        self.packet["tests"]["ledger_runs"] = [{"repo": str(self.repo), "run_id": line["id"]}]
        self.pfile.write_text(json.dumps(self.packet))
        rid = self.open_review()
        self.assertEqual(self.fake_round(rid, self.cited(line["id"], 1)), "blocking_findings")
        rec = pr.load(pr.rdir(rid), "round-1.json")
        self.assertTrue(rec["ledger_runs"][0]["withheld"])
        s = rec["subjects"]["F2"]
        self.assertFalse(s["bound"]); self.assertIn("withheld", s["why"])
        pr.cmd_disposition(self.ns(review_id=rid, items=["F1=fixed"]))
        self.assertEqual(pr.verify_links(pr.rdir(rid))["outcome"], "links_unverifiable")
        legacy = {"path": f"evidence/ledger-{line['id']}.log", "bound": False, "why": "no packet repository holds this path at its reviewed head"}
        self.assertFalse(pr.bind_ledger_evidence(legacy["path"], 1, rec["ledger_runs"], self.packet["repos"])["bound"])

    def test_a_packet_naming_the_repository_by_short_name_still_binds_and_verifies(self):
        """F3: tests.ledger_runs may name the repository by its short name; the round keeps the resolved path."""
        line, _ = self.ledger_run("print('short name'); print('second line')")
        self.packet["tests"]["ledger_runs"] = [{"repo": self.repo.name, "run_id": line["id"]}]
        self.pfile.write_text(json.dumps(self.packet))
        rid = self.open_review()
        self.assertEqual(self.fake_round(rid, self.cited(line["id"], 2)), "blocking_findings")
        d = pr.rdir(rid); rec = pr.load(d, "round-1.json")
        self.assertEqual(rec["ledger_runs"][0]["repo"], str(self.repo))
        self.assertTrue(rec["subjects"]["F2"]["bound"], rec["subjects"]["F2"])
        pr.cmd_disposition(self.ns(review_id=rid, items=["F1=fixed"]))
        self.assertEqual(pr.verify_links(d)["outcome"], "links_verified", [c for c in pr.verify_links(d)["checks"] if not c["ok"]])

    def test_round_ledger_metadata_naming_another_repository_with_the_same_basename_is_not_verified(self):
        """Round 2 F1: the round's repository reference must resolve to the subject's repository; a
        different path with the same last segment is a different repository."""
        _, _, d = self.reviewed_with_citation()
        rec = pr.load(d, "round-1.json")
        twin = self.tmp / "elsewhere" / self.repo.name; twin.mkdir(parents=True)
        rec["ledger_runs"][0]["repo"] = str(twin)
        (d / "round-1.json").write_text(json.dumps(rec))
        report = pr.verify_links(d)
        self.assertNotEqual(report["outcome"], "links_verified")
        self.assertTrue(any("no longer names the ledger subject" in c["detail"] for c in report["checks"] if not c["ok"]), report["checks"])
        rec["ledger_runs"][0]["repo"] = self.repo.name          # a legacy bare name resolves through the packet
        (d / "round-1.json").write_text(json.dumps(rec))
        self.assertEqual(pr.verify_links(d)["outcome"], "links_verified")


if __name__ == "__main__":
    unittest.main(verbosity=2)
