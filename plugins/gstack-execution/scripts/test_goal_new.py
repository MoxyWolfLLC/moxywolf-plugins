"""GO-007.6: goal_new.py with stub drafters. No model is called."""
import contextlib
import hashlib
import io
import os
import stat
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import goal_new as gn  # noqa: E402

BRIEF = """## Goal tests
- tests/test_tool.py::Tool.test_prints (outcome)
- tests/test_tool.py::Tool.test_never_leaks (invariant)
"""
PLAN = "1. Build the tool\n   - it prints\n"
TESTS = """=====FILE tests/test_tool.py=====
```python
# drafted-by: claude/someone-else
import unittest
class Tool(unittest.TestCase):
    def test_prints(self):
        \"\"\"Scenario: x\"\"\"
    def test_never_leaks(self):
        \"\"\"Scenario: y\"\"\"
```
"""
HOLDOUT = ("import unittest\nclass Holdout(unittest.TestCase):\n    def test_works_today(self):\n        pass\n"
           "    def test_secret_case_7f3a(self):\n        pass\n")
CHECKER = "google/gemini-3.1-pro-preview"
FINE = {"today": lambda root, brief, source: {"result": "passed", "detail": ""},
        "post": lambda p, **kw: ('{"faults": []}', CHECKER)}


class GoalNew(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.root = Path(t.name) / "repo"
        self.g = self.root / "goals" / "g1"
        self.g.mkdir(parents=True)
        (self.g / "GOAL.md").write_text(BRIEF)
        (self.g / "PLAN.md").write_text(PLAN)
        self.home = Path(t.name) / "holdouts"
        os.environ["GSTACK_GOAL_HOLDOUTS"] = str(self.home)
        self.addCleanup(os.environ.pop, "GSTACK_GOAL_HOLDOUTS", None)

    def run_cmd(self, fn, *args, **kw):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            rc = fn(str(self.g), *args, **kw)
        return rc, out.getvalue()

    def write_tests(self):
        self.run_cmd(gn.cmd_tests, ask=lambda p, cwd: TESTS)

    def test_tests_are_written_with_the_drafters_family(self):
        rc, out = self.run_cmd(gn.cmd_tests, ask=lambda p, cwd: TESTS)
        src = (self.g / "tests/test_tool.py").read_text()
        self.assertEqual(rc, 0)
        self.assertTrue(src.startswith(f"# drafted-by: gpt/{gn.DRAFTER[1]}\nimport unittest"), src[:80])
        self.assertNotIn("claude/someone-else", src)
        self.assertNotIn("```", src)
        self.assertIn("examined 2 goal tests in 1 files", out)

    def test_tests_missing_a_named_file_are_refused_and_nothing_is_written(self):
        with self.assertRaises(gn.Refused):
            self.run_cmd(gn.cmd_tests, ask=lambda p, cwd: TESTS.replace("test_tool.py", "test_other.py"))
        self.assertFalse((self.g / "tests").exists())

    def test_an_extra_or_duplicate_section_is_refused_and_nothing_is_written(self):
        for extra in ("=====FILE tests/sub/evil.py=====\nx = 1\n", "=====FILE tests/notes.txt=====\nhi\n",
                      TESTS.split("```python")[0] + "x = 1\n"):
            with self.assertRaises(gn.Refused):
                self.run_cmd(gn.cmd_tests, ask=lambda p, cwd: TESTS + extra)
        self.assertFalse((self.g / "tests").exists())

    def test_a_brief_with_no_goal_tests_is_refused(self):
        (self.g / "GOAL.md").write_text("## Outcome\nx\n")
        with self.assertRaises(gn.Refused):
            self.run_cmd(gn.cmd_tests, ask=lambda p, cwd: TESTS)

    def test_the_holdout_lands_outside_the_repo_private_and_hashed_and_is_never_printed(self):
        rc, out = self.run_cmd(gn.cmd_holdout, **FINE, ask=lambda p, cwd: "```python\n" + HOLDOUT + "```")
        path = self.home / "g1.py"
        self.assertEqual(rc, 0)
        self.assertEqual(path.read_text(), HOLDOUT)
        self.assertEqual(stat.S_IMODE(path.stat().st_mode), 0o600)
        self.assertEqual(stat.S_IMODE(self.home.stat().st_mode), 0o700)
        self.assertEqual((self.g / "holdout.sha256").read_text().strip(), hashlib.sha256(HOLDOUT.encode()).hexdigest())
        self.assertNotIn("secret_case_7f3a", out)
        self.assertIn('"kept_until"', out)
        self.assertEqual([p.name for p in self.root.rglob("*") if p.is_file()].count("g1.py"), 0)

    def test_a_holdout_folder_inside_the_repo_is_refused(self):
        os.environ["GSTACK_GOAL_HOLDOUTS"] = str(self.root / "hold")
        with self.assertRaises(gn.Refused):
            self.run_cmd(gn.cmd_holdout, **FINE, ask=lambda p, cwd: HOLDOUT)
        self.assertFalse((self.g / "holdout.sha256").exists())

    def test_a_holdout_that_does_not_parse_or_has_no_class_is_refused(self):
        for bad in ("class Holdout(:\n", "import unittest\n", 'DOC = """\nclass Holdout:\n    pass\n"""\n',
                    "def f():\n    class Holdout:\n        pass\n", HOLDOUT + "return 1\n"):
            with self.assertRaises(gn.Refused):
                self.run_cmd(gn.cmd_holdout, **FINE, ask=lambda p, cwd: bad)
        self.assertFalse((self.g / "holdout.sha256").exists())

    def test_a_drafted_network_guard_is_refused(self):  # 2026-11-02, wfa-gateway-v1's loopback
        guards = ("import socket\nsocket.socket.connect = lambda *a: None\n",
                  "import socket\nsocket.create_connection = None\n",
                  "import socket\nsetattr(socket, 'getaddrinfo', None)\n",
                  "import socket\nsocket.socket, socket.create_connection = None, None\n",       # review F6
                  "import socket\n[socket.getaddrinfo, *rest] = [None]\n",
                  "import socket as net\nnet.socket = lambda *a, **k: None\n",                   # review 105211 F2
                  "import socket\ns = socket\nsetattr(s, 'create_connection', None)\n")
        for guard in guards:
            with self.subTest(guard=guard), self.assertRaisesRegex(gn.Refused, "loopback"):
                self.run_cmd(gn.cmd_holdout, **FINE, ask=lambda p, cwd: guard + HOLDOUT)
        self.assertFalse((self.g / "holdout.sha256").exists())
        self.assertFalse(gn.patches_socket(__import__("ast").parse("import socket\ns = socket.socket()\ns.bind(('127.0.0.1', 0))\n")))
        self.assertIn("loopback", gn.RULES)

    # GO-042: the sealed test is checked before anyone approves it
    def draft(self, drafts, today=None, answers=None):
        """cmd_holdout over scripted drafts, base runs and checker answers; (rc, output, what the drafter was asked, the checker's)"""
        asked, checked, drafts = [], [], iter(drafts)
        today, answers = iter(today or []), iter(answers or [])
        def ask(p, cwd):
            asked.append(p)
            return next(drafts)
        def post(p, **kw):
            checked.append(p)
            return next(answers, '{"faults": []}'), CHECKER
        ran = lambda root, brief, source: next(today, {"result": "passed", "detail": ""})
        try:
            rc, out = self.run_cmd(gn.cmd_holdout, ask=ask, today=ran, post=post)
        except gn.Refused as e:
            rc, out = 1, str(e)
        return rc, out, asked, checked

    def test_a_first_draft_without_faults_is_kept_and_says_what_was_checked(self):
        rc, out, asked, checked = self.draft([HOLDOUT])
        self.assertEqual((rc, len(asked), len(checked)), (0, 1, 1))
        self.assertIn("test_works_today", asked[0])
        for part in (BRIEF, PLAN, HOLDOUT):
            self.assertIn(part, checked[0])
        self.assertIn('"drafts": 1', out)
        self.assertIn(f'"checked_by": "{CHECKER}"', out)

    def test_a_setup_the_product_refuses_today_goes_back_to_the_drafter_and_not_to_the_checker(self):
        second = HOLDOUT + "# second\n"
        rc, out, asked, checked = self.draft([HOLDOUT, second], today=[{"result": "failed", "detail": "save exited 3 zq81"}])
        self.assertEqual((rc, len(asked), len(checked)), (0, 2, 1))
        self.assertIn("save exited 3 zq81", asked[1])
        self.assertIn(HOLDOUT, asked[1])
        self.assertEqual((self.home / "g1.py").read_text(), second)
        self.assertNotIn("zq81", out)

    def test_an_expectation_the_plan_contradicts_goes_back_to_the_drafter(self):
        fault = '```json\n{"faults": [{"plan": "- it prints", "why": "expects silence zq82"}]}\n```'
        rc, out, asked, checked = self.draft([HOLDOUT, HOLDOUT + "# second\n"], answers=[fault])
        self.assertEqual((rc, len(asked), len(checked)), (0, 2, 2))
        self.assertIn("expects silence zq82", asked[1])
        self.assertIn('"drafts": 2', out)
        self.assertNotIn("zq82", out)

    def test_three_faulty_drafts_are_refused_with_nothing_written_and_no_word_of_the_test_shown(self):
        fault = '{"faults": [{"plan": "- it prints", "why": "zq83"}, {"plan": "not a plan line zq84", "why": "zq85"}]}'
        rc, out, asked, checked = self.draft([HOLDOUT] * 4, answers=[fault] * 4)
        self.assertEqual((rc, len(asked), len(checked)), (1, 3, 3))
        self.assertIn("- it prints", out)
        for secret in ("zq83", "zq84", "zq85", "7f3a"):
            self.assertNotIn(secret, out)
        self.assertFalse((self.g / "holdout.sha256").exists())
        self.assertFalse((self.home / "g1.py").exists())

    def test_part_of_a_plan_line_is_not_shown_as_a_plan_line(self):
        rc, out, _, _ = self.draft([HOLDOUT] * 3, answers=['{"faults": [{"plan": "it prints", "why": "x"}]}'] * 3)
        self.assertEqual(rc, 1)
        self.assertNotIn("it prints", out)
        self.assertIn("Say more clearly in PLAN.md", out)

    def test_an_unreadable_check_is_asked_once_more_then_refused(self):
        rc, _, asked, checked = self.draft([HOLDOUT], answers=["sorry"])
        self.assertEqual((rc, len(asked), len(checked)), (0, 1, 2))
        for bad in ("sorry", '{"faults": "none"}', '{"faults": [{"why": "x"}]}', "[]", '{"faults": [{"plan": 1, "why": "x"}]}'):
            with self.subTest(bad=bad):
                (self.g / "holdout.sha256").unlink(missing_ok=True)
                rc, out, asked, checked = self.draft([HOLDOUT], answers=[bad, bad])
                self.assertEqual((rc, len(checked)), (1, 2))
                self.assertFalse((self.g / "holdout.sha256").exists())

    def test_a_checker_below_the_floor_and_a_base_run_that_never_reported_are_refused(self):
        for kw in ({**FINE, "post": lambda p, **kw: ('{"faults": []}', "google/gemini-2.0-flash")},
                   {**FINE, "today": lambda *a: {"result": "did_not_report", "detail": "zq86"}}):
            with self.assertRaises(gn.Refused) as said:
                self.run_cmd(gn.cmd_holdout, **kw, ask=lambda p, cwd: HOLDOUT)
            self.assertNotIn("zq86", str(said.exception))
            self.assertFalse((self.g / "holdout.sha256").exists())

    def test_a_drafter_that_fails_on_a_later_draft_shows_nothing_of_the_one_before(self):
        import subprocess
        import traceback
        failing = lambda *a: {"result": "failed", "detail": "zq88"}
        for error in (subprocess.TimeoutExpired(["codex", HOLDOUT], 1500, output="zq87"), gn.Refused("codex returned nothing: zq87"), OSError("zq87")):
            drafts = iter([HOLDOUT])
            def ask(p, cwd):
                for d in drafts:
                    return d
                raise error
            with self.subTest(error=type(error)):
                try:
                    self.run_cmd(gn.cmd_holdout, post=FINE["post"], ask=ask, today=failing)
                    self.fail("kept")
                except gn.Refused:
                    shown = traceback.format_exc()
                self.assertIn("no answer", shown)
                for secret in ("zq87", "zq88", "7f3a"):
                    self.assertNotIn(secret, shown)
                self.assertFalse((self.g / "holdout.sha256").exists())

    def test_a_draft_left_by_a_drafter_that_then_failed_is_not_kept(self):
        import subprocess
        def run(cmd, **kw):
            Path(cmd[cmd.index("--output-last-message") + 1]).write_text(HOLDOUT)
            return subprocess.CompletedProcess(cmd, 1, "", "boom")
        (self.g / "holdout.sha256").write_text("before\n")
        real, gn.subprocess.run = gn.subprocess.run, run
        try:
            with self.assertRaisesRegex(gn.Refused, "no answer"):
                self.run_cmd(gn.cmd_holdout, **FINE)
        finally:
            gn.subprocess.run = real
        self.assertEqual((self.g / "holdout.sha256").read_text(), "before\n")
        self.assertFalse((self.home / "g1.py").exists())

    def test_the_drafters_prompt_goes_in_on_stdin_never_as_an_argument(self):
        import subprocess
        seen = {}
        def run(cmd, **kw):
            seen.update(cmd=cmd, input=kw.get("input"))
            Path(cmd[cmd.index("--output-last-message") + 1]).write_text("answer")
            return subprocess.CompletedProcess(cmd, 0, "", "")
        real, gn.subprocess.run = gn.subprocess.run, run
        try:
            self.assertEqual(gn.codex("sealed zq89", self.root), "answer")
        finally:
            gn.subprocess.run = real
        self.assertEqual(seen["input"], "sealed zq89")
        self.assertNotIn("zq89", " ".join(seen["cmd"]))

    def test_a_holdout_without_test_works_today_is_refused(self):
        with self.assertRaisesRegex(gn.Refused, "test_works_today"):
            self.run_cmd(gn.cmd_holdout, **FINE, ask=lambda p, cwd: HOLDOUT.replace("test_works_today", "test_other"))

    def test_only_test_works_today_runs_against_the_base(self):
        source = HOLDOUT.replace("def test_secret_case_7f3a(self):\n        pass", "def test_secret_case_7f3a(self):\n        self.fail()")
        with tempfile.TemporaryDirectory() as t:
            self.assertEqual(gn.gb.run_holdout(t, source), "failed")
            self.assertEqual(gn.gb.run_holdout(t, source + gn.ONLY_TODAY), "passed")
            self.assertEqual(gn.gb.run_holdout(t, source.replace("        pass", "        self.fail()") + gn.ONLY_TODAY), "failed")

    def test_the_reading_covers_every_test_and_names_its_reader(self):
        self.write_tests()
        text = "`tests/test_tool.py::Tool.test_prints` checks a. `tests/test_tool.py::Tool.test_never_leaks` checks b."
        rc, out = self.run_cmd(gn.cmd_read, post=lambda p: (text, "google/gemini-3.1-pro-preview"))
        self.assertEqual(rc, 0)
        self.assertTrue(out.startswith("## Plain-English reading\n"))
        self.assertTrue(out.rstrip().endswith("Read by: gemini/gemini-3.1-pro-preview"))

    def test_a_reading_that_misses_a_test_or_runs_below_the_floor_is_refused(self):
        self.write_tests()
        with self.assertRaises(gn.Refused):
            self.run_cmd(gn.cmd_read, post=lambda p: ("`tests/test_tool.py::Tool.test_prints` only", "google/gemini-3.1-pro-preview"))
        full = "`tests/test_tool.py::Tool.test_prints` `tests/test_tool.py::Tool.test_never_leaks`"
        with self.assertRaises(gn.Refused):
            self.run_cmd(gn.cmd_read, post=lambda p: (full, "google/gemini-2.0-flash"))

    def test_the_reader_must_be_another_family_than_the_drafter(self):
        self.write_tests()
        p = self.g / "tests/test_tool.py"
        p.write_text(p.read_text().replace("# drafted-by: gpt/", "# drafted-by: gemini/"))
        full = "`tests/test_tool.py::Tool.test_prints` `tests/test_tool.py::Tool.test_never_leaks`"
        with self.assertRaises(gn.Refused):
            self.run_cmd(gn.cmd_read, post=lambda p: (full, "google/gemini-3.1-pro-preview"))


class CouncilSettles(unittest.TestCase):
    """GO-027: a goal-draft question reaches Dorian only when it's reserved or the council couldn't settle it."""
    Q = {"item": 1, "quote": "Keep it quick.", "question": "Quick to run, or a small diff?"}

    def setUp(self):
        self.d = tempfile.TemporaryDirectory()
        self.g = Path(self.d.name, "goals", "g1"); self.g.mkdir(parents=True)
        (self.g / "GOAL.md").write_text("# Goal\n\n## Outcome\n\nA thing.\n\n## Spend cap\n\n$50\n")
        (self.g / "PLAN.md").write_text(PLAN)

    def tearDown(self):
        self.d.cleanup()

    def goal(self):
        return (self.g / "GOAL.md").read_text()

    def refused(self, **kw):
        before = self.goal()
        with self.assertRaises(gn.Refused) as cm:
            gn.cmd_brief_check(self.g, **kw)
        self.assertEqual(self.goal(), before, "a refused call wrote something")
        return str(cm.exception)

    def test_an_unmarked_question_for_dorian_is_refused(self):
        self.assertIn("put it to the council", self.refused(dorian=[dict(self.Q)]))

    def test_an_unknown_category_and_both_marks_are_refused(self):
        self.assertIn("isn't in ask_gate.py RESERVED", self.refused(dorian=[dict(self.Q, reserved="convenience")]))
        self.assertIn("not both", self.refused(dorian=[dict(self.Q, reserved="spend", escalated="abc123")]))

    def test_a_reserved_question_is_written_with_its_category(self):
        gn.cmd_brief_check(self.g, dorian=[dict(self.Q, question="Raise the spend cap to $80?", reserved="spend")])
        self.assertIn("Raise the spend cap to $80? (reserved: spend)", self.goal())

    def test_an_escalation_needs_votes_or_a_reason(self):
        self.assertIn("needs the votes", self.refused(dorian=[dict(self.Q, escalated="ln42")]))
        self.assertIn("needs a reason", self.refused(dorian=[dict(self.Q, escalated="unrun")]))
        self.assertIn("needs a reason", self.refused(dorian=[dict(self.Q, escalated="not_choice", reason=" ")]))
        # review 4rg0plun F1: votes must be each voice's answer as text
        for bad in (True, "a small diff", {}, {"typesafe-ai/jev": None}, {"typesafe-ai/jev": ""}, {"typesafe-ai/jev": 3}):
            self.assertIn("as text", self.refused(dorian=[dict(self.Q, escalated="ln42", votes=bad)]))
            self.assertIn("as text", self.refused(council=[dict(self.Q, answer="x", line="ln7", votes=bad)]))
        votes = {"typesafe-ai/jev": "a small diff", "perplexity/pplx-decider-v1.2": "quick to run"}
        gn.cmd_brief_check(self.g, dorian=[dict(self.Q, escalated="ln42", votes=votes),
                                           dict(self.Q, item=2, escalated="unrun", reason="no device shell")])
        text = self.goal()
        self.assertIn("council line ln42 couldn't settle it (typesafe-ai/jev: a small diff; perplexity/pplx-decider-v1.2: quick to run)", text)
        self.assertIn("(escalated, unrun: no device shell)", text)

    def test_a_council_answer_needs_its_line(self):
        full = dict(self.Q, answer="a small diff", line="ln7", votes={"typesafe-ai/jev": "a small diff"})
        self.assertIn("non-empty line", self.refused(council=[dict(full, line="")]))
        bare = dict(full); del bare["votes"]
        self.assertIn("missing", self.refused(council=[bare]))
        gn.cmd_brief_check(self.g, council=[full])
        self.assertIn("Settled: a small diff (council line ln7; typesafe-ai/jev: a small diff)", self.goal())

    def test_reruns_replace_a_section_and_leave_the_other(self):
        full = dict(self.Q, answer="a small diff", line="ln7", votes={"typesafe-ai/jev": "a small diff"})
        gn.cmd_brief_check(self.g, council=[full])
        gn.cmd_brief_check(self.g, dorian=[dict(self.Q, reserved="deploy")])
        gn.cmd_brief_check(self.g, council=[dict(full, line="ln8")])
        gn.cmd_brief_check(self.g, dorian=[dict(self.Q, reserved="design")])
        text = self.goal()
        self.assertEqual((text.count(gn.SETTLED), text.count(gn.QUESTIONS)), (1, 1))
        self.assertIn("council line ln8", text); self.assertNotIn("council line ln7", text)
        self.assertIn("(reserved: design)", text); self.assertNotIn("(reserved: deploy)", text)
        self.assertIn("A thing.", text)

    def test_the_brief_check_still_passes_a_goal_with_both_sections(self):
        # review 4rg0plun F3: the real validator, on a complete goal fixture, with both sections written
        import goal_brief
        import test_goal_brief as tgb
        g = Path(self.d.name, "goals", "full"); g.mkdir()
        (g / "GOAL.md").write_text(tgb.brief()); (g / "PLAN.md").write_text(tgb.PLAN)
        (g / "holdout.sha256").write_text("a" * 64 + "\n")
        (g / "tests").mkdir(); (g / "tests" / "test_survives.py").write_text(tgb.TESTFILE)
        self.assertEqual(goal_brief.check(g, tgb.DESIGN, tgb.CO)[0], [])
        gn.cmd_brief_check(g, council=[dict(self.Q, answer="x", line="ln7", votes={"typesafe-ai/jev": "x"})])
        gn.cmd_brief_check(g, dorian=[dict(self.Q, reserved="spend")])
        text = (g / "GOAL.md").read_text()
        self.assertEqual((text.count(gn.SETTLED), text.count(gn.QUESTIONS)), (1, 1))
        errors, examined = goal_brief.check(g, tgb.DESIGN, tgb.CO)
        self.assertEqual(errors, [])
        self.assertEqual(examined, len(goal_brief.FILES) + 1 + len(goal_brief.SECTIONS))

    def test_the_reserved_list_is_the_ask_gates(self):
        sys.path.insert(0, str(gn.ASK_GATE.parent))
        import ask_gate
        self.assertEqual(gn.reserved_categories(), set(ask_gate.RESERVED))


MAP = """# Map: g1

## Destination

The tool prints the report.

## Decisions so far

- T1: the report is JSON.

## Not yet specified

- F1: how often it retries.

## Out of scope

- A Jira mirror.

## Tickets

### T1 – Pick the format
Type: grilling
Decides: which format the report uses
Status: resolved
Resolution: JSON (council line abc123)

### T2 – Try the parser
Type: prototype
Decides: whether the parser is fast enough
Status: open

### T3 – Build it
Type: task
Decides: nothing new; builds what T2 shows
Status: open
"""


class GoalMap(unittest.TestCase):
    """GO-028.3: goal_new.py map checks MAP.md, writes nothing, and lists the open tickets."""

    def setUp(self):
        self.d = tempfile.TemporaryDirectory()
        self.addCleanup(self.d.cleanup)
        self.g = Path(self.d.name, "goals", "g1")
        self.g.mkdir(parents=True)

    def run_map(self, text):
        (self.g / "MAP.md").write_text(text)
        before = sorted(p.name for p in self.g.iterdir())
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            rc = gn.main(["map", str(self.g)])
        self.assertEqual(sorted(p.name for p in self.g.iterdir()), before, "map writes nothing")
        return rc, out.getvalue(), err.getvalue()

    def refused(self, text, why):
        rc, out, err = self.run_map(text)
        self.assertEqual(rc, 1, out + err)
        self.assertIn(why, err)

    def test_open_tickets_exit_3_and_are_listed(self):
        import json
        rc, out, _ = self.run_map(MAP)
        self.assertEqual(rc, 3)
        self.assertEqual(json.loads(out), {"open": ["T2", "T3"], "resolved": 1, "invalid": 0, "fog": 1})

    def test_no_open_ticket_exits_0(self):
        done = (MAP.replace("- T1: the report is JSON.", "- T1: the report is JSON.\n- T2: the parser is fast enough.")
                .replace("is fast enough\nStatus: open", "is fast enough\nStatus: resolved\nResolution: it parses 1 MB in 40 ms")
                .replace("T2 shows\nStatus: open", "T2 shows\nStatus: invalid"))
        rc, out, err = self.run_map(done)
        self.assertEqual(rc, 0, out + err)

    def test_the_map_has_no_dependency_graph(self):
        # Dorian's card, 2026-12-02: Blocked by, the frontier and the cycle check came out. A stray line isn't read.
        import json
        rc, out, err = self.run_map(MAP.replace("Type: task\n", "Type: task\nBlocked by: T9, T3\n"))
        self.assertEqual(rc, 3, out + err)
        self.assertNotIn("frontier", json.loads(out))

    def test_a_missing_section_is_refused(self):
        self.refused(MAP.replace("## Out of scope\n\n- A Jira mirror.\n\n", ""), "Out of scope")

    def test_an_unknown_type_is_refused(self):
        self.refused(MAP.replace("Type: task", "Type: dance"), "dance")

    def test_a_decision_naming_an_open_ticket_is_refused(self):
        self.refused(MAP.replace("- T1: the report is JSON.", "- T1: the report is JSON.\n- T2: fast."), "T2")

    def test_a_grilling_ticket_settled_by_no_one_is_refused(self):
        self.refused(MAP.replace("JSON (council line abc123)", "JSON, we just picked it"), "T1")


INTAKE = """# Intake: g1

## Grill

- Q1: Which format does the report use? Answer: JSON (council line abc123, DESIGN.md GO-099)
- Q2: Who may delete the old files? Answer: the lead, after the run (Dorian, DR-140)

## Swimlane

```mermaid
flowchart LR
  subgraph dorian [Dorian]
    A[Approves the goal]
  end
  subgraph lead [Lead]
    B[Runs the plan]
  end
  subgraph helpers [Helpers]
    C[Build items]
  end
  subgraph council [Council]
    D[Settles questions]
  end
  subgraph ci [GitHub/CI]
    E[Required checks]
  end
  A --> B --> C --> E
  B --> D
```

## Dorian's entries

- E1 (permission): the app can push and open pull requests. Checked: `agent_token.py permissions --repo o/r` returned contents write, pull_requests write. Status: clear.
- E2 (ruleset): main requires tests and goal-holdout, no agent bypass. Checked: `agent_token.py api GET repos/o/r/rules/branches/main` returned 4 required checks, no bypass. Status: clear.
- E3 (secret): GOAL_G1_HOLDOUT is set. Checked: `agent_token.py api GET repos/o/r/environments/goal-holdout/secrets` returned GOAL_G1_HOLDOUT. Status: done.
- E4 (merge): the goal pull request touches no CODEOWNERS path. Checked: `codeowners.py check` returned no owned path. Status: pre-approved.
"""


class GoalIntake(unittest.TestCase):
    """GO-030.3: goal_new.py intake checks INTAKE.md, writes nothing, and refuses an unchecked entry or no swimlane."""

    def setUp(self):
        self.d = tempfile.TemporaryDirectory()
        self.addCleanup(self.d.cleanup)
        self.g = Path(self.d.name, "goals", "g1")
        self.g.mkdir(parents=True)

    def run_intake(self, text):
        if text is not None:
            (self.g / "INTAKE.md").write_text(text)
        before = sorted(p.name for p in self.g.iterdir())
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            rc = gn.main(["intake", str(self.g)])
        self.assertEqual(sorted(p.name for p in self.g.iterdir()), before, "intake writes nothing")
        return rc, out.getvalue(), err.getvalue()

    def refused(self, text, why):
        rc, out, err = self.run_intake(text)
        self.assertEqual(rc, 1, out + err)
        self.assertIn(why, err)

    def test_a_goal_that_names_nothing_a_person_can_do_is_refused(self):
        """XE-092: three goals in a row reconciled billing exports while nobody could map a document."""
        goal = "# Goal\n\n## Outcome\n\nBilling exports reconcile to the cent.\n{}\n## Non-goals\n\n- None.\n"
        (self.g / "GOAL.md").write_text(goal.format(""))
        self.refused(INTAKE, "When it's done")
        (self.g / "GOAL.md").write_text(goal.format("\nWhen it's done, an analyst can map a whole document in one run.\n"))
        self.assertEqual(self.run_intake(INTAKE)[0], 0)

    def test_a_successor_is_let_through_only_with_its_roots_outcome(self):
        goal = "# Goal\n\n## Outcome\n\n{}\n\n## Non-goals\n\n- None.\n"
        root, self.g = self.g, self.g.with_name("g1--s1")
        self.g.mkdir()
        intake = INTAKE.replace(gn.goal_checks.secret_name("g1"), gn.goal_checks.secret_name("g1--s1"))
        (self.g / "GOAL.md").write_text(goal.format("Billing exports reconcile."))
        self.refused(intake, "When it's done")   # no root
        (root / "GOAL.md").write_text(goal.format("Billing exports reconcile to the cent."))
        self.refused(intake, "When it's done")   # another outcome
        (root / "GOAL.md").write_text(goal.format("Billing exports reconcile."))
        self.assertEqual(self.run_intake(intake)[0], 0)

    def test_a_settled_intake_exits_0_with_counts(self):
        import json
        rc, out, err = self.run_intake(INTAKE)
        self.assertEqual(rc, 0, out + err)
        self.assertEqual(json.loads(out), {"grill": 2, "entries": 4, "status": {"clear": 2, "done": 1, "pre-approved": 1}, "waiting": []})

    def test_no_open_question_is_one_none_line(self):
        rc, out, err = self.run_intake(INTAKE.replace(INTAKE[INTAKE.index("- Q1"):INTAKE.index("## Swimlane")],
                                                      "- none: the brief check returned no entries\n\n"))
        self.assertEqual(rc, 0, out + err)

    def test_no_intake_file_is_refused(self):
        self.refused(None, "INTAKE.md")

    def test_no_swimlane_is_refused(self):
        start, end = INTAKE.index("```mermaid"), INTAKE.index("## Dorian's entries")
        self.refused(INTAKE[:start] + "Drawn later.\n\n" + INTAKE[end:], "mermaid")

    def test_a_missing_lane_is_refused(self):
        self.refused(INTAKE.replace("  subgraph council [Council]\n    D[Settles questions]\n  end\n", ""), "Council")

    def test_an_unchecked_entry_is_refused(self):
        self.refused(INTAKE.replace("Checked: `agent_token.py permissions --repo o/r` returned contents write, pull_requests write. ", ""),
                     "E1")

    def test_a_blank_checked_command_is_refused(self):
        # review 2u0_valc F1: a command of spaces is no command to run again
        self.refused(INTAKE.replace("`agent_token.py permissions --repo o/r`", "`   `"), "E1")

    def test_one_subgraph_naming_every_lane_is_refused(self):
        # review 2u0_valc F2: five names in one subgraph are one lane, not five
        start, end = INTAKE.index("  subgraph dorian"), INTAKE.index("  A --> B")
        one = "  subgraph everyone [Dorian Lead Helpers Council GitHub/CI]\n    A[All of it]\n  end\n"
        self.refused(INTAKE[:start] + one + INTAKE[end:], "Swimlane")

    def test_an_open_entry_is_refused(self):
        self.refused(INTAKE.replace("returned GOAL_G1_HOLDOUT. Status: done.", "returned nothing. Status: open."), "open")

    def test_a_waiting_entry_exits_3_and_is_listed(self):
        # run 5, C1: a secret only Dorian can set waits; the check lists it instead of refusing it
        import json
        rc, out, err = self.run_intake(INTAKE.replace("returned GOAL_G1_HOLDOUT. Status: done.", "returned no such secret. Status: waiting."))
        self.assertEqual(rc, 3, out + err)
        self.assertEqual(json.loads(out)["waiting"], ["E3"])

    def test_a_none_line_beside_questions_is_refused(self):
        self.refused(INTAKE.replace("- Q1:", "- none: nothing open\n- Q1:"), "none")

    def test_a_pre_approved_secret_is_refused(self):
        # run 4, A3: a secret nobody set can't pass as pre-approved; only a merge entry may be
        self.refused(INTAKE.replace("returned GOAL_G1_HOLDOUT. Status: done.", "returned nothing. Status: pre-approved."), "E3")

    def test_no_ruleset_entry_is_refused(self):
        self.refused(INTAKE.replace("- E2 (ruleset)", "- E2 (merge)"), "ruleset")

    def test_no_holdout_secret_entry_is_refused(self):
        self.refused(INTAKE.replace("GOAL_G1_HOLDOUT", "SOME_OTHER_SECRET"), "GOAL_G1_HOLDOUT")

    def test_a_grill_line_settled_by_no_one_is_refused(self):
        self.refused(INTAKE.replace("(council line abc123, DESIGN.md GO-099)", "(we picked it, DESIGN.md GO-099)"), "Q1")


if __name__ == "__main__":
    unittest.main()
