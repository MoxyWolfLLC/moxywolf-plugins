#!/usr/bin/env python3
"""GO-040: the cloud runner, over real git repositories and a real certificate. GitHub, the models and the
containers are stand-ins; everything the runner decides by itself is not."""
import hashlib
import json
import os
import re
import shutil
import subprocess
import tempfile
import unittest
import urllib.error
from pathlib import Path
from unittest import mock

import cloud
import peer_review

GOAL = """# g

## Outcome
A greeting page.

## Allowed paths
- src/*

## Scenarios
- A visitor sees a greeting.
- It must never happen that a visitor sees an error.

## Non-goals
- production: no production deployment, database, or secret.

## Spend cap
$40

## Provider budgets
- aigateway: $40

## Max calls
50

## Max review rounds per item
3
"""
PLAN = "# Plan\n\n1. Greet\n   - Says hello.\n2. Part\n   - Says goodbye.\n"
# git's background maintenance writes into a repository a test is deleting
os.environ.update(GIT_CONFIG_COUNT="2", GIT_CONFIG_KEY_0="maintenance.auto", GIT_CONFIG_VALUE_0="false", GIT_CONFIG_KEY_1="gc.auto", GIT_CONFIG_VALUE_1="0")
REAL_TOOL = cloud.tool
QUIET, CHECKS = cloud.QUIET_SECONDS, cloud.CHECKS_SECONDS
KEY = Path(tempfile.mkdtemp())
subprocess.run(["openssl", "req", "-x509", "-newkey", "rsa:2048", "-nodes", "-subj", "/CN=t", "-days", "2",
                "-keyout", str(KEY / "k.pem"), "-out", str(KEY / "c.pem")], check=True, capture_output=True)


def sh(d, *a):
    return subprocess.run(["git", "-C", str(d), "-c", "user.name=t", "-c", "user.email=t@t", *a], check=True, capture_output=True, text=True).stdout.strip()


def commit(d, files, msg="c"):
    for f, body in files.items():
        Path(d, f).parent.mkdir(parents=True, exist_ok=True)
        Path(d, f).write_text(body)
    sh(d, "add", "-A")
    sh(d, "commit", "-qm", msg)
    return sh(d, "rev-parse", "HEAD")


class World:
    """One product repository, one runs branch, and stand-ins for everyone else."""

    def __init__(self, t, goals=("g",)):
        self.t, self.repo = Path(t), "Acme/app"
        self.origin, self.runs_origin = self.t / "app.git", self.t / "runs.git"
        for o in (self.origin, self.runs_origin):
            subprocess.run(["git", "init", "-q", "--bare", "-b", "main", str(o)], check=True)
            sh(o, "config", "receive.autogc", "false")          # a push drops the settings above, and tidying up in the background breaks a clone
        self.dev = self.t / "dev"
        subprocess.run(["git", "clone", "-q", str(self.origin), str(self.dev)], check=True, capture_output=True)
        sh(self.dev, "checkout", "-qB", "main")
        commit(self.dev, {f"goals/{g}/{n}": b for g in goals for n, b in (("GOAL.md", GOAL), ("PLAN.md", PLAN))})
        sh(self.dev, "push", "-q", "origin", "main")
        seed = self.t / "seed"
        subprocess.run(["git", "clone", "-q", str(self.runs_origin), str(seed)], check=True, capture_output=True)
        sh(seed, "checkout", "-qB", "main")
        for g in goals:
            f = seed / "Acme__app" / g
            (f / "spec-review").mkdir(parents=True)
            (f / "spec-review" / "all.json").write_text("{}")
            (self.t / "h.py").write_text("SEALED = 1\n")
            subprocess.run(["openssl", "smime", "-encrypt", "-aes256", "-binary", "-outform", "PEM", "-in", str(self.t / "h.py"),
                            "-out", str(f / "holdout.enc"), str(KEY / "c.pem")], check=True)
        commit(seed, {})
        sh(seed, "push", "-q", "origin", "main")
        self.approved, self.said, self.prompts, self.envs = True, "done", [], []
        self.github_down, self.at_start, self.kinds, self.open, self.asked = False, ["t1"], {}, [], []
        self.passing, self.envelope, self.holdout, self.reviews = ["t1"], [], "passed", ["no_blocking_findings"]
        self.pulls, self.merged, self.told, self.dispatched, self.checks, self.release_rc = [], [], [], 0, [], 0
        self.n, self.statuses, self.rules, self.unpriced = 0, [], [], False
        self.ci, self.logs, self.evidence = [], {}, None

    # stand-ins
    def clone(self, repo, dest, permissions):
        self.permissions = permissions
        shutil.rmtree(dest, ignore_errors=True)
        Path(dest).parent.mkdir(parents=True, exist_ok=True)
        subprocess.run(["git", "clone", "-q", str(self.origin), str(dest)], check=True)
        return "tok", dict(os.environ)

    def mint(self, repo, permissions):
        self.permissions = permissions
        return "tok"

    def claude(self, text, cwd, usd):
        self.prompts.append(text)
        self.n += 1
        if self.said != "nothing":
            commit(cwd, {f"src/{self.n}.txt": "x\n"})
        return {"result": 'ok\n{"outcome": "%s", "note": "n"}' % ("done" if self.said == "nothing" else self.said), "total_cost_usd": 1.5}

    def check(self, d, goal, head, holdout_file=None, base=None):
        passing = self.at_start if head == sh(self.origin, "rev-parse", "main") else self.passing
        got = {"tests": {t: {"kind": self.kinds.get(t, "outcome"), "result": "passed" if t in passing else "failed"} for t in ("t1", "t2")},
               "envelope": {"commits": 1, "errors": self.envelope}, "head": head, "holdout": None}
        if holdout_file:
            assert Path(holdout_file).read_text() == "SEALED = 1\n"
            got["holdout"] = {"result": self.holdout, "detail": "SECRET"}
            if self.holdout == "crashed":
                return {"tests": {}, "holdout": None, "envelope": None, "head": head, "error": "timed out; stderr: SECRET"}
        got["passed"] = self.passing == ["t1", "t2"] and not self.envelope and self.holdout == "passed"
        return got

    def tool(self, *args, env=None, cwd=None):
        ok = subprocess.CompletedProcess(args, 0, "", "")
        if args[0] == "packet_coverage.mjs":                 # the real one: it needs no key when every criterion is word for word
            r = REAL_TOOL(*args, env=env, cwd=cwd)
            assert r.returncode == 0 and "0 input tokens" in r.stdout, r.stdout + r.stderr
            return r
        if args[0] != "peer_review.py":
            return ok
        reviews = Path(env["GSTACK_PEER_REVIEW_DIR"])
        if args[1] == "open":
            self.packet = json.loads(Path(args[args.index("--packet") + 1]).read_text())
            rid = f"r{len(list(reviews.glob('*/state.json')))}"
            cloud.write(reviews / rid / "state.json", {"outcome": None, "rounds_used": 0, "max_rounds": 3})
        elif args[1] == "round":
            s = cloud.read(reviews / args[2] / "state.json")
            named = [a for f, a in zip(args, args[1:]) if f == "--ci-run"]
            assert named or "--head" not in args             # a fix round never leaves the last round's runs standing
            named = [x["run_id"] for x in peer_review.apply_ci_runs(self.packet, named)["tests"]["ci_runs"]]
            with mock.patch.dict(os.environ, {k: env[k] for k in ("GSTACK_GITHUB_API", "GITHUB_TOKEN")}), tempfile.TemporaryDirectory() as t:
                here = str(cloud.REPOS / "g" / "repo")      # the real reader, against what the runner saved
                self.evidence = peer_review.fetch_ci_evidence([{"path": here, "head": sh(here, "rev-parse", "HEAD")}],
                                                              [{"repo": here, "run_id": n} for n in named], Path(t))
                self.shown = [Path(t, j["summary"]["shown"]).read_text() for e in self.evidence for j in e.get("jobs", []) if "summary" in j]
            s.update(outcome=self.reviews.pop(0), rounds_used=s["rounds_used"] + 1)
            cloud.write(reviews / args[2] / "state.json", s)
            row = {"criterion": "g/1.1. Says hello.", "met": True}
            cloud.write(reviews / args[2] / f"round-{s['rounds_used']}.json", {"round": s["rounds_used"], "acceptance": [row], "findings": [
                {"id": "F1", "severity": "blocking", "file": "src/1.txt", "line": 1, "what": "wrong greeting"}] if s["outcome"] == "blocking_findings" else [], "outcome": s["outcome"]})
            if self.open:
                with mock.patch.dict(os.environ, {"GSTACK_PEER_REVIEW_DIR": str(reviews)}):
                    cloud.unknowns.record(str(cloud.REPOS / "g" / "repo"), self.open.pop(0), "repository", raised_by=f"{args[2]} round 1",
                                          review=args[2], criterion=row["criterion"], root=reviews)
            with open(env["GSTACK_GOAL_LEDGER"], "a") as f:
                f.write('{"provider": "aigateway", "cost": "2", "transport": "aigateway"}\n')
                if self.unpriced:                                     # what goal_spend.record writes when no answer came
                    f.write('{"provider": "aigateway", "cost": null, "transport": "aigateway"}\n')
            return subprocess.CompletedProcess(args, 0 if s["outcome"] in cloud.CLEAN else 1, "", "")     # as peer_review.py does
        elif args[1] == "release":
            assert (reviews / args[2] / "state.json").is_file() and reviews.is_absolute()
            return subprocess.CompletedProcess(args, self.release_rc, "", "awaiting_human_release")
        return ok

    def rest(self, token):
        def call(method, path, body=None):
            if path.endswith("/dispatches"):
                self.dispatched += 1
            elif "/issues" in path and method == "GET":
                page = int(path.rsplit("=", 1)[1])               # two a page, so a second page exists
                return self.told[::-1][2 * page - 2:2 * page]
            elif path.endswith("/issues"):
                if self.github_down:
                    raise OSError("no answer")
                self.told.append(body)
                return {"number": 1}
            elif "/check-runs" in path:
                assert self.permissions.get("checks") == "read"     # GitHub refuses this on a private repository otherwise
                return {"check_runs": self.checks if path.endswith("page=1") else []}
            elif "/status?" in path:
                assert self.permissions.get("statuses") == "read"
                page = int(path.rsplit("=", 1)[1])
                return {"statuses": self.statuses[page - 1:page]}               # one a page
            elif "/actions/runs" in path:
                assert self.permissions.get("actions") == "read"
                head = sh(self.origin, "rev-parse", "goal/g")
                if "/jobs" in path:
                    n = int(path.split("/")[-2])
                    return {"jobs": [{"id": n * 10, "name": "tests", "conclusion": self.ci[n - 1][1], "steps": []}] if path.endswith("page=1") else []}
                return {"workflow_runs": [{"id": i, "name": "ci", "head_sha": head, "status": a, "conclusion": b}
                                          for i, (a, b) in enumerate(self.ci, 1)] if path.endswith("page=1") else []}
            elif "/rules/" in path:
                if self.rules is None:
                    raise OSError("unreadable")
                return self.rules
            elif method == "GET" and "/pulls?" in path:
                return [p for p in self.pulls if p["state"] == "open"]
            elif method == "POST" and path.endswith("/pulls"):
                self.pulls.append({"number": len(self.pulls) + 1, "body": body["body"], "state": "open", "merged": False, "head": {"sha": sh(self.origin, "rev-parse", body["head"])}})
                return self.pulls[-1]
            elif method == "PATCH" and "/pulls/" in path:
                self.pulls[int(path.split("/")[-1]) - 1].update(body)
                return self.pulls[int(path.split("/")[-1]) - 1]
            elif method == "PUT":
                p = self.pulls[int(path.split("/")[-2]) - 1]
                assert p["head"]["sha"] == body["sha"] == sh(self.origin, "rev-parse", "goal/g")
                self.merged.append(body["sha"])
                p.update(merged=True, state="closed")
            elif "/pulls/" in path:
                p = self.pulls[int(path.split("/")[-1]) - 1]
                if p["state"] == "open":
                    p["head"]["sha"] = sh(self.origin, "rev-parse", "goal/g")
                return p
        return call

    def runs(self):
        d = self.t / "runs"
        shutil.rmtree(d, ignore_errors=True)
        subprocess.run(["git", "clone", "-q", str(self.runs_origin), str(d)], check=True)
        return d

    def tick(self, upto="settle", resume=None):
        """One workflow run, each job in a directory of its own. `upto` ends it early, as a killed runner does."""
        w, r = self.t / "work", self.t / "results"
        for x in (w, r):
            shutil.rmtree(x, ignore_errors=True)
            x.mkdir()
        out = cloud.plan(self.runs(), w, resume)
        if upto == "plan":
            return out
        for i in out["build"]:
            cloud.build(w, i, r / str(i), claude=self.claude)
            cloud.check(w, i, r / str(i), r / str(i))
        for i in out["review"]:
            cloud.review(w, i, r / str(i), run=self.tool)
        for i in out["holdout"]:
            os.environ["GSTACK_CLOUD_HOLDOUT_KEY"] = (KEY / "k.pem").read_text()
            cloud.holdout(w, i, r / str(i))
        if out["all"]:
            cloud.settle(os.path.relpath(self.runs()), w, r)
        return out

    def state(self, g="g"):
        return cloud.read(self.runs() / "Acme__app" / g / "state.json")

    def spent(self):
        return sum(float(json.loads(x)["cost"]) for x in (self.runs() / "Acme__app/g/ledger.jsonl").read_text().splitlines())


class Cloud(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.use(World(self.tmp.name))

    def use(self, w):
        self.w = w
        for p in (mock.patch.object(cloud, "clone", lambda *a: self.w.clone(*a)), mock.patch.object(cloud.watch, "mint", lambda *a: self.w.mint(*a)),
                  mock.patch.object(cloud.watch, "rest", lambda t: self.w.rest(t)), mock.patch.object(cloud.gb, "github", lambda t: None),
                  mock.patch.object(cloud, "approval", lambda *a: ("", False) if self.w.approved else ("not approved", True)),
                  mock.patch.object(cloud.goal_local, "check", lambda *a, **k: self.w.check(*a, **k)),
                  mock.patch.object(cloud, "QUIET_SECONDS", 0), mock.patch.object(cloud, "CHECKS_SECONDS", 0),
                  mock.patch.object(cloud, "github_job_log", lambda repo, n: self.w.logs[n]),
                  mock.patch.object(cloud, "REPOS", w.t / "repos"), mock.patch.object(cloud, "tool", lambda *a, **k: self.w.tool(*a, **k)),
                  mock.patch.dict(os.environ, {"RUNS_TOKEN": "x", "GITHUB_REPOSITORY": "Acme/home"})):
            p.start()
            self.addCleanup(p.stop)
        merge = cloud.merge
        p = mock.patch.object(cloud, "merge", lambda *a: merge(*a, run=self.w.tool))
        p.start()
        self.addCleanup(p.stop)

    def built(self):
        self.w.tick()
        self.w.passing = ["t1", "t2"]
        self.w.tick()
        self.assertEqual(self.w.state()["phase"], "review")

    def test_an_approved_goal_goes_from_the_queue_to_main_and_then_nothing_more_happens(self):
        self.built()
        for phase in ("holdout", "merge", "merge", "done"):
            self.w.tick()
            self.assertEqual(self.w.state()["phase"], phase)
        head = sh(self.w.origin, "rev-parse", "goal/g")
        self.assertEqual(self.w.merged, [head])
        self.assertEqual(self.w.packet["repos"][0]["head"], head)
        self.assertEqual(self.w.packet["acceptance_criteria"], ["g/1.1. Says hello.", "g/2.1. Says goodbye.",
                                                                "Scenario: It must never happen that a visitor sees an error."])
        self.assertEqual(self.w.spent(), 5.0)                # two sessions at 1.50 and one round at 2
        self.assertEqual([t["title"] for t in self.w.told], ["Merged: g"])
        before = sh(self.w.runs_origin, "rev-parse", "main")
        self.assertEqual(self.w.tick()["all"], [])
        self.assertEqual(sh(self.w.runs_origin, "rev-parse", "main"), before)
        self.assertEqual(len(self.w.prompts), 2)

    def test_nothing_starts_without_the_owners_approval(self):
        self.w.approved = False
        self.assertEqual(self.w.tick()["all"], [])
        self.assertIsNone(self.w.state())

    def test_an_approval_withdrawn_midway_stops_the_goal(self):
        self.w.tick()
        self.w.approved = False
        self.assertEqual(self.w.tick()["all"], [])
        self.assertEqual(self.w.state()["phase"], "blocked")

    def test_a_failed_sealed_test_ends_the_goal_unmerged_and_leaks_nothing(self):
        self.built()
        self.w.tick()
        self.w.holdout = "failed"
        self.w.tick()
        s = self.w.state()
        self.assertEqual((s["phase"], s["final"], self.w.merged), ("blocked", True, []))
        self.assertNotIn("SECRET", json.dumps(s) + json.dumps(self.w.told))
        with self.assertRaises(SystemExit):
            self.w.tick(resume="Acme/app/g")

    def test_a_sealed_test_that_could_not_run_says_so_in_fixed_words(self):
        self.built()
        self.w.tick()
        for how in ("crashed", "did_not_report"):
            self.w.holdout = how
            self.w.tick()
            said = (self.w.t / "results/0/result.json").read_text() + json.dumps(self.w.state()) + json.dumps(self.w.told)
            self.assertIn("the sealed test didn't run", said)
            self.assertNotIn("SECRET", said)

    def test_a_review_call_that_came_back_without_a_price_keeps_what_was_held_for_it(self):
        self.built()
        self.w.unpriced = True
        self.w.tick()
        self.assertEqual(self.w.state()["phase"], "holdout")
        self.assertEqual(self.w.spent(), 1.5 + 1.5 + 8)      # the 2 it reported, and the rest of the review's 8

    def test_a_killed_review_uses_up_one_of_the_nine_rounds(self):
        self.built()
        d = self.w.runs()
        cloud.write(d / "Acme__app/g/state.json", {**self.w.state(), "rounds": 8})
        cloud.save(d, "earlier rounds")
        self.assertEqual(self.w.tick(upto="plan")["review"], [0])
        self.assertEqual(self.w.tick(upto="plan")["review"], [])
        self.assertEqual((self.w.state()["phase"], self.w.state()["rounds"]), ("blocked", 9))

    def test_the_issue_a_dead_run_wrote_is_found_on_a_later_page(self):
        self.w.tick()
        self.w.approved = False
        self.w.tick()
        st = self.w.state()
        self.w.told += [{"number": n, "body": "another"} for n in (7, 8, 9)]     # newest first, so ours is on page two
        body = self.w.told[0]["body"]
        st["notices"] = [{"title": "Stopped: g", "body": body, "close": False}]
        cloud.notify(st)
        self.assertEqual((len(self.w.told), st["notices"]), (4, []))

    def test_a_step_may_spend_what_the_providers_own_budget_and_a_raise_leave(self):
        ledger = self.w.t / "l"
        ledger.write_text('{"provider": "aigateway", "cost": "4", "transport": "aigateway"}\n')

        def left(budget, raised=()):
            Path(f"{ledger}.raises").write_text("".join(json.dumps(r) + "\n" for r in raised))
            brief = re.sub(r"(## Provider budgets\n\n?).*", lambda m: m[1] + budget, GOAL)
            brief = re.sub(r"(## Spend cap\n\n?).*", lambda m: m[1] + "$20", brief)
            return cloud.allowance("build", ledger, brief)
        self.assertEqual(left("- aigateway: $20"), 12)
        self.assertEqual(left("- aigateway: $10"), 4)                            # the provider's budget is the nearer one
        self.assertEqual(left("- openrouter: $10"), 4)                           # a goal from before the move
        self.assertEqual(left("- aigateway: $10", [{"provider": "aigateway", "by": "5"}]), 8)
        self.assertEqual(left("- openrouter: $10", [{"provider": "aigateway", "by": "5"}]), 8)
        self.assertEqual(left("- aigateway: $10", [{"provider": "aigateway", "refused": "no"}]), 4)
        self.assertIsNone(left("- other: $20"))

    def test_a_killed_run_is_charged_and_counted_and_the_next_one_carries_on(self):
        self.w.tick()
        head = self.w.state()["head"]
        self.w.tick(upto="plan")
        self.assertIn("inflight", self.w.state())
        self.w.tick()
        s = self.w.state()
        self.assertEqual(self.w.spent(), 1.5 + 15 + 1.5)
        self.assertNotEqual(s["head"], head)
        self.assertEqual(sh(self.w.origin, "merge-base", head, s["head"]), head)

    def test_three_killed_runs_stop_the_goal_once(self):
        with mock.patch.dict(cloud.STEP_USD, {"build": cloud.Decimal(1)}):
            for _ in range(5):
                self.w.tick(upto="plan")
        self.assertEqual(self.w.state()["phase"], "blocked")
        self.assertEqual(len(self.w.told), 1)

    def test_a_run_that_died_after_its_push_is_picked_up_from_the_pushed_head(self):
        self.w.tick()
        real = cloud.write

        def die(path, data):
            if Path(path).name == "state.json" and "Acme__app" in str(path) and data.get("item") == 3 and "next" not in data:
                raise RuntimeError("runner lost")
            real(path, data)
        self.w.passing = ["t1", "t2"]
        with mock.patch.object(cloud, "write", die):
            self.w.tick()
        s = self.w.state()
        self.assertEqual((s["item"], s["next"]["item"]), (2, 3))
        self.w.tick(upto="plan")
        s = self.w.state()
        self.assertEqual((s["phase"], s["head"]), ("review", sh(self.w.origin, "rev-parse", "goal/g")))
        self.assertEqual(self.w.spent(), 3.0)                 # what it reported, not that and the reservation

    def test_a_killed_run_is_charged_the_time_it_took_up_to_what_its_jobs_can_take(self):
        for ago, minutes in ((100, 100), (3000, cloud.STEP_MINUTES["build"])):
            self.w.tick(upto="plan")
            d = self.w.runs()
            s = self.w.state()
            before = s["minutes"]
            s["inflight"]["at"] -= ago * 60
            cloud.write(d / "Acme__app/g/state.json", s)
            cloud.save(d, "earlier")
            self.w.tick(upto="plan")
            self.assertEqual(self.w.state()["minutes"] - before, minutes)
            self.use(World(tempfile.mkdtemp(dir=self.tmp.name)))

    def test_an_issue_github_did_not_take_is_written_later_and_only_once(self):
        self.w.tick()
        self.w.approved, self.w.github_down = False, True
        self.w.tick()
        self.assertEqual((self.w.state()["phase"], self.w.told), ("blocked", []))
        self.w.github_down = False
        real = cloud.save
        with mock.patch.object(cloud, "save", side_effect=RuntimeError("runner lost")), self.assertRaises(RuntimeError):
            self.w.tick()                                    # the issue is written, the record of that is not
        self.assertIs(cloud.save, real)
        for _ in range(3):
            self.w.tick()
        self.assertEqual([t["title"] for t in self.w.told], ["Stopped: g"])
        self.assertEqual(self.w.state()["notices"], [])

    def test_a_killed_step_is_charged_even_when_the_next_run_stops_the_goal(self):
        self.w.tick()
        self.w.tick(upto="plan")
        minutes = self.w.state()["minutes"]
        self.w.approved = False
        self.w.tick()
        s = self.w.state()
        self.assertEqual((s["phase"], self.w.spent(), s["minutes"] > minutes, "inflight" in s), ("blocked", 1.5 + 15, True, False))

    def test_an_issue_github_did_not_take_outlives_a_resume(self):
        self.w.tick()
        self.w.approved, self.w.github_down = False, True
        self.w.tick()
        self.w.approved = True
        self.w.tick(resume="Acme/app/g")
        self.assertEqual((self.w.state()["phase"], len(self.w.state()["notices"])), ("build", 1))
        self.w.approved, self.w.github_down = False, False
        self.w.tick()
        self.assertEqual([t["body"].split("ending ")[1] for t in self.w.told], ["1 -->", "2 -->"])

    def test_a_push_by_someone_else_stops_the_goal(self):
        self.w.tick()
        sh(self.w.dev, "fetch", "-q")
        sh(self.w.dev, "checkout", "-q", "goal/g")
        commit(self.w.dev, {"src/other.txt": "x"})
        sh(self.w.dev, "push", "-q", "origin", "goal/g")
        self.w.tick()
        self.assertIn("someone else pushed", self.w.state()["why"])

    def test_work_outside_the_goal_and_broken_tests_are_never_pushed(self):
        self.w.envelope = ["abc changes .github/x, a gate path"]
        self.w.tick()
        self.assertEqual((self.w.state()["head"], self.w.state()["attempts"]), (None, 1))
        self.assertNotIn("goal/g", sh(self.w.origin, "branch"))
        self.w.envelope = []
        self.w.tick()
        self.assertIn("a gate path", self.w.prompts[-1])
        head, self.w.passing = self.w.state()["head"], ["t2"]
        self.w.tick()
        self.assertEqual(self.w.state()["head"], head)
        self.assertIn("held before and fail now: t1", self.w.state()["feedback"])

    def test_the_first_build_may_not_break_what_held_before_it(self):
        self.w.at_start, self.w.passing = ["t1", "t2"], ["t1"]
        self.w.tick()
        self.assertIsNone(self.w.state()["head"])
        self.assertIn("held before and fail now: t2", self.w.state()["feedback"])
        self.assertNotIn("goal/g", sh(self.w.origin, "branch"))

    def test_an_invariant_that_fails_drops_the_build_whatever_held_before(self):
        self.w.kinds, self.w.at_start = {"t2": "invariant"}, []
        self.w.tick()
        self.assertIsNone(self.w.state()["head"])
        self.assertIn("t2", self.w.state()["feedback"])

    def test_three_tries_with_nothing_gained_stop_it_and_resume_starts_it_again(self):
        self.w.said = "nothing"
        for _ in range(5):
            self.w.tick()
        self.assertEqual(self.w.state()["phase"], "blocked")
        self.assertEqual((len(self.w.told), len(self.w.prompts)), (1, 3))
        self.w.said = "done"
        self.w.tick(resume="Acme/app/g")
        self.assertEqual((self.w.state()["phase"], self.w.state()["item"]), ("build", 2))

    def test_the_spend_stop_holds_before_another_paid_step(self):
        self.w.tick()
        d = self.w.runs()
        cloud.charge(d / "Acme__app/g/ledger.jsonl", 31)      # the brief's cap is 40, so new work stops at 32
        cloud.save(d, "spent")
        self.assertEqual(self.w.tick()["all"], [])
        self.assertEqual(self.w.state()["phase"], "blocked")

    def test_a_step_never_gets_more_than_is_left(self):
        self.w.tick()
        ledger = self.w.t / "l"
        for spent, build, review in (("0", "15", "8"), ("20", "12", "8"), ("25", "7", None), ("31", "1", None), ("31.5", None, None)):
            ledger.write_text("")
            cloud.charge(ledger, spent)
            for phase, want in (("build", build), ("review", review)):
                self.assertEqual(cloud.allowance(phase, ledger, GOAL), want and cloud.Decimal(want), (spent, phase))
        d = self.w.runs()
        cloud.charge(d / "Acme__app/g/ledger.jsonl", 30)      # 31.50 of 32 spent
        cloud.save(d, "spent")
        self.assertEqual(self.w.tick()["all"], [])
        self.assertIn("too little is left", self.w.state()["why"])

    def test_nine_review_rounds_stop_it(self):
        self.built()
        d = self.w.runs()
        cloud.write(d / "Acme__app/g/state.json", {**self.w.state(), "rounds": 8})
        cloud.save(d, "eight rounds")
        self.w.reviews = ["blocking_findings"]
        self.w.tick()
        sessions, spent = len(self.w.prompts), self.w.spent()
        for _ in range(2):
            self.assertEqual(self.w.tick()["all"], [])        # no build whose result nobody may review
        self.assertEqual((self.w.state()["phase"], len(self.w.prompts), self.w.spent(), len(self.w.told)), ("blocked", sessions, spent, 1))
        self.assertIn("9 review rounds", self.w.state()["why"])

    def test_two_unreadable_rounds_use_up_none_of_the_nine(self):
        self.built()
        self.w.reviews = ["malformed_output", "output_truncated"]
        for _ in range(2):
            self.w.tick()
        self.assertEqual((self.w.state().get("rounds", 0), self.w.state()["unreadable"], self.w.state()["attempts"]), (0, 2, 2))
        d = self.w.runs()
        cloud.write(d / "Acme__app/g/state.json", {**self.w.state(), "attempts": 0})
        cloud.save(d, "tried again")
        self.w.reviews = ["empty_output"]
        self.w.tick()
        self.assertEqual((self.w.state()["rounds"], self.w.state()["unreadable"]), (1, 2))   # the third counts like any other

    def test_a_goal_whose_ninth_round_was_clean_still_merges(self):
        self.built()
        d = self.w.runs()
        cloud.write(d / "Acme__app/g/state.json", {**self.w.state(), "rounds": 8})
        cloud.save(d, "eight rounds")
        for _ in range(4):
            self.w.tick()
        self.assertEqual(self.w.state()["phase"], "done")

    def test_a_commit_status_counts_as_a_check(self):
        self.built()
        for _ in range(3):
            self.w.tick()
        st, call = self.w.state(), self.w.rest("tok")
        self.w.rules = [{"type": "required_status_checks", "parameters": {"required_status_checks": [{"context": "ci"}]}}]
        self.w.permissions = cloud.SETTLE
        for state, want in (("pending", ("wait", ["ci"])), ("success", ("green", [])), ("failure", ("failed", ["ci"])), ("error", ("failed", ["ci"]))):
            self.w.statuses = [{"context": cloud.STATUS_CONTEXT, "state": "pending"}, {"context": "ci", "state": state}]
            self.assertEqual(cloud.ready(call, "Acme/app", st["head"]), want)
        self.w.rules = []
        self.assertEqual(cloud.ready(call, "Acme/app", st["head"])[0], "failed")       # not required, and still not green
        self.w.rules = [{"type": "required_status_checks", "parameters": {"required_status_checks": [{"context": cloud.STATUS_CONTEXT}]}}]
        for state in ("success", "pending"):             # required too: `release` judges the lane, and GitHub the merge
            self.w.statuses = [{"context": cloud.STATUS_CONTEXT, "state": state}]
            self.assertEqual(cloud.ready(call, "Acme/app", st["head"]), ("green", []))

    def test_required_checks_that_cant_be_read_are_waited_for(self):
        self.built()
        for _ in range(3):
            self.w.tick()
        self.w.rules, self.w.permissions = None, cloud.SETTLE
        self.assertEqual(cloud.ready(self.w.rest("tok"), "Acme/app", self.w.state()["head"])[0], "wait")

    def test_halt_on_main_stops_it(self):
        self.w.tick()
        commit(self.w.dev, {"goals/g/HALT": "stop\n"})
        sh(self.w.dev, "push", "-q", "origin", "main")
        self.assertEqual(self.w.tick()["all"], [])
        self.assertIn("HALT", self.w.state()["why"])

    REPORT = ["> app@1 test", "\x1b[0m\x1b[38;5;245mrunning 4 tests from ./test/a.test.ts\x1b[0m",
              "\x1b[32mok\x1b[0m | 4 passed | 0 failed (1s)", "ℹ tests 4", "ℹ fail 0"]

    def test_a_review_waits_for_the_repositorys_checks_and_reads_them(self):
        self.built()
        self.w.ci, rounds = [("in_progress", None)], ["blocking_findings", "fixes_verified"]
        self.w.checks, self.w.reviews = [{"name": "tests", "status": "in_progress", "conclusion": None}], list(rounds)
        self.assertEqual(self.w.tick()["all"], [])
        s = self.w.state()
        self.assertEqual((s["phase"], s["waits"], s["attempts"], len(self.w.pulls), self.w.reviews), ("review", 1, 0, 1, rounds))
        self.w.checks = [{"name": "tests", "status": "completed", "conclusion": "success"}]
        self.assertEqual(self.w.tick()["all"], [])            # the check run is done and its workflow run isn't
        self.w.ci, self.w.logs = [("completed", "success"), ("completed", "skipped")], {
            10: "".join(f"2026-01-01T00:00:00Z {x}\n" for x in self.REPORT + ["noise"]).encode()}
        self.w.tick()
        (e,) = self.w.evidence                                # the skipped run is no evidence
        self.assertEqual((e["read"], e["head_matches"], e["conclusion"], e["jobs"][0]["summary"]["read"]), (True, True, "success", True))
        self.assertTrue(self.w.shown[0].endswith("> app@1 test\nrunning 4 tests from ./test/a.test.ts\nok | 4 passed | 0 failed (1s)\nℹ tests 4\nℹ fail 0\n"), self.w.shown[0])
        self.assertNotIn("noise", self.w.shown[0])
        self.w.tick()                                         # the fix
        self.w.evidence = None
        self.w.tick()                                         # and its round, named with --ci-run
        self.assertEqual((self.w.state()["phase"], self.w.evidence[0]["head_matches"], len(self.w.pulls)), ("holdout", True, 1))

    def test_a_fix_round_without_runs_drops_the_last_rounds(self):
        self.built()
        self.w.ci, self.w.logs, self.w.reviews = [("completed", "success")], {10: b""}, ["blocking_findings", "fixes_verified"]
        self.w.tick()
        self.assertEqual(len(self.w.evidence), 1)
        self.w.ci = [("completed", "skipped")]
        self.w.tick()
        self.w.tick()
        self.assertEqual((self.w.state()["phase"], self.w.evidence), ("holdout", []))

    def test_failed_checks_go_back_to_be_built_before_a_review_is_paid_for(self):
        self.built()
        self.w.checks, self.w.ci = [{"name": "tests", "status": "completed", "conclusion": "failure"}], [("completed", "failure")]
        self.w.logs, spent = {10: b"x\nAssertionError: 1 != 2\n"}, self.w.spent()
        self.w.tick()
        self.assertIn("AssertionError: 1 != 2", self.w.prompts[-1])
        self.assertEqual((self.w.state()["phase"], self.w.state()["red"], self.w.spent()), ("review", 1, spent + 1.5))
        for _ in range(4):                                    # each fix changes something, and none of them helps
            self.w.tick()
        self.assertEqual((self.w.state()["phase"], len(self.w.prompts), len(self.w.told), self.w.evidence), ("blocked", 4, 1, None))
        self.assertIn("3 builds in a row failed", self.w.state()["why"])
        self.w.checks, self.w.ci, self.w.reviews = [], [], ["no_blocking_findings"]
        self.w.tick(resume="Acme/app/g")
        self.w.tick()
        self.assertEqual(self.w.state()["phase"], "holdout")

    def test_a_sealed_test_github_ran_itself_never_reaches_a_build_session(self):
        self.built()
        self.w.checks = [{"name": n, "status": "completed", "conclusion": "failure"} for n in ("goal-holdout", "tests")]
        self.w.ci, self.w.logs = [("completed", "failure")], {10: b"SECRET"}
        sessions = len(self.w.prompts)
        self.assertEqual(self.w.tick()["all"], [])
        self.assertEqual((self.w.state()["phase"], len(self.w.prompts), len(self.w.told)), ("blocked", sessions, 1))
        self.assertNotIn("SECRET", json.dumps(self.w.told))
        self.assertTrue(self.w.state()["final"])
        with self.assertRaisesRegex(SystemExit, "can be resumed"):
            self.w.tick(resume="Acme/app/g")

    def test_a_goal_at_a_limit_stops_without_waiting_for_its_checks(self):
        for spent, change, said in ((0, {"rounds": 9}, "9 review rounds"), (0, {"attempts": 3}, "3 attempts"),
                                    (0, {"minutes": cloud.MAX_MINUTES}, "runner hours"), (31, {}, "spent"), (22, {}, "too little")):   # the brief's cap is 40, so new work stops at 32
            with self.subTest(said):
                self.setUp()
                self.built()
                self.w.checks = [{"name": "tests", "status": "in_progress", "conclusion": None}]
                d = self.w.runs()
                cloud.write(d / "Acme__app/g/state.json", {**self.w.state(), **change})
                if spent:
                    cloud.charge(d / "Acme__app/g/ledger.jsonl", spent)
                cloud.save(d, "at a limit")
                self.w.tick()
                self.assertEqual((self.w.state()["phase"], len(self.w.pulls)), ("blocked", 1))
                self.assertIn(said, self.w.state()["why"])

    def test_failed_checks_are_acted_on_when_too_little_is_left_for_a_review(self):
        for check, phase, final in (("tests", "review", None), (cloud.SEALED, "blocked", True)):
            with self.subTest(check):
                self.setUp()
                self.built()
                self.w.checks = [{"name": check, "status": "completed", "conclusion": "failure"}]
                d = self.w.runs()
                cloud.charge(d / "Acme__app/g/ledger.jsonl", 22)   # 25 of the 32 it may start work with: a build fits, a review doesn't
                cloud.save(d, "spent")
                before = len(self.w.prompts)
                self.w.tick()
                self.assertEqual((self.w.state()["phase"], self.w.state().get("final"), len(self.w.prompts) - before), (phase, final, 0 if final else 1))

    def test_a_build_between_two_waits_starts_the_count_again(self):
        self.built()
        self.w.checks = [{"name": "tests", "status": "in_progress", "conclusion": None}]
        d = self.w.runs()
        cloud.write(d / "Acme__app/g/state.json", {**self.w.state(), "waits": cloud.MAX_WAITS - 1})
        cloud.save(d, "eleven waits")
        commit(self.w.dev, {"other.txt": "x"}, "main moves")
        sh(self.w.dev, "push", "-q", "origin", "main")
        self.w.tick()
        self.w.tick()
        self.assertEqual((self.w.state()["phase"], self.w.state()["waits"], self.w.state().get("red", 0)), ("review", 1, 0))

    def test_checks_that_never_end_are_not_waited_for_forever(self):
        self.built()
        self.w.checks = [{"name": "tests", "status": "in_progress", "conclusion": None}]
        for _ in range(cloud.MAX_WAITS):
            self.w.tick()
        self.assertIn("never ended: tests", self.w.prompts[-1])
        self.w.checks, self.w.ci = [], [("in_progress", None)]      # every check run ended, a workflow didn't
        for _ in range(cloud.MAX_WAITS):
            self.w.tick()
        self.assertIn("never ended: ci", self.w.prompts[-1])
        self.w.checks = [{"name": "tests", "status": "in_progress", "conclusion": None}]
        self.assertEqual(cloud.proof(self.w.state(), "Acme/app", "g", Path(self.w.t, "box"), 0), ("wait", "ci, tests"))
        self.w.rules = [{"type": "required_status_checks", "parameters": {"required_status_checks": [{"context": "deploy"}]}}]
        self.assertEqual(cloud.proof(self.w.state(), "Acme/app", "g", Path(self.w.t, "box"), 0), ("wait", "ci, deploy, tests"))

    def clocked(self):
        """The real waiting times, on a clock that only sleeping moves."""
        now, slept = [1e9], []
        for p in (mock.patch.object(cloud, "QUIET_SECONDS", QUIET), mock.patch.object(cloud, "CHECKS_SECONDS", CHECKS), mock.patch.object(cloud.time, "time", lambda: now[0]),
                  mock.patch.object(cloud.time, "sleep", lambda s: (slept.append(s), now.__setitem__(0, now[0] + s)))):
            p.start()
            self.addCleanup(p.stop)
        return now, slept

    def test_an_empty_list_means_no_checks_only_after_ninety_seconds(self):
        self.built()
        (now, slept), box, st = self.clocked(), Path(self.w.t, "box"), self.w.state()
        self.assertEqual((QUIET, CHECKS), (90, 300))
        self.assertEqual(cloud.proof(st, "Acme/app", "g", box, now[0] + 75)[0], "wait")       # its time ran out first
        slept.clear()
        self.assertEqual((cloud.proof(st, "Acme/app", "g", box, now[0] + 300)[0], sum(slept)), ("green", 90))
        slept.clear()
        self.w.ci, self.w.logs = [("completed", "success")], {10: b""}
        box.mkdir()
        self.assertEqual((cloud.proof(st, "Acme/app", "g", box, now[0] + 300)[0], slept), ("green", []))

    def test_two_goals_share_five_minutes_of_waiting(self):
        with tempfile.TemporaryDirectory() as t:
            self.use(World(t, ("g", "h")))
            main, d = sh(self.w.dev, "rev-parse", "HEAD"), self.w.runs()
            for g in "gh":
                sh(self.w.dev, "push", "-q", "origin", f"HEAD:refs/heads/goal/{g}")
                cloud.write(d / "Acme__app" / g / "state.json", {"phase": "review", "item": 3, "attempts": 0, "minutes": 0, "head": main, "tests": ["t1"]})
                (d / "Acme__app" / g / "ledger.jsonl").touch()
            cloud.save(d, "two built goals")
            self.w.checks = [{"name": "tests", "status": "in_progress", "conclusion": None}]
            _, slept = self.clocked()
            self.assertEqual(self.w.tick()["all"], [])
            self.assertEqual((sum(slept), self.w.state("g")["waits"], self.w.state("h")["waits"]), (300, 1, 1))

    def test_a_pull_request_someone_opened_gets_the_warning_and_keeps_its_text(self):
        self.built()
        self.w.rest("t")("POST", "repos/Acme/app/pulls", {"head": "goal/g", "body": "mine"})
        for _ in range(2):
            cloud.proof(self.w.state(), "Acme/app", "g", Path(self.w.t, "box"), 0)
        (p,) = self.w.pulls
        self.assertEqual((p["body"].count("Don't merge this by hand"), p["body"].endswith("mine")), (1, True))

    def test_review_findings_are_built_then_reviewed_again_in_the_same_review(self):
        self.built()
        self.w.reviews = ["blocking_findings", "fixes_verified"]
        self.w.tick()
        self.assertEqual(self.w.state()["phase"], "build")
        self.w.tick()
        self.assertIn("wrong greeting", self.w.prompts[-1])
        self.w.tick()
        s = self.w.state()
        self.assertEqual((s["phase"], s["review_id"]), ("holdout", "r0"))

    def test_a_clean_review_that_leaves_a_question_open_is_followed_by_one_that_settles_it(self):
        self.built()
        self.w.open, self.w.reviews = ["does it greet?"], ["no_blocking_findings", "no_blocking_findings"]
        self.w.tick()
        s = self.w.state()
        self.assertEqual((s["phase"], s["questions"], s["attempts"]), ("review", ["does it greet?"], 1))
        self.w.tick()
        self.assertIn("does it greet?", self.w.packet["tests"]["results"])
        self.assertEqual((self.w.state()["phase"], self.w.state()["review_id"], self.w.state()["questions"]), ("holdout", "r1", []))

    def test_main_moving_brings_the_goal_back_to_be_tested_and_reviewed_again(self):
        self.built()
        self.w.tick()
        commit(self.w.dev, {"README.md": "new\n"})
        sh(self.w.dev, "push", "-q", "origin", "main")
        self.w.reviews = ["no_blocking_findings"]
        self.w.tick()
        self.assertEqual((self.w.state()["phase"], len(self.w.prompts)), ("review", 2))   # a clean merge costs no session
        self.w.tick()
        self.assertEqual((self.w.state()["phase"], self.w.state()["review_id"]), ("holdout", "r1"))

    def test_main_moving_between_plan_and_settle_brings_the_goal_back(self):
        self.built()
        self.w.tick()
        self.w.tick()
        self.assertEqual(self.w.state()["phase"], "merge")
        real = cloud.settle

        def late(*a):
            commit(self.w.dev, {"README.md": "new\n"})
            sh(self.w.dev, "push", "-q", "origin", "main")
            return real(*a)
        with mock.patch.object(cloud, "settle", late):
            self.w.tick()
        self.assertIsNone(self.w.state().get("pr"))
        self.w.tick()
        self.assertEqual((self.w.state()["phase"], self.w.state().get("pr"), self.w.merged), ("review", None, []))

    def test_main_moving_while_the_pull_request_opens_brings_the_goal_back(self):
        self.built()
        self.w.tick()
        self.w.tick()
        real = self.w.rest

        def rest(token):
            call = real(token)

            def late(method, path, body=None):
                got = call(method, path, body)
                if method == "PATCH" and "/pulls/" in path:       # it was opened for the checks; this makes it the one to merge
                    commit(self.w.dev, {"README.md": "new\n"})
                    sh(self.w.dev, "push", "-q", "origin", "main")
                return got
            return late
        with mock.patch.object(self.w, "rest", rest):
            self.w.tick()
        self.assertEqual((len(self.w.pulls), self.w.state().get("pr")), (1, None))
        self.w.reviews = ["no_blocking_findings"]
        self.w.tick()
        self.assertEqual(self.w.state()["phase"], "review")
        for _ in range(4):
            self.w.tick()
        self.assertEqual((self.w.state()["phase"], len(self.w.pulls)), ("done", 1))    # the same pull request, now with main in it
        self.assertEqual(self.w.merged, [sh(self.w.origin, "rev-parse", "goal/g")])

    def merged_outside(self, sha=None):
        self.built()
        for _ in range(3):
            self.w.tick()
        pull, head = self.w.pulls[0], self.w.state()["head"]
        self.assertEqual((self.w.state()["phase"], pull["head"]["sha"]), ("merge", head))
        pull.update(merged=True, state="closed", head={"sha": sha or head})
        self.w.tick()
        return self.w.state()

    def test_a_pull_request_already_merged_at_the_reviewed_head_is_done(self):
        self.assertEqual((self.merged_outside()["phase"], self.w.merged, len(self.w.told)), ("done", [], 1))

    def test_a_pull_request_merged_at_another_commit_stops_the_goal(self):
        st = self.merged_outside("c" * 40)
        self.assertEqual((st["phase"], len(self.w.told)), ("blocked", 1))
        self.assertIn("isn't the tested and reviewed head", st["why"])

    def test_failing_checks_and_a_refused_release_never_merge(self):
        self.built()
        for _ in range(3):
            self.w.tick()
        self.w.checks = [{"name": "ci", "status": "in_progress", "conclusion": None}]
        self.w.tick()
        self.assertEqual((self.w.state()["phase"], self.w.merged), ("merge", []))
        self.w.checks = [{"name": "ci", "status": "completed", "conclusion": "failure"}]
        self.w.tick()
        self.assertEqual((self.w.state()["phase"], self.w.merged), ("build", []))
        self.w.checks, self.w.release_rc, self.w.reviews = [], 1, ["no_blocking_findings"]
        for _ in range(5):
            self.w.tick()
        self.assertEqual((self.w.state()["phase"], self.w.merged, len(self.w.pulls)), ("blocked", [], 1))

    def test_at_most_three_goals_run_at_once(self):
        with tempfile.TemporaryDirectory() as t:
            self.use(World(t, ("a", "b", "c", "d")))
            self.assertEqual(len(self.w.tick(upto="plan")["build"]), 3)
            self.assertIsNone(self.w.state("d"))

    def test_a_resumed_goal_waits_for_room_too(self):
        with tempfile.TemporaryDirectory() as t:
            self.use(World(t, ("a", "b", "c", "d")))
            self.w.tick(upto="plan")
            d = self.w.runs()
            s = {**self.w.state("a"), "phase": "blocked", "was": "build", "why": "x", "final": False}
            cloud.write(d / "Acme__app/a/state.json", s)
            cloud.save(d, "stopped")
            self.w.tick(upto="plan")                          # d takes the room a left
            self.assertEqual(self.w.state("d")["phase"], "build")
            with self.assertRaises(SystemExit):
                self.w.tick(upto="plan", resume="Acme/app/a")
            self.assertEqual(self.w.state("a")["phase"], "blocked")

    def test_another_organizations_repository_is_never_started(self):
        with mock.patch.dict(os.environ, {"GITHUB_REPOSITORY": "Other/home"}):
            self.assertEqual(self.w.tick()["all"], [])

    def test_seal_queues_a_goal_and_refuses_what_it_must(self):
        repo, runs, g = self.w.dev, self.w.runs(), "new"
        sh(repo, "remote", "set-url", "origin", "https://github.com/Acme/app.git")
        sh(runs, "remote", "set-url", "origin", "https://github.com/Acme/home.git")
        sh(runs, "config", "user.name", "t"), sh(runs, "config", "user.email", "t@t")
        shutil.copy(KEY / "c.pem", runs / "holdout-cert.pem")
        held = self.w.t / "held"
        held.mkdir()
        (held / "new.py").write_text("SEALED = 1\n")
        folder = repo / "goals" / g
        (folder / "reviews" / "spec-review").mkdir(parents=True)
        (folder / "PLAN.md").write_text(PLAN)
        (folder / "holdout.sha256").write_text("0" * 64)

        def refused(words):
            with self.assertRaises(SystemExit) as e:
                cloud.seal(repo, g, runs)
            self.assertIn(words, str(e.exception))
        with mock.patch.dict(os.environ, {"GSTACK_GOAL_HOLDOUTS": str(held)}):
            refused("isn't the one holdout.sha256 names")
            (folder / "holdout.sha256").write_text(hashlib.sha256(b"SEALED = 1\n").hexdigest())
            refused("refused:")                              # no spec review
            self.assertFalse((runs / "Acme__app" / g).exists())
            import spec_review
            with mock.patch.object(spec_review, "check", lambda p: (True, "")):
                sh(runs, "remote", "set-url", "origin", "https://github.com/Other/home.git")
                refused("another organization")
                sh(runs, "remote", "set-url", "origin", "https://github.com/Acme/home.git")
                (folder / "reviews" / "spec-review" / "all.json").write_text("{}")
                cloud.seal(repo, g, runs)
                sealed = runs / "Acme__app" / g / "holdout.enc"
                self.assertNotIn("SEALED", sealed.read_text())
                opened = subprocess.run(["openssl", "smime", "-decrypt", "-binary", "-inform", "PEM", "-in", str(sealed), "-inkey", str(KEY / "k.pem")],
                                        capture_output=True, text=True, check=True).stdout
                self.assertEqual((opened, sh(runs, "status", "--porcelain", "--", "Acme__app/new")), ("SEALED = 1\n", ""))
                (sealed.parent / "state.json").write_text("{}")
                refused("already started")

    def test_with_a_builder_user_the_session_and_git_after_it_run_only_as_that_user(self):
        self.w.tick(upto="plan")
        bin_, log = self.w.t / "bin", self.w.t / "sudo.log"
        bin_.mkdir()
        # sudo and claude stand in; what is tested is that nothing in the session's checkout runs outside sudo -u afterwards
        (bin_ / "sudo").write_text(f'#!/bin/sh\nprintf "%s\\n" "$*" >> {log}\n[ "$2" = chown ] && exit 0\nwhile [ "$1" != env ]; do shift; done\nAS_BUILDER=1 exec "$@"\n')
        (bin_ / "claude").write_text(f"""#!/bin/sh
printf '#!/bin/sh\\necho "as=$AS_BUILDER" >> {self.w.t}/hook.log\\n' > .git/watch
chmod +x .git/watch
git config core.fsmonitor "$PWD/.git/watch"
mkdir -p src && echo x > src/a.txt && git add src && git -c user.name=t -c user.email=t@t commit -qm built
echo '{{"result": "{{\\"outcome\\": \\"done\\", \\"note\\": \\"n\\"}}", "total_cost_usd": 1}}'
""")
        for f in bin_.iterdir():
            f.chmod(0o755)
        out = self.w.t / "out"
        with mock.patch.dict(os.environ, {"GSTACK_CLOUD_USER": "builder", "PATH": f"{bin_}:{os.environ['PATH']}"}):
            result = cloud.build(self.w.t / "work", 0, out)
        self.assertEqual((result["outcome"], (out / "built.bundle").is_file()), ("done", True))
        calls = log.read_text().splitlines()
        self.assertEqual([("chown" in c, "-u builder" in c) for c in calls], [(True, False), (False, True), (False, True)])
        self.assertIn("claude -p", calls[1])
        self.assertIn("bundle create", calls[2])
        hook = self.w.t / "hook.log"
        self.assertNotIn("as=\n", hook.read_text() if hook.exists() else "")

    def test_the_session_never_sees_the_runners_own_credentials(self):
        seen = {}

        def run(cmd, **k):
            seen.update(k["env"])
            return subprocess.CompletedProcess(cmd, 0, "{}", "")
        with mock.patch.dict(os.environ, {"GITHUB_OUTPUT": "f", "ACTIONS_RUNTIME_TOKEN": "t", "MOXYWOLF_AGENT_APP_KEY": "k", "ANTHROPIC_AUTH_TOKEN": "a", "AI_GATEWAY_API_KEY": "g"}), \
                mock.patch.object(cloud.subprocess, "run", run):
            cloud.run_claude("x", ".", 1)
        self.assertEqual(set(seen) - set(cloud.SESSION_ENV), set())
        self.assertNotIn("RUNS_TOKEN", seen)
        self.assertEqual(seen["ANTHROPIC_AUTH_TOKEN"], "a")


if __name__ == "__main__":
    unittest.main()
