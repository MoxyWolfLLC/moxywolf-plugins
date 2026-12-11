# drafted-by: gpt/gpt-6-astra
"""Black-box goal tests; all fixtures and inspected files are outside the checkout."""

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
INDEX = "# Shared memory\n\n"
TABLE = (
    "# Corrections\n\n"
    "| rule | source | prose home | check | status |\n"
    "| --- | --- | --- | --- | --- |\n"
)


def feedback(slug, quote, at=DATE):
    return (
        f"---\nname: {slug}\ndescription: {quote}\n"
        f"type: feedback\nscope: team-shared\nestablished: {at}\n"
        "---\n\n## The rule\n\n"
        f'Dorian, {at}: "{quote}"\n\n'
        "## Why\n\n"
        "Dorian corrected this once; a second time makes it a build (XE-051).\n\n"
        "## Enforcement\n\nNone.\n"
    ).encode("utf-8")


class _CLI(unittest.TestCase):
    def setUp(self):
        self.candidate = os.environ["GOAL_CANDIDATE"]
        temporary = tempfile.TemporaryDirectory(prefix="correct-goal-", dir="/tmp")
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
        self.inbox = self.history / "corrections-inbox.jsonl"
        home = self.root / "home"
        home.mkdir()
        plugin_data = self.root / "plugin-data"
        plugin_data.mkdir()
        self.env = dict(os.environ)
        self.env.update(
            HOME=str(home),
            GSTACK_HISTORY_DIR=str(self.history),
            CLAUDE_PLUGIN_DATA=str(plugin_data),
            PYTHONDONTWRITEBYTECODE="1",
        )
        self._write(self.index, INDEX)
        self._write(self.table, TABLE)

    def _write(self, path, data):
        path.write_bytes(data.encode("utf-8") if isinstance(data, str) else data)

    def _run(self, script, *arguments, stdin=None):
        return subprocess.run(
            [sys.executable, "-B", script, *map(str, arguments)],
            cwd=self.candidate,
            env=self.env,
            input=stdin,
            capture_output=True,
            timeout=120,
        )

    def _success(self, result):
        self.assertEqual(
            result.returncode,
            0,
            f"stdout={result.stdout!r}\nstderr={result.stderr!r}",
        )
        self.assertEqual(result.stderr, b"")

    def _cli_absent(self, result):
        # Only invariants allow an absent CLI; all outcomes require success.
        return (
            result.returncode == 2
            and b"can't open file " in result.stderr
            and CORRECTIONS.encode("utf-8") in result.stderr
            and b"[Errno 2] No such file or directory" in result.stderr
        )

    def _snapshot(self):
        return {
            path.relative_to(self.root).as_posix(): path.read_bytes()
            for path in self.root.rglob("*")
            if path.is_file()
        }

    def _propose(self, items=None):
        arguments = ["propose", "--index", self.index, "--table", self.table]
        if items is not None:
            self._write(self.items, json.dumps(items, ensure_ascii=False))
            arguments.extend(["--items", self.items])
        return self._run(CORRECTIONS, *arguments)

    def _apply(self, proposals=None):
        if proposals is not None:
            self._write(self.proposals, proposals)
        return self._run(
            CORRECTIONS,
            "apply",
            "--table",
            self.table,
            "--shared",
            self.shared,
            "--proposals",
            self.proposals,
        )

    def _prompt(self, prompt, session="session-one"):
        result = self._run(
            HOOK,
            "prompt",
            stdin=json.dumps(
                {"prompt": prompt, "session_id": session, "cwd": str(self.root)}
            ).encode("utf-8"),
        )
        self._success(result)
        self.assertEqual(result.stdout, b"")
        return result

    def _records(self):
        if not self.inbox.exists():
            return []
        return [
            json.loads(line)
            for line in self.inbox.read_bytes().decode("utf-8").split("\n")
            if line
        ]

    def _record_matches(self, record, prompt, session):
        self.assertEqual(set(record), {"at", "session", "cwd", "text"})
        self.assertEqual(record["session"], session)
        self.assertEqual(record["cwd"], str(self.root))
        self.assertEqual(record["text"], prompt[:500])
        self.assertRegex(
            record["at"],
            r"\A[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z\Z",
        )

    def _promotion_is_written(self, rule, slug, quote, cell_quote=None):
        if cell_quote is None:
            cell_quote = quote
        path = self.shared / f"feedback_{slug}.md"
        self.assertEqual(path.read_bytes(), feedback(slug, quote))
        self.assertEqual(
            self.index.read_bytes(),
            (INDEX + f"- [{rule}](feedback_{slug}.md) {quote}\n").encode("utf-8"),
        )
        self.assertEqual(
            self.table.read_bytes(),
            (
                TABLE
                + f'| {rule} | "{cell_quote}" ({DATE}) | '
                + f"_shared-memory/feedback_{slug}.md |  | prose-only |\n"
            ).encode("utf-8"),
        )


class Hook(_CLI):
    def test_dorians_corrections_are_logged(self):
        """Outcome.
        Scenario: Given the prompt `What part of I approved everything and you need to push all of this into main and production for me to test? Did you miss?`, then the hook writes one inbox line holding it
        Scenario: Given the prompt `You've GOT to stop this bullshit of stopping and asking for me to approve PRs.`, then the hook writes one inbox line holding it
        """
        prompts = (
            "What part of I approved everything and you need to push all of this "
            "into main and production for me to test? Did you miss?",
            "You've GOT to stop this bullshit of stopping and asking for me to approve PRs.",
        )
        for number, prompt in enumerate(prompts):
            with self.subTest(prompt=prompt):
                session = f"session-{number}"
                before = self._records()
                self._prompt(prompt, session)
                records = self._records()
                self.assertEqual(len(records), len(before) + 1)
                self.assertEqual(records[:-1], before)
                self._record_matches(records[-1], prompt, session)
                saved = self.inbox.read_bytes()
                self._prompt(prompt, session)
                self.assertEqual(self.inbox.read_bytes(), saved)
                self._prompt(prompt, session + "-other")
                repeated = self._records()
                self.assertEqual(repeated[:-1], records)
                self._record_matches(repeated[-1], prompt, session + "-other")

    def test_plain_prompts_are_not_logged(self):
        """Invariant.
        Scenario: Given the prompts `how's it going?`, `what's going on?` and `We ready to close this?`, then the hook writes nothing
        """
        for prompt in ("how's it going?", "what's going on?", "We ready to close this?"):
            with self.subTest(prompt=prompt):
                self._prompt(prompt)
                self.assertEqual(self._records(), [])
                if self.inbox.exists():
                    self.assertEqual(self.inbox.read_bytes(), b"")

    def test_correct_prefix_prints_nothing(self):
        """Outcome.
        Scenario: Given the prompt `/correct resume the GO-030 goal`, then the hook writes one inbox line and prints nothing to stdout
        """
        prompt = "/correct resume the GO-030 goal"
        self._prompt(prompt)
        records = self._records()
        self.assertEqual(len(records), 1)
        self._record_matches(records[0], prompt, "session-one")
        saved = self.inbox.read_bytes()
        self._prompt(prompt)
        self.assertEqual(self.inbox.read_bytes(), saved)


class Propose(_CLI):
    def test_new_rule_is_promoted(self):
        """Outcome.
        Scenario: Given an items file naming a rule that is in neither the index nor the table, then propose prints one `promote` line for it with its slug, quote and date
        """
        result = self._propose(
            [
                {
                    "rule": "Keep approvals",
                    "quote": "Use the approval already given.",
                    "at": DATE,
                }
            ]
        )
        self._success(result)
        self.assertEqual(
            result.stdout,
            b"promote | Keep approvals | keep_approvals | "
            b"Use the approval already given. (2026-12-07)\n",
        )
        self.assertEqual(self.table.read_bytes(), TABLE.encode())
        self.assertEqual(self.index.read_bytes(), INDEX.encode())
        self.assertEqual(
            sorted(path.name for path in self.shared.iterdir()), ["INDEX.md"]
        )

    def test_repeated_rule_is_a_build(self):
        """Outcome.
        Scenario: Given an items file naming a rule that already has a table row, then propose prints one `build` line for it with the row's status and prose home
        """
        for status in ("prose-only", "enforced"):
            with self.subTest(status=status):
                content = (
                    TABLE
                    + "| Keep approvals | first source | _shared-memory/first.md | "
                    + f"tests/approval.py::test_reuse | {status} |\n"
                    + "| KEEP APPROVALS | second source | _shared-memory/second.md | "
                    + "different-check | planned |\n"
                )
                self._write(self.table, content)
                result = self._propose(
                    [
                        {
                            "rule": "  KEEP APPROVALS  ",
                            "quote": "I already approved.",
                            "at": DATE,
                        }
                    ]
                )
                self._success(result)
                self.assertEqual(
                    result.stdout,
                    (
                        f"build | KEEP APPROVALS | {status} | _shared-memory/first.md | "
                        "I already approved. (2026-12-07)\n"
                    ).encode(),
                )
                self.assertEqual(self.table.read_bytes(), content.encode())

    def test_nothing_to_propose_prints_nothing(self):
        """Invariant.
        Scenario: Given no items and an index whose every rule has a row, then propose prints nothing and exits 0
        """
        self._write(
            self.index,
            INDEX + "- [Keep approvals](feedback_keep_approvals.md) Keep the approval.\n",
        )
        self._write(
            self.shared / "feedback_keep_approvals.md",
            feedback("keep_approvals", "Keep the approval."),
        )
        self._write(
            self.table,
            TABLE
            + '| Keep approvals | "Keep the approval." (2026-12-07) | '
            + "_shared-memory/feedback_keep_approvals.md |  | prose-only |\n",
        )
        before = self._snapshot()
        result = self._propose()
        if not self._cli_absent(result):
            self._success(result)
        self.assertEqual(result.stdout, b"")
        self.assertEqual(self._snapshot(), before)

    def test_two_items_with_one_new_rule_are_two_promotes(self):
        """Outcome.
        Scenario: Given two items with different quotes and the same new rule, then propose prints two `promote` lines, one per item, with the same slug
        """
        result = self._propose(
            [
                {"rule": "Keep approvals", "quote": "First correction.", "at": DATE},
                {
                    "rule": "Keep approvals",
                    "quote": "Second correction.",
                    "at": "2026-12-08",
                },
            ]
        )
        self._success(result)
        self.assertEqual(
            result.stdout,
            b"promote | Keep approvals | keep_approvals | First correction. (2026-12-07)\n"
            b"promote | Keep approvals | keep_approvals | Second correction. (2026-12-08)\n",
        )

    def test_add_source_line_is_verbatim_with_tabs(self):
        """Outcome.
        Scenario: Given a feedback file whose dated quoted line holds tabs and trailing spaces, then the `add` line's source field is that line with its tabs and spaces intact
        """
        source = '\tDorian, 2026-12-07:\t"Keep\tthese tabs."\t  '
        self._write(self.index, INDEX + "- [Keep tabs](tabs.md) A tab rule.\n")
        self._write(self.shared / "tabs.md", "An introduction.\r\n" + source + "\r\n")
        before = self._snapshot()
        result = self._propose()
        self._success(result)
        self.assertEqual(
            result.stdout,
            f"add | Keep tabs | {source} | _shared-memory/tabs.md\n".encode(),
        )
        self.assertEqual(self._snapshot(), before)

    def test_frontmatter_is_between_the_first_and_next_delimiter(self):
        """Outcome.
        Scenario: Given a linked feedback file whose `---` block starts on its second line and names a rule, and another linked file whose `---` block has no closing `---` and names a second rule, then an item for the first rule prints no `promote` line and an item for the second prints one; and when neither file's index title has a row, propose also prints one `add` line per file, the first with the block's `description` as its source and the second with an empty source, written as `add | <title> |  | <prose home>`, two spaces between those two pipes
        """
        self._write(
            self.index,
            INDEX
            + "- [Shifted title](shifted.md) First summary.\n"
            + "- [Open title](open.md) Second summary.\n",
        )
        self._write(
            self.shared / "shifted.md",
            "Preamble\n---\nname: shifted_rule\ndescription: 'Shifted description'\n---\n",
        )
        self._write(
            self.shared / "open.md",
            "---\nname: open_rule\ndescription: 'Must not leak'\n",
        )
        result = self._propose(
            [
                {
                    "rule": "shifted_rule",
                    "quote": "Already indexed by name.",
                    "at": DATE,
                },
                {"rule": "open_rule", "quote": "No closed block.", "at": DATE},
            ]
        )
        self._success(result)
        expected = (
            b"add | Shifted title | Shifted description | _shared-memory/shifted.md\n"
            b"add | Open title |  | _shared-memory/open.md\n"
            b"promote | open_rule | open_rule | No closed block. (2026-12-07)\n"
        )
        self.assertEqual(result.stdout, expected)
        applied = self._apply(result.stdout)
        self._success(applied)
        self.assertEqual(
            self.table.read_bytes(),
            (
                TABLE
                + "| Shifted title | Shifted description | _shared-memory/shifted.md |  | prose-only |\n"
                + "| Open title |  | _shared-memory/open.md |  | prose-only |\n"
                + '| open_rule | "No closed block." (2026-12-07) | '
                + "_shared-memory/feedback_open_rule.md |  | prose-only |\n"
            ).encode(),
        )


class Apply(_CLI):
    def test_promote_writes_feedback_index_and_row(self):
        """Outcome.
        Scenario: Given a `promote` proposal applied, then the shared folder holds a new feedback file, INDEX.md gained its line, and the table gained a `prose-only` row for it
        """
        self._write(
            self.proposals,
            "promote | Keep approvals | keep_approvals | Use the approval already given. (2026-12-07)\n",
        )
        before = self._snapshot()
        result = self._apply()
        self._success(result)
        self._promotion_is_written(
            "Keep approvals", "keep_approvals", "Use the approval already given."
        )
        path = self.shared / "feedback_keep_approvals.md"
        self.assertEqual(
            result.stdout,
            f"{path}\n{self.index}\n{self.table}\n".encode(),
        )
        after = self._snapshot()
        self.assertEqual(
            set(after) - set(before), {"shared/feedback_keep_approvals.md"}
        )
        for name, original in before.items():
            if name not in {"shared/INDEX.md", "corrections.md"}:
                self.assertEqual(after[name], original, name)

    def test_build_sets_planned_and_keeps_check(self):
        """Outcome.
        Scenario: Given a `build` proposal applied, then that row's status is `planned`, its source cell ends with the new sighting, and its check cell is unchanged
        """
        self.index.unlink()
        check = "tests/test_approvals.py::Approval.test_reuse"
        duplicate = (
            "| KEEP APPROVALS | untouched | _shared-memory/second.md | "
            "other-check | prose-only |\n"
        )
        for initial, expected_status in (
            ("prose-only", "planned"),
            ("enforced", "enforced"),
        ):
            with self.subTest(initial=initial):
                self._write(
                    self.table,
                    TABLE
                    + f"| Keep approvals | original | _shared-memory/first.md | {check} | {initial} |\n"
                    + duplicate,
                )
                result = self._apply(
                    "build | keep approvals | ignored | ignored.md | First repeat. (2026-12-07)\n"
                    "build | KEEP APPROVALS | ignored | ignored.md | Second repeat. (2026-12-08)\n"
                )
                self._success(result)
                self.assertEqual(
                    self.table.read_bytes(),
                    (
                        TABLE
                        + '| Keep approvals | original; again 2026-12-07: "First repeat."'
                        + '; again 2026-12-08: "Second repeat." | _shared-memory/first.md | '
                        + f"{check} | {expected_status} |\n"
                        + duplicate
                    ).encode(),
                )
                self.assertEqual(result.stdout, f"{self.table}\n".encode())
                self.assertFalse(self.index.exists())

    def test_never_overwrites_a_feedback_file_or_writes_an_em_dash(self):
        """Invariant.
        Scenario: A feedback file that already exists being overwritten by apply must never happen
        Scenario: An em dash character written into the table or a feedback file by apply must never happen
        """
        existing = self.shared / "feedback_taken.md"
        self._write(existing, b"Keep this existing file byte for byte.\r\n")
        self._write(
            self.proposals,
            "promote | New — rule | new_rule | A new — correction. (2026-12-07)\n"
            "promote | Taken | taken | Must not replace it. (2026-12-07)\n",
        )
        before = self._snapshot()
        refused = self._apply()
        self.assertEqual(refused.returncode, 2, refused.stderr)
        self.assertEqual(refused.stdout, b"")
        if not self._cli_absent(refused):
            self.assertEqual(refused.stderr, f"exists {existing}\n".encode())
        self.assertEqual(self._snapshot(), before)

        self._write(
            self.proposals,
            "promote | Safe — rule | safe_rule | Use — safe text. (2026-12-07)\n",
        )
        before = self._snapshot()
        result = self._apply()
        if not self._cli_absent(result):
            self._success(result)
            self._promotion_is_written(
                "Safe U+2014 rule", "safe_rule", "Use U+2014 safe text."
            )
        after = self._snapshot()
        self.assertEqual(
            existing.read_bytes(), b"Keep this existing file byte for byte.\r\n"
        )
        for name, contents in after.items():
            if before.get(name) != contents:
                self.assertNotIn("\u2014".encode(), contents, name)

    def test_crlf_lines_stay_byte_for_byte(self):
        """Outcome.
        Scenario: Given a table whose lines end in CRLF and a `build` proposal applied, then every untouched line keeps its CRLF bytes and only the edited row changes
        """
        prefix = TABLE.replace("\n", "\r\n").encode()
        row = (
            b"| Keep approvals | original | _shared-memory/first.md | keep-check | prose-only |\r\n"
        )
        tail = (
            b"| Other rule  | source  | _shared-memory/other.md | other-check | enforced |\r\n"
            b"\r\nUntouched content CR\r\r\n"
        )
        self._write(self.table, prefix + row + tail)
        result = self._apply(
            "build | Keep approvals | prose-only | _shared-memory/first.md | Keep it. (2026-12-07)\n"
        )
        self._success(result)
        edited = (
            b'| Keep approvals | original; again 2026-12-07: "Keep it." | '
            b"_shared-memory/first.md | keep-check | planned |\r\n"
        )
        self.assertEqual(self.table.read_bytes(), prefix + edited + tail)

    def test_unterminated_last_line_gets_lf_appends(self):
        r"""Outcome.
        Scenario: Given a table whose last line has no terminator and whose earlier lines end in CRLF, then an appended row is preceded by `\n` and ends in `\n`, and the earlier lines keep their CRLF
        """
        original = TABLE.replace("\n", "\r\n").encode() + b"Unterminated footer"
        self._write(self.table, original)
        result = self._apply(
            "add | First new rule | First source | _shared-memory/first.md\n"
            "add | Second new rule |  | _shared-memory/second.md\n"
        )
        self._success(result)
        self.assertEqual(
            self.table.read_bytes(),
            original
            + b"\n| First new rule | First source | _shared-memory/first.md |  | prose-only |\n"
            + b"| Second new rule |  | _shared-memory/second.md |  | prose-only |\n",
        )
        self.assertEqual(result.stdout, f"{self.table}\n".encode())

    def test_em_dash_rule_round_trips_to_a_build(self):
        """Outcome.
        Scenario: Given a table row whose rule holds the text `U+2014` and an item whose rule holds the em dash character in that place, then propose prints a `build` line and apply finds that row
        """
        self._write(
            self.table,
            TABLE
            + "| Use U+2014 approvals | original | _shared-memory/approval.md | keep-check | prose-only |\n",
        )
        result = self._propose(
            [
                {
                    "rule": "Use — approvals",
                    "quote": "Proceed — already approved.",
                    "at": DATE,
                }
            ]
        )
        self._success(result)
        self.assertEqual(
            result.stdout,
            b"build | Use U+2014 approvals | prose-only | _shared-memory/approval.md | "
            b"Proceed U+2014 already approved. (2026-12-07)\n",
        )
        applied = self._apply(result.stdout)
        self._success(applied)
        self.assertEqual(
            self.table.read_bytes(),
            (
                TABLE
                + '| Use U+2014 approvals | original; again 2026-12-07: "Proceed U+2014 already approved." | '
                + "_shared-memory/approval.md | keep-check | planned |\n"
            ).encode(),
        )

    def test_quote_spaces_survive_the_round_trip(self):
        """Outcome.
        Scenario: Given an item whose quote starts and ends with two spaces, then the `promote` line and the feedback file carry those spaces
        """
        quote = "  Keep both ends.  "
        result = self._propose(
            [{"rule": "Keep quote spaces", "quote": quote, "at": DATE}]
        )
        self._success(result)
        self.assertEqual(
            result.stdout,
            f"promote | Keep quote spaces | keep_quote_spaces | {quote} ({DATE})\n".encode(),
        )
        self._success(self._apply(result.stdout))
        self._promotion_is_written("Keep quote spaces", "keep_quote_spaces", quote)

    def test_each_control_character_becomes_one_space(self):
        """Outcome.
        Scenario: Given an item whose quote holds two tab characters side by side, then the `promote` line and the feedback file hold two spaces in their place, one per character
        """
        quote = "A\t\tB" + "".join(chr(code) for code in range(32)) + "\x7fC"
        cleaned = "A  B" + (" " * 33) + "C"
        result = self._propose(
            [{"rule": "Keep control spacing", "quote": quote, "at": DATE}]
        )
        self._success(result)
        self.assertEqual(
            result.stdout,
            f"promote | Keep control spacing | keep_control_spacing | {cleaned} ({DATE})\n".encode(),
        )
        self._success(self._apply(result.stdout))
        self._promotion_is_written(
            "Keep control spacing", "keep_control_spacing", cleaned
        )

    def test_content_cr_before_the_terminator_survives(self):
        """Outcome.
        Scenario: Given a feedback file whose dated quoted line ends in a CR before its LF terminator, then the `add` line's source field is that line verbatim, CR included, and after apply the table cell holds that line with one space in the CR's place, so the cell ends in that space before its ` |`, and nothing else is lost
        """
        source = 'Dorian, 2026-12-07: "Keep the CR."\r'
        self._write(
            self.index, INDEX + "- [Keep content CR](cr.md) Keep the source.\n"
        )
        linked = self.shared / "cr.md"
        original = ("Introduction\r\n" + source + "\r\n").encode()
        self._write(linked, original)
        result = self._propose()
        self._success(result)
        self.assertEqual(
            result.stdout,
            f"add | Keep content CR | {source} | _shared-memory/cr.md\n".encode(),
        )
        self._success(self._apply(result.stdout))
        self.assertEqual(
            self.table.read_bytes(),
            (
                TABLE
                + '| Keep content CR | Dorian, 2026-12-07: "Keep the CR."  | '
                + "_shared-memory/cr.md |  | prose-only |\n"
            ).encode(),
        )
        self.assertEqual(linked.read_bytes(), original)

    def test_backslash_pipe_in_a_quote_round_trips(self):
        """Outcome.
        Scenario: Given an item whose quote holds the two characters backslash and pipe, then the feedback file and the INDEX line hold those two characters, and the table cell holds backslash, backslash, pipe
        """
        quote = r"Keep A \| B literal."
        result = self._propose(
            [{"rule": "Keep literal pipes", "quote": quote, "at": DATE}]
        )
        self._success(result)
        expected_quote = r"Keep A \\\| B literal."
        self.assertEqual(
            result.stdout,
            f"promote | Keep literal pipes | keep_literal_pipes | {expected_quote} ({DATE})\n".encode(),
        )
        self._success(self._apply(result.stdout))
        self._promotion_is_written(
            "Keep literal pipes",
            "keep_literal_pipes",
            quote,
            cell_quote=r"Keep A \\| B literal.",
        )


if __name__ == "__main__":
    unittest.main()
