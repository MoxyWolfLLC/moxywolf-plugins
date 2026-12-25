"""GA-015: the Release Owner's request for a piece of work covers merging its reviewed changes.

The shapes are four pull requests of 2026-12-24 that each went back to the owner: one deletes a script, one
changes a workflow and has no coverage report, one adds a workflow, one adds tables. `Covers` asks
goal_guard.request_authority about one difference at a time; `Replay` runs the real peer_review CLI."""
import json
import os
import subprocess
import sys
import time
import unittest
import unittest.mock

import test_ga014_goal_authority as t14

NAME, OWNER = t14.NAME, t14.OWNER
WORDS = "please tidy up the private thing for Example Customer"
WF = ".github/workflows/ci.yml"
CI = "name: ci\non:\n  pull_request:\n  push:\n    branches: [main]\npermissions:\n  contents: read\njobs:\n  tests:\n    runs-on: ubuntu-latest\n    steps:\n      - run: npm test\n"
SQL = "supabase/migrations/20261230010000_imports.sql"
NO_PRODUCTION = "# Design\n\n- production: no production deployment, database, address or data\n"


class Fixture(t14.Fixture):
    def setUp(self):
        super().setUp()
        self.log = self.root / "gate.jsonl"
        self.log.write_text("")
        patch = unittest.mock.patch.dict(os.environ, {"GSTACK_GATE_LOG": str(self.log)})
        patch.start(); self.addCleanup(patch.stop)
        self.env["GSTACK_GATE_LOG"] = str(self.log)

    def say(self, scope, decision="signed", approver="Dorian Cougias"):
        with self.log.open("a") as f:
            f.write(json.dumps({"skill": "council:lead", "approver": approver, "target": scope, "decision": decision,
                                "requested_at": "2026-12-24T21:41:00Z", "note": WORDS}) + "\n")

    def work(self, files=(), delete=(), number=40, on_main=(), asked=True):
        """A pull request of ordinary work, its request on record."""
        self.git("checkout", "-q", "main")
        if on_main:
            self.write(dict(on_main)); self.commit("before")
        p = self.stage(number, {"value.txt": "after", **dict(files)}, delete, branch="claude/work")
        if asked:
            self.say(f"{NAME}#{number}")
        return p


class Covers(Fixture):
    def ask(self, p, criteria=None, backup=None, owner=OWNER, heads=None):
        import goal_guard, peer_review
        r = self.rng(p)
        asked = goal_guard.data_questions([r], peer_review.release_lane([r])) if criteria is None else criteria
        return goal_guard.request_authority(r, NAME, p, lambda path: t14.serve(self.cfg, path), owner, heads, asked, backup)

    def refused(self, p, why, **kw):
        a = self.ask(p, **kw)
        self.assertFalse(a["ok"])
        self.assertIn(why, "; ".join(a["problems"]))
        return a

    def covered(self, p, **kw):
        a = self.ask(p, **kw)
        self.assertEqual((a["problems"], a["ok"]), ([], True))
        return a

    def test_a_deleted_script(self):
        a = self.covered(self.work(delete=["lib/shared.py"]))
        self.assertEqual(a["request"]["scope"], f"{NAME}#40")
        self.assertNotIn(WORDS, json.dumps(a))

    def test_no_request_on_record_is_never_a_pass(self):
        p = self.work(delete=["lib/shared.py"], asked=False)
        self.refused(p, "no request for this work is on record")
        self.say(f"{NAME}#4"); self.say(f"{NAME}#400"); self.say(f"{NAME}#40 merge"); self.say(f"{NAME}#40", approver="someone else")
        self.refused(p, "no request for this work is on record")
        self.say(f"{NAME}#40"); self.covered(p)
        self.say(f"{NAME}#40", "stopped")
        self.refused(p, "no request for this work is on record")
        self.say(f"{NAME}#40")
        with self.log.open("a") as f:
            f.write('{"skill": "council:lead", "decision": "stop\n')      # it may be the line that stops it
        a = self.refused(p, "can't be read")
        self.assertTrue(a["unreadable"])
        self.say(f"{NAME}#40"); self.covered(p)                          # said again after it, so nothing unread is later
        with unittest.mock.patch.dict(os.environ, {"GSTACK_GATE_LOG": str(self.root / "none")}):
            a = self.refused(p, "there's no approval log here")
        self.assertTrue(a["unreadable"])

    def test_a_new_workflow(self):
        p = self.work({WF: CI})
        self.covered(p)
        self.refused(p, f"the review wasn't asked whether {WF}", criteria=[])

    def test_a_workflow_that_uses_another_secret(self):
        old = CI.replace("npm test", "npm test\n        env:\n          KEY: ${{ secrets.OLD_KEY }}")
        self.covered(self.work({WF: old.replace("OLD", "NEW")}, on_main={WF: old}))

    def test_a_workflow_that_gains_access_or_goes_live_stays_the_owners(self):
        for text, why in ((CI.replace("read", "write"), "gains contents: write"),
                          (CI.replace("\n  contents: read", " write-all"), "write-all"),
                          (CI.replace("\n  contents: read", " {contents: write}"), "contents: write"),
                          (CI.replace("contents: read", '"contents": "wr\\x69te"'), "\\x69"),
                          (CI.replace("permissions:\n  contents: read\n", ""), "top-level `permissions:`"),
                          (CI.replace("  pull_request:", "  pull_request_target:"), "pull_request_target"),
                          (CI.replace("ubuntu-latest", "self-hosted"), "self-hosted"),
                          (CI.replace("contents: read", "contents: &w write"), "&w"),
                          (CI.replace("contents: read", "contents: ! write"), "contents: !"),
                          (CI.replace("contents: read", "contents: >-\n    write"), "write"),
                          (CI.replace("name:", "name: &w write #", 1) + "    permissions:\n      contents: *w\n", "*w"),
                          (CI.replace("ubuntu-latest", "our-mac"), "our-mac"),
                          (CI.replace("ubuntu-latest", "[our-mac]"), "our-mac"),
                          (CI.replace("ubuntu-latest", "\n      group: ours"), "group"),
                          *((CI.replace("ubuntu-latest", ours), " ".join(ours.split())) for ours in ("ubuntu-private", "ubuntu-99.04", "ubuntu-latest-arm", "windows-2099",
                                                                                 "macos-99", "macos-15-ours", "'-ubuntu-latest'", '" ubuntu-latest"', "'[ubuntu-latest]'",
                                                                                 "-ubuntu-latest", "ubuntu-latest\n      ours", "ubuntu-latest\n      -ours",
                                                                                 "'-${{ matrix.os }}'", "'ubuntu-latest\"")),
                          (CI.replace("ubuntu-latest", "\n      - ubuntu-latest\n      - our-mac"), "runs-on"),
                          (CI.replace("ubuntu-latest", "\n      - ${{ matrix.os }}\n      - our-mac"), "runs-on"),
                          (CI.replace("contents: read", 'contents: "wr\\\n    ite"'), "contents:"),
                          (CI + "        env:\n          ALL: ${{ toJSON(secrets) }}\n", "secrets"),
                          (CI + "  other:\n    uses: ./x.yml\n    secrets: inherit\n", "secrets"),
                          (CI.replace("npm test", "vercel deploy --prod"), "change what's live"),
                          (CI.replace("npm test", "echo 'step # 1' && vercel --prod"), "change what's live"),
                          *((CI.replace("runs-on", f"environment: {named}\n    runs-on"), "change what's live") for named in (
                              "production", ">-\n      production", "|2-\n\n      production", "\n      name: >\n        production", "prod", "{ name: 'Production' }"))):
            with self.subTest(why):
                self.setUp()
                self.refused(self.work({WF: text}), why)
        self.setUp()
        self.refused(self.work({WF: CI}, on_main={WF: CI.replace("npm test", "vercel deploy --prod")}), "change what's live")
        self.setUp()
        for runner in ("macos-15", "'windows-latest'", "${{ matrix.os }}", "[ubuntu-24.04-arm]", "\n      - ubuntu-slim", "[ 'macos-26' ]",
                       '\n      - "windows-2025"', "\n      ubuntu-latest", '"${{ matrix.os }}"', "ubuntu-latest  # GitHub's"):
            with self.subTest(runner):
                self.setUp()
                self.covered(self.work({WF: CI.replace("ubuntu-latest", runner)}))
        self.setUp()
        self.covered(self.work({WF: CI.replace("npm test", "echo reviewed before production  # not a deploy\n        env:\n          NODE_ENV: production")}))

    def test_the_same_words_somewhere_else_can_be_more_access(self):
        jobs = lambda top, a, b: (CI.split("permissions:")[0] + f"permissions:\n  contents: {top}\njobs:\n"
                                  + "".join(f"  {n}:\n    runs-on: ubuntu-latest\n{own}    steps:\n      - run: npm test\n" for n, own in (("a", a), ("b", b))))
        own = lambda right: f"    permissions:\n      contents: {right}\n"
        flow = jobs("write", "", "").split("jobs:")[0] + "jobs: {a: {runs-on: ubuntu-latest, steps: [{run: npm test}]}}\n"
        for why, old, new in (("a job's right moved to the top", jobs("read", own("write"), ""), jobs("write", own("read"), "")),
                              ("a job's right moved to another job", jobs("read", own("write"), ""), jobs("read", "", own("write"))),
                              ("a job no longer limits itself", jobs("write", "", own("read")), jobs("write", "", "")),
                              ("a new job takes the top's right", jobs("write", "", own("read")), jobs("write", "", own("read")) + "  c:\n    runs-on: ubuntu-latest\n    steps:\n      - run: npm test\n"),
                              ("a printed right became a real one", jobs("read", "", "").replace("npm test", "echo contents: write"), jobs("read", own("write"), "")),
                              ("another runner of ours, in a list", CI.replace("ubuntu-latest", "\n      - our-mac\n      - small"), CI.replace("ubuntu-latest", "\n      - our-mac\n      - vault")),
                              ("another runner of ours, in a group", CI.replace("ubuntu-latest", "\n      group: a\n      labels: x"), CI.replace("ubuntu-latest", "\n      group: a\n      labels: y")),
                              ("jobs on one line can't be told apart", jobs("write", "", ""), flow)):
            with self.subTest(why):
                self.setUp()
                self.refused(self.work({WF: new}, on_main={WF: old}), "access is the Release Owner's call")
        for why, old, new in (("another step", jobs("read", own("write"), ""), jobs("read", own("write"), "").replace("npm test", "npm run all")),
                              ("the top's right narrowed to one job", jobs("write", "", ""), jobs("read", own("write"), ""))):
            with self.subTest(why):
                self.setUp()
                self.covered(self.work({WF: new}, on_main={WF: old}))
        self.setUp()
        self.covered(self.work({WF: CI.replace("- run: npm test", '- run: |\n          npm test -- "a b" \\\n            --all')}))

    def test_new_tables(self):
        p = self.work({SQL: t14.ADDS}, on_main={"DESIGN.md": NO_PRODUCTION})
        self.covered(p)
        self.refused(p, "can erase stored data", criteria=[])
        self.cfg["deployments"] = [{"environment": "Production", "sha": self.git("rev-parse", "main")}]
        self.refused(p, "take a backup")
        self.covered(p, backup={"run": "b1"})

    def test_new_tables_where_nothing_rules_production_out_need_a_backup(self):
        p = self.work({SQL: t14.ADDS, "DESIGN.md": NO_PRODUCTION})       # its own line doesn't count: it isn't on main yet
        self.refused(p, "take a backup")
        self.covered(p, backup={"run": "b1"})

    def test_erasing_stored_data_stays_the_owners_with_a_backup_too(self):
        self.refused(self.work({SQL: "drop table t;"}), "may erase stored data", backup={"run": "b1"})
        self.setUp()
        p = self.work(delete=[SQL], on_main={SQL: "create table t (id int);\n"})
        self.refused(p, "removes the migration", backup={"run": "b1"})

    def test_what_a_request_never_opens(self):
        for f in ("lib/payments/pay.ts", "lib/prod.env", "lib/CODEOWNERS", "lib/agent_token.py", "lib/.gitattributes", ".gstack/release-lanes.json"):
            with self.subTest(f):
                self.setUp()
                text = json.dumps(json.loads(t14.HERE.joinpath("../skills/gstack-execution/references/release-lanes.json").read_text())) if f.endswith(".json") else "x\n"
                self.refused(self.work({f: text}), "a request for the work doesn't open " + f)

    def test_tests_that_did_not_pass(self):
        p = self.work(delete=["lib/shared.py"])
        ok = {"name": "tests", "status": "completed", "conclusion": "success"}
        for checks, why in (([], "no check has passed"), ([ok, {**ok, "name": "e2e", "conclusion": "failure"}], "checks failed at the head: e2e"),
                            ([ok, {"name": "e2e", "status": "in_progress"}], "still running at the head: e2e"),
                            ([{**ok, "conclusion": "skipped"}], "no check has passed")):
            with self.subTest(why):
                self.cfg["checks"] = checks
                self.refused(p, why)

    def test_the_pull_request_itself(self):
        p = self.work(delete=["lib/shared.py"])
        self.refused({**p, "base": {**p["base"], "ref": "release"}}, "not main")
        self.refused({**p, "head": {**p["head"], "repo": {"full_name": "fork/project"}}}, "isn't in example/project")
        self.refused(p, "not the reviewed head", heads={"0" * 40})
        self.refused(p, "Release Owner is someone", owner="someone")
        self.cfg["reviews"]["40"] = [{"id": 9, "state": "CHANGES_REQUESTED", "user": {"login": OWNER}}]
        self.refused(p, "requested changes")

    def test_github_that_cannot_be_read_is_never_a_pass(self):
        p = self.work({SQL: t14.ADDS}, on_main={"DESIGN.md": NO_PRODUCTION})
        head = p["head"]["sha"]
        for path in ("pulls/40/reviews?per_page=100&page=1", "deployments?per_page=100&page=1", f"commits/{head}/check-runs?per_page=100"):
            with self.subTest(path):
                self.cfg["down"] = [path]
                a = self.ask(p)
                self.assertEqual((a["ok"], a.get("unreadable")), (False, True))


class Replay(Fixture):
    release, record = t14.Replay.release, t14.Replay.record

    def handoff(self):
        return (self.root / "reviews" / self.rid / "release.json").read_text()

    def test_a_deletion_merges_on_the_request_and_quotes_nothing(self):
        p = self.work(delete=["lib/shared.py"])
        rec = self.release(p)
        self.assertEqual((rec["release_lane"]["lane"], rec["lane_in_force"], rec["merge_by"]), ("closed", "wide", "agent"), rec["instruction"])
        self.assertIn(f"request for this work, on record for {NAME}#40", rec["instruction"])
        self.assertNotIn(WORDS, self.handoff())
        done = self.record(p)
        self.assertEqual(done["outcome"], "agent_merge_autonomous")
        self.assertIn("GA-015", done["authority"])
        self.assertNotIn(WORDS, json.dumps(done))

    def test_without_the_request_it_waits_and_says_how_to_go_on(self):
        rec = self.release(self.work(delete=["lib/shared.py"], asked=False))
        self.assertEqual((rec["lane_in_force"], rec["merge_by"]), ("closed", "release_owner"))
        self.assertIn("no request for this work is on record", rec["instruction"])

    def test_a_request_withdrawn_before_the_merge_is_recorded_out_of_lane(self):
        p = self.work(delete=["lib/shared.py"])
        self.release(p)
        self.say(f"{NAME}#40", "stopped")
        self.assertEqual(self.record(p)["outcome"], "agent_merge_out_of_lane")

    def test_no_coverage_report(self):
        self.packet["coverage"] = {"status": "not_run", "reason": "fixture"}
        p = self.work()
        rec = self.release(p)
        self.assertEqual((rec["merge_by"], rec["coverage"]["status"].split(":")[0], rec["coverage"]["request"]["scope"]), ("agent", "not_run", f"{NAME}#40"))
        self.say(f"{NAME}#40", "stopped")
        self.assertEqual(self.record(p)["outcome"], "agent_merge_out_of_lane")

    def test_no_coverage_report_and_no_request(self):
        self.packet["coverage"] = {"status": "not_run", "reason": "fixture"}
        with self.assertRaisesRegex(AssertionError, "coverage was not checked.*no request for this work is on record"):
            self.release(self.work(asked=False))

    def test_a_repository_with_no_checks_on_github_shows_its_tests_in_the_ledger(self):
        self.cfg["checks"] = []
        p = self.work(delete=["lib/shared.py"])
        self.assertIn("no check has passed at the head", self.release(p)["instruction"])
        subprocess.run([sys.executable, str(t14.HERE / "check_ledger.py"), "run", "--repo", str(self.repo), "--", "true"], env=self.env, cwd=self.repo, check=True)
        self.assertEqual(self.release(p)["merge_by"], "agent")

    def test_a_workflow_is_the_reviewers_question_and_adds_a_second_reviewer(self):
        rec = self.release(self.work({WF: CI}))
        self.assertEqual((rec["lane_in_force"], rec["merge_by"]), ("wide", "agent"), rec["instruction"])
        self.assertIn(WF, " ".join(self.asked))
        self.assertEqual(json.loads((self.root / "reviews" / self.rid / "round-1.json").read_text())["shortfall"]["reasons"], ["workflow"])

    def test_a_workflow_on_a_runner_github_doesnt_have_waits_for_the_owner(self):
        for n, label in enumerate(("ubuntu-99.04", "'-ubuntu-latest'")):
            with self.subTest(label):
                if n:
                    self.setUp()
                rec = self.release(self.work({WF: CI.replace("ubuntu-latest", label)}))
                self.assertEqual((rec["merge_by"], rec["goal_authority"]["ok"]), ("release_owner", False), rec["instruction"])

    def test_a_workflow_in_a_folded_production_environment_waits_for_the_owner(self):
        rec = self.release(self.work({WF: CI.replace("runs-on", "environment: >-\n      production\n    runs-on")}))
        self.assertEqual((rec["merge_by"], rec["goal_authority"]["ok"]), ("release_owner", False), rec["instruction"])

    def test_a_workflow_that_codeowners_names_still_needs_the_owners_approval(self):
        names, other = "/.github/ @owner\n", "/docs/ @owner\n"
        for n, (files, by) in enumerate((({".github/CODEOWNERS": names}, "agent_after_owner_approval"),
                                         ({"CODEOWNERS": names}, "agent_after_owner_approval"),
                                         ({"docs/CODEOWNERS": names}, "agent_after_owner_approval"),
                                         ({".github/CODEOWNERS": other, "CODEOWNERS": names}, "agent"))):    # GitHub reads the first it finds
            with self.subTest(files):
                if n:
                    self.setUp()
                rec = self.release(self.work({WF: CI}, on_main=files))
                self.assertEqual((rec["lane_in_force"], rec["merge_by"]), ("wide", by))

    def test_codeowners_that_cant_be_read_is_not_an_absent_one(self):
        import peer_review
        with self.assertRaises(peer_review.ReviewError):
            peer_review.owned_check({"path": str(self.repo), "head": "0" * 40})

    def test_a_backup_check_must_have_passed_today(self):
        import peer_review
        p = self.work({SQL: t14.ADDS})
        self.git("checkout", "-q", "claude/work")
        def check(code):
            subprocess.run([sys.executable, str(t14.HERE / "check_ledger.py"), "run", "--repo", str(self.repo), "--", sys.executable, "-c", f"raise SystemExit({code})"],
                           env=self.env, cwd=self.repo, capture_output=True)
            ledger = next((self.root / "reviews" / "ledger").rglob("*.jsonl"))
            return ledger, json.loads(ledger.read_text().splitlines()[-1])
        ledger, failed = check(1)
        with unittest.mock.patch.object(peer_review, "REVIEW_DIR", self.root / "reviews"):
            for bad in (failed["id"], "nothing"):
                with self.assertRaisesRegex(peer_review.ReviewError, "passed in the last 24 hours"):
                    peer_review.backup_check(str(self.repo), bad)
            ledger.unlink()                                  # a failed check left open would hold the release by itself
            _, good = check(0)
            self.assertEqual(peer_review.backup_check(str(self.repo), good["id"])["run"], good["id"])
            with unittest.mock.patch.object(peer_review.time, "time", lambda now=time.time(): now + 90000), \
                    self.assertRaisesRegex(peer_review.ReviewError, "24 hours"):
                peer_review.backup_check(str(self.repo), good["id"])
        rec = self.release(p, "--backup-check", good["id"])
        self.assertEqual((rec["merge_by"], rec["goal_authority"]["backup"]["run"]), ("agent", good["id"]), rec["instruction"])
        self.assertEqual(self.record(p)["outcome"], "agent_merge_autonomous")

    def test_an_instruction_can_name_its_record_instead_of_the_words(self):
        args = ("merge-instruction", "--covers", "40", "--owner", OWNER, "--from-record", NAME)
        self.say(f"{NAME}#40")                               # a request isn't a word on a merge it doesn't cover
        r = self.call(*args)
        self.assertIn("no merge instruction is on record", r.stdout + r.stderr); self.assertNotEqual(r.returncode, 0)
        self.say(f"{NAME}#40 merge")
        r = self.call(*args)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertNotIn(WORDS, r.stdout)
        import peer_review
        self.assertEqual(peer_review.parse_merge_instruction(json.loads(r.stdout)["body"])["covers"], [40])


for _name in [n for n in vars(t14.tgr.GovernedReview) if n.startswith("test_")]:
    setattr(Fixture, _name, None)


if __name__ == "__main__":
    unittest.main()
