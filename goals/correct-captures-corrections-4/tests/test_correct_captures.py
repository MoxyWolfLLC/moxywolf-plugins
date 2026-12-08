# drafted-by: gpt/gpt-6-astra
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
    "| rule | source | prose home | check | status |\n"
    "| --- | --- | --- | --- | --- |\n"
)
EXISTING_ROW = (
    '| Verify before release | "Check first" (2026-12-06) | '
    "_shared-memory/feedback_verify_before_release.md | "
    "python3 checks/release.py | prose-only |\n"
)


def feedback_text(slug, quote):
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
    )


class Sandbox(unittest.TestCase):
    def setUp(self):
        self.candidate = os.environ["GOAL_CANDIDATE"]
        temporary = tempfile.TemporaryDirectory(prefix="correct-captures-")
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.shared = self.root / "shared"
        self.shared.mkdir()
        self.index = self.shared / "INDEX.md"
        self.index.write_bytes(b"# Shared feedback\n")
        self.table = self.root / "corrections.md"
        self.table.write_bytes(HEADER.encode("utf-8"))
        self.items = self.root / "items.json"
        self.proposals = self.root / "proposals.txt"
        self.history = self.root / "history"
        self.history.mkdir()
        self.home = self.root / "home"
        self.home.mkdir()
        self.scratch = self.root / "tmp"
        self.scratch.mkdir()
        self.env = os.environ.copy()
        self.env.update(
            {
                "HOME": str(self.home),
                "USERPROFILE": str(self.home),
                "GSTACK_HISTORY_DIR": str(self.history),
                "CLAUDE_PLUGIN_DATA": str(self.history),
                "TMPDIR": str(self.scratch),
                "TMP": str(self.scratch),
                "TEMP": str(self.scratch),
                "PYTHONDONTWRITEBYTECODE": "1",
                "PYTHONIOENCODING": "utf-8",
            }
        )

    def run_program(self, script, *arguments, stdin=None):
        result = subprocess.run(
            [sys.executable, script, *map(str, arguments)],
            cwd=self.candidate,
            env=self.env,
            input=None if stdin is None else stdin.encode("utf-8"),
            capture_output=True,
            timeout=120,
        )
        # Decode explicitly so CRLF and lone CR characters remain observable.
        result.stdout = result.stdout.decode("utf-8")
        result.stderr = result.stderr.decode("utf-8")
        return result

    def assert_success(self, result):
        self.assertEqual(
            result.returncode,
            0,
            f"stdout={result.stdout!r}\nstderr={result.stderr!r}",
        )
        self.assertEqual(result.stderr, "")

    def missing_corrections_cli(self, result):
        # The baseline has no corrections.py. Only inactivity invariants accept
        # Python's missing-entry-point failure; outcome tests require success.
        return (
            result.returncode == 2
            and result.stdout == ""
            and "can't open file" in result.stderr
            and CORRECTIONS in result.stderr
            and "[Errno 2] No such file or directory" in result.stderr
            and "Traceback" not in result.stderr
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
        return self.run_program(CORRECTIONS, *arguments)

    def apply(self, proposals):
        self.proposals.write_bytes(proposals.encode("utf-8"))
        return self.run_program(
            CORRECTIONS,
            "apply",
            "--table",
            self.table,
            "--shared",
            self.shared,
            "--proposals",
            self.proposals,
        )

    def snapshot(self):
        return {
            str(path.relative_to(self.root)): path.read_bytes()
            for path in self.root.rglob("*")
            if path.is_file()
        }

    def prompt(self, text, session="session-one"):
        return self.run_program(
            HOOK,
            "prompt",
            stdin=json.dumps(
                {
                    "prompt": text,
                    "session_id": session,
                    "cwd": str(self.root),
                }
            ),
        )

    def inbox(self):
        path = self.history / "corrections-inbox.jsonl"
        if not path.exists():
            return []
        lines = path.read_bytes().decode("utf-8").split("\n")
        return [json.loads(line) for line in lines if line]

    def assert_inbox_record(self, record, prompt, session):
        self.assertEqual(set(record), {"at", "session", "cwd", "text"})
        self.assertRegex(
            record["at"],
            r"\A\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z\Z",
        )
        self.assertEqual(record["session"], session)
        self.assertEqual(record["cwd"], str(self.root))
        self.assertEqual(record["text"], prompt[:500])

    def assert_quote_round_trip(self, rule, slug, original, expected):
        result = self.propose(
            [{"rule": rule, "quote": original, "at": DATE}]
        )
        self.assert_success(result)
        self.assertEqual(
            result.stdout,
            f"promote | {rule} | {slug} | {expected} ({DATE})\n",
        )
        applied = self.apply(result.stdout)
        self.assert_success(applied)
        feedback = self.shared / f"feedback_{slug}.md"
        self.assertEqual(
            feedback.read_bytes(),
            feedback_text(slug, expected).encode("utf-8"),
        )
        self.assertEqual(
            self.index.read_bytes(),
            (
                "# Shared feedback\n"
                f"- [{rule}](feedback_{slug}.md) {expected}\n"
            ).encode("utf-8"),
        )
        self.assertEqual(
            self.table.read_bytes(),
            (
                HEADER
                + f'| {rule} | "{expected}" ({DATE}) | '
                f"_shared-memory/feedback_{slug}.md |  | prose-only |\n"
            ).encode("utf-8"),
        )


class Hook(Sandbox):
    def test_dorians_corrections_are_logged(self):
        """
        Scenario: Given the prompt `What part of I approved everything and you need to push all of this into main and production for me to test? Did you miss?`, then the hook writes one inbox line holding it
        Scenario: Given the prompt `You've GOT to stop this bullshit of stopping and asking for me to approve PRs.`, then the hook writes one inbox line holding it
        """
        prompts = [
            "What part of I approved everything and you need to push all of "
            "this into main and production for me to test? Did you miss?",
            "You've GOT to stop this bullshit of stopping and asking for "
            "me to approve PRs.",
        ]
        for position, prompt in enumerate(prompts, start=1):
            with self.subTest(prompt=prompt):
                result = self.prompt(prompt)
                self.assert_success(result)
                self.assertEqual(result.stdout, "")
                records = self.inbox()
                self.assertEqual(len(records), position)
                self.assert_inbox_record(records[-1], prompt, "session-one")

        result = self.prompt(prompts[0])
        self.assert_success(result)
        self.assertEqual(result.stdout, "")
        self.assertEqual(len(self.inbox()), 2)

        result = self.prompt(prompts[0], session="session-two")
        self.assert_success(result)
        self.assertEqual(result.stdout, "")
        records = self.inbox()
        self.assertEqual(len(records), 3)
        self.assert_inbox_record(records[-1], prompts[0], "session-two")

    def test_plain_prompts_are_not_logged(self):
        """
        Scenario: Given the prompts `how's it going?`, `what's going on?` and `We ready to close this?`, then the hook writes nothing
        """
        for prompt in [
            "how's it going?",
            "what's going on?",
            "We ready to close this?",
        ]:
            with self.subTest(prompt=prompt):
                result = self.prompt(prompt)
                self.assert_success(result)
                self.assertEqual(result.stdout, "")
                path = self.history / "corrections-inbox.jsonl"
                self.assertEqual(path.read_bytes() if path.exists() else b"", b"")

    def test_correct_prefix_prints_nothing(self):
        """
        Scenario: Given the prompt `/correct resume the GO-030 goal`, then the hook writes one inbox line and prints nothing to stdout
        """
        prompt = "/correct resume the GO-030 goal"
        result = self.prompt(prompt)
        self.assert_success(result)
        self.assertEqual(result.stdout, "")
        records = self.inbox()
        self.assertEqual(len(records), 1)
        self.assert_inbox_record(records[0], prompt, "session-one")

        repeated = self.prompt(prompt)
        self.assert_success(repeated)
        self.assertEqual(repeated.stdout, "")
        self.assertEqual(self.inbox(), records)


class Propose(Sandbox):
    def test_new_rule_is_promoted(self):
        """
        Scenario: Given an items file naming a rule that is in neither the index nor the table, then propose prints one `promote` line for it with its slug, quote and date
        """
        result = self.propose(
            [
                {
                    "rule": "  Verify before release  ",
                    "quote": "Run the check before shipping.",
                    "at": DATE,
                }
            ]
        )
        self.assert_success(result)
        self.assertEqual(
            result.stdout,
            "promote | Verify before release | verify_before_release | "
            "Run the check before shipping. (2026-12-07)\n",
        )
        self.assertEqual(self.table.read_bytes(), HEADER.encode("utf-8"))
        self.assertEqual(self.index.read_bytes(), b"# Shared feedback\n")
        self.assertEqual(
            sorted(path.name for path in self.shared.iterdir()),
            ["INDEX.md"],
        )

    def test_repeated_rule_is_a_build(self):
        """
        Scenario: Given an items file naming a rule that already has a table row, then propose prints one `build` line for it with the row's status and prose home
        """
        self.table.write_bytes((HEADER + EXISTING_ROW).encode("utf-8"))
        result = self.propose(
            [
                {
                    "rule": "verify BEFORE release",
                    "quote": "I already told you to check first.",
                    "at": DATE,
                }
            ]
        )
        self.assert_success(result)
        self.assertEqual(
            result.stdout,
            "build | verify BEFORE release | prose-only | "
            "_shared-memory/feedback_verify_before_release.md | "
            "I already told you to check first. (2026-12-07)\n",
        )
        self.assertEqual(
            self.table.read_bytes(), (HEADER + EXISTING_ROW).encode("utf-8")
        )

    def test_nothing_to_propose_prints_nothing(self):
        """
        Scenario: Given no items and an index whose every rule has a row, then propose prints nothing and exits 0
        """
        self.index.write_bytes(
            b"# Shared feedback\n"
            b"- [Verify before release](feedback_verify_before_release.md) "
            b"Check first.\n"
        )
        (self.shared / "feedback_verify_before_release.md").write_bytes(
            feedback_text("verify_before_release", "Check first.").encode("utf-8")
        )
        self.table.write_bytes((HEADER + EXISTING_ROW).encode("utf-8"))
        before = self.snapshot()
        result = self.propose()
        self.assertEqual(result.stdout, "")
        self.assertEqual(self.snapshot(), before)
        if not self.missing_corrections_cli(result):
            self.assert_success(result)

    def test_two_items_with_one_new_rule_are_two_promotes(self):
        """
        Scenario: Given two items with different quotes and the same new rule, then propose prints two `promote` lines, one per item, with the same slug
        """
        result = self.propose(
            [
                {
                    "rule": "Verify before release",
                    "quote": "Check the release.",
                    "at": "2026-12-06",
                },
                {
                    "rule": "Verify before release",
                    "quote": "Check it again before shipping.",
                    "at": DATE,
                },
            ]
        )
        self.assert_success(result)
        self.assertEqual(
            result.stdout,
            "promote | Verify before release | verify_before_release | "
            "Check the release. (2026-12-06)\n"
            "promote | Verify before release | verify_before_release | "
            "Check it again before shipping. (2026-12-07)\n",
        )

    def test_add_source_line_is_verbatim_with_tabs(self):
        """
        Scenario: Given a feedback file whose dated quoted line holds tabs and trailing spaces, then the `add` line's source field is that line with its tabs and spaces intact
        """
        self.index.write_bytes(
            b"- [Keep source whitespace](feedback_keep_source_whitespace.md) "
            b"Preserve the original quote.\r\n"
        )
        source = ' \tDorian, 2026-12-07: "keep\ttabs\t\tand spaces"  '
        (self.shared / "feedback_keep_source_whitespace.md").write_bytes(
            (
                "---\r\n"
                "name: keep_source_whitespace\r\n"
                "description: This fallback must not be selected.\r\n"
                "---\r\n"
                "\r\n"
                + source
                + "\r\n"
                'Dorian, 2026-12-08: "This later line must not be selected."\r\n'
            ).encode("utf-8")
        )
        before = self.snapshot()
        result = self.propose()
        self.assert_success(result)
        self.assertEqual(
            result.stdout,
            f"add | Keep source whitespace | {source} | "
            "_shared-memory/feedback_keep_source_whitespace.md\n",
        )
        self.assertEqual(self.snapshot(), before)


class Apply(Sandbox):
    def test_promote_writes_feedback_index_and_row(self):
        """
        Scenario: Given a `promote` proposal applied, then the shared folder holds a new feedback file, INDEX.md gained its line, and the table gained a `prose-only` row for it
        """
        result = self.apply(
            "promote | Verify before release | verify_before_release | "
            "Run the check before shipping. (2026-12-07)\n"
        )
        self.assert_success(result)
        feedback = self.shared / "feedback_verify_before_release.md"
        self.assertEqual(
            result.stdout,
            f"{feedback}\n{self.index}\n{self.table}\n",
        )
        self.assertEqual(
            feedback.read_bytes(),
            feedback_text(
                "verify_before_release", "Run the check before shipping."
            ).encode("utf-8"),
        )
        self.assertEqual(
            self.index.read_bytes(),
            b"# Shared feedback\n"
            b"- [Verify before release](feedback_verify_before_release.md) "
            b"Run the check before shipping.\n",
        )
        self.assertEqual(
            self.table.read_bytes(),
            (
                HEADER
                + '| Verify before release | "Run the check before shipping." '
                "(2026-12-07) | _shared-memory/feedback_verify_before_release.md "
                "|  | prose-only |\n"
            ).encode("utf-8"),
        )
        self.assertEqual(
            set(self.snapshot()),
            {
                "shared/INDEX.md",
                "shared/feedback_verify_before_release.md",
                "corrections.md",
                "proposals.txt",
            },
        )

    def test_build_sets_planned_and_keeps_check(self):
        """
        Scenario: Given a `build` proposal applied, then that row's status is `planned`, its source cell ends with the new sighting, and its check cell is unchanged
        """
        self.table.write_bytes((HEADER + EXISTING_ROW).encode("utf-8"))
        index_before = self.index.read_bytes()
        result = self.apply(
            "build | VERIFY BEFORE RELEASE | enforced | ignored/home.md | "
            "I already told you to check first. (2026-12-07)\n"
        )
        self.assert_success(result)
        self.assertEqual(result.stdout, f"{self.table}\n")
        self.assertEqual(
            self.table.read_bytes(),
            (
                HEADER
                + '| Verify before release | "Check first" (2026-12-06); '
                'again 2026-12-07: "I already told you to check first." | '
                "_shared-memory/feedback_verify_before_release.md | "
                "python3 checks/release.py | planned |\n"
            ).encode("utf-8"),
        )
        self.assertEqual(self.index.read_bytes(), index_before)
        self.assertEqual(
            sorted(path.name for path in self.shared.iterdir()),
            ["INDEX.md"],
        )

    def test_never_overwrites_a_feedback_file_or_writes_an_em_dash(self):
        """
        Scenario: A feedback file that already exists being overwritten by apply must never happen
        Scenario: An em dash character written into the table or a feedback file by apply must never happen
        """
        existing = self.shared / "feedback_existing.md"
        existing.write_bytes(b"Preserve this file.\r\nIncluding its bytes.\r\n")
        proposals = (
            "promote | Fresh rule | fresh_rule | First proposal. (2026-12-07)\n"
            "promote | Existing rule | existing | Replacement. (2026-12-07)\n"
        )
        self.proposals.write_bytes(proposals.encode("utf-8"))
        before = self.snapshot()
        refused = self.apply(proposals)
        self.assertEqual(refused.returncode, 2)
        self.assertEqual(refused.stdout, "")
        self.assertEqual(self.snapshot(), before)
        if not self.missing_corrections_cli(refused):
            self.assertEqual(refused.stderr, f"exists {existing}\n")

        result = self.apply(
            "promote | Check \u2014 then ship | check_then_ship | "
            "Check \u2014 keep a \\| b. (2026-12-07)\n"
        )
        for path in [self.table, *self.shared.glob("feedback_*.md")]:
            self.assertNotIn(b"\xe2\x80\x94", path.read_bytes())
        self.assertEqual(existing.read_bytes(), before["shared/feedback_existing.md"])
        if self.missing_corrections_cli(result):
            return

        self.assert_success(result)
        feedback = self.shared / "feedback_check_then_ship.md"
        self.assertEqual(
            feedback.read_bytes(),
            feedback_text(
                "check_then_ship", "Check U+2014 keep a | b."
            ).encode("utf-8"),
        )
        self.assertEqual(
            self.table.read_bytes(),
            (
                HEADER
                + '| Check U+2014 then ship | "Check U+2014 keep a \\| b." '
                "(2026-12-07) | _shared-memory/feedback_check_then_ship.md "
                "|  | prose-only |\n"
            ).encode("utf-8"),
        )
        self.assertEqual(
            self.index.read_bytes(),
            b"# Shared feedback\n"
            b"- [Check U+2014 then ship](feedback_check_then_ship.md) "
            b"Check U+2014 keep a | b.\n",
        )

    def test_crlf_lines_stay_byte_for_byte(self):
        """
        Scenario: Given a table whose lines end in CRLF and a `build` proposal applied, then every untouched line keeps its CRLF bytes and only the edited row changes
        """
        edited_before = EXISTING_ROW.replace("\n", "\r\n").encode("utf-8")
        duplicate = (
            b'| VERIFY BEFORE RELEASE | "Keep this duplicate" | '
            b"other/home.md | other-check | enforced |\r\n"
        )
        before = (
            b"# Corrections\r\n"
            b"\r\n"
            + HEADER.replace("\n", "\r\n").encode("utf-8")
            + edited_before
            + duplicate
            + b"\r\nTrailing text with spaces.  \r\n"
        )
        self.table.write_bytes(before)
        result = self.apply(
            "build | Verify before release | prose-only | ignored.md | "
            "Check again. (2026-12-07)\n"
        )
        self.assert_success(result)
        edited_after = (
            b'| Verify before release | "Check first" (2026-12-06); '
            b'again 2026-12-07: "Check again." | '
            b"_shared-memory/feedback_verify_before_release.md | "
            b"python3 checks/release.py | planned |\r\n"
        )
        self.assertEqual(
            self.table.read_bytes(),
            before.replace(edited_before, edited_after, 1),
        )
        self.assertEqual(result.stdout, f"{self.table}\n")

    def test_unterminated_last_line_gets_lf_appends(self):
        r"""
        Scenario: Given a table whose last line has no terminator and whose earlier lines end in CRLF, then an appended row is preceded by `\n` and ends in `\n`, and the earlier lines keep their CRLF
        """
        before = (
            HEADER.replace("\n", "\r\n").encode("utf-8")
            + EXISTING_ROW.rstrip("\n").encode("utf-8")
        )
        self.table.write_bytes(before)
        result = self.apply(
            'add | Keep bytes | "Keep the bytes" (2026-12-07) | '
            "_shared-memory/feedback_keep_bytes.md\n"
        )
        self.assert_success(result)
        self.assertEqual(
            self.table.read_bytes(),
            before
            + b"\n"
            + b'| Keep bytes | "Keep the bytes" (2026-12-07) | '
            b"_shared-memory/feedback_keep_bytes.md |  | prose-only |\n",
        )
        self.assertEqual(result.stdout, f"{self.table}\n")

    def test_em_dash_rule_round_trips_to_a_build(self):
        """
        Scenario: Given a table row whose rule holds the text `U+2014` and an item whose rule holds the em dash character in that place, then propose prints a `build` line and apply finds that row
        """
        self.table.write_bytes(
            (
                HEADER
                + '| Verify U+2014 before release | "First sighting" '
                "(2026-12-06) | _shared-memory/feedback_verify.md | "
                "python3 checks/verify.py | prose-only |\n"
            ).encode("utf-8")
        )
        proposed = self.propose(
            [
                {
                    "rule": "Verify \u2014 before release",
                    "quote": "Check \u2014 before shipping.",
                    "at": DATE,
                }
            ]
        )
        self.assert_success(proposed)
        self.assertEqual(
            proposed.stdout,
            "build | Verify U+2014 before release | prose-only | "
            "_shared-memory/feedback_verify.md | "
            "Check U+2014 before shipping. (2026-12-07)\n",
        )
        applied = self.apply(proposed.stdout)
        self.assert_success(applied)
        self.assertEqual(applied.stdout, f"{self.table}\n")
        self.assertEqual(
            self.table.read_bytes(),
            (
                HEADER
                + '| Verify U+2014 before release | "First sighting" '
                '(2026-12-06); again 2026-12-07: "Check U+2014 before shipping." '
                "| _shared-memory/feedback_verify.md | "
                "python3 checks/verify.py | planned |\n"
            ).encode("utf-8"),
        )

    def test_quote_spaces_survive_the_round_trip(self):
        """
        Scenario: Given an item whose quote starts and ends with two spaces, then the `promote` line and the feedback file carry those spaces
        """
        self.assert_quote_round_trip(
            "Keep quote spaces",
            "keep_quote_spaces",
            "  Keep these spaces.  ",
            "  Keep these spaces.  ",
        )

    def test_each_control_character_becomes_one_space(self):
        """
        Scenario: Given an item whose quote holds two tab characters side by side, then the `promote` line and the feedback file hold two spaces in their place, one per character
        """
        controls = "".join(chr(number) for number in range(32)) + "\x7f"
        self.assert_quote_round_trip(
            "Keep control positions",
            "keep_control_positions",
            "before\t\tbetween" + controls + "after",
            "before  between" + " " * 33 + "after",
        )


if __name__ == "__main__":
    unittest.main()
