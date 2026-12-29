"""GO-003: the runner, with stub builds. Every 'item' here is a commit made by the test; the runner
only sees heads, the goal folder on main and its own ledger, as it would in a real run."""
import json
import re
import os
import socket
import subprocess
import sys
import tempfile
import time
import unittest
import unittest.mock
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import goal_run as gr  # noqa: E402
import goal_guard as gguard  # noqa: E402
import spec_review as sr  # noqa: E402
import test_goal_spend as tgs  # noqa: E402
gr.SANDBOXED = False   # the container is test_goal_checks' to test; one test below checks merged uses it

BRIEF = """## Goal tests
- `tests/test_g.py::G.test_done` (outcome)
- `tests/test_g.py::G.test_safe` (invariant)

## Spend cap
$5

## Provider budgets
- aigateway: $3

## Max calls
10

## Max items
3

## Max review rounds per item
2

## Allowed paths
- `goalmod.py`
- `helper.py`
"""
PLAN = "1. scaffold\n   - a\n2. make it done\n   - b\n3. polish\n   - c\n"
TESTS = '''# drafted-by: gpt/gpt-6
import unittest


def candidate(expr):
    """Run the candidate as its own program and return what it prints for expr. Goal tests never
    import the candidate: its code runs in a separate process, so it can't reach this one."""
    import os, subprocess, sys
    r = subprocess.run([sys.executable, "-c", "import goalmod; print(repr(%s))" % expr],
                       cwd=os.environ["GOAL_CANDIDATE"], capture_output=True, text=True, timeout=60)
    return r.stdout.strip()


class G(unittest.TestCase):
    def test_done(self):
        """Scenario: x"""
        self.assertEqual(candidate("goalmod.done"), "True")

    def test_safe(self):
        """Scenario: y"""
        self.assertEqual(candidate("goalmod.safe"), "True")
'''


HOLDOUT_SRC = "import unittest\n\n\nclass Holdout(unittest.TestCase):\n    def test_h(self):\n        pass\n"
HOLDOUT_SHA = __import__("hashlib").sha256(HOLDOUT_SRC.encode()).hexdigest()

class RunnerFixture(unittest.TestCase):
    """A goal on main, a run folder, and helpers; no tests of its own (test_goal_calls reuses it)."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.repo = Path(self.tmp.name, "repo")
        self.repo.mkdir()
        self.saved = os.environ.get("GSTACK_GOAL_RUN_DIR")
        os.environ["GSTACK_GOAL_RUN_DIR"] = str(Path(self.tmp.name, "runs"))
        self.git("init", "-q", "-b", "main")
        self.git("config", "user.email", "t@t"); self.git("config", "user.name", "t")
        plan = self.repo / "goals" / "g1" / "PLAN.md"; plan.parent.mkdir(parents=True); plan.write_text(PLAN)
        sr.seed_clean(plan)   # SR-001: an item review opens only on a plan whose spec review matches it
        self.commit("goal approved", {"goals/g1/GOAL.md": BRIEF, "goals/g1/PLAN.md": PLAN,
                                      "goals/g1/tests/test_g.py": TESTS, "goals/g1/holdout.sha256": HOLDOUT_SHA + "\n",
                                      "goalmod.py": "done = False\nsafe = True\n",
                                      ".github/CODEOWNERS": "/.github/ @d\n/goals/ @d\n/goal-runs/ @d\n"})
        self.tree = self.git("rev-parse", "main:goals/g1")
        self.git("remote", "add", "origin", "https://github.com/o/r.git")   # GO-012.1: the origin names the repository
        self.branches = []

    def tearDown(self):
        os.environ.pop("GSTACK_GOAL_RUN_DIR", None) if self.saved is None else os.environ.__setitem__("GSTACK_GOAL_RUN_DIR", self.saved)
        self.tmp.cleanup()

    def git(self, *a):
        return subprocess.run(["git", "-C", str(self.repo), *a], check=True, capture_output=True, text=True).stdout.strip()

    def commit(self, msg, files):
        for path, text in files.items():
            p = self.repo / path
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(text)
        self.git("add", "-A"); self.git("commit", "-q", "-m", msg)
        return self.git("rev-parse", "HEAD")

    def verify(self, errors=(), drafted=("gpt",), reader="gemini"):
        return lambda g, p, n: ({"head": "h" * 40, "tree": self.tree, "review_id": 4242, "drafted_by": list(drafted),
                                 "read_by": reader}, list(errors))

    def as_proposed(self, final_pr=9):
        """The state finalize and propose leave, without the git and API calls (tested in the finish test),
        and the whole-goal review bound as `may merge main` binds it (GO-012.2)."""
        st = gr.load("g1")
        st.update(final_pr=final_pr, finalized_head=st["results"][-1]["head"])
        gr.save(st)
        gr.bind_final(st, head=st["finalized_head"], pr=final_pr, base=self.git("rev-parse", "main"))
        self.bind_review()

    def bind_review(self, outcome="no_blocking_findings"):
        """A whole-goal review record pinned to the tested head (or, after a resync, to a commit on the
        finalized head that only deletes the holdout), covering every item from where main and the goal
        head meet; its id bound into the delivery's final change. Returns the review id."""
        st = gr.load("g1")
        rdir = Path(self.tmp.name, "reviews"); rdir.mkdir(exist_ok=True)
        os.environ["GSTACK_PEER_REVIEW_DIR"] = str(rdir); self.addCleanup(os.environ.pop, "GSTACK_PEER_REVIEW_DIR", None)
        finalized = st.get("finalized_head") or st["results"][-1]["head"]
        if st.get("resyncs"):
            was = self.git("rev-parse", "--abbrev-ref", "HEAD")
            self.git("switch", "-q", "--detach", finalized); self.git("rm", "-q", "goal-runs/g1/holdout.py")
            self.git("commit", "-q", "-m", "review surface: no holdout"); head = self.git("rev-parse", "HEAD")
            self.git("switch", "-q", was)
        else:
            head = st["results"][-1]["head"]
        rid = f"rev-{head[:7]}"; (rdir / rid).mkdir(exist_ok=True)
        meet = self.git("merge-base", "main", head)
        (rdir / rid / "state.json").write_text(json.dumps({"review_id": rid, "outcome": outcome, "heads": [[head]],
                                                           "coverage_checked": True, "coverage_status": "covered"}))
        (rdir / rid / "packet.json").write_text(json.dumps({"items": [f"g1/{i['n']}" for i in st["items"]], "review_lanes": st.get("review_lanes"),
                                                            "repos": [{"path": str(self.repo), "base": meet, "review_base": meet, "head": head}]}))
        gr.bind_final(gr.load("g1"), review_id=rid)
        return rid

    def merged_pr(self, **over):
        st = gr.load("g1")
        pr = {"number": st.get("final_pr", 9), "base": {"ref": "main", "sha": self.git("rev-parse", "main")},
              "head": {"ref": "goal/g1", "sha": st.get("finalized_head") or st["results"][-1]["head"]},
              "merged": True, "merge_commit_sha": "f" * 40}
        for k, v in over.items():
            if isinstance(v, dict):
                pr[k] = dict(pr[k], **v)
            else:
                pr[k] = v
        return lambda path: pr

    def create(self, ref, sha):
        self.branches.append((ref, sha))
        self.git("branch", ref, sha)

    def start(self, builder="claude/claude-opus", granted=None, checked=True, **kw):
        state = gr.start(self.repo, "g1", 7, builder, kw.get("verify") or self.verify(),
                         granted or {"contents": "write", "pull_requests": "write"}, self.create, base="main",
                         repo_name=kw.get("repo_name", "o/r"), environments=kw.get("environments", lambda: ["goal-holdout"]))
        if checked:                                    # XE-049.16: every brief clear, unless a test is about the check
            state["brief_checks"] = {str(i["n"]): {"entries": []} for i in state["items"]}
            gr.save(state)
        return state

    def item(self, goalmod, msg="item"):
        self.git("switch", "-q", "goal/g1")
        sha = self.commit(msg, {"goalmod.py": goalmod})
        self.git("switch", "-q", "main")
        return sha

    def next(self):
        return gr.next_step(self.repo, "g1", base="main")

    def origin(self):
        """A bare origin the fixture pushes to; after start, origin's URL may be the bare path."""
        bare = Path(self.tmp.name, "origin.git")
        subprocess.run(["git", "init", "-q", "--bare", str(bare)], check=True)
        self.git("remote", "set-url", "origin", str(bare))
        self.git("push", "-q", "origin", "main", "goal/g1")
        return bare

    envs = staticmethod(lambda: ["goal-holdout"])

    def rest_built(self):
        """The plan's other items, recorded as built; building every item is tested in the plan test."""
        st = gr.load("g1"); st["done"] = [i["n"] for i in st["items"]]; gr.save(st)


class Runner(RunnerFixture):
    def test_a_plan_runs_in_order_to_complete(self):
        st = self.start()
        self.assertEqual(self.branches, [("goal/g1", self.git("rev-parse", "main"))])
        self.assertEqual((st["max_items"], st["max_rounds"]), (3, 2))
        ok, step = self.next()
        self.assertEqual((ok, step["step"], step["item"]["n"], step["item"]["title"]), (True, "build", 1, "scaffold"))
        self.assertEqual(step["base_branch"], "goal/g1")
        out = gr.merged(self.repo, "g1", self.item("done = False\nsafe = True\nx = 1\n"), 1)
        self.assertEqual(out["results"], {"tests/test_g.py::G.test_done": "failed", "tests/test_g.py::G.test_safe": "passed"})
        self.assertEqual(self.next()[1]["item"]["n"], 2)
        gr.merged(self.repo, "g1", self.item("done = True\nsafe = True\n"), 2)
        step = self.next()[1]                    # GO-003.3: the tests pass, but item 3 is still built
        self.assertEqual((step["step"], step["item"]["n"]), ("build", 3))
        with self.assertRaisesRegex(gr.Refused, "every plan item built; item 3"):
            gr.finishing("g1")
        gr.merged(self.repo, "g1", self.item("done = True\nsafe = True\npolished = True\n"), 3)
        self.assertEqual(self.next()[1]["step"], "finish")
        with self.assertRaisesRegex(gr.Refused, "needs the finish"):          # review F1: no skipping the record
            gr.complete("g1", 9, "f" * 40, self.merged_pr())
        self.as_proposed()
        self.assertEqual(gr.complete("g1", 9, "f" * 40, self.merged_pr())["merge_recorded"], "f" * 40)   # GO-012.4: resume ends the run
        self.assertEqual((gr.load("g1")["merge"], gr.load("g1")["outcome"]), ("f" * 40, None))
        rec = gr.record("g1")
        self.assertIn("- Outcome: running", rec)       # GO-012.4: the merge is recorded, the delivery isn't over
        self.assertIn("- final (PR #9 into main)", rec)
        self.assertIn("by review 4242", rec)                                 # review F3
        self.assertIn("drafted by gpt, read by gemini", rec)
        self.assertIn("git revert -m 1 --no-edit " + "f" * 40, rec)
        self.assertIn("3. polish - merged", rec)

    def test_dependent_items_on_their_own_branches_build_on_each_other(self):  # review F5
        self.start()
        step = self.next()[1]
        self.assertEqual((step["branch_from"], step["base_branch"]), ("origin/goal/g1", "goal/g1"))

        def item_branch(name, files):
            self.git("switch", "-q", "-c", name, "goal/g1")          # branched from the goal head, not main
            self.commit(name, files)
            self.git("switch", "-q", "goal/g1")
            self.git("merge", "-q", "--no-ff", "--no-edit", name)    # the item PR merges into goal/g1
            head = self.git("rev-parse", "HEAD")
            self.git("switch", "-q", "main")
            return head

        gr.merged(self.repo, "g1", item_branch("build/item-1", {"helper.py": "value = True\n"}), 1)
        self.assertEqual(self.next()[1]["item"]["n"], 2)
        out = gr.merged(self.repo, "g1", item_branch("build/item-2", {
            "goalmod.py": "import helper\ndone = helper.value\nsafe = True\n"}), 2)
        self.assertEqual(out["results"]["tests/test_g.py::G.test_done"], "passed")   # item 2 used item 1's module
        self.assertEqual(self.next()[1]["item"]["n"], 3)

    def test_an_item_that_ends_without_a_merge_stops_the_run(self):  # review 2 F1
        self.start()
        self.assertEqual(self.next()[1]["item"]["n"], 1)
        out = gr.failed("g1", 1, "rounds_exhausted after 2 rounds")
        self.assertEqual(out["outcome"], "stopped")
        self.assertIn("item 1 ended without a merge: rounds_exhausted", out["reason"])
        self.assertEqual(self.next(), (False, out))                       # stays ended
        self.assertIn("- Outcome: stopped", gr.record("g1"))
        with self.assertRaisesRegex(gr.Refused, "already ended"):
            gr.failed("g1", 1, "again")

    def test_one_merge_advances_one_item(self):  # review 2 F2
        self.start()
        head = self.item("done = False\nsafe = True\nx = 1\n")
        gr.merged(self.repo, "g1", head, 1)
        with self.assertRaisesRegex(gr.Refused, "already recorded"):
            gr.merged(self.repo, "g1", head, 2)
        with self.assertRaisesRegex(gr.Refused, "isn't the item in progress"):
            gr.merged(self.repo, "g1", self.item("done = False\nsafe = True\nx = 2\n"), 3)
        self.assertEqual(gr.load("g1")["done"], [1])
        self.assertEqual(self.next()[1]["item"]["n"], 2)
        self.assertEqual(self.next()[1]["commit_to"], "goal/g1")   # XE-049.5: straight onto the goal branch

    def test_an_item_head_that_doesnt_build_on_the_last_one_is_refused(self):  # XE-049.5: no pull request checks it
        self.start()
        gr.merged(self.repo, "g1", self.item("done = False\nsafe = True\nx = 1\n"), 1)
        stray = self.commit("off the goal branch", {"goalmod.py": "done = True\nsafe = True\n"})   # on main, not goal/g1
        with self.assertRaisesRegex(gr.Refused, "doesn't descend from"):
            gr.merged(self.repo, "g1", stray, 2)
        self.assertEqual(gr.load("g1")["done"], [1])

    def test_a_regressed_outcome_stops_the_run(self):
        self.start()
        gr.merged(self.repo, "g1", self.item("done = True\nsafe = True\n"), 1)
        out = gr.merged(self.repo, "g1", self.item("done = False\nsafe = True\n"), 2)
        self.assertEqual(out["outcome"], "stopped")
        self.assertIn("passed before and is now failed", out["reason"])
        self.assertEqual(self.next(), (False, out))

    def test_a_failing_invariant_stops_the_run(self):
        self.start()
        out = gr.merged(self.repo, "g1", self.item("done = False\nsafe = False\n"), 1)
        self.assertEqual(out["outcome"], "stopped")
        self.assertIn("invariant tests/test_g.py::G.test_safe failed", out["reason"])

    def test_a_plan_that_runs_out_is_exhausted(self):
        self.start()
        for i in range(3):
            self.assertTrue(self.next()[0])
            gr.merged(self.repo, "g1", self.item(f"done = False\nsafe = True\nn = {i}\n"), i + 1)
        ok, out = self.next()
        self.assertEqual((ok, out["outcome"]), (False, "exhausted"))
        self.assertIn("test_done", out["reason"])

    def test_a_goal_changed_on_main_mid_run_stops(self):
        self.start()
        self.commit("edit the goal", {"goals/g1/PLAN.md": PLAN + "4. more\n   - d\n"})
        ok, out = self.next()
        self.assertEqual((ok, out["outcome"]), (False, "stopped"))
        self.assertIn("changed on main mid-run", out["reason"])

    def test_halt_on_main_stops(self):
        self.start()
        self.commit("halt", {"goals/g1/HALT": "stop\n"})
        self.assertIn("HALT is on main", self.next()[1]["reason"])

    def test_spend_at_eighty_percent_stops(self):
        self.start()
        ledger = Path(os.environ["GSTACK_GOAL_RUN_DIR"], "g1", "spend.jsonl")
        ledger.write_text(json.dumps({"provider": "aigateway", "cost": "2.40", "transport": "aigateway"}) + "\n")
        with tempfile.TemporaryDirectory() as t, unittest.mock.patch.dict(os.environ, tgs.standing(Path(t), limits=None)):
            self.assertEqual(self.next()[1]["step"], "raise-limit")      # GA-015: tried first, and refused with no limits to read
            with self.assertRaisesRegex(gr.gs.Refused, "can't be read"):
                gr.gs.raise_limit(ledger, (ledger.parent / "goal" / "GOAL.md").read_text(), "aigateway", "9", "1", "more")
            ok, out = self.next()
        self.assertEqual((ok, out["outcome"]), (False, "stopped"))
        self.assertIn("aigateway spent $2.40 of its $3 budget", out["reason"])

    def test_a_spend_stop_inside_the_months_limit_waits_for_the_agent_and_asks_nobody(self):
        """GA-015: the agent raises the limit and the run carries on; past the month's limit it ends as before."""
        self.start()
        d = Path(os.environ["GSTACK_GOAL_RUN_DIR"], "g1")
        (d / "spend.jsonl").write_text(json.dumps({"provider": "aigateway", "cost": "2.40", "transport": "aigateway"}) + "\n")
        brief = (d / "goal" / "GOAL.md").read_text()
        with tempfile.TemporaryDirectory() as t, unittest.mock.patch.dict(os.environ, tgs.standing(Path(t))):
            ok, out = self.next()
            self.assertEqual((ok, out["step"]), (None, "raise-limit"))
            self.assertIn("goal_spend.py raise", out["run"])
            with self.assertRaisesRegex(gr.Refused, "raise the limit"):
                gr.act(self.repo, "g1", "vcs.push", "goal/g1", lambda: [], "main")
            self.assertEqual((gr.load("g1")["outcome"], gr.load("g1").get("messages", [])), (None, []))
            gr.gs.raise_limit(d / "spend.jsonl", brief, "aigateway", "9", "100", "one more review")
            self.assertNotEqual((self.next()[1] or {}).get("step"), "raise-limit")
            with self.assertRaises(gr.gs.Refused):
                gr.gs.raise_limit(d / "spend.jsonl", brief, "aigateway", "900", "100", "far more")
            (d / "spend.jsonl").write_text(json.dumps({"provider": "aigateway", "cost": "8", "transport": "aigateway"}) + "\n")
            self.assertEqual(self.next()[1]["outcome"], "stopped")

    def test_a_builder_from_the_drafting_or_reading_family_is_refused(self):
        with self.assertRaisesRegex(gr.Refused, "drafted or read"):
            self.start(builder="gpt/gpt-6")
        with self.assertRaisesRegex(gr.Refused, "drafted or read"):
            self.start(builder="gemini/gemini-3")
        self.assertEqual(self.branches, [])

    def test_a_token_that_reaches_secrets_or_workflows_is_refused(self):
        for extra in ({"secrets": "read"}, {"workflows": "write"}):
            with self.subTest(extra=extra):
                with self.assertRaisesRegex(gr.Refused, "contents and pull_requests only"):
                    self.start(granted=dict({"contents": "write"}, **extra))
        self.assertEqual(self.branches, [])

    def test_cli_start_needs_a_goal_run_token(self):  # GO-003.5
        saved = {k: os.environ.pop(k, None) for k in ("GITHUB_TOKEN", "GSTACK_GOAL_RUN_TOKEN")}
        os.environ["GITHUB_TOKEN"] = "x"
        try:
            self.assertEqual(gr.main(["start", "g1", "--pr", "7", "--builder", "claude/x"], self.repo), 1)
        finally:
            for k, v in saved.items():
                os.environ.pop(k, None) if v is None else os.environ.__setitem__(k, v)
        self.assertEqual(self.branches, [])

    def test_an_unverified_goal_is_refused(self):
        with self.assertRaisesRegex(gr.Refused, "verify refused"):
            self.start(verify=self.verify(errors=["no standing APPROVED review"]))

    def test_a_tree_on_main_that_isnt_the_approved_one_is_refused(self):
        self.tree = "0" * 40
        with self.assertRaisesRegex(gr.Refused, "isn't the tree Dorian approved"):
            self.start()

    def test_one_run_at_a_time_and_complete_needs_every_test(self):
        self.start()
        with self.assertRaisesRegex(gr.Refused, "already has a run"):
            self.start()
        with self.assertRaisesRegex(gr.Refused, "every goal test passing"):
            gr.complete("g1", 9, "f" * 40, lambda path: {})

    def test_complete_needs_githubs_word_that_the_goal_merged(self):  # review F2
        self.start()
        gr.merged(self.repo, "g1", self.item("done = True\nsafe = True\n"), 1)
        self.as_proposed()
        for over, msg in [({"merged": False}, "is not merged"), ({"base": {"ref": "goal/g1"}}, "not main"),
                          ({"head": {"ref": "build/x"}}, "not goal/g1"), ({"merge_commit_sha": "e" * 40}, "not ffffffffffff"),
                          ({"head": {"sha": "d" * 40}}, "isn't the recorded goal head")]:
            with self.subTest(over=over):
                with self.assertRaisesRegex(gr.Refused, msg):
                    gr.complete("g1", 9, "f" * 40, self.merged_pr(**over))
                self.assertIsNone(gr.load("g1")["outcome"])
        self.assertEqual(gr.complete("g1", 9, "f" * 40, self.merged_pr())["merge_recorded"], "f" * 40)   # GO-012.4: resume ends the run
        self.assertEqual((gr.load("g1")["merge"], gr.load("g1")["outcome"]), ("f" * 40, None))

    def test_a_refused_item_pull_request_escalates_quoting_githubs_check(self):  # GO-006.2, pilot-1
        self.start()
        run = {"id": 5, "name": "goal-envelope", "status": "completed", "conclusion": "failure",
               "external_id": "pr=4;base_ref=goal/g1;base=" + "b" * 40,
               "output": {"title": "1 file(s) outside the envelope", "summary": "- d1 changes goals/g1/tests/test_g.py"}}
        def api(pr=None, runs=None):
            pr = dict({"base": {"ref": "goal/g1"}, "head": {"sha": "c" * 40}, "title": "loosen"}, **(pr or {}))
            def checks(path):            # GitHub's default view keeps only the newest run of each name
                rs = runs if runs is not None else [run]
                return {"check_runs": rs if "filter=all" in path else [max(rs, key=lambda r: r["id"])] if rs else []}
            return lambda path: pr if "/pulls/" in path else checks(path)
        for kw, msg in [({"pr": {"base": {"ref": "main"}}}, "not goal/g1"), ({"runs": []}, "no goal-envelope run"),
                        ({"runs": [dict(run, external_id="pr=3;base_ref=goal/g1;base=b")]}, "no goal-envelope run"),
                        ({"runs": [run, dict(run, id=6, conclusion="success")]}, "didn't refuse"),
                        ({"runs": [dict(run, id=6, conclusion="success"), dict(run, id=7, external_id="pr=3;base_ref=goal/g1;base=b")]},
                         "didn't refuse"),
                        ({"runs": [dict(run, status="in_progress", conclusion=None)]}, "didn't refuse")]:
            with self.subTest(kw=kw):
                with self.assertRaisesRegex(gr.Refused, msg):
                    gr.refused("g1", 4, api(**kw))
        other = dict(run, id=9, conclusion="success", external_id="pr=3;base_ref=goal/g1;base=b")   # review F1
        self.assertEqual(gr.refused("g1", 4, api(runs=[run, other])), {"refused": 4, "check": 5})
        with self.assertRaisesRegex(gr.Refused, "already in the run record"):
            gr.refused("g1", 4, api())
        rec = gr.record("g1")
        self.assertIn("escalation (outside_envelope), waiting for Dorian", rec)
        self.assertIn("refused by goal-envelope: 1 file(s) outside the envelope", rec)
        self.assertIn("- d1 changes goals/g1/tests/test_g.py", rec)
        self.assertIsNone(gr.load("g1")["outcome"])          # held, not ended
        self.assertIsNone(self.next()[0])
        gr.acknowledge("g1", 1, "seen; carry on")
        self.assertEqual(self.next()[1]["step"], "build")

    def test_the_finish_finalizes_then_proposes_then_completes(self):  # GO-003.7
        self.start()
        bare = self.origin()
        gr.merged(self.repo, "g1", self.item("done = True\nsafe = True\n"), 1)
        self.rest_built()
        self.git("push", "-q", "origin", "goal/g1")
        tested = self.git("rev-parse", "goal/g1")
        posts = []
        post = lambda path, data: posts.append((path, data)) or {"number": 11 if len(posts) == 1 else 12}
        holds = Path(self.tmp.name, "holdouts"); holds.mkdir()
        os.environ["GSTACK_GOAL_HOLDOUTS"] = str(holds); self.addCleanup(os.environ.pop, "GSTACK_GOAL_HOLDOUTS", None)
        with self.assertRaisesRegex(gr.Refused, "no holdout at"):
            gr.finalize(self.repo, "g1", post, environments=self.envs, base="main")
        (holds / "g1.py").write_text(HOLDOUT_SRC + "# swapped\n")
        with self.assertRaisesRegex(gr.Refused, "doesn't match the approved holdout.sha256"):
            gr.finalize(self.repo, "g1", post, environments=self.envs, base="main")
        (holds / "g1.py").write_text(HOLDOUT_SRC)
        out = gr.finalize(self.repo, "g1", post, environments=self.envs, base="main")
        self.assertEqual(posts, [])                                                       # XE-049.5: no pull request
        g = lambda *a: subprocess.run(["git", "--git-dir", str(bare), *a], check=True, capture_output=True, text=True).stdout.strip()
        final = g("rev-parse", "goal/g1")                  # straight onto the goal branch
        self.assertEqual(out, {"finalized_head": final, "branch": "goal/g1"})
        self.assertEqual(g("rev-parse", "goal/g1^"), tested)                               # one commit on the tested head
        self.assertEqual(g("diff", "--name-only", tested, "goal/g1").split(), ["goal-runs/g1/RESULT.md", "goal-runs/g1/holdout.py"])
        self.assertEqual(g("show", "goal/g1:goal-runs/g1/holdout.py") + "\n", HOLDOUT_SRC)
        self.assertIn("# Goal run: g1", g("show", "goal/g1:goal-runs/g1/RESULT.md"))
        with self.assertRaisesRegex(gr.Refused, "already finalized"):
            gr.finalize(self.repo, "g1", post, environments=self.envs, base="main")

        compare = {"files": [{"filename": "goal-runs/g1/RESULT.md"}, {"filename": "goal-runs/g1/holdout.py"}]}
        get = lambda path: compare
        compare["files"].append({"filename": "src/sneak.py"})
        with self.assertRaisesRegex(gr.Refused, "not only"):
            gr.propose("g1", get, post, repo=self.repo, environments=self.envs, base="main")
        compare["files"].pop()
        post = lambda path, data: posts.append((path, data)) or {"number": 12}
        self.assertEqual(gr.propose("g1", get, post, repo=self.repo, environments=self.envs, base="main"), {"final_pr": 12, "review_lanes": 1})
        self.assertEqual(gr.load("g1")["review_lanes"], 1)          # XE-049.13: one changed file, so one lane
        self.assertEqual((posts[-1][1]["head"], posts[-1][1]["base"]), ("goal/g1", "main"))
        self.assertIn("merges as the bot (GO-011.2)", posts[-1][1]["body"])

        self.assertEqual(gr.load("g1")["delivery"]["changes"]["final"]["pr"], 12)      # GO-012.2: propose bound it
        merged_pr = {"number": 12, "base": {"ref": "main", "sha": self.git("rev-parse", "main")},
                     "head": {"ref": "goal/g1", "sha": final}, "merged": True, "merge_commit_sha": "f" * 40}
        with self.assertRaisesRegex(gr.Refused, "review bound in the delivery record"):   # GO-012: no review, no complete
            gr.complete("g1", 12, "f" * 40, lambda path: merged_pr)
        self.bind_review()
        with self.assertRaisesRegex(gr.Refused, "isn't the recorded goal pull request #12"):
            gr.complete("g1", 13, "f" * 40, lambda path: dict(merged_pr, number=13))
        self.assertEqual(gr.complete("g1", 12, "f" * 40, lambda path: merged_pr)["merge_recorded"], "f" * 40)
        self.assertIsNone(gr.load("g1")["outcome"])

    def test_the_whole_goal_review_carries_its_lanes_and_an_item_does_not(self):  # XE-049.13
        self.start()
        self.git("switch", "-q", "goal/g1")
        for k in range(4):
            self.commit(f"file {k}", {f"f{k}.py": "x\n"})
        self.git("switch", "-q", "main")
        st = gr.load("g1"); st["results"].append({"head": self.git("rev-parse", "goal/g1")}); gr.save(st)
        self.assertEqual(gr.review_lanes(self.repo, "g1", st, "main"), 2)     # serial goal: width 1, at least 2 lanes
        self.assertEqual(self.next()[1].get("review_lanes"), None)              # an item's step names no lanes
        st["review_lanes"] = 2
        prd = {"base": self.git("rev-parse", "main")}
        head = self.git("rev-parse", "goal/g1")
        review = {"packet": {"items": [f"g1/{i['n']}" for i in st["items"]], "repos": [{"base": prd["base"]}]}}
        self.assertTrue(any("review_lanes None, not 2" in x for x in gr.final_review_scope(self.repo, "g1", st, review, head, prd)))
        review["packet"]["review_lanes"] = 2
        self.assertFalse([x for x in gr.final_review_scope(self.repo, "g1", st, review, head, prd) if "review_lanes" in x])

    def test_sync_merges_main_and_bumps_the_top_level_version_again(self):  # XE-049.5
        mk = lambda top, b: json.dumps({"version": top, "plugins": [{"name": "a", "version": "0.1.0"},
                                                                    {"name": "b", "version": b}]}, indent=2) + "\n"
        self.commit("brief", {"goals/g1/GOAL.md": BRIEF + "\n## Release companion\nmarketplace\n",
                              ".claude-plugin/marketplace.json": mk("1.0.0", "0.1.0")})
        self.tree = self.git("rev-parse", "main:goals/g1")
        self.start(); bare = self.origin()
        gr.merged(self.repo, "g1", self.item("done = True\nsafe = True\n"), 1); self.rest_built()
        self.git("push", "-q", "origin", "goal/g1")
        holds = Path(self.tmp.name, "holdouts"); holds.mkdir(); (holds / "g1.py").write_text(HOLDOUT_SRC)
        os.environ["GSTACK_GOAL_HOLDOUTS"] = str(holds); self.addCleanup(os.environ.pop, "GSTACK_GOAL_HOLDOUTS", None)
        final = gr.finalize(self.repo, "g1", environments=self.envs, base="main")["finalized_head"]
        st = gr.load("g1"); st["final_pr"] = 9; gr.save(st)
        gr.bind_final(st, head=final, pr=9, base=self.git("rev-parse", "main"))
        self.commit("main ships b", {".claude-plugin/marketplace.json": mk("1.1.0", "0.2.0")})   # the same top line moves on main
        head = gr.sync(self.repo, "g1", self.envs, base="main")["finalized_head"]
        g = lambda *a: subprocess.run(["git", "--git-dir", str(bare), *a], check=True, capture_output=True, text=True).stdout.strip()
        self.assertEqual(g("rev-parse", "goal/g1"), head)
        self.assertEqual(g("rev-parse", f"{head}^1"), final)
        m = json.loads(g("show", f"{head}:.claude-plugin/marketplace.json"))
        self.assertEqual((m["version"], m["plugins"][1]["version"]), ("1.2.0", "0.2.0"))     # above main's, main's entry kept
        self.assertEqual(gr.load("g1")["resyncs"][-1], {"from": final, "to": head})
        self.commit("main touches the goal's file", {"goalmod.py": "done = 0\n"})
        with self.assertRaisesRegex(gr.Refused, "conflicts in \\['goalmod.py'\\]"):
            gr.sync(self.repo, "g1", self.envs, base="main")

    def test_a_sync_after_propose_is_accepted_and_anything_else_is_not(self):  # review F2
        self.start()
        self.origin()
        gr.merged(self.repo, "g1", self.item("done = True\nsafe = True\n"), 1)
        self.rest_built()
        self.git("switch", "-q", "goal/g1")
        final = self.commit("run record", {"goal-runs/g1/RESULT.md": "record\n", "goal-runs/g1/holdout.py": HOLDOUT_SRC})   # what the finalize merge leaves
        self.git("switch", "-q", "main")
        st = gr.load("g1"); st.update(final_pr=9, finalized_head=final); gr.save(st)
        gr.bind_final(st, head=final, pr=9, base=self.git("rev-parse", "main"))

        moves = []

        def sync(files):
            self.git("switch", "-q", "main")
            moves.append(1)
            m = self.commit("main moves", {"other/m.py": "m = %d\n" % len(moves)})
            self.git("switch", "-q", "goal/g1")
            self.git("merge", "-q", "--no-ff", "--no-commit", m)
            for k, v in files.items():
                (self.repo / k).write_text(v)
            self.git("add", "-A"); self.git("commit", "-q", "-m", "sync main")
            head = self.git("rev-parse", "HEAD")
            self.git("switch", "-q", "main")
            return head

        moved = sync({})
        self.assertEqual(gr.resync(self.repo, "g1", moved, base="main"), {"finalized_head": moved})
        merged_pr = {"base": {"ref": "main"}, "head": {"ref": "goal/g1", "sha": moved}, "merged": True, "merge_commit_sha": "f" * 40}
        with self.assertRaisesRegex(gr.Refused, "changes the run record"):
            gr.resync(self.repo, "g1", sync({"goal-runs/g1/RESULT.md": "forged\n"}), base="main")
        with self.assertRaisesRegex(gr.Refused, "isn't a merge onto the recorded head"):
            gr.resync(self.repo, "g1", final, base="main")

        def sync_tip(extra, off_main=False):       # main's tip plus one commit, merged onto the recorded head
            self.git("switch", "-q", "-c", f"tip{len(moves)}", "main")
            moves.append(1)
            if off_main:
                self.commit("a commit main doesn't have", {"other/off.py": "off\n"})
            if extra:
                self.commit("not empty", extra)
            else:
                self.git("commit", "-q", "--allow-empty", "-m", "Sync main")
            tip = self.git("rev-parse", "HEAD")
            self.git("switch", "-q", "--detach", gr.load("g1")["finalized_head"])
            self.git("merge", "-q", "--no-ff", "-m", "sync main", tip)
            head = self.git("rev-parse", "HEAD")
            self.git("switch", "-q", "main")
            return head
        empty_sync = sync_tip(None)
        self.assertEqual(gr.resync(self.repo, "g1", empty_sync, base="main"), {"finalized_head": empty_sync})
        with self.assertRaisesRegex(gr.Refused, "isn't on main or main's tip plus an empty commit"):
            gr.resync(self.repo, "g1", sync_tip({"other/z.py": "z\n"}), base="main")
        with self.assertRaisesRegex(gr.Refused, "isn't on main or main's tip plus an empty commit"):
            gr.resync(self.repo, "g1", sync_tip(None, off_main=True), base="main")   # empty, but not on top of main
        # GO-012.2 (review F1): the resync moved the delivery's final change with it and withdrew the old review
        final_ch = gr.load("g1")["delivery"]["changes"]["final"]
        self.assertEqual((final_ch["head"], final_ch["base"], final_ch["review_id"]), (empty_sync, self.git("rev-parse", "main"), None))
        merged_pr = dict(merged_pr, number=9, base={"ref": "main", "sha": self.git("rev-parse", "main")}, head={"ref": "goal/g1", "sha": empty_sync})
        with self.assertRaisesRegex(gr.Refused, "review bound in the delivery record"):   # the withdrawn review can't complete it
            gr.complete("g1", 9, "f" * 40, lambda path: merged_pr)
        rid = self.bind_review()                             # pinned to a commit on the resynced head without its holdout
        self.assertEqual(gr.complete("g1", 9, "f" * 40, lambda path: merged_pr)["merge_recorded"], "f" * 40)
        # and resume, observing GitHub's merge at the resynced head, recognizes it as this change's (merged_here)
        import goal_delivery as gd
        seen = dict(merged_pr, base=dict(merged_pr["base"], repo={"full_name": "o/r"}), merge_commit_sha="f" * 40, merged=True)
        obs = {"prs": {"final": seen}, "checks": {}, "reviews": {}, "checkouts": {}}
        self.assertEqual(gd.next_action(gr.load("g1")["delivery"], obs)["action"], "record_merge")

    def test_the_delivery_record_names_the_checkouts_origin_not_a_label(self):   # GO-012.1, review F2
        self.git("remote", "set-url", "origin", "https://github.com/MoxyWolfLLC/example.git")
        with self.assertRaisesRegex(gr.Refused, "origin is MoxyWolfLLC/example, not o/r"):
            self.start(repo_name="o/r")
        self.git("remote", "set-url", "origin", str(Path(self.tmp.name, "mirror.git")))     # a local mirror isn't a repository identity
        with self.assertRaisesRegex(gr.Refused, "names no github.com repository"):
            self.start(repo_name="MoxyWolfLLC/example")
        for url in ("/srv/mirrors/github.com/MoxyWolfLLC/example.git", "https://notgithub.com/MoxyWolfLLC/example.git",
                    "https://github.com.evil.example/MoxyWolfLLC/example.git"):   # review F2 round 3: the substring isn't the host
            self.git("remote", "set-url", "origin", url)
            with self.subTest(url=url), self.assertRaisesRegex(gr.Refused, "names no github.com repository"):
                self.start(repo_name="MoxyWolfLLC/example")
        self.git("remote", "remove", "origin")
        with self.assertRaisesRegex(gr.Refused, "is unset and names no github.com repository"):
            self.start(repo_name="MoxyWolfLLC/example")
        self.git("remote", "add", "origin", "git@github.com:MoxyWolfLLC/example.git")
        st = self.start(repo_name="moxywolfllc/example")     # agreeing, case-insensitively, over ssh
        self.assertEqual(st["delivery"]["changes"]["final"]["repo"], "MoxyWolfLLC/example")
        self.assertEqual(st["delivery"]["approval"]["repo"], "MoxyWolfLLC/example")

    def test_finalize_needs_the_goal_branch_where_the_tests_passed(self):  # GO-003.7
        self.start()
        self.origin()
        gr.merged(self.repo, "g1", self.item("done = True\nsafe = True\n"), 1)   # not pushed: origin is behind
        self.rest_built()
        with self.assertRaisesRegex(gr.Refused, "where the goal tests passed"):
            gr.finalize(self.repo, "g1", lambda p, d: {"number": 1}, environments=self.envs, base="main")

    def test_a_failed_holdout_stops_the_run(self):  # GO-003.6
        self.start()
        out = gr.stop("g1", "goal-holdout failed: possible reward hack")
        self.assertEqual(out["outcome"], "stopped")
        self.assertEqual(self.next(), (False, out))
        with self.assertRaisesRegex(gr.Refused, "already ended"):
            gr.stop("g1", "again")

    def test_a_holdout_missing_a_package_escalates_as_that(self):  # GO-003 amendment, 2026-11-02
        self.start()
        gr.holdout_failed("g1", "ERROR: test_add (goal_holdout.H.test_add)\nModuleNotFoundError: No module named 'requests'")
        texts = [m["text"] for m in gr.load("g1").get("messages", []) if m.get("trigger") == "holdout"]
        self.assertTrue(texts and "missing package requests" in texts[-1] and "reward hack," not in texts[-1], texts)
        self.assertEqual(gr.load("g1")["outcome"], "stopped")

    def test_a_failed_holdout_goes_to_dorian_with_no_successor(self):  # XE-049.6 (was GO-011.9's successor)
        self.start()
        gr.holdout_failed("g1", "FAIL: test_x")
        texts = [m["text"] for m in gr.load("g1").get("messages", []) if m.get("trigger") == "holdout"]
        self.assertTrue(texts and "only on his approval" in texts[-1] and "--s1" not in texts[-1], texts)
        self.assertFalse(hasattr(gr, "next_goal"))

    def test_a_successors_record_names_its_own_pr_and_its_roots_approval_apart(self):  # review 20261115-080201 F3
        self.start()
        self.assertIn("- Approved in PR #", gr.record("g1"))
        st = gr.load("g1"); st["approval_pr"], st["approval_head"] = 5, "2" * 40
        gr.save(st)
        rec = gr.record("g1")
        self.assertIn("a successor (GO-011.9) approved by review", rec)
        self.assertIn("root goal's PR #5 at 222222222222", rec)

    def test_a_blocked_final_review_ends_the_run_and_goes_to_dorian(self):  # XE-049.6 (was GO-011.9)
        self.start()
        out = gr.review_failed("g1", "rid-1", "F1 an ownerless packet skips data_use")
        self.assertEqual(out["outcome"], "stopped")
        texts = [m["text"] for m in gr.load("g1").get("messages", []) if m.get("trigger") == "review"]
        self.assertTrue(texts and "rid-1" in texts[-1] and "only on his approval" in texts[-1], texts)
        with self.assertRaisesRegex(gr.Refused, "already ended"):
            gr.review_failed("g1", "rid-2", "again")

    def test_an_installed_plugin_copy_refuses_to_run(self):  # review F1
        import shutil
        copy = Path(self.tmp.name, "plugin", "scripts")
        shutil.copytree(Path(gr.__file__).parent, copy, ignore=shutil.ignore_patterns("__pycache__"))
        r = subprocess.run([sys.executable, str(copy / "goal_run.py"), "next", "g1"], capture_output=True, text=True)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("runs from a checkout of the repository", r.stderr)

    def test_no_run_folder_no_run(self):
        os.environ.pop("GSTACK_GOAL_RUN_DIR")
        with self.assertRaisesRegex(gr.Refused, "GSTACK_GOAL_RUN_DIR"):
            self.start()

    def test_cli_next_exits_zero_only_to_continue(self):
        self.start()
        self.assertEqual(gr.main(["next", "g1"], self.repo), 1)   # origin/main doesn't exist here: stop
        self.assertEqual(gr.load("g1")["outcome"], "stopped")



class ParallelPlan(RunnerFixture):
    """GO-017: a goal approved with DEPS.json hands dispatch to the swarm coordinator; goal_run still gates each merge
    in dependency order. A goal without one (every other test here) stays serial."""
    DEPS = {"version": 1, "max_workers": 3, "items": {
        "1": {"id": "scaffold", "writes": ["helper.py"]},
        "2": {"id": "done", "writes": ["goalmod.py"], "integrate_after": []},
        "3": {"id": "polish", "writes": ["goalmod.py"], "integrate_after": ["done"]}}}

    def setUp(self):
        super().setUp()
        self.commit("goal approved with a dependency plan", {"goals/g1/DEPS.json": json.dumps(self.DEPS)})
        self.tree = self.git("rev-parse", "main:goals/g1")

    def test_next_hands_every_unmerged_item_to_the_coordinator(self):
        self.start()
        ok, step = self.next()
        self.assertTrue(ok)
        self.assertEqual((step["step"], [i["n"] for i in step["items"]]), ("swarm", [1, 2, 3]))
        self.assertTrue(step["swarm_run"].endswith("/g1/swarm"))
        self.assertTrue(Path(step["goal_dir"], "DEPS.json").is_file())

    def test_merges_follow_integration_order_not_plan_order(self):
        self.start()
        with self.assertRaisesRegex(gr.Refused, r"integrates after item\(s\) \[2\]"):
            gr.merged(self.repo, "g1", self.item("done = False\nsafe = True\np = 1\n"), 3)
        gr.merged(self.repo, "g1", self.item("done = True\nsafe = True\n"), 2)       # item 2 before item 1: no dependency
        self.assertEqual(gr.load("g1")["done"], [2])
        gr.merged(self.repo, "g1", self.item("done = True\nsafe = True\np = 1\n"), 3)
        self.assertEqual([i["n"] for i in self.next()[1]["items"]], [1])

    def test_an_item_behind_an_unmerged_prerequisite_can_still_be_reported_failed(self):
        self.start()
        out = gr.failed("g1", 3, "blocked: its prerequisite done is blocked")
        self.assertEqual(out["outcome"], "stopped")

    def test_a_blocked_item_is_told_to_dorian_at_once_and_the_run_goes_on(self):
        self.start()
        gr.blocked("g1", 2, "rounds_exhausted after 3 rounds")
        st = gr.load("g1")
        self.assertEqual([(m["trigger"], m["kind"]) for m in st["messages"] if m["kind"] == "escalation"], [("review_cap", "escalation")])
        ok, step = self.next()
        self.assertEqual((ok, step["step"], st["outcome"]), (True, "swarm", None))
        gr.merged(self.repo, "g1", self.item("done = False\nsafe = True\nh = 1\n"), 1)   # independent item 1 still merges

    def test_blocked_is_refused_on_a_serial_run(self):
        (self.repo / "goals" / "g1" / "DEPS.json").unlink()
        self.git("add", "-A"); self.git("commit", "-q", "-m", "serial")
        self.tree = self.git("rev-parse", "main:goals/g1")
        self.start()
        with self.assertRaisesRegex(gr.Refused, "for a parallel run"):
            gr.blocked("g1", 1, "x")

    def test_a_successor_never_starts(self):  # XE-049.6: retired, with or without a DEPS.json
        for f in ("GOAL.md", "PLAN.md", "DEPS.json", "holdout.sha256"):
            src = self.repo / "goals" / "g1" / f
            self.commit("successor", {f"goals/g1--s1/{f}": src.read_text()})
        self.tree = self.git("rev-parse", "main:goals/g1--s1")
        with self.assertRaisesRegex(gr.Refused, "successors are retired"):
            gr.start(self.repo, "g1--s1", 7, "claude/claude-opus", self.verify(), {"contents": "write", "pull_requests": "write"},
                     self.create, base="main", repo_name="o/r", environments=lambda: ["goal-holdout"])

    def test_a_plan_whose_overlapping_writes_have_no_order_is_refused_at_start(self):
        bad = dict(self.DEPS, items=dict(self.DEPS["items"], **{"3": {"id": "polish", "writes": ["goalmod.py"]}}))
        self.commit("unordered", {"goals/g1/DEPS.json": json.dumps(bad)})
        self.tree = self.git("rev-parse", "main:goals/g1")
        with self.assertRaisesRegex(ValueError, "overlapping paths with no order"):
            self.start()


class MergedUsesTheContainer(RunnerFixture):
    def test_merged_runs_the_goal_tests_through_sandboxed(self):
        """GO-003.11: merged judges a head the way goal-tests does, not on the bare host."""
        self.start(); self.next()
        seen = []
        real = gr.gb.sandboxed
        main_goalmod = (self.repo / "goalmod.py").read_text() if (self.repo / "goalmod.py").exists() else None

        def fake(goal, trusted, candidate=None):
            # review F1: the verdict script's tree is main as the run started, not the candidate
            t = Path(trusted, "goalmod.py")
            seen.append((Path(trusted) != Path(candidate), t.read_text() if t.exists() else None,
                         Path(candidate, "goalmod.py").read_text()))
            return lambda r, g, tid: "passed"
        gr.gb.sandboxed = fake
        gr.SANDBOXED = True
        try:
            out = gr.merged(self.repo, "g1", self.item("done = False\nsafe = True\nx = 1\n"), 1)
        finally:
            gr.gb.sandboxed, gr.SANDBOXED = real, False
        self.assertEqual(seen, [(True, main_goalmod, "done = False\nsafe = True\nx = 1\n")])
        self.assertEqual(set(out["results"].values()), {"passed"})


class Resume(RunnerFixture):
    """Goal gstack-delivery-through-merge item 2: resume reads the persisted delivery, re-observes
    GitHub and the review records, records only what GitHub itself answered, and returns the next
    supervisor action; an unreadable budget or authority record blocks it."""

    def delivery_state(self):
        self.start(); head = self.item("done = True\nsafe = True\n")
        st = gr.load("g1")
        reviews = Path(self.tmp.name, "reviews"); (reviews / "rev-1").mkdir(parents=True)
        (reviews / "rev-1" / "state.json").write_text(json.dumps({"outcome": "no_blocking_findings", "heads": [[head]]}))
        (reviews / "rev-1" / "packet.json").write_text(json.dumps({"repos": [{"path": str(self.repo), "head": head, "base": st["main_at_start"], "review_base": st["main_at_start"]}]}))
        os.environ["GSTACK_PEER_REVIEW_DIR"] = str(reviews); self.addCleanup(os.environ.pop, "GSTACK_PEER_REVIEW_DIR", None)
        st["delivery"] = {"schema_version": 1, "goal": "g1", "approval": {"repo": "o/r", "pr": 7, "review_id": 4242, "head": "h" * 40, "owner": "d"},
                          "max_review_rounds": 3, "active_seconds": 5, "source_bindings": [],
                          "changes": {"implementation": {"repo": "o/r", "path": str(self.repo), "base": st["main_at_start"], "head": head,
                                                         "target": "main", "pr": 42, "review_id": "rev-1", "review_attempts": [],
                                                         "original_findings": [], "merge": None, "release_record": None}},
                          "release_companion": None, "required_checkouts": []}
        gr.save(st)
        d = gr.run_dir("g1"); (d / "spend.jsonl").touch()
        self.assertTrue((d / "ledger.jsonl").is_file() and (d / "goal" / "GOAL.md").is_file())
        return head

    def github(self, head, merged=False, checks="success", approval=None, base_ref="main", other_repo=None):
        """A GitHub reader for the delivery: the approving review, one pull request and its checks.
        other_repo: {pr: pr_json} answered for repository o/other (review F5)."""
        approval = ({"id": 4242, "state": "APPROVED", "commit_id": "h" * 40, "user": {"login": "d"}} if approval is None
                    else None if approval == "missing" else approval)
        def get(path):
            if path.startswith("repos/o/other/") and other_repo is not None:
                if path.endswith("/pulls/42"):
                    return other_repo
                if path.endswith("/check-runs"):
                    return {"check_runs": []}
                return None
            if path.endswith("/pulls/7/reviews/4242"):
                return approval
            if path.endswith("/pulls/42"):
                return {"number": 42, "merged": merged, "merge_commit_sha": "m" * 40 if merged else None,
                        "head": {"sha": head}, "base": {"ref": base_ref, "sha": gr.load("g1")["main_at_start"], "repo": {"full_name": "o/r"}},
                        "mergeable_state": "clean", "merged_by": {"login": "moxywolf-agent[bot]"}, "merged_at": "t"}
            if path.endswith("/check-runs"):
                bound = f"pr=42;base_ref={base_ref};base={gr.load('g1')['main_at_start']}"
                return {"check_runs": [{"id": i, "name": n, "status": "completed", "conclusion": checks, "external_id": bound}
                                       for i, n in enumerate(("tests", "goal-envelope", "goal-tests"), 1)]}
            return None
        return get

    def test_resume_establishes_the_approval_and_the_ledgers_before_anything(self):   # review F1
        head = self.delivery_state()
        for bad in ({"id": 4242, "state": "COMMENTED", "commit_id": "h" * 40, "user": {"login": "d"}},
                    {"id": 4242, "state": "APPROVED", "commit_id": "x" * 40, "user": {"login": "d"}},
                    {"id": 4242, "state": "APPROVED", "commit_id": "h" * 40, "user": {"login": "someone-else"}}, "missing"):
            with self.assertRaises(gr.Refused) as c:
                gr.resume("g1", self.github(head, approval=bad), "o/r")
            self.assertIn("authority not established", str(c.exception))
        st = gr.load("g1"); st["delivery"]["approval"]["head"] = "f" * 40; gr.save(st)   # an invented approval head
        with self.assertRaises(gr.Refused) as c:
            gr.resume("g1", self.github(head), "o/r")
        self.assertIn("not this run's", str(c.exception))
        st = gr.load("g1"); st["delivery"]["approval"]["head"] = "h" * 40; gr.save(st)
        (gr.run_dir("g1") / "ledger.jsonl").write_text("")                                 # valid JSON, no grants
        with self.assertRaises(gr.Refused) as c:
            gr.resume("g1", self.github(head), "o/r")
        self.assertIn("grants no push", str(c.exception))

    def test_a_review_of_another_head_or_a_retargeted_pull_request_does_not_merge(self):   # review F2
        head = self.delivery_state()
        reviews = Path(os.environ["GSTACK_PEER_REVIEW_DIR"])
        (reviews / "rev-1" / "state.json").write_text(json.dumps({"outcome": "no_blocking_findings", "heads": [["o" * 40]]}))
        out = gr.resume("g1", self.github(head), "o/r")
        self.assertIn("pending", out["next"]); self.assertIn("not the candidate head", out["next"]["pending"])
        (reviews / "rev-1" / "state.json").write_text(json.dumps({"outcome": "no_blocking_findings", "heads": [[head]]}))
        base = gr.load("g1")["main_at_start"]
        (reviews / "rev-1" / "packet.json").write_text(json.dumps({"repos": [{"path": str(self.repo), "head": head, "base": base, "review_base": base}]}))
        self.assertEqual(gr.resume("g1", self.github(head), "o/r")["next"]["action"], "merge")
        self.assertIn("blocked", gr.resume("g1", self.github(head, base_ref="release"), "o/r")["next"])
        # round 2 F2: the review must have been of this candidate range, from this repository, with a packet
        (reviews / "rev-1" / "packet.json").write_text(json.dumps({"repos": [{"path": str(self.repo), "head": head, "base": "e" * 40, "review_base": "e" * 40}]}))
        out = gr.resume("g1", self.github(head), "o/r"); self.assertIn("not the candidate range", out["next"]["pending"])
        (reviews / "rev-1" / "packet.json").unlink()
        out = gr.resume("g1", self.github(head), "o/r"); self.assertIn("no packet", out["next"]["pending"])

    def test_a_two_repository_review_is_read_at_this_change_repository(self):   # round 2 F8
        head = self.delivery_state()
        reviews = Path(os.environ["GSTACK_PEER_REVIEW_DIR"]); base = gr.load("g1")["main_at_start"]
        other = Path(self.tmp.name, "other"); other.mkdir()
        (reviews / "rev-1" / "state.json").write_text(json.dumps({"outcome": "no_blocking_findings", "heads": [["a" * 40, head]]}))
        (reviews / "rev-1" / "packet.json").write_text(json.dumps({"repos": [
            {"path": str(other), "head": "a" * 40, "base": "b" * 40, "review_base": "b" * 40},
            {"path": str(self.repo), "head": head, "base": base, "review_base": base}]}))
        self.assertEqual(gr.resume("g1", self.github(head), "o/r")["next"]["action"], "merge")
        (reviews / "rev-1" / "packet.json").write_text(json.dumps({"repos": [
            {"path": str(self.repo), "head": head, "base": base, "review_base": base},
            {"path": str(self.repo), "head": head, "base": base, "review_base": base}]}))
        self.assertIn("2 of the review's 2 repositories match", gr.resume("g1", self.github(head), "o/r")["next"]["pending"])

    def test_a_persisted_merge_github_contradicts_is_invalidated_not_trusted(self):   # review F3
        head = self.delivery_state()
        st = gr.load("g1"); st["delivery"]["changes"]["implementation"]["merge"] = {"verified": True, "head": head, "sha": head}; gr.save(st)
        out = gr.resume("g1", self.github(head, merged=False), "o/r")
        m = gr.load("g1")["delivery"]["changes"]["implementation"]["merge"]
        self.assertFalse(m["verified"]); self.assertTrue(m["contradicted"]); self.assertEqual(m["was"]["sha"], head)
        self.assertEqual(out["next"]["action"], "merge", "GitHub's answer, not the record, decides: the candidate is unmerged and green")
        self.assertNotEqual(out["delivery_status"], "complete")
        out = gr.resume("g1", self.github(head, merged=True), "o/r")       # GitHub's own answer, then, is what counts
        self.assertEqual(out["next"]["action"], "record_release")

    def test_two_repositories_sharing_a_pull_request_number_are_observed_apart(self):   # review F5
        head = self.delivery_state()
        st = gr.load("g1"); ch = st["delivery"]["changes"]["implementation"]
        st["delivery"]["changes"]["other"] = dict(ch, repo="o/other", pr=42, review_id="rev-1", merge=None, release_record=None)
        gr.save(st)
        other = {"number": 42, "merged": True, "merge_commit_sha": head, "head": {"sha": head}, "base": {"ref": "main", "repo": {"full_name": "o/other"}},
                 "merged_by": {"login": "moxywolf-agent[bot]"}, "merged_at": "t"}
        out = gr.resume("g1", self.github(head, merged=False, other_repo=other), "o/r")
        d = gr.load("g1")["delivery"]["changes"]
        self.assertIsNone(d["implementation"]["merge"], "the other repository's merge must not mark this one")
        self.assertTrue(d["other"]["merge"]["verified"]); self.assertIn("/repos/o/other/pulls/42", d["other"]["merge"]["observed_from"])
        self.assertEqual(out["next"], {"action": "merge", "change": "implementation", "head": head, "pr": 42})

    def test_resume_observes_and_returns_merge_when_everything_is_green(self):
        head = self.delivery_state()
        out = gr.resume("g1", self.github(head), "o/r")
        self.assertEqual(out["next"], {"action": "merge", "change": "implementation", "head": head, "pr": 42})
        self.assertEqual(out["delivery_status"], "in_progress")
        saved = gr.load("g1")["delivery"]
        self.assertIsNone(saved["changes"]["implementation"]["merge"], "no merge was observed, so none is recorded")
        self.assertEqual(saved["last_observed"]["next"]["action"], "merge")

    def test_a_declared_merge_counts_for_nothing_and_an_observed_one_is_recorded_from_github(self):
        head = self.delivery_state()
        st = gr.load("g1"); st["delivery"]["changes"]["implementation"]["merge"] = {"head": head, "sha": head}; gr.save(st)
        out = gr.resume("g1", self.github(head), "o/r")
        self.assertEqual(out["next"]["action"], "merge", "a model-written merge field is not a merge")
        out = gr.resume("g1", self.github(head, merged=True), "o/r")
        self.assertEqual(out["next"]["action"], "record_release")
        m = gr.load("g1")["delivery"]["changes"]["implementation"]["merge"]
        self.assertTrue(m["verified"]); self.assertEqual(m["merged_by"], "moxywolf-agent[bot]"); self.assertIn("/pulls/42", m["observed_from"])

    def test_red_checks_or_an_unclean_review_are_pending_and_an_unreadable_budget_blocks(self):
        head = self.delivery_state()
        self.assertIn("pending", gr.resume("g1", self.github(head, checks="failure"), "o/r")["next"])
        Path(os.environ["GSTACK_PEER_REVIEW_DIR"], "rev-1", "state.json").write_text(json.dumps({"outcome": "blocking_findings", "heads": [[head]]}))
        self.assertIn("pending", gr.resume("g1", self.github(head), "o/r")["next"])
        (gr.run_dir("g1") / "ledger.jsonl").write_text("{not json\n")
        with self.assertRaises(gr.Refused) as c:
            gr.resume("g1", self.github(head), "o/r")
        self.assertIn("authority", str(c.exception))
        (gr.run_dir("g1") / "ledger.jsonl").unlink()
        with self.assertRaises(gr.Refused):
            gr.resume("g1", self.github(head), "o/r")

    def test_a_run_without_a_delivery_record_cannot_resume(self):
        """GO-012.7: start writes the record now; a run from before GO-012 (no record) still refuses."""
        self.start()
        st = gr.load("g1"); st.pop("delivery"); gr.save(st)
        with self.assertRaisesRegex(gr.Refused, "no delivery record to resume"):
            gr.resume("g1", self.github("x" * 40), "o/r")

    def test_start_writes_the_delivery_record_from_the_approval_it_verified(self):   # GO-012.1
        st = self.start()
        dl = st["delivery"]
        self.assertEqual(dl["approval"], {"repo": "o/r", "pr": 7, "review_id": 4242, "head": "h" * 40, "owner": "dorianatmoxywolf"})
        self.assertEqual((list(dl["changes"]), dl["release_companion"], dl["required_checkouts"], dl["max_review_rounds"]), (["final"], None, [], 2))
        final = dl["changes"]["final"]
        self.assertEqual((final["target"], final["final"], final["base"], final["head"], final["pr"], final["review_id"]),
                         ("main", True, st["main_at_start"], None, None, None))
        self.assertEqual(final["path"], str(self.repo.resolve()))

    def test_a_brief_declares_the_companion_and_checkouts_or_start_refuses(self):   # GO-012.1
        self.commit("brief", {"goals/g1/GOAL.md": BRIEF + "\n## Release companion\nelsewhere\n"}); self.tree = self.git("rev-parse", "main:goals/g1")
        with self.assertRaisesRegex(gr.Refused, "Release companion is 'elsewhere'"):
            self.start()
        self.commit("brief", {"goals/g1/GOAL.md": BRIEF + "\n## Required checkouts\n- mac /x\n"}); self.tree = self.git("rev-parse", "main:goals/g1")
        with self.assertRaisesRegex(gr.Refused, "isn't `name path host branch`"):
            self.start()
        self.commit("brief", {"goals/g1/GOAL.md": BRIEF + "\n## Required checkouts\n- mac /a h main\n- mac /b h main\n"}); self.tree = self.git("rev-parse", "main:goals/g1")
        with self.assertRaisesRegex(gr.Refused, "names 'mac' twice"):     # review 20261028-075808 F1: a name keys one observation
            self.start()
        self.assertFalse((gr.run_dir("g1") / "ledger.jsonl").exists(), "a refused start opened no ledger")

    def test_the_release_relationship_has_one_home(self):   # GO-012.3, by source
        """Both halves of the rule: the finalized head (merged == recorded) and the tested head (the review
        pinned to it). Every comparison of either lives in release_relationship or in a reading it is
        given (final_review_pinned), a finalize step (finalize) or a resync's
        parent check; none in a merge-shaped consumer (review 20261028-075808 F2)."""
        here = Path(__file__).resolve().parent
        files = ("goal_run.py", "goal_delivery.py", "peer_review.py", "goal_guard.py")
        allowed = {"goal_guard.py": {"release_relationship"},
                   "goal_run.py": {"final_review_pinned", "finalize", "resync"}}
        import re
        T = r'(?:state\["results"\]\[-1\]\["head"\]|\btested(?:_head)?\b)'
        tested_cmp = re.compile(T + r"\s*(?:==|!=|\bin\b|\bnot in\b)|(?:==|!=|\bin\b|\bnot in\b)\s*\[?" + T)
        finalized, tested = {}, {}
        for name in files:
            lines = (here / name).read_text().splitlines()
            for n, line in enumerate(lines, 1):
                if line.strip().startswith("#"):
                    continue
                if ("finalized_head" in line or "head == finalized" in line) and ("==" in line or "!=" in line):
                    finalized.setdefault(name, []).append(n)
                if tested_cmp.search(line):
                    tested.setdefault(name, []).append(n)
        print(f"examined {len(files)} files; finalized-head comparisons at {finalized}; tested-head comparisons at {tested}")
        src = (here / "goal_guard.py").read_text()
        rel = src[src.index("def release_relationship"):src.index("def final_merge_allowed")]
        self.assertIn("head == finalized", rel)
        self.assertEqual(sorted(finalized), ["goal_guard.py", "goal_run.py"]); self.assertEqual(len(finalized["goal_guard.py"]), 1)
        for table in (finalized, tested):
            for name, ns in table.items():
                lines = (here / name).read_text().splitlines()
                for n in ns:
                    inside = next(l.split("(")[0][4:] for l in reversed(lines[:n]) if l.startswith("def "))
                    self.assertIn(inside, allowed.get(name, set()), f"{name}:{n} ({inside}) restates the release rule")



class ResumeExecutes(Resume):
    """Goal gstack-delivery-through-merge item 3: with a GitHub writer, resume carries out each
    allowed action through the existing gates; a lost response is found by observing, never by a
    second merge request; a record already written is reused; a gate that holds stops it."""

    def writer(self, fail=False):
        calls = []
        def put(path, data):
            calls.append((path, data))
            if fail:
                raise ConnectionResetError("the response was lost")
            return {"merged": True}
        return put, calls

    def test_the_owner_gate_still_holding_stops_before_any_merge_request(self):
        head = self.delivery_state()
        put, calls = self.writer()
        base_get = self.github(head)
        get = lambda path: ({"environments": [{"name": "goal-holdout"}]} if path.endswith("/environments") else [] if "/deployments" in path
                            else base_get(path))
        with self.assertRaises(gr.Refused) as c:      # the real act(): main isn't this run's goal pull request
            gr.resume("g1", get, "o/r", put=put)
        self.assertIn("an item merges into goal/g1, not main", str(c.exception))
        self.assertEqual(calls, [])
        self.assertNotIn("merge_requested", gr.load("g1")["delivery"]["changes"]["implementation"])

    def test_a_moved_pull_request_head_is_never_merged(self):
        head = self.delivery_state()
        put, calls = self.writer()
        out = gr.resume("g1", self.github("o" * 40), "o/r", put=put)
        self.assertIn("blocked", out["next"]); self.assertIn("moved head", out["next"]["blocked"])
        self.assertEqual((calls, out["executed"]), ([], []))

    def test_a_lost_merge_response_is_found_on_github_and_never_requested_again(self):
        head = self.delivery_state()
        orig = gr.act; gr.act = lambda *a, **k: {"allowed": "merge"}; self.addCleanup(setattr, gr, "act", orig)
        put, calls = self.writer(fail=True)
        out = gr.resume("g1", self.github(head), "o/r", put=put)
        self.assertEqual(len(calls), 1); self.assertEqual(calls[0][1]["sha"], head)
        self.assertIn("doesn't show it merged yet", out["stopped_by"])
        ch = gr.load("g1")["delivery"]["changes"]["implementation"]
        self.assertIn("lost", ch["merge_requested"]["response"]); self.assertFalse((ch.get("merge") or {}).get("verified"))
        self.assertEqual(out["executed"][0]["action"], "merge")
        put2, calls2 = self.writer()
        reviews = Path(os.environ["GSTACK_PEER_REVIEW_DIR"])
        (reviews / "rev-1" / "release-o-r-42.json").write_text(json.dumps({"review_id": "rev-1", "repo": "o/r", "head": head, "merge_commit": "m" * 40, "outcome": "agent_merge_autonomous"}))
        out = gr.resume("g1", self.github(head, merged=True), "o/r", put=put2)   # GitHub had merged it
        self.assertEqual(calls2, [])
        ch = gr.load("g1")["delivery"]["changes"]["implementation"]
        self.assertTrue(ch["merge"]["verified"]); self.assertTrue(ch["release_record"]["verified"])
        self.assertEqual(out["delivery_status"], "complete")

    def test_a_failure_after_the_record_was_written_resumes_without_rewriting_it(self):
        head = self.delivery_state()
        reviews = Path(os.environ["GSTACK_PEER_REVIEW_DIR"])
        f = reviews / "rev-1" / "release-o-r-42.json"
        f.write_text(json.dumps({"review_id": "rev-1", "repo": "o/r", "head": head, "merge_commit": "m" * 40, "outcome": "agent_merge_autonomous"}))
        before = f.read_bytes()
        put, calls = self.writer()
        for _ in range(2):
            out = gr.resume("g1", self.github(head, merged=True), "o/r", put=put)
            self.assertEqual(out["delivery_status"], "complete")
        self.assertEqual((f.read_bytes(), calls), (before, []))
        f.write_text(json.dumps({"head": "o" * 40, "merge_commit": "m" * 40}))   # a record of another head is refused
        st = gr.load("g1"); st["delivery"]["changes"]["implementation"]["release_record"] = None; gr.save(st)
        out = gr.resume("g1", self.github(head, merged=True), "o/r", put=put)
        self.assertIn("not this change's merge", out["stopped_by"])
        self.assertNotEqual(out["delivery_status"], "complete")

    def test_a_missing_release_companion_prevents_complete(self):
        head = self.delivery_state()
        st = gr.load("g1"); dl = st["delivery"]
        dl["changes"]["marketplace"] = dict(dl["changes"]["implementation"], pr=43, review_id="rev-2", merge=None, release_record=None)
        dl["release_companion"] = "marketplace"; gr.save(st)
        reviews = Path(os.environ["GSTACK_PEER_REVIEW_DIR"])
        (reviews / "rev-1" / "release-o-r-42.json").write_text(json.dumps({"review_id": "rev-1", "repo": "o/r", "head": head, "merge_commit": "m" * 40, "outcome": "agent_merge_autonomous"}))
        put, calls = self.writer()
        out = gr.resume("g1", self.github(head, merged=True), "o/r", put=put)   # #43 isn't observed
        self.assertNotEqual(out["delivery_status"], "complete")
        self.assertIn("marketplace: not merged", out["missing"])
        self.assertEqual(calls, [])



class Repairs(ResumeExecutes):
    """Goal gstack-delivery-completion: regression cases for review 20261027-101630-b321160-f16vgusw
    F3 (a stopped or held run advances nothing) and the persisted merge request (never resent by a
    fresh process). Written before the fix."""

    def snapshot(self):
        return (gr.run_dir("g1") / "state.json").read_bytes()

    def test_r3_a_stopped_or_held_run_records_releases_merges_and_syncs_nothing(self):
        head = self.delivery_state()
        orig = gr.act; gr.act = lambda *a, **k: {"allowed": "merge"}; self.addCleanup(setattr, gr, "act", orig)
        for setup in ("stopped", "held"):
            st = gr.load("g1")
            if setup == "stopped":
                st["outcome"], st["reason"] = "stopped", "rounds_exhausted"
            else:
                st["outcome"] = None
                st.setdefault("messages", []).append({"n": 99, "kind": "escalation", "trigger": "dorian_call", "item": None,
                                                      "text": "held", "at": "t", "waits": True, "status": "open", "words": None, "delivered": True})
            gr.save(st)
            before = self.snapshot()
            put, calls = self.writer()
            for merged in (False, True):
                out = gr.resume("g1", self.github(head, merged=merged), "o/r", put=put)
                self.assertEqual(out["executed"], []); self.assertIn("refused", out)
            self.assertEqual(calls, [])
            self.assertEqual(self.snapshot(), before, f"a {setup} run's delivery state is preserved")
            st = gr.load("g1"); st["outcome"] = None; st["messages"] = [m for m in st.get("messages", []) if m.get("n") != 99]; gr.save(st)

    def test_r4_a_merge_request_persisted_by_an_earlier_process_is_never_sent_again(self):
        head = self.delivery_state()
        orig = gr.act; gr.act = lambda *a, **k: {"allowed": "merge"}; self.addCleanup(setattr, gr, "act", orig)
        st = gr.load("g1")
        st["delivery"]["changes"]["implementation"]["merge_requested"] = {"at": "2026-10-27T00:00:00Z", "head": head, "pr": 42}
        gr.save(st)                                                       # the earlier process died after asking
        put, calls = self.writer()
        out = gr.resume("g1", self.github(head), "o/r", put=put)          # GitHub still shows it unmerged
        self.assertEqual(calls, [])
        self.assertIn("earlier", out["stopped_by"] or out["next"].get("blocked", "") or out["next"].get("pending", ""))
        reviews = Path(os.environ["GSTACK_PEER_REVIEW_DIR"])
        (reviews / "rev-1" / "release-o-r-42.json").write_text(json.dumps({"review_id": "rev-1", "repo": "o/r", "head": head, "merge_commit": "m" * 40, "outcome": "agent_merge_autonomous"}))
        out = gr.resume("g1", self.github(head, merged=True), "o/r", put=put)   # it had landed after all
        self.assertEqual(calls, []); self.assertEqual(out["delivery_status"], "complete")



class RepairsRound2(ResumeExecutes):
    """Review 20261027-124210-98b5ed8-o897p6eo F2 and F3. Written before the fix."""

    def test_f2_a_pending_decision_never_ends_the_run_complete(self):
        head = self.delivery_state()
        st = gr.load("g1"); ch = st["delivery"]["changes"]["implementation"]
        ch["merge"] = {"verified": True, "head": head, "sha": "m" * 40}
        ch["release_record"] = {"verified": True, "path": "/r"}
        st["final_pr"] = 42; gr.save(st)
        base_get = self.github(head, merged=True)
        lost = lambda path: None if path.endswith("/pulls/42") else base_get(path)   # the PR can't be read now
        put, calls = self.writer()
        out = gr.resume("g1", lost, "o/r", put=put)
        self.assertNotEqual(out["delivery_status"], "complete")
        self.assertIn("pending", out["next"])
        self.assertIsNone(gr.load("g1")["outcome"], "a pending decision leaves the run open")

    def test_f3_an_out_of_lane_or_foreign_release_record_is_not_a_verified_release(self):
        head = self.delivery_state()
        reviews = Path(os.environ["GSTACK_PEER_REVIEW_DIR"])
        f = reviews / "rev-1" / "release-o-r-42.json"
        for rec in ({"review_id": "rev-1", "repo": "o/r", "head": head, "merge_commit": "m" * 40, "outcome": "agent_merge_out_of_lane"},
                    {"review_id": "another", "repo": "o/r", "head": head, "merge_commit": "m" * 40, "outcome": "agent_merge_autonomous"},
                    {"review_id": "rev-1", "repo": "o/other", "head": head, "merge_commit": "m" * 40, "outcome": "agent_merge_autonomous"}):
            f.write_text(json.dumps(rec)); before = f.read_bytes()
            st = gr.load("g1"); st["delivery"]["changes"]["implementation"]["release_record"] = None; gr.save(st)
            put, calls = self.writer()
            out = gr.resume("g1", self.github(head, merged=True), "o/r", put=put)
            self.assertFalse((gr.load("g1")["delivery"]["changes"]["implementation"].get("release_record") or {}).get("verified"))
            self.assertNotEqual(out["delivery_status"], "complete"); self.assertTrue(out["stopped_by"])
            self.assertEqual(f.read_bytes(), before, "the record is kept as it is")
        f.write_text(json.dumps({"review_id": "rev-1", "repo": "o/r", "head": head, "merge_commit": "m" * 40, "outcome": "agent_merge_autonomous"}))
        st = gr.load("g1"); st["delivery"]["changes"]["implementation"]["release_record"] = None; gr.save(st)
        self.assertEqual(gr.resume("g1", self.github(head, merged=True), "o/r", put=self.writer()[0])["delivery_status"], "complete")



class RepairsRound3(ResumeExecutes):
    """Review 20261027-144404-675bb13-9l70pwgt F1 (the goal change) and F3 (checkout binding),
    goal gstack-delivery-completion-3 repairs 6 and 8. Written before the fix."""

    def goal_change(self):
        tested = self.delivery_state()
        self.git("switch", "-q", "goal/g1")    # what the finalize merge leaves on the tested head
        final = self.commit("run record", {"goal-runs/g1/RESULT.md": "record\n", "goal-runs/g1/holdout.py": HOLDOUT_SRC})
        self.git("switch", "-q", "main")
        st = gr.load("g1")
        st.update(finalize_pr=8, final_pr=42, finalized_head=final, results=[{"head": tested, "results": {}}])
        st["delivery"]["changes"]["implementation"].update(final=True, head=final)
        gr.save(st)
        reviews = Path(os.environ["GSTACK_PEER_REVIEW_DIR"])           # a whole-goal review: every item, from main
        pk = json.loads((reviews / "rev-1" / "packet.json").read_text()); pk["items"] = ["g1/1", "g1/2", "g1/3"]
        (reviews / "rev-1" / "packet.json").write_text(json.dumps(pk))
        return tested, final

    def test_h2_an_item_only_review_at_the_tested_head_is_not_the_whole_goal_review(self):   # review 20261027-161517 F2
        tested, final = self.goal_change()
        reviews = Path(os.environ["GSTACK_PEER_REVIEW_DIR"])
        pk = json.loads((reviews / "rev-1" / "packet.json").read_text()); pk["items"] = ["g1/1"]
        (reviews / "rev-1" / "packet.json").write_text(json.dumps(pk))
        out = gr.resume("g1", self.github(final), "o/r")
        self.assertIn("pending", out["next"]); self.assertIn("GO-011.2", out["next"]["pending"])
        st = gr.load("g1"); st["final_pr"] = 99; gr.save(st)            # not the recorded goal pull request
        pk["items"] = ["g1/1", "g1/2", "g1/3"]; (reviews / "rev-1" / "packet.json").write_text(json.dumps(pk))
        self.assertIn("pending", gr.resume("g1", self.github(final), "o/r")["next"])

    def test_g6_the_goal_change_is_planned_at_its_finalized_head_on_a_review_of_the_tested_head(self):
        tested, final = self.goal_change()
        out = gr.resume("g1", self.github(final), "o/r")
        self.assertEqual(out["next"], {"action": "merge", "change": "implementation", "head": final, "pr": 42})
        st = gr.load("g1"); st["finalized_head"] = "9" * 40; gr.save(st)     # not the head finalize recorded
        self.assertIn("pending", gr.resume("g1", self.github(final), "o/r")["next"])
        st = gr.load("g1"); st["finalized_head"] = final; gr.save(st)
        reviews = Path(os.environ["GSTACK_PEER_REVIEW_DIR"])               # a review of some other head
        (reviews / "rev-1" / "state.json").write_text(json.dumps({"outcome": "no_blocking_findings", "heads": [["o" * 40]]}))
        self.assertIn("pending", gr.resume("g1", self.github(final), "o/r")["next"])

    def test_g8_a_checkout_is_observed_against_every_merge_of_its_own_repository(self):
        self.delivery_state()
        st = gr.load("g1"); dl = st["delivery"]; ch = dl["changes"]["implementation"]
        ch["merge"] = {"verified": True, "sha": "a" * 40}
        dl["changes"]["other"] = dict(ch, repo="o/other", pr=50, merge={"verified": True, "sha": "b" * 40})
        dl["changes"]["later"] = dict(ch, pr=51, merge={"verified": True, "sha": "c" * 40})
        dl["required_checkouts"] = [{"name": "mac", "path": "/m", "repo": "o/r", "branch": "main"}]
        import goal_delivery
        seen, orig = [], goal_delivery.observe_checkout
        goal_delivery.observe_checkout = lambda spec, merges: seen.append(sorted([merges] if isinstance(merges, str) else merges)) or {"status": "sync_pending", "reason": "x"}
        self.addCleanup(setattr, goal_delivery, "observe_checkout", orig)
        gr._observe_checkouts(dl, {"checkouts": {}})
        self.assertEqual(seen, [["a" * 40, "c" * 40]], "o/r's merges, all of them; never o/other's")


class FinalizedRelease(unittest.TestCase):
    """Review 20261027-144404-675bb13-9l70pwgt F1 through record-release: the goal pull request merges
    its finalized head, one commit past the whole-goal review's head. Written before the fix."""
    import test_governed_review as _tgr
    setUp, git, call, open, response, round, install_github_response = (
        _tgr.GovernedReview.setUp, _tgr.GovernedReview.git, _tgr.GovernedReview.call, _tgr.GovernedReview.open,
        _tgr.GovernedReview.response, _tgr.GovernedReview.round, _tgr.GovernedReview.install_github_response)
    BOT = _tgr.GovernedReview.BOT

    def seed_plans(self, items):
        """SR-001: each goal's plan carries a matching spec review, outside the reviewed commits."""
        for g in {i.split("/")[0] for i in items}:
            plan = self.repo / "goals" / g / "PLAN.md"; plan.parent.mkdir(parents=True, exist_ok=True)
            plan.write_text("1. fixture item\n"); sr.seed_clean(plan)
        (self.repo / ".git" / "info" / "exclude").write_text("goals/\n")

    def finalized(self, items=("g1/1",)):
        self.packet["items"] = list(items)                               # a whole-goal review names every item
        self.seed_plans(items)
        self.packet["model_selection"] = {"status": "checked", "mode": "shadow"}
        self.open(); self.response(); self.round()
        self.call("release", self.rid)            # writes the handoff; the exit code says who merges (XE-087)
        self.assertTrue((self.root / "reviews" / self.rid / "release.json").is_file(), "the release handoff was written")
        for rel, text in (("goal-runs/g1/RESULT.md", "record\n"), ("goal-runs/g1/holdout.py", "x = 1\n")):
            p = self.repo / rel; p.parent.mkdir(parents=True, exist_ok=True); p.write_text(text)
        self.git("add", "goal-runs"); self.git("commit", "-qm", "run record")
        final = self.git("rev-parse", "HEAD")
        runs = self.root / "runs" / "g1"; runs.mkdir(parents=True)
        (runs / "state.json").write_text(json.dumps({"finalized_head": final, "final_pr": 1, "items": [{"n": 1}],
                                                     "results": [{"head": self.head}]}))
        self.env["GSTACK_GOAL_RUN_DIR"] = str(self.root / "runs")
        self.env["GITHUB_COMMENTS"] = "[]"
        return final

    def record(self, final, ref="goal/g1"):
        self.install_github_response(merged_by=self.BOT, number=1, head={"sha": final, "ref": ref},
                                     base={"ref": "main", "sha": self.base, "repo": {"full_name": "example/project"}})
        return self.call("record-release", self.rid, "--repo", str(self.repo), "--pr", "1")

    def test_g6_record_release_records_the_goal_merge_at_its_finalized_head(self):
        final = self.finalized()
        r = self.record(final)
        self.assertEqual(r.returncode, 0, r.stderr)
        rec = json.loads(r.stdout)
        self.assertEqual((rec["head"], rec["reviewed_head"], rec["outcome"]), (final, self.head, "agent_merge_autonomous"))
        self.assertIn("GO-011.2", json.dumps(rec["finalized"]))

    def test_g6_anything_but_the_recorded_finalized_head_of_this_goal_is_refused(self):
        for case in ("other head", "other branch", "no run record", "review not pinned", "item-only review", "not the goal PR"):
            with self.subTest(case):
                self.setUp()
                final = self.finalized(items=("other/1",) if case == "item-only review" else ("g1/1",))
                st = self.root / "runs" / "g1" / "state.json"
                if case == "other head":
                    st.write_text(json.dumps({"finalized_head": "9" * 40, "final_pr": 1, "items": [{"n": 1}], "results": [{"head": self.head}]}))
                if case == "review not pinned":
                    st.write_text(json.dumps({"finalized_head": final, "final_pr": 1, "items": [{"n": 1}], "results": [{"head": "8" * 40}]}))
                if case == "no run record":
                    self.env.pop("GSTACK_GOAL_RUN_DIR")
                if case == "not the goal PR":
                    st.write_text(json.dumps({"finalized_head": final, "final_pr": 2, "items": [{"n": 1}], "results": [{"head": self.head}]}))
                r = self.record(final, ref="feature/x" if case == "other branch" else "goal/g1")
                self.assertNotEqual(r.returncode, 0, case)
                self.assertFalse(list((self.root / "reviews" / self.rid).glob("release-*-1.json")), f"{case}: no record written")

    def test_a_goal_pr_merged_at_the_reviewed_head_still_needs_the_whole_goal_relationship(self):
        """GO-012.3, review 20261027-232648 F1: equality of merged and reviewed heads is not the relationship.
        An item-only review at exactly the head a goal pull request merged is refused, and so is a goal
        pull request with no run record, even though the exact-head rule alone would record both."""
        self.packet["items"] = ["other/1"]
        self.seed_plans(self.packet["items"])
        self.packet["model_selection"] = {"status": "checked", "mode": "shadow"}
        self.open(); self.response(); self.round(); self.call("release", self.rid)
        runs = self.root / "runs" / "g1"; runs.mkdir(parents=True)
        (runs / "state.json").write_text(json.dumps({"finalized_head": self.head, "final_pr": 1, "items": [{"n": 1}],
                                                     "results": [{"head": self.head}]}))
        self.env["GSTACK_GOAL_RUN_DIR"] = str(self.root / "runs"); self.env["GITHUB_COMMENTS"] = "[]"
        r = self.record(self.head)                                   # merged head == reviewed head, item-only review
        self.assertNotEqual(r.returncode, 0); self.assertIn("release relationship", r.stderr + r.stdout)
        self.assertFalse(list((self.root / "reviews" / self.rid).glob("release-*-1.json")))
        self.env.pop("GSTACK_GOAL_RUN_DIR")                          # a goal pull request with no run record
        r = self.record(self.head)
        self.assertNotEqual(r.returncode, 0)
        r = self.record(self.head, ref="feature/x")                  # the same review records an ordinary pull request
        self.assertEqual(r.returncode, 0, r.stderr)


class EndToEndDemonstration(RunnerFixture):
    """Goal gstack-delivery-completion-3: the local end-to-end demonstration, run before review dispatch.
    Temporary repositories and a FAKE GitHub (a dict, served in-process to the runner and over a local
    HTTP server to peer_review.py, labelled as such) drive the REAL goal_run, goal_delivery, goal_guard
    and peer_review code through: finalize -> whole-goal review binding -> the GO-011.2 merge decision
    -> record-release -> the marketplace top-level-version companion -> required-checkout
    synchronization -> the completion decision. It demonstrates the path; it observes no real merge."""

    REVIEWER = ("import os, sys, pathlib\n"
                "[f.read_bytes() for f in pathlib.Path.cwd().rglob('*') if f.is_file()]\n"   # it reads the surface it was sent
                "p = pathlib.Path(sys.argv[sys.argv.index('--output-last-message') + 1]); p.write_text(os.environ['REVIEW_RESPONSE'])\n"
                "print('model: gpt-6-astra', file=sys.stderr)\n")

    def log(self, *parts):
        print("DEMO", *parts, flush=True)

    def fake_github(self):
        """FAKE GitHub: one dict of paths, read by the runner in-process and by peer_review over HTTP."""
        import http.server, threading
        gh = self.gh = {}
        def get(path):                                  # any repos/<owner>/<name>/ prefix: the fake has one repository
            p = path.split("?", 1)[0]
            return gh.get(p.split("/", 3)[3] if p.startswith("repos/") and p.count("/") >= 3 else p)
        class H(http.server.BaseHTTPRequestHandler):
            def do_GET(h):
                body = get(h.path.lstrip("/"))
                h.send_response(200 if body is not None else 404); h.end_headers()
                h.wfile.write(json.dumps(body).encode() if body is not None else b"{}")
            def log_message(h, *a):
                pass
        srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), H)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        self.addCleanup(srv.shutdown)
        return get, f"http://127.0.0.1:{srv.server_port}"

    def review(self, base, head, items, criterion, lanes=None):
        """A real peer_review open, round and release, the reviewer a fake CLI returning a clean verdict."""
        packet = {"outcome": criterion, "acceptance_criteria": [criterion], "items": items,
                  "repos": [{"path": str(self.repo), "base": base, "head": head}], "changed_behavior": criterion,
                  "exclusions": [], "tests": {"commands": ["demo"], "results": "demo", "environment": "fixture"},
                  "release_owner": "dorianatmoxywolf", "model_selection": {"status": "checked", "mode": "shadow"},
                  "coverage": {"status": "checked", "criteria": [{"item": i, "criterion_no": 1, "declared": criterion, "probability": 0.95} for i in items]},
                  "data_use": {"owner": "dorianatmoxywolf", "classification": "test", "allow_repository": True,
                               "allow_history": True, "allowed_tools": ["claude", "codex"], "no_fallback": "fixture"}}
        if lanes is not None:
            packet["review_lanes"] = lanes                   # XE-049.13: the whole-goal packet carries it; an item packet doesn't
        f = Path(self.tmp.name, f"packet-{head[:7]}.json"); f.write_text(json.dumps(packet))
        script = Path(__file__).with_name("peer_review.py")
        run = lambda *a: subprocess.run([sys.executable, str(script), *a], env=self.env, capture_output=True, text=True)
        r = run("open", "--builder", "claude", "--packet", str(f)); self.assertEqual(r.returncode, 0, r.stderr)
        rid = json.loads(r.stdout)["review_id"]
        self.env["REVIEW_RESPONSE"] = json.dumps({"verdict": "no_blocking_findings", "findings": [], "regressions_from_fixes": [],
                                                  "acceptance": [{"criterion": criterion, "met": True, "evidence": "goalmod.py:1"}],
                                                  "blocker_resolutions": [], "notes": ""})
        r = run("round", rid); self.assertEqual(json.loads(r.stdout).get("outcome"), "no_blocking_findings", r.stdout[-800:] + r.stderr[-800:])
        was = self.git("rev-parse", "--abbrev-ref", "HEAD")
        self.git("checkout", "-q", "--detach", head)      # release reads the working copy at the reviewed head
        r = run("release", rid, "--target", "main")    # writes the handoff; the exit code says who merges (XE-087)
        self.git("checkout", "-q", was)
        self.assertTrue(Path(self.env["GSTACK_PEER_REVIEW_DIR"], rid, "release.json").is_file(), r.stdout[-600:] + r.stderr[-600:])
        return rid

    def test_finalize_review_merge_release_sync_and_complete(self):
        get, api = self.fake_github()
        self.env = dict(os.environ, GSTACK_PEER_REVIEW_DIR=str(Path(self.tmp.name, "reviews")), GITHUB_TOKEN="ghs_fixture",
                        GSTACK_GITHUB_API=api, PYTHONDONTWRITEBYTECODE="1")
        self.env.pop("GSTACK_GOAL_LEDGER", None)
        binary = Path(self.tmp.name, "bin"); binary.mkdir(); codex = binary / "codex"
        codex.write_text("#!" + sys.executable + "\n" + self.REVIEWER); codex.chmod(0o755)
        self.env["PATH"] = str(binary) + os.pathsep + os.environ["PATH"]
        os.environ["GSTACK_PEER_REVIEW_DIR"] = self.env["GSTACK_PEER_REVIEW_DIR"]; self.addCleanup(os.environ.pop, "GSTACK_PEER_REVIEW_DIR", None)
        # GO-012.1: the brief declares the companion and the required checkout; start writes the record from them
        mac = Path(self.tmp.name, "mac")
        self.commit("goal declares its delivery", {"goals/g1/GOAL.md": BRIEF + f"\n## Release companion\nmarketplace\n\n## Required checkouts\n- mac {mac} {socket.gethostname()} main\n",
                                                   ".claude-plugin/marketplace.json": json.dumps({"version": "1.0.0", "plugins": []}, indent=2) + "\n"})
        self.tree = self.git("rev-parse", "main:goals/g1")
        self.start(repo_name="o/r"); bare = self.origin()
        dl = gr.load("g1")["delivery"]
        self.assertEqual((sorted(dl["changes"]), dl["release_companion"], dl["approval"]["review_id"], dl["max_review_rounds"]),
                         (["final"], None, 4242, 2))          # XE-049.5: the marketplace bump rides the goal branch
        self.assertTrue(gr.load("g1")["top_level_bump"])
        self.assertEqual(dl["required_checkouts"], [{"name": "mac", "path": str(mac), "host": socket.gethostname(), "branch": "main", "repo": "o/r"}])
        self.log("start", "delivery record written by start:", sorted(dl["changes"]), "companion", dl["release_companion"])
        link = Path(self.tmp.name, "origin-link.git"); link.symlink_to(bare)          # the Mac's spelling of the remote
        subprocess.run(["git", "clone", "-q", "-b", "main", str(link), str(mac)], check=True)   # -b: the bare's HEAD may name another default branch
        base = self.git("rev-parse", "main")
        gr.merged(self.repo, "g1", self.item("done = True\nsafe = True\n"), 1); self.rest_built()
        self.git("push", "-q", "origin", "goal/g1"); tested = self.git("rev-parse", "goal/g1")

        # 1. finalize: the run record, the holdout and the top-level version bump, one commit straight onto goal/g1 (XE-049.5)
        holds = Path(self.tmp.name, "holdouts"); holds.mkdir(); (holds / "g1.py").write_text(HOLDOUT_SRC)
        os.environ["GSTACK_GOAL_HOLDOUTS"] = str(holds); self.addCleanup(os.environ.pop, "GSTACK_GOAL_HOLDOUTS", None)
        posts = []
        post = lambda path, data: posts.append((path, data)) or {"number": 12}
        final = gr.finalize(self.repo, "g1", post, environments=self.envs, base="main")["finalized_head"]
        self.assertEqual(posts, [])
        self.git("fetch", "-q", "origin"); self.assertEqual(self.git("rev-parse", "origin/goal/g1"), final)
        self.assertEqual(json.loads(self.git("show", f"{final}:.claude-plugin/marketplace.json"))["version"], "1.1.0")
        compare = {"files": [{"filename": "goal-runs/g1/RESULT.md"}, {"filename": "goal-runs/g1/holdout.py"},
                             {"filename": ".claude-plugin/marketplace.json"}]}
        self.assertEqual(gr.propose("g1", lambda p: get(p) if "/pulls/" in p else compare, post,
                                    repo=self.repo, environments=self.envs, base="main"), {"final_pr": 12, "review_lanes": 1})
        self.log("finalize", f"tested {tested[:12]}", f"finalized {final[:12]}", "goal PR #12 proposed")

        # 2. the whole-goal review, pinned to the tested head (no holdout on its surface)
        rid = self.review(base, tested, ["g1/1", "g1/2", "g1/3"], "the goal is done", lanes=gr.load("g1")["review_lanes"])
        st = gr.load("g1")
        self.assertTrue(gr.final_review_pinned(self.repo, "g1", st, gr._review_record(rid)[0]))
        self.log("review", rid, "clean at", tested[:12], "pinned without its holdout")

        # the delivery: the goal change (final), the companion, the required checkout
        bound = f"pr=12;base_ref=main;base={base}"
        self.gh["pulls/7/reviews/4242"] = {"id": 4242, "state": "APPROVED", "commit_id": "h" * 40, "user": {"login": "dorianatmoxywolf"}}
        self.gh["environments"] = {"environments": [{"name": "goal-holdout"}]}
        self.gh["deployments"] = []
        self.gh["issues/12/comments"] = self.gh["issues/13/comments"] = []
        self.gh["pulls/12"] = {"number": 12, "merged": False, "head": {"sha": final, "ref": "goal/g1"},
                                         "base": {"ref": "main", "sha": base, "repo": {"full_name": "o/r"}},
                                         "mergeable_state": "clean", "html_url": "https://github.com/o/r/pull/12"}
        self.gh[f"commits/{final}/check-runs"] = {"check_runs": [
            {"id": i, "name": n, "status": "completed", "conclusion": "success", "external_id": bound}
            for i, n in enumerate(("tests", "goal-envelope", "goal-tests", "goal-holdout"), 1)]}
        # GO-012.2: propose bound the finalized head and the goal pull request; may-merge-main binds the review
        st = gr.load("g1"); final_ch = st["delivery"]["changes"]["final"]
        self.assertEqual((final_ch["head"], final_ch["pr"], final_ch["base"], final_ch["review_id"]), (final, 12, base, None))
        checks = gguard.latest_checks(self.gh[f"commits/{final}/check-runs"]["check_runs"])
        prd = {"number": 12, "head": final, "base_ref": "main", "base": base}
        allowed = gr.act(self.repo, "g1", "merge", "main", lambda: ["goal-holdout"], base="main", head=final,
                         review=gr._review_record(rid)[0], checks=checks, pr=prd)
        self.assertEqual(allowed["by"], "GO-011.2")
        self.assertEqual(gr.load("g1")["delivery"]["changes"]["final"]["review_id"], rid)
        self.log("may merge main", "allowed under GO-011.2; review", rid, "bound to final")

        def put(path, data):                            # FAKE GitHub's merge: a real merge into the local origin
            n = path.rsplit("/", 2)[-2]; self.assertIn(n, ("12", "13"), path)
            self.assertEqual(data["sha"], self.gh[f"pulls/{n}"]["head"]["sha"])
            self.git("merge", "-q", "--no-ff", "-m", f"Merge pull request #{n}", data["sha"]); self.git("push", "-q", f"file://{bare}", "main")
            self.gh[f"pulls/{n}"].update(merged=True, merge_commit_sha=self.git("rev-parse", "main"),
                                         merged_by={"login": "moxywolf-agent[bot]", "type": "Bot"},
                                         merged_at=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()))
            return {"merged": True}
        # peer_review reads the repository's origin as github.com/o/r; the Mac's spelling (the symlink) is untouched
        for k, v in {"GIT_CONFIG_COUNT": "1", "GIT_CONFIG_KEY_0": "url.https://github.com/o/r.git.insteadOf",
                     "GIT_CONFIG_VALUE_0": str(bare)}.items():
            os.environ[k] = v; self.addCleanup(os.environ.pop, k, None)
        os.environ.update(GITHUB_TOKEN="ghs_fixture", GSTACK_GITHUB_API=api)
        self.addCleanup(os.environ.pop, "GITHUB_TOKEN", None); self.addCleanup(os.environ.pop, "GSTACK_GITHUB_API", None)

        # 3-4. the GO-011.2 merge decision, the merge, record-release and the checkout sync; no companion follows (XE-049.5)
        before = subprocess.run(["git", "-C", str(mac), "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
        out = gr.resume("g1", get, "o/r", put=put)
        goal = gr.load("g1")["delivery"]["changes"]["final"]
        self.log("resume", [s["action"] for s in out["executed"]], "->", out["next"], out["delivery_status"])
        self.assertEqual([s["action"] for s in out["executed"]][:3], ["merge", "record_release", "sync_checkout"])
        self.assertTrue(goal["merge"]["verified"]); self.assertTrue(goal["release_record"]["verified"])
        rec = json.loads(Path(goal["release_record"]["path"]).read_text())
        self.assertEqual((rec["head"], rec["reviewed_head"], rec["outcome"]), (final, tested, "agent_merge_autonomous"))
        self.assertIn("GO-011.2", rec["finalized"]["relation"])
        goal_merge = goal["merge"]["sha"]
        st = gr.load("g1"); sync = st["delivery"]["required_checkouts"][0]["sync"]
        self.assertEqual(sync["status"], "synced", sync.get("reason")); self.assertEqual(sync["contains"], [goal_merge])
        now = subprocess.run(["git", "-C", str(mac), "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
        self.assertEqual(now, goal_merge); self.assertNotEqual(before, now)
        self.assertEqual(json.loads(self.git("show", f"{goal_merge}:.claude-plugin/marketplace.json"))["version"], "1.1.0")
        self.assertEqual(out["delivery_status"], "complete"); self.assertEqual(st["outcome"], "complete")
        self.log("completion", st["outcome"], st["reason"])


class RunCap(RunnerFixture):
    """GO-031: at most RUN_CAP goal runs in progress, and a new goal version closes its earlier
    versions' open run pull requests."""

    def put_run(self, goal_id, outcome=None, text=None):
        d = Path(os.environ["GSTACK_GOAL_RUN_DIR"], goal_id)
        d.mkdir(parents=True, exist_ok=True)
        (d / "state.json").write_text(text if text is not None else json.dumps({"goal": goal_id, "outcome": outcome}))
        return d / "state.json"

    def cli(self, *argv):
        import contextlib, io
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            rc = gr.main(list(argv), self.repo)
        return rc, out.getvalue()

    def test_runs_below_the_cap_exits_0(self):
        self.put_run("b"); self.put_run("a")
        rc, out = self.cli("runs")
        self.assertEqual((rc, json.loads(out)), (0, {"in_progress": ["a", "b"], "cap": 3}))

    def test_runs_at_and_above_the_cap_exits_3(self):
        for g in ("a", "b", "c"):
            self.put_run(g)
        self.assertEqual(self.cli("runs")[0], 3)
        self.put_run("d")
        rc, out = self.cli("runs")
        self.assertEqual((rc, json.loads(out)["in_progress"]), (3, ["a", "b", "c", "d"]))

    def test_an_ended_run_is_not_counted_and_a_folder_without_state_is_skipped(self):
        self.put_run("a"); self.put_run("b"); self.put_run("done", outcome="complete")
        Path(os.environ["GSTACK_GOAL_RUN_DIR"], "empty").mkdir()
        Path(os.environ["GSTACK_GOAL_RUN_DIR"], "note.txt").write_text("x")
        rc, out = self.cli("runs")
        self.assertEqual((rc, json.loads(out)["in_progress"]), (0, ["a", "b"]))

    def test_an_unreadable_state_refuses_with_its_path(self):
        p = self.put_run("bad", text="{not json")
        rc, out = self.cli("runs")
        self.assertEqual((rc, out.strip()), (1, f"REFUSED: cannot read {p}"))
        self.put_run("bad", text=json.dumps({"goal": "bad"}))
        self.assertEqual(self.cli("runs")[0], 1)

    def test_start_at_the_cap_refuses_before_anything_is_written(self):
        for g in ("x", "y", "z"):
            self.put_run(g)
        with self.assertRaisesRegex(gr.Refused, r"^3 goal runs are in progress: x, y, z$"):
            self.start()
        self.assertEqual(self.branches, [])
        self.assertFalse(Path(os.environ["GSTACK_GOAL_RUN_DIR"], "g1").exists())

    def test_the_version_rule(self):
        prs = [{"number": n, "state": "open", "head": f"goal/{h}", "base": "main"}
               for n, h in ((5, "demo"), (3, "demo-2"), (9, "demo-tools"), (4, "demo-3"))]
        self.assertEqual(gr.superseded("demo-4", prs), [3, 4, 5])
        self.assertEqual(gr.superseded("demo-2", prs), [5])
        self.assertEqual(gr.superseded("demo", prs), [])
        self.assertEqual(gr.superseded("demo-tools", prs), [])
        self.assertEqual(gr.superseded("demo-02", prs), [])
        closed = [dict(p, state="closed") for p in prs] + [dict(prs[0], base="dev")]
        self.assertEqual(gr.superseded("demo-4", closed), [])

    def test_superseded_cli_reads_a_file(self):
        f = Path(self.tmp.name, "prs.json")
        f.write_text(json.dumps([{"number": 7, "state": "open", "head": "goal/demo", "base": "main"}]))
        rc, out = self.cli("superseded", "demo-2", "--prs", str(f))
        self.assertEqual((rc, json.loads(out)), (0, [7]))
        rc, out = self.cli("superseded", "demo-2", "--prs", str(f) + ".missing")
        self.assertEqual((rc, out.strip()), (1, f"REFUSED: cannot read {f}.missing"))

    def test_start_closes_earlier_versions_and_a_refused_start_closes_nothing(self):
        prs = [{"number": 2, "state": "open", "head": "goal/g", "base": "main"},
               {"number": 8, "state": "open", "head": "goal/other", "base": "main"}]
        closed = []
        self.git("mv", "goals/g1", "goals/g-2"); self.git("commit", "-q", "-m", "rename")
        self.tree = self.git("rev-parse", "main:goals/g-2")
        with self.assertRaisesRegex(gr.Refused, "verify refused"):
            gr.start(self.repo, "g-2", 7, "claude/c", self.verify(errors=["no"]), {"contents": "write"}, self.create,
                     base="main", repo_name="o/r", environments=lambda: ["goal-holdout"],
                     list_prs=lambda: prs, close_pr=lambda n, body: closed.append((n, body)))
        self.assertEqual(closed, [])
        gr.start(self.repo, "g-2", 7, "claude/c", self.verify(), {"contents": "write"}, self.create,
                 base="main", repo_name="o/r", environments=lambda: ["goal-holdout"],
                 list_prs=lambda: prs, close_pr=lambda n, body: closed.append((n, body)))
        self.assertEqual(closed, [(2, "Superseded by goal g-2.")])

    def test_a_failed_close_refuses_the_start_and_names_the_pull_request(self):
        prs = [{"number": 2, "state": "open", "head": "goal/g", "base": "main"}]
        self.git("mv", "goals/g1", "goals/g-2"); self.git("commit", "-q", "-m", "rename")
        self.tree = self.git("rev-parse", "main:goals/g-2")

        def boom(n, body):
            raise OSError("HTTP 403")
        with self.assertRaisesRegex(gr.Refused, r"could not close superseded pull request #2: HTTP 403"):
            gr.start(self.repo, "g-2", 7, "claude/c", self.verify(), {"contents": "write"}, self.create,
                     base="main", repo_name="o/r", environments=lambda: ["goal-holdout"],
                     list_prs=lambda: prs, close_pr=boom)
        self.assertFalse(Path(os.environ["GSTACK_GOAL_RUN_DIR"], "g-2", "state.json").exists())


class SpendByItem(unittest.TestCase):
    """GO-033: a run's spend split by item, from the ledger goal_spend.py writes."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.saved = os.environ.get("GSTACK_GOAL_RUN_DIR")
        os.environ["GSTACK_GOAL_RUN_DIR"] = self.tmp.name
        self.d = Path(self.tmp.name, "s")
        self.d.mkdir()

    def tearDown(self):
        os.environ.pop("GSTACK_GOAL_RUN_DIR", None) if self.saved is None else os.environ.__setitem__("GSTACK_GOAL_RUN_DIR", self.saved)
        self.tmp.cleanup()

    def seed(self, results, costs, raw=None):
        (self.d / "state.json").write_text(json.dumps({"goal": "s", "outcome": None, "results": results}))
        (self.d / "spend.jsonl").write_text(raw if raw is not None else "".join(
            json.dumps({"provider": "aigateway", "cost": c, "transport": "api"}) + "\n" for c in costs))

    def test_two_items_a_null_cost_and_lines_after_the_last_item(self):
        self.seed([{"item": 1, "spend_lines": 2}, {"item": 2, "spend_lines": 4}], ["0.10", "0.20", None, "1.00", "0.05"])
        self.assertEqual(gr.spend_by_item("s"), {"items": {"1": {"cost": "0.30", "calls": 2}, "2": {"cost": "1.00", "calls": 2}},
                                                 "after_last_item": {"cost": "0.05", "calls": 1}, "unattributed_items": []})

    def test_an_old_result_without_spend_lines_goes_to_the_next_item(self):
        self.seed([{"item": 1}, {"item": 2, "spend_lines": 3}], ["0.10", "0.20", "0.30"])
        self.assertEqual(gr.spend_by_item("s"), {"items": {"2": {"cost": "0.60", "calls": 3}},
                                                 "after_last_item": {"cost": "0", "calls": 0}, "unattributed_items": [1]})

    def test_blank_lines_are_skipped_and_an_empty_ledger_is_zero(self):
        self.seed([{"item": 1, "spend_lines": 1}], [], raw='\n{"cost": "0.10"}\n\n')
        self.assertEqual(gr.spend_by_item("s")["items"], {"1": {"cost": "0.10", "calls": 1}})
        self.seed([], [], raw="")
        self.assertEqual(gr.spend_by_item("s")["after_last_item"], {"cost": "0", "calls": 0})

    def test_a_bad_line_or_a_falling_count_refuses(self):
        self.seed([], [], raw='{"cost": "0.10"}\n{"cost": 0.2}\n')
        with self.assertRaisesRegex(gr.Refused, r"^spend.jsonl line 2: "):
            gr.spend_by_item("s")
        self.seed([], [], raw='{"provider": "x"}\n')
        with self.assertRaisesRegex(gr.Refused, r"^spend.jsonl line 1: "):
            gr.spend_by_item("s")
        self.seed([{"item": 1, "spend_lines": 2}, {"item": 2, "spend_lines": 1}], ["0.1", "0.2"])
        with self.assertRaisesRegex(gr.Refused, "goes down"):
            gr.spend_by_item("s")
        (self.d / "spend.jsonl").unlink()
        with self.assertRaisesRegex(gr.Refused, "no spend ledger"):
            gr.spend_by_item("s")

    def test_the_cli_prints_it_and_writes_nothing(self):
        import contextlib, io
        self.seed([{"item": 1, "spend_lines": 1}], ["0.10"])
        before = (self.d / "state.json").read_text()
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            rc = gr.main(["spend", "s"])
        self.assertEqual((rc, json.loads(out.getvalue())["items"]), (0, {"1": {"cost": "0.10", "calls": 1}}))
        self.assertEqual((self.d / "state.json").read_text(), before)


class RunCapReviewFixes(RunnerFixture):
    """Review 20261216-094127-c6bd0e4-vh8ch04e F3, F4/F7: start validates its own state like any other,
    and the CLI's cap refusal comes before the token and permission checks."""
    put_run, cli = RunCap.put_run, RunCap.cli

    def test_start_refuses_its_own_malformed_state(self):
        for text in ("[]", "{}"):
            p = self.put_run("g1", text=text)
            with self.assertRaisesRegex(gr.Refused, f"^cannot read {re.escape(str(p))}$"):
                self.start()

    def test_cli_start_at_the_cap_refuses_before_the_token_check(self):
        for g in ("x", "y", "z"):
            self.put_run(g)
        saved = {k: os.environ.pop(k, None) for k in ("GITHUB_TOKEN", "GSTACK_GOAL_RUN_TOKEN")}
        try:
            rc, out = self.cli("start", "g1", "--pr", "7", "--builder", "claude/x")
        finally:
            for k, v in saved.items():
                os.environ.pop(k, None) if v is None else os.environ.__setitem__(k, v)
        self.assertEqual((rc, out.strip()), (1, "REFUSED: 3 goal runs are in progress: x, y, z"))


class BuildReviewFixes(RunnerFixture):
    """Review 20261216-112038-6c0a5f0-k_9xnw01 F1 and F2."""
    put_run, cli = RunCap.put_run, RunCap.cli

    def test_a_refused_start_reads_and_writes_no_run_state(self):
        p = self.put_run("g1", text="[]")
        rc, out = self.cli("start", "g1", "--pr", "7", "--builder", "claude/x")
        self.assertEqual((rc, out.strip()), (1, f"REFUSED: cannot read {p}"))
        self.put_run("g1", text=json.dumps({"goal": "g1", "outcome": "stopped",
                                            "messages": [{"n": 1, "delivered": False, "kind": "digest", "trigger": None,
                                                          "waits": False, "text": "x"}]}))
        for g in ("x", "y", "z"):
            self.put_run(g)
        before = Path(os.environ["GSTACK_GOAL_RUN_DIR"], "g1", "state.json").read_text()
        rc, out = self.cli("start", "g1", "--pr", "7", "--builder", "claude/x")
        self.assertEqual((rc, out.strip()), (1, "REFUSED: 3 goal runs are in progress: x, y, z"))
        self.assertEqual(Path(os.environ["GSTACK_GOAL_RUN_DIR"], "g1", "state.json").read_text(), before)

    def test_a_merged_runs_record_ends_with_spend_by_item(self):
        self.start()
        st = gr.load("g1"); st["merge"] = "f" * 40; gr.save(st)
        rec = gr.record("g1")
        self.assertIn("## Rolling back", rec)
        self.assertTrue(rec.rstrip().split("\n## ")[-1].startswith("Spend by item"), rec[-300:])


    def test_the_record_still_writes_when_the_split_refuses(self):   # build review F4, criterion GO-033.5
        self.start()
        ledger = Path(os.environ["GSTACK_GOAL_RUN_DIR"], "g1", "spend.jsonl")
        for text in ('{"provider": "x"}\n', None):                 # a line with no cost, then no ledger at all
            if text is None:
                ledger.unlink()
            else:
                ledger.write_text(text)
            tail = gr.record("g1").rstrip().split("\n## ")[-1]
            self.assertTrue(tail.startswith("Spend by item"), tail)
            self.assertIn('"spend_by_item": null', tail)
            self.assertIn('"unavailable"', tail)



class BaseBranch(RunnerFixture):
    """GO-034.4: onboarded goal mode runs against main only."""
    def test_start_refuses_a_goal_with_another_base(self):
        self.commit("base named", {"goals/g1/GOAL.md": BRIEF + "\n## Base branch\nsite-v2\n"})
        self.tree = self.git("rev-parse", "main:goals/g1")
        with self.assertRaisesRegex(gr.Refused, "against main only"):
            self.start()
        self.assertEqual(self.branches, [])

if __name__ == "__main__":
    unittest.main()
