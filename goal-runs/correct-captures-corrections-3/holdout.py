"""Black-box holdout draft; not executed against a candidate in this session."""

import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


SCRIPT = "plugins/gstack-execution/scripts/corrections.py"
HOOK = "plugins/gstack-execution/scripts/pstack_hooks.py"
HEADER = (
    "| rule | source | prose home | check | status |\n"
    "| --- | --- | --- | --- | --- |\n"
)
DATE = "2026-12-07"


class Holdout(unittest.TestCase):
    def setUp(self):
        self.candidate = os.path.abspath(os.environ["GOAL_CANDIDATE"])
        temporary = tempfile.TemporaryDirectory(prefix="correct-holdout-")
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.shared = self.root / "shared"
        self.shared.mkdir()
        self.index = self.shared / "INDEX.md"
        self.index.write_bytes(b"# Shared memory\n")
        self.table = self.root / "corrections.md"
        self.table.write_bytes(HEADER.encode("utf-8"))
        self.items = self.root / "items.json"
        self.proposals = self.root / "proposals.txt"
        self.history = self.root / "history"
        self.history.mkdir()
        self.home = self.root / "home"
        self.home.mkdir()
        self.plugin_data = self.root / "plugin-data"
        self.plugin_data.mkdir()
        self.env = os.environ.copy()
        self.env.update(
            HOME=str(self.home),
            GSTACK_HISTORY_DIR=str(self.history),
            CLAUDE_PLUGIN_DATA=str(self.plugin_data),
            GSTACK_PSTACK_HOOKS="on",
            PYTHONDONTWRITEBYTECODE="1",
            PYTHONIOENCODING="utf-8",
        )

    def run_program(self, script, *arguments, stdin=None, env=None):
        return subprocess.run(
            [sys.executable, script, *map(str, arguments)],
            cwd=self.candidate,
            env=self.env if env is None else env,
            input=stdin,
            capture_output=True,
            timeout=120,
        )

    def snapshot(self):
        return {
            str(path.relative_to(self.root)): path.read_bytes()
            for path in self.root.rglob("*")
            if path.is_file()
        }

    def assert_result(self, result, code=0, stdout=b"", stderr=b""):
        self.assertEqual(
            (result.returncode, result.stdout, result.stderr),
            (code, stdout, stderr),
        )

    def propose(self, items=None):
        arguments = ["propose", "--index", self.index, "--table", self.table]
        if items is not None:
            self.items.write_bytes(
                json.dumps(items, ensure_ascii=False).encode("utf-8")
            )
            arguments.extend(["--items", self.items])
        before = self.snapshot()
        result = self.run_program(SCRIPT, *arguments)
        self.assertEqual(self.snapshot(), before, "propose wrote a file")
        return result

    def apply(self, proposals, table=None, shared=None):
        if isinstance(proposals, str):
            proposals = proposals.encode("utf-8")
        self.proposals.write_bytes(proposals)
        return self.run_program(
            SCRIPT,
            "apply",
            "--table",
            self.table if table is None else table,
            "--shared",
            self.shared if shared is None else shared,
            "--proposals",
            self.proposals,
        )

    def test_hook_boundaries_deduplication_fallbacks_and_exception_stream(self):
        inbox = self.history / "corrections-inbox.jsonl"
        seed = b'not-json\n[]\nnull\n"not an object"\n'
        inbox.write_bytes(seed)
        expected = []

        def send(text, session, logged, env=None, target=inbox):
            before = target.read_bytes() if target.exists() else b""
            result = self.run_program(
                HOOK,
                "prompt",
                stdin=json.dumps(
                    {
                        "prompt": text,
                        "session_id": session,
                        "cwd": str(self.root),
                    }
                ).encode("utf-8"),
                env=env,
            )
            self.assert_result(result)
            after = target.read_bytes() if target.exists() else b""
            if not logged:
                self.assertEqual(after, before)
                return
            self.assertTrue(after.startswith(before))
            appended = after[len(before):]
            self.assertTrue(appended.endswith(b"\n"))
            self.assertEqual(appended.count(b"\n"), 1)
            record = json.loads(appended)
            self.assertEqual(set(record), {"at", "session", "cwd", "text"})
            self.assertEqual(record["session"], session)
            self.assertEqual(record["cwd"], str(self.root))
            self.assertEqual(record["text"], text[:500])
            self.assertRegex(
                record["at"],
                r"\A\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z\Z",
            )
            expected.append(record)

        positives = [
            "\t\n/CoRrEcT",
            "\v/correct\tresume the GO-030 goal",
            "Please retain [CoRrEcTiOn] exactly.",
            "WHAT PART OF" + "\n" * 120 + "DID YOU MISS",
            "what part of x don’t you get",
            "what part of x dont you get",
            "STOP THAT now.",
            "stop asking.",
            "stop stopping.",
            "I’ve already approved it.",
            "Ive approved it.",
            "I have already approved it.",
            "I approved it.",
            "why would you do that?",
            "why are you waiting?",
            "you need to retain this.",
            "BULLSHIT.",
            "again?\t\n",
        ]
        for number, text in enumerate(positives):
            with self.subTest(prompt=text):
                send(text, "positive-" + str(number), True)

        negatives = [
            "/corrections are due",
            "/correctly",
            "prefix /correct",
            "again? later",
            "again ?",
            "notagain?",
            "bullshitty",
            "you need today",
            "stop  asking",
            "why\tdo you",
            "what part of" + " " * 121 + "did you miss",
            "how's it going?",
            "what's going on?",
            "We ready to close this?",
        ]
        for number, text in enumerate(negatives):
            with self.subTest(prompt=text):
                send(text, "negative-" + str(number), False)

        resume = "/correct resume the GO-030 goal"
        send(resume, "repeat", True)
        send(resume, "repeat", False)
        send(resume, "other-session", True)
        long_prompt = "[correction] " + "x" * 600
        send(long_prompt + "first", "truncated", True)
        send(long_prompt + "second", "truncated", False)
        send(long_prompt + "second", "truncated-other", True)

        records = [
            json.loads(line)
            for line in inbox.read_bytes()[len(seed):].split(b"\n")
            if line
        ]
        self.assertEqual(records, expected)
        self.assertFalse(
            (self.plugin_data / "corrections-inbox.jsonl").exists()
        )

        fallback_env = self.env.copy()
        fallback_env.pop("GSTACK_HISTORY_DIR")
        send(
            "[correction] plugin fallback",
            "plugin",
            True,
            env=fallback_env,
            target=self.plugin_data / "corrections-inbox.jsonl",
        )
        fallback_env.pop("CLAUDE_PLUGIN_DATA")
        send(
            "[correction] home fallback",
            "home",
            True,
            env=fallback_env,
            target=self.home / ".gstack" / "corrections-inbox.jsonl",
        )

        obstruction = self.root / "not-a-directory"
        obstruction.write_bytes(b"retain me")
        broken_env = self.env.copy()
        broken_env["GSTACK_HISTORY_DIR"] = str(obstruction)
        result = self.run_program(
            HOOK,
            "prompt",
            stdin=json.dumps(
                {
                    "prompt": "[correction] cannot append here",
                    "session_id": "broken-inbox",
                    "cwd": str(self.root),
                }
            ).encode("utf-8"),
            env=broken_env,
        )
        self.assertEqual(result.returncode, 0)
        self.assertEqual(result.stdout, b"")
        self.assertTrue(result.stderr, "hook exceptions belong on stderr")
        self.assertEqual(obstruction.read_bytes(), b"retain me")

    def test_propose_order_identity_frontmatter_and_verbatim_sources(self):
        self.table.write_bytes(
            (
                HEADER
                + "| Rule\\| U+2014 gate | old | first\\|home.md | "
                "check | enforced |\n"
                "| RULE\\| U+2014 GATE | duplicate | second.md | "
                "other | parked |\n"
                "| Space Rule | old | space.md | check | planned |\n"
                "| ---: | ---: | ---: | ---: | ---: |\n"
            ).encode("utf-8")
        )
        self.index.write_bytes(
            (
                "# Ignore this heading\r\n"
                "- [Quoted](feedback_quoted.md) summary\r\n"
                "- [Fallback](feedback_fallback.md) summary\r\n"
                "- [Missing](feedback_missing.md) summary\r\n"
                "- [Indexed](feedback_indexed.md) summary\r\n"
                "- [rule| — GATE](feedback_present.md) summary\r\n"
                "not an index rule\r\n"
            ).encode("utf-8")
        )
        source = ' \tDorian, 2026-12-01: "a\rb\x0bc\t—"  \t '
        (self.shared / "feedback_quoted.md").write_bytes(
            (
                "---\r\nname: quoted_alias\r\n"
                "description: fallback must lose\r\n---\r\n"
                + source
                + '\r\nDorian, 2026-12-02: "later must lose"\r\n'
            ).encode("utf-8")
        )
        (self.shared / "feedback_fallback.md").write_bytes(
            b"---\r\nname: fallback_alias\r\n"
            b"description: 'fallback description'\r\n---\r\n"
            b'description: "outside frontmatter"\r\n'
        )
        (self.shared / "feedback_indexed.md").write_bytes(
            b"---\r\nname: 'Alias Name'\r\n"
            b'description: "indexed description"\r\n---\r\n'
        )

        items = [
            {"rule": " rule| — GATE ", "quote": "repeat", "at": DATE},
            {"rule": "Café — x|y", "quote": "  new\tquote  ", "at": DATE},
            {"rule": "alias name", "quote": "already named", "at": DATE},
            {"rule": "indexed", "quote": "already indexed", "at": DATE},
            {"rule": "Space\tRule", "quote": "distinct identity", "at": DATE},
            {"rule": "---:", "quote": "not a separator", "at": DATE},
            {"rule": "Café — x|y", "quote": "second sighting", "at": DATE},
        ]
        expected = (
            "add | Quoted | "
            + source.replace("—", "U+2014")
            + " | _shared-memory/feedback_quoted.md\n"
            "add | Fallback | fallback description | "
            "_shared-memory/feedback_fallback.md\n"
            "add | Missing |  | _shared-memory/feedback_missing.md\n"
            "add | Indexed | indexed description | "
            "_shared-memory/feedback_indexed.md\n"
            "promote | Café U+2014 x\\|y | caf_x_y | "
            "  new quote   (2026-12-07)\n"
            "promote | Space Rule | space_rule | "
            "distinct identity (2026-12-07)\n"
            "promote | Café U+2014 x\\|y | caf_x_y | "
            "second sighting (2026-12-07)\n"
            "build | rule\\| U+2014 GATE | enforced | first\\|home.md | "
            "repeat (2026-12-07)\n"
            "build | ---: | ---: | ---: | not a separator (2026-12-07)\n"
        ).encode("utf-8")
        self.assert_result(self.propose(items), stdout=expected)

        self.index.write_bytes(
            "- [RULE| — gate](feedback_absent.md) retained\n".encode("utf-8")
        )
        self.assert_result(self.propose())

    def test_propose_errors_have_exact_diagnostics_and_no_partial_output(self):
        self.index.write_bytes(b"- [Pending](absent.md) should be buffered\n")
        valid = {"rule": "Fresh", "quote": "retain this", "at": DATE}
        invalid = [
            {},
            {"rule": "Fresh", "quote": "missing date"},
            {"rule": "", "quote": "q", "at": DATE},
            {"rule": " \t", "quote": "q", "at": DATE},
            {"rule": "Fresh", "quote": "", "at": DATE},
            {"rule": "Fresh", "quote": "\t\r ", "at": DATE},
            {"rule": 4, "quote": "q", "at": DATE},
            {"rule": "Fresh", "quote": False, "at": DATE},
            {"rule": "Fresh", "quote": "q", "at": DATE + "\n"},
            {"rule": "Fresh", "quote": "q", "at": " " + DATE},
            {"rule": "Fresh", "quote": "q", "at": "2026-1-07"},
            {"rule": "Fresh", "quote": "q", "at": 20261207},
            {"rule": "—", "quote": "no ASCII slug", "at": DATE},
        ]
        for item in invalid:
            with self.subTest(item=item):
                self.assert_result(
                    self.propose([valid, item]),
                    code=2,
                    stderr=b"bad item 1\n",
                )

        for row in (
            "| a | b | c | d |\n",
            "| a | b | c | d | e | f |\n",
            "| :--- | ---: | :---: | --- |\n",
        ):
            with self.subTest(row=row):
                self.table.write_bytes(("# Heading\n" + HEADER + row).encode())
                self.assert_result(
                    self.propose(),
                    code=2,
                    stderr=b"bad row 4\n",
                )
        self.table.write_bytes(HEADER.encode())

        arguments = [
            "propose", "--index", self.index, "--table", self.table,
            "--items", self.items,
        ]
        self.items.write_bytes(b"[]")
        for path in (self.index, self.table, self.items):
            original = path.read_bytes()
            for unreadable in (None, b"\xff"):
                with self.subTest(path=path.name, content=unreadable):
                    if unreadable is None:
                        path.unlink()
                    else:
                        path.write_bytes(unreadable)
                    before = self.snapshot()
                    result = self.run_program(SCRIPT, *arguments)
                    self.assert_result(
                        result,
                        code=2,
                        stderr=f"cannot read {path}\n".encode(),
                    )
                    self.assertEqual(self.snapshot(), before)
                    path.write_bytes(original)

        self.items.write_bytes(b'{"unfinished":')
        before = self.snapshot()
        result = self.run_program(SCRIPT, *arguments)
        self.assert_result(
            result,
            code=2,
            stderr=f"cannot read {self.items}\n".encode(),
        )
        self.assertEqual(self.snapshot(), before)

    def test_apply_preserves_bytes_cells_spaces_and_literal_output_paths(self):
        prefix = ("# Retain  \r\n" + HEADER.replace("\n", "\r\n")).encode()
        first = (
            "| Stable\\| U+2014 gate | old\rsource | home\\|one.md | "
            "check\t—\\|keep | enforced |\r\n"
        ).encode("utf-8")
        duplicate = (
            b"| STABLE\\| U+2014 GATE | duplicate | second.md | "
            b"second-check | parked |\r\n"
        )
        suffix = b"\r\nFooter\rinside  "
        self.table.write_bytes(prefix + first + duplicate + suffix)
        index_before = b"# Shared\r\nKeep\rliteral  "
        self.index.write_bytes(index_before)

        raw_quote = "  keep\tthis\r\x7f — | now (2020-01-01)  "
        clean_quote = "  keep this   U+2014 | now (2020-01-01)  "
        table_quote = clean_quote.replace("|", "\\|")
        proposals = (
            "promote | New — \\| rule | new_rule | "
            + raw_quote.replace("|", "\\|")
            + " (2026-12-07)\r\n"
            "\r\n"
            "build | stable\\| — GATE | parked | wrong.md | "
            "  first\\|quote  (2026-12-06)\r\n"
            "add | Extra — rule | a\tb\rc\x7f—\\|d | home—\\|x.md\r\n"
            "build | STABLE\\| U+2014 gate | prose-only | ignored.md | "
            "second (2026-12-07)\r\n"
        )
        shared_arg = "./" + os.path.relpath(self.shared, self.candidate)
        table_arg = "./" + os.path.relpath(self.table, self.candidate)
        result = self.apply(proposals, table=table_arg, shared=shared_arg)
        feedback_arg = os.path.join(shared_arg, "feedback_new_rule.md")
        index_arg = os.path.join(shared_arg, "INDEX.md")
        self.assert_result(
            result,
            stdout=f"{feedback_arg}\n{index_arg}\n{table_arg}\n".encode(),
        )

        feedback = (
            "---\n"
            "name: new_rule\n"
            f"description: {clean_quote}\n"
            "type: feedback\n"
            "scope: team-shared\n"
            "established: 2026-12-07\n"
            "---\n\n"
            "## The rule\n\n"
            f'Dorian, 2026-12-07: "{clean_quote}"\n\n'
            "## Why\n\n"
            "Dorian corrected this once; a second time makes it a build "
            "(XE-051).\n\n"
            "## Enforcement\n\n"
            "None.\n"
        ).encode("utf-8")
        self.assertEqual(
            (self.shared / "feedback_new_rule.md").read_bytes(), feedback
        )
        self.assertEqual(
            self.index.read_bytes(),
            index_before
            + (
                "\n- [New U+2014 | rule](feedback_new_rule.md) "
                + clean_quote
                + "\n"
            ).encode(),
        )
        edited = (
            '| Stable\\| U+2014 gate | old\rsource; '
            'again 2026-12-06: "  first\\|quote "; '
            'again 2026-12-07: "second" | home\\|one.md | '
            "check\t—\\|keep | enforced |\r\n"
        ).encode("utf-8")
        appended = (
            f'| New U+2014 \\| rule | "{table_quote}" (2026-12-07) | '
            "_shared-memory/feedback_new_rule.md |  | prose-only |\n"
            "| Extra U+2014 rule | a b c U+2014\\|d | "
            "homeU+2014\\|x.md |  | prose-only |\n"
        ).encode()
        self.assertEqual(
            self.table.read_bytes(),
            prefix + edited + duplicate + suffix + b"\n" + appended,
        )
        self.assertEqual(
            set(self.snapshot()),
            {
                "shared/INDEX.md",
                "shared/feedback_new_rule.md",
                "corrections.md",
                "proposals.txt",
            },
        )

        self.index.unlink()
        crlf_table = HEADER.replace("\n", "\r\n").encode()
        self.table.write_bytes(crlf_table)
        result = self.apply("add | No index needed | source | home.md\n")
        self.assert_result(result, stdout=f"{self.table}\n".encode())
        self.assertEqual(
            self.table.read_bytes(),
            crlf_table
            + b"| No index needed | source | home.md |  | prose-only |\r\n",
        )
        self.assertFalse(self.index.exists())

    def test_apply_preflights_every_line_and_never_writes_on_exit_two(self):
        self.table.write_bytes(
            (HEADER + "| Present | old | home.md | check | prose-only |\n").encode()
        )
        existing = self.shared / "feedback_taken.md"
        existing.write_bytes(b"Do not replace\r\nthese bytes\r")
        valid_prefix = (
            "promote | Fresh | fresh | retained (2026-12-07)\n"
            "build | Present | ignored | ignored | retained (2026-12-07)\n"
        )

        def refused(proposals, diagnostic):
            self.proposals.write_bytes(proposals.encode("utf-8"))
            before = self.snapshot()
            result = self.run_program(
                SCRIPT,
                "apply",
                "--table", self.table,
                "--shared", self.shared,
                "--proposals", self.proposals,
            )
            self.assert_result(
                result, code=2, stderr=(diagnostic + "\n").encode("utf-8")
            )
            self.assertEqual(
                self.snapshot(), before, "failed apply changed external files"
            )

        malformed = [
            "status | Present | planned",
            "add | Only | three",
            "add | Too | many | fields | here",
            "promote | Rule | slug | quote",
            "promote | Rule | slug | quote (2026-12-07) trailing",
            "promote | Rule | slug | quote (2026-1-07)",
            "promote | Rule |  | quote (2026-12-07)",
            "add |  | source | home.md",
            "build | Present | status | quote (2026-12-07)",
            "build | Present | status | home.md | quote",
            "add|Rule|source|home.md",
        ]
        for line in malformed:
            with self.subTest(line=line):
                refused(valid_prefix + "\n" + line + "\n", "bad proposal 4")

        refused(
            valid_prefix
            + "promote | Another | fresh | second (2026-12-07)\n",
            f"exists {self.shared / 'feedback_fresh.md'}",
        )
        refused(
            valid_prefix
            + "promote | Taken | taken | replacement (2026-12-07)\n",
            f"exists {existing}",
        )
        refused(
            valid_prefix
            + "build | Missing | planned | home.md | absent (2026-12-07)\n",
            "no row Missing",
        )
        refused(
            "add | Just added | source | home.md\n"
            "build | Just added | planned | home.md | new (2026-12-07)\n",
            "no row Just added",
        )
        refused(
            "promote | Newly promoted | newly_promoted | q (2026-12-07)\n"
            "build | Newly promoted | planned | home.md | q (2026-12-07)\n",
            "no row Newly promoted",
        )

        original_table = self.table.read_bytes()
        self.table.write_bytes(original_table + b"| a | b | c | d |\n")
        refused(valid_prefix, "bad row 4")
        self.table.write_bytes(original_table)

        for path in (self.table, self.index, self.proposals):
            for unreadable in (None, b"\xff"):
                with self.subTest(path=path.name, content=unreadable):
                    self.proposals.write_bytes(valid_prefix.encode())
                    original = path.read_bytes()
                    if unreadable is None:
                        path.unlink()
                    else:
                        path.write_bytes(unreadable)
                    before = self.snapshot()
                    result = self.run_program(
                        SCRIPT,
                        "apply",
                        "--table", self.table,
                        "--shared", self.shared,
                        "--proposals", self.proposals,
                    )
                    self.assert_result(
                        result,
                        code=2,
                        stderr=f"cannot read {path}\n".encode(),
                    )
                    self.assertEqual(self.snapshot(), before)
                    path.write_bytes(original)

        before_table = self.table.read_bytes()
        before_index = self.index.read_bytes()
        self.assert_result(self.apply("\n \t\n"))
        self.assertEqual(self.table.read_bytes(), before_table)
        self.assertEqual(self.index.read_bytes(), before_index)
        self.assertEqual(
            existing.read_bytes(), b"Do not replace\r\nthese bytes\r"
        )


if __name__ == "__main__":
    unittest.main()
