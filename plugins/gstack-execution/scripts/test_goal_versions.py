#!/usr/bin/env python3
"""GO-039: a failed build is kept as a version and started over once, with nothing lost or reset."""
import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import goal_run as gr
import goal_versions as gv
import test_goal_run as tgr
import test_goal_spend as tgs

DB = ("supabase-practice", "10", "test")


class Fixture(tgr.RunnerFixture):
    def setUp(self):
        super().setUp()
        saved, gr.SANDBOXED = gr.SANDBOXED, False
        self.addCleanup(setattr, gr, "SANDBOXED", saved)

    create = tgr.Runner.create

    def onboarded(self):
        self.start(); self.bare = self.origin(); self.git("push", "-q", "origin", "main", "goal/g1")

    def local(self):
        os.environ.pop("GSTACK_GOAL_RUN_DIR")
        self.git("branch", "goal/g1"); self.bare = self.origin(); self.git("push", "-q", "origin", "main", "goal/g1")

    def build(self, text="done = False\nsafe = False\n"):
        sha = self.item(text); self.git("push", "-q", "origin", "goal/g1")
        return sha

    def build_next(self, text):
        """As the command's own `next` line says: a fast-forward, never a reset."""
        self.git("fetch", "-q", "origin"); self.git("switch", "-q", "goal/g1"); self.git("merge", "-q", "--ff-only", "origin/goal/g1")
        self.git("switch", "-q", "main")
        return self.build(text)

    def remote(self, ref):
        return subprocess.run(["git", "-C", str(self.bare), "rev-parse", ref], capture_output=True, text=True).stdout.strip()

    def restart(self, resources=(DB,), **kw):
        return gv.restart(self.repo, "g1", "the model was wrong", "use one table", list(resources), **kw)

    def notes(self, **kw):
        try:
            return " ".join(self.restart(**kw)["notes"])
        except gr.Refused as e:
            self.fail(f"refused: {e}")

    def refused(self, words, **kw):
        before = self.remote("goal/g1"), self.remote("attempt/g1/1^{commit}")
        with self.assertRaisesRegex(gr.Refused, words):
            self.restart(**kw)
        self.assertEqual((self.remote("goal/g1"), self.remote("attempt/g1/1^{commit}")), before, "nothing moved")


class Onboarded(Fixture):
    def test_a_regression_starts_over_with_the_goal_the_spend_and_the_messages_kept(self):
        self.onboarded(); bad = self.build()
        d = gr.run_dir("g1")
        (d / "spend.jsonl").write_text(json.dumps({"provider": "aigateway", "cost": "0.40", "transport": "api"}) + "\n")
        self.assertEqual(gr.merged(self.repo, "g1", bad, 1)["outcome"], "stopped")
        was = gr.load("g1")
        out = self.restart()
        now = gr.load("g1")
        self.assertEqual(self.remote("attempt/g1/1^{commit}"), bad, "the dropped attempt is kept")
        self.assertEqual(self.remote("goal/g1^{tree}"), self.remote("main^{tree}"), "the next one starts clean")
        self.assertEqual(self.remote("goal/g1^1"), bad, "on top of the old one: nothing was force-pushed")
        self.assertEqual((now["outcome"], now["done"], now["passing"], now["results"]), (None, [], [], []))
        for k in ("tree", "tests", "items", "max_rounds", "max_items", "messages", "pr", "review_id"):
            self.assertEqual(now[k], was[k], k)
        self.assertEqual(out["spent_usd"], "0.40")
        self.assertEqual(gr.spend_by_item("g1")["items"], {"attempt 1": {"cost": "0.40", "calls": 1}})
        self.assertIn("Started over once: the model was wrong", gr.record("g1") if isinstance(gr.record("g1"), str) else (d / "RESULT.md").read_text())
        good = self.build_next("done = True\nsafe = True\n")
        self.assertNotEqual((gr.merged(self.repo, "g1", good, 1) or {}).get("outcome"), "stopped")

    def test_only_once(self):
        self.onboarded(); gr.merged(self.repo, "g1", self.build(), 1); self.restart()
        gr.merged(self.repo, "g1", self.build_next("safe = False\n"), 1)
        self.refused("already started over once")

    def test_what_ends_a_goal_still_ends_it(self):
        self.onboarded(); self.build()
        good = gr.load("g1")
        for name, change, words in (
                ("holdout or review after finalize", {"finalized_head": "f" * 40}, "XE-049.6"),
                ("a halt, or Dorian's stop", {"outcome": "stopped", "reason": "HALT is on main"}, "doesn't start over"),
                ("complete", {"outcome": "complete", "reason": "merged"}, "doesn't start over")):
            with self.subTest(name):
                gr.save({**good, **change}); self.refused(words)
        gr.save(good)
        for words, cause in (("rounds_exhausted after 2 rounds", "build"), ("blocking findings remain after three passes", "other")):
            gr.save(good); gr.failed("g1", 1, words, cause)
            self.refused("doesn't start over")
        gr.save(good)
        (gr.run_dir("g1") / "spend.jsonl").write_text(json.dumps({"provider": "aigateway", "cost": "9999", "transport": "api"}) + "\n")
        self.refused("spend reached its stop")

    def test_a_push_is_both_or_neither_and_a_moved_branch_refuses_it(self):
        self.onboarded(); bad = self.build(); gr.merged(self.repo, "g1", bad, 1)
        real, moved = gv.git, []

        def race(repo, *a, **kw):                          # someone moves the branch, to a commit the restart descends from
            if a[0] == "push" and not moved:
                moved.append(real(repo, "push", "-q", "--force", "origin", f"{self.git('rev-parse', 'main')}:refs/heads/goal/g1"))
            return real(repo, *a, **kw)
        with mock.patch.object(gv, "git", race), self.assertRaisesRegex(gr.Refused, "push failed"):
            self.restart()
        self.assertEqual((self.remote("goal/g1"), subprocess.run(["git", "-C", str(self.bare), "tag"], capture_output=True, text=True).stdout), (self.git("rev-parse", "main"), ""))
        self.assertEqual(gv.versions(self.repo), [], "no version was used up")
        self.assertEqual(gr.load("g1")["outcome"], "stopped")

    def test_a_try_that_stopped_before_the_runs_state_finishes_on_the_next_one(self):
        self.onboarded(); bad = self.build(); gr.merged(self.repo, "g1", bad, 1)
        with mock.patch.object(gr, "save", side_effect=gr.Refused("disk")), self.assertRaisesRegex(gr.Refused, "disk"):
            self.restart()
        base = self.git("rev-parse", "main")
        self.git("fetch", "-q", "origin"); self.build_next("done = True\nsafe = True\n")   # and the branch did too
        self.git("switch", "-q", "main"); self.commit("main moved on", {"x.txt": "x"}); self.git("push", "-q", "origin", "main")
        gv.restart(self.repo, "g1", "other words", "other plan", [])
        now = gr.load("g1")
        self.assertEqual((now["outcome"], now["main_at_start"], now["attempts"][0]["why"]), (None, base, "the model was wrong"),
                         "the record on the tag is the one that counts")
        self.assertEqual(self.remote("goal/g1^1^1"), bad)

    def fails_at(self, step):
        """A patch under which a restart fails at one step: a git command before it runs, the push after origin
        took it, the kept state's write, or the swarm folder's rename."""
        real, write, rename = gv.git, Path.write_text, Path.rename

        def git(repo, *a, **kw):
            if a[0] == step:
                raise gr.Refused("broken")
            out = real(repo, *a, **kw)
            if step == "push answer lost" and a[0] == "push":
                raise gr.Refused("broken")
            return out

        def broken_write(path, *a, **kw):
            if path.name == "attempt-1.state.json":
                write(path, "{")                                       # half a file, as a full disk leaves it
                raise OSError("broken")
            return write(path, *a, **kw)

        def broken_rename(path, target):
            if path.name == "swarm":
                raise OSError("broken")
            return rename(path, target)
        if step == "archive":
            return mock.patch.object(Path, "write_text", broken_write)
        if step == "swarm":
            return mock.patch.object(Path, "rename", broken_rename)
        return mock.patch.object(gv, "git", git)

    def test_a_failure_at_any_step_loses_nothing_and_the_next_try_finishes(self):
        for step, pushed in (("commit-tree", False), ("mktag", False), ("push", False), ("push answer lost", True), ("archive", True), ("swarm", True)):
            with self.subTest(step):
                self.setUp(); self.onboarded(); bad = self.build(); gr.merged(self.repo, "g1", bad, 1)
                d, was = gr.run_dir("g1"), gr.load("g1")
                (d / "swarm").mkdir(); (d / "swarm" / "log").write_text("kept")
                with self.fails_at(step), self.assertRaisesRegex((gr.Refused, OSError), "broken"):
                    self.restart()
                self.assertEqual(gr.load("g1"), was, "the run's state is as it was")
                self.assertEqual(len(gv.versions(self.repo)), int(pushed))
                self.assertEqual(self.remote("goal/g1") != bad, pushed, "both or neither")
                self.restart()
                now = gr.load("g1")
                self.assertEqual((now["outcome"], now["done"], len(now["attempts"])), (None, [], 1))
                self.assertEqual(json.loads((d / "attempt-1.state.json").read_text()), was)
                self.assertEqual((d / "swarm-attempt-1" / "log").read_text(), "kept")
                self.assertEqual((self.remote("attempt/g1/1^{commit}"), self.remote("goal/g1^1"), len(gv.versions(self.repo))), (bad, bad, 1))

    def test_a_hold_and_another_repositorys_record_refuse_and_a_failed_build_does_not(self):
        self.onboarded(); self.build(); good = gr.load("g1")
        st = gr.load("g1"); gr.escalate(st, "spend", "ask", waits=True); gr.save(st)
        self.refused("until Dorian acknowledges it")
        gr.save(good)
        with mock.patch.object(gv.pr, "github_name", return_value="o/fork"):
            self.refused("another repository")
        gr.failed("g1", 1, "the parser can't hold the format", "build")
        self.restart()
        st = gr.load("g1"); st["brief_checks"] = {str(i["n"]): {"entries": []} for i in st["items"]}; gr.save(st)
        self.assertEqual(self.next()[1]["step"], "build", "the run goes on, asking nobody")

    def test_a_halt_or_a_changed_goal_on_main_stops_it(self):
        for name, path in (("HALT is on main", "goals/g1/HALT"), ("a changed goal is a new goal", "goals/g1/tests/test_g.py")):
            with self.subTest(name):
                self.setUp(); self.onboarded(); self.build()
                self.git("switch", "-q", "main"); self.commit("x", {path: "changed\n"}); self.git("push", "-q", "origin", "main")
                self.refused(name)

    def test_only_the_cause_build_starts_over(self):
        self.onboarded(); self.build(); good = {**gr.load("g1"), "parallel": {"1": {"id": "a", "integrate_after": []}}}
        gr.save(good); gr.blocked("g1", 1, "three rounds", "rounds_exhausted")
        self.assertIsNone(gr.load("g1")["outcome"])
        self.assertEqual(gr.load("g1")["messages"][-1]["trigger"], "review_cap")
        self.refused("review rounds ran out")
        for cause in ("rounds_exhausted", "other"):
            with self.subTest(cause):
                gr.save(good); gr.failed("g1", 1, "x", cause); self.refused("doesn't start over")
        gr.save(good)
        with mock.patch("sys.stderr"), mock.patch("builtins.print"):
            self.assertNotEqual(gr.main(["failed", "g1", "--item", "1", "--reason", "x", "--cause", "ran out"]), 0)
        self.assertIsNone(gr.load("g1")["outcome"], "a cause off the list records nothing")
        gr.blocked("g1", 1, "the parser can't hold the format", "build"); self.restart()
        self.assertEqual(gr.load("g1")["blocked"], {})

    def test_an_items_unpushed_commit_refuses_in_a_run_too(self):
        self.onboarded(); self.build(); self.git("switch", "-q", "-c", "item/1", "goal/g1"); self.commit("item", {"half.txt": "1"})
        self.refused("push them first")

    def test_a_blocked_item_that_isnt_a_failed_build_ends_the_goal_whatever_its_words(self):
        self.onboarded(); self.build(); good = gr.load("g1")
        for words in ("review rounds ran out", "used all 3 review rounds", "exhausted its review rounds"):
            with self.subTest(words):
                gr.save({**good, "parallel": {"1": {"id": "a", "integrate_after": []}}}); gr.blocked("g1", 1, words)
                self.refused("item 1 is blocked")

    def test_the_item_limit_and_the_clock_are_read_before_next_would_read_them(self):
        self.onboarded(); self.build(); good = gr.load("g1")
        gr.save({**good, "done": [1], "max_items": 1, "items": [{"n": 1, "title": "a"}, {"n": 2, "title": "b"}]})
        self.refused("Max items")
        gr.save(good)
        (gr.run_dir("g1") / "clock.json").write_text(json.dumps({"started": "2026-01-01T00:00:00Z", "until": "2026-01-01T01:00:00Z"}))
        self.refused("time budget")

    def test_finishing_a_stopped_try_says_what_was_built_since(self):
        self.onboarded(); self.build()
        with mock.patch.object(gr, "save", side_effect=gr.Refused("disk")), self.assertRaisesRegex(gr.Refused, "disk"):
            self.restart()
        later = self.build_next("done = True\nsafe = True\n")
        self.assertIn(later[:12], " ".join(self.restart().get("notes", [])))

    def test_a_missing_run_record_is_never_read_as_local_mode(self):
        self.commit("workflows", {".github/workflows/" + next(iter(gr.gguard.GOAL_WORKFLOWS)): "on: push\n"})
        self.local(); self.build()
        self.refused("runs goals through goal_run.py", spent="0")

    def test_a_failed_item_that_never_reached_the_goal_branch_starts_over_in_a_run_from_where_main_is_now(self):
        self.onboarded(); self.git("switch", "-q", "-c", "item/1", "goal/g1"); sha = self.commit("half", {"half.txt": "1"})
        self.git("push", "-q", "origin", "item/1"); self.git("switch", "-q", "main"); self.commit("moved", {"x.txt": "x"}); self.git("push", "-q", "origin", "main")
        gr.save({**gr.load("g1"), "passing": ["t"], "brief_checks": {"1": {"entries": []}}}); gr.failed("g1", 1, "x", "build")
        self.refused("with --head"); self.restart(dropped=sha); now, main = gr.load("g1"), self.git("rev-parse", "main")
        self.assertEqual(self.remote("attempt/g1/1^{commit}"), sha)
        self.assertEqual((now["passing"], now["brief_checks"], now["main_at_start"], now["delivery"]["changes"]["final"]["base"], now["reason"], now["may_restart"]),
                         ([], {}, main, main, None, False))

    def test_a_plan_that_ran_out_starts_over_and_one_with_items_left_does_not(self):
        self.onboarded(); self.build(); good = gr.load("g1")
        gr.save({**good, "done": [i["n"] for i in good["items"]]})
        self.assertEqual(self.next()[1]["outcome"], "exhausted"); self.restart()
        self.setUp(); self.onboarded(); self.build(); good = gr.load("g1")
        gr.save({**good, "done": [1], "max_items": 1, "items": [{"n": 1, "title": "a"}, {"n": 2, "title": "b"}]})
        self.assertEqual(self.next()[1]["outcome"], "exhausted"); self.refused("doesn't start over")

    def test_the_run_cap_a_waiting_call_and_an_open_goal_pull_request_refuse(self):
        self.onboarded(); self.build(); gr.failed("g1", 1, "x", "build"); good = gr.load("g1")
        with mock.patch.object(gr, "runs_in_progress", return_value=["a", "b", "c"]):
            self.refused("3 goal runs are in progress")
        with mock.patch.object(gr.gcalls, "waiting", return_value=[{"n": 1}]):
            self.refused("judgment call")
        gr.save({**good, "final_pr": 9}); self.refused("already finalized"); gr.save(good)
        with mock.patch.object(gr, "runs_in_progress", return_value=["a", "b", "g1"]):
            self.restart()                                     # a run counts once, however many attempts it had

    def test_a_goal_changed_on_both_branches_isnt_the_runs_goal(self):
        self.onboarded(); self.build(); self.commit("x", {"goals/g1/tests/test_g.py": "pass\n"}); self.git("push", "-q", "origin", "main")
        self.git("switch", "-q", "goal/g1"); self.git("merge", "-q", "--no-edit", "main"); self.git("push", "-q", "origin", "goal/g1"); self.git("switch", "-q", "main")
        self.refused("isn't the goal this run was started on")

    def stopped_before_the_state(self):
        with mock.patch.object(gr, "save", side_effect=gr.Refused("disk")), self.assertRaisesRegex(gr.Refused, "disk"):
            self.restart()

    def test_the_try_that_finishes_pushes_nothing_and_refuses_nothing_for_unpushed_work(self):
        self.onboarded(); self.build(); self.git("branch", "item/2", "goal/g1"); self.git("push", "-q", "origin", "item/2"); self.stopped_before_the_state()
        self.git("switch", "-q", "item/2"); self.commit("mine", {"m.txt": "m"}); real, pushed = gv.git, []

        def git(repo, *a, **kw):
            pushed.extend(a[:1] if a[0] == "push" else ())
            return real(repo, *a, **kw)
        with mock.patch.object(gv, "git", git):
            notes = " ".join(self.restart()["notes"])
        self.assertEqual((pushed, len(gr.load("g1")["attempts"])), ([], 1))
        self.assertIn("refs/heads/item/2", notes); self.assertNotIn("built on this attempt", notes)

    def test_a_first_try_whose_tag_or_commit_is_gone_isnt_finished(self):
        for name in ("tag", "commit"):
            with self.subTest(name):
                self.setUp(); self.onboarded(); bad = self.build(); self.stopped_before_the_state()
                if name == "tag":
                    self.git("push", "-q", "origin", "--delete", "attempt/g1/1")
                else:
                    self.git("push", "-q", "--force", "origin", f"{bad}:refs/heads/goal/g1")
                self.refused("already started over once")

    def test_a_state_that_changed_meanwhile_is_left_for_the_next_try(self):
        self.onboarded(); self.build(); real, reads = gr.load, []

        def load(goal):
            reads.append(goal)
            return {**real(goal), **({"reason": "moved"} if len(reads) > 1 else {})}
        with mock.patch.object(gr, "load", load), self.assertRaisesRegex(gr.Refused, "changed while it was starting over"):
            self.restart()
        self.assertNotIn("attempts", gr.load("g1")); self.restart()

    def test_the_commands_record_the_cause(self):
        self.onboarded(); self.build(); good = gr.load("g1")
        for cmd, cause, want in (("failed", [], False), ("failed", ["--cause", "build"], True), ("blocked", [], "other"), ("blocked", ["--cause", "build"], "build")):
            with self.subTest(cmd + " ".join(cause)), mock.patch("builtins.print"):
                gr.save({**good, "parallel": {"1": {"id": "a", "integrate_after": []}}})
                self.assertEqual(gr.main([cmd, "g1", "--item", "1", "--reason", "x", *cause]), int(cmd == "failed")); now = gr.load("g1")
                self.assertEqual(now["may_restart"] if cmd == "failed" else now["blocked"]["1"], want)
        gr.save(good); gr.failed("g1", 1, "x", "rounds_exhausted"); self.assertIn("review_cap", [m.get("trigger") for m in gr.load("g1")["messages"]])
        gr.save({**good, "parallel": {"1": {"id": "a", "integrate_after": []}}}); gr.blocked("g1", 1, "x"); self.refused("item 1 is blocked")
        gr.failed("g1", 1, "x", "build"); self.restart()       # the item's last word is the one that counts


class Local(Fixture):
    def test_the_same_record_and_list_without_a_run_state(self):
        self.local(); bad = self.build()
        self.refused("--spent-usd")
        self.restart([DB, ("bucket", "unknown", "test")], spent="3.10")
        out = gv.listing(self.repo)
        v = out["versions"][0]
        self.assertEqual((v["tag"], v["commit"], v["why"], v["next"], v["spent_usd"]),
                         ("attempt/g1/1", bad, "the model was wrong", "use one table", "3.10"))
        self.assertEqual((out["recorded_monthly_usd"], out["cost_unknown"]), ("10", ["attempt/g1/1: bucket"]))
        self.refused("already started over once", spent="3.2")

    def test_the_list_totals_each_version_and_all_of_them(self):
        records = [("g1", [("a", "10"), ("b", "2.50")]), ("g2", [("a", "7"), ("c", "unknown")]), ("g3", [])]
        rows = [{"goal": g, "tag": f"attempt/{g}/1", "resources": [{"name": n, "monthly_usd": c} for n, c in res]} for g, res in records]
        with mock.patch.object(gv, "versions", return_value=rows):
            out = gv.listing(self.repo)
        self.assertEqual([(v.get("monthly_usd"), v.get("cost_unknown")) for v in out["versions"]], [("12.50", []), ("7", ["c"]), ("0", [])])
        self.assertEqual((out["recorded_monthly_usd"], out["cost_unknown"]), ("19.50", ["attempt/g2/1: c"]))

    def test_a_merged_stage_stays_and_retained_content_never_starts_over(self):
        self.local(); self.build()
        self.refused("retained content", resources=[("live", "10", "retained")], spent="1")
        self.git("switch", "-q", "main"); self.commit("stage 1", {"stage.txt": "merged"}); self.git("push", "-q", "origin", "main")
        self.restart(spent="1")
        self.assertEqual(self.remote("goal/g1:stage.txt"), self.remote("main:stage.txt"))

    def test_work_only_on_this_machine_is_not_lost(self):
        self.local(); self.item("done = True\nsafe = True\n")          # never pushed
        self.refused("push them first", spent="1")

    def test_an_items_unpushed_commits_refuse_whatever_is_checked_out(self):
        def unpushed(first=None):                                      # item/1 off the goal branch, its first commit pushed or not
            self.git("switch", "-q", "-c", "item/1", "goal/g1")
            sha = self.commit("item, first half", {"half.txt": "1"})
            if first:
                self.git("push", "-q", "origin", "item/1"); self.commit("item, second half", {"half.txt": "2"})
            return sha
        for name, first in (("not pushed", False), ("partly pushed", True)):
            with self.subTest(name):
                self.setUp(); self.local(); self.build(); sha = unpushed(first)
                self.refused("push them first", spent="1", dropped=sha if first else None)
        self.git("switch", "-q", "main")
        self.assertIn("refs/heads/item/1", self.notes(spent="1", dropped=sha), "not checked out: named")

    def test_items_squashed_into_the_goal_branch_dont_block_it(self):
        self.local(); self.git("switch", "-q", "-c", "item/1", "goal/g1"); self.commit("part", {"one.txt": "1"}); self.commit("part 2", {"one.txt": "2"})
        self.git("switch", "-q", "goal/g1"); self.git("merge", "-q", "--squash", "item/1"); self.git("commit", "-q", "-m", "item 1")
        self.git("branch", "item/2"); self.git("push", "-q", "origin", "goal/g1"); self.git("switch", "-q", "item/2"); self.commit("amended since", {"two.txt": "2"})
        self.git("switch", "-q", "main")
        self.assertIn("refs/heads/item/1", self.notes(spent="1"))

    def test_whatever_else_only_this_clone_holds_is_named(self):
        self.local(); self.build()
        def lone(name):
            self.git("switch", "-q", "--detach", "main"); return self.commit(name, {name + ".txt": name})
        self.git("tag", "keep", lone("tagged")); self.git("update-ref", "refs/remotes/other/x", lone("remote"))
        self.git("switch", "-q", "main"); (Path(self.repo) / "src2.txt").write_text("x"); self.git("add", "src2.txt"); self.git("stash", "-q")
        wt = Path(self.tmp.name, "worker"); self.git("worktree", "add", "-q", "--detach", str(wt), "main")
        subprocess.run(["git", "-C", str(wt), "commit", "-q", "--allow-empty", "-m", "worker"], check=True)
        sha = subprocess.run(["git", "-C", str(wt), "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
        (wt / "half-done.txt").write_text("x")
        notes = " ".join(self.restart(spent="1")["notes"])
        for want in ("refs/tags/keep", "refs/remotes/other/x", "refs/stash", sha[:12], "half-done.txt"):
            with self.subTest(want):
                self.assertIn(want, notes)
        self.assertNotIn("goal/g1", notes)

    def test_work_only_the_record_of_origin_still_has_is_named(self):
        self.local(); self.build(); self.git("switch", "-q", "--detach", "main"); lost = self.commit("overwritten", {"o.txt": "o"})
        self.git("push", "-q", "origin", "HEAD:refs/heads/item/x"); self.git("switch", "-q", "main")
        subprocess.run(["git", "-C", str(self.bare), "update-ref", "refs/heads/item/x", self.remote("main")], check=True)
        self.assertIn("refs/remotes/origin/item/x", self.notes(spent="1"))
        self.assertEqual(self.git("rev-parse", "refs/remotes/origin/item/x").strip(), lost)

    def test_a_failed_item_that_changed_the_goal_folder_is_refused_until_its_put_back(self):
        self.local(); self.build(); brief = (Path(self.repo) / "goals/g1/GOAL.md").read_text()
        for name, files in (("edited", {"goals/g1/GOAL.md": brief + "more\n"}), ("added", {"goals/g1/new.md": "x"})):
            self.git("switch", "-q", "-c", f"item/{name}", "goal/g1"); sha = self.commit(name, files)
            self.git("push", "-q", "origin", f"item/{name}"); self.git("switch", "-q", "main")
            with self.subTest(name):
                self.refused("isn't the one on main", spent="1", dropped=sha)
        self.git("switch", "-q", "item/edited"); sha = self.commit("put back", {"goals/g1/GOAL.md": brief})
        self.git("push", "-q", "origin", "item/edited"); self.git("switch", "-q", "main")
        self.assertEqual(self.restart(spent="1", dropped=sha)["commit"], sha)

    def failed_item(self, files, at="goal/g1"):
        """A pushed item branch that never reached the goal branch."""
        self.git("switch", "-q", "-c", "item/1", at); sha = self.commit("item", files)
        self.git("push", "-q", "origin", "item/1"); self.git("switch", "-q", "main")
        return sha

    def test_what_holds_for_the_goal_branch_holds_for_the_failed_items_commit(self):
        self.local(); sha = self.failed_item({"supabase/migrations/1_a.sql": "create table a ();\n"})
        self.refused("migration", spent="1", dropped=sha, resources=())
        self.build(); self.refused("doesn't hold everything on goal/g1", spent="1", dropped=sha)
        self.setUp(); self.local(); sha = self.failed_item({"one.txt": "1"})
        self.git("merge", "-q", "--squash", "item/1"); self.git("commit", "-q", "-m", "squashed"); self.git("push", "-q", "origin", "main")
        self.refused("nothing main doesn't", spent="1", dropped=sha)

    def test_a_failed_items_commit_must_be_pushed_and_a_branch_off_its_first_commit_is_named(self):
        self.local(); self.failed_item({"one.txt": "1"})
        self.git("switch", "-q", "item/1"); sha = self.commit("more", {"two.txt": "2"}); self.git("switch", "-q", "main")
        self.refused("isn't on origin", spent="1", dropped=sha)
        self.git("push", "-q", "origin", "item/1")
        self.git("switch", "-q", "-c", "side", "item/1~1"); self.commit("side", {"s.txt": "s"}); self.git("push", "-q", "origin", "side"); self.git("switch", "-q", "main")
        self.assertIn("side", self.notes(spent="1", dropped=sha))

    def test_a_failed_items_commit_that_holds_a_restart_gives_no_second_try(self):
        self.local(); self.build(); self.restart(spent="1"); self.git("fetch", "-q", "origin")
        sha = self.failed_item({"z.txt": "z"}, "origin/goal/g1")
        self.git("push", "-q", "--force", "origin", "main:goal/g1"); self.git("push", "-q", "origin", "--delete", "attempt/g1/1")
        self.refused("already started over once", spent="1", dropped=sha)

    def test_a_goal_on_another_base_starts_over_from_that_base(self):
        brief = (Path(self.repo) / "goals/g1/GOAL.md").read_text()
        self.commit("base", {"goals/g1/GOAL.md": brief + "\n## Base branch\n\ndevelop\n"}); self.git("branch", "develop")
        self.local(); self.git("push", "-q", "origin", "develop"); self.build()
        self.git("switch", "-q", "develop"); self.commit("later", {"dev.txt": "d"}); self.git("push", "-q", "origin", "develop"); self.git("switch", "-q", "main")
        self.restart(spent="1")
        self.assertEqual(self.remote("goal/g1^{tree}"), self.remote("develop^{tree}"))

    def test_what_isnt_said_or_isnt_there_is_refused(self):
        self.local(); self.build()
        for words, res in (("isn't an amount", ("a", "-1", "test")), ("`test` or `retained`", ("a", "1", "prod")), ("has no name", (" ", "1", "test"))):
            with self.subTest(res):
                self.refused(words, spent="1", resources=[res])
        for goal, why, then, words in (("g1", " ", "x", "say what went wrong"), ("g1", "x", "", "say what went wrong"), ("../g", "x", "x", "not a goal id"), ("g9", "x", "x", "origin has no")):
            with self.subTest(goal + why + then), self.assertRaisesRegex(gr.Refused, words):
                gv.restart(self.repo, goal, why, then, [], spent="1")

    def test_a_tag_without_this_scripts_record_stops_both_commands(self):
        self.local(); self.build()
        good = {"goal": "other", "attempt": 1, "why": "w", "next": "n", "base": "b", "start": "s", "spent_usd": "1", "spend_lines": None, "resources": []}
        for name, text in (("not a record", "[]"), ("a field missing", json.dumps({k: v for k, v in good.items() if k != "why"})), ("another goal's", json.dumps({**good, "goal": "g7"}))):
            with self.subTest(name):
                self.git("tag", "-f", "-a", "-m", text, "attempt/other/1", "main"); self.git("push", "-q", "-f", "origin", "attempt/other/1")
                self.refused("attempt/other/1 on origin carries no record", spent="1")
                with self.assertRaisesRegex(gr.Refused, "carries no record"):
                    gv.listing(self.repo)

    def test_no_git_read_comes_after_the_push(self):
        self.local(); self.build(); real, after = gv.git, []

        def git(repo, *a, **kw):
            if after:
                after.append(a)
            if a[0] == "push":
                after.append(a)
            return real(repo, *a, **kw)
        with mock.patch.object(gv, "git", git):
            self.restart(spent="1")
        self.assertEqual([a[0] for a in after], ["push"])

    def test_branches_on_origin_are_capped_and_git_settings_hide_nothing(self):
        self.local(); self.build(); self.git("switch", "-q", "--detach", "goal/g1"); self.commit("beyond", {"b.txt": "b"})
        many = [f"item/{n:02}" for n in range(25)]
        for b in many:
            self.git("branch", b)
        self.git("push", "-q", "origin", *many); self.git("switch", "-q", "-c", "lone", "main"); self.commit("lone", {"l.txt": "l"}); self.git("switch", "-q", "main")
        self.git("config", "status.showUntrackedFiles", "no"); self.git("config", "log.excludeDecoration", "refs/heads/*")
        (Path(self.repo) / "new.txt").write_text("x")
        notes = self.notes(spent="1")
        self.assertIn("item/19 and 5 more", notes); self.assertNotIn("item/20", notes)
        self.assertIn("refs/heads/lone", notes); self.assertIn("new.txt", notes)

    def test_a_clean_clone_has_no_notes(self):
        self.local(); self.build(); self.assertEqual(self.restart(spent="1")["notes"], [])

    def test_branches_left_out_of_the_kept_version_are_named(self):
        self.local(); self.build(); self.git("branch", "item/2", "goal/g1"); self.git("switch", "-q", "item/2")
        self.commit("item 2", {"two.txt": "2"}); self.git("push", "-q", "origin", "item/2")
        self.git("switch", "-q", "-c", "elsewhere", "main"); self.commit("never pushed", {"e.txt": "e"}); self.git("switch", "-q", "main")
        notes = " ".join(self.restart(spent="1")["notes"])
        self.assertIn("item/2", notes); self.assertIn("elsewhere", notes); self.assertNotIn("goal/g1", notes)

    def test_a_local_tag_of_the_same_name_is_left_alone_and_an_empty_attempt_is_refused(self):
        self.local()
        self.refused("nothing main doesn't", spent="1")
        self.git("tag", "attempt/g1/1", "main"); self.build(); self.restart(spent="1")
        self.assertEqual(self.git("rev-parse", "attempt/g1/1"), self.git("rev-parse", "main"))

    def test_an_item_that_never_reached_the_goal_branch_is_kept_whole(self):
        self.local(); sha = self.item("done = False\nsafe = False\n")
        self.git("branch", "item/1", sha); self.git("branch", "-f", "goal/g1", "main"); self.git("push", "-q", "origin", "item/1")
        self.refused("with --head", spent="1")
        self.refused("isn't on origin", spent="1", dropped="0" * 40)
        self.restart(spent="1", dropped=sha)
        self.assertEqual(self.remote("attempt/g1/1^{commit}"), sha)
        self.git("push", "-q", "origin", "--delete", "attempt/g1/1")
        self.refused("already started over once", spent="1")          # deleting old versions gives no second try

    def test_deleting_the_tag_loses_no_commit_of_an_item_that_never_reached_the_goal_branch(self):
        self.local(); sha = self.item("done = False\nsafe = False\n")
        self.git("branch", "item/1", sha); self.git("branch", "-f", "goal/g1", "main"); self.git("push", "-q", "origin", "item/1")
        self.restart(spent="1", dropped=sha)
        self.git("push", "-q", "origin", "--delete", "attempt/g1/1", "item/1")
        kept = subprocess.run(["git", "-C", str(self.bare), "rev-list", "--all"], capture_output=True, text=True, check=True).stdout.split()
        self.assertIn(sha, kept)

    def test_a_changed_goal_a_bad_tag_and_two_things_of_one_name_are_refused(self):
        self.local(); self.build()
        self.refused("same name", spent="1", resources=[DB, ("supabase-practice", "unknown", "test")])
        self.git("tag", "attempt/g1/1", "goal/g1"); self.git("push", "-q", "origin", "attempt/g1/1")
        self.refused("carries no record", spent="1")
        self.git("push", "-q", "origin", "--delete", "attempt/g1/1")
        self.git("switch", "-q", "main"); self.commit("x", {"goals/g1/tests/test_g.py": "pass\n"}); self.git("push", "-q", "origin", "main")
        self.refused("a changed goal is a new goal", spent="1")

    def test_spending_at_its_stop_or_not_known_refuses(self):
        self.local(); self.build()                                     # the brief's cap is $5, and a goal stops at 80%
        for spent in ("9999", "4"):
            with self.subTest(spent):
                self.refused("spend reached its stop", spent=spent)
        self.refused("isn't an amount", spent="unknown")
        with tempfile.TemporaryDirectory() as t, mock.patch.dict(os.environ, tgs.standing(Path(t))):   # GA-015
            self.refused("past the .900 a month", spent="4", month_spent="899")
            self.refused("raise the limit", spent="4")
            self.restart(spent="4", month_spent="100")
            return
        self.restart(spent="3.99")

    def test_a_merged_stage_and_a_deleted_tag_give_no_second_try(self):
        self.local(); self.build(); self.restart(spent="1")
        self.build_next("done = True\nsafe = True\n")
        self.git("merge", "-q", "--no-ff", "-m", "stage 1", "goal/g1"); self.git("push", "-q", "origin", "main")
        self.build("done = False\nsafe = True\n")
        self.git("push", "-q", "origin", "--delete", "attempt/g1/1")
        self.refused("already started over once", spent="1")

    def test_a_finished_goal_never_starts_over_however_it_was_merged(self):
        for how in ("--squash", "--no-ff"):
            with self.subTest(how):
                self.setUp(); self.local(); self.build("done = True\nsafe = True\n")
                self.git("merge", "-q", how, "goal/g1")
                if how == "--squash":
                    self.git("commit", "-q", "-m", "the goal, squashed")
                self.commit("later work on the same file", {"src.py": "done = True\nsafe = True\nmore = 1\n"})
                self.git("push", "-q", "origin", "main")
                self.refused("nothing main doesn't", spent="1")

    def test_a_migration_removed_again_or_in_other_letters_still_needs_its_database(self):
        for path in ("supabase/migrations/1_a.sql", "Supabase/Migrations/1_a.sql"):
            with self.subTest(path):
                self.setUp(); self.local(); self.git("switch", "-q", "goal/g1")
                self.commit("a table", {path: "create table a ();\n"})
                if path.islower():
                    self.git("rm", "-q", path); self.commit("no table", {"b.txt": "b"})
                self.git("push", "-q", "origin", "goal/g1"); self.git("switch", "-q", "main")
                self.refused("migration", spent="1", resources=())

    def test_a_migration_only_in_a_merge_commit_needs_its_database_and_one_from_main_does_not(self):
        self.local(); self.build()
        self.commit("main's own table", {"supabase/migrations/1_main.sql": "create table m ();\n"}); self.git("push", "-q", "origin", "main")
        self.git("switch", "-q", "goal/g1"); self.git("branch", "synced")
        self.git("merge", "-q", "--no-ff", "--no-commit", "main")
        self.commit("sync, and a table", {"supabase/migrations/9_a.sql": "create table a ();\n"}); self.git("push", "-q", "origin", "goal/g1")
        self.git("switch", "-q", "main")
        self.refused("9_a.sql", spent="1", resources=())
        self.git("switch", "-q", "goal/g1"); self.git("reset", "-q", "--hard", "synced")
        self.git("merge", "-q", "--no-ff", "--no-edit", "main"); self.git("push", "-q", "--force", "origin", "goal/g1"); self.git("switch", "-q", "main")
        self.restart(spent="1", resources=())

    def test_a_shallow_clone_and_a_bare_one_refuse_before_anything_is_pushed(self):
        self.local(); self.build(); whole = self.repo
        for how, words in (("--depth=1", "shallow"), ("--bare", "work tree")):
            with self.subTest(how):
                self.repo = Path(self.tmp.name, "clone" + how)
                subprocess.run(["git", "clone", "-q", how, "--no-single-branch", f"file://{self.bare}", str(self.repo)], check=True, capture_output=True)
                try:
                    self.refused(words, spent="1")
                finally:
                    self.repo = whole

    def test_a_migration_needs_its_database_named(self):
        self.local(); self.git("switch", "-q", "goal/g1")
        self.commit("a table", {"supabase/migrations/1_a.sql": "create table a ();\n"})
        self.git("push", "-q", "origin", "goal/g1"); self.git("switch", "-q", "main")
        self.refused("migration", spent="1", resources=())
        self.restart(spent="1")

    def test_a_branch_deleted_on_origin_keeps_its_last_reference_here(self):
        self.local(); self.git("branch", "other", self.item("done = False\nsafe = False\n")); self.git("push", "-q", "origin", "goal/g1", "other")
        self.git("fetch", "-q", "origin")
        subprocess.run(["git", "-C", str(self.bare), "branch", "-D", "other"], capture_output=True, check=True)
        self.restart(spent="1")
        self.assertIn("refs/remotes/origin/other", self.git("for-each-ref", "--format=%(refname)").split())

    def test_a_halt_that_cant_be_read_refuses_and_uncommitted_files_are_named(self):
        self.local(); self.build(); real = gv.git

        def broken(repo, *a, ok=False, **kw):                          # every read that names HALT fails
            if any("HALT" in str(x) for x in a):
                if ok:
                    return None
                raise gr.Refused("git failed: bad object")
            return real(repo, *a, ok=ok, **kw)
        with mock.patch.object(gv, "git", broken):
            self.refused("bad object", spent="1")
        (Path(self.repo) / "draft.txt").write_text("not committed\n")
        self.assertIn("draft.txt", " ".join(self.restart(spent="1").get("notes", [])))

    def test_the_command_needs_the_resources_said(self):
        self.local(); self.build()
        with self.assertRaises(SystemExit), mock.patch("sys.stderr"):
            gv.main(["restart", str(self.repo), "g1", "--why", "x", "--next", "y", "--spent-usd", "1"])
        with mock.patch("builtins.print"):
            self.assertEqual(gv.main(["restart", str(self.repo), "g1", "--why", "x", "--next", "y", "--spent-usd", "nan", "--no-resources"]), 1)
            self.assertEqual(gv.main(["restart", str(self.repo), "g1", "--why", "x", "--next", "y", "--spent-usd", "1", "--no-resources"]), 0)
            self.assertEqual(gv.main(["list", str(self.repo)]), 0)


if __name__ == "__main__":
    unittest.main()
