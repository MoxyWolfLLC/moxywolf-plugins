# drafted-by: gpt/gpt-6-astra
"""Black-box goal tests; candidate files are never imported or read by these tests."""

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
INDEX = "# Feedback\n"


def feedback(slug, quote):
    """The feedback document specified by the plan, as literal expected output."""
    return (
        "---\n"
        f"name: {slug}\n"
        f"description: {quote}\n"
        "type: feedback\n"
        "scope: team-shared\n"
        f"established: {DATE}\n"
        "---\n\n"
        "## The rule\n\n"
        f'Dorian, {DATE}: "{quote}"\n\n'
        "## Why\n\n"
        "Dorian corrected this once; a second time makes it a build (XE-051).\n\n"
        "## Enforcement\n\n"
        "None.\n"
    ).encode("utf-8")


class _Case(unittest.TestCase):
    def setUp(self):
        self.candidate = os.path.abspath(os.environ["GOAL_CANDIDATE"])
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
        self.work = self.root / "work"
        self.work.mkdir()
        self.index.write_bytes(INDEX.encode("utf-8"))
        self.table.write_bytes(TABLE.encode("utf-8"))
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

    def _run(self, script, *args, stdin=None):
        return subprocess.run(
            [sys.executable, os.path.join(self.candidate, script)]
            + [str(arg) for arg in args],
            cwd=self.candidate,
            env=self.env,
            input=stdin,
            capture_output=True,
            timeout=120,
        )

    def _ok(self, result):
        self.assertEqual(
            result.returncode,
            0,
            f"stdout={result.stdout!r}\nstderr={result.stderr!r}",
        )
        self.assertEqual(result.stderr, b"")
        return result

    def _missing_cli(self, result):
        # The baseline has no corrections.py. Only invariants allow Python's
        # precise missing-entry-point failure; other failures remain failures.
        path = os.path.join(self.candidate, SCRIPT)
        suffix = (
            f"can't open file '{path}': "
            "[Errno 2] No such file or directory\n"
        ).encode("utf-8")
        return (
            result.returncode == 2
            and result.stdout == b""
            and result.stderr.endswith(suffix)
        )

    def _propose(self, items=None, check=True):
        args = ["propose", "--index", self.index, "--table", self.table]
        if items is not None:
            self.items.write_bytes(
                json.dumps(items, ensure_ascii=False).encode("utf-8")
            )
            args.extend(["--items", self.items])
        result = self._run(SCRIPT, *args)
        return self._ok(result) if check else result

    def _apply(self, proposals, check=True):
        if isinstance(proposals, str):
            proposals = proposals.encode("utf-8")
        self.proposals.write_bytes(proposals)
        result = self._run(
            SCRIPT,
            "apply",
            "--table", self.table,
            "--shared", self.shared,
            "--proposals", self.proposals,
        )
        return self._ok(result) if check else result

    def _prompt(self, text, session="session-one"):
        payload = {
            "prompt": text,
            "session_id": session,
            "cwd": str(self.work),
        }
        return self._ok(self._run(
            HOOK,
            "prompt",
            stdin=json.dumps(payload).encode("utf-8"),
        ))

    def _records(self):
        if not self.inbox.exists():
            return []
        data = self.inbox.read_bytes()
        self.assertTrue(data.endswith(b"\n"), data)
        return [
            json.loads(line.decode("utf-8"))
            for line in data.split(b"\n")
            if line
        ]

    def _artifacts(self):
        result = {"corrections.md": self.table.read_bytes()}
        for path in self.shared.rglob("*"):
            if path.is_file():
                result["shared/" + path.relative_to(self.shared).as_posix()] = (
                    path.read_bytes()
                )
        return result

    def _assert_promoted(self, rule, slug, quote, cell_quote=None):
        if cell_quote is None:
            cell_quote = quote
        path = self.shared / f"feedback_{slug}.md"
        self.assertTrue(path.is_file(), f"Feedback file was not written: {path}")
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


class Hook(_Case):
    def test_dorians_corrections_are_logged(self):
        r"""Scenario: Given the prompt `What part of I approved everything and you need to push all of this into main and production for me to test? Did you miss?`, then the hook writes one inbox line holding it
        Scenario: Given the prompt `You've GOT to stop this bullshit of stopping and asking for me to approve PRs.`, then the hook writes one inbox line holding it
        """
        prompts = [
            "What part of I approved everything and you need to push all of "
            "this into main and production for me to test? Did you miss?",
            "You've GOT to stop this bullshit of stopping and asking for me "
            "to approve PRs.",
        ]
        for number, prompt in enumerate(prompts):
            with self.subTest(prompt=prompt):
                result = self._prompt(prompt, f"session-{number}")
                self.assertEqual(result.stdout, b"")
                records = self._records()
                self.assertEqual(len(records), number + 1)
                record = records[-1]
                self.assertEqual(set(record), {"at", "session", "cwd", "text"})
                self.assertEqual(record["text"], prompt)
                self.assertEqual(record["session"], f"session-{number}")
                self.assertEqual(record["cwd"], str(self.work))
                self.assertRegex(
                    record["at"],
                    r"\A\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z\Z",
                )

        before = self.inbox.read_bytes()
        self.assertEqual(self._prompt(prompts[0], "session-0").stdout, b"")
        self.assertEqual(self.inbox.read_bytes(), before)
        self.assertEqual(self._prompt(prompts[0], "another-session").stdout, b"")
        records = self._records()
        self.assertEqual(len(records), 3)
        self.assertEqual(records[-1]["text"], prompts[0])
        self.assertEqual(records[-1]["session"], "another-session")

    def test_plain_prompts_are_not_logged(self):
        r"""Scenario: Given the prompts `how's it going?`, `what's going on?` and `We ready to close this?`, then the hook writes nothing"""
        for prompt in [
            "how's it going?",
            "what's going on?",
            "We ready to close this?",
            "/corrections are due",
        ]:
            with self.subTest(prompt=prompt):
                self.assertEqual(self._prompt(prompt).stdout, b"")
                self.assertEqual(self._records(), [])

    def test_correct_prefix_prints_nothing(self):
        r"""Scenario: Given the prompt `/correct resume the GO-030 goal`, then the hook writes one inbox line and prints nothing to stdout"""
        prompt = "/correct resume the GO-030 goal"
        result = self._prompt(prompt)
        self.assertEqual(result.stdout, b"")
        records = self._records()
        self.assertEqual(len(records), 1)
        self.assertEqual(records[0]["text"], prompt)

        before = self.inbox.read_bytes()
        self.assertEqual(self._prompt(prompt).stdout, b"")
        self.assertEqual(self.inbox.read_bytes(), before)

        for number, marked in enumerate([
            "[correction] use tabs",
            "Please [CoRrEcTiOn] keep the quote",
            "\t \n/correct the table",
        ]):
            with self.subTest(prompt=marked):
                self.assertEqual(self._prompt(marked).stdout, b"")
                records = self._records()
                self.assertEqual(len(records), number + 2)
                self.assertEqual(records[-1]["text"], marked)


class Propose(_Case):
    def test_new_rule_is_promoted(self):
        r"""Scenario: Given an items file naming a rule that is in neither the index nor the table, then propose prints one `promote` line for it with its slug, quote and date"""
        before = self._artifacts()
        result = self._propose([{
            "rule": "Verify before release",
            "quote": "Run the check first.",
            "at": DATE,
        }])
        self.assertEqual(
            result.stdout,
            b"promote | Verify before release | verify_before_release | "
            b"Run the check first. (2026-12-07)\n",
        )
        self.assertEqual(self._artifacts(), before)

    def test_repeated_rule_is_a_build(self):
        r"""Scenario: Given an items file naming a rule that already has a table row, then propose prints one `build` line for it with the row's status and prose home"""
        self.table.write_bytes((
            TABLE
            + '| Verify before release | "Earlier" (2026-12-06) | '
            "_shared-memory/feedback_verify.md | checks/verify.py | prose-only |\n"
        ).encode("utf-8"))
        before = self._artifacts()
        result = self._propose([{
            "rule": "Verify before release",
            "quote": "I already asked for the check.",
            "at": DATE,
        }])
        self.assertEqual(
            result.stdout,
            b"build | Verify before release | prose-only | "
            b"_shared-memory/feedback_verify.md | "
            b"I already asked for the check. (2026-12-07)\n",
        )
        self.assertEqual(self._artifacts(), before)

    def test_nothing_to_propose_prints_nothing(self):
        r"""Scenario: Given no items and an index whose every rule has a row, then propose prints nothing and exits 0"""
        self.index.write_bytes(
            b"- [Existing rule](feedback_existing.md) Existing summary\n"
        )
        (self.shared / "feedback_existing.md").write_bytes(
            b"---\nname: existing_rule\ndescription: Existing summary\n---\n"
        )
        self.table.write_bytes((
            TABLE
            + "| Existing rule | Existing source | "
            "_shared-memory/feedback_existing.md |  | prose-only |\n"
        ).encode("utf-8"))
        before = self._artifacts()
        result = self._propose(check=False)
        self.assertEqual(result.stdout, b"")
        self.assertEqual(self._artifacts(), before)
        if not self._missing_cli(result):
            self._ok(result)

    def test_two_items_with_one_new_rule_are_two_promotes(self):
        r"""Scenario: Given two items with different quotes and the same new rule, then propose prints two `promote` lines, one per item, with the same slug"""
        result = self._propose([
            {
                "rule": "Verify before release",
                "quote": "Run the check first.",
                "at": "2026-12-06",
            },
            {
                "rule": "Verify before release",
                "quote": "You need to run the check.",
                "at": DATE,
            },
        ])
        self.assertEqual(
            result.stdout,
            b"promote | Verify before release | verify_before_release | "
            b"Run the check first. (2026-12-06)\n"
            b"promote | Verify before release | verify_before_release | "
            b"You need to run the check. (2026-12-07)\n",
        )
        before = self._artifacts()
        refused = self._apply(result.stdout, check=False)
        self.assertEqual(refused.returncode, 2, refused.stderr)
        self.assertEqual(refused.stdout, b"")
        self.assertEqual(
            refused.stderr,
            f"exists {self.shared / 'feedback_verify_before_release.md'}\n".encode(),
        )
        self.assertEqual(self._artifacts(), before)

    def test_add_source_line_is_verbatim_with_tabs(self):
        r"""Scenario: Given a feedback file whose dated quoted line holds tabs and trailing spaces, then the `add` line's source field is that line with its tabs and spaces intact"""
        self.index.write_bytes(
            b"- [Keep source](feedback_source.md) A source preservation rule\n"
        )
        source = '  Dorian,\t2026-12-07: "Keep\tthese tabs"  \t '
        (self.shared / "feedback_source.md").write_bytes(
            (
                "---\r\nname: keep_source\r\n"
                "description: Do not choose this fallback\r\n---\r\n"
                + source + "\r\n"
                + 'Dorian, 2026-12-08: "Do not choose the later quote"\r\n'
            ).encode("utf-8")
        )
        before = self._artifacts()
        result = self._propose()
        self.assertEqual(
            result.stdout,
            (
                "add | Keep source | " + source
                + " | _shared-memory/feedback_source.md\n"
            ).encode("utf-8"),
        )
        self.assertEqual(self._artifacts(), before)

    def test_frontmatter_is_between_the_first_and_next_delimiter(self):
        r"""Scenario: Given a linked feedback file whose `---` block starts on its second line and names a rule, and another linked file whose `---` block has no closing `---` and names a second rule, then an item for the first rule prints no `promote` line and an item for the second prints one; and when neither file's index title has a row, propose also prints one `add` line per file, the first with the block's `description` as its source and the second with an empty source, written as `add | <title> |  | <prose home>`, two spaces between those two pipes"""
        index = (
            "- [Indexed first](feedback_first.md) First summary\n"
            "- [Indexed second](feedback_second.md) Second summary\n"
        )
        self.index.write_bytes(index.encode("utf-8"))
        first = (
            "Preamble\n"
            "---\n"
            "name: First rule\n"
            'description: "Description from the closed block"\n'
            "---\n"
            "Body without a dated quotation.\n"
        ).encode("utf-8")
        second = (
            "Preamble\n"
            "---\n"
            "name: Second rule\n"
            "description: This unclosed block is not frontmatter\n"
        ).encode("utf-8")
        (self.shared / "feedback_first.md").write_bytes(first)
        (self.shared / "feedback_second.md").write_bytes(second)

        result = self._propose([
            {"rule": "First rule", "quote": "Already named.", "at": DATE},
            {"rule": "Second rule", "quote": "Needs promotion.", "at": DATE},
        ])
        self.assertEqual(
            result.stdout,
            b"add | Indexed first | Description from the closed block | "
            b"_shared-memory/feedback_first.md\n"
            b"add | Indexed second |  | _shared-memory/feedback_second.md\n"
            b"promote | Second rule | second_rule | "
            b"Needs promotion. (2026-12-07)\n",
        )
        self._apply(result.stdout)
        self.assertEqual(
            self.table.read_bytes(),
            (
                TABLE
                + "| Indexed first | Description from the closed block | "
                "_shared-memory/feedback_first.md |  | prose-only |\n"
                "| Indexed second |  | "
                "_shared-memory/feedback_second.md |  | prose-only |\n"
                '| Second rule | "Needs promotion." (2026-12-07) | '
                "_shared-memory/feedback_second_rule.md |  | prose-only |\n"
            ).encode("utf-8"),
        )
        self.assertEqual((self.shared / "feedback_first.md").read_bytes(), first)
        self.assertEqual((self.shared / "feedback_second.md").read_bytes(), second)
        self.assertEqual(
            (self.shared / "feedback_second_rule.md").read_bytes(),
            feedback("second_rule", "Needs promotion."),
        )
        self.assertEqual(
            self.index.read_bytes(),
            (
                index
                + "- [Second rule](feedback_second_rule.md) Needs promotion.\n"
            ).encode("utf-8"),
        )


class Apply(_Case):
    def test_promote_writes_feedback_index_and_row(self):
        r"""Scenario: Given a `promote` proposal applied, then the shared folder holds a new feedback file, INDEX.md gained its line, and the table gained a `prose-only` row for it"""
        result = self._apply(
            "promote | Verify before release | verify_before_release | "
            "Run the check first. (2026-12-07)\n"
        )
        self._assert_promoted(
            "Verify before release", "verify_before_release", "Run the check first."
        )
        self.assertEqual(
            result.stdout,
            (
                f"{self.shared / 'feedback_verify_before_release.md'}\n"
                f"{self.index}\n"
                f"{self.table}\n"
            ).encode("utf-8"),
        )
        self.assertEqual(
            set(self._artifacts()),
            {
                "corrections.md",
                "shared/INDEX.md",
                "shared/feedback_verify_before_release.md",
            },
        )

    def test_build_sets_planned_and_keeps_check(self):
        r"""Scenario: Given a `build` proposal applied, then that row's status is `planned`, its source cell ends with the new sighting, and its check cell is unchanged"""
        self.table.write_bytes((
            TABLE
            + '| Verify before release | "Earlier" (2026-12-06) | '
            "_shared-memory/feedback_verify.md | checks/verify.py --strict | prose-only |\n"
        ).encode("utf-8"))
        index_before = self.index.read_bytes()
        result = self._apply(
            "build | Verify before release | ignored-status | ignored-home | "
            "Run the check first. (2026-12-07)\n"
        )
        self.assertEqual(
            self.table.read_bytes(),
            (
                TABLE
                + '| Verify before release | "Earlier" (2026-12-06); '
                'again 2026-12-07: "Run the check first." | '
                "_shared-memory/feedback_verify.md | checks/verify.py --strict | planned |\n"
            ).encode("utf-8"),
        )
        self.assertEqual(self.index.read_bytes(), index_before)
        self.assertEqual(set(self._artifacts()), {"corrections.md", "shared/INDEX.md"})
        self.assertEqual(result.stdout, f"{self.table}\n".encode("utf-8"))

    def test_never_overwrites_a_feedback_file_or_writes_an_em_dash(self):
        r"""Scenario: A feedback file that already exists being overwritten by apply must never happen
        Scenario: An em dash character written into the table or a feedback file by apply must never happen
        """
        existing = self.shared / "feedback_existing.md"
        sentinel = b"Existing feedback must remain byte-for-byte.\r\n"
        existing.write_bytes(sentinel)
        before = self._artifacts()
        result = self._apply(
            "promote | Fresh rule | fresh_rule | First proposal (2026-12-07)\n"
            "promote | Existing rule | existing | Replacement (2026-12-07)\n",
            check=False,
        )
        self.assertEqual(result.stdout, b"")
        self.assertEqual(self._artifacts(), before)
        if not self._missing_cli(result):
            self.assertEqual(result.returncode, 2, result.stderr)
            self.assertEqual(result.stderr, f"exists {existing}\n".encode("utf-8"))

        result = self._apply(
            "promote | Verify \u2014 then release | verify_then_release | "
            "Check \u2014 then push. (2026-12-07)\n",
            check=False,
        )
        if self._missing_cli(result):
            self.assertEqual(self._artifacts(), before)
        else:
            self._ok(result)
            self.assertEqual(
                (self.shared / "feedback_verify_then_release.md").read_bytes(),
                feedback("verify_then_release", "Check U+2014 then push."),
            )
            self.assertIn(b"Verify U+2014 then release", self.table.read_bytes())
            self.assertIn(b"Check U+2014 then push.", self.table.read_bytes())
        self.assertEqual(existing.read_bytes(), sentinel)
        for name, data in self._artifacts().items():
            with self.subTest(path=name):
                self.assertNotIn("\u2014".encode("utf-8"), data)

    def test_crlf_lines_stay_byte_for_byte(self):
        r"""Scenario: Given a table whose lines end in CRLF and a `build` proposal applied, then every untouched line keeps its CRLF bytes and only the edited row changes"""
        prefix = (
            "# Corrections  \r\n\r\n"
            "| rule | source | prose home | check | status |\r\n"
            "| --- | --- | --- | --- | --- |\r\n"
            "|  Untouched  |  Keep spacing  | home-one | check-one | enforced |\r\n"
        )
        original_row = (
            '| Verify before release | "Earlier" | home-two | check-two | prose-only |\r\n'
        )
        suffix = "\r\nFooter with\ta tab and trailing spaces  \r\n"
        self.table.write_bytes((prefix + original_row + suffix).encode("utf-8"))
        self._apply(
            "build | Verify before release | prose-only | home-two | "
            "Check again. (2026-12-07)\n"
        )
        edited_row = (
            '| Verify before release | "Earlier"; again 2026-12-07: '
            '"Check again." | home-two | check-two | planned |\r\n'
        )
        self.assertEqual(
            self.table.read_bytes(),
            (prefix + edited_row + suffix).encode("utf-8"),
        )

    def test_unterminated_last_line_gets_lf_appends(self):
        r"""Scenario: Given a table whose last line has no terminator and whose earlier lines end in CRLF, then an appended row is preceded by `\n` and ends in `\n`, and the earlier lines keep their CRLF"""
        table_before = (
            TABLE.replace("\n", "\r\n")
            + "| Existing | Old source | old-home | old-check | enforced |"
        ).encode("utf-8")
        index_before = (
            b"# Feedback\r\n"
            b"- [Existing](feedback_existing.md) Old summary"
        )
        self.table.write_bytes(table_before)
        self.index.write_bytes(index_before)
        self._apply(
            "promote | New rule | new_rule | Keep the terminators. (2026-12-07)\n"
        )
        self.assertEqual(
            self.table.read_bytes(),
            table_before
            + b'\n| New rule | "Keep the terminators." (2026-12-07) | '
            b"_shared-memory/feedback_new_rule.md |  | prose-only |\n",
        )
        self.assertEqual(
            self.index.read_bytes(),
            index_before
            + b"\n- [New rule](feedback_new_rule.md) Keep the terminators.\n",
        )
        self.assertEqual(
            (self.shared / "feedback_new_rule.md").read_bytes(),
            feedback("new_rule", "Keep the terminators."),
        )

    def test_em_dash_rule_round_trips_to_a_build(self):
        r"""Scenario: Given a table row whose rule holds the text `U+2014` and an item whose rule holds the em dash character in that place, then propose prints a `build` line and apply finds that row"""
        self.table.write_bytes((
            TABLE
            + "| Verify U+2014 then release | Original source | "
            "original-home | original-check | prose-only |\n"
        ).encode("utf-8"))
        result = self._propose([{
            "rule": "Verify \u2014 then release",
            "quote": "Check again.",
            "at": DATE,
        }])
        self.assertEqual(
            result.stdout,
            b"build | Verify U+2014 then release | prose-only | "
            b"original-home | Check again. (2026-12-07)\n",
        )
        self._apply(result.stdout)
        self.assertEqual(
            self.table.read_bytes(),
            (
                TABLE
                + "| Verify U+2014 then release | Original source; "
                'again 2026-12-07: "Check again." | '
                "original-home | original-check | planned |\n"
            ).encode("utf-8"),
        )
        self.assertEqual(self.index.read_bytes(), INDEX.encode("utf-8"))

    def test_quote_spaces_survive_the_round_trip(self):
        r"""Scenario: Given an item whose quote starts and ends with two spaces, then the `promote` line and the feedback file carry those spaces"""
        quote = "  Keep my spaces.  "
        result = self._propose([{
            "rule": "Keep quote spaces",
            "quote": quote,
            "at": DATE,
        }])
        self.assertEqual(
            result.stdout,
            b"promote | Keep quote spaces | keep_quote_spaces | "
            b"  Keep my spaces.   (2026-12-07)\n",
        )
        self._apply(result.stdout)
        self._assert_promoted("Keep quote spaces", "keep_quote_spaces", quote)

    def test_each_control_character_becomes_one_space(self):
        r"""Scenario: Given an item whose quote holds two tab characters side by side, then the `promote` line and the feedback file hold two spaces in their place, one per character"""
        quote = "Use\t\ttabs\x00\x01\x1f\x7fthen\r\nstop"
        cleaned = "Use  tabs    then  stop"
        result = self._propose([{
            "rule": "Keep control positions",
            "quote": quote,
            "at": DATE,
        }])
        self.assertEqual(
            result.stdout,
            b"promote | Keep control positions | keep_control_positions | "
            b"Use  tabs    then  stop (2026-12-07)\n",
        )
        self._apply(result.stdout)
        self._assert_promoted(
            "Keep control positions", "keep_control_positions", cleaned
        )

    def test_content_cr_before_the_terminator_survives(self):
        r"""Scenario: Given a feedback file whose dated quoted line ends in a CR before its LF terminator, then the `add` line's source field is that line verbatim, CR included, and after apply the table cell holds that line with one space in the CR's place, so the cell ends in that space before its ` |`, and nothing else is lost"""
        self.index.write_bytes(
            b"- [Keep content CR](feedback_content_cr.md) Preserve the source\n"
        )
        source = 'Dorian, 2026-12-07: "Keep this"  \r'
        original_feedback = (
            "---\r\n"
            "name: keep_content_cr\r\n"
            "description: Fallback must not be used\r\n"
            "---\r\n"
            + source + "\r\n"
        ).encode("utf-8")
        linked = self.shared / "feedback_content_cr.md"
        linked.write_bytes(original_feedback)
        result = self._propose()
        self.assertEqual(
            result.stdout,
            (
                "add | Keep content CR | " + source
                + " | _shared-memory/feedback_content_cr.md\n"
            ).encode("utf-8"),
        )
        index_before = self.index.read_bytes()
        self._apply(result.stdout)
        cleaned_source = 'Dorian, 2026-12-07: "Keep this"   '
        self.assertEqual(
            self.table.read_bytes(),
            (
                TABLE
                + "| Keep content CR | " + cleaned_source
                + " | _shared-memory/feedback_content_cr.md |  | prose-only |\n"
            ).encode("utf-8"),
        )
        self.assertEqual(linked.read_bytes(), original_feedback)
        self.assertEqual(self.index.read_bytes(), index_before)

    def test_backslash_pipe_in_a_quote_round_trips(self):
        r"""Scenario: Given an item whose quote holds the two characters backslash and pipe, then the feedback file and the INDEX line hold those two characters, and the table cell holds backslash, backslash, pipe"""
        quote = r"Keep A \| B"
        result = self._propose([{
            "rule": "Backslash quote",
            "quote": quote,
            "at": DATE,
        }])
        self.assertEqual(
            result.stdout,
            (
                r"promote | Backslash quote | backslash_quote | "
                r"Keep A \\\| B (2026-12-07)"
                "\n"
            ).encode("utf-8"),
        )
        self._apply(result.stdout)
        self._assert_promoted(
            "Backslash quote",
            "backslash_quote",
            quote,
            cell_quote=r"Keep A \\| B",
        )


if __name__ == "__main__":
    unittest.main()
