"""GA-014: the Release Owner's approval of a goal is the instruction to merge its reviewed work into main.

The replay is a goal's second stage as it happened on 2026-12-22 and 23: a pull request from goal/<id>
into main with six new migration files, on a goal approved the day before whose brief rules production
out. The old plugin closed the lane and sent the merge to Dorian. `Replay` runs the real peer_review
CLI on that shape; `Covers` asks goal_guard.goal_authority about one difference at a time."""
import base64
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
import unittest.mock
from pathlib import Path
from urllib.parse import unquote

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import test_governed_review as tgr  # noqa: E402  its review fixture

NAME = "example/project"
OWNER = "dorianatmoxywolf"
BOT = {"login": "moxywolf-agent[bot]", "type": "Bot"}
MIGRATIONS = [f"supabase/migrations/2026122301{n}.sql" for n in
              ("0000_private_helpers", "0100_tables", "0200_sign_in", "0300_read_rules", "0400_write_functions", "0500_grants")]
WAIT_LINE = ("If a stage has a file in `supabase/migrations/`, it waits for Dorian's instruction to merge it, and the "
             "work that doesn't need it continues on the goal branch.")
BRIEF = """## Serves
Goal

## Non-goals
- production: no production deployment, database, address or data

## Goal tests
- tests/test_app.py::App.test_saves (outcome)

## Allowed paths
- `value.txt`
- `lib/**`
- `supabase/**`
"""
PLAN = "# Plan\n\n1. Build it\n   - it saves\n"
GOAL_TEST = '# drafted-by: gpt/x\nimport unittest\nclass App(unittest.TestCase):\n    def test_saves(self):\n        """Scenario: s"""\n'
READING = "## Plain-English reading\n\n`tests/test_app.py::App.test_saves` saves.\n\nRead by: gemini/x\n"


def serve(cfg, path):
    """GitHub's answer to one GET, worked out from the fixture's repository; None is a 404."""
    def git(*a):
        return subprocess.run(["git", "-C", cfg["repo"], *a], capture_output=True, text=True)
    path = path.removeprefix(f"repos/{NAME}/")
    if path in cfg.get("down", ()):
        raise OSError("unreachable")
    if m := re.fullmatch(r"commits\?path=(.+)&sha=main&per_page=100", path):
        return [{"sha": s} for s in git("log", "--format=%H", "main", "--", m[1]).stdout.split()]
    if m := re.fullmatch(r"commits/(\w+)/pulls", path):
        return [p for p in cfg["prs"].values() if m[1] in (p.get("merge_commit_sha"), p["head"]["sha"])]
    if m := re.fullmatch(r"pulls/(\d+)", path):
        return cfg["prs"].get(m[1])
    if m := re.fullmatch(r"pulls/(\d+)/reviews\?per_page=100&page=1", path):
        return cfg["reviews"].get(m[1], [])
    if m := re.fullmatch(r"contents/([^?]+)\?ref=(\S+)", path):
        spec = f"{m[2]}:{unquote(m[1])}"
        kind = git("cat-file", "-t", spec).stdout.strip()
        if kind == "tree":
            rows = [ln.split(None, 3) for ln in git("ls-tree", spec).stdout.splitlines()]
            return [{"name": n, "path": f"{unquote(m[1])}/{n}", "sha": s, "type": "dir" if t == "tree" else "file"} for _, t, s, n in rows]
        return {"content": base64.b64encode(git("show", spec).stdout.encode()).decode()} if kind == "blob" else None
    if m := re.fullmatch(r"deployments\?per_page=100&page=(\d+)", path):
        n = int(m[1])
        return cfg.get("deployments", [])[(n - 1) * 100:n * 100]
    if m := re.fullmatch(r"compare/(\w+)\.\.\.main", path):
        return {"status": "ahead" if git("merge-base", "--is-ancestor", m[1], "main").returncode == 0 else "diverged"}
    if re.fullmatch(r"issues/\d+/comments\?per_page=100", path):
        return cfg.get("comments", [])
    raise AssertionError(f"unexpected GitHub read: {path}")


class Fixture(tgr.GovernedReview):
    def setUp(self):
        super().setUp()
        self.git("branch", "-M", "main")
        self.git("reset", "-q", "--hard", self.base)
        self.git("remote", "add", "origin", f"https://github.com/{NAME}.git")
        self.write({"lib/shared.py": "x = 1\n"}); self.commit("shared")
        self.cfg = {"repo": str(self.repo), "prs": {}, "reviews": {}}
        self.packet["data_use"]["no_fallback"] = "a fixture: the reviewer is a stub"

    def write(self, files):
        for rel, text in files.items():
            p = self.repo / rel
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(text)

    def commit(self, msg):
        self.git("add", "-A"); self.git("commit", "-qm", msg)
        return self.git("rev-parse", "HEAD")

    def pull(self, number, branch, merge):
        """Pull request `number` from `branch` into main, merged when `merge`."""
        side = lambda ref, sha: {"ref": ref, "sha": sha, "repo": {"full_name": NAME}}
        p = {"number": number, "state": "open", "merged": False, "merged_at": None, "merge_commit_sha": None, "body": "",
             "head": side(branch, self.git("rev-parse", branch)), "base": side("main", self.git("rev-parse", "main")),
             "html_url": f"https://github.com/{NAME}/pull/{number}"}
        self.cfg["prs"][str(number)] = p
        if merge:
            self.merge(number)
        return p

    def merge(self, number):
        p = self.cfg["prs"][str(number)]
        self.git("checkout", "-q", "main"); self.git("merge", "-q", "--no-ff", "-m", f"merge #{number}", p["head"]["sha"])
        p.update(state="closed", merged=True, merged_at="2999-01-01T00:00:00Z", merged_by=BOT,
                 merge_commit_sha=self.git("rev-parse", "main"))

    def approve_goal(self, brief=BRIEF, plan=PLAN, goal="app", number=2):
        """The goal pull request, approved by the Release Owner at its head and merged."""
        self.git("checkout", "-q", "-b", f"draft-{goal}", "main")
        d = f"goals/{goal}"
        self.write({f"{d}/GOAL.md": brief, f"{d}/PLAN.md": plan, f"{d}/tests/test_app.py": GOAL_TEST})
        head = self.commit("goal")
        self.pull(number, f"draft-{goal}", merge=True)["body"] = READING
        self.cfg["reviews"][str(number)] = [{"id": 7, "state": "APPROVED", "commit_id": head, "user": {"login": OWNER}}]

    def stage(self, number, files=(), delete=(), merge=False, branch="goal/app"):
        """One stage of the goal: a pull request from its branch into main."""
        self.git("checkout", "-q", "-B", branch, "main")
        self.write(dict(files))
        for f in delete:
            self.git("rm", "-q", f)
        self.commit(f"stage {number}")
        return self.pull(number, branch, merge)

    def second_stage(self, brief=BRIEF, plan=PLAN, extra=(), delete=()):
        """The replay's pull request 10: six new migrations and the app code that uses them."""
        self.approve_goal(brief, plan)
        self.stage(3, {"lib/owner-only.ts": "export const owner = 1\n"}, merge=True)
        return self.stage(10, {**{f: "create table t (id int);\n" for f in MIGRATIONS}, "value.txt": "after", **dict(extra)}, delete)

    def rng(self, p):
        return {"path": str(self.repo), "base": p["base"]["sha"], "head": p["head"]["sha"]}


for _name in [n for n in vars(tgr.GovernedReview) if n.startswith("test_")]:
    setattr(Fixture, _name, None)                        # its fixture, not its tests


class Replay(Fixture):
    def release(self, p):
        """Review pull request `p` clean at its head and prepare the release, as the lead does."""
        gh = self.root / "bin" / "gh"
        cfg = self.root / "github.json"
        gh.write_text(f"#!{sys.executable}\nimport json, sys\nsys.path.insert(0, {str(HERE)!r})\n"
                      "import test_ga014_goal_authority as t\n"
                      f"r = t.serve(json.load(open({str(cfg)!r})), sys.argv[2])\n"
                      "sys.exit('gh: Not Found (HTTP 404)') if r is None else print(json.dumps(r))\n")
        gh.chmod(0o755)
        self.save = lambda: cfg.write_text(json.dumps(self.cfg))
        self.save()
        self.git("checkout", "-q", p["head"]["ref"])
        self.packet["repos"] = [self.rng(p)]
        self.open(); self.response(); self.round()
        r = self.call("release", self.rid)
        f = self.root / "reviews" / self.rid / "release.json"
        self.assertTrue(f.is_file(), r.stdout + r.stderr)
        return json.loads(f.read_text())

    def record(self, p):
        self.merge(p["number"]); self.save()
        r = self.call("record-release", self.rid, "--repo", str(self.repo), "--pr", str(p["number"]))
        self.assertEqual(r.returncode, 0, r.stderr)
        return json.loads(r.stdout)

    def test_a_stage_with_migrations_merges_on_the_goals_approval(self):
        p = self.second_stage(plan=PLAN + f"   - {WAIT_LINE}\n")      # an approved plan that says to wait doesn't hold it
        rec = self.release(p)
        self.assertEqual((rec["release_lane"]["lane"], rec["lane_in_force"]), ("closed", "wide"), rec["instruction"])
        self.assertNotIn("does not merge", rec["instruction"])
        self.assertIn("approval of goal app (pull request #2) is the instruction to merge it", rec["instruction"])
        done = self.record(p)
        self.assertEqual((done["outcome"], done["goal_authority"]["approval_review"]), ("agent_merge_autonomous", 7))
        self.assertIn("GA-014", done["authority"])

    def test_a_stage_that_removes_the_goals_own_file_merges_on_the_goals_approval(self):
        self.second_stage(); self.merge(10)
        rec = self.release(self.stage(12, {"value.txt": "fixed"}, delete=["lib/owner-only.ts"]))
        self.assertEqual((rec["release_lane"]["lane"], rec["lane_in_force"]), ("closed", "wide"), rec["instruction"])

    def test_a_merge_the_approval_stopped_covering_is_recorded_out_of_lane(self):
        p = self.second_stage()
        self.release(p)
        self.cfg["reviews"]["10"] = [{"id": 9, "state": "CHANGES_REQUESTED", "commit_id": p["head"]["sha"], "user": {"login": OWNER}}]
        done = self.record(p)
        self.assertEqual(done["outcome"], "agent_merge_out_of_lane")
        self.assertIn("requested changes", str(done["goal_authority"]["problems"]))

    def test_a_closed_handoff_says_what_the_approval_does_not_cover(self):
        rec = self.release(self.second_stage(brief=BRIEF.replace("- production: no production deployment, database, address or data", "- none")))
        self.assertEqual(rec["lane_in_force"], "closed")
        self.assertIn("a migration may reach production", rec["instruction"])

    def test_a_goal_run_in_a_set_up_repository_still_needs_the_runners_record(self):
        self.write({".github/workflows/goal-pr.yml": "on: pull_request\n"}); self.commit("goal workflows")
        p = self.second_stage()
        self.release(p); self.merge(10); self.save()
        r = self.call("record-release", self.rid, "--repo", str(self.repo), "--pr", "10")
        self.assertIn("release relationship doesn't hold", r.stdout + r.stderr)


class Covers(Fixture):
    def ask(self, p, **kw):
        import goal_guard
        return goal_guard.goal_authority(self.rng(p), NAME, p, lambda path: serve(self.cfg, path), kw.get("owner", OWNER), kw.get("heads"))

    def refused(self, p, why, **kw):
        a = self.ask(p, **kw)
        self.assertFalse(a["ok"])
        self.assertIn(why, "; ".join(a["problems"]))

    def test_the_approved_goals_second_stage_is_covered(self):
        a = self.ask(self.second_stage())
        self.assertEqual((a["ok"], a["problems"], a["goal"], a["approval_pr"]), (True, [], "app", 2))

    def test_what_stays_with_the_release_owner(self):
        for f in (".github/workflows/ci.yml", "lib/payments/pay.ts", "supabase/migrations/stripe/1.sql", "lib/prod.env", "lib/CODEOWNERS"):
            with self.subTest(f):
                self.setUp()
                self.refused(self.second_stage(extra={f: "x\n"}), "a goal's approval doesn't open " + f)

    def test_a_path_the_goal_never_named(self):
        self.refused(self.second_stage(extra={"docs/x.md": "x\n"}), "outside the goal's Allowed paths: docs/x.md")

    def test_no_standing_approval(self):
        cases = {"dismissed": [{"id": 8, "state": "DISMISSED", "user": {"login": OWNER}}],
                 "someone else's": [{"id": 8, "state": "APPROVED", "user": {"login": "someone"}}]}
        p = self.second_stage()
        head = self.cfg["prs"]["2"]["head"]["sha"]
        for why, reviews in cases.items():
            with self.subTest(why):
                self.cfg["reviews"]["2"] = [{**r, "commit_id": head} for r in reviews]
                self.refused(p, "no standing APPROVED review")
        self.cfg["reviews"]["2"] = [{"id": 8, "state": "APPROVED", "commit_id": "0" * 40, "user": {"login": OWNER}}]
        self.refused(p, "not the head")

    def test_a_goal_nobody_approved(self):
        self.refused(self.stage(10, {MIGRATIONS[0]: "x\n"}), "there is no approval")

    def test_a_goal_changed_after_its_approval(self):
        self.approve_goal()
        self.write({"goals/app/GOAL.md": BRIEF + "- `docs/**`\n"}); self.commit("widen it")
        self.refused(self.stage(10, {MIGRATIONS[0]: "x\n"}), "differs from the approved tree")

    def test_the_pull_request_itself(self):
        p = self.second_stage()
        for why, change in (("isn't in example/project", {"head": {**p["head"], "repo": {"full_name": "fork/project"}}}),
                            ("isn't a goal branch into main", {"head": {**p["head"], "ref": "build/x"}}),
                            ("isn't a goal branch into main", {"base": {**p["base"], "ref": "release"}}),
                            ("not the reviewed head", {"head": {**p["head"], "sha": "0" * 40}})):
            with self.subTest(why):
                import goal_guard
                a = goal_guard.goal_authority(self.rng(p), NAME, {**p, **change}, lambda x: serve(self.cfg, x), OWNER)
                self.assertFalse(a["ok"]); self.assertIn(why, "; ".join(a["problems"]))
        self.refused(p, "Release Owner is someone", owner="someone")

    def test_a_halted_or_superseded_goal(self):
        p = self.second_stage()
        self.git("checkout", "-q", "main"); self.write({"goals/app/HALT": "stop\n"}); self.commit("halt")
        self.refused(p, "HALT is on main")
        self.setUp(); p = self.second_stage(); self.approve_goal(goal="app-2", number=20)
        self.refused(p, "a later version of this goal is approved: app-2")

    def test_production(self):
        p = self.second_stage()
        main = self.git("rev-parse", "main")
        self.cfg["deployments"] = [{"environment": "Preview", "sha": main}, {"environment": "Production", "sha": p["head"]["sha"]}]
        self.assertTrue(self.ask(p)["ok"], "a Production deployment of a commit main doesn't hold isn't main's")
        self.cfg["deployments"] += [{"environment": "Preview", "sha": main}] * 100
        self.cfg["deployments"].append({"environment": "Production \u2013 app", "sha": main})      # on the second page
        self.refused(p, "a deployment of main to Production")

    def test_a_migration_that_erases_stored_data(self):
        for sql in ("drop table t;", "alter table t DROP  COLUMN c;", "truncate t;", "delete from t;", "op.drop_table('t')"):
            with self.subTest(sql):
                self.setUp()
                self.refused(self.second_stage(extra={MIGRATIONS[5]: sql}), "erases stored data")
        self.setUp()
        self.assertTrue(self.ask(self.second_stage(extra={MIGRATIONS[5]: "-- never drop table t\nselect 1;"}))["ok"])
        self.setUp()
        defines = "create or replace function f() returns void language plpgsql as $$ begin delete from t; end $$;"
        self.assertTrue(self.ask(self.second_stage(extra={MIGRATIONS[4]: defines}))["ok"], "defining a delete isn't running one")

    def test_deletions(self):
        self.refused(self.second_stage(delete=["lib/shared.py"]), "it deletes lib/shared.py")
        self.setUp()
        plan = PLAN + "   - Deletes: `lib/shared.py`\n"
        self.assertTrue(self.ask(self.second_stage(plan=plan, delete=["lib/shared.py"]))["ok"], "the approved plan names it")
        self.setUp(); self.assertTrue(self.ask(self.second_stage(delete=["lib/owner-only.ts"]))["ok"], "the goal made it")
        # the goal made it, then someone else's pull request changed it
        self.setUp(); self.approve_goal(); self.stage(3, {"lib/owner-only.ts": "1\n"}, merge=True)
        self.stage(4, {"lib/owner-only.ts": "2\n"}, merge=True, branch="fix/other")
        self.refused(self.stage(10, delete=["lib/owner-only.ts"]), "it deletes lib/owner-only.ts")

    def test_a_deleted_migration_stays_dorians_even_when_the_plan_names_it(self):
        self.approve_goal(BRIEF, PLAN + f"   - Deletes: `{MIGRATIONS[0]}`\n")
        self.stage(3, {MIGRATIONS[0]: "create table t (id int);\n"}, merge=True)
        self.refused(self.stage(10, delete=[MIGRATIONS[0]]), "removes the migration")

    def test_a_lane_table_that_is_there_and_cannot_be_read_is_not_the_default(self):
        import peer_review
        p = self.second_stage()
        repo = {"path": str(self.repo), "base": p["base"]["sha"], "head": p["head"]["sha"]}
        self.assertEqual(peer_review.lane_table(repo)[1], "default")
        real = peer_review.git
        def broken(path, *a):
            if a[0] == "show":
                raise RuntimeError("fatal: unable to read the object")
            return ".gstack/release-lanes.json" if a[0] == "ls-tree" else real(path, *a)
        with unittest.mock.patch.object(peer_review, "git", broken), self.assertRaisesRegex(peer_review.ReviewError, "can't be read"):
            peer_review.lane_table(repo)

    def test_github_that_cannot_be_read_is_never_a_pass(self):
        p = self.second_stage()
        for path in ("pulls/2", "contents/goals?ref=main", "deployments?per_page=100&page=1", "pulls/10/reviews?per_page=100&page=1"):
            with self.subTest(path):
                self.cfg["down"] = [path]
                a = self.ask(p)
                self.assertEqual((a["ok"], a.get("unreadable")), (False, True))
        self.cfg["down"] = []
        import goal_guard
        gone = lambda path: None if "pulls/10/reviews" in path else serve(self.cfg, path)     # a 404 there isn't "no reviews"
        self.assertFalse(goal_guard.goal_authority(self.rng(p), NAME, p, gone, OWNER)["ok"])

    def test_the_whole_pull_request_is_judged_not_the_range_a_caller_names(self):
        p = self.second_stage(extra={"lib/payments/pay.ts": "x\n"})
        self.git("checkout", "-q", "goal/app"); self.write({"value.txt": "fixed"}); head = self.commit("later")
        p["head"]["sha"] = head
        import goal_guard
        a = goal_guard.goal_authority({"path": str(self.repo), "base": self.git("rev-parse", "HEAD~1"), "head": head}, NAME, p,
                                      lambda path: serve(self.cfg, path), OWNER)
        self.assertIn("doesn't open lib/payments/pay.ts", "; ".join(a["problems"]))


class PlanHolds(Fixture):
    """A stop Dorian keeps in the approved plan holds the goal's closed merges; a wait with no `Stop:` doesn't."""
    ask, refused = Covers.ask, Covers.refused

    def test_a_stop_in_the_approved_plan_holds_the_merge(self):
        for line in ('It waits for Dorian. Stop: his words "wait for me before merging"',
                     "Merging this stage waits for Dorian. Stop: production", "The migration waits for Dorian. Stop: erase",
                     "It waits for Dorian. Stop: just to be safe", "It waits for Dorian. Stop:"):
            with self.subTest(line):
                self.setUp()
                self.refused(self.second_stage(plan=PLAN + f"   - {line}\n"), "the approved plan keeps")

    def test_a_wait_with_no_stop_and_a_stop_about_something_else_do_not(self):
        for line in ("It waits for Dorian's instruction to merge it.", "Erasing the practice copy waits for Dorian. Stop: erase",
                     "Dorian tests it after the merge. Stop: acceptance", "The page asks Dorian before it merges two names. Stop: behavior"):
            with self.subTest(line):
                self.setUp()
                self.assertEqual(self.ask(self.second_stage(plan=PLAN + f"   - {line}\n"))["problems"], [])


class Runner(unittest.TestCase):
    """The onboarded path: the same answer opens the lane at the goal runner's own merge gate."""
    REVIEW = {"release_owner": OWNER, "release_lane": {"lane": "closed", "matched": [{"path": MIGRATIONS[0], "repo": "r", "goal_opens": True}]}}

    def test_the_authority_stands_for_the_instruction_and_its_absence_does_not(self):
        import goal_guard
        ask = lambda a: goal_guard.closed_lane_instructed(self.REVIEW, {"number": 10}, [], a)
        self.assertIsNone(ask({"ok": True, "problems": []}))
        self.assertIn("doesn't cover it: it reaches production", ask({"ok": False, "problems": ["it reaches production"]}))
        self.assertIn("merge-instruction", ask(None))

    def test_another_repositorys_closed_lane_is_not_opened(self):
        import goal_run
        a = goal_run.goal_approval(None, NAME, "/work/other", {**self.REVIEW, "packet": {"repos": [{}, {}]}}, {})
        self.assertFalse(a["ok"])
        self.assertIsNone(goal_run.goal_approval(None, NAME, "/work/r", {"release_lane": {"lane": "wide"}}, {}))


class Table(unittest.TestCase):
    def test_a_repository_cannot_open_more_than_the_default_does(self):
        import peer_review as peer
        default = json.loads(peer.LANE_TABLE_DEFAULT.read_text())
        mine = json.loads(json.dumps(default))
        peer.check_lane_table(mine, "t", default)
        mine["lanes"]["closed"]["goal_opens"]["paths"].append("**/payment*/**")
        with self.assertRaisesRegex(peer.ReviewError, "goal_opens"):
            peer.check_lane_table(mine, "t", default)


class Drafting(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory(); self.addCleanup(d.cleanup)
        self.g = Path(d.name, "goals", "app"); (self.g / "tests").mkdir(parents=True)
        (self.g / "tests" / "test_app.py").write_text(GOAL_TEST)

    def read(self, plan, brief=BRIEF):
        """goal_new.py read, whose output `verify` requires in every goal pull request."""
        import contextlib, io
        import goal_new as gn
        (self.g / "GOAL.md").write_text(brief); (self.g / "PLAN.md").write_text(plan)
        tool = gn.pr.REVIEWERS[gn.READER_TOOL]
        try:
            with contextlib.redirect_stdout(io.StringIO()):
                gn.cmd_read(self.g, post=lambda _p: ("`tests/test_app.py::App.test_saves` saves.", tool["model"]))
        except gn.Refused as e:
            return str(e)
        return ""

    def test_the_line_that_held_the_second_stage_is_refused(self):
        self.assertIn("waits for Dorian's instruction to merge it", self.read(PLAN + f"   - {WAIT_LINE}\n"))

    def test_other_waits_are_refused_and_his_own_calls_are_kept(self):
        for line in ("Ask Dorian before the merge.", "The stage merges only after Dorian approves it.", "It needs Dorian's OK.",
                     "Do not merge until the Release Owner says so.", "Stop: production is where it waits for Dorian."):
            with self.subTest(line):
                self.assertIn("GA-014", self.read(PLAN + f"   - {line}\n"))
        for line in ("Going live waits for Dorian. Stop: production", "It waits for Dorian. Stop: his words \"ask me first\"",
                     "The page shows the names of Dorian and Michael.", "Do not ask Dorian before the merge.",
                     "Deletes: `lib/a.ts`, `lib/b.ts`"):
            with self.subTest(line):
                self.assertEqual(self.read(PLAN + f"   - {line}\n"), "")
        for line in ("It waits for Dorian. Stop: just to be safe", "Deletes: `lib/a.ts` and whatever uses it"):
            self.assertIn("GA-014", self.read(PLAN + f"   - {line}\n"))

    def test_a_plan_with_migrations_says_what_happens_to_production(self):
        plan = PLAN + "   - The migrations add two tables.\n"
        self.assertEqual(self.read(plan), "")
        self.assertIn("`production:` line", self.read(plan, BRIEF.replace("- production: no", "- no")))


class Installed(unittest.TestCase):
    def test_the_gate_reads_an_approval_from_an_installed_plugin(self):
        """An installed plugin is this folder alone: no .github, no checkout around it. The gate must
        still read a goal's approval there, or every closed lane goes back to Dorian. (goal_run.py runs
        from a checkout only, by its own rule.)"""
        with tempfile.TemporaryDirectory() as d:
            there = Path(d, "a", "b", "gstack-execution")
            shutil.copytree(HERE.parent, there, ignore=shutil.ignore_patterns("node_modules", "__pycache__"))
            r = subprocess.run([sys.executable, "-m", "unittest", "test_ga014_goal_authority.Covers.test_the_approved_goals_second_stage_is_covered"],
                               cwd=there / "scripts", capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr)


if __name__ == "__main__":
    unittest.main()
