"""Black-box holdout draft; not executed against a candidate in this session."""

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
TABLE = (
    "# Corrections\n\n"
    "| rule | source | prose home | check | status |\n"
    "| --- | --- | --- | --- | --- |\n"
)


class Holdout(unittest.TestCase):
    def setUp(self):
        self.candidate = os.environ["GOAL_CANDIDATE"]
        temporary = tempfile.TemporaryDirectory(prefix="correct-holdout-", dir="/tmp")
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.shared = self.root / "shared"
        self.shared.mkdir()
        self.index = self.shared / "INDEX.md"
        self.table = self.root / "corrections.md"
        self.items = self.root / "items.json"
        self.proposals = self.root / "proposals.txt"
        self.history = self.root / "history"
        self.plugin_data = self.root / "plugin-data"
        self.home = self.root / "home"
        for directory in (self.history, self.plugin_data, self.home):
            directory.mkdir()
        self.env = dict(os.environ)
        self.env.update(
            HOME=str(self.home),
            GSTACK_HISTORY_DIR=str(self.history),
            CLAUDE_PLUGIN_DATA=str(self.plugin_data),
            PYTHONDONTWRITEBYTECODE="1",
        )
        self.write(self.index, "# Shared memory\n")
        self.write(self.table, TABLE)

    def write(self, path, content):
        path.write_bytes(content.encode("utf-8") if isinstance(content, str) else content)

    def run_program(self, script, *arguments, stdin=None, env=None):
        return subprocess.run(
            [sys.executable, "-B", script, *map(str, arguments)],
            cwd=self.candidate,
            env=self.env if env is None else env,
            input=stdin,
            capture_output=True,
            timeout=120,
        )

    def propose(self, items=None):
        arguments = ["propose", "--index", self.index, "--table", self.table]
        if items is not None:
            self.write(self.items, json.dumps(items, ensure_ascii=False))
            arguments.extend(["--items", self.items])
        return self.run_program(CLI, *arguments)

    def apply(self, content=None):
        if content is not None:
            self.write(self.proposals, content)
        return self.run_program(
            CLI, "apply", "--table", self.table,
            "--shared", self.shared, "--proposals", self.proposals,
        )

    def snapshot(self):
        return {
            str(path.relative_to(self.root)): path.read_bytes()
            for path in self.root.rglob("*")
            if path.is_file()
        }

    def result_is(self, result, code=0, stdout=b"", stderr=b""):
        self.assertEqual(
            (result.returncode, result.stdout, result.stderr),
            (code, stdout, stderr),
        )

    def refusal(self, operation, message):
        before = self.snapshot()
        self.result_is(operation(), 2, b"", (message + "\n").encode("utf-8"))
        self.assertEqual(self.snapshot(), before)

    def test_hook_phrase_boundaries_truncated_dedupe_and_inbox_precedence(self):
        inbox = self.history / "corrections-inbox.jsonl"
        seed = b'null\n[]\n42\n"not an object"\n'
        self.write(inbox, seed)

        def invoke(prompt, session, env=None):
            return self.run_program(
                HOOK, "prompt",
                stdin=json.dumps(
                    {"prompt": prompt, "session_id": session, "cwd": str(self.root)}
                ).encode("utf-8"),
                env=env,
            )

        positives = [
            "prefix [CoRrEcTiOn] preserve this",
            "\t\n\u2003/correct\tresume the GO-030 goal",
            "/correct",
            "WHAT PART OF" + "\n" + "x" * 118 + " " + "DID YOU MISS",
            "what part of this don’t you get",
            "what part of this dont you get",
            "stop that",
            "STOP ASKING",
            "stop stopping",
            "I’ve already approved",
            "ive approved",
            "I have already approved",
            "why did you",
            "why do you",
            "why are you",
            "why would you",
            "you need to",
            "Again?\t\n",
            "BULLSHIT",
        ]
        expected = []
        for number, prompt in enumerate(positives):
            with self.subTest(prompt=prompt):
                session = "phrase-" + str(number)
                self.result_is(invoke(prompt, session))
                expected.append((session, prompt[:500]))
                saved = inbox.read_bytes()
                self.result_is(invoke(prompt, session))
                self.assertEqual(inbox.read_bytes(), saved)

        long_prefix = "[correction] " + "x" * 600
        self.result_is(invoke(long_prefix + "first tail", "long"))
        expected.append(("long", long_prefix[:500]))
        saved = inbox.read_bytes()
        self.result_is(invoke(long_prefix + "different tail", "long"))
        self.assertEqual(inbox.read_bytes(), saved)
        self.result_is(invoke(long_prefix, "another-session"))
        expected.append(("another-session", long_prefix[:500]))

        saved = inbox.read_bytes()
        for prompt in (
            "/corrections are due",
            "again? followed by more text",
            "how's it going?",
            "what's going on?",
            "We ready to close this?",
        ):
            with self.subTest(negative=prompt):
                self.result_is(invoke(prompt, "negative"))
                self.assertEqual(inbox.read_bytes(), saved)

        self.assertTrue(inbox.read_bytes().startswith(seed))
        records = [
            json.loads(line)
            for line in inbox.read_bytes()[len(seed):].decode("utf-8").split("\n")
            if line
        ]
        self.assertEqual(
            [(record["session"], record["text"]) for record in records], expected
        )
        for record in records:
            self.assertEqual(set(record), {"at", "session", "cwd", "text"})
            self.assertEqual(record["cwd"], str(self.root))
            self.assertRegex(
                record["at"],
                r"\A[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z\Z",
            )
        self.assertFalse((self.plugin_data / "corrections-inbox.jsonl").exists())

        env = dict(self.env)
        del env["GSTACK_HISTORY_DIR"]
        self.result_is(invoke("[correction] plugin fallback", "fallback", env))
        fallback = self.plugin_data / "corrections-inbox.jsonl"
        self.assertEqual(
            json.loads(fallback.read_bytes())["text"], "[correction] plugin fallback"
        )

        del env["CLAUDE_PLUGIN_DATA"]
        self.result_is(invoke("[correction] home fallback", "home", env))
        fallback = self.home / ".gstack" / "corrections-inbox.jsonl"
        self.assertEqual(
            json.loads(fallback.read_bytes())["text"], "[correction] home fallback"
        )

        blocked = self.root / "not-a-directory"
        self.write(blocked, b"preserve")
        env["GSTACK_HISTORY_DIR"] = str(blocked)
        result = invoke("[correction] report an inbox error", "error", env)
        self.assertEqual(result.returncode, 0)
        self.assertEqual(result.stdout, b"")
        self.assertTrue(result.stderr, "Hook exceptions must be reported on stderr")
        self.assertEqual(blocked.read_bytes(), b"preserve")

    def test_propose_group_order_and_exact_rule_equality(self):
        self.write(
            self.index,
            "# Shared memory\n"
            "- [Empty source](missing.md) Missing feedback is allowed.\n"
            "- [Known title](known.md) Summary is not a source.\n",
        )
        self.write(
            self.shared / "known.md",
            "Preamble\r\n  ---  \r\n"
            "name: alias_rule\r\n"
            "description: 'Description only'\r\n"
            "---\r\n",
        )
        self.write(
            self.table,
            TABLE
            + "| A B | original | first.md | keep | prose-only |\n"
            + "| Straße | original | street.md | keep | prose-only |\n"
            + "| Repeat | first | first-home.md | first-check | enforced |\n"
            + "| REPEAT | second | second-home.md | second-check | planned |\n"
            + "| Pipe \\| rule | original | pipe\\|home.md | keep | prose-only |\n"
            + "| : | : | : | : | : |\n",
        )
        result = self.propose([
            {"rule": " repeat ", "quote": "First repeat.", "at": DATE},
            {"rule": "A\tB", "quote": "Tabs are not spaces for equality.", "at": DATE},
            {"rule": "STRASSE", "quote": "Use lower, not casefold.", "at": DATE},
            {"rule": "alias_rule", "quote": "Already named.", "at": DATE},
            {"rule": "KNOWN TITLE", "quote": "Already titled.", "at": DATE},
            {"rule": "Pipe | RULE", "quote": "Pipe repeat.", "at": DATE},
            {"rule": "Novel!", "quote": "First new quote.", "at": DATE},
            {"rule": "Novel!", "quote": "Second new quote.", "at": "2026-12-08"},
            {"rule": ":", "quote": "Colons are row data.", "at": DATE},
        ])
        expected = (
            "add | Empty source |  | _shared-memory/missing.md\n"
            "add | Known title | Description only | _shared-memory/known.md\n"
            "promote | A B | a_b | Tabs are not spaces for equality. (2026-12-07)\n"
            "promote | STRASSE | strasse | Use lower, not casefold. (2026-12-07)\n"
            "promote | Novel! | novel | First new quote. (2026-12-07)\n"
            "promote | Novel! | novel | Second new quote. (2026-12-08)\n"
            "build | repeat | enforced | first-home.md | First repeat. (2026-12-07)\n"
            "build | Pipe \\| RULE | prose-only | pipe\\|home.md | Pipe repeat. (2026-12-07)\n"
            "build | : | : | : | Colons are row data. (2026-12-07)\n"
        )
        self.result_is(result, stdout=expected.encode())
        before = self.snapshot()
        self.result_is(
            self.run_program(
                CLI, "propose", "--index", self.index,
                "--table", self.table, "--items", self.items,
            ),
            stdout=expected.encode(),
        )
        self.assertEqual(self.snapshot(), before)

    def test_propose_errors_are_stderr_only_and_never_partial_output(self):
        self.write(self.index, "- [Pending add](missing.md) A pending addition.\n")
        good = {"rule": "Valid new rule", "quote": "Valid quote.", "at": DATE}
        invalid = [
            {},
            {"quote": "q", "at": DATE},
            {"rule": "r", "at": DATE},
            {"rule": "r", "quote": "q"},
            {"rule": "", "quote": "q", "at": DATE},
            {"rule": " \t\r\n", "quote": "q", "at": DATE},
            {"rule": "r", "quote": "", "at": DATE},
            {"rule": "r", "quote": "\t \n", "at": DATE},
            {"rule": "r", "quote": "q", "at": DATE + "\n"},
            {"rule": "r", "quote": "q", "at": "2026-1-07"},
            {"rule": "r", "quote": "q", "at": "2026-12-070"},
            {"rule": "—", "quote": "No ASCII slug.", "at": DATE},
        ]
        for item in invalid:
            with self.subTest(item=item):
                self.write(self.items, json.dumps([good, item], ensure_ascii=False))
                self.refusal(
                    lambda: self.run_program(
                        CLI, "propose", "--index", self.index,
                        "--table", self.table, "--items", self.items,
                    ),
                    "bad item 1",
                )

        for contents in (b"{", b"\xff"):
            with self.subTest(unparseable=contents):
                self.write(self.items, contents)
                self.refusal(
                    lambda: self.run_program(
                        CLI, "propose", "--index", self.index,
                        "--table", self.table, "--items", self.items,
                    ),
                    f"cannot read {self.items}",
                )

        self.items.unlink()
        self.refusal(
            lambda: self.run_program(
                CLI, "propose", "--index", self.index,
                "--table", self.table, "--items", self.items,
            ),
            f"cannot read {self.items}",
        )

        for cells in ("| a | b | c | d |\n", "| a | b | c | d | e | f |\n"):
            with self.subTest(row=cells):
                self.write(self.table, TABLE + cells)
                self.refusal(self.propose, "bad row 5")
        self.write(self.table, TABLE)

        for path in (self.index, self.table):
            with self.subTest(unreadable=path.name):
                original = path.read_bytes()
                path.unlink()
                self.refusal(self.propose, f"cannot read {path}")
                self.write(path, original)
                self.write(path, b"\xff")
                self.refusal(self.propose, f"cannot read {path}")
                self.write(path, original)

    def test_apply_preflights_every_line_before_writing(self):
        self.write(
            self.table,
            TABLE + "| Existing | original | home.md | keep-check | prose-only |\n",
        )
        valid_prefix = (
            "build | Existing | ignored | ignored | Repeat. (2026-12-07)\n"
            "add | Added | source | added.md\n"
            "promote | Fresh | fresh | A new correction. (2026-12-07)\n"
        )
        malformed = [
            "unknown | rule | source | home",
            "add | rule | source",
            "add | rule | source | home | extra",
            "add |  | source | home",
            "promote | rule |  | Quote. (2026-12-07)",
            "promote | rule | slug | Quote without date.",
            "promote | rule | slug | Quote. (2026-12-07) trailing",
            "promote | rule | slug | Quote. (2026-1-07)",
            "build | Existing | ignored | Quote. (2026-12-07)",
            "build | Existing | ignored | ignored | Quote without date.",
        ]
        for line in malformed:
            with self.subTest(line=line):
                self.write(self.proposals, valid_prefix + "\n" + line + "\n")
                self.refusal(self.apply, "bad proposal 5")

        self.write(
            self.proposals,
            valid_prefix
            + "build | No such rule | ignored | ignored | Missing. (2026-12-07)\n",
        )
        self.refusal(self.apply, "no row No such rule")

        self.write(
            self.proposals,
            valid_prefix + "promote | Another rule | fresh | Duplicate. (2026-12-07)\n",
        )
        self.refusal(self.apply, f"exists {self.shared / 'feedback_fresh.md'}")

        existing = self.shared / "feedback_taken.md"
        self.write(existing, b"Existing feedback must survive.\r\n")
        self.write(
            self.proposals,
            valid_prefix + "promote | Taken | taken | Do not overwrite. (2026-12-07)\n",
        )
        self.refusal(self.apply, f"exists {existing}")

        self.write(self.proposals, valid_prefix)
        self.index.unlink()
        self.refusal(self.apply, f"cannot read {self.index}")
        self.write(self.index, "# Shared memory\n")

        self.write(self.proposals, b"\xff")
        self.refusal(self.apply, f"cannot read {self.proposals}")
        self.proposals.unlink()
        self.refusal(self.apply, f"cannot read {self.proposals}")
        self.write(self.proposals, valid_prefix)

        original = self.table.read_bytes()
        self.table.unlink()
        self.refusal(self.apply, f"cannot read {self.table}")
        self.write(self.table, original)

        self.index.unlink()
        self.write(self.proposals, "\n\n")
        before = self.snapshot()
        self.result_is(self.apply())
        self.assertEqual(self.snapshot(), before)

        self.result_is(
            self.apply("add | Empty source |  | empty.md\n"),
            stdout=f"{self.table}\n".encode(),
        )
        self.assertFalse(self.index.exists())
        self.assertEqual(
            self.table.read_bytes(),
            original + b"| Empty source |  | empty.md |  | prose-only |\n",
        )

    def test_apply_preserves_cells_terminators_paths_and_lossless_fields(self):
        prefix = TABLE.replace("\n", "\r\n")
        duplicate = "| REPEAT | untouched | other.md | other-check | planned |\r\n"
        tail = "\r\nFooter with content CR\r\r\n"
        self.write(
            self.table,
            prefix
            + "| Repeat | old\\|source | original\\|home.md | check\\|name | enforced |\r\n"
            + duplicate + tail,
        )
        self.write(self.index, "# Shared memory without final newline")

        quote = "  raw \\| and | U+2014  "
        wire_quote = quote.replace("\\", "\\\\").replace("|", "\\|")
        self.write(
            self.proposals,
            "promote | Fresh rule | fresh_rule | "
            + wire_quote + " (2026-12-07)\r\n"
            "add | Added — rule | a\t\tb\r | added—home.md\r\n"
            "build | repeat | prose-only | wrong-home.md | First. (2026-12-07)\r\n"
            "build | REPEAT | planned | also-wrong.md | Second. (2026-12-08)\r\n",
        )

        table_argument = str(self.root) + "/./corrections.md"
        shared_argument = str(self.root) + "/./shared"
        before = self.snapshot()
        result = self.run_program(
            CLI, "apply",
            "--table", table_argument,
            "--shared", shared_argument,
            "--proposals", self.proposals,
        )
        feedback_path = os.path.join(shared_argument, "feedback_fresh_rule.md")
        index_path = os.path.join(shared_argument, "INDEX.md")
        self.result_is(
            result,
            stdout=f"{feedback_path}\n{index_path}\n{table_argument}\n".encode(),
        )

        expected_feedback = (
            "---\n"
            "name: fresh_rule\n"
            f"description: {quote}\n"
            "type: feedback\n"
            "scope: team-shared\n"
            "established: 2026-12-07\n"
            "---\n\n"
            "## The rule\n\n"
            f'Dorian, 2026-12-07: "{quote}"\n\n'
            "## Why\n\n"
            "Dorian corrected this once; a second time makes it a build (XE-051).\n\n"
            "## Enforcement\n\n"
            "None.\n"
        )
        self.assertEqual(
            (self.shared / "feedback_fresh_rule.md").read_bytes(),
            expected_feedback.encode(),
        )
        self.assertEqual(
            self.index.read_bytes(),
            (
                "# Shared memory without final newline\n"
                f"- [Fresh rule](feedback_fresh_rule.md) {quote}\n"
            ).encode(),
        )
        cell_quote = quote.replace("|", "\\|")
        expected_table = (
            prefix
            + '| Repeat | old\\|source; again 2026-12-07: "First."; '
            + 'again 2026-12-08: "Second." | original\\|home.md | check\\|name | enforced |\r\n'
            + duplicate + tail
            + f'| Fresh rule | "{cell_quote}" (2026-12-07) | '
            + "_shared-memory/feedback_fresh_rule.md |  | prose-only |\r\n"
            + "| Added U+2014 rule | a  b  | addedU+2014home.md |  | prose-only |\r\n"
        )
        self.assertEqual(self.table.read_bytes(), expected_table.encode())
        after = self.snapshot()
        self.assertEqual(
            set(after) - set(before), {"shared/feedback_fresh_rule.md"}
        )
        changed = {"shared/INDEX.md", "corrections.md"}
        for name, content in before.items():
            if name not in changed:
                self.assertEqual(after[name], content, name)


if __name__ == "__main__":
    unittest.main()
