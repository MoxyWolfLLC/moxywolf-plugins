# drafted-by: gpt/gpt-6-astra
"""Black-box goal tests. Draft only; execution has not been verified."""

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
HEADER = (
    "| Rule | Source | Prose home | Check | Status |\n"
    "| --- | --- | --- | --- | --- |\n"
)


def wire(value):
    return value.replace("\\", "\\\\").replace("|", "\\|")


def feedback(slug, quote):
    return (
        "---\n"
        f"name: {slug}\n"
        f"description: {quote}\n"
        "type: feedback\n"
        "scope: team-shared\n"
        f"established: {DATE}\n"
        "---\n"
        "\n"
        "## The rule\n"
        "\n"
        f'Dorian, {DATE}: "{quote}"\n'
        "\n"
        "## Why\n"
        "\n"
        "Dorian corrected this once; a second time makes it a build (XE-051).\n"
        "\n"
        "## Enforcement\n"
        "\n"
        "None.\n"
    ).encode("utf-8")


class _Sandbox(unittest.TestCase):
    def setUp(self):
        self.candidate = os.path.abspath(os.environ["GOAL_CANDIDATE"])
        temporary = tempfile.TemporaryDirectory(prefix="correct-captures-")
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.shared = self.root / "shared"
        self.shared.mkdir()
        self.index = self.shared / "INDEX.md"
        self.table = self.root / "corrections.md"
        self.items = self.root / "items.json"
        self.proposals = self.root / "proposals.txt"
        self.index.write_bytes(b"# Shared memory\n")
        self.table.write_bytes(HEADER.encode("utf-8"))
        self.env = os.environ.copy()
        self.env.update({
            "HOME": str(self.root),
            "GSTACK_HISTORY_DIR": str(self.root / "history"),
            "CLAUDE_PLUGIN_DATA": str(self.root / "plugin-data"),
            "GSTACK_PSTACK_HOOKS": "on",
            "PYTHONDONTWRITEBYTECODE": "1",
            "PYTHONIOENCODING": "utf-8",
        })

    def run_program(self, script, *args, stdin=b""):
        return subprocess.run(
            [sys.executable, script, *(str(arg) for arg in args)],
            cwd=self.candidate,
            env=self.env,
            input=stdin,
            capture_output=True,
            timeout=120,
        )

    def success(self, result):
        self.assertEqual(
            result.returncode, 0,
            f"stdout={result.stdout!r}\nstderr={result.stderr!r}",
        )
        self.assertEqual(result.stderr, b"")

    def missing_cli(self, result):
        # The baseline has no corrections.py. Only invariants permit this
        # precise interpreter refusal; every outcome requires CLI success.
        path = os.path.join(self.candidate, SCRIPT)
        diagnostic = (
            f": can't open file '{path}': "
            "[Errno 2] No such file or directory\n"
        ).encode("utf-8")
        return (
            result.returncode == 2
            and result.stdout == b""
            and result.stderr.endswith(diagnostic)
        )

    def write_items(self, items):
        self.items.write_bytes(
            json.dumps(items, ensure_ascii=False).encode("utf-8")
        )

    def propose(self, items=None):
        args = ["propose", "--index", self.index, "--table", self.table]
        if items is not None:
            self.write_items(items)
            args.extend(["--items", self.items])
        return self.run_program(SCRIPT, *args)

    def apply(self, proposals):
        if isinstance(proposals, str):
            proposals = proposals.encode("utf-8")
        self.proposals.write_bytes(proposals)
        return self.run_program(
            SCRIPT, "apply", "--table", self.table,
            "--shared", self.shared, "--proposals", self.proposals,
        )

    def snapshot(self):
        return {
            str(path.relative_to(self.root)): path.read_bytes()
            for path in self.root.rglob("*")
            if path.is_file()
        }

    def assert_paths(self, result, *paths):
        self.assertEqual(
            result.stdout,
            "".join(f"{path}\n" for path in paths).encode("utf-8"),
        )

    def round_trip(self, rule, slug, quote, written_quote):
        result = self.propose([
            {"rule": rule, "quote": quote, "at": DATE},
        ])
        self.success(result)
        self.assertEqual(
            result.stdout,
            (
                f"promote | {wire(rule)} | {slug} | "
                f"{wire(written_quote)} ({DATE})\n"
            ).encode("utf-8"),
        )
        applied = self.apply(result.stdout)
        self.success(applied)
        target = self.shared / f"feedback_{slug}.md"
        self.assert_paths(applied, target, self.index, self.table)
        self.assertEqual(target.read_bytes(), feedback(slug, written_quote))
        self.assertEqual(
            self.index.read_bytes(),
            (
                "# Shared memory\n"
                f"- [{rule}](feedback_{slug}.md) {written_quote}\n"
            ).encode("utf-8"),
        )
        table_quote = written_quote.replace("|", "\\|")
        self.assertEqual(
            self.table.read_bytes(),
            (
                HEADER
                + f'| {rule} | "{table_quote}" ({DATE}) | '
                f"_shared-memory/feedback_{slug}.md |  | prose-only |\n"
            ).encode("utf-8"),
        )


class Hook(_Sandbox):
    def prompt(self, text, session="session-one"):
        return self.run_program(
            HOOK, "prompt",
            stdin=json.dumps({
                "prompt": text,
                "session_id": session,
                "cwd": str(self.root),
            }).encode("utf-8"),
        )

    def inbox(self):
        path = self.root / "history" / "corrections-inbox.jsonl"
        if not path.exists():
            return []
        return [
            json.loads(line)
            for line in path.read_bytes().decode("utf-8").split("\n")
            if line
        ]

    def test_dorians_corrections_are_logged(self):
        """Scenario: Given the prompt `What part of I approved everything and you need to push all of this into main and production for me to test? Did you miss?`, then the hook writes one inbox line holding it
        Scenario: Given the prompt `You've GOT to stop this bullshit of stopping and asking for me to approve PRs.`, then the hook writes one inbox line holding it
        """
        prompts = [
            "What part of I approved everything and you need to push all of "
            "this into main and production for me to test? Did you miss?",
            "You've GOT to stop this bullshit of stopping and asking "
            "for me to approve PRs.",
            "[correction] use tabs",
            "/correct the table",
        ]
        for number, prompt in enumerate(prompts, 1):
            with self.subTest(prompt=prompt):
                result = self.prompt(prompt)
                self.success(result)
                self.assertEqual(result.stdout, b"")
                rows = self.inbox()
                self.assertEqual(len(rows), number)
                self.assertEqual(set(rows[-1]), {"at", "session", "cwd", "text"})
                self.assertEqual(rows[-1]["text"], prompt)
                self.assertEqual(rows[-1]["session"], "session-one")
                self.assertEqual(rows[-1]["cwd"], str(self.root))
                self.assertRegex(
                    rows[-1]["at"],
                    r"\A\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z\Z",
                )

        result = self.prompt(prompts[0])
        self.success(result)
        self.assertEqual(result.stdout, b"")
        self.assertEqual(len(self.inbox()), len(prompts))

        result = self.prompt(prompts[0], session="session-two")
        self.success(result)
        self.assertEqual(result.stdout, b"")
        self.assertEqual(len(self.inbox()), len(prompts) + 1)
        self.assertEqual(self.inbox()[-1]["session"], "session-two")
        self.assertEqual(self.inbox()[-1]["text"], prompts[0])

    def test_plain_prompts_are_not_logged(self):
        """Scenario: Given the prompts `how's it going?`, `what's going on?` and `We ready to close this?`, then the hook writes nothing"""
        for prompt in (
            "how's it going?",
            "what's going on?",
            "We ready to close this?",
            "/corrections are due",
        ):
            with self.subTest(prompt=prompt):
                result = self.prompt(prompt)
                self.success(result)
                self.assertEqual(result.stdout, b"")
                self.assertEqual(self.inbox(), [])
        path = self.root / "history" / "corrections-inbox.jsonl"
        if path.exists():
            self.assertEqual(path.read_bytes(), b"")

    def test_correct_prefix_prints_nothing(self):
        """Scenario: Given the prompt `/correct resume the GO-030 goal`, then the hook writes one inbox line and prints nothing to stdout"""
        prompt = "/correct resume the GO-030 goal"
        result = self.prompt(prompt)
        self.success(result)
        self.assertEqual(result.stdout, b"")
        rows = self.inbox()
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["text"], prompt)
        self.assertEqual(rows[0]["session"], "session-one")
        self.assertEqual(rows[0]["cwd"], str(self.root))


class Propose(_Sandbox):
    def test_new_rule_is_promoted(self):
        """Scenario: Given an items file naming a rule that is in neither the index nor the table, then propose prints one `promote` line for it with its slug, quote and date"""
        self.write_items([{
            "rule": "Verify before claiming success",
            "quote": "Show me the actual result.",
            "at": DATE,
        }])
        before = self.snapshot()
        result = self.run_program(
            SCRIPT, "propose", "--index", self.index,
            "--table", self.table, "--items", self.items,
        )
        self.success(result)
        self.assertEqual(
            result.stdout,
            b"promote | Verify before claiming success | "
            b"verify_before_claiming_success | "
            b"Show me the actual result. (2026-12-07)\n",
        )
        self.assertEqual(self.snapshot(), before)

    def test_repeated_rule_is_a_build(self):
        """Scenario: Given an items file naming a rule that already has a table row, then propose prints one `build` line for it with the row's status and prose home"""
        for status in ("prose-only", "enforced"):
            with self.subTest(status=status):
                self.table.write_bytes((
                    HEADER
                    + '| Verify results | "First sighting" (2026-12-01) | '
                    f"_shared-memory/feedback_verify.md | checks/verify.py | {status} |\n"
                    + "| VERIFY RESULTS | Duplicate | elsewhere.md | other.py | planned |\n"
                ).encode("utf-8"))
                result = self.propose([{
                    "rule": "verify results",
                    "quote": "Run the check again.",
                    "at": DATE,
                }])
                self.success(result)
                self.assertEqual(
                    result.stdout,
                    (
                        f"build | verify results | {status} | "
                        "_shared-memory/feedback_verify.md | "
                        "Run the check again. (2026-12-07)\n"
                    ).encode("utf-8"),
                )

    def test_nothing_to_propose_prints_nothing(self):
        """Scenario: Given no items and an index whose every rule has a row, then propose prints nothing and exits 0"""
        self.index.write_bytes(
            b"- [Verify results](feedback_verify.md) Check the result.\n"
        )
        (self.shared / "feedback_verify.md").write_bytes(
            b'---\nname: verify_results\ndescription: "Check the result."\n---\n'
        )
        self.table.write_bytes((
            HEADER
            + "| Verify results | First sighting | "
            "_shared-memory/feedback_verify.md |  | prose-only |\n"
        ).encode("utf-8"))
        before = self.snapshot()
        result = self.propose()
        self.assertEqual(result.stdout, b"")
        self.assertEqual(self.snapshot(), before)
        if not self.missing_cli(result):
            self.success(result)

    def test_two_items_with_one_new_rule_are_two_promotes(self):
        """Scenario: Given two items with different quotes and the same new rule, then propose prints two `promote` lines, one per item, with the same slug"""
        result = self.propose([
            {"rule": "Verify results", "quote": "Show the result.", "at": DATE},
            {"rule": "Verify results", "quote": "Run the real check.", "at": DATE},
        ])
        self.success(result)
        self.assertEqual(
            result.stdout,
            b"promote | Verify results | verify_results | "
            b"Show the result. (2026-12-07)\n"
            b"promote | Verify results | verify_results | "
            b"Run the real check. (2026-12-07)\n",
        )

    def test_add_source_line_is_verbatim_with_tabs(self):
        """Scenario: Given a feedback file whose dated quoted line holds tabs and trailing spaces, then the `add` line's source field is that line with its tabs and spaces intact"""
        source = ' \tDorian, 2026-12-07: "Keep\t\tthe evidence."  '
        self.index.write_bytes(
            b"- [Keep evidence](feedback_evidence.md) Retain evidence.\n"
        )
        (self.shared / "feedback_evidence.md").write_bytes((
            "---\r\nname: keep_evidence\r\n"
            "description: This is not the dated source.\r\n---\r\n"
            + source + "\r\n"
            + 'Dorian, 2026-12-08: "Do not select this later line."\r\n'
        ).encode("utf-8"))
        before = self.snapshot()
        result = self.propose()
        self.success(result)
        self.assertEqual(
            result.stdout,
            (
                f"add | Keep evidence | {source} | "
                "_shared-memory/feedback_evidence.md\n"
            ).encode("utf-8"),
        )
        self.assertEqual(self.snapshot(), before)


class Apply(_Sandbox):
    def test_promote_writes_feedback_index_and_row(self):
        """Scenario: Given a `promote` proposal applied, then the shared folder holds a new feedback file, INDEX.md gained its line, and the table gained a `prose-only` row for it"""
        result = self.apply(
            "promote | Verify results | verify_results | "
            "Show me the result. (2026-12-07)\n"
        )
        self.success(result)
        target = self.shared / "feedback_verify_results.md"
        self.assert_paths(result, target, self.index, self.table)
        self.assertEqual(
            target.read_bytes(),
            feedback("verify_results", "Show me the result."),
        )
        self.assertEqual(
            self.index.read_bytes(),
            b"# Shared memory\n"
            b"- [Verify results](feedback_verify_results.md) Show me the result.\n",
        )
        self.assertEqual(
            self.table.read_bytes(),
            (
                HEADER
                + '| Verify results | "Show me the result." (2026-12-07) | '
                "_shared-memory/feedback_verify_results.md |  | prose-only |\n"
            ).encode("utf-8"),
        )
        self.assertEqual(
            set(self.snapshot()),
            {
                "shared/INDEX.md",
                "shared/feedback_verify_results.md",
                "corrections.md",
                "proposals.txt",
            },
        )

    def test_build_sets_planned_and_keeps_check(self):
        """Scenario: Given a `build` proposal applied, then that row's status is `planned`, its source cell ends with the new sighting, and its check cell is unchanged"""
        for original_status, final_status in (
            ("prose-only", "planned"),
            ("enforced", "enforced"),
        ):
            with self.subTest(status=original_status):
                duplicate = (
                    "| VERIFY RESULTS | Second row | second.md | second.py | prose-only |\n"
                )
                self.table.write_bytes((
                    HEADER
                    + '| Verify results | "Original" (2026-12-01) | '
                    "_shared-memory/feedback_verify.md | "
                    f"checks/verify.py --strict | {original_status} |\n"
                    + duplicate
                ).encode("utf-8"))
                index_before = self.index.read_bytes()
                result = self.apply(
                    "build | verify results | ignored | ignored.md | "
                    "Run it again. (2026-12-07)\n"
                    "build | Verify results | ignored | ignored.md | "
                    "Keep the evidence. (2026-12-07)\n"
                )
                self.success(result)
                self.assert_paths(result, self.table)
                self.assertEqual(
                    self.table.read_bytes(),
                    (
                        HEADER
                        + '| Verify results | "Original" (2026-12-01); '
                        'again 2026-12-07: "Run it again."; '
                        'again 2026-12-07: "Keep the evidence." | '
                        "_shared-memory/feedback_verify.md | "
                        f"checks/verify.py --strict | {final_status} |\n"
                        + duplicate
                    ).encode("utf-8"),
                )
                self.assertEqual(self.index.read_bytes(), index_before)

    def test_never_overwrites_a_feedback_file_or_writes_an_em_dash(self):
        """Scenario: A feedback file that already exists being overwritten by apply must never happen
        Scenario: An em dash character written into the table or a feedback file by apply must never happen
        """
        existing = self.shared / "feedback_existing.md"
        existing.write_bytes(b"Existing feedback must remain byte-for-byte.\r\n")
        proposals = (
            "promote | Fresh rule | fresh_rule | New evidence. (2026-12-07)\n"
            "promote | Existing rule | existing | Replace it. (2026-12-07)\n"
        )
        self.proposals.write_bytes(proposals.encode("utf-8"))
        before = self.snapshot()
        result = self.apply(proposals)
        self.assertEqual(result.stdout, b"")
        self.assertEqual(self.snapshot(), before)
        if not self.missing_cli(result):
            self.assertEqual(result.returncode, 2, result.stderr)
            self.assertEqual(
                result.stderr, f"exists {existing}\n".encode("utf-8")
            )

        proposals = (
            "promote | Evidence \u2014 first | evidence_first | "
            "Verify \u2014 then report. (2026-12-07)\n"
        )
        self.proposals.write_bytes(proposals.encode("utf-8"))
        before = self.snapshot()
        result = self.apply(proposals)
        if self.missing_cli(result):
            self.assertEqual(self.snapshot(), before)
        else:
            self.success(result)
            target = self.shared / "feedback_evidence_first.md"
            self.assertEqual(
                target.read_bytes(),
                feedback("evidence_first", "Verify U+2014 then report."),
            )
            self.assertIn(
                b"| Evidence U+2014 first | "
                b'"Verify U+2014 then report." (2026-12-07) |',
                self.table.read_bytes(),
            )
        for path in [self.table, self.index, *self.shared.glob("feedback_*.md")]:
            with self.subTest(path=path.name):
                self.assertNotIn("\u2014".encode("utf-8"), path.read_bytes())
        self.assertEqual(
            existing.read_bytes(),
            b"Existing feedback must remain byte-for-byte.\r\n",
        )

    def test_crlf_lines_stay_byte_for_byte(self):
        """Scenario: Given a table whose lines end in CRLF and a `build` proposal applied, then every untouched line keeps its CRLF bytes and only the edited row changes"""
        prefix = (
            b"# Corrections  \r\n\r\n"
            + HEADER.replace("\n", "\r\n").encode("utf-8")
            + b"| Leave alone | A\\|B | other.md | check.py | enforced |\r\n"
        )
        row = (
            b"| Verify results | Original | feedback.md | check.py | prose-only |\r\n"
        )
        suffix = b"\r\nKeep\tthese trailing spaces.  \r\n"
        self.table.write_bytes(prefix + row + suffix)
        result = self.apply(
            "build | Verify results | prose-only | feedback.md | "
            "Run it. (2026-12-07)\n"
        )
        self.success(result)
        self.assert_paths(result, self.table)
        self.assertEqual(
            self.table.read_bytes(),
            prefix
            + b'| Verify results | Original; again 2026-12-07: "Run it." | '
            b"feedback.md | check.py | planned |\r\n"
            + suffix,
        )

    def test_unterminated_last_line_gets_lf_appends(self):
        r"""Scenario: Given a table whose last line has no terminator and whose earlier lines end in CRLF, then an appended row is preceded by `\n` and ends in `\n`, and the earlier lines keep their CRLF"""
        original = (
            HEADER.replace("\n", "\r\n")
            + "| Existing | Original | old.md | old.py | enforced |"
        ).encode("utf-8")
        self.table.write_bytes(original)
        result = self.apply(
            "add | First addition | First source | first.md\n"
            "add | Second addition | Second source | second.md\n"
        )
        self.success(result)
        self.assert_paths(result, self.table)
        self.assertEqual(
            self.table.read_bytes(),
            original
            + b"\n| First addition | First source | first.md |  | prose-only |\n"
            b"| Second addition | Second source | second.md |  | prose-only |\n",
        )

    def test_em_dash_rule_round_trips_to_a_build(self):
        """Scenario: Given a table row whose rule holds the text `U+2014` and an item whose rule holds the em dash character in that place, then propose prints a `build` line and apply finds that row"""
        self.table.write_bytes((
            HEADER
            + "| Verify U+2014 then report | Original | feedback.md | "
            "checks/verify.py | prose-only |\n"
        ).encode("utf-8"))
        result = self.propose([{
            "rule": "Verify \u2014 then report",
            "quote": "Run the actual check.",
            "at": DATE,
        }])
        self.success(result)
        self.assertEqual(
            result.stdout,
            b"build | Verify U+2014 then report | prose-only | feedback.md | "
            b"Run the actual check. (2026-12-07)\n",
        )
        applied = self.apply(result.stdout)
        self.success(applied)
        self.assert_paths(applied, self.table)
        self.assertEqual(
            self.table.read_bytes(),
            (
                HEADER
                + "| Verify U+2014 then report | Original; "
                'again 2026-12-07: "Run the actual check." | '
                "feedback.md | checks/verify.py | planned |\n"
            ).encode("utf-8"),
        )

    def test_quote_spaces_survive_the_round_trip(self):
        """Scenario: Given an item whose quote starts and ends with two spaces, then the `promote` line and the feedback file carry those spaces"""
        self.round_trip(
            "Preserve quote spaces",
            "preserve_quote_spaces",
            "  Keep these spaces.  ",
            "  Keep these spaces.  ",
        )

    def test_each_control_character_becomes_one_space(self):
        """Scenario: Given an item whose quote holds two tab characters side by side, then the `promote` line and the feedback file hold two spaces in their place, one per character"""
        self.round_trip(
            "Preserve control positions",
            "preserve_control_positions",
            "Keep\t\ttwo spaces.",
            "Keep  two spaces.",
        )

    def test_content_cr_before_the_terminator_survives(self):
        """Scenario: Given a feedback file whose dated quoted line ends in a CR before its LF terminator, then the `add` line's source field is that line verbatim, CR included, and after apply the table cell holds that line with one space in the CR's place, so the cell ends in that space before its ` |`, and nothing else is lost"""
        self.index.write_bytes(
            b"- [Preserve content CR](feedback_content_cr.md) Keep every character.\n"
        )
        source = 'Dorian, 2026-12-07: "Keep every character."\r'
        # The final CRLF is the terminator; the preceding CR is content.
        (self.shared / "feedback_content_cr.md").write_bytes(
            b"---\r\nname: preserve_content_cr\r\n"
            b"description: Keep every character.\r\n---\r\n"
            + source.encode("utf-8") + b"\r\n"
        )
        result = self.propose()
        self.success(result)
        self.assertEqual(
            result.stdout,
            (
                f"add | Preserve content CR | {source} | "
                "_shared-memory/feedback_content_cr.md\n"
            ).encode("utf-8"),
        )
        applied = self.apply(result.stdout)
        self.success(applied)
        self.assertEqual(
            self.table.read_bytes(),
            (
                HEADER
                + '| Preserve content CR | Dorian, 2026-12-07: '
                '"Keep every character."  | '
                "_shared-memory/feedback_content_cr.md |  | prose-only |\n"
            ).encode("utf-8"),
        )

        before = self.table.read_bytes()
        applied = self.apply(
            b"add | Final field CR | Preserve this source | home.md\r\r\n"
        )
        self.success(applied)
        self.assertEqual(
            self.table.read_bytes(),
            before
            + b"| Final field CR | Preserve this source | home.md  |  | prose-only |\n",
        )

    def test_backslash_pipe_in_a_quote_round_trips(self):
        """Scenario: Given an item whose quote holds the two characters backslash and pipe, then the feedback file and the INDEX line hold those two characters, and the table cell holds backslash, backslash, pipe"""
        self.round_trip(
            "Preserve literal punctuation",
            "preserve_literal_punctuation",
            r"Keep A \| B exactly.",
            r"Keep A \| B exactly.",
        )


if __name__ == "__main__":
    unittest.main()
