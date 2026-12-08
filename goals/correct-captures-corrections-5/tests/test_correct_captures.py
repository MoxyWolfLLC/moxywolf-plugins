# drafted-by: gpt/gpt-6-astra
"""Black-box goal tests. All fixtures and observed files live outside the checkout."""

import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


HOOK = "plugins/gstack-execution/scripts/pstack_hooks.py"
CORRECTIONS = "plugins/gstack-execution/scripts/corrections.py"
DATE = "2026-12-07"
HEADER = (
    "# Corrections\n\n"
    "| rule | source | prose home | check | status |\n"
    "| --- | --- | --- | --- | --- |\n"
)
INDEX = "# Shared memory\n\n"
OLD_ROW = (
    '| Keep the check | "First sighting" (2026-12-06) | '
    "_shared-memory/feedback_keep_the_check.md | "
    "python3 checks/keep.py | prose-only |\n"
)


def feedback_document(slug, quote, at=DATE):
    return (
        "---\n"
        f"name: {slug}\n"
        f"description: {quote}\n"
        "type: feedback\n"
        "scope: team-shared\n"
        f"established: {at}\n"
        "---\n"
        "\n"
        "## The rule\n"
        "\n"
        f'Dorian, {at}: "{quote}"\n'
        "\n"
        "## Why\n"
        "\n"
        "Dorian corrected this once; a second time makes it a build (XE-051).\n"
        "\n"
        "## Enforcement\n"
        "\n"
        "None.\n"
    )


class _Case(unittest.TestCase):
    def setUp(self):
        self.candidate = os.environ["GOAL_CANDIDATE"]
        temporary = tempfile.TemporaryDirectory(prefix="correct-goal-")
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.shared = self.root / "shared"
        self.shared.mkdir()
        self.index = self.shared / "INDEX.md"
        self.table = self.root / "corrections.md"
        self.items = self.root / "items.json"
        self.proposals = self.root / "proposals.txt"
        self.history = self.root / "history"
        self.history.mkdir()
        self.home = self.root / "home"
        self.home.mkdir()
        self.index.write_bytes(INDEX.encode("utf-8"))
        self.table.write_bytes(HEADER.encode("utf-8"))
        self.env = os.environ.copy()
        self.env.update(
            HOME=str(self.home),
            GSTACK_HISTORY_DIR=str(self.history),
            CLAUDE_PLUGIN_DATA=str(self.history),
            GSTACK_PSTACK_HOOKS="on",
            PYTHONDONTWRITEBYTECODE="1",
            PYTHONIOENCODING="utf-8",
        )

    def invoke(self, script, *arguments, stdin=b""):
        return subprocess.run(
            [sys.executable, "-B", script, *map(str, arguments)],
            cwd=self.candidate,
            env=self.env,
            input=stdin,
            capture_output=True,
            timeout=120,
        )

    def assert_success(self, result):
        self.assertEqual(
            result.returncode,
            0,
            f"stdout={result.stdout!r}\nstderr={result.stderr!r}",
        )
        self.assertEqual(result.stderr, b"")

    def absent_cli(self, result):
        # The baseline has no corrections.py. Only invariants permit this
        # specific interpreter failure; outcomes always require exit zero.
        return (
            result.returncode == 2
            and result.stdout == b""
            and b"can't open file " in result.stderr
            and b"/corrections.py': [Errno 2] No such file or directory"
            in result.stderr
        )

    def propose(self, items=None):
        arguments = [
            "propose", "--index", self.index, "--table", self.table
        ]
        if items is not None:
            self.items.write_bytes(
                json.dumps(items, ensure_ascii=False).encode("utf-8")
            )
            arguments.extend(["--items", self.items])
        return self.invoke(CORRECTIONS, *arguments)

    def apply(self, proposals):
        if isinstance(proposals, str):
            proposals = proposals.encode("utf-8")
        self.proposals.write_bytes(proposals)
        return self.invoke(
            CORRECTIONS,
            "apply",
            "--table", self.table,
            "--shared", self.shared,
            "--proposals", self.proposals,
        )

    def prompt(self, text, session="session-one"):
        result = self.invoke(
            HOOK,
            "prompt",
            stdin=json.dumps(
                {
                    "prompt": text,
                    "session_id": session,
                    "cwd": str(self.root),
                }
            ).encode("utf-8"),
        )
        self.assert_success(result)
        return result

    def inbox(self):
        path = self.history / "corrections-inbox.jsonl"
        if not path.exists():
            return []
        return [
            json.loads(line)
            for line in path.read_bytes().decode("utf-8").split("\n")
            if line
        ]

    def assert_inbox_record(self, record, prompt, session):
        self.assertEqual(set(record), {"at", "session", "cwd", "text"})
        self.assertRegex(
            record["at"],
            r"\A\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z\Z",
        )
        self.assertEqual(record["session"], session)
        self.assertEqual(record["cwd"], str(self.root))
        self.assertEqual(record["text"], prompt[:500])

    def assert_promotion(self, result, rule, slug, quote, table_quote=None):
        self.assert_success(result)
        feedback = self.shared / f"feedback_{slug}.md"
        self.assertEqual(
            result.stdout,
            f"{feedback}\n{self.index}\n{self.table}\n".encode("utf-8"),
        )
        self.assertEqual(
            feedback.read_bytes(),
            feedback_document(slug, quote).encode("utf-8"),
        )
        self.assertEqual(
            self.index.read_bytes(),
            (
                INDEX
                + f"- [{rule}](feedback_{slug}.md) {quote}\n"
            ).encode("utf-8"),
        )
        if table_quote is None:
            table_quote = quote
        self.assertEqual(
            self.table.read_bytes(),
            (
                HEADER
                + f'| {rule} | "{table_quote}" ({DATE}) | '
                f"_shared-memory/feedback_{slug}.md |  | prose-only |\n"
            ).encode("utf-8"),
        )

    def snapshot(self):
        return {
            path.relative_to(self.root).as_posix(): path.read_bytes()
            for path in self.root.rglob("*")
            if path.is_file()
        }


class Hook(_Case):
    def test_dorians_corrections_are_logged(self):
        """Scenario: Given the prompt `What part of I approved everything and you need to push all of this into main and production for me to test? Did you miss?`, then the hook writes one inbox line holding it
        Scenario: Given the prompt `You've GOT to stop this bullshit of stopping and asking for me to approve PRs.`, then the hook writes one inbox line holding it
        """
        prompts = [
            (
                "What part of I approved everything and you need to push all "
                "of this into main and production for me to test? Did you miss?"
            ),
            (
                "You've GOT to stop this bullshit of stopping and asking "
                "for me to approve PRs."
            ),
            "[CoRrEcTiOn] use tabs",
            " \t\n/correct the table",
        ]
        for number, prompt in enumerate(prompts, 1):
            with self.subTest(prompt=prompt):
                result = self.prompt(prompt)
                self.assertEqual(result.stdout, b"")
                records = self.inbox()
                self.assertEqual(len(records), number)
                self.assert_inbox_record(records[-1], prompt, "session-one")

                duplicate = self.prompt(prompt)
                self.assertEqual(duplicate.stdout, b"")
                self.assertEqual(self.inbox(), records)

        result = self.prompt(prompts[0], session="session-two")
        self.assertEqual(result.stdout, b"")
        records = self.inbox()
        self.assertEqual(len(records), len(prompts) + 1)
        self.assert_inbox_record(records[-1], prompts[0], "session-two")

    def test_plain_prompts_are_not_logged(self):
        """Scenario: Given the prompts `how's it going?`, `what's going on?` and `We ready to close this?`, then the hook writes nothing
        """
        for prompt in (
            "how's it going?",
            "what's going on?",
            "We ready to close this?",
            "/corrections are due",
        ):
            with self.subTest(prompt=prompt):
                result = self.prompt(prompt)
                self.assertEqual(result.stdout, b"")
                self.assertEqual(self.inbox(), [])

    def test_correct_prefix_prints_nothing(self):
        """Scenario: Given the prompt `/correct resume the GO-030 goal`, then the hook writes one inbox line and prints nothing to stdout
        """
        prompt = "/correct resume the GO-030 goal"
        result = self.prompt(prompt)
        self.assertEqual(result.stdout, b"")
        records = self.inbox()
        self.assertEqual(len(records), 1)
        self.assert_inbox_record(records[0], prompt, "session-one")
        repeated = self.prompt(prompt)
        self.assertEqual(repeated.stdout, b"")
        self.assertEqual(self.inbox(), records)


class Propose(_Case):
    def test_new_rule_is_promoted(self):
        """Scenario: Given an items file naming a rule that is in neither the index nor the table, then propose prints one `promote` line for it with its slug, quote and date
        """
        result = self.propose(
            [{
                "rule": "Ship approved work",
                "quote": "I already approved this.",
                "at": DATE,
            }]
        )
        self.assert_success(result)
        self.assertEqual(
            result.stdout,
            (
                "promote | Ship approved work | ship_approved_work | "
                "I already approved this. (2026-12-07)\n"
            ).encode("utf-8"),
        )
        self.assertEqual(self.table.read_bytes(), HEADER.encode("utf-8"))
        self.assertEqual(self.index.read_bytes(), INDEX.encode("utf-8"))
        self.assertEqual(
            sorted(path.name for path in self.shared.iterdir()),
            ["INDEX.md"],
        )

    def test_repeated_rule_is_a_build(self):
        """Scenario: Given an items file naming a rule that already has a table row, then propose prints one `build` line for it with the row's status and prose home
        """
        for status in ("prose-only", "enforced"):
            with self.subTest(status=status):
                row = OLD_ROW.replace("| prose-only |", f"| {status} |")
                original = (HEADER + row).encode("utf-8")
                self.table.write_bytes(original)
                result = self.propose(
                    [{
                        "rule": "  KEEP THE CHECK  ",
                        "quote": "Keep it this time too.",
                        "at": DATE,
                    }]
                )
                self.assert_success(result)
                self.assertEqual(
                    result.stdout,
                    (
                        f"build | KEEP THE CHECK | {status} | "
                        "_shared-memory/feedback_keep_the_check.md | "
                        "Keep it this time too. (2026-12-07)\n"
                    ).encode("utf-8"),
                )
                self.assertEqual(self.table.read_bytes(), original)

    def test_nothing_to_propose_prints_nothing(self):
        """Scenario: Given no items and an index whose every rule has a row, then propose prints nothing and exits 0
        """
        self.table.write_bytes((HEADER + OLD_ROW).encode("utf-8"))
        self.index.write_bytes(
            (
                INDEX
                + "- [Keep the check](feedback_keep_the_check.md) Keep it.\n"
            ).encode("utf-8")
        )
        (self.shared / "feedback_keep_the_check.md").write_bytes(
            feedback_document("keep_the_check", "Keep it.").encode("utf-8")
        )
        before = self.snapshot()
        result = self.propose()
        self.assertEqual(result.stdout, b"")
        if not self.absent_cli(result):
            self.assert_success(result)
        self.assertEqual(self.snapshot(), before)

    def test_two_items_with_one_new_rule_are_two_promotes(self):
        """Scenario: Given two items with different quotes and the same new rule, then propose prints two `promote` lines, one per item, with the same slug
        """
        result = self.propose(
            [
                {
                    "rule": "Ship approved work",
                    "quote": "I approved it yesterday.",
                    "at": "2026-12-06",
                },
                {
                    "rule": "Ship approved work",
                    "quote": "I approved it again today.",
                    "at": DATE,
                },
            ]
        )
        self.assert_success(result)
        self.assertEqual(
            result.stdout,
            (
                "promote | Ship approved work | ship_approved_work | "
                "I approved it yesterday. (2026-12-06)\n"
                "promote | Ship approved work | ship_approved_work | "
                "I approved it again today. (2026-12-07)\n"
            ).encode("utf-8"),
        )

    def test_add_source_line_is_verbatim_with_tabs(self):
        """Scenario: Given a feedback file whose dated quoted line holds tabs and trailing spaces, then the `add` line's source field is that line with its tabs and spaces intact
        """
        self.index.write_bytes(
            (
                INDEX
                + "- [Preserve source](feedback_preserve_source.md) Keep it.\n"
            ).encode("utf-8")
        )
        source = '\tDorian, 2026-12-07: "Keep\tthese\t\ttabs."  '
        (self.shared / "feedback_preserve_source.md").write_bytes(
            (
                "---\r\n"
                "name: preserve_source\r\n"
                "description: fallback must not be used\r\n"
                "---\r\n"
                + source
                + "\r\n"
                'Dorian, 2026-12-08: "Not this later line."\r\n'
            ).encode("utf-8")
        )
        before = self.snapshot()
        result = self.propose()
        self.assert_success(result)
        self.assertEqual(
            result.stdout,
            (
                f"add | Preserve source | {source} | "
                "_shared-memory/feedback_preserve_source.md\n"
            ).encode("utf-8"),
        )
        self.assertEqual(self.snapshot(), before)


class Apply(_Case):
    def test_promote_writes_feedback_index_and_row(self):
        """Scenario: Given a `promote` proposal applied, then the shared folder holds a new feedback file, INDEX.md gained its line, and the table gained a `prose-only` row for it
        """
        result = self.apply(
            "promote | Ship approved work | ship_approved_work | "
            "I already approved this. (2026-12-07)\n"
        )
        self.assert_promotion(
            result,
            "Ship approved work",
            "ship_approved_work",
            "I already approved this.",
        )

    def test_build_sets_planned_and_keeps_check(self):
        """Scenario: Given a `build` proposal applied, then that row's status is `planned`, its source cell ends with the new sighting, and its check cell is unchanged
        """
        duplicate = (
            '| keep the check | "Different row" (2026-12-05) | '
            "_shared-memory/feedback_other.md | other-check | prose-only |\n"
        )
        self.table.write_bytes(
            (HEADER + OLD_ROW + duplicate).encode("utf-8")
        )
        original_index = self.index.read_bytes()
        result = self.apply(
            "build | KEEP THE CHECK | ignored-status | ignored-home | "
            "Keep it this time too. (2026-12-07)\n"
        )
        self.assert_success(result)
        self.assertEqual(
            result.stdout, f"{self.table}\n".encode("utf-8")
        )
        expected_row = (
            '| Keep the check | "First sighting" (2026-12-06); '
            'again 2026-12-07: "Keep it this time too." | '
            "_shared-memory/feedback_keep_the_check.md | "
            "python3 checks/keep.py | planned |\n"
        )
        self.assertEqual(
            self.table.read_bytes(),
            (HEADER + expected_row + duplicate).encode("utf-8"),
        )
        self.assertEqual(self.index.read_bytes(), original_index)

    def test_never_overwrites_a_feedback_file_or_writes_an_em_dash(self):
        """Scenario: A feedback file that already exists being overwritten by apply must never happen
        Scenario: An em dash character written into the table or a feedback file by apply must never happen
        """
        existing = self.shared / "feedback_existing.md"
        existing.write_bytes(b"Existing feedback must survive.\r\n")
        collision = (
            "promote | Fresh rule | fresh_rule | Fresh quote. (2026-12-07)\n"
            "promote | Existing rule | existing | Replacement. (2026-12-07)\n"
        )
        self.proposals.write_bytes(collision.encode("utf-8"))
        before = self.snapshot()
        result = self.apply(collision)
        self.assertEqual(result.stdout, b"")
        self.assertEqual(result.returncode, 2)
        if not self.absent_cli(result):
            self.assertEqual(
                result.stderr, f"exists {existing}\n".encode("utf-8")
            )
        self.assertEqual(self.snapshot(), before)

        result = self.apply(
            "promote | Prefer evidence \u2014 always | prefer_evidence | "
            "Evidence \u2014 please. (2026-12-07)\n"
        )
        if not self.absent_cli(result):
            self.assert_success(result)
            new_feedback = self.shared / "feedback_prefer_evidence.md"
            self.assertTrue(new_feedback.is_file())
            self.assertIn(b"Evidence U+2014 please.", new_feedback.read_bytes())
            self.assertIn(b"Prefer evidence U+2014 always", self.table.read_bytes())
        self.assertEqual(
            existing.read_bytes(), b"Existing feedback must survive.\r\n"
        )
        for path in [self.table, *self.shared.glob("*.md")]:
            with self.subTest(path=path.name):
                self.assertNotIn("\u2014".encode("utf-8"), path.read_bytes())

    def test_crlf_lines_stay_byte_for_byte(self):
        """Scenario: Given a table whose lines end in CRLF and a `build` proposal applied, then every untouched line keeps its CRLF bytes and only the edited row changes
        """
        prefix = HEADER.replace("\n", "\r\n").encode("utf-8")
        row = OLD_ROW.replace("\n", "\r\n").encode("utf-8")
        suffix = (
            b'| Other rule | "Other quote" (2026-12-05) | '
            b"_shared-memory/feedback_other.md | other-check | enforced |\r\n"
            b"\r\n"
            b"Keep these trailing spaces.  \r\n"
        )
        self.table.write_bytes(prefix + row + suffix)
        result = self.apply(
            "build | Keep the check | prose-only | "
            "_shared-memory/feedback_keep_the_check.md | "
            "Preserve the bytes. (2026-12-07)\n"
        )
        self.assert_success(result)
        edited = (
            b'| Keep the check | "First sighting" (2026-12-06); '
            b'again 2026-12-07: "Preserve the bytes." | '
            b"_shared-memory/feedback_keep_the_check.md | "
            b"python3 checks/keep.py | planned |\r\n"
        )
        self.assertEqual(self.table.read_bytes(), prefix + edited + suffix)

    def test_unterminated_last_line_gets_lf_appends(self):
        r"""Scenario: Given a table whose last line has no terminator and whose earlier lines end in CRLF, then an appended row is preceded by `\n` and ends in `\n`, and the earlier lines keep their CRLF
        """
        original = (
            HEADER.replace("\n", "\r\n").encode("utf-8")
            + OLD_ROW[:-1].encode("utf-8")
        )
        self.table.write_bytes(original)
        result = self.apply(
            "add | First appended rule | First source | "
            "_shared-memory/feedback_first.md\n"
            "add | Second appended rule | Second source | "
            "_shared-memory/feedback_second.md\n"
        )
        self.assert_success(result)
        self.assertEqual(
            self.table.read_bytes(),
            original
            + b"\n"
            + b"| First appended rule | First source | "
            b"_shared-memory/feedback_first.md |  | prose-only |\n"
            + b"| Second appended rule | Second source | "
            b"_shared-memory/feedback_second.md |  | prose-only |\n",
        )

    def test_em_dash_rule_round_trips_to_a_build(self):
        """Scenario: Given a table row whose rule holds the text `U+2014` and an item whose rule holds the em dash character in that place, then propose prints a `build` line and apply finds that row
        """
        self.table.write_bytes(
            (
                HEADER
                + '| Evidence U+2014 first | "Initial" (2026-12-06) | '
                "_shared-memory/feedback_evidence_first.md | "
                "python3 checks/evidence.py | prose-only |\n"
            ).encode("utf-8")
        )
        proposal = self.propose(
            [{
                "rule": "Evidence \u2014 first",
                "quote": "Use evidence again.",
                "at": DATE,
            }]
        )
        self.assert_success(proposal)
        self.assertEqual(
            proposal.stdout,
            (
                "build | Evidence U+2014 first | prose-only | "
                "_shared-memory/feedback_evidence_first.md | "
                "Use evidence again. (2026-12-07)\n"
            ).encode("utf-8"),
        )
        result = self.apply(proposal.stdout)
        self.assert_success(result)
        self.assertEqual(
            self.table.read_bytes(),
            (
                HEADER
                + '| Evidence U+2014 first | "Initial" (2026-12-06); '
                'again 2026-12-07: "Use evidence again." | '
                "_shared-memory/feedback_evidence_first.md | "
                "python3 checks/evidence.py | planned |\n"
            ).encode("utf-8"),
        )

    def test_quote_spaces_survive_the_round_trip(self):
        """Scenario: Given an item whose quote starts and ends with two spaces, then the `promote` line and the feedback file carry those spaces
        """
        quote = "  Keep my spaces.  "
        proposal = self.propose(
            [{"rule": "Keep spaces", "quote": quote, "at": DATE}]
        )
        self.assert_success(proposal)
        self.assertEqual(
            proposal.stdout,
            b"promote | Keep spaces | keep_spaces |   Keep my spaces.   (2026-12-07)\n",
        )
        self.assert_promotion(
            self.apply(proposal.stdout), "Keep spaces", "keep_spaces", quote
        )

    def test_each_control_character_becomes_one_space(self):
        """Scenario: Given an item whose quote holds two tab characters side by side, then the `promote` line and the feedback file hold two spaces in their place, one per character
        """
        controls = "".join(chr(code) for code in range(32)) + "\x7f"
        quote = "Keep\t\tthese; all:" + controls + ":done."
        expected_quote = "Keep  these; all:" + (" " * 33) + ":done."
        proposal = self.propose(
            [{"rule": "Keep character count", "quote": quote, "at": DATE}]
        )
        self.assert_success(proposal)
        self.assertEqual(
            proposal.stdout,
            (
                "promote | Keep character count | keep_character_count | "
                + expected_quote
                + " (2026-12-07)\n"
            ).encode("utf-8"),
        )
        self.assert_promotion(
            self.apply(proposal.stdout),
            "Keep character count",
            "keep_character_count",
            expected_quote,
        )

    def test_content_cr_before_the_terminator_survives(self):
        """Scenario: Given a feedback file whose dated quoted line ends in a CR before its LF terminator, then the `add` line's source field ends in one space in that CR's place and nothing else is lost
        """
        self.index.write_bytes(
            (
                INDEX
                + "- [Keep content CR](feedback_keep_content_cr.md) Keep it.\n"
            ).encode("utf-8")
        )
        source = 'Dorian, 2026-12-07: "Keep the last character."  \r'
        feedback = self.shared / "feedback_keep_content_cr.md"
        original = (
            "---\r\n"
            "name: keep_content_cr\r\n"
            "description: fallback must not be used\r\n"
            "---\r\n"
            + source
            + "\r\n"
        ).encode("utf-8")
        feedback.write_bytes(original)

        proposal = self.propose()
        self.assert_success(proposal)
        # There are two CR bytes before LF: content CR, then CRLF terminator.
        # Propose preserves the content CR; apply cleans that field to a space.
        self.assertEqual(
            proposal.stdout,
            (
                f"add | Keep content CR | {source} | "
                "_shared-memory/feedback_keep_content_cr.md\n"
            ).encode("utf-8"),
        )
        result = self.apply(proposal.stdout)
        self.assert_success(result)
        self.assertEqual(
            self.table.read_bytes(),
            (
                HEADER
                + '| Keep content CR | Dorian, 2026-12-07: '
                '"Keep the last character."   | '
                "_shared-memory/feedback_keep_content_cr.md |  | prose-only |\n"
            ).encode("utf-8"),
        )
        self.assertEqual(feedback.read_bytes(), original)

    def test_backslash_pipe_in_a_quote_round_trips(self):
        """Scenario: Given an item whose quote holds the two characters backslash and pipe, then the feedback file and the INDEX line hold those two characters, and the table cell holds backslash, backslash, pipe
        """
        quote = r"Keep A \| B literally."
        proposal = self.propose(
            [{"rule": "Keep literal slash pipe", "quote": quote, "at": DATE}]
        )
        self.assert_success(proposal)
        self.assertEqual(
            proposal.stdout,
            (
                "promote | Keep literal slash pipe | keep_literal_slash_pipe | "
                + r"Keep A \\\| B literally."
                + " (2026-12-07)\n"
            ).encode("utf-8"),
        )
        self.assert_promotion(
            self.apply(proposal.stdout),
            "Keep literal slash pipe",
            "keep_literal_slash_pipe",
            quote,
            table_quote=r"Keep A \\| B literally.",
        )


if __name__ == "__main__":
    unittest.main()
