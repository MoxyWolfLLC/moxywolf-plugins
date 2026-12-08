"""Black-box holdout draft; not executed in the read-only drafting session."""

import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


SCRIPT = "plugins/gstack-execution/scripts/corrections.py"
HOOK = "plugins/gstack-execution/scripts/pstack_hooks.py"
DATE = "2026-12-07"
TABLE = (
    "# Corrections\n\n"
    "| rule | source | prose home | check | status |\n"
    "| --- | --- | --- | --- | --- |\n"
)


class Holdout(unittest.TestCase):
    def setUp(self):
        self.candidate = os.path.abspath(os.environ["GOAL_CANDIDATE"])
        temporary = tempfile.TemporaryDirectory(prefix="correct-holdout-", dir="/tmp")
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.assertNotEqual(
            os.path.commonpath([self.candidate, str(self.root)]),
            self.candidate,
            "Fixtures must be outside the candidate checkout.",
        )
        self.shared = self.root / "shared"
        self.shared.mkdir()
        self.index = self.shared / "INDEX.md"
        self.table = self.root / "corrections.md"
        self.items = self.root / "items.json"
        self.proposals = self.root / "proposals.txt"
        self.history = self.root / "history"
        self.history.mkdir()
        self.index.write_bytes(b"# Feedback\n")
        self.table.write_bytes(TABLE.encode())
        self.env = os.environ.copy()
        self.env.update({
            "HOME": str(self.root),
            "XDG_CACHE_HOME": str(self.root / "cache"),
            "GSTACK_HISTORY_DIR": str(self.history),
            "CLAUDE_PLUGIN_DATA": str(self.root / "plugin-data"),
            "GSTACK_PSTACK_HOOKS": "on",
            "PYTHONDONTWRITEBYTECODE": "1",
            "PYTHONIOENCODING": "utf-8",
        })

    def _run(self, script, *args, stdin=None, env=None):
        return subprocess.run(
            [sys.executable, script, *map(str, args)],
            cwd=self.candidate,
            env=self.env if env is None else env,
            input=stdin,
            capture_output=True,
            timeout=120,
        )

    def _expect(self, result, stdout=b"", stderr=b"", code=0):
        self.assertEqual(
            (result.returncode, result.stdout, result.stderr),
            (code, stdout, stderr),
        )

    def _snapshot(self):
        return {
            str(path.relative_to(self.root)): (
                "directory" if path.is_dir() else path.read_bytes()
            )
            for path in self.root.rglob("*")
        }

    def _propose(self, items=None):
        args = ["propose", "--index", self.index, "--table", self.table]
        if items is not None:
            self.items.write_bytes(json.dumps(items, ensure_ascii=False).encode())
            args.extend(["--items", self.items])
        return self._run(SCRIPT, *args)

    def _apply(self, proposals, table=None, shared=None):
        if isinstance(proposals, str):
            proposals = proposals.encode()
        self.proposals.write_bytes(proposals)
        return self._run(
            SCRIPT, "apply",
            "--table", self.table if table is None else table,
            "--shared", self.shared if shared is None else shared,
            "--proposals", self.proposals,
        )

    def _prompt(self, text, session="holdout", env=None):
        return self._run(
            HOOK, "prompt",
            stdin=json.dumps({
                "prompt": text,
                "session_id": session,
                "cwd": str(self.root),
            }).encode(),
            env=env,
        )

    def test_hook_phrase_boundaries_truncated_deduplication_and_fallbacks(self):
        inbox = self.history / "corrections-inbox.jsonl"
        seed = b'null\n[]\n"not an object"\n42\n'
        inbox.write_bytes(seed)

        positives = [
            "What part of" + "\n" * 120 + "dont you get",
            "WHAT PART OF this DON’T YOU GET",
            "Stop that.",
            "stop asking.",
            "stop stopping.",
            "Ive already approved",
            "I’ve approved",
            "I have already approved",
            "Why would you pause?",
            "WHY ARE YOU pausing?",
            "you need to proceed",
            "again?\t\r\n",
            "BULLSHIT",
            "\v\f\u2003/correct\tresume the GO-030 goal",
            "/correct",
            "Please [CORRECTION] retain this.",
        ]
        for number, prompt in enumerate(positives):
            with self.subTest(prompt=prompt):
                self._expect(self._prompt(prompt, f"phrase-{number}"))

        records = [
            json.loads(line)
            for line in inbox.read_bytes()[len(seed):].split(b"\n")
            if line
        ]
        self.assertEqual(len(records), len(positives))
        for number, (record, prompt) in enumerate(zip(records, positives)):
            self.assertEqual(set(record), {"at", "session", "cwd", "text"})
            self.assertEqual(record["text"], prompt[:500])
            self.assertEqual(record["session"], f"phrase-{number}")
            self.assertEqual(record["cwd"], str(self.root))
            self.assertRegex(
                record["at"], r"\A\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z\Z"
            )

        before = inbox.read_bytes()
        for prompt in [
            "/corrections are due",
            "xstop askingx",
            "xbullshitx",
            "again? later",
            "what part of" + "\n" * 121 + "dont you get",
        ]:
            with self.subTest(noncorrection=prompt):
                self._expect(self._prompt(prompt))
                self.assertEqual(inbox.read_bytes(), before)

        prefix = "[correction] " + "x" * 487
        self.assertEqual(len(prefix), 500)
        self._expect(self._prompt(prefix + "first suffix", "long"))
        once = inbox.read_bytes()
        self._expect(self._prompt(prefix + "different suffix", "long"))
        self.assertEqual(inbox.read_bytes(), once)
        self._expect(self._prompt(prefix + "different suffix", "other"))
        added = [
            json.loads(line)
            for line in inbox.read_bytes()[len(before):].split(b"\n")
            if line
        ]
        self.assertEqual([r["session"] for r in added], ["long", "other"])
        self.assertEqual([r["text"] for r in added], [prefix, prefix])

        for fallback in ("plugin", "home"):
            env = self.env.copy()
            env.pop("GSTACK_HISTORY_DIR")
            if fallback == "plugin":
                destination = self.root / "plugin-data" / "corrections-inbox.jsonl"
            else:
                env.pop("CLAUDE_PLUGIN_DATA")
                destination = self.root / ".gstack" / "corrections-inbox.jsonl"
            with self.subTest(fallback=fallback):
                self._expect(self._prompt("[correction] fallback", env=env))
                rows = destination.read_bytes().split(b"\n")
                self.assertEqual(len(rows), 2)
                self.assertEqual(rows[-1], b"")
                self.assertEqual(json.loads(rows[0])["text"], "[correction] fallback")

        blocked = self.root / "blocked-history"
        blocked.mkdir()
        (blocked / "corrections-inbox.jsonl").mkdir()
        env = dict(self.env, GSTACK_HISTORY_DIR=str(blocked))
        result = self._prompt("[correction] cannot append", env=env)
        self.assertEqual(result.returncode, 0)
        self.assertEqual(result.stdout, b"")
        self.assertTrue(result.stderr, "Hook exceptions must be reported on stderr.")

    def test_propose_errors_are_exact_and_never_leak_partial_stdout(self):
        self.index.write_bytes(b"- [Pending](missing.md) Summary\n")
        valid = {"rule": "New rule", "quote": "Keep this.", "at": DATE}
        bad_items = [
            {"rule": "Later", "quote": "Missing date."},
            {"quote": "Missing rule.", "at": DATE},
            {"rule": "Later", "at": DATE},
            {"rule": " \t ", "quote": "Empty rule.", "at": DATE},
            {"rule": "Later", "quote": " \r\n ", "at": DATE},
            {"rule": "Later", "quote": "Trailing newline.", "at": DATE + "\n"},
            {"rule": "Later", "quote": "Trailing space.", "at": DATE + " "},
            {"rule": "Later", "quote": "Short date.", "at": "2026-1-07"},
            {"rule": "\u2014", "quote": "No ASCII slug.", "at": DATE},
        ]
        for item in bad_items:
            with self.subTest(item=item):
                self.items.write_bytes(json.dumps([valid, item]).encode())
                before = self._snapshot()
                result = self._run(
                    SCRIPT, "propose", "--index", self.index,
                    "--table", self.table, "--items", self.items,
                )
                self._expect(result, stderr=b"bad item 1\n", code=2)
                self.assertEqual(self._snapshot(), before)

        self.table.write_bytes(
            TABLE.encode() + b"Ordinary prose\n| a | b | c | d |\n"
        )
        before = self._snapshot()
        self._expect(self._propose(), stderr=b"bad row 6\n", code=2)
        self.assertEqual(self._snapshot(), before)
        self.table.write_bytes(TABLE.encode())

        for name in ("index", "table", "items"):
            for failure in ("missing", "invalid-utf8"):
                with self.subTest(file=name, failure=failure):
                    self.index.write_bytes(b"- [Pending](missing.md) Summary\n")
                    self.table.write_bytes(TABLE.encode())
                    self.items.write_bytes(b"[]")
                    path = getattr(self, name)
                    if failure == "missing":
                        path.unlink()
                    else:
                        path.write_bytes(b"\xff")
                    before = self._snapshot()
                    result = self._run(
                        SCRIPT, "propose", "--index", self.index,
                        "--table", self.table, "--items", self.items,
                    )
                    self._expect(
                        result, stderr=f"cannot read {path}\n".encode(), code=2
                    )
                    self.assertEqual(self._snapshot(), before)

        self.index.write_bytes(b"# Feedback\n")
        self.table.write_bytes(TABLE.encode())
        self.items.write_bytes(b"[")
        before = self._snapshot()
        result = self._run(
            SCRIPT, "propose", "--index", self.index,
            "--table", self.table, "--items", self.items,
        )
        self._expect(
            result, stderr=f"cannot read {self.items}\n".encode(), code=2
        )
        self.assertEqual(self._snapshot(), before)

    def test_apply_preflights_all_proposals_before_writing_anything(self):
        self.table.write_bytes((
            TABLE + "| Existing | Original | home | check --strict | prose-only |\n"
        ).encode())
        occupied = self.shared / "feedback_occupied.md"
        occupied.write_bytes(b"Never replace me.\r\n")
        prefix = (
            "add | Pending | source | pending-home\n"
            "promote | Fresh | fresh | New quote (2026-12-07)\n"
            "build | Existing | ignored | ignored | Repeat (2026-12-07)\n"
            "\n"
        )
        cases = [
            ("status | Existing | planned | check\n", "bad proposal 5"),
            ("add | Short | source\n", "bad proposal 5"),
            ("add | Long | source | home | extra\n", "bad proposal 5"),
            ("promote | Rule | slug | Missing date\n", "bad proposal 5"),
            ("promote | Rule |  | Quote (2026-12-07)\n", "bad proposal 5"),
            ("promote |  | slug | Quote (2026-12-07)\n", "bad proposal 5"),
            ("build | Existing | status | home | Quote (2026-1-07)\n",
             "bad proposal 5"),
            ("build | Absent | status | home | Quote (2026-12-07)\n",
             "no row Absent"),
            ("promote | Other | occupied | Quote (2026-12-07)\n",
             f"exists {occupied}"),
            ("promote | Another | fresh | Quote (2026-12-07)\n",
             f"exists {self.shared / 'feedback_fresh.md'}"),
        ]
        for tail, error in cases:
            with self.subTest(tail=tail):
                self.proposals.write_bytes((prefix + tail).encode())
                before = self._snapshot()
                result = self._run(
                    SCRIPT, "apply", "--table", self.table,
                    "--shared", self.shared, "--proposals", self.proposals,
                )
                self._expect(result, stderr=(error + "\n").encode(), code=2)
                self.assertEqual(self._snapshot(), before)

        for name in ("table", "index", "proposals"):
            with self.subTest(unreadable=name):
                self.proposals.write_bytes(prefix.encode())
                path = getattr(self, name)
                original = path.read_bytes()
                path.unlink()
                before = self._snapshot()
                result = self._run(
                    SCRIPT, "apply", "--table", self.table,
                    "--shared", self.shared, "--proposals", self.proposals,
                )
                self._expect(
                    result, stderr=f"cannot read {path}\n".encode(), code=2
                )
                self.assertEqual(self._snapshot(), before)
                path.write_bytes(original)

    def test_matching_group_order_first_duplicate_and_repeated_enforced_builds(self):
        first = (
            "| Keep \\| U+2014 order | Original | home\\|first | "
            "check\\|strict | enforced |\r\n"
        )
        duplicate = (
            "|  KEEP \\| U+2014 ORDER  |  Leave this  | second | "
            "other-check | prose-only |\r\n"
        )
        suffix = (
            "| A B | Space source | space-home | check-space | planned |\r\n"
            "| Straße | German source | german-home | check-german | planned |\r\n"
            "| :--- | ---: | :---: | --- | --- |\r\n"
            "Footer\t  \r\n"
        )
        original = TABLE.replace("\n", "\r\n") + first + duplicate + suffix
        self.table.write_bytes(original.encode())
        self.index.write_bytes(
            b"- [Missing Z](z.md) Summary Z\n"
            b"- [Missing A](a.md) Summary A\n"
        )
        (self.shared / "z.md").write_bytes(
            b"---\nname: hidden_z\ndescription: 'Z description'\n---\n"
        )
        (self.shared / "a.md").write_bytes(
            b'---\nname: hidden_a\ndescription: "A description"\n---\n'
        )
        items = [
            {"rule": " keep | \u2014 ORDER ", "quote": "First.", "at": DATE},
            {"rule": "Fresh", "quote": "Promote first.", "at": DATE},
            {"rule": "A\tB", "quote": "Tabs differ.", "at": DATE},
            {"rule": "STRASSE", "quote": "Lower is not casefold.", "at": DATE},
            {"rule": ":---", "quote": "A colon makes a row.", "at": DATE},
            {"rule": "KEEP | U+2014 order", "quote": "Second.", "at": DATE},
            {"rule": " HIDDEN_Z ", "quote": "Already named.", "at": DATE},
            {"rule": " missing a ", "quote": "Already indexed.", "at": DATE},
        ]
        self.items.write_bytes(json.dumps(items, ensure_ascii=False).encode())
        before = self._snapshot()
        result = self._run(
            SCRIPT, "propose", "--index", self.index,
            "--table", self.table, "--items", self.items,
        )
        expected = (
            "add | Missing Z | Z description | _shared-memory/z.md\n"
            "add | Missing A | A description | _shared-memory/a.md\n"
            "promote | Fresh | fresh | Promote first. (2026-12-07)\n"
            "promote | A B | a_b | Tabs differ. (2026-12-07)\n"
            "promote | STRASSE | strasse | Lower is not casefold. (2026-12-07)\n"
            "build | keep \\| U+2014 ORDER | enforced | home\\|first | "
            "First. (2026-12-07)\n"
            "build | :--- | --- | :---: | A colon makes a row. (2026-12-07)\n"
            "build | KEEP \\| U+2014 order | enforced | home\\|first | "
            "Second. (2026-12-07)\n"
        )
        self._expect(result, stdout=expected.encode())
        self.assertEqual(self._snapshot(), before)

        self.index.unlink()
        applied = self._apply(
            "build | keep \\| U+2014 ORDER | planned | wrong-home | "
            "First. (2026-12-07)\n"
            "build | KEEP \\| U+2014 order | prose-only | another-home | "
            "Second. (2026-12-07)\n"
        )
        self._expect(applied, stdout=f"{self.table}\n".encode())
        edited = (
            '| Keep \\| U+2014 order | Original; again 2026-12-07: "First."; '
            'again 2026-12-07: "Second." | home\\|first | '
            "check\\|strict | enforced |\r\n"
        )
        self.assertEqual(
            self.table.read_bytes(),
            (TABLE.replace("\n", "\r\n") + edited + duplicate + suffix).encode(),
        )
        self.assertFalse(self.index.exists())

    def test_lossless_fields_literal_paths_and_verbatim_add_source(self):
        raw_shared = str(self.root) + "/./shared"
        raw_table = str(self.root) + "/./corrections.md"
        quote = "  A \\| B \\ C \u2014 " + "\t\t\x00\x1f\x7f" + " tail  "
        clean_quote = "  A \\| B \\ C U+2014 " + "     " + " tail  "
        rule = "Paths | quotes"
        escaped_quote = clean_quote.replace("\\", "\\\\").replace("|", "\\|")
        result = self._propose([{"rule": rule, "quote": quote, "at": DATE}])
        expected_proposal = (
            "promote | Paths \\| quotes | paths_quotes | "
            + escaped_quote + " (2026-12-07)\n"
        )
        self._expect(result, stdout=expected_proposal.encode())

        applied = self._apply(result.stdout, table=raw_table, shared=raw_shared)
        self._expect(applied, stdout=(
            raw_shared + "/feedback_paths_quotes.md\n"
            + raw_shared + "/INDEX.md\n"
            + raw_table + "\n"
        ).encode())
        expected_feedback = (
            "---\n"
            "name: paths_quotes\n"
            f"description: {clean_quote}\n"
            "type: feedback\n"
            "scope: team-shared\n"
            "established: 2026-12-07\n"
            "---\n\n"
            "## The rule\n\n"
            f'Dorian, 2026-12-07: "{clean_quote}"\n\n'
            "## Why\n\n"
            "Dorian corrected this once; a second time makes it a build (XE-051).\n\n"
            "## Enforcement\n\n"
            "None.\n"
        )
        feedback = self.shared / "feedback_paths_quotes.md"
        self.assertEqual(feedback.read_bytes(), expected_feedback.encode())
        self.assertEqual(self.index.read_bytes(), (
            "# Feedback\n"
            f"- [Paths | quotes](feedback_paths_quotes.md) {clean_quote}\n"
        ).encode())
        cell_quote = clean_quote.replace("|", "\\|")
        self.assertEqual(self.table.read_bytes(), (
            TABLE
            + f'| Paths \\| quotes | "{cell_quote}" (2026-12-07) | '
            "_shared-memory/feedback_paths_quotes.md |  | prose-only |\n"
        ).encode())

        source = ' \tDorian, 2026-12-07: "A \\| B"\v  \r'
        linked_bytes = (
            "---\r\nname: source_rule\r\ndescription: Wrong fallback\r\n---\r\n"
            + source + "\r\n"
            + 'Dorian, 2026-12-08: "Wrong later line"\r\n'
        ).encode()
        linked = self.shared / "source.md"
        linked.write_bytes(linked_bytes)
        self.index.write_bytes(b"- [Source rule](source.md) Summary\n")
        escaped_source = source.replace("\\", "\\\\").replace("|", "\\|")
        result = self._propose()
        self._expect(result, stdout=(
            "add | Source rule | " + escaped_source
            + " | _shared-memory/source.md\n"
        ).encode())

        table_before = self.table.read_bytes()
        feedback_before = feedback.read_bytes()
        self.index.unlink()
        applied = self._apply(result.stdout, table=raw_table, shared=raw_shared)
        self._expect(applied, stdout=(raw_table + "\n").encode())
        cleaned_source = '  Dorian, 2026-12-07: "A \\| B"    '
        self.assertEqual(self.table.read_bytes(), table_before + (
            "| Source rule | " + cleaned_source.replace("|", "\\|")
            + " | _shared-memory/source.md |  | prose-only |\n"
        ).encode())
        self.assertFalse(self.index.exists())
        self.assertEqual(linked.read_bytes(), linked_bytes)
        self.assertEqual(feedback.read_bytes(), feedback_before)
        self.assertEqual(
            {p.name for p in self.shared.iterdir()},
            {"feedback_paths_quotes.md", "source.md"},
        )


if __name__ == "__main__":
    unittest.main()
