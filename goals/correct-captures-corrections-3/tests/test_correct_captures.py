# drafted-by: gpt/gpt-6-astra
import json
import os
from pathlib import Path
import re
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


class CandidateCase(unittest.TestCase):
    def setUp(self):
        self.candidate = os.environ["GOAL_CANDIDATE"]
        temporary = tempfile.TemporaryDirectory(prefix="correct-captures-")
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
        self.inbox = self.history / "corrections-inbox.jsonl"
        self.home = self.root / "home"
        self.home.mkdir()
        self.environment = os.environ.copy()
        self.environment.update(
            HOME=str(self.home),
            GSTACK_HISTORY_DIR=str(self.history),
            CLAUDE_PLUGIN_DATA=str(self.root / "plugin-data"),
            GSTACK_PSTACK_HOOKS="on",
            PYTHONDONTWRITEBYTECODE="1",
            PYTHONIOENCODING="utf-8",
        )

    def run_program(self, script, *arguments, stdin=None):
        return subprocess.run(
            [sys.executable, script, *map(str, arguments)],
            cwd=self.candidate,
            env=self.environment,
            input=stdin,
            capture_output=True,
            timeout=120,
        )

    def assert_success(self, result):
        self.assertEqual(
            result.returncode,
            0,
            result.stderr.decode("utf-8", errors="replace"),
        )
        self.assertEqual(result.stderr, b"")

    def command_is_absent(self, result):
        # The baseline has no corrections.py. Only invariants permit this
        # precise interpreter refusal; outcomes always require success.
        diagnostic = result.stderr.decode("utf-8", errors="replace")
        return (
            result.returncode == 2
            and result.stdout == b""
            and re.fullmatch(
                r"[^\n]+: can't open file '[^'\n]*/"
                + re.escape(SCRIPT)
                + r"': \[Errno 2\] No such file or directory\n",
                diagnostic,
            )
            is not None
        )

    def snapshot(self):
        return {
            str(path.relative_to(self.root)): path.read_bytes()
            for path in self.root.rglob("*")
            if path.is_file()
        }

    def propose(self, items=None):
        arguments = ["propose", "--index", self.index, "--table", self.table]
        if items is not None:
            self.items.write_bytes(
                json.dumps(items, ensure_ascii=False).encode("utf-8")
            )
            arguments.extend(["--items", self.items])
        before = self.snapshot()
        result = self.run_program(SCRIPT, *arguments)
        self.assertEqual(self.snapshot(), before, "propose modified its inputs")
        return result

    def apply(self, proposals):
        if isinstance(proposals, str):
            proposals = proposals.encode("utf-8")
        self.proposals.write_bytes(proposals)
        return self.run_program(
            SCRIPT,
            "apply",
            "--table",
            self.table,
            "--shared",
            self.shared,
            "--proposals",
            self.proposals,
        )

    def assert_written_paths(self, result, paths):
        self.assert_success(result)
        self.assertEqual(
            result.stdout,
            "".join(f"{path}\n" for path in paths).encode("utf-8"),
        )

    def prompt(self, text, session="session-a"):
        return self.run_program(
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
        records = [
            json.loads(line.decode("utf-8"))
            for line in raw.split(b"\n")
            if line
        ]
        for record in records:
            self.assertEqual(set(record), {"at", "session", "cwd", "text"})
            self.assertEqual(record["cwd"], str(self.root))
            self.assertRegex(
                record["at"],
                r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$",
            )
        return records


class Hook(CandidateCase):
    def test_dorians_corrections_are_logged(self):
        """
        Scenario: Given the prompt `What part of I approved everything and you need to push all of this into main and production for me to test? Did you miss?`, then the hook writes one inbox line holding it
        Scenario: Given the prompt `You've GOT to stop this bullshit of stopping and asking for me to approve PRs.`, then the hook writes one inbox line holding it
        """
        prompts = [
            "What part of I approved everything and you need to push all of "
            "this into main and production for me to test? Did you miss?",
            "You've GOT to stop this bullshit of stopping and asking for me "
            "to approve PRs.",
            "[CoRrEcTiOn] use tabs",
            " \t/correct the table",
        ]
        expected = []
        for number, prompt in enumerate(prompts):
            with self.subTest(prompt=prompt):
                session = f"session-{number}"
                result = self.prompt(prompt, session)
                self.assert_success(result)
                self.assertEqual(result.stdout, b"")
                expected.append((session, prompt))
                self.assertEqual(
                    [(row["session"], row["text"]) for row in self.inbox_records()],
                    expected,
                )

                result = self.prompt(prompt, session)
                self.assert_success(result)
                self.assertEqual(result.stdout, b"")
                self.assertEqual(len(self.inbox_records()), len(expected))

        result = self.prompt(prompts[0], "another-session")
        self.assert_success(result)
        self.assertEqual(result.stdout, b"")
        expected.append(("another-session", prompts[0]))
        self.assertEqual(
            [(row["session"], row["text"]) for row in self.inbox_records()],
            expected,
        )

    def test_plain_prompts_are_not_logged(self):
        """
        Scenario: Given the prompts `how's it going?`, `what's going on?` and `We ready to close this?`, then the hook writes nothing
        """
        for prompt in (
            "how's it going?",
            "what's going on?",
            "We ready to close this?",
            "/corrections are due",
        ):
            with self.subTest(prompt=prompt):
                result = self.prompt(prompt)
                self.assert_success(result)
                self.assertEqual(result.stdout, b"")
                self.assertEqual(self.inbox_records(), [])

    def test_correct_prefix_prints_nothing(self):
        """
        Scenario: Given the prompt `/correct resume the GO-030 goal`, then the hook writes one inbox line and prints nothing to stdout
        """
        prompt = "/correct resume the GO-030 goal"
        for _ in range(2):
            result = self.prompt(prompt)
            self.assert_success(result)
            self.assertEqual(result.stdout, b"")
            records = self.inbox_records()
            self.assertEqual(len(records), 1)
            self.assertEqual(records[0]["text"], prompt)
            self.assertEqual(records[0]["session"], "session-a")


class Propose(CandidateCase):
    def test_new_rule_is_promoted(self):
        """
        Scenario: Given an items file naming a rule that is in neither the index nor the table, then propose prints one `promote` line for it with its slug, quote and date
        """
        result = self.propose(
            [
                {
                    "rule": "Ship approved work",
                    "quote": "Push everything I approved.",
                    "at": DATE,
                }
            ]
        )
        self.assert_success(result)
        self.assertEqual(
            result.stdout,
            b"promote | Ship approved work | ship_approved_work | "
            b"Push everything I approved. (2026-12-07)\n",
        )

    def test_repeated_rule_is_a_build(self):
        """
        Scenario: Given an items file naming a rule that already has a table row, then propose prints one `build` line for it with the row's status and prose home
        """
        self.table.write_bytes(
            (
                HEADER
                + '| Ship approved work | "First" (2026-12-01) | '
                "_shared-memory/feedback_ship.md | existing-check | prose-only |\n"
                '| SHIP APPROVED WORK | "Later" (2026-12-02) | '
                "_shared-memory/feedback_duplicate.md | other-check | enforced |\n"
            ).encode("utf-8")
        )
        result = self.propose(
            [
                {
                    "rule": "  ship approved work  ",
                    "quote": "I already approved this.",
                    "at": DATE,
                }
            ]
        )
        self.assert_success(result)
        self.assertEqual(
            result.stdout,
            b"build | ship approved work | prose-only | "
            b"_shared-memory/feedback_ship.md | "
            b"I already approved this. (2026-12-07)\n",
        )

    def test_nothing_to_propose_prints_nothing(self):
        """
        Scenario: Given no items and an index whose every rule has a row, then propose prints nothing and exits 0
        """
        self.index.write_bytes(
            b"# Shared memory\n"
            b"- [Ship approved work](feedback_ship.md) Ship approved changes.\n"
        )
        (self.shared / "feedback_ship.md").write_bytes(
            feedback("ship", "Ship approved changes.")
        )
        self.table.write_bytes(
            (
                HEADER
                + "| Ship approved work | original | "
                "_shared-memory/feedback_ship.md | existing-check | prose-only |\n"
            ).encode("utf-8")
        )
        result = self.propose()
        self.assertEqual(result.stdout, b"")
        if not self.command_is_absent(result):
            self.assert_success(result)

    def test_two_items_with_one_new_rule_are_two_promotes(self):
        """
        Scenario: Given two items with different quotes and the same new rule, then propose prints two `promote` lines, one per item, with the same slug
        """
        result = self.propose(
            [
                {
                    "rule": "Ship approved work",
                    "quote": "Push what I approved.",
                    "at": "2026-12-06",
                },
                {
                    "rule": "Ship approved work",
                    "quote": "I already approved this.",
                    "at": DATE,
                },
            ]
        )
        self.assert_success(result)
        self.assertEqual(
            result.stdout,
            b"promote | Ship approved work | ship_approved_work | "
            b"Push what I approved. (2026-12-06)\n"
            b"promote | Ship approved work | ship_approved_work | "
            b"I already approved this. (2026-12-07)\n",
        )

    def test_add_source_line_is_verbatim_with_tabs(self):
        """
        Scenario: Given a feedback file whose dated quoted line holds tabs and trailing spaces, then the `add` line's source field is that line with its tabs and spaces intact
        """
        self.index.write_bytes(
            b"- [Keep source text](feedback_source.md) Preserve quotations.\r\n"
        )
        source = ' \tDorian, 2026-12-07: "keep\tthese\rspaces"  \t '
        (self.shared / "feedback_source.md").write_bytes(
            (
                "---\r\n"
                "name: keep_source_text\r\n"
                "description: fallback must not win\r\n"
                "---\r\n"
                + source
                + "\r\n"
                'Dorian, 2026-12-08: "later quotation"\r\n'
            ).encode("utf-8")
        )
        result = self.propose()
        self.assert_success(result)
        self.assertEqual(
            result.stdout,
            (
                "add | Keep source text | "
                + source
                + " | _shared-memory/feedback_source.md\n"
            ).encode("utf-8"),
        )


class Apply(CandidateCase):
    def test_promote_writes_feedback_index_and_row(self):
        """
        Scenario: Given a `promote` proposal applied, then the shared folder holds a new feedback file, INDEX.md gained its line, and the table gained a `prose-only` row for it
        """
        before_index = self.index.read_bytes()
        before_table = self.table.read_bytes()
        result = self.apply(
            "promote | Ship approved work | ship_approved_work | "
            "Push everything I approved. (2026-12-07)\n"
        )
        target = self.shared / "feedback_ship_approved_work.md"
        self.assert_written_paths(result, [target, self.index, self.table])
        self.assertEqual(
            target.read_bytes(),
            feedback("ship_approved_work", "Push everything I approved."),
        )
        self.assertEqual(
            self.index.read_bytes(),
            before_index
            + b"- [Ship approved work](feedback_ship_approved_work.md) "
            b"Push everything I approved.\n",
        )
        self.assertEqual(
            self.table.read_bytes(),
            before_table
            + b'| Ship approved work | "Push everything I approved." (2026-12-07) | '
            b"_shared-memory/feedback_ship_approved_work.md |  | prose-only |\n",
        )
        self.assertEqual(
            set(self.snapshot()),
            {
                "shared/INDEX.md",
                "shared/feedback_ship_approved_work.md",
                "corrections.md",
                "proposals.txt",
            },
        )

    def test_build_sets_planned_and_keeps_check(self):
        """
        Scenario: Given a `build` proposal applied, then that row's status is `planned`, its source cell ends with the new sighting, and its check cell is unchanged
        """
        original = (
            HEADER
            + '| Ship approved work | "First" (2026-12-01) | '
            r"_shared-memory/feedback_ship.md | check \| retain | prose-only |"
            "\n"
            "| SHIP APPROVED WORK | duplicate | duplicate.md | second-check | parked |\n"
            "| Keep enforced | original | enforced.md | enforced-check | enforced |\n"
        )
        self.table.write_bytes(original.encode("utf-8"))
        index_before = self.index.read_bytes()
        result = self.apply(
            "build | ship approved work | ignored | ignored.md | "
            "I already approved this. (2026-12-07)\n"
            "build | Ship approved work | ignored | ignored.md | "
            "Ship it again. (2026-12-08)\n"
            "build | Keep enforced | ignored | ignored.md | "
            "Still required. (2026-12-07)\n"
        )
        self.assert_written_paths(result, [self.table])
        self.assertEqual(
            self.table.read_bytes(),
            (
                HEADER
                + '| Ship approved work | "First" (2026-12-01); '
                'again 2026-12-07: "I already approved this."; '
                'again 2026-12-08: "Ship it again." | '
                r"_shared-memory/feedback_ship.md | check \| retain | planned |"
                "\n"
                "| SHIP APPROVED WORK | duplicate | duplicate.md | second-check | parked |\n"
                '| Keep enforced | original; again 2026-12-07: "Still required." | '
                "enforced.md | enforced-check | enforced |\n"
            ).encode("utf-8"),
        )
        self.assertEqual(self.index.read_bytes(), index_before)

    def test_never_overwrites_a_feedback_file_or_writes_an_em_dash(self):
        """
        Scenario: A feedback file that already exists being overwritten by apply must never happen
        Scenario: An em dash character written into the table or a feedback file by apply must never happen
        """
        existing = self.shared / "feedback_existing.md"
        existing.write_bytes(b"Original feedback\r\nKeep these bytes.\r\n")
        blocked = (
            "promote | Fresh rule | fresh_rule | First proposal. (2026-12-07)\n"
            "promote | Existing rule | existing | Replace this. (2026-12-07)\n"
        )
        self.proposals.write_bytes(blocked.encode("utf-8"))
        before = self.snapshot()
        result = self.apply(blocked)
        self.assertEqual(result.stdout, b"")
        self.assertEqual(self.snapshot(), before)
        if not self.command_is_absent(result):
            self.assertEqual(result.returncode, 2)
            self.assertEqual(
                result.stderr,
                f"exists {existing}\n".encode("utf-8"),
            )

        proposals = (
            "promote | Keep \u2014 evidence | keep_evidence | "
            "Keep it \u2014 verbatim. (2026-12-07)\n"
        )
        result = self.apply(proposals)
        if not self.command_is_absent(result):
            target = self.shared / "feedback_keep_evidence.md"
            self.assert_written_paths(result, [target, self.index, self.table])
            self.assertEqual(
                target.read_bytes(),
                feedback("keep_evidence", "Keep it U+2014 verbatim."),
            )
            self.assertIn(b"Keep U+2014 evidence", self.table.read_bytes())
            self.assertIn(b"Keep it U+2014 verbatim.", self.table.read_bytes())

        self.assertEqual(
            existing.read_bytes(), b"Original feedback\r\nKeep these bytes.\r\n"
        )
        for path in [self.table, self.index, *self.shared.glob("feedback_*.md")]:
            with self.subTest(path=path.name):
                self.assertNotIn("\u2014".encode("utf-8"), path.read_bytes())

    def test_crlf_lines_stay_byte_for_byte(self):
        """
        Scenario: Given a table whose lines end in CRLF and a `build` proposal applied, then every untouched line keeps its CRLF bytes and only the edited row changes
        """
        prefix = (
            b"# Corrections  \r\n"
            b"\r\n"
            b"| rule | source | prose home | check | status |\r\n"
            b"| --- | --- | --- | --- | --- |\r\n"
            b"| Untouched | source\t | other.md | keep-check | parked |\r\n"
        )
        row = (
            b"| Ship approved work | original | ship.md | "
            b"check \\| retain | prose-only |\r\n"
        )
        suffix = b"\r\nFooter with trailing spaces.  \r\n"
        self.table.write_bytes(prefix + row + suffix)
        index_before = self.index.read_bytes()
        result = self.apply(
            "build | Ship approved work | prose-only | ship.md | "
            "Ship it. (2026-12-07)\n"
        )
        self.assert_written_paths(result, [self.table])
        self.assertEqual(
            self.table.read_bytes(),
            prefix
            + b'| Ship approved work | original; again 2026-12-07: "Ship it." | '
            b"ship.md | check \\| retain | planned |\r\n"
            + suffix,
        )
        self.assertEqual(self.index.read_bytes(), index_before)

    def test_unterminated_last_line_gets_lf_appends(self):
        r"""
        Scenario: Given a table whose last line has no terminator and whose earlier lines end in CRLF, then an appended row is preceded by `\n` and ends in `\n`, and the earlier lines keep their CRLF
        """
        original = (
            HEADER.replace("\n", "\r\n")
            + "| Existing | original | existing.md | check | enforced |"
        ).encode("utf-8")
        self.table.write_bytes(original)
        result = self.apply(
            "add | First appended | first source | first.md\n"
            "add | Second appended | second source | second.md\n"
        )
        self.assert_written_paths(result, [self.table])
        self.assertEqual(
            self.table.read_bytes(),
            original
            + b"\n"
            b"| First appended | first source | first.md |  | prose-only |\n"
            b"| Second appended | second source | second.md |  | prose-only |\n",
        )

    def test_em_dash_rule_round_trips_to_a_build(self):
        """
        Scenario: Given a table row whose rule holds the text `U+2014` and an item whose rule holds the em dash character in that place, then propose prints a `build` line and apply finds that row
        """
        self.table.write_bytes(
            (
                HEADER
                + "| Evidence U+2014 first | original | feedback_evidence.md | "
                "retain-check | prose-only |\n"
            ).encode("utf-8")
        )
        proposed = self.propose(
            [
                {
                    "rule": "Evidence \u2014 first",
                    "quote": "Use the evidence.",
                    "at": DATE,
                }
            ]
        )
        self.assert_success(proposed)
        self.assertEqual(
            proposed.stdout,
            b"build | Evidence U+2014 first | prose-only | "
            b"feedback_evidence.md | Use the evidence. (2026-12-07)\n",
        )
        result = self.apply(proposed.stdout)
        self.assert_written_paths(result, [self.table])
        self.assertEqual(
            self.table.read_bytes(),
            (
                HEADER
                + '| Evidence U+2014 first | original; again 2026-12-07: '
                '"Use the evidence." | feedback_evidence.md | retain-check | planned |\n'
            ).encode("utf-8"),
        )

    def test_quote_spaces_survive_the_round_trip(self):
        """
        Scenario: Given an item whose quote starts and ends with two spaces, then the `promote` line and the feedback file carry those spaces
        """
        quote = "  Keep my spaces.  "
        proposed = self.propose(
            [{"rule": "Keep quote spaces", "quote": quote, "at": DATE}]
        )
        self.assert_success(proposed)
        self.assertEqual(
            proposed.stdout,
            b"promote | Keep quote spaces | keep_quote_spaces | "
            b"  Keep my spaces.   (2026-12-07)\n",
        )
        result = self.apply(proposed.stdout)
        target = self.shared / "feedback_keep_quote_spaces.md"
        self.assert_written_paths(result, [target, self.index, self.table])
        self.assertEqual(target.read_bytes(), feedback("keep_quote_spaces", quote))
        self.assertEqual(
            self.index.read_bytes(),
            b"# Shared memory\n"
            b"- [Keep quote spaces](feedback_keep_quote_spaces.md) "
            b"  Keep my spaces.  \n",
        )
        self.assertEqual(
            self.table.read_bytes(),
            HEADER.encode("utf-8")
            + b'| Keep quote spaces | "  Keep my spaces.  " (2026-12-07) | '
            b"_shared-memory/feedback_keep_quote_spaces.md |  | prose-only |\n",
        )


if __name__ == "__main__":
    unittest.main()
