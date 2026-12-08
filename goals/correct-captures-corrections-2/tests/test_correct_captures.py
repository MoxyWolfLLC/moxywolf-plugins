# drafted-by: gpt/gpt-6-astra
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import unittest


HOOK = "plugins/gstack-execution/scripts/pstack_hooks.py"
TOOL = "plugins/gstack-execution/scripts/corrections.py"

HEADER = (
    "# Corrections\n\n"
    "| Rule | Source | Prose home | Check | Status |\n"
    "| --- | --- | --- | --- | --- |\n"
)
ROW = (
    '| Keep checks intact | "Keep the check cell." (2026-12-06) | '
    "_shared-memory/feedback_keep_checks_intact.md | "
    "python3 check.py | prose-only |\n"
)
INDEX = (
    "# Shared memory\n\n"
    "- [Keep checks intact](feedback_keep_checks_intact.md) "
    "Keep the check cell.\n"
)
FEEDBACK = (
    "---\n"
    "name: keep_checks_intact\n"
    "description: Keep the check cell.\n"
    "type: feedback\n"
    "scope: team-shared\n"
    "established: 2026-12-06\n"
    "---\n\n"
    'Dorian, 2026-12-06: "Keep the check cell."\n'
)


def _write(path, content):
    path.write_bytes(content.encode("utf-8") if isinstance(content, str) else content)
    return path


def _fixture(root, table_text=HEADER + ROW):
    shared = root / "shared"
    shared.mkdir()
    table = _write(root / "corrections.md", table_text)
    index = _write(shared / "INDEX.md", INDEX)
    _write(shared / "feedback_keep_checks_intact.md", FEEDBACK)
    return table, shared, index


def _snapshot(root):
    return {
        path.relative_to(root).as_posix(): path.read_bytes()
        for path in root.rglob("*")
        if path.is_file()
    }


def _run(root, script, *arguments, payload=None):
    env = os.environ.copy()
    env.update(
        GSTACK_HISTORY_DIR=str(root / "history"),
        CLAUDE_PLUGIN_DATA=str(root / "plugin-data"),
        GSTACK_PSTACK_HOOKS="on",
        PYTHONDONTWRITEBYTECODE="1",
    )
    return subprocess.run(
        [sys.executable, "-B", script, *(str(arg) for arg in arguments)],
        cwd=os.environ["GOAL_CANDIDATE"],
        env=env,
        input=json.dumps(payload) if payload is not None else "",
        capture_output=True,
        text=True,
        timeout=120,
    )


def _success(test, result):
    test.assertEqual(
        result.returncode,
        0,
        f"stdout={result.stdout!r}\nstderr={result.stderr!r}",
    )
    test.assertEqual(result.stderr, "")


def _missing_tool(result):
    # The baseline has no corrections.py. Only invariants allow that exact
    # launch failure; every outcome requires the command to run successfully.
    return (
        result.returncode == 2
        and result.stdout == ""
        and re.fullmatch(
            r"[^\r\n]*: can't open file '[^\r\n]*"
            + re.escape(TOOL)
            + r"': \[Errno 2\] No such file or directory\r?\n?",
            result.stderr,
        )
        is not None
    )


def _inbox(root):
    path = root / "history" / "corrections-inbox.jsonl"
    if not path.exists():
        return []
    return [
        json.loads(line)
        for line in path.read_bytes().decode("utf-8").splitlines()
    ]


def _check_record(test, record, prompt, session, root):
    test.assertEqual(set(record), {"at", "session", "cwd", "text"})
    test.assertEqual(record["text"], prompt[:500])
    test.assertEqual(record["session"], session)
    test.assertEqual(record["cwd"], str(root))
    test.assertRegex(
        record["at"],
        r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$",
    )


class Hook(unittest.TestCase):
    def test_dorians_corrections_are_logged(self):
        """
        Scenario: Given the prompt `What part of I approved everything and you need to push all of this into main and production for me to test? Did you miss?`, then the hook writes one inbox line holding it
        Scenario: Given the prompt `You've GOT to stop this bullshit of stopping and asking for me to approve PRs.`, then the hook writes one inbox line holding it
        """
        prompts = (
            "What part of I approved everything and you need to push all of "
            "this into main and production for me to test? Did you miss?",
            "You've GOT to stop this bullshit of stopping and asking for "
            "me to approve PRs.",
        )
        for prompt in prompts:
            with self.subTest(prompt=prompt), tempfile.TemporaryDirectory() as temp:
                root = Path(temp)
                result = _run(
                    root,
                    HOOK,
                    "prompt",
                    payload={
                        "prompt": prompt,
                        "session_id": "correction-session",
                        "cwd": str(root),
                    },
                )
                _success(self, result)
                self.assertEqual(result.stdout, "")
                records = _inbox(root)
                self.assertEqual(len(records), 1)
                _check_record(
                    self, records[0], prompt, "correction-session", root
                )

    def test_plain_prompts_are_not_logged(self):
        """
        Scenario: Given the prompts `how's it going?`, `what's going on?` and `We ready to close this?`, then the hook writes nothing
        """
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            for prompt in (
                "how's it going?",
                "what's going on?",
                "We ready to close this?",
            ):
                with self.subTest(prompt=prompt):
                    result = _run(
                        root,
                        HOOK,
                        "prompt",
                        payload={
                            "prompt": prompt,
                            "session_id": "plain-session",
                            "cwd": str(root),
                        },
                    )
                    _success(self, result)
                    self.assertEqual(result.stdout, "")
                    self.assertEqual(_inbox(root), [])
                    inbox = root / "history" / "corrections-inbox.jsonl"
                    if inbox.exists():
                        self.assertEqual(inbox.read_bytes(), b"")

    def test_correct_prefix_prints_nothing(self):
        """
        Scenario: Given the prompt `/correct resume the GO-030 goal`, then the hook writes one inbox line and prints nothing to stdout
        """
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            prompt = "/correct resume the GO-030 goal"
            payload = {
                "prompt": prompt,
                "session_id": "resume-session",
                "cwd": str(root),
            }
            for invocation in range(2):
                with self.subTest(invocation=invocation):
                    result = _run(root, HOOK, "prompt", payload=payload)
                    _success(self, result)
                    self.assertEqual(result.stdout, "")
                    records = _inbox(root)
                    self.assertEqual(len(records), 1)
                    _check_record(
                        self, records[0], prompt, "resume-session", root
                    )


class Propose(unittest.TestCase):
    def test_new_rule_is_promoted(self):
        """
        Scenario: Given an items file naming a rule that is in neither the index nor the table, then propose prints one `promote` line for it with its slug, quote and date
        """
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            table, shared, index = _fixture(root)
            items = _write(
                root / "items.json",
                json.dumps([
                    {
                        "rule": "Preserve approval decisions",
                        "quote": "Approval is already granted.",
                        "at": "2026-12-07",
                    }
                ]),
            )
            before = _snapshot(root)
            result = _run(
                root, TOOL, "propose",
                "--index", index, "--table", table, "--items", items,
            )
            _success(self, result)
            self.assertEqual(
                result.stdout,
                "promote | Preserve approval decisions | "
                "preserve_approval_decisions | "
                "Approval is already granted. (2026-12-07)\n",
            )
            self.assertEqual(_snapshot(root), before)

    def test_repeated_rule_is_a_build(self):
        """
        Scenario: Given an items file naming a rule that already has a table row, then propose prints one `build` line for it with the row's status and prose home
        """
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            table, shared, index = _fixture(root)
            items = _write(
                root / "items.json",
                json.dumps([
                    {
                        "rule": "KEEP CHECKS INTACT",
                        "quote": "Keep that check again.",
                        "at": "2026-12-07",
                    }
                ]),
            )
            before = _snapshot(root)
            result = _run(
                root, TOOL, "propose",
                "--index", index, "--table", table, "--items", items,
            )
            _success(self, result)
            self.assertEqual(
                result.stdout,
                "build | KEEP CHECKS INTACT | prose-only | "
                "_shared-memory/feedback_keep_checks_intact.md | "
                "Keep that check again. (2026-12-07)\n",
            )
            self.assertEqual(_snapshot(root), before)

    def test_nothing_to_propose_prints_nothing(self):
        """
        Scenario: Given no items and an index whose every rule has a row, then propose prints nothing and exits 0
        """
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            table, shared, index = _fixture(root)
            before = _snapshot(root)
            result = _run(
                root, TOOL, "propose", "--index", index, "--table", table
            )
            self.assertEqual(result.stdout, "")
            self.assertEqual(_snapshot(root), before)
            if not _missing_tool(result):
                _success(self, result)

    def test_two_items_with_one_new_rule_are_two_promotes(self):
        """
        Scenario: Given two items with different quotes and the same new rule, then propose prints two `promote` lines, one per item, with the same slug
        """
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            table, shared, index = _fixture(root)
            items = _write(
                root / "items.json",
                json.dumps([
                    {
                        "rule": "Preserve approval decisions",
                        "quote": "Approval is already granted.",
                        "at": "2026-12-06",
                    },
                    {
                        "rule": "Preserve approval decisions",
                        "quote": "You already have my approval.",
                        "at": "2026-12-07",
                    },
                ]),
            )
            before = _snapshot(root)
            result = _run(
                root, TOOL, "propose",
                "--index", index, "--table", table, "--items", items,
            )
            _success(self, result)
            self.assertEqual(
                result.stdout,
                "promote | Preserve approval decisions | "
                "preserve_approval_decisions | "
                "Approval is already granted. (2026-12-06)\n"
                "promote | Preserve approval decisions | "
                "preserve_approval_decisions | "
                "You already have my approval. (2026-12-07)\n",
            )
            self.assertEqual(_snapshot(root), before)


class Apply(unittest.TestCase):
    def test_promote_writes_feedback_index_and_row(self):
        """
        Scenario: Given a `promote` proposal applied, then the shared folder holds a new feedback file, INDEX.md gained its line, and the table gained a `prose-only` row for it
        """
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            table, shared, index = _fixture(root)
            proposals = _write(
                root / "proposals.txt",
                "promote | Preserve approval decisions | "
                "preserve_approval_decisions | "
                "Approval is already granted. (2026-12-07)\n",
            )
            before = _snapshot(root)
            result = _run(
                root, TOOL, "apply",
                "--table", table, "--shared", shared,
                "--proposals", proposals,
            )
            _success(self, result)
            feedback = shared / "feedback_preserve_approval_decisions.md"
            expected = dict(before)
            expected["shared/feedback_preserve_approval_decisions.md"] = (
                "---\n"
                "name: preserve_approval_decisions\n"
                "description: Approval is already granted.\n"
                "type: feedback\n"
                "scope: team-shared\n"
                "established: 2026-12-07\n"
                "---\n\n"
                "## The rule\n\n"
                'Dorian, 2026-12-07: "Approval is already granted."\n\n'
                "## Why\n\n"
                "Dorian corrected this once; a second time makes it "
                "a build (XE-051).\n\n"
                "## Enforcement\n\n"
                "None.\n"
            ).encode("utf-8")
            expected["shared/INDEX.md"] += (
                "- [Preserve approval decisions]"
                "(feedback_preserve_approval_decisions.md) "
                "Approval is already granted.\n"
            ).encode("utf-8")
            expected["corrections.md"] += (
                '| Preserve approval decisions | '
                '"Approval is already granted." (2026-12-07) | '
                "_shared-memory/feedback_preserve_approval_decisions.md | "
                " | prose-only |\n"
            ).encode("utf-8")
            self.assertEqual(_snapshot(root), expected)
            self.assertCountEqual(
                result.stdout.splitlines(),
                [str(feedback), str(index), str(table)],
            )

    def test_build_sets_planned_and_keeps_check(self):
        """
        Scenario: Given a `build` proposal applied, then that row's status is `planned`, its source cell ends with the new sighting, and its check cell is unchanged
        """
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            table, shared, index = _fixture(root)
            proposals = _write(
                root / "proposals.txt",
                "build | KEEP CHECKS INTACT | prose-only | "
                "_shared-memory/feedback_keep_checks_intact.md | "
                "Keep that check again. (2026-12-07)\n",
            )
            before = _snapshot(root)
            result = _run(
                root, TOOL, "apply",
                "--table", table, "--shared", shared,
                "--proposals", proposals,
            )
            _success(self, result)
            expected = dict(before)
            expected["corrections.md"] = (
                HEADER
                + '| Keep checks intact | "Keep the check cell." (2026-12-06)'
                '; again 2026-12-07: "Keep that check again." | '
                "_shared-memory/feedback_keep_checks_intact.md | "
                "python3 check.py | planned |\n"
            ).encode("utf-8")
            self.assertEqual(_snapshot(root), expected)
            self.assertEqual(result.stdout, str(table) + "\n")

    def test_never_overwrites_a_feedback_file_or_writes_an_em_dash(self):
        """
        Scenario: A feedback file that already exists being overwritten by apply must never happen
        Scenario: An em dash character written into the table or a feedback file by apply must never happen
        """
        with self.subTest(case="existing feedback"), tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            table, shared, index = _fixture(root)
            existing = _write(
                shared / "feedback_existing.md",
                b"Already reviewed.\r\nKeep this exact.\r\n",
            )
            proposals = _write(
                root / "proposals.txt",
                "promote | Another rule | another_rule | "
                "Do not write this before validating everything. (2026-12-07)\n"
                "promote | Existing rule | existing | "
                "Do not replace the existing file. (2026-12-07)\n",
            )
            before = _snapshot(root)
            result = _run(
                root, TOOL, "apply",
                "--table", table, "--shared", shared,
                "--proposals", proposals,
            )
            self.assertEqual(result.stdout, "")
            self.assertEqual(_snapshot(root), before)
            if not _missing_tool(result):
                self.assertEqual(result.returncode, 2, result.stderr)
                self.assertEqual(result.stderr.strip(), "exists " + str(existing))

        with self.subTest(case="em dash"), tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            table, shared, index = _fixture(root)
            proposals = _write(
                root / "proposals.txt",
                "promote | Keep context \u2014 exactly | keep_context | "
                "Keep A \\| B \u2014 verbatim. (2026-12-07)\n",
            )
            before = _snapshot(root)
            result = _run(
                root, TOOL, "apply",
                "--table", table, "--shared", shared,
                "--proposals", proposals,
            )
            if _missing_tool(result):
                self.assertEqual(_snapshot(root), before)
            else:
                _success(self, result)
                feedback = shared / "feedback_keep_context.md"
                self.assertTrue(feedback.is_file())
                for path in (table, index, feedback):
                    with self.subTest(path=path.name):
                        contents = path.read_bytes().decode("utf-8")
                        self.assertNotIn("\u2014", contents)
                        self.assertIn("U+2014", contents)
                self.assertIn(
                    'Keep A \\| B U+2014 verbatim.',
                    table.read_bytes().decode("utf-8"),
                )
                self.assertIn(
                    'Dorian, 2026-12-07: "Keep A | B U+2014 verbatim."',
                    feedback.read_bytes().decode("utf-8"),
                )
                self.assertCountEqual(
                    result.stdout.splitlines(),
                    [str(feedback), str(index), str(table)],
                )
                after = _snapshot(root)
                self.assertEqual(
                    set(after) - set(before),
                    {"shared/feedback_keep_context.md"},
                )
                for name, contents in before.items():
                    if name not in {"corrections.md", "shared/INDEX.md"}:
                        self.assertEqual(after[name], contents)

    def test_crlf_lines_stay_byte_for_byte(self):
        """
        Scenario: Given a table whose lines end in CRLF and a `build` proposal applied, then every untouched line keeps its CRLF bytes and only the edited row changes
        """
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            lines = [
                b"# Corrections  \r\n",
                b"\r\n",
                b"| Rule | Source | Prose home | Check | Status |\r\n",
                b"| --- | --- | --- | --- | --- |\r\n",
                b"|  Other rule  | untouched source | elsewhere.md | keep this | enforced |\r\n",
                ROW.replace("\n", "\r\n").encode("utf-8"),
                b"\r\n",
                b"Untouched footer with a tab:\tand trailing spaces  \r\n",
            ]
            table, shared, index = _fixture(root, b"".join(lines))
            proposals = _write(
                root / "proposals.txt",
                "build | Keep checks intact | prose-only | "
                "_shared-memory/feedback_keep_checks_intact.md | "
                "Keep that check again. (2026-12-07)\n",
            )
            before = _snapshot(root)
            result = _run(
                root, TOOL, "apply",
                "--table", table, "--shared", shared,
                "--proposals", proposals,
            )
            _success(self, result)
            expected_lines = list(lines)
            expected_lines[5] = (
                b'| Keep checks intact | "Keep the check cell." (2026-12-06)'
                b'; again 2026-12-07: "Keep that check again." | '
                b"_shared-memory/feedback_keep_checks_intact.md | "
                b"python3 check.py | planned |\r\n"
            )
            expected = dict(before)
            expected["corrections.md"] = b"".join(expected_lines)
            self.assertEqual(_snapshot(root), expected)
            self.assertEqual(result.stdout, str(table) + "\n")


if __name__ == "__main__":
    unittest.main()
