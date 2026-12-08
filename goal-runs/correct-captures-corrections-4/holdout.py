import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


CLI = "plugins/gstack-execution/scripts/corrections.py"
HOOK = "plugins/gstack-execution/scripts/pstack_hooks.py"
DATE = "2026-12-07"
HEADER = (
    "| rule | source | prose home | check | status |\n"
    "| --- | --- | --- | --- | --- |\n"
)


class Holdout(unittest.TestCase):
    def setUp(self):
        self.candidate = os.environ["GOAL_CANDIDATE"]
        temporary = tempfile.TemporaryDirectory(prefix="correct-holdout-")
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.shared = self.root / "shared"
        self.shared.mkdir()
        self.index = self.shared / "INDEX.md"
        self.table = self.root / "corrections.md"
        self.items = self.root / "items.json"
        self.proposals = self.root / "proposals.txt"
        self.index.write_bytes(b"# index\n")
        self.table.write_bytes(HEADER.encode("utf-8"))
        self.env = os.environ.copy()
        for key, folder in (
            ("HOME", "home"),
            ("USERPROFILE", "home"),
            ("GSTACK_HISTORY_DIR", "history"),
            ("CLAUDE_PLUGIN_DATA", "plugin-data"),
            ("TMPDIR", "tmp"),
            ("TMP", "tmp"),
            ("TEMP", "tmp"),
        ):
            path = self.root / folder
            path.mkdir(exist_ok=True)
            self.env[key] = str(path)
        self.env["PYTHONDONTWRITEBYTECODE"] = "1"
        self.env["PYTHONIOENCODING"] = "utf-8"

    def run_program(self, script, *arguments, stdin=None, env=None):
        result = subprocess.run(
            [sys.executable, script, *map(str, arguments)],
            cwd=self.candidate,
            env=self.env if env is None else env,
            input=None if stdin is None else stdin.encode("utf-8"),
            capture_output=True,
            timeout=120,
        )
        return (
            result.returncode,
            result.stdout.decode("utf-8"),
            result.stderr.decode("utf-8"),
        )

    def propose_args(self):
        return (
            "propose",
            "--index", self.index,
            "--table", self.table,
            "--items", self.items,
        )

    def apply_args(self):
        return (
            "apply",
            "--table", self.table,
            "--shared", self.shared,
            "--proposals", self.proposals,
        )

    def snapshot(self):
        return {
            str(path.relative_to(self.root)): path.read_bytes()
            for path in self.root.rglob("*")
            if path.is_file()
        }

    def assert_refused(self, arguments, message):
        before = self.snapshot()
        self.assertEqual(
            self.run_program(CLI, *arguments),
            (2, "", message + "\n"),
        )
        self.assertEqual(self.snapshot(), before)

    def test_hook_matching_deduplication_fallbacks_and_error_stream(self):
        inbox = self.root / "history" / "corrections-inbox.jsonl"
        prefix = b'[]\nnull\n42\n"not an object"\n'
        inbox.write_bytes(prefix)
        expected = []

        def send(prompt, session="holdout", env=None):
            return self.run_program(
                HOOK,
                "prompt",
                stdin=json.dumps({
                    "prompt": prompt,
                    "session_id": session,
                    "cwd": str(self.root),
                }),
                env=env,
            )

        prompts = [
            "prefix [CoRrEcTiOn] preserve these words",
            "\v\f\u2003/correct\tresume the GO-030 goal",
            "/correct",
            "WHAT PART OF" + " " + "x" * 118 + "\n" + "DID YOU MISS?",
            "What part of this don't you get?",
            "What part of this don\u2019t you get?",
            "What part of this dont you get?",
            "Stop that.",
            "Stop asking.",
            "Stop stopping.",
            "I\u2019ve already approved.",
            "Ive approved.",
            "I have approved.",
            "Why would you discard that?",
            "You need to preserve the quote.",
            "Again?\t\n",
            "BULLSHIT.",
        ]
        for prompt in prompts:
            with self.subTest(prompt=prompt):
                self.assertEqual(send(prompt), (0, "", ""))
                expected.append((prompt[:500], "holdout"))

        long_prompt = "[correction] " + "x" * 600
        self.assertEqual(send(long_prompt), (0, "", ""))
        expected.append((long_prompt[:500], "holdout"))
        self.assertEqual(send(long_prompt + "different suffix"), (0, "", ""))
        self.assertEqual(send(long_prompt, "other-session"), (0, "", ""))
        expected.append((long_prompt[:500], "other-session"))

        before = inbox.read_bytes()
        for prompt in (
            "/corrections are due",
            "how's it going?",
            "what's going on?",
            "We ready to close this?",
        ):
            with self.subTest(plain=prompt):
                self.assertEqual(send(prompt), (0, "", ""))
                self.assertEqual(inbox.read_bytes(), before)

        self.assertTrue(before.startswith(prefix))
        records = [
            json.loads(line)
            for line in before[len(prefix):].decode("utf-8").split("\n")
            if line
        ]
        self.assertEqual(len(records), len(expected))
        for record, (text, session) in zip(records, expected):
            self.assertEqual(set(record), {"at", "session", "cwd", "text"})
            self.assertEqual(record["text"], text)
            self.assertEqual(record["session"], session)
            self.assertEqual(record["cwd"], str(self.root))
            self.assertRegex(
                record["at"],
                r"\A\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z\Z",
            )
        self.assertFalse(
            (self.root / "plugin-data" / "corrections-inbox.jsonl").exists()
        )

        for use_plugin_data in (True, False):
            with self.subTest(use_plugin_data=use_plugin_data):
                env = self.env.copy()
                env.pop("GSTACK_HISTORY_DIR", None)
                if use_plugin_data:
                    folder = self.root / "plugin-data"
                else:
                    env.pop("CLAUDE_PLUGIN_DATA", None)
                    folder = self.root / "home" / ".gstack"
                prompt = "/correct resume the GO-030 goal"
                self.assertEqual(send(prompt, env=env), (0, "", ""))
                fallback = folder / "corrections-inbox.jsonl"
                lines = fallback.read_bytes().decode("utf-8").split("\n")
                self.assertEqual(len(lines), 2)
                self.assertEqual(json.loads(lines[0])["text"], prompt)
                self.assertEqual(lines[1], "")

        blocked = self.root / "not-a-directory"
        blocked.write_bytes(b"keep")
        env = self.env.copy()
        env["GSTACK_HISTORY_DIR"] = str(blocked)
        before = self.snapshot()
        code, stdout, stderr = send("[correction] cannot append here", env=env)
        self.assertEqual(code, 0)
        self.assertEqual(stdout, "")
        self.assertTrue(stderr)
        self.assertEqual(self.snapshot(), before)

    def test_propose_order_exact_equality_and_verbatim_feedback_sources(self):
        self.table.write_bytes((
            HEADER
            + "| Route \\| U+2014 | first | home\\|one.md | check | enforced |\r\n"
            + "| ROUTE \\| U+2014 | second | wrong.md | other | planned |\r\n"
            + "| Keep  gap | seed | gap.md | verify | prose-only |\r\n"
            + "| Straße | seed | german.md | verify | prose-only |\r\n"
            + "| : | : | : | : | : |\r\n"
        ).encode("utf-8"))
        self.index.write_bytes((
            "# index\r\n"
            "- [Dated source](feedback_dated.md) summary\r\n"
            "- [Fallback title](feedback_fallback.md) summary\r\n"
            "- [Unreadable](feedback_missing.md) summary\r\n"
            "- [Route | \u2014](feedback_route.md) summary\r\n"
        ).encode("utf-8"))
        source = '\tDorian, 2026-12-05: "left\rright\v\t\t\u2014"  '
        (self.shared / "feedback_dated.md").write_bytes((
            "---\r\n"
            "name: alias_name\r\n"
            "description: unused\r\n"
            "---\r\n"
            + source
            + '\r\nDorian, 2026-12-06: "not the first quote"\r\n'
        ).encode("utf-8"))
        (self.shared / "feedback_fallback.md").write_bytes(
            b"---\r\n"
            b"name: another_alias\r\n"
            b"description: 'fallback\twith\ra lone CR'\r\n"
            b"---\r\n"
        )
        items = [
            {"rule": " route | \u2014 ", "quote": "repeat", "at": DATE},
            {"rule": "Zebra", "quote": "  Zebra | \u2014  ", "at": DATE},
            {"rule": "Fallback title", "quote": "already indexed", "at": DATE},
            {"rule": "ALIAS_NAME", "quote": "frontmatter match", "at": DATE},
            {"rule": "Keep\t\tgap", "quote": "distinct raw rule", "at": DATE},
            {"rule": "STRASSE", "quote": "lower is not casefold", "at": DATE},
            {"rule": ":", "quote": "colon cells are a row", "at": DATE},
        ]
        self.items.write_bytes(json.dumps(items, ensure_ascii=False).encode("utf-8"))
        before = self.snapshot()
        expected = (
            'add | Dated source | \tDorian, 2026-12-05: '
            '"left\rright\v\t\tU+2014"   | _shared-memory/feedback_dated.md\n'
            "add | Fallback title | fallback\twith\ra lone CR | "
            "_shared-memory/feedback_fallback.md\n"
            "add | Unreadable |  | _shared-memory/feedback_missing.md\n"
            "promote | Zebra | zebra |   Zebra \\| U+2014   (2026-12-07)\n"
            "promote | Keep  gap | keep_gap | distinct raw rule (2026-12-07)\n"
            "promote | STRASSE | strasse | lower is not casefold (2026-12-07)\n"
            "build | route \\| U+2014 | enforced | home\\|one.md | "
            "repeat (2026-12-07)\n"
            "build | : | : | : | colon cells are a row (2026-12-07)\n"
        )
        self.assertEqual(
            self.run_program(CLI, *self.propose_args()),
            (0, expected, ""),
        )
        self.assertEqual(self.snapshot(), before)

    def test_apply_preserves_cells_and_paths_and_accumulates_builds(self):
        row = (
            "| Route \\| U+2014 | old\rsource | home\\|one.md | "
            "run\\|check | enforced |\r\n"
        )
        duplicate = (
            "| ROUTE \\| U+2014 | untouched \u2014 | other.md | "
            "other-check | prose-only |\r\n"
        )
        tail = "Trailing\rtext  \r\n"
        original = (
            "# keep\r\n" + HEADER.replace("\n", "\r\n") + row + duplicate + tail
        )
        self.table.write_bytes(original.encode("utf-8"))
        self.index.write_bytes(b"# index\r\n")
        quote = "  A\t\tB\x00\x7f\u0085\u2014 | C  "
        self.proposals.write_bytes((
            "\n"
            f"promote | New | new | {quote.replace('|', chr(92) + '|')} ({DATE})\n"
            "build | route \\| \u2014 | planned | ignored.md |  one  (2026-12-07)\n"
            "build | ROUTE \\| U+2014 | prose-only | ignored-again.md | "
            "two\t\t\\|more (2026-12-08)\n"
            "add | Extra\x00\t rule | x\t\t\u2014 \\| y | extra\u2014.md\n"
        ).encode("utf-8"))
        shared_arg = str(self.root) + "/./shared"
        table_arg = str(self.root) + "/./corrections.md"
        before = self.snapshot()
        self.assertEqual(
            self.run_program(
                CLI, "apply",
                "--table", table_arg,
                "--shared", shared_arg,
                "--proposals", self.proposals,
            ),
            (
                0,
                f"{shared_arg}/feedback_new.md\n{shared_arg}/INDEX.md\n{table_arg}\n",
                "",
            ),
        )
        cleaned_quote = "  A  B  \u0085U+2014 | C  "
        feedback = (
            "---\n"
            "name: new\n"
            f"description: {cleaned_quote}\n"
            "type: feedback\n"
            "scope: team-shared\n"
            "established: 2026-12-07\n"
            "---\n\n"
            "## The rule\n\n"
            f'Dorian, 2026-12-07: "{cleaned_quote}"\n\n'
            "## Why\n\n"
            "Dorian corrected this once; a second time makes it a build (XE-051).\n\n"
            "## Enforcement\n\n"
            "None.\n"
        )
        edited = (
            '| Route \\| U+2014 | old\rsource; again 2026-12-07: " one "; '
            'again 2026-12-08: "two  \\|more" | home\\|one.md | '
            "run\\|check | enforced |\r\n"
        )
        expected_table = (
            original.replace(row, edited, 1)
            + '| New | "  A  B  \u0085U+2014 \\| C  " (2026-12-07) | '
            "_shared-memory/feedback_new.md |  | prose-only |\r\n"
            "| Extra   rule | x  U+2014 \\| y | extraU+2014.md |  | prose-only |\r\n"
        )
        expected_files = dict(before)
        expected_files["corrections.md"] = expected_table.encode("utf-8")
        expected_files["shared/INDEX.md"] = (
            "# index\r\n"
            f"- [New](feedback_new.md) {cleaned_quote}\r\n"
        ).encode("utf-8")
        expected_files["shared/feedback_new.md"] = feedback.encode("utf-8")
        self.assertEqual(self.snapshot(), expected_files)

    def test_propose_validation_is_silent_on_stdout_and_never_writes(self):
        self.index.write_bytes(b"- [Pending](feedback_pending.md) summary\n")
        good = {"rule": "Valid new rule", "quote": "valid", "at": DATE}
        bad_items = [
            {},
            None,
            {"rule": "", "quote": "quote", "at": DATE},
            {"rule": "\t \r", "quote": "quote", "at": DATE},
            {"rule": 7, "quote": "quote", "at": DATE},
            {"rule": "Rule", "quote": "", "at": DATE},
            {"rule": "Rule", "quote": "\t \n", "at": DATE},
            {"rule": "Rule", "quote": [], "at": DATE},
            {"rule": "Rule", "quote": "quote"},
            {"rule": "Rule", "quote": "quote", "at": DATE + "\n"},
            {"rule": "Rule", "quote": "quote", "at": DATE + "\r"},
            {"rule": "Rule", "quote": "quote", "at": "2026-1-07"},
            {"rule": "Rule", "quote": "quote", "at": 20261207},
            {"rule": "\u2014", "quote": "empty ASCII slug", "at": DATE},
        ]
        for item in bad_items:
            with self.subTest(item=item):
                self.items.write_bytes(json.dumps([good, item]).encode("utf-8"))
                self.assert_refused(self.propose_args(), "bad item 1")

        self.items.write_bytes(b"[]")
        for row in (
            "| a | b | c | d |\n",
            "| :--- | --- | --- | --- |\n",
            "| a | b | c | d | e | f |\n",
        ):
            with self.subTest(row=row):
                self.table.write_bytes(("# heading\n" + HEADER + row).encode("utf-8"))
                self.assert_refused(self.propose_args(), "bad row 4")
        self.table.write_bytes(HEADER.encode("utf-8"))

        for path in (self.index, self.table, self.items):
            saved = path.read_bytes()
            for contents in (None, b"\xff"):
                with self.subTest(path=path.name, contents=contents):
                    if contents is None:
                        path.unlink()
                    else:
                        path.write_bytes(contents)
                    self.assert_refused(self.propose_args(), f"cannot read {path}")
                    path.write_bytes(saved)

        self.items.write_bytes(b"[not valid JSON]")
        self.assert_refused(self.propose_args(), f"cannot read {self.items}")

    def test_apply_validates_the_entire_batch_before_any_write(self):
        self.table.write_bytes((
            HEADER + "| Existing | old | existing.md | keep-check | prose-only |\n"
        ).encode("utf-8"))
        occupied = self.shared / "feedback_occupied.md"
        occupied.write_bytes(b"Never overwrite.\r\n")
        first = "promote | Fresh | fresh | first (2026-12-07)\n"
        bad_lines = [
            (
                "promote | Collision | occupied | second (2026-12-07)\n",
                f"exists {occupied}",
            ),
            (
                "promote | Another | fresh | second (2026-12-07)\n",
                f"exists {self.shared / 'feedback_fresh.md'}",
            ),
            (
                "build | Absent | planned | ignored.md | second (2026-12-07)\n",
                "no row Absent",
            ),
            ("status | Existing | planned\n", "bad proposal 2"),
            ("add | Too few | fields\n", "bad proposal 2"),
            ("add | Too many | fields | home.md | extra\n", "bad proposal 2"),
            (
                "promote | Extra | extra | quote (2026-12-07) | extra\n",
                "bad proposal 2",
            ),
            (
                "build | Existing | planned | ignored.md\n",
                "bad proposal 2",
            ),
            (
                "build | Existing | planned | ignored.md | quote\n",
                "bad proposal 2",
            ),
            (
                "promote | Extra | extra | quote (2026-12-07) trailing\n",
                "bad proposal 2",
            ),
            (
                "promote | Extra | extra | quote (2026-1-07)\n",
                "bad proposal 2",
            ),
            ("promote |  | empty | quote (2026-12-07)\n", "bad proposal 2"),
            ("promote | Empty slug |  | quote (2026-12-07)\n", "bad proposal 2"),
        ]
        for line, message in bad_lines:
            with self.subTest(line=line):
                self.proposals.write_bytes((first + line).encode("utf-8"))
                self.assert_refused(self.apply_args(), message)

        self.proposals.write_bytes(first.encode("utf-8"))
        for path in (self.table, self.index, self.proposals):
            saved = path.read_bytes()
            for contents in (None, b"\xff"):
                with self.subTest(path=path.name, contents=contents):
                    if contents is None:
                        path.unlink()
                    else:
                        path.write_bytes(contents)
                    self.assert_refused(self.apply_args(), f"cannot read {path}")
                    path.write_bytes(saved)

        original_table = self.table.read_bytes()
        self.table.write_bytes(
            HEADER.encode("utf-8") + b"| exactly | four | cells | here |\n"
        )
        self.assert_refused(self.apply_args(), "bad row 3")
        self.table.write_bytes(original_table)

        self.index.unlink()
        self.proposals.write_bytes(
            b"build | Existing | enforced | ignored.md | again (2026-12-07)\n"
        )
        before = self.snapshot()
        self.assertEqual(
            self.run_program(CLI, *self.apply_args()),
            (0, f"{self.table}\n", ""),
        )
        expected = dict(before)
        expected["corrections.md"] = (
            HEADER
            + '| Existing | old; again 2026-12-07: "again" | '
            "existing.md | keep-check | planned |\n"
        ).encode("utf-8")
        self.assertEqual(self.snapshot(), expected)


if __name__ == "__main__":
    unittest.main()
