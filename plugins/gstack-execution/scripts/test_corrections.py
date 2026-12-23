"""XE-060: corrections.py, run as a subprocess against temporary index, table and shared folder."""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

SCRIPT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "corrections.py")
HEADER = "# Corrections\n\n| rule | source | prose home | check | status |\n|---|---|---|---|---|\n"
ROW = '| Ship approved work | "First" (2026-12-01) | _shared-memory/feedback_ship.md | check.py | {status} |\n'


def run(*args):
    return subprocess.run([sys.executable, SCRIPT, *map(str, args)], capture_output=True, text=True)


class Fixture:
    def __init__(self, tmp, rows="", index="# Index\n- [Ship approved work](feedback_ship.md) First\n"):
        self.shared = Path(tmp, "_shared-memory")
        self.shared.mkdir()
        self.index = self.shared / "INDEX.md"
        self.index.write_text(index)
        (self.shared / "feedback_ship.md").write_text('---\nname: ship_approved_work\ndescription: First\n---\n\n## The rule\n\nDorian, 2026-12-01: "First"\n')
        self.table = Path(tmp, "corrections.md")
        self.table.write_text(HEADER + rows)

    def items(self, *items):
        p = Path(self.table.parent, "items.json")
        p.write_text(json.dumps(list(items)))
        return p

    def proposals(self, text):
        p = Path(self.table.parent, "proposals.txt")
        p.write_text(text)
        return p


class Propose(unittest.TestCase):
    def test_add_for_an_index_rule_with_no_row(self):
        with tempfile.TemporaryDirectory() as t:
            f = Fixture(t)
            r = run("propose", "--index", f.index, "--table", f.table)
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertEqual(r.stdout, 'add | Ship approved work | Dorian, 2026-12-01: "First" | _shared-memory/feedback_ship.md\n')

    def test_promote_build_and_nothing(self):
        with tempfile.TemporaryDirectory() as t:
            f = Fixture(t, rows=ROW.format(status="enforced"))
            self.assertEqual(run("propose", "--index", f.index, "--table", f.table).stdout, "")
            items = f.items({"rule": "Pull back after a push", "quote": "pull | back", "at": "2026-12-07"},
                            {"rule": " ship approved WORK ", "quote": "again", "at": "2026-12-07"},
                            {"rule": "Pull back after a push", "quote": "twice", "at": "2026-12-07"})
            r = run("propose", "--index", f.index, "--table", f.table, "--items", items)
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertEqual(r.stdout.splitlines(), [
                "promote | Pull back after a push | pull_back_after_a_push | pull \\| back (2026-12-07)",
                "promote | Pull back after a push | pull_back_after_a_push | twice (2026-12-07)",
                "build | ship approved WORK | enforced | _shared-memory/feedback_ship.md | again (2026-12-07)"])

    def test_rule_equality_unescapes_pipes_and_first_duplicate_row_wins(self):
        with tempfile.TemporaryDirectory() as t:
            f = Fixture(t, rows='| A \\| B | "x" (2026-12-01) | first.md | c1 | planned |\n| a \\| b | "y" (2026-12-02) | second.md | c2 | enforced |\n')
            items = f.items({"rule": "a | b", "quote": "q", "at": "2026-12-07"})
            r = run("propose", "--index", f.index, "--table", f.table, "--items", items)
            self.assertEqual(r.stdout.splitlines()[-1], "build | a \\| b | planned | first.md | q (2026-12-07)")

    def test_refusals(self):
        with tempfile.TemporaryDirectory() as t:
            f = Fixture(t, rows="| a | b | c | d |\n")
            r = run("propose", "--index", f.index, "--table", f.table)
            self.assertEqual((r.returncode, r.stdout, r.stderr), (2, "", "bad row 5\n"))
            f.table.write_text(HEADER)
            r = run("propose", "--index", f.index, "--table", f.table, "--items", f.items({"rule": "x", "quote": "y", "at": "2026-12-07\n"}))
            self.assertEqual((r.returncode, r.stderr), (2, "bad item 0\n"))
            r = run("propose", "--index", f.index, "--table", f.table, "--items", f.items({"rule": "x", "quote": "y"}))
            self.assertEqual((r.returncode, r.stderr), (2, "bad item 0\n"))
            r = run("propose", "--index", f.index, "--table", Path(t, "missing.md"))
            self.assertEqual(r.returncode, 2)
            self.assertTrue(r.stderr.startswith("cannot read "))


    def test_frontmatter_is_the_block_between_the_first_and_next_delimiter(self):
        # goal -7 (review 20261207-225233 F4): the first --- line anywhere, and no block without its closing line
        with tempfile.TemporaryDirectory() as t:
            f = Fixture(t, index="# Index\n- [Closed](feedback_closed.md) c\n- [Unclosed](feedback_unclosed.md) u\n",
                        rows="| Closed | c | _shared-memory/feedback_closed.md |  | prose-only |\n| Unclosed | u | _shared-memory/feedback_unclosed.md |  | prose-only |\n")
            (f.shared / "feedback_closed.md").write_text("preamble\n---\nname: Closed rule\ndescription: in\n---\nname: Outside\n")
            (f.shared / "feedback_unclosed.md").write_text("---\nname: Unclosed rule\ndescription: never\n")
            items = f.items({"rule": "Closed rule", "quote": "a", "at": "2026-12-07"}, {"rule": "Unclosed rule", "quote": "b", "at": "2026-12-07"},
                            {"rule": "Outside", "quote": "c", "at": "2026-12-07"})
            r = run("propose", "--index", f.index, "--table", f.table, "--items", items)
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertEqual([l for l in r.stdout.splitlines() if l.startswith("promote")],
                             ["promote | Unclosed rule | unclosed_rule | b (2026-12-07)", "promote | Outside | outside | c (2026-12-07)"])


    def test_an_empty_source_keeps_both_separators(self):
        # goal -8: `add | <rule> |  | <prose home>`, two spaces between the middle pipes, and apply reads four fields
        with tempfile.TemporaryDirectory() as t:
            f = Fixture(t, index="# Index\n- [Bare](feedback_bare.md) bare\n")
            (f.shared / "feedback_bare.md").write_text("No frontmatter and no dated line here.\n")
            r = run("propose", "--index", f.index, "--table", f.table)
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertEqual(r.stdout, "add | Bare |  | _shared-memory/feedback_bare.md\n")
            r = run("apply", "--table", f.table, "--shared", f.shared, "--proposals", f.proposals(r.stdout))
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertTrue(f.table.read_text().endswith("| Bare |  | _shared-memory/feedback_bare.md |  | prose-only |\n"))


class Apply(unittest.TestCase):
    def test_add_promote_and_build(self):
        with tempfile.TemporaryDirectory() as t:
            f = Fixture(t, rows=ROW.format(status="prose-only") + ROW.format(status="enforced").replace("Ship approved", "Enforced"))
            p = f.proposals("add | New — rule | src \\| x | _shared-memory/feedback_new.md\n"
                            "promote | Pull back | pull_back | pull \\| back (2026-12-07)\n"
                            "build | Ship approved work | ignored | ignored | again — now (2026-12-07)\n"
                            "build | Enforced work | ignored | ignored | still (2026-12-07)\n")
            r = run("apply", "--table", f.table, "--shared", f.shared, "--proposals", p)
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertEqual(r.stdout.splitlines(), [str(f.table), str(f.shared / "feedback_pull_back.md"), str(f.index)])
            table = f.table.read_text()
            self.assertIn('| Ship approved work | "First" (2026-12-01); again 2026-12-07: "again U+2014 now" | _shared-memory/feedback_ship.md | check.py | planned |\n', table)
            self.assertIn('again 2026-12-07: "still" | _shared-memory/feedback_ship.md | check.py | planned |\n', table)   # XE-079: its check missed this one
            self.assertIn("| New U+2014 rule | src \\| x | _shared-memory/feedback_new.md |  | prose-only |\n", table)
            self.assertTrue(table.endswith('| Pull back | "pull \\| back" (2026-12-07) | _shared-memory/feedback_pull_back.md |  | prose-only |\n'))
            self.assertNotIn("—", table)
            fb = (f.shared / "feedback_pull_back.md").read_text()
            self.assertTrue(fb.startswith("---\nname: pull_back\ndescription: pull | back\ntype: feedback\nscope: team-shared\nestablished: 2026-12-07\n---\n"))
            self.assertIn('Dorian, 2026-12-07: "pull | back"', fb)
            self.assertTrue(f.index.read_text().endswith("- [Pull back](feedback_pull_back.md) pull | back\n"))

    def test_backslash_pipe_quote_promotes_unchanged_and_the_cell_escapes_it(self):
        # goal -7 (review 20261207-225233 F1, F5): the promote path, not only the build path
        with tempfile.TemporaryDirectory() as t:
            f = Fixture(t)
            items = f.items({"rule": "Keep punctuation", "quote": "Keep A \\| B exactly", "at": "2026-12-07"})
            r = run("propose", "--index", f.index, "--table", f.table, "--items", items)
            self.assertEqual(r.returncode, 0, r.stderr)
            line = [l for l in r.stdout.splitlines() if l.startswith("promote")]
            self.assertEqual(line, ["promote | Keep punctuation | keep_punctuation | Keep A \\\\\\| B exactly (2026-12-07)"])
            r = run("apply", "--table", f.table, "--shared", f.shared, "--proposals", f.proposals(line[0] + "\n"))
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertIn('Dorian, 2026-12-07: "Keep A \\| B exactly"', (f.shared / "feedback_keep_punctuation.md").read_text())
            self.assertTrue(f.index.read_text().endswith("- [Keep punctuation](feedback_keep_punctuation.md) Keep A \\| B exactly\n"))
            self.assertTrue(f.table.read_text().endswith('| Keep punctuation | "Keep A \\\\| B exactly" (2026-12-07) | _shared-memory/feedback_keep_punctuation.md |  | prose-only |\n'))

    def test_crlf_lines_keep_their_bytes_and_paths_print_as_given(self):
        with tempfile.TemporaryDirectory() as t:
            f = Fixture(t, rows=ROW.format(status="prose-only"))
            f.table.write_bytes(f.table.read_text().replace("\n", "\r\n").encode())
            before = f.table.read_bytes()
            os.chdir(t)
            r = run("apply", "--table", "./corrections.md", "--shared", "./_shared-memory",
                    "--proposals", f.proposals("build | Ship approved work | a | b | now (2026-12-07)\npromote | New | new | q (2026-12-07)\n"))
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertEqual(r.stdout.splitlines(), ["./corrections.md", "./_shared-memory/feedback_new.md", "./_shared-memory/INDEX.md"])
            after = f.table.read_bytes()
            self.assertTrue(after.startswith(before.split(b"| Ship approved")[0]))
            self.assertIn(b'; again 2026-12-07: "now" | _shared-memory/feedback_ship.md | check.py | planned |\r\n', after)
            self.assertTrue(after.endswith(b'| New | "q" (2026-12-07) | _shared-memory/feedback_new.md |  | prose-only |\r\n'))
            self.assertNotIn(b"\n", after.replace(b"\r\n", b""))

    def test_goal_3_fixes(self):
        """Goal -3: LF appends after an unterminated last line, a verbatim source line with tabs, an em-dash
        rule round trip, a quote's own spaces, and a CRLF feedback file read without translation."""
        with tempfile.TemporaryDirectory() as t:
            f = Fixture(t, rows='| Keep U+2014 it | "First" (2026-12-01) | h.md | check.py | prose-only |\n')
            f.table.write_bytes(f.table.read_text().replace("\n", "\r\n").encode().rstrip(b"\r\n"))
            (f.shared / "feedback_ship.md").write_bytes(b"---\r\nname: ship_approved_work\r\ndescription: First\r\n---\r\n\r\n\tDorian, 2026-12-01: \"A \\| B\"  \t \r\n")
            f.index.write_text("# Index\n- [Ship approved work](feedback_ship.md) First\n")
            items = f.items({"rule": "Keep \u2014 it", "quote": "  spaced  ", "at": "2026-12-07"})
            r = run("propose", "--index", f.index, "--table", f.table, "--items", items)
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertEqual(r.stdout.splitlines(), [
                'add | Ship approved work | \tDorian, 2026-12-01: "A \\\\\\| B"  \t  | _shared-memory/feedback_ship.md',
                "build | Keep U+2014 it | prose-only | h.md |   spaced   (2026-12-07)"])
            p = f.proposals(r.stdout)
            r = run("apply", "--table", f.table, "--shared", f.shared, "--proposals", p)
            self.assertEqual(r.returncode, 0, r.stderr)
            b = f.table.read_bytes()
            self.assertIn(b'| Keep U+2014 it | "First" (2026-12-01); again 2026-12-07: "  spaced  " | h.md | check.py | planned |\n', b)
            # a proposal field written by apply gets its control characters rewritten to one space (the plan's rule)
            self.assertTrue(b.endswith(b'| Ship approved work |  Dorian, 2026-12-01: "A \\\\| B"     | _shared-memory/feedback_ship.md |  | prose-only |\n'), b[-200:])
            self.assertIn(b"status |\r\n", b)

    def test_goal_5_fixes(self):
        """Goal -5: only the terminator is stripped; backslash and pipe round-trip losslessly."""
        with tempfile.TemporaryDirectory() as t:
            f = Fixture(t, rows='| R | "x" (2026-12-01) | h.md | c | prose-only |\n')
            (f.shared / "feedback_ship.md").write_bytes(b'---\nname: ship_approved_work\n---\nDorian, 2026-12-01: "end"\r\r\n')
            f.index.write_text("# Index\n- [Ship approved work](feedback_ship.md) First\n")
            items = f.items({"rule": "R", "quote": "a \\| b \\ c", "at": "2026-12-07"})
            r = run("propose", "--index", f.index, "--table", f.table, "--items", items)
            # bytes, not text: universal newlines would turn the content CR into LF
            out = subprocess.run([sys.executable, SCRIPT, "propose", "--index", str(f.index), "--table", str(f.table), "--items", str(items)], capture_output=True).stdout.decode()
            self.assertEqual(out.split("\n")[:-1], [
                'add | Ship approved work | Dorian, 2026-12-01: "end"\r | _shared-memory/feedback_ship.md',
                "build | R | prose-only | h.md | a \\\\\\| b \\\\ c (2026-12-07)"])
            p = f.proposals(out)
            r = run("apply", "--table", f.table, "--shared", f.shared, "--proposals", p)
            self.assertEqual(r.returncode, 0, r.stderr)
            b = f.table.read_bytes()
            self.assertIn(b'; again 2026-12-07: "a \\\\| b \\ c" | h.md | c | planned |\n', b)
            # goal -6: the field's trailing content CR is one space, not dropped (review 20261207-215259 F1)
            self.assertTrue(b.endswith(b'| Ship approved work | Dorian, 2026-12-01: "end"  | _shared-memory/feedback_ship.md |  | prose-only |\n'), b[-120:])

    def test_each_control_character_becomes_one_space(self):
        with tempfile.TemporaryDirectory() as t:
            f = Fixture(t)
            items = f.items({"rule": "Tabs", "quote": "a\t\tb", "at": "2026-12-07"})
            r = run("propose", "--index", f.index, "--table", f.table, "--items", items)
            self.assertEqual(r.stdout.splitlines()[-1], "promote | Tabs | tabs | a  b (2026-12-07)")

    def test_exists_refusal_writes_nothing(self):
        with tempfile.TemporaryDirectory() as t:
            f = Fixture(t, rows=ROW.format(status="prose-only"))
            p = f.proposals("add | Fresh | s | h.md\npromote | Ship | ship | q (2026-12-07)\n")
            before = {p: p.read_bytes() for p in Path(t).rglob("*") if p.is_file()}
            r = run("apply", "--table", f.table, "--shared", f.shared, "--proposals", p)
            self.assertEqual((r.returncode, r.stdout, r.stderr), (2, "", f"exists {f.shared / 'feedback_ship.md'}\n"))
            self.assertEqual(before, {p: p.read_bytes() for p in Path(t).rglob("*") if p.is_file()})
            r = run("apply", "--table", f.table, "--shared", f.shared, "--proposals", f.proposals("build | Nope | a | b | c (2026-12-07)\n"))
            self.assertEqual((r.returncode, r.stderr), (2, "no row Nope\n"))
            r = run("apply", "--table", f.table, "--shared", f.shared, "--proposals", f.proposals("promote | x | y | no date\n"))
            self.assertEqual((r.returncode, r.stderr), (2, "bad proposal 1\n"))


class Replays(unittest.TestCase):
    """XE-080: a repeated correction is enforced only with a replay that failed before the fix and passes after."""
    TEST = ("import unittest\nfrom pathlib import Path\n"
            "class T(unittest.TestCase):\n"
            "    def test_miss(self):\n        self.assertEqual(Path(__file__).with_name('rule.txt').read_text(), 'fixed')\n"
            "    def test_always(self):\n        pass\n"
            "    def test_broken(self):\n        import no_such_module\n"
            "    @unittest.skip('no')\n    def test_skipped(self):\n        pass\n"
            "if __name__ == '__main__':\n    unittest.main()\n")

    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.repo = Path(t.name, "repo")
        self.repo.mkdir()
        self.git("init", "-q")
        self.old = self.commit("broken")
        (self.repo / "test_rule.py").write_text(self.TEST)
        self.new = self.commit("fixed")

    def git(self, *a):
        return subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.com", *a], cwd=self.repo,
                              capture_output=True, text=True, check=True).stdout.strip()

    def commit(self, text):
        (self.repo / "rule.txt").write_text(text)
        self.git("add", "-A")
        self.git("commit", "-qm", text)
        return self.git("rev-parse", "HEAD")

    def check(self, cell, status="enforced", source='"First" (2026-12-01); again 2026-12-07: "still"'):
        table = self.repo / "corrections.md"
        table.write_text(HEADER + f"| Ship | {source} | home.md | {cell} | {status} |\n")
        return run("replays", "--table", table, "--repo", self.repo)

    def replay(self, name="T.test_miss", sha=None):
        return f"check.py; replay: `test_rule.py::{name}` fails at `{sha or self.old}`"

    def test_a_replay_that_failed_before_and_passes_now_is_accepted(self):
        r = self.check(self.replay())
        self.assertEqual((r.returncode, r.stdout), (0, "replayed 1, open 0\n"), r.stderr)
        self.assertEqual(self.git("worktree", "list").count("\n"), 0, "the old copy is cleaned up")

    def test_a_repeated_enforced_rule_without_a_replay_is_refused(self):
        r = self.check("check.py")
        self.assertEqual(r.returncode, 2)
        self.assertIn("Ship: repeated and enforced, but names no replay", r.stderr)

    def test_a_repeated_rule_not_yet_fixed_is_counted_open(self):
        r = self.check("", status="planned")
        self.assertEqual((r.returncode, r.stdout), (0, "open: Ship\nreplayed 0, open 1\n"), r.stderr)

    def test_a_rule_given_once_needs_no_replay(self):
        r = self.check("check.py", source='"First" (2026-12-01)')
        self.assertEqual((r.returncode, r.stdout), (0, "replayed 0, open 0\n"), r.stderr)

    def test_a_replay_that_proves_nothing_is_refused(self):
        for name, sha, why in (("T.test_always", None, "passes on the old version"),
                               ("T.test_broken", None, "does not pass now"),
                               ("T.test_skipped", None, "does not pass now"),
                               ("T.test_missing", None, "does not pass now"),
                               ("T.test_miss", self.new, "passes on the old version"),
                               ("T.test_miss", "0" * 40, "is not in this branch's history")):
            with self.subTest(name=name, sha=sha):
                r = self.check(self.replay(name, sha))
                self.assertEqual(r.returncode, 2)
                self.assertIn(why, r.stderr)

    def test_an_old_version_that_only_crashes_is_not_a_failure(self):
        (self.repo / "test_rule.py").write_text(self.TEST.replace("import no_such_module", "import helper_added_later"))
        (self.repo / "helper_added_later.py").write_text("")
        self.commit("fixed")
        r = self.check(self.replay("T.test_broken"))
        self.assertEqual(r.returncode, 2)
        self.assertIn("crashes on the old version", r.stderr)

    def test_a_malformed_replay_is_refused_not_ignored(self):
        r = self.check("check.py; replay: test_rule.py")
        self.assertEqual(r.returncode, 2)
        self.assertIn("unreadable replay", r.stderr)

    def test_a_relative_repo_path_is_accepted(self):
        table = self.repo / "corrections.md"
        self.check(self.replay())
        r = subprocess.run([sys.executable, SCRIPT, "replays", "--table", table, "--repo", self.repo.name],
                           cwd=self.repo.parent, capture_output=True, text=True)
        self.assertEqual((r.returncode, r.stdout), (0, "replayed 1, open 0\n"), r.stderr)

    def test_a_link_in_the_old_version_is_refused_and_its_target_kept(self):
        outside = self.repo.parent / "outside"
        outside.mkdir()
        (outside / "test_rule.py").write_text("keep me")
        for link, to, file in (("test_rule.py", outside / "test_rule.py", "test_rule.py"),
                               ("sub", outside, "sub/test_rule.py")):
            with self.subTest(link=link):
                at = self.repo / link
                at.unlink(missing_ok=True)
                at.symlink_to(to)
                old = self.commit("broken")
                at.unlink()
                (self.repo / file).parent.mkdir(exist_ok=True)
                (self.repo / file).write_text(self.TEST)
                (self.repo / file).with_name("rule.txt").write_text("fixed")
                self.commit("fixed")
                r = self.check(f"replay: `{file}::T.test_miss` fails at `{old}`")
                self.assertEqual((outside / "test_rule.py").read_text(), "keep me")
                self.assertEqual(r.returncode, 2, r.stderr)
                self.assertIn("is a link", r.stderr)

    def test_a_replay_outside_the_repository_is_refused_before_it_runs(self):
        out = self.repo.parent / "test_rule.py"
        out.write_text(self.TEST + "\nopen(__file__ + '.ran', 'w')\n")
        (self.repo.parent / "rule.txt").write_text("fixed")
        for file in ("../test_rule.py", out, self.repo / "test_rule.py"):
            with self.subTest(file=file):
                r = self.check(f"replay: `{file}::T.test_miss` fails at `{self.old}`")
                self.assertEqual(r.returncode, 2)
                self.assertIn("is a link or outside the repository", r.stderr)
                self.assertFalse(Path(f"{out}.ran").exists())

    def test_an_old_version_killed_after_it_reports_a_failure_is_not_a_failure(self):
        (self.repo / "test_rule.py").write_text(
            "import atexit, os\nfrom pathlib import Path\nif Path(__file__).with_name('rule.txt').read_text() != 'fixed':\n"
            "    atexit.register(os.abort)\n" + self.TEST)
        self.commit("fixed")
        r = self.check(self.replay())
        self.assertEqual(r.returncode, 2)
        self.assertIn("crashes on the old version", r.stderr)

    def test_a_path_that_was_a_folder_is_refused_without_a_crash(self):
        (self.repo / "test_x.py").mkdir()
        (self.repo / "test_x.py/__main__.py").write_text(self.TEST)  # what python would run instead of the test
        (self.repo / "test_x.py/rule.txt").write_text("broken")
        old = self.commit("broken")
        shutil.rmtree(self.repo / "test_x.py")
        (self.repo / "test_x.py").write_text(self.TEST)
        self.commit("fixed")
        r = self.check(f"replay: `test_x.py::T.test_miss` fails at `{old}`")
        self.assertEqual(r.returncode, 2)
        self.assertIn("is not a file at", r.stderr)

    def test_a_replay_that_hangs_proves_nothing(self):
        (self.repo / "test_rule.py").write_text(self.TEST.replace("import no_such_module", "import time; time.sleep(60)"))
        sys.path.insert(0, os.path.dirname(SCRIPT))
        import corrections
        with mock.patch.object(corrections, "TIMEOUT", 1, create=True):
            self.assertEqual(corrections.run_one(self.repo, "test_rule.py", "T.test_broken"), "other")

    def test_this_repositorys_own_table(self):
        root = Path(SCRIPT).parents[3]
        r = run("replays", "--table", root / "docs" / "corrections.md", "--repo", root)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertNotIn("replayed 0,", r.stdout)


if __name__ == "__main__":
    unittest.main()
