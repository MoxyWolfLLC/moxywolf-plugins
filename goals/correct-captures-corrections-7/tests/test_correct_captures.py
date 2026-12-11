# drafted-by: gpt/gpt-6-astra
"""Black-box goal tests for /correct.

All fixtures and inspected files live outside GOAL_CANDIDATE. The baseline
does not contain corrections.py, so invariants permit only Python's specific
missing-script diagnostic. Once the command exists, its contract is required.
"""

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
INDEX = "# Shared memory\n"
TABLE = (
    "# Corrections\n"
    "\n"
    "| rule | source | prose home | check | status |\n"
    "| --- | --- | --- | --- | --- |\n"
)


def feedback(slug, quote, at=DATE):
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
    ).encode("utf-8")


class Fixture(unittest.TestCase):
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
        self.inbox = self.history / "corrections-inbox.jsonl"
        self.index.write_bytes(INDEX.encode("utf-8"))
        self.table.write_bytes(TABLE.encode("utf-8"))
        self.env = os.environ.copy()
        self.env.update(
            GSTACK_HISTORY_DIR=str(self.history),
            CLAUDE_PLUGIN_DATA=str(self.root / "plugin-data"),
            GSTACK_PSTACK_HOOKS="on",
            PYTHONDONTWRITEBYTECODE="1",
            PYTHONIOENCODING="utf-8",
        )

    def run_script(self, script, *arguments, stdin=None):
        return subprocess.run(
            [sys.executable, "-B", script, *map(str, arguments)],
            cwd=self.candidate,
            env=self.env,
            input=stdin,
            capture_output=True,
            timeout=120,
        )

    def assert_ok(self, result):
        self.assertEqual(
            result.returncode,
            0,
            f"stdout={result.stdout!r}\nstderr={result.stderr!r}",
        )
        self.assertEqual(result.stderr, b"")

    def missing_baseline_command(self, result):
        suffix = (
            f"/{SCRIPT}': [Errno 2] No such file or directory\n"
        ).encode("utf-8")
        return (
            result.returncode == 2
            and result.stdout == b""
            and b"can't open file '" in result.stderr
            and result.stderr.endswith(suffix)
            and result.stderr.count(b"\n") == 1
        )

    def propose(self, items=None):
        arguments = [
            "propose",
            "--index",
            self.index,
            "--table",
            self.table,
        ]
        if items is not None:
            self.items.write_bytes(
                json.dumps(items, ensure_ascii=False).encode("utf-8")
            )
            arguments.extend(["--items", self.items])
        return self.run_script(SCRIPT, *arguments)

    def apply(self, proposals):
        if isinstance(proposals, str):
            proposals = proposals.encode("utf-8")
        self.proposals.write_bytes(proposals)
        return self.run_script(
            SCRIPT,
            "apply",
            "--table",
            self.table,
            "--shared",
            self.shared,
            "--proposals",
            self.proposals,
        )

    def prompt(self, text, session="session-one"):
        return self.run_script(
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

    def inbox_records(self):
        if not self.inbox.exists():
            return []
        raw = self.inbox.read_bytes()
        self.assertTrue(raw.endswith(b"\n"))
        return [
            json.loads(line.decode("utf-8"))
            for line in raw.split(b"\n")
            if line
        ]

    def snapshot(self):
        return {
            str(path.relative_to(self.root)): path.read_bytes()
            for path in self.root.rglob("*")
            if path.is_file()
        }

    def assert_written_paths(self, result, paths):
        self.assert_ok(result)
        expected = [str(path) for path in paths]
        actual = result.stdout.decode("utf-8").splitlines()
        self.assertCountEqual(actual, expected)
        self.assertEqual(len(actual), len(set(actual)))


class Hook(Fixture):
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
            "[correction] use tabs",
            "/correct the table",
        ]
        expected = []
        for prompt in prompts:
            with self.subTest(prompt=prompt):
                for session in ("session-one", "session-one", "session-two"):
                    result = self.prompt(prompt, session)
                    self.assert_ok(result)
                    self.assertEqual(result.stdout, b"")
                    pair = (session, prompt)
                    if pair not in expected:
                        expected.append(pair)
                    records = self.inbox_records()
                    self.assertEqual(
                        [(row["session"], row["text"]) for row in records],
                        expected,
                    )
                    for row in records:
                        self.assertEqual(
                            set(row), {"at", "session", "cwd", "text"}
                        )
                        self.assertEqual(row["cwd"], str(self.root))
                        self.assertRegex(
                            row["at"],
                            r"\A\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z\Z",
                        )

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
                self.assert_ok(result)
                self.assertEqual(result.stdout, b"")
                self.assertEqual(self.inbox_records(), [])

    def test_correct_prefix_prints_nothing(self):
        """Scenario: Given the prompt `/correct resume the GO-030 goal`, then the hook writes one inbox line and prints nothing to stdout"""
        prompt = "/correct resume the GO-030 goal"
        for _ in range(2):
            result = self.prompt(prompt)
            self.assert_ok(result)
            self.assertEqual(result.stdout, b"")
            records = self.inbox_records()
            self.assertEqual(len(records), 1)
            self.assertEqual(records[0]["text"], prompt)
            self.assertEqual(records[0]["session"], "session-one")
            self.assertEqual(records[0]["cwd"], str(self.root))


class Propose(Fixture):
    def test_new_rule_is_promoted(self):
        """Scenario: Given an items file naming a rule that is in neither the index nor the table, then propose prints one `promote` line for it with its slug, quote and date"""
        result = self.propose(
            [
                {
                    "rule": "  Keep approvals explicit  ",
                    "quote": "Use the approval already given.",
                    "at": DATE,
                }
            ]
        )
        self.assert_ok(result)
        self.assertEqual(
            result.stdout,
            (
                "promote | Keep approvals explicit | keep_approvals_explicit"
                " | Use the approval already given. (2026-12-07)\n"
            ).encode("utf-8"),
        )
        self.assertEqual(self.index.read_bytes(), INDEX.encode("utf-8"))
        self.assertEqual(self.table.read_bytes(), TABLE.encode("utf-8"))
        self.assertEqual(list(self.shared.glob("feedback_*.md")), [])

    def test_repeated_rule_is_a_build(self):
        """Scenario: Given an items file naming a rule that already has a table row, then propose prints one `build` line for it with the row's status and prose home"""
        self.table.write_bytes(
            (
                TABLE
                + "| Verify before merge | first sighting"
                " | _shared-memory/feedback_first.md | first-check"
                " | prose-only |\n"
                "| verify before merge | second row"
                " | _shared-memory/feedback_second.md | second-check"
                " | enforced |\n"
            ).encode("utf-8")
        )
        before = self.table.read_bytes()
        result = self.propose(
            [
                {
                    "rule": "  VERIFY BEFORE MERGE  ",
                    "quote": "Run the real check.",
                    "at": DATE,
                }
            ]
        )
        self.assert_ok(result)
        self.assertEqual(
            result.stdout,
            (
                "build | VERIFY BEFORE MERGE | prose-only"
                " | _shared-memory/feedback_first.md"
                " | Run the real check. (2026-12-07)\n"
            ).encode("utf-8"),
        )
        self.assertEqual(self.table.read_bytes(), before)

    def test_nothing_to_propose_prints_nothing(self):
        """Scenario: Given no items and an index whose every rule has a row, then propose prints nothing and exits 0"""
        self.index.write_bytes(
            (
                INDEX
                + "- [Keep approvals explicit](feedback_approvals.md)"
                " Use existing approval.\n"
            ).encode("utf-8")
        )
        (self.shared / "feedback_approvals.md").write_bytes(
            feedback("keep_approvals_explicit", "Use existing approval.")
        )
        self.table.write_bytes(
            (
                TABLE
                + "| Keep approvals explicit | original"
                " | _shared-memory/feedback_approvals.md |  | prose-only |\n"
            ).encode("utf-8")
        )
        before = self.snapshot()
        result = self.propose()
        self.assertEqual(result.stdout, b"")
        self.assertEqual(self.snapshot(), before)
        if not self.missing_baseline_command(result):
            self.assert_ok(result)

    def test_two_items_with_one_new_rule_are_two_promotes(self):
        """Scenario: Given two items with different quotes and the same new rule, then propose prints two `promote` lines, one per item, with the same slug"""
        result = self.propose(
            [
                {
                    "rule": "Keep approvals explicit",
                    "quote": "I approved this.",
                    "at": "2026-12-06",
                },
                {
                    "rule": "Keep approvals explicit",
                    "quote": "Use that approval.",
                    "at": DATE,
                },
            ]
        )
        self.assert_ok(result)
        self.assertEqual(
            result.stdout,
            (
                "promote | Keep approvals explicit | keep_approvals_explicit"
                " | I approved this. (2026-12-06)\n"
                "promote | Keep approvals explicit | keep_approvals_explicit"
                " | Use that approval. (2026-12-07)\n"
            ).encode("utf-8"),
        )

    def test_add_source_line_is_verbatim_with_tabs(self):
        """Scenario: Given a feedback file whose dated quoted line holds tabs and trailing spaces, then the `add` line's source field is that line with its tabs and spaces intact"""
        self.index.write_bytes(
            (
                INDEX
                + "- [Keep source tabs](feedback_tabs.md) Preserve source.\n"
            ).encode("utf-8")
        )
        source = '\tDorian, 2026-12-07: "Keep\tthese\ttabs."\t  '
        (self.shared / "feedback_tabs.md").write_bytes(
            (
                "---\r\n"
                "name: keep_source_tabs\r\n"
                "description: fallback must not win\r\n"
                "---\r\n"
                + source
                + "\r\n"
            ).encode("utf-8")
        )
        result = self.propose()
        self.assert_ok(result)
        self.assertEqual(
            result.stdout,
            (
                f"add | Keep source tabs | {source}"
                " | _shared-memory/feedback_tabs.md\n"
            ).encode("utf-8"),
        )

    def test_frontmatter_is_between_the_first_and_next_delimiter(self):
        """Scenario: Given a linked feedback file whose `---` block starts on its second line and names a rule, and another linked file whose `---` block has no closing `---` and names a second rule, then an item for the first rule prints no `promote` line and an item for the second prints one"""
        self.index.write_bytes(
            (
                INDEX
                + "- [First indexed title](feedback_closed.md) First.\n"
                "- [Second indexed title](feedback_unclosed.md) Second.\n"
            ).encode("utf-8")
        )
        (self.shared / "feedback_closed.md").write_bytes(
            b"Preamble before frontmatter.\r\n"
            b"---\r\n"
            b"name: Closed Rule\r\n"
            b'description: "inside the closed block"\r\n'
            b"---\r\n"
            b"name: Outside Rule\r\n"
            b"description: outside the block\r\n"
        )
        (self.shared / "feedback_unclosed.md").write_bytes(
            b"---\n"
            b"name: Unclosed Rule\n"
            b"description: must not be read\n"
        )
        self.table.write_bytes(
            (
                TABLE
                + "| First indexed title | first"
                " | _shared-memory/feedback_closed.md |  | prose-only |\n"
                "| Second indexed title | second"
                " | _shared-memory/feedback_unclosed.md |  | prose-only |\n"
            ).encode("utf-8")
        )
        items = [
            {
                "rule": "Closed Rule",
                "quote": "This is already in frontmatter.",
                "at": DATE,
            },
            {
                "rule": "Unclosed Rule",
                "quote": "This still needs promotion.",
                "at": DATE,
            },
        ]
        result = self.propose(items)
        self.assert_ok(result)
        promotion = (
            "promote | Unclosed Rule | unclosed_rule"
            " | This still needs promotion. (2026-12-07)\n"
        )
        self.assertEqual(result.stdout, promotion.encode("utf-8"))

        self.table.write_bytes(TABLE.encode("utf-8"))
        result = self.propose(items)
        self.assert_ok(result)
        self.assertEqual(
            result.stdout,
            (
                "add | First indexed title | inside the closed block"
                " | _shared-memory/feedback_closed.md\n"
                "add | Second indexed title | "
                "| _shared-memory/feedback_unclosed.md\n"
                + promotion
            ).encode("utf-8"),
        )


class Apply(Fixture):
    def test_promote_writes_feedback_index_and_row(self):
        """Scenario: Given a `promote` proposal applied, then the shared folder holds a new feedback file, INDEX.md gained its line, and the table gained a `prose-only` row for it"""
        result = self.apply(
            "promote | Keep approvals explicit | keep_approvals_explicit"
            " | Use the approval already given. (2026-12-07)\n"
        )
        target = self.shared / "feedback_keep_approvals_explicit.md"
        self.assert_written_paths(result, [target, self.index, self.table])
        self.assertEqual(
            target.read_bytes(),
            feedback("keep_approvals_explicit", "Use the approval already given."),
        )
        self.assertEqual(
            self.index.read_bytes(),
            (
                INDEX
                + "- [Keep approvals explicit]"
                "(feedback_keep_approvals_explicit.md)"
                " Use the approval already given.\n"
            ).encode("utf-8"),
        )
        self.assertEqual(
            self.table.read_bytes(),
            (
                TABLE
                + '| Keep approvals explicit | "Use the approval already given."'
                " (2026-12-07)"
                " | _shared-memory/feedback_keep_approvals_explicit.md"
                " |  | prose-only |\n"
            ).encode("utf-8"),
        )

    def test_build_sets_planned_and_keeps_check(self):
        """Scenario: Given a `build` proposal applied, then that row's status is `planned`, its source cell ends with the new sighting, and its check cell is unchanged"""
        home = "_shared-memory/feedback_verify.md"
        first = (
            f"| Verify before merge | original | {home}"
            " | python3 check_release.py | prose-only |\n"
        )
        duplicate = (
            "| verify before merge | duplicate"
            " | _shared-memory/feedback_duplicate.md"
            " | duplicate-check | enforced |\n"
        )
        self.table.write_bytes((TABLE + first + duplicate).encode("utf-8"))
        before_index = self.index.read_bytes()
        result = self.apply(
            "build | VERIFY BEFORE MERGE | enforced | ignored-home"
            " | Run the real check. (2026-12-07)\n"
        )
        self.assert_written_paths(result, [self.table])
        expected = (
            '| Verify before merge | original; again 2026-12-07: '
            f'"Run the real check." | {home}'
            " | python3 check_release.py | planned |\n"
        )
        self.assertEqual(
            self.table.read_bytes(),
            (TABLE + expected + duplicate).encode("utf-8"),
        )
        self.assertEqual(self.index.read_bytes(), before_index)
        self.assertEqual(list(self.shared.glob("feedback_*.md")), [])

    def test_never_overwrites_a_feedback_file_or_writes_an_em_dash(self):
        """Scenario: A feedback file that already exists being overwritten by apply must never happen
        Scenario: An em dash character written into the table or a feedback file by apply must never happen
        """
        existing = self.shared / "feedback_existing.md"
        existing.write_bytes(b"Keep this exact.\r\n")
        new_target = self.shared / "feedback_keep_visible.md"
        proposals = (
            "promote | Keep \u2014 visible | keep_visible"
            " | Use \u2014 and \\| literally (2026-12-07)\n"
            "promote | Existing rule | existing"
            " | Do not replace the file. (2026-12-07)\n"
        )
        self.proposals.write_bytes(proposals.encode("utf-8"))
        before = self.snapshot()
        result = self.apply(proposals)
        self.assertEqual(self.snapshot(), before)
        self.assertEqual(result.stdout, b"")
        if not self.missing_baseline_command(result):
            self.assertEqual(result.returncode, 2, result.stderr)
            self.assertEqual(
                result.stderr, f"exists {existing}\n".encode("utf-8")
            )
        self.assertEqual(existing.read_bytes(), b"Keep this exact.\r\n")
        self.assertFalse(new_target.exists())

        result = self.apply(
            "promote | Keep \u2014 visible | keep_visible"
            " | Use \u2014 and \\| literally (2026-12-07)\n"
        )
        if self.missing_baseline_command(result):
            self.assertFalse(new_target.exists())
            self.assertEqual(self.table.read_bytes(), TABLE.encode("utf-8"))
            self.assertEqual(self.index.read_bytes(), INDEX.encode("utf-8"))
        else:
            self.assert_written_paths(
                result, [new_target, self.index, self.table]
            )
            self.assertEqual(
                new_target.read_bytes(),
                feedback("keep_visible", "Use U+2014 and | literally"),
            )
            self.assertEqual(
                self.index.read_bytes(),
                (
                    INDEX
                    + "- [Keep U+2014 visible](feedback_keep_visible.md)"
                    " Use U+2014 and | literally\n"
                ).encode("utf-8"),
            )
            self.assertEqual(
                self.table.read_bytes(),
                (
                    TABLE
                    + '| Keep U+2014 visible | "Use U+2014 and \\| literally"'
                    " (2026-12-07) | _shared-memory/feedback_keep_visible.md"
                    " |  | prose-only |\n"
                ).encode("utf-8"),
            )
        self.assertEqual(existing.read_bytes(), b"Keep this exact.\r\n")
        for path in (self.table, self.index, *self.shared.glob("feedback_*.md")):
            self.assertNotIn("\u2014".encode("utf-8"), path.read_bytes())

    def test_crlf_lines_stay_byte_for_byte(self):
        """Scenario: Given a table whose lines end in CRLF and a `build` proposal applied, then every untouched line keeps its CRLF bytes and only the edited row changes"""
        prefix = TABLE.replace("\n", "\r\n").encode("utf-8")
        row = (
            b"| Verify before merge | original"
            b" | _shared-memory/feedback_verify.md"
            b" | check-release | prose-only |\r\n"
        )
        suffix = (
            b"| Other rule  | untouched\ttext | elsewhere.md"
            b" | other-check | enforced |  \r\n"
            b"\r\n"
            b"Leave this tail byte for byte.  \r\n"
        )
        self.table.write_bytes(prefix + row + suffix)
        result = self.apply(
            "build | Verify before merge | prose-only"
            " | _shared-memory/feedback_verify.md"
            " | Check again. (2026-12-07)\n"
        )
        self.assert_written_paths(result, [self.table])
        expected_row = (
            b'| Verify before merge | original; again 2026-12-07: "Check again."'
            b" | _shared-memory/feedback_verify.md"
            b" | check-release | planned |\r\n"
        )
        self.assertEqual(
            self.table.read_bytes(), prefix + expected_row + suffix
        )

    def test_unterminated_last_line_gets_lf_appends(self):
        r"""Scenario: Given a table whose last line has no terminator and whose earlier lines end in CRLF, then an appended row is preceded by `\n` and ends in `\n`, and the earlier lines keep their CRLF"""
        original = (
            TABLE.replace("\n", "\r\n").encode("utf-8")
            + b"Last note without a terminator"
        )
        self.table.write_bytes(original)
        result = self.apply(
            "add | New rule | A recorded correction."
            " | _shared-memory/feedback_new.md\n"
        )
        self.assert_written_paths(result, [self.table])
        self.assertEqual(
            self.table.read_bytes(),
            original
            + b"\n"
            + b"| New rule | A recorded correction."
            b" | _shared-memory/feedback_new.md |  | prose-only |\n",
        )
        self.assertEqual(self.index.read_bytes(), INDEX.encode("utf-8"))

    def test_em_dash_rule_round_trips_to_a_build(self):
        """Scenario: Given a table row whose rule holds the text `U+2014` and an item whose rule holds the em dash character in that place, then propose prints a `build` line and apply finds that row"""
        self.table.write_bytes(
            (
                TABLE
                + "| Use U+2014 literally | original"
                " | _shared-memory/feedback_dash.md | dash-check"
                " | prose-only |\n"
            ).encode("utf-8")
        )
        proposed = self.propose(
            [
                {
                    "rule": "Use \u2014 literally",
                    "quote": "Repeat the rule.",
                    "at": DATE,
                }
            ]
        )
        self.assert_ok(proposed)
        self.assertEqual(
            proposed.stdout,
            (
                "build | Use U+2014 literally | prose-only"
                " | _shared-memory/feedback_dash.md"
                " | Repeat the rule. (2026-12-07)\n"
            ).encode("utf-8"),
        )
        result = self.apply(proposed.stdout)
        self.assert_written_paths(result, [self.table])
        self.assertEqual(
            self.table.read_bytes(),
            (
                TABLE
                + '| Use U+2014 literally | original; again 2026-12-07: '
                '"Repeat the rule." | _shared-memory/feedback_dash.md'
                " | dash-check | planned |\n"
            ).encode("utf-8"),
        )

    def test_quote_spaces_survive_the_round_trip(self):
        """Scenario: Given an item whose quote starts and ends with two spaces, then the `promote` line and the feedback file carry those spaces"""
        quote = "  Keep these spaces.  "
        proposed = self.propose(
            [{"rule": "Keep quote spaces", "quote": quote, "at": DATE}]
        )
        self.assert_ok(proposed)
        self.assertEqual(
            proposed.stdout,
            (
                "promote | Keep quote spaces | keep_quote_spaces"
                " |   Keep these spaces.   (2026-12-07)\n"
            ).encode("utf-8"),
        )
        result = self.apply(proposed.stdout)
        target = self.shared / "feedback_keep_quote_spaces.md"
        self.assert_written_paths(result, [target, self.index, self.table])
        self.assertEqual(target.read_bytes(), feedback("keep_quote_spaces", quote))
        self.assertEqual(
            self.index.read_bytes(),
            (
                INDEX
                + "- [Keep quote spaces](feedback_keep_quote_spaces.md)"
                "   Keep these spaces.  \n"
            ).encode("utf-8"),
        )
        self.assertEqual(
            self.table.read_bytes(),
            (
                TABLE
                + '| Keep quote spaces | "  Keep these spaces.  " (2026-12-07)'
                " | _shared-memory/feedback_keep_quote_spaces.md"
                " |  | prose-only |\n"
            ).encode("utf-8"),
        )

    def test_each_control_character_becomes_one_space(self):
        """Scenario: Given an item whose quote holds two tab characters side by side, then the `promote` line and the feedback file hold two spaces in their place, one per character"""
        controls = "".join(chr(code) for code in range(32)) + "\x7f"
        quote = "Keep\t\tthese; " + controls + "end"
        cleaned = "Keep  these; " + (" " * 33) + "end"
        proposed = self.propose(
            [{"rule": "Keep control spacing", "quote": quote, "at": DATE}]
        )
        self.assert_ok(proposed)
        self.assertEqual(
            proposed.stdout,
            (
                "promote | Keep control spacing | keep_control_spacing"
                f" | {cleaned} ({DATE})\n"
            ).encode("utf-8"),
        )
        result = self.apply(proposed.stdout)
        target = self.shared / "feedback_keep_control_spacing.md"
        self.assert_written_paths(result, [target, self.index, self.table])
        self.assertEqual(
            target.read_bytes(), feedback("keep_control_spacing", cleaned)
        )
        self.assertEqual(
            self.table.read_bytes(),
            (
                TABLE
                + f'| Keep control spacing | "{cleaned}" ({DATE})'
                " | _shared-memory/feedback_keep_control_spacing.md"
                " |  | prose-only |\n"
            ).encode("utf-8"),
        )

    def test_content_cr_before_the_terminator_survives(self):
        """Scenario: Given a feedback file whose dated quoted line ends in a CR before its LF terminator, then the `add` line's source field is that line verbatim, CR included, and after apply the table cell holds that line with one space in the CR's place, so the cell ends in that space before its ` |`, and nothing else is lost"""
        self.index.write_bytes(
            (
                INDEX
                + "- [Keep content CR](feedback_cr.md) Preserve the content.\n"
            ).encode("utf-8")
        )
        source = 'Dorian, 2026-12-07: "Keep this content."\r'
        original_feedback = (
            "---\r\n"
            "name: keep_content_cr\r\n"
            "description: fallback\r\n"
            "---\r\n"
            + source
            + "\r\n"
        ).encode("utf-8")
        target = self.shared / "feedback_cr.md"
        target.write_bytes(original_feedback)
        proposed = self.propose()
        self.assert_ok(proposed)
        self.assertEqual(
            proposed.stdout,
            (
                f"add | Keep content CR | {source}"
                " | _shared-memory/feedback_cr.md\n"
            ).encode("utf-8"),
        )
        result = self.apply(proposed.stdout)
        self.assert_written_paths(result, [self.table])
        expected = (
            TABLE
            + '| Keep content CR | Dorian, 2026-12-07: "Keep this content." '
            " | _shared-memory/feedback_cr.md |  | prose-only |\n"
        ).encode("utf-8")
        self.assertEqual(self.table.read_bytes(), expected)
        self.assertEqual(target.read_bytes(), original_feedback)

        result = self.apply(
            b"add | Keep final field CR | another source"
            b" | _shared-memory/final.md\r\r\n"
        )
        self.assert_written_paths(result, [self.table])
        self.assertEqual(
            self.table.read_bytes(),
            expected
            + b"| Keep final field CR | another source"
            b" | _shared-memory/final.md  |  | prose-only |\n",
        )

    def test_backslash_pipe_in_a_quote_round_trips(self):
        """Scenario: Given an item whose quote holds the two characters backslash and pipe, then the feedback file and the INDEX line hold those two characters, and the table cell holds backslash, backslash, pipe"""
        quote = r"Keep A \| B exactly."
        proposed = self.propose(
            [{"rule": "Keep literal delimiters", "quote": quote, "at": DATE}]
        )
        self.assert_ok(proposed)
        self.assertEqual(
            proposed.stdout,
            (
                "promote | Keep literal delimiters | keep_literal_delimiters"
                " | "
                + r"Keep A \\\| B exactly."
                + " (2026-12-07)\n"
            ).encode("utf-8"),
        )
        result = self.apply(proposed.stdout)
        target = self.shared / "feedback_keep_literal_delimiters.md"
        self.assert_written_paths(result, [target, self.index, self.table])
        self.assertEqual(
            target.read_bytes(), feedback("keep_literal_delimiters", quote)
        )
        self.assertEqual(
            self.index.read_bytes(),
            (
                INDEX
                + "- [Keep literal delimiters]"
                "(feedback_keep_literal_delimiters.md) "
                + quote
                + "\n"
            ).encode("utf-8"),
        )
        self.assertEqual(
            self.table.read_bytes(),
            (
                TABLE
                + "| Keep literal delimiters | "
                + r'"Keep A \\| B exactly."'
                + " (2026-12-07)"
                " | _shared-memory/feedback_keep_literal_delimiters.md"
                " |  | prose-only |\n"
            ).encode("utf-8"),
        )


if __name__ == "__main__":
    unittest.main()
