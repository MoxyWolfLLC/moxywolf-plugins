"""Black-box holdout tests; all fixtures and inspected files are external."""

import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


CORRECTIONS = "plugins/gstack-execution/scripts/corrections.py"
HOOK = "plugins/gstack-execution/scripts/pstack_hooks.py"
DATE = "2026-12-07"
HEADER = (
    "# Corrections\n\n"
    "| rule | source | prose home | check | status |\n"
    "| --- | --- | --- | --- | --- |\n"
)


def escaped(value):
    return value.replace("\\", "\\\\").replace("|", "\\|")


def feedback_document(slug, quote):
    return (
        f"---\nname: {slug}\ndescription: {quote}\n"
        f"type: feedback\nscope: team-shared\nestablished: {DATE}\n"
        f'---\n\n## The rule\n\nDorian, {DATE}: "{quote}"\n\n'
        "## Why\n\n"
        "Dorian corrected this once; a second time makes it a build (XE-051).\n\n"
        "## Enforcement\n\nNone.\n"
    ).encode("utf-8")


class Holdout(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix="correct-holdout-")
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.candidate = os.environ["GOAL_CANDIDATE"]
        self.home = self.root / "home"
        self.home.mkdir()
        self.env = os.environ.copy()
        self.env.update(
            HOME=str(self.home),
            GSTACK_HISTORY_DIR=str(self.root / "history"),
            CLAUDE_PLUGIN_DATA=str(self.root / "plugin-data"),
            GSTACK_PSTACK_HOOKS="on",
            PYTHONDONTWRITEBYTECODE="1",
            PYTHONIOENCODING="utf-8",
        )

    def fixture(self, name):
        folder = self.root / name
        folder.mkdir()
        self.shared = folder / "shared"
        self.shared.mkdir()
        self.index = self.shared / "INDEX.md"
        self.table = folder / "corrections.md"
        self.items = folder / "items.json"
        self.proposals = folder / "proposals.txt"
        self.index.write_bytes(b"# Shared memory\n")
        self.table.write_bytes(HEADER.encode("utf-8"))

    def invoke(self, script, *arguments, stdin=b"", env=None):
        return subprocess.run(
            [sys.executable, "-B", script, *map(str, arguments)],
            cwd=self.candidate,
            env=self.env if env is None else env,
            input=stdin,
            capture_output=True,
            timeout=120,
        )

    def result_is(self, result, code=0, stdout=b"", stderr=b""):
        self.assertEqual(
            (result.returncode, result.stdout, result.stderr),
            (code, stdout, stderr),
        )

    def snapshot(self):
        return {
            path.relative_to(self.root).as_posix(): path.read_bytes()
            for path in self.root.rglob("*")
            if path.is_file()
        }

    def write_items(self, items):
        self.items.write_bytes(
            json.dumps(items, ensure_ascii=False).encode("utf-8")
        )

    def propose(self, with_items=True):
        arguments = [
            "propose", "--index", self.index, "--table", self.table
        ]
        if with_items:
            arguments.extend(["--items", self.items])
        return self.invoke(CORRECTIONS, *arguments)

    def apply(self, table=None, shared=None):
        return self.invoke(
            CORRECTIONS,
            "apply",
            "--table", self.table if table is None else table,
            "--shared", self.shared if shared is None else shared,
            "--proposals", self.proposals,
        )

    def prompt(self, text, session, env=None):
        return self.invoke(
            HOOK,
            "prompt",
            stdin=json.dumps({
                "prompt": text,
                "session_id": session,
                "cwd": str(self.root),
            }).encode("utf-8"),
            env=env,
        )

    def test_hook_boundaries_deduplication_locations_and_exception_stream(self):
        history = Path(self.env["GSTACK_HISTORY_DIR"])
        history.mkdir()
        inbox = history / "corrections-inbox.jsonl"
        discarded = b'[]\nnull\n17\n"not an object"\n'
        inbox.write_bytes(discarded)
        positives = [
            "what part of" + "." * 119 + "\n" + "did you miss",
            "WHAT PART OF" + "." * 120 + "DON'T YOU GET",
            "what part of.don\u2019t you get",
            "what part of.dont you get",
            "Stop this.",
            "stop that.",
            "STOP ASKING.",
            "stop stopping.",
            "I approved it.",
            "I've already approved it.",
            "I\u2019ve approved it.",
            "Ive already approved it.",
            "I have already approved it.",
            "why did you pause",
            "why do you pause",
            "why are you pausing",
            "why would you pause",
            "you need to finish",
            "Again?\t\r\n",
            "bullshit",
            "prefix [CoRrEcTiOn] preserve this",
            "\u2003\t/correct",
            "\n/correct\tresume the GO-030 goal",
        ]
        expected = []
        for number, prompt in enumerate(positives):
            with self.subTest(prompt=prompt):
                session = f"positive-{number}"
                self.result_is(self.prompt(prompt, session))
                self.result_is(self.prompt(prompt, session))
                expected.append((session, prompt[:500]))
                raw = inbox.read_bytes()
                self.assertTrue(raw.startswith(discarded))
                records = [
                    json.loads(line)
                    for line in raw[len(discarded):].split(b"\n")
                    if line
                ]
                self.assertEqual(
                    [(r["session"], r["text"]) for r in records],
                    expected,
                )
                for record in records:
                    self.assertEqual(
                        set(record), {"at", "session", "cwd", "text"}
                    )
                    self.assertEqual(record["cwd"], str(self.root))
                    self.assertRegex(
                        record["at"],
                        r"\A\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z\Z",
                    )

        before = inbox.read_bytes()
        for prompt in (
            "what part of" + "." * 121 + "did you miss",
            "/corrections are due",
            "how's it going?",
            "what's going on?",
            "We ready to close this?",
        ):
            with self.subTest(negative=prompt):
                self.result_is(self.prompt(prompt, "negative"))
                self.assertEqual(inbox.read_bytes(), before)

        prefix = "[correction] " + "x" * 600
        self.result_is(self.prompt(prefix + "one", "long"))
        after_one = inbox.read_bytes()
        self.result_is(self.prompt(prefix + "two", "long"))
        self.assertEqual(inbox.read_bytes(), after_one)
        self.result_is(self.prompt(prefix + "two", "another-session"))
        records = [
            json.loads(line)
            for line in inbox.read_bytes()[len(discarded):].split(b"\n")
            if line
        ]
        self.assertEqual(
            [(r["session"], r["text"]) for r in records[-2:]],
            [("long", prefix[:500]), ("another-session", prefix[:500])],
        )

        for location in ("history", "plugin", "home"):
            with self.subTest(location=location):
                base = self.root / f"fallback-{location}"
                base.mkdir()
                home = base / "home"
                home.mkdir()
                history_dir = base / "history"
                plugin_dir = base / "plugin"
                env = dict(self.env, HOME=str(home))
                env.pop("GSTACK_HISTORY_DIR", None)
                env.pop("CLAUDE_PLUGIN_DATA", None)
                if location == "history":
                    env["GSTACK_HISTORY_DIR"] = str(history_dir)
                    env["CLAUDE_PLUGIN_DATA"] = str(plugin_dir)
                    target = history_dir
                elif location == "plugin":
                    env["CLAUDE_PLUGIN_DATA"] = str(plugin_dir)
                    target = plugin_dir
                else:
                    target = home / ".gstack"
                self.result_is(
                    self.prompt("[correction] destination", location, env)
                )
                paths = list(base.rglob("corrections-inbox.jsonl"))
                self.assertEqual(paths, [target / "corrections-inbox.jsonl"])
                record = json.loads(paths[0].read_bytes())
                self.assertEqual(record["session"], location)

        blocked = self.root / "not-a-directory"
        blocked.write_bytes(b"leave intact")
        env = dict(self.env, GSTACK_HISTORY_DIR=str(blocked))
        result = self.prompt("/correct resume the GO-030 goal", "error", env)
        self.assertEqual(result.returncode, 0)
        self.assertEqual(result.stdout, b"")
        self.assertTrue(result.stderr)
        self.assertEqual(blocked.read_bytes(), b"leave intact")

    def test_propose_orders_groups_and_uses_exact_rule_and_source_semantics(self):
        self.fixture("propose")
        self.index.write_bytes(
            b"# Shared memory\r\n"
            b"Not an index entry\r\n"
            b"- [Archive](feedback_archive.md) summary\r\n"
            b"- [Fallback](feedback_fallback.md) summary\r\n"
            b"- [Missing](feedback_missing.md) summary\r\n"
        )
        source = '\t2026-12-06: "Keep A \\| B \u2014 now"\v\r\t  \r'
        (self.shared / "feedback_archive.md").write_bytes(
            (
                "---\r\nname: canonical_archive\r\n"
                "description: do not select this\r\n---\r\n"
                + source + "\r\n"
                + '2026-12-07: "Do not select this either"\r\n'
            ).encode("utf-8")
        )
        (self.shared / "feedback_fallback.md").write_bytes(
            b"---\r\nname: fallback_name\r\n"
            b"description: 'Keep | fallback'  \r\n---\r\n"
            b'description: "Not frontmatter"\r\n'
        )
        self.table.write_bytes(
            (
                HEADER
                + "| Repeat U+2014 rule | first | first-home | check | enforced |\n"
                + "| REPEAT U+2014 RULE | second | second-home | other | planned |\n"
                + "| Keep gaps | old | gap-home | gap-check | prose-only |\n"
                + "| Stra\u00dfe | old | street-home | street-check | planned |\n"
            ).encode("utf-8")
        )
        self.write_items([
            {"rule": " Repeat \u2014 rule ", "quote": "First repeat", "at": DATE},
            {"rule": "Keep\tgaps", "quote": "New\t\tquote", "at": DATE},
            {"rule": "canonical_archive", "quote": "Already named", "at": DATE},
            {"rule": "Archive", "quote": "Already indexed", "at": DATE},
            {"rule": "STRASSE", "quote": "Not casefold equality", "at": DATE},
            {"rule": "Keep  gaps", "quote": "Do not collapse spaces", "at": DATE},
            {"rule": "Keep\tgaps", "quote": "Another quote", "at": DATE},
            {"rule": "repeat U+2014 rule", "quote": "Second repeat", "at": DATE},
        ])
        before = self.snapshot()
        expected = (
            "add | Archive | "
            + escaped(source.replace("\u2014", "U+2014"))
            + " | _shared-memory/feedback_archive.md\n"
            + r"add | Fallback | Keep \| fallback | "
            + "_shared-memory/feedback_fallback.md\n"
            + "add | Missing |  | _shared-memory/feedback_missing.md\n"
            + f"promote | Keep gaps | keep_gaps | New  quote ({DATE})\n"
            + f"promote | STRASSE | strasse | Not casefold equality ({DATE})\n"
            + f"promote | Keep  gaps | keep_gaps | Do not collapse spaces ({DATE})\n"
            + f"promote | Keep gaps | keep_gaps | Another quote ({DATE})\n"
            + f"build | Repeat U+2014 rule | enforced | first-home | First repeat ({DATE})\n"
            + f"build | repeat U+2014 rule | enforced | first-home | Second repeat ({DATE})\n"
        ).encode("utf-8")
        self.result_is(self.propose(), stdout=expected)
        self.assertEqual(self.snapshot(), before)

    def test_round_trip_preserves_bytes_paths_quotes_and_repeated_build_order(self):
        for number, (status, ending) in enumerate((
            ("enforced", "\r\n"),
            ("prose-only", ""),
        )):
            with self.subTest(status=status, ending=ending):
                self.fixture(f"roundtrip-{number}")
                header = HEADER.replace("\n", "\r\n")
                old_source = r"old \| evidence"
                old_check = "check \u2014 " + r"\| keep"
                row = (
                    f"| Known | {old_source} | old-home | {old_check} | "
                    f"{status} |\r\n"
                )
                duplicate = (
                    "| KNOWN | duplicate | other-home | other-check | planned |\r\n"
                )
                tail = "Preserve\tthis\rliteral  " + ending
                original = header + row + duplicate + tail
                self.table.write_bytes(original.encode("utf-8"))
                self.index.write_bytes(b"# Shared\r\nunterminated")

                quote = "  " + r"A \| B \\| C \\\| D \tail" + "\t\t\x00\u2014  "
                clean_quote = "  " + r"A \| B \\| C \\\| D \tail" + "   U+2014  "
                self.write_items([
                    {"rule": "Known", "quote": "first", "at": DATE},
                    {"rule": "Wire \u2014 data", "quote": quote, "at": DATE},
                    {"rule": "KNOWN", "quote": " second ", "at": DATE},
                ])
                proposal = self.propose()
                expected_proposals = (
                    "promote | Wire U+2014 data | wire_data | "
                    + escaped(clean_quote) + f" ({DATE})\n"
                    + f"build | Known | {status} | old-home | first ({DATE})\n"
                    + f"build | KNOWN | {status} | old-home |  second  ({DATE})\n"
                ).encode("utf-8")
                self.result_is(proposal, stdout=expected_proposals)
                self.proposals.write_bytes(
                    proposal.stdout.replace(
                        f" | {status} | old-home | ".encode("utf-8"),
                        b" | ignored-status | ignored-home | ",
                    )
                )

                shared_arg = str(self.shared.parent) + "/./shared"
                table_arg = str(self.table.parent) + "/./corrections.md"
                feedback = self.shared / "feedback_wire_data.md"
                before = self.snapshot()
                self.result_is(
                    self.apply(table=table_arg, shared=shared_arg),
                    stdout=(
                        f"{shared_arg}/feedback_wire_data.md\n"
                        f"{shared_arg}/INDEX.md\n{table_arg}\n"
                    ).encode("utf-8"),
                )
                self.assertEqual(
                    feedback.read_bytes(),
                    feedback_document("wire_data", clean_quote),
                )
                self.assertEqual(
                    self.index.read_bytes(),
                    (
                        "# Shared\r\nunterminated\n"
                        "- [Wire U+2014 data](feedback_wire_data.md) "
                        + clean_quote + "\n"
                    ).encode("utf-8"),
                )
                final_status = "enforced" if status == "enforced" else "planned"
                new_source = (
                    old_source + f'; again {DATE}: "first"'
                    + f'; again {DATE}: " second "'
                )
                edited = (
                    f"| Known | {new_source} | old-home | {old_check} | "
                    f"{final_status} |\r\n"
                )
                append_ending = ending or "\n"
                appended = (
                    '| Wire U+2014 data | "'
                    + clean_quote.replace("|", r"\|")
                    + f'" ({DATE}) | _shared-memory/feedback_wire_data.md | '
                    + " | prose-only |" + append_ending
                )
                expected_table = (
                    header + edited + duplicate + tail
                    + ("" if ending else "\n") + appended
                )
                self.assertEqual(
                    self.table.read_bytes(), expected_table.encode("utf-8")
                )
                after = self.snapshot()
                changed = {
                    name for name in set(before) | set(after)
                    if before.get(name) != after.get(name)
                }
                self.assertEqual(
                    changed,
                    {
                        path.relative_to(self.root).as_posix()
                        for path in (feedback, self.index, self.table)
                    },
                )

                self.index.unlink()
                self.proposals.write_bytes(
                    b"\n"
                    b"add | Later | source | later-home\r\n"
                    b"build | Known | nonsense | ignored | last (2026-12-08)\r\n"
                )
                self.result_is(
                    self.apply(),
                    stdout=f"{self.table}\n".encode("utf-8"),
                )
                expected_table = expected_table.replace(
                    new_source,
                    new_source + '; again 2026-12-08: "last"',
                    1,
                )
                expected_table += (
                    "| Later | source | later-home |  | prose-only |"
                    + append_ending
                )
                self.assertEqual(
                    self.table.read_bytes(), expected_table.encode("utf-8")
                )
                self.assertFalse(self.index.exists())
                self.assertEqual(
                    feedback.read_bytes(),
                    feedback_document("wire_data", clean_quote),
                )

    def test_propose_errors_have_exact_exit_streams_and_no_partial_output(self):
        invalid_items = [
            {},
            {"rule": "X", "quote": "Q"},
            {"rule": "", "quote": "Q", "at": DATE},
            {"rule": " \t ", "quote": "Q", "at": DATE},
            {"rule": 42, "quote": "Q", "at": DATE},
            {"rule": "X", "quote": "", "at": DATE},
            {"rule": "X", "quote": "\t\r\n", "at": DATE},
            {"rule": "X", "quote": None, "at": DATE},
            {"rule": "X", "quote": "Q", "at": DATE + "\n"},
            {"rule": "X", "quote": "Q", "at": DATE + "\r"},
            {"rule": "X", "quote": "Q", "at": "2026-1-07"},
            {"rule": "X", "quote": "Q", "at": 20261207},
            {"rule": "\u2014", "quote": "Q", "at": DATE},
        ]
        cases = [("item", item) for item in invalid_items]
        cases += [
            ("row", "| a | b | c | d |\n"),
            ("row", "| :--- | --- | --- | --- |\n"),
            ("row", "| a | b | c | d | e | f |\n"),
            ("json", b"{"),
            ("json", b"\xff"),
        ]
        cases += [
            (kind, target)
            for kind in ("missing", "utf8")
            for target in ("index", "table", "items")
        ]
        for number, (kind, value) in enumerate(cases):
            with self.subTest(kind=kind, value=value):
                self.fixture(f"propose-error-{number}")
                self.index.write_bytes(
                    b"- [Would add](feedback_absent.md) summary\n"
                )
                valid = {"rule": "Would promote", "quote": "Q", "at": DATE}
                self.write_items([valid])
                if kind == "item":
                    self.write_items([valid, value])
                    message = "bad item 1"
                elif kind == "row":
                    self.table.write_bytes((HEADER + value).encode("utf-8"))
                    message = "bad row 5"
                elif kind == "json":
                    self.items.write_bytes(value)
                    message = f"cannot read {self.items}"
                else:
                    path = getattr(self, value)
                    if kind == "missing":
                        path.unlink()
                    else:
                        path.write_bytes(b"\xff")
                    message = f"cannot read {path}"
                before = self.snapshot()
                self.result_is(
                    self.propose(),
                    code=2,
                    stderr=(message + "\n").encode("utf-8"),
                )
                self.assertEqual(self.snapshot(), before)

    def test_apply_preflights_every_line_before_writing_any_file(self):
        prefix = (
            "add | Added | source | home\n"
            f"promote | Fresh | fresh | quote ({DATE})\n"
            f"build | Known | ignored | ignored | again ({DATE})\n"
            "\n"
        )
        invalid_lines = [
            "status | Known | planned | check",
            "add | Rule | source",
            "add | Rule | source | home | extra",
            "add |  | source | home",
            f"promote | Rule |  | quote ({DATE})",
            f"promote |  | slug | quote ({DATE})",
            "promote | Rule | slug | quote",
            f"promote | Rule | slug | quote ({DATE}) trailing",
            "promote | Rule | slug | quote (2026-1-07)",
            "build | Known | ignored | ignored",
            "build | Known | ignored | ignored | quote",
            "add|Rule|source|home",
        ]
        cases = [("proposal", line) for line in invalid_lines]
        cases += [
            ("duplicate", f"promote | Other | fresh | quote ({DATE})"),
            ("exists", f"promote | Existing | occupied | quote ({DATE})"),
            ("no-row", f"build | Absent | ignored | ignored | quote ({DATE})"),
            ("row", "| a | b | c | d |\n"),
        ]
        cases += [
            (kind, target)
            for kind in ("missing", "utf8")
            for target in ("table", "index", "proposals")
        ]
        for number, (kind, value) in enumerate(cases):
            with self.subTest(kind=kind, value=value):
                self.fixture(f"apply-error-{number}")
                self.table.write_bytes(
                    (
                        HEADER
                        + "| Known | old | home | keep-check | prose-only |\n"
                    ).encode("utf-8")
                )
                occupied = self.shared / "feedback_occupied.md"
                occupied.write_bytes(b"Never overwrite.\r\n")
                self.proposals.write_bytes(
                    (prefix + (value + "\n" if kind in {
                        "proposal", "duplicate", "exists", "no-row"
                    } else "")).encode("utf-8")
                )
                if kind == "proposal":
                    message = "bad proposal 5"
                elif kind == "duplicate":
                    message = f"exists {self.shared / 'feedback_fresh.md'}"
                elif kind == "exists":
                    message = f"exists {occupied}"
                elif kind == "no-row":
                    message = "no row Absent"
                elif kind == "row":
                    self.table.write_bytes((HEADER + value).encode("utf-8"))
                    message = "bad row 5"
                else:
                    path = getattr(self, value)
                    if kind == "missing":
                        path.unlink()
                    else:
                        path.write_bytes(b"\xff")
                    message = f"cannot read {path}"
                before = self.snapshot()
                self.result_is(
                    self.apply(),
                    code=2,
                    stderr=(message + "\n").encode("utf-8"),
                )
                self.assertEqual(self.snapshot(), before)


if __name__ == "__main__":
    unittest.main()
