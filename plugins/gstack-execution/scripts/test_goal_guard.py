"""GO-005 criteria 4 to 6: the goal ledger, and what a goal run's pushes, pull requests and merges set off."""
import subprocess
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import goal_guard as gguard  # noqa: E402
import goal_run as gr  # noqa: E402
import test_goal_run as tgr  # noqa: E402  its runner fixture

DEPLOY = "jobs:\n  d:\n    runs-on: ubuntu-latest\n    environment: production\n    steps:\n      - run: ./deploy\n"
PR = {"number": 31, "head": "b" * 40, "base_ref": "goal/g1", "base": "c" * 40}
BOUND = f"pr=31;base_ref=goal/g1;base={'c' * 40}"
GREEN = {"tests": ("success", None), "goal-envelope": ("success", BOUND), "goal-tests": ("success", BOUND)}
CLEAN = {"outcome": "fixes_verified", "coverage_checked": True, "coverage_status": "covered", "heads": [["a" * 40], ["b" * 40]]}


class ClosedGoalLane(unittest.TestCase):
    """GA-011: a closed lane deferred from the goal's items holds at the goal pull request into main."""
    PR = {"number": 45, "head": "f" * 40, "base_ref": "main", "base": "e" * 40}
    REVIEW = {"release_owner": "dorianatmoxywolf",
              "release_lane": {"lane": "closed", "matched": [{"lane": "closed", "path": "supabase/migrations/0061.sql"}]}}

    def comment(self, covers=(45,), owner="dorianatmoxywolf", login="moxywolf-agent[bot]"):
        import peer_review
        return {"user": {"login": login}, "body": peer_review.merge_instruction_body("merge it", "2026-11-02T17:00:00Z", covers, owner)}

    def test_an_open_lane_needs_nothing_more(self):
        for lane in ("contained", "wide"):
            self.assertIsNone(gguard.closed_lane_instructed({"release_lane": {"lane": lane}}, self.PR, None))

    def test_a_closed_lane_without_an_instruction_is_refused_naming_what_closed_it(self):
        problem = gguard.closed_lane_instructed(self.REVIEW, self.PR, [])
        self.assertIn("supabase/migrations/0061.sql", problem)
        self.assertIn("merge-instruction on PR #45", problem)

    def test_unreadable_comments_are_a_refusal_not_a_pass(self):
        self.assertIn("couldn't be read", gguard.closed_lane_instructed(self.REVIEW, self.PR, None))

    def test_only_the_owners_instruction_for_this_pr_posted_by_the_agent_counts(self):
        for name, c in {"another PR": self.comment(covers=(46,)), "another owner": self.comment(owner="someone"),
                        "posted by a person": self.comment(login="dorianatmoxywolf")}.items():
            with self.subTest(name):
                self.assertIsNotNone(gguard.closed_lane_instructed(self.REVIEW, self.PR, [c]))
        self.assertIsNone(gguard.closed_lane_instructed(self.REVIEW, self.PR, [self.comment()]))

    def test_final_merge_allowed_carries_the_refusal(self):
        relation = {"finalized_head": self.PR["head"], "problems": []}
        with self.assertRaises(gguard.Refused) as e:
            gguard.final_merge_allowed(relation, dict(self.REVIEW, outcome="fixes_verified", coverage_checked=True,
                                                      coverage_status="covered"), {}, self.PR, [])
        self.assertIn("GA-011", str(e.exception))


class Triggers(tgr.RunnerFixture):
    def refused_start(self, workflow, envs=("goal-holdout",)):
        if workflow:
            self.commit("wf", {".github/workflows/deploy.yml": workflow})
        with self.assertRaises(gr.Refused) as e:
            self.start(environments=lambda: list(envs))
        self.assertEqual(self.branches, [])                       # nothing was pushed
        return str(e.exception)

    def named_in_stops(self):
        self.commit("brief", {"goals/g1/GOAL.md": tgr.BRIEF + "\n## Stop conditions\n- deploy.yml and production deploy "
                                                              "on the merge into main; that merge is Dorian's call\n"})
        self.tree = self.git("rev-parse", "main:goals/g1")

    def test_a_check_given_a_deploy_environment_isnt_a_check(self):
        self.assertIn("tests.yml runs on push with environment production",
                      self._tests_yml())

    def _tests_yml(self):
        self.commit("wf", {".github/workflows/tests.yml": "on: push\n" + DEPLOY})
        with self.assertRaises(gr.Refused) as e:
            self.start()
        return str(e.exception)

    def test_a_check_named_workflow_that_deploys_without_an_environment_isnt_a_check(self):
        self.commit("wf", {".github/workflows/tests.yml": "on: push\njobs:\n  t:\n    runs-on: ubuntu-latest\n"
                                                          "    steps:\n      - run: python3 run_all_tests.py\n      - run: ./deploy\n",
                           ".github/goal-checks.json": '{"checks": {"tests.yml": "' + "0" * 64 + '"}}'})
        with self.assertRaises(gr.Refused) as e:
            self.start()
        self.assertIn("tests.yml runs on push and its content isn't the check pinned in .github/goal-checks.json", str(e.exception))

    def test_a_check_pinned_in_the_repositorys_pin_file_is_a_check(self):
        import hashlib
        wf = "on: push\njobs:\n  t:\n    runs-on: ubuntu-latest\n    steps:\n      - run: npm test\n"
        self.commit("wf", {".github/workflows/tests.yml": wf,
                           ".github/goal-checks.json": '{"checks": {"tests.yml": "%s"}}' % hashlib.sha256(wf.encode()).hexdigest()})
        problems, _ = gguard.assess(self.repo, "main", tgr.BRIEF, ["goal-holdout"])
        self.assertEqual(problems, [])

    def test_an_unpinned_check_or_a_bad_pin_file_is_a_problem(self):
        wf = "on: push\njobs:\n  t:\n    runs-on: ubuntu-latest\n    steps:\n      - run: npm test\n"
        self.commit("wf", {".github/workflows/tests.yml": wf})
        problems, _ = gguard.assess(self.repo, "main", tgr.BRIEF, ["goal-holdout"])
        self.assertTrue(any("isn't one of the repository's checks" in p for p in problems), problems)
        for bad in ("not json", '{"checks": []}', '{"checks": {"goal-holdout.yml": "%s"}}' % ("a" * 64),
                    '{"checks": {"tests.yml": "ABC"}}', '{"checks": {"../x.yml": "%s"}}' % ("a" * 64),
                    '{"checks": {"ci.yml": "%s"}}' % ("a" * 64)):
            self.commit("pins", {".github/goal-checks.json": bad})
            problems, _ = gguard.assess(self.repo, "main", tgr.BRIEF, ["goal-holdout"])
            self.assertTrue(any(".github/goal-checks.json" in p for p in problems), (bad, problems))

    def test_start_reads_current_main_not_a_stale_copy(self):
        bare = Path(self.tmp.name, "remote.git")
        subprocess.run(["git", "clone", "-q", "--bare", str(self.repo), str(bare)], check=True)
        self.git("remote", "set-url", "origin", str(bare)); self.git("fetch", "-q", "origin")
        self.git("switch", "-q", "-c", "elsewhere")
        self.commit("deploy on main", {".github/workflows/deploy.yml": "on: push\n" + DEPLOY})
        stale = self.git("rev-parse", "origin/main")
        self.git("push", "-q", "origin", "elsewhere:main")
        self.git("update-ref", "refs/remotes/origin/main", stale)       # main moved; origin/main here didn't
        self.git("switch", "-q", "main"); self.git("branch", "-q", "-D", "elsewhere")
        with self.assertRaisesRegex(gr.Refused, "deploy.yml"):
            gr.start(self.repo, "g1", 7, "claude/claude-opus", self.verify(), {"contents": "write"}, self.create,
                     base="origin/main", environments=self.envs)
        self.assertEqual(self.branches, [])

    def test_a_deploy_on_a_push_to_any_branch_stops_the_start(self):
        msg = self.refused_start("on: push\n" + DEPLOY)
        self.assertIn(".github/workflows/deploy.yml runs on push with environment production", msg)

    def test_a_deploy_on_a_pull_request_stops_the_start(self):
        self.assertIn("runs on pull_request", self.refused_start("on:\n  pull_request:\n" + DEPLOY))
        self.assertIn("runs on pull_request_target", self.refused_start("on: [pull_request_target]\n" + DEPLOY))

    def test_a_deployment_environment_stops_the_start(self):
        self.assertIn("deployment environment production", self.refused_start(None, envs=("goal-holdout", "production")))

    def test_a_deploy_on_main_only_starts_when_the_brief_names_it(self):
        main_only = "on:\n  push:\n    branches:\n      - main\n" + DEPLOY
        self.assertIn("deploy.yml", self.refused_start(main_only))
        self.named_in_stops()
        self.start(environments=lambda: ["goal-holdout", "production"])
        self.assertEqual(self.branches[0][0], "goal/g1")

    def test_a_named_deploy_on_every_push_still_stops_the_start(self):
        self.named_in_stops()
        self.assertIn("deploy.yml", self.refused_start("on: push\n" + DEPLOY))

    def test_branches_outside_the_on_block_dont_make_a_deploy_main_only(self):
        self.named_in_stops()
        for wf in ("# branches: [main]\non: push\n" + DEPLOY,
                   "on:\n  push:\n  # branches: [main]\n" + DEPLOY,
                   "on: push\njobs:\n  d:\n    strategy:\n      matrix:\n        branches: [main]\n    environment: production\n",
                   "on:\n  push:\n    branches: [main, dev]\n" + DEPLOY,
                   "on:\n  push:\n    branches: ['**']\n" + DEPLOY):
            with self.subTest(wf=wf[:40]):
                self.assertIn("deploy.yml", self.refused_start(wf))

    def test_each_main_only_shape_starts_when_named(self):
        for on in ("on:\n  push:\n    branches: [main]  # deploys the merge\n",
                   "on:\n  push:\n    branches:\n      - 'main'\n"):
            with self.subTest(on=on):
                self.assertTrue(gguard.main_only(on + DEPLOY, {"push"}))

    def test_a_deploy_added_after_the_start_stops_the_next_push(self):
        self.start()
        self.assertEqual(gr.act(self.repo, "g1", "vcs.push", "build/GX-1-a", self.envs, base="main")["allowed"], "vcs.push")
        self.commit("wf", {".github/workflows/deploy.yml": "on: push\n" + DEPLOY})
        with self.assertRaises(gr.Refused):
            gr.act(self.repo, "g1", "vcs.push", "build/GX-1-a", self.envs, base="main")
        self.assertEqual(gr.load("g1")["outcome"], "stopped")
        self.assertIn("changed since the run started", gr.load("g1")["reason"])

    def test_a_pin_file_broken_after_the_start_stops_the_next_push(self):
        self.start()
        self.commit("pins", {".github/goal-checks.json": "not json"})
        with self.assertRaises(gr.Refused):
            gr.act(self.repo, "g1", "vcs.push", "build/GX-1-a", self.envs, base="main")
        self.assertEqual(gr.load("g1")["outcome"], "stopped")

    def test_a_new_deployment_environment_stops_the_next_pull_request(self):
        self.start()
        with self.assertRaises(gr.Refused):
            gr.act(self.repo, "g1", "pr.open", "goal/g1<-build/GX-1-a", lambda: ["goal-holdout", "staging"], base="main")
        self.assertEqual(gr.load("g1")["outcome"], "stopped")

    # --- XE-059: the guard reads a workflow's real `on:` triggers, not its words ---
    SCHEDULED = ("# push    a fresh runner, then pull_request and workflow_run are only words here\n"
                 "on:\n  schedule:\n    - cron: '*/20 * * * *'\n  workflow_dispatch: {}\n"
                 "jobs:\n  push:\n    runs-on: ubuntu-latest\n    steps:\n      - run: git push origin HEAD\n")
    UNREADABLE = "# push\non: ${{ x }}\njobs:\n  t:\n    runs-on: ubuntu-latest\n"

    def test_a_scheduled_workflow_that_mentions_push_is_not_set_off(self):
        self.commit("wf", {".github/workflows/watch.yml": self.SCHEDULED})
        problems, _ = gguard.assess(self.repo, "main", tgr.BRIEF, ["goal-holdout"])
        self.assertEqual(problems, [])
        self.start()                                              # and the start itself goes ahead
        self.assertEqual(self.branches[0][0], "goal/g1")

    def test_an_unreadable_on_block_is_a_problem_naming_it(self):
        self.commit("wf", {".github/workflows/ci.yml": self.UNREADABLE})
        problems, _ = gguard.assess(self.repo, "main", tgr.BRIEF, ["goal-holdout"])
        self.assertEqual(problems, [".github/workflows/ci.yml runs on an unreadable on: block and isn't one of the repository's checks"])

    def test_an_unreadable_on_block_stops_the_start(self):
        self.commit("wf", {".github/workflows/ci.yml": self.UNREADABLE})
        with self.assertRaisesRegex(gr.Refused, "ci.yml runs on an unreadable on: block"):
            self.start()
        self.assertEqual(self.branches, [])

    NO_WORD = "on: ${{ x }}\njobs:\n  t:\n    runs-on: ubuntu-latest\n"       # unreadable, and no counting word anywhere

    def test_an_unreadable_workflow_whose_pin_matches_passes(self):          # regression: passes before and after
        import hashlib
        self.commit("wf", {".github/workflows/ci.yml": self.NO_WORD,
                           ".github/goal-checks.json": '{"checks": {"ci.yml": "%s", "tests.yml": "%s"}}'
                           % (hashlib.sha256(self.NO_WORD.encode()).hexdigest(), "0" * 64)})
        problems, _ = gguard.assess(self.repo, "main", tgr.BRIEF, ["goal-holdout"])
        self.assertFalse(any("ci.yml" in p for p in problems), problems)

    def test_a_push_workflow_is_still_refused_when_its_words_are_also_in_comments(self):   # regression
        self.assertIn("deploy.yml runs on push with environment production",
                      self.refused_start("# push\non: push\n" + DEPLOY))

    def test_an_unreadable_deploy_is_not_cleared_by_naming_it_in_the_stop_conditions(self):
        self.named_in_stops()
        self.assertIn("deploy.yml runs on an unreadable on: block", self.refused_start("on: ${{ x }}\n" + DEPLOY))


class Pins(unittest.TestCase):
    def test_the_trigger_is_pinned_with_the_three_judges(self):  # GO-029.8
        self.assertEqual(sorted(gguard.GOAL_WORKFLOWS),
                         ["goal-envelope.yml", "goal-holdout.yml", "goal-pr.yml", "goal-tests.yml"])

    def test_every_pinned_check_is_the_workflow_in_this_repository(self):
        import hashlib, json
        gh = Path(__file__).resolve().parents[3] / ".github"
        own = json.loads((gh / "goal-checks.json").read_text())["checks"]
        self.assertIn("tests.yml", own)
        for name, pin in {**own, **gguard.GOAL_WORKFLOWS}.items():
            with self.subTest(name=name):
                self.assertEqual(hashlib.sha256((gh / "workflows" / name).read_bytes()).hexdigest(), pin,
                                 f"{name} changed: re-review it as a check and move its pin "
                                 f"({'goal_guard.GOAL_WORKFLOWS' if name in gguard.GOAL_WORKFLOWS else '.github/goal-checks.json'})")


class OnEvents(unittest.TestCase):
    """XE-059.1: the events a workflow's top-level `on:` block names, or None when it can't read one."""
    READABLE = {
        "on: push\n": {"push"},
        "on: [push, pull_request]\n": {"push", "pull_request"},
        "on: {push: {}, schedule: {}}\n": {"push", "schedule"},
        "on:\n  push:\n    branches: [main]\n  schedule:\n    - cron: '0 * * * *'\n": {"push", "schedule"},
        "on:\n  - push\n  - workflow_dispatch\n": {"push", "workflow_dispatch"},
        '"on": push\n': {"push"},
        "'on': [push]\n": {"push"},
        "on: 'push'  # runs on every push\n": {"push"},
        'on: {workflow_dispatch: {inputs: {note: {default: "["}}}, push: {}}\n': {"workflow_dispatch", "push"},   # review F1
        'on: {push: {branches: ["a,b"]}}\n': {"push"},
        "on: {schedule: {}, push: {branches: ['}']}}\n": {"schedule", "push"},
        "on:\n  # a comment\n  push:\n\n  # another\n  schedule:\n": {"push", "schedule"},
        "on: push\n  # only a comment beneath\n": {"push"},
        "name: x\non:\n  workflow_dispatch: {}\njobs:\n  push:\n    steps:\n      - run: git push\n": {"workflow_dispatch"},
    }
    UNREADABLE = ["name: x\njobs: {}\n", "on:\n", "on:\n  # only a comment\n", "on: []\n", "on: {}\n", "on: null\n",
                  'on: "null"\n', "on: ~\n", "on: ${{ x }}\n", "on: *a\n", "on: &a push\n", "on: [push,\n  pull_request]\n",
                  "on: {push: {},\n  schedule: {}}\n", "on: push\n  indented: beneath\n", "on:\n  - push\n  - 'null'\n",
                  "on:\n  push:\n  ~:\n", "on:\n  - push: x\n", 'on: {push: {}, x: "unterminated}\n', 'on: {workflow_dispatch: {inputs: {note: {default: "\\"[\\""}}}, push: {}, repository_dispatch: {types: ["\\"]\\""]}}\n', "on: {push: {}}}\n",
                  "on: {push: {}, schedule: {{}\n"]

    def test_each_readable_form_gives_the_events_it_names(self):
        for text, want in self.READABLE.items():
            with self.subTest(text=text):
                self.assertEqual(gguard.on_events(text), want)

    def test_each_unreadable_case_gives_none(self):
        for text in self.UNREADABLE:
            with self.subTest(text=text):
                self.assertIsNone(gguard.on_events(text))


class OwnWorkflows(unittest.TestCase):
    """XE-059.4: every workflow in this repository is readable, and the watcher is not set off by a push."""
    WF = Path(__file__).resolve().parents[3] / ".github" / "workflows"

    def test_every_workflow_here_has_a_readable_on_block(self):
        files = sorted(self.WF.glob("*.y*ml"))
        self.assertTrue(files)
        for f in files:
            with self.subTest(f=f.name):
                self.assertIsNotNone(gguard.on_events(f.read_text()))

    def test_the_watcher_names_no_event_a_goal_could_set_off(self):
        events = gguard.on_events((self.WF / "gstack-watch.yml").read_text())
        self.assertEqual(events, {"schedule", "workflow_dispatch"})


class Ledger(tgr.RunnerFixture):
    def act(self, klass, resource, **kw):
        """Each attempt comes after Dorian has acknowledged the escalation the last refusal raised
        (GO-006.2 holds the run until he does; test_goal_digest covers the hold itself)."""
        for m in gr.held(gr.load("g1")):
            gr.acknowledge("g1", m["n"], "seen")
        return gr.act(self.repo, "g1", klass, resource, self.envs, base="main", **kw)

    def test_a_malformed_may_call_is_a_usage_error_and_escalates_nothing(self):  # GO-013
        import contextlib, io, json
        self.start()
        before = json.dumps(gr.load("g1"), sort_keys=True)
        for argv in (["--action", "push", "--resource", "goal/g1"],
                     ["--action", "pr.open", "--resource", "goal/g1"],
                     ["--action", "vcs.push", "--resource", "goal/g1..x"],
                     ["--action", "merge", "--resource", "goal/g1", "--pr", "3"],
                     ["--action", "vcs.push", "--resource", "goal/g1", "--pr", "3"],
                     ["--action", "pr.open", "--resource", "main<-"],              # review F2
                     ["--action", "pr.open", "--resource", "goal/g1<-build/*"],
                     ["--action", "vcs.push", "--resource", ".hidden"],
                     ["--action", "vcs.push", "--resource", "goal/.bar"],
                     ["--action", "vcs.push", "--resource", "goal/g1", "--pr"],    # a dangling option
                     ["--action", "vcs.push", "--resource", "-topic"],              # review 095221 round 2 F2
                     ["--action", "vcs.push", "--resource", "topic.lock/child"],
                     ["--action", "vcs.push", "--resource", "topic\n"],
                     ["--action", "pr.open", "--resource", "goal/g1<--x"]):
            err = io.StringIO()
            with self.subTest(argv=argv), contextlib.redirect_stderr(err), contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(gr.main(["may", "g1", *argv], repo=self.repo), 2)
                self.assertIn("usage:", err.getvalue())
        self.assertEqual(json.dumps(gr.load("g1"), sort_keys=True), before)   # no escalation, nothing written
        self.assertIsNone(gr.may_usage({"--action": "pr.open", "--resource": "goal/g1<-build/GX-1-a"}))

    def test_every_comment_page_is_read_and_an_unreadable_page_fails_closed(self):  # GA-011, review 105211 F1
        import inspect
        page = lambda n, k: [{"id": n * 100 + i, "body": ""} for i in range(k)]
        pages = {1: page(1, 100), 2: page(2, 7)}
        got = gr.pr_comments(lambda p: pages[int(p.rsplit("page=", 1)[1])], "o/r", 45)
        self.assertEqual(len(got), 107)
        self.assertIsNone(gr.pr_comments(lambda p: page(1, 100) if p.endswith("page=1") else None, "o/r", 45))
        full = lambda p: page(int(p.rsplit("page=", 1)[1]), 100 if int(p.rsplit("page=", 1)[1]) <= 20 else 0)
        got = gr.pr_comments(full, "o/r", 45)                                       # exactly 2,000: page 21 is empty
        self.assertEqual((len(got), got[0]["id"]), (2000, 100))
        later = lambda p: page(int(p.rsplit("page=", 1)[1]), 100 if int(p.rsplit("page=", 1)[1]) <= 25 else 3)
        self.assertEqual(len(gr.pr_comments(later, "o/r", 45)), 2503)                 # past the old cap
        import peer_review
        mark = {"user": {"login": "moxywolf-agent[bot]"},
                "body": peer_review.merge_instruction_body("merge it", "2026-11-02T18:44:00Z", [45], "dorianatmoxywolf")}
        late = lambda p: (page(1, 100) if p.endswith("page=1") else page(2, 49) + [mark])   # the instruction is comment 150
        review = {"release_owner": "dorianatmoxywolf", "release_lane": {"lane": "closed", "matched": []}}
        self.assertIsNone(gguard.closed_lane_instructed(review, {"number": 45}, gr.pr_comments(late, "o/r", 45)))
        src = inspect.getsource(gr)
        self.assertEqual((src.count('pr_comments(get, name, prd["number"])'), src.count('pr_comments(get, name, pr["number"])')), (1, 1))   # resume and may
        self.assertNotIn("comments?per_page=100\")", src)

    def test_a_malformed_may_call_leaves_a_pending_escalation_undelivered(self):  # GO-013, review F3
        import contextlib, io
        self.start()
        st = gr.load("g1"); gr.escalate(st, "dorian_call", "a pending question"); gr.save(st)
        self.assertTrue(any(not m["delivered"] for m in gr.load("g1")["messages"]))
        f = gr.run_dir("g1") / "state.json"
        before = f.read_bytes()
        out = io.StringIO()
        with contextlib.redirect_stderr(io.StringIO()), contextlib.redirect_stdout(out):
            for argv in (["--action", "push", "--resource", "goal/g1"], ["--action", "vcs.push", "--resource", "-topic"],
                         ["--action", "vcs.push", "--resource", "topic.lock/child"]):
                self.assertEqual(gr.main(["may", "g1", *argv], repo=self.repo), 2)
        self.assertEqual(f.read_bytes(), before)
        self.assertNotIn("a pending question", out.getvalue())

    def test_an_item_merge_into_the_goal_branch_after_a_clean_review_is_allowed_and_into_main_refused(self):
        self.start()
        self.assertEqual(self.act("merge", "goal/g1", head="b" * 40, review=CLEAN, checks=GREEN, pr=PR)["by"], "DR-113")
        with self.assertRaisesRegex(gr.Refused, "not main"):
            self.act("merge", "main", head="b" * 40, review=CLEAN, checks=GREEN, pr=PR)
        for review, why in ((dict(CLEAN, outcome="rounds_exhausted"), "not clean"),
                            (dict(CLEAN, coverage_status="uncovered"), "coverage"),
                            (dict(CLEAN, coverage_overridden=True), "coverage"),
                            (CLEAN, "last head")):
            with self.subTest(why=why), self.assertRaisesRegex(gr.Refused, why):
                self.act("merge", "goal/g1", head=("a" * 40 if why == "last head" else "b" * 40), review=review, checks=GREEN, pr=PR)

    def test_a_clean_review_alone_doesnt_merge_an_item(self):
        self.start()
        other = f"pr=30;base_ref=goal/g1;base={'c' * 40}"
        for checks, pr, why in (
                ({**GREEN, "goal-tests": ("failure", BOUND)}, PR, "goal-tests at bbbbbbbbbbbb is failure"),
                ({k: v for k, v in GREEN.items() if k != "goal-envelope"}, PR, "goal-envelope at bbbbbbbbbbbb is missing"),
                ({**GREEN, "tests": ("in_progress", None)}, PR, "tests at bbbbbbbbbbbb is in_progress"),
                ({**GREEN, "goal-tests": ("success", "pr=31;base_ref=main;base=" + "c" * 40)}, PR, "reached for pr=31;base_ref=main"),
                ({**GREEN, "goal-envelope": ("success", None)}, PR, "reached for nothing named"),       # a run from before provenance
                ({**GREEN, "goal-tests": ("success", other)}, PR, "reached for pr=30"),               # another pull request's pass
                (GREEN, {**PR, "base": "d" * 40}, "reached for pr=31;base_ref=goal/g1;base=cccc"),      # the base moved since
                (GREEN, {**PR, "base_ref": "main"}, "into main, not"),                                 # retargeted
                (GREEN, {**PR, "head": "e" * 40}, "PR #31 is at eeeeeeeeeeee")):
            with self.subTest(why=why), self.assertRaisesRegex(gr.Refused, why):
                self.act("merge", "goal/g1", head="b" * 40, review=CLEAN, checks=checks, pr=pr)
        with self.assertRaisesRegex(gr.Refused, "checks at that head"):
            self.act("merge", "goal/g1", head="b" * 40, review=CLEAN)

    def test_the_newest_check_run_of_each_name_counts(self):
        runs = [{"id": 1, "name": "goal-tests", "status": "completed", "conclusion": "failure"},
                {"id": 2, "name": "goal-tests", "status": "completed", "conclusion": "success"},
                {"id": 3, "name": "tests", "status": "queued", "conclusion": None}]
        self.assertEqual(gguard.latest_checks(runs), {"goal-tests": ("success", None), "tests": ("queued", None)})

    def test_a_sync_merges_without_a_review_only_when_it_changes_nothing_against_main(self):
        self.start()
        self.git("switch", "-q", "-c", "sync", "main")
        self.git("commit", "-q", "--allow-empty", "-m", "Sync main")
        empty = self.git("rev-parse", "HEAD")
        changed = self.commit("sneak", {"helper.py": "x = 1\n"})
        self.git("switch", "-q", "main")
        sync_pr = dict(PR, head=empty)
        self.assertEqual(self.act("merge", "goal/g1", head=empty, checks=GREEN, pr=sync_pr, sync=True)["by"], "GO-004.1 sync")
        with self.assertRaisesRegex(gr.Refused, "one empty commit on main's tip"):
            self.act("merge", "goal/g1", head=changed, checks=GREEN, pr=dict(PR, head=changed), sync=True)
        with self.assertRaisesRegex(gr.Refused, "changes helper.py against main"):
            gguard.sync_allowed("goal/g1", "goal/g1", empty, GREEN, sync_pr, ["helper.py"])
        with self.assertRaisesRegex(gr.Refused, "goal-envelope at .* is missing"):
            self.act("merge", "goal/g1", head=empty, checks={"tests": ("success", None)}, pr=sync_pr, sync=True)
        with self.assertRaisesRegex(gr.Refused, "a sync merges into goal/g1, not main"):
            self.act("merge", "main", head=empty, checks=GREEN, pr=sync_pr, sync=True)
        self.git("switch", "-q", "-c", "detour", "main")             # a change and its revert: no diff, unreviewed history
        self.commit("change", {"helper.py": "x = 2\n"}); self.git("revert", "--no-edit", "HEAD")
        self.git("commit", "-q", "--allow-empty", "-m", "Sync main")
        detour = self.git("rev-parse", "HEAD")
        self.git("switch", "-q", "-c", "one-change", "main")         # one commit on main's tip, but not empty
        self.commit("change", {"helper.py": "x = 3\n"})
        one_change = self.git("rev-parse", "HEAD")
        self.git("switch", "-q", "main")
        with self.assertRaisesRegex(gr.Refused, "one empty commit on main's tip"):
            self.act("merge", "goal/g1", head=one_change, checks=GREEN, pr=dict(PR, head=one_change), sync=True)
        self.item("done = False\nsafe = True\n# goal work\n")      # the goal branch moves past main's tip
        self.git("switch", "-q", "-c", "off-goal", "goal/g1")
        self.git("commit", "-q", "--allow-empty", "-m", "Sync main")
        off_goal = self.git("rev-parse", "HEAD")
        self.git("switch", "-q", "main")
        for head in (detour, off_goal):
            with self.subTest(head=head), self.assertRaisesRegex(gr.Refused, "one empty commit on main's tip"):
                self.act("merge", "goal/g1", head=head, checks=GREEN, pr=dict(PR, head=head), sync=True)

    def test_the_goal_pull_request_merges_into_main_as_the_bot_after_a_clean_whole_goal_review(self):  # GO-011.2
        self.start()
        tested = self.git("rev-parse", "goal/g1")
        self.git("switch", "-q", "goal/g1")
        final = self.commit("finalize", {"goal-runs/g1/RESULT.md": "r\n", gr.holdout_path("g1"): "h\n"})
        self.git("switch", "-q", "-c", "stripped", final)
        self.git("rm", "-q", gr.holdout_path("g1")); self.git("commit", "-q", "-m", "review surface")
        stripped = self.git("rev-parse", "HEAD")
        self.git("switch", "-q", "-c", "sneaky", final)                  # strips the holdout and slips in a change
        self.git("rm", "-q", gr.holdout_path("g1"))
        sneaky = self.commit("more", {"helper.py": "x = 1\n"})
        self.git("switch", "-q", "main")
        s = gr.load("g1"); s["results"].append({"head": tested}); s.update(final_pr=50, finalized_head=final); gr.save(s)
        main = self.git("rev-parse", "main")
        bound = f"pr=50;base_ref=main;base={main}"
        mpr = {"number": 50, "head": final, "base_ref": "main", "base": main}
        meet = self.git("merge-base", "main", final)
        whole = {"items": ["g1/1", "g1/2", "g1/3"], "repos": [{"path": str(self.repo), "base": meet, "head": tested}]}
        green = {"tests": ("success", None), "goal-envelope": ("success", bound), "goal-tests": ("success", bound),
                 "goal-holdout": ("success", bound)}
        at = lambda h, packet=whole: dict(CLEAN, heads=[[h]], packet=packet)
        self.assertEqual(self.act("merge", "main", head=final, review=at(tested), checks=green, pr=mpr)["by"], "GO-011.2")
        fix_round = dict(whole, repos=[dict(whole["repos"][0], base="e" * 40, review_base=meet)])   # review F8
        self.assertEqual(self.act("merge", "main", head=final, review=at(tested, fix_round), checks=green, pr=mpr)["by"], "GO-011.2")
        for review, checks, pr, why in (
                (at(final), green, mpr, "isn't pinned"),                                  # the holdout in the surface
                (dict(at(tested), outcome="blocking_findings"), green, mpr, "not clean"),
                (at(tested), {**green, "goal-holdout": ("failure", bound)}, mpr, "goal-holdout at .* is failure"),
                (at(tested), {**green, "goal-holdout": ("success", None)}, mpr, "goal-holdout .* reached for nothing named"),
                (at(tested), {**green, "goal-holdout": ("success", f"pr=60;base_ref=main;base={main}")}, mpr,
                 "goal-holdout .* reached for pr=60"),                                    # another PR's no-op pass
                (at(tested), {**green, "goal-holdout": ("success", "pr=50;base_ref=main;base=" + "d" * 40)}, mpr,
                 "goal-holdout .* reached for pr=50;base_ref=main;base=dddd"),            # an older main
                (at(tested, dict(whole, items=["g1/3"])), green, mpr, r"doesn't name every item .*g1/1"),  # review F1: one item's review
                (at(tested, dict(whole, repos=[dict(whole["repos"][0], base="e" * 40)])), green, mpr, "base isn't"),
                (at(tested, None), green, mpr, "doesn't name every item"),
                (at(tested, dict(whole, repos=[dict(whole["repos"][0], base=meet, review_base="e" * 40)])), green, mpr, "base isn't"),
                (at(tested), green, dict(mpr, number=51), "#51 isn't the recorded goal pull request #50")):   # GO-012.3
            with self.subTest(why=why), self.assertRaisesRegex(gr.Refused, why):
                self.act("merge", "main", head=final, review=review, checks=checks, pr=pr)
        s = gr.load("g1"); s["resyncs"] = [{"from": tested, "to": final}]; gr.save(s)   # review F2: a sync after the review
        with self.assertRaisesRegex(gr.Refused, "isn't pinned"):
            self.act("merge", "main", head=final, review=at(tested), checks=green, pr=mpr)
        with self.assertRaisesRegex(gr.Refused, "isn't pinned"):
            self.act("merge", "main", head=final, review=at(sneaky), checks=green, pr=mpr)
        self.assertEqual(self.act("merge", "main", head=final, review=at(stripped), checks=green, pr=mpr)["by"], "GO-011.2")

    def test_the_final_pull_request_into_main_is_granted_once(self):
        self.start()
        self.act("pr.open", "goal/g1<-build/GX-1-a")
        self.act("pr.open", "goal/g1<-build/GX-2-b")             # into the goal branch, as often as it takes
        self.act("pr.open", "main<-goal/g1")
        with self.assertRaisesRegex(gr.Refused, "Dorian's call"):
            self.act("pr.open", "main<-goal/g1")
        with self.assertRaisesRegex(gr.Refused, "Dorian's call"):
            self.act("pr.open", "main<-build/GX-1-a")

    def test_the_ledger_never_grants_merge_or_a_push_to_main(self):
        self.start()
        rows = gguard.gov._ledger(gr.run_dir("g1") / "ledger.jsonl")
        self.assertNotIn("merge", {r["class"] for r in rows})
        with self.assertRaisesRegex(gr.Refused, "never granted"):
            gguard.granted(gr.run_dir("g1") / "ledger.jsonl", "merge", "goal/g1", [])
        for branch in ("main", "goal/other"):
            with self.subTest(branch=branch), self.assertRaisesRegex(gr.Refused, "Dorian's call"):
                self.act("vcs.push", branch)

    def test_an_existing_host_that_isnt_a_reviewers_is_refused_though_the_change_is_in_envelope(self):
        self.start()                                              # builder claude/claude-opus
        sha = self.item("done = True\nsafe = True\nURL = 'https://api.known.com/x'\n")
        self.commit("host on main", {"src_known.txt": "https://api.known.com/x\n"})
        call = gr.open_call(self.repo, "g1", "Which?", ["a", "b"], "claude/opus", "gpt/gpt-6", sha, base="main")
        self.assertEqual(call["type"], "in_envelope_code")
        with self.assertRaisesRegex(gr.Refused, "api.known.com"):
            self.act("net.connect", "https://api.known.com/x")
        self.assertEqual(self.act("net.connect", "ai-gateway.vercel.sh")["allowed"], "net.connect")   # a reviewer's host
        with self.assertRaisesRegex(gr.Refused, "api.anthropic.com"):
            self.act("net.connect", "api.anthropic.com")                                       # the builder's own vendor

    def test_reviewers_and_their_models_are_granted_and_the_builders_family_isnt(self):
        self.start()
        self.act("review.send_code", "codex")
        self.act("external.model_call", "google/gemini-3.1-pro-preview")
        for klass, res in (("review.send_code", "aigateway-claude"), ("external.model_call", "anthropic/claude-opus-5")):
            with self.subTest(res=res), self.assertRaisesRegex(gr.Refused, "Dorian's call"):
                self.act(klass, res)

    def test_an_action_after_the_run_ended_is_refused(self):
        self.start()
        gr.stop("g1", "test")
        with self.assertRaisesRegex(gr.Refused, "already ended"):
            self.act("vcs.push", "build/GX-1-a")


if __name__ == "__main__":
    unittest.main()
