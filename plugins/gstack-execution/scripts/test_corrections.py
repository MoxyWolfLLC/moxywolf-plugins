"""XE-060: corrections.py, run as a subprocess against temporary index, table and shared folder."""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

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
            self.assertIn('again 2026-12-07: "still" | _shared-memory/feedback_ship.md | check.py | enforced |\n', table)
            self.assertIn("| New U+2014 rule | src \\| x | _shared-memory/feedback_new.md |  | prose-only |\n", table)
            self.assertTrue(table.endswith('| Pull back | "pull \\| back" (2026-12-07) | _shared-memory/feedback_pull_back.md |  | prose-only |\n'))
            self.assertNotIn("—", table)
            fb = (f.shared / "feedback_pull_back.md").read_text()
            self.assertTrue(fb.startswith("---\nname: pull_back\ndescription: pull | back\ntype: feedback\nscope: team-shared\nestablished: 2026-12-07\n---\n"))
            self.assertIn('Dorian, 2026-12-07: "pull | back"', fb)
            self.assertTrue(f.index.read_text().endswith("- [Pull back](feedback_pull_back.md) pull | back\n"))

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


if __name__ == "__main__":
    unittest.main()
