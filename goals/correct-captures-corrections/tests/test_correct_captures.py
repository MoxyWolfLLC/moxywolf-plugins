# drafted-by: gpt/gpt-6-astra
"""Black-box goal tests for XE-060.

Fixtures live outside GOAL_CANDIDATE. Invariants accept only the interpreter's
missing-entry-point error on the baseline where corrections.py does not exist;
outcome tests always require the implemented command to succeed.
"""

import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import unittest


HOOK = "plugins/gstack-execution/scripts/pstack_hooks.py"
CORRECTIONS = "plugins/gstack-execution/scripts/corrections.py"

HEADER = (
    "# Corrections\n\n"
    "| rule | source | prose home | check | status |\n"
    "| --- | --- | --- | --- | --- |\n"
)

FIRST_PROMPT = (
    "What part of I approved everything and you need to push all of this "
    "into main and production for me to test? Did you miss?"
)
SECOND_PROMPT = (
    "You've GOT to stop this bullshit of stopping and asking for me "
    "to approve PRs."
)


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


def snapshot(root):
    return {
        path.relative_to(root).as_posix(): path.read_bytes()
        for path in root.rglob("*")
        if path.is_file()
    }


def run(root, script, *arguments, payload=None):
    env = os.environ.copy()
    env.pop("GSTACK_PSTACK_HOOKS", None)
    env.update({
        "HOME": str(root),
        "GSTACK_HISTORY_DIR": str(root / "history"),
        "CLAUDE_PLUGIN_DATA": str(root / "plugin-data"),
        "PYTHONDONTWRITEBYTECODE": "1",
        "PYTHONIOENCODING": "utf-8",
    })
    return subprocess.run(
        [sys.executable, script, *(str(argument) for argument in arguments)],
        cwd=os.environ["GOAL_CANDIDATE"],
        env=env,
        input=json.dumps(payload) if payload is not None else None,
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=120,
    )


def missing_cli(result):
    """Recognize only Python's failure to open the absent CLI entry point."""
    script = os.path.abspath(
        os.path.join(os.environ["GOAL_CANDIDATE"], CORRECTIONS)
    )
    return (
        result.returncode == 2
        and result.stdout == ""
        and re.fullmatch(
            r"[^\n]+: can't open file "
            + re.escape(repr(script))
            + r": \[Errno 2\] No such file or directory\n?",
            result.stderr,
        ) is not None
    )


def assert_success(case, result):
    case.assertEqual(
        result.returncode, 0,
        f"stdout={result.stdout!r}\nstderr={result.stderr!r}",
    )
    case.assertEqual(result.stderr, "")


def fixtures(root, rows="", index="# Shared feedback\n"):
    shared = root / "_shared-memory"
    shared.mkdir()
    index_path = write(shared / "INDEX.md", index)
    table = write(root / "corrections.md", HEADER + rows)
    return shared, index_path, table


class Hook(unittest.TestCase):
    def test_dorians_corrections_are_logged(self):
        """Scenario: Given the prompt `What part of I approved everything and you need to push all of this into main and production for me to test? Did you miss?`, then the hook writes one inbox line holding it
        Scenario: Given the prompt `You've GOT to stop this bullshit of stopping and asking for me to approve PRs.`, then the hook writes one inbox line holding it
        """
        prompts = (
            FIRST_PROMPT,
            SECOND_PROMPT,
            "[correction] use tabs",
            "Please use tabs. [CoRrEcTiOn]",
            "\t\n/correct the table",
            "/correct",
            "Why would you ask for the same approval?",
            "What part of the approved scope\ndon’t you get?",
            "I have already approved the release.",
            "Again? \n",
            "[correction] " + "Keep the approved scope. " * 30,
        )
        for prompt in prompts:
            with self.subTest(prompt=prompt):
                with tempfile.TemporaryDirectory(dir="/tmp") as temporary:
                    root = Path(temporary)
                    inbox = root / "history" / "corrections-inbox.jsonl"
                    payload = {
                        "prompt": prompt,
                        "session_id": "session-one",
                        "cwd": str(root),
                    }

                    result = run(root, HOOK, "prompt", payload=payload)
                    assert_success(self, result)
                    self.assertEqual(result.stdout, "")
                    self.assertTrue(inbox.is_file(), "Correction was not logged")

                    lines = inbox.read_text(encoding="utf-8").splitlines()
                    self.assertEqual(len(lines), 1)
                    row = json.loads(lines[0])
                    self.assertEqual(set(row), {"at", "session", "cwd", "text"})
                    self.assertEqual(row["session"], "session-one")
                    self.assertEqual(row["cwd"], str(root))
                    self.assertEqual(row["text"], prompt[:500])
                    self.assertRegex(
                        row["at"],
                        r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$",
                    )

                    before = inbox.read_bytes()
                    result = run(root, HOOK, "prompt", payload=payload)
                    assert_success(self, result)
                    self.assertEqual(result.stdout, "")
                    self.assertEqual(inbox.read_bytes(), before)

                    payload["session_id"] = "session-two"
                    result = run(root, HOOK, "prompt", payload=payload)
                    assert_success(self, result)
                    self.assertEqual(result.stdout, "")
                    rows = [
                        json.loads(line)
                        for line in inbox.read_text(encoding="utf-8").splitlines()
                    ]
                    self.assertEqual(len(rows), 2)
                    self.assertEqual(rows[0], row)
                    self.assertEqual(rows[1]["session"], "session-two")
                    self.assertEqual(rows[1]["text"], prompt[:500])
                    self.assertEqual(rows[1]["cwd"], str(root))

    def test_plain_prompts_are_not_logged(self):
        """Scenario: Given the prompts `how's it going?`, `what's going on?` and `We ready to close this?`, then the hook writes nothing"""
        with tempfile.TemporaryDirectory(dir="/tmp") as temporary:
            root = Path(temporary)
            for prompt in (
                "how's it going?",
                "what's going on?",
                "We ready to close this?",
                "/corrections are due",
            ):
                with self.subTest(prompt=prompt):
                    before = snapshot(root)
                    result = run(
                        root, HOOK, "prompt",
                        payload={
                            "prompt": prompt,
                            "session_id": "plain-session",
                            "cwd": str(root),
                        },
                    )
                    assert_success(self, result)
                    self.assertEqual(result.stdout, "")
                    self.assertEqual(snapshot(root), before)


class Propose(unittest.TestCase):
    def test_new_rule_is_promoted(self):
        """Scenario: Given an items file naming a rule that is in neither the index nor the table, then propose prints one `promote` line for it with its slug, quote and date"""
        with tempfile.TemporaryDirectory(dir="/tmp") as temporary:
            root = Path(temporary)
            shared, index, table = fixtures(
                root,
                rows=(
                    '| Verify approved release | "Earlier" (2026-12-01) | '
                    "_shared-memory/feedback_existing.md |  | prose-only |\n"
                ),
                index=(
                    "# Shared feedback\n"
                    "- [Verify approved release](feedback_existing.md) Earlier\n"
                ),
            )
            write(
                shared / "feedback_existing.md",
                "---\nname: existing_rule\ndescription: Earlier\n---\n",
            )
            items = write(
                root / "items.json",
                json.dumps([{
                    "rule": "Verify approved releases",
                    "quote": "Use the approved scope | finish the release.",
                    "at": "2026-12-06",
                }]),
            )
            before = snapshot(root)
            result = run(
                root, CORRECTIONS, "propose",
                "--index", index, "--table", table, "--items", items,
            )
            assert_success(self, result)
            self.assertEqual(
                result.stdout,
                "promote | Verify approved releases | verify_approved_releases | "
                "Use the approved scope \\| finish the release. (2026-12-06)\n",
            )
            self.assertEqual(snapshot(root), before)

    def test_repeated_rule_is_a_build(self):
        """Scenario: Given an items file naming a rule that already has a table row, then propose prints one `build` line for it with the row's status and prose home"""
        for status in ("prose-only", "planned", "enforced"):
            with self.subTest(status=status):
                with tempfile.TemporaryDirectory(dir="/tmp") as temporary:
                    root = Path(temporary)
                    _, index, table = fixtures(
                        root,
                        rows=(
                            '| Ship approved work | "First" (2026-12-01) | '
                            "_shared-memory/feedback_ship.md | "
                            f"tests/release.py | {status} |\n"
                        ),
                        index=(
                            "# Shared feedback\n"
                            "- [Ship approved work](feedback_ship.md) First\n"
                        ),
                    )
                    items = write(
                        root / "items.json",
                        json.dumps([{
                            "rule": "  SHIP APPROVED WORK  ",
                            "quote": "I approved it | finish it.",
                            "at": "2026-12-06",
                        }]),
                    )
                    before = snapshot(root)
                    result = run(
                        root, CORRECTIONS, "propose",
                        "--index", index, "--table", table, "--items", items,
                    )
                    assert_success(self, result)
                    lines = result.stdout.splitlines()
                    self.assertEqual(len(lines), 1)
                    fields = [
                        field.strip()
                        for field in re.split(r"(?<!\\)\|", lines[0])
                    ]
                    self.assertEqual(fields, [
                        "build",
                        "SHIP APPROVED WORK",
                        status,
                        "_shared-memory/feedback_ship.md",
                        r"I approved it \| finish it. (2026-12-06)",
                    ])
                    self.assertEqual(snapshot(root), before)

    def test_nothing_to_propose_prints_nothing(self):
        """Scenario: Given no items and an index whose every rule has a row, then propose prints nothing and exits 0"""
        with tempfile.TemporaryDirectory(dir="/tmp") as temporary:
            root = Path(temporary)
            shared, index, table = fixtures(
                root,
                rows=(
                    '| Ship approved work | "First" (2026-12-01) | '
                    "_shared-memory/feedback_ship.md |  | prose-only |\n"
                ),
                index=(
                    "# Shared feedback\n"
                    "- [Ship approved work](feedback_ship.md) First\n"
                ),
            )
            write(
                shared / "feedback_ship.md",
                "---\nname: ship_approved_work\ndescription: First\n---\n",
            )
            before = snapshot(root)
            result = run(
                root, CORRECTIONS, "propose",
                "--index", index, "--table", table,
            )
            self.assertEqual(result.stdout, "")
            self.assertEqual(snapshot(root), before)
            if not missing_cli(result):
                assert_success(self, result)


class Apply(unittest.TestCase):
    def test_promote_writes_feedback_index_and_row(self):
        """Scenario: Given a `promote` proposal applied, then the shared folder holds a new feedback file, INDEX.md gained its line, and the table gained a `prose-only` row for it"""
        with tempfile.TemporaryDirectory(dir="/tmp") as temporary:
            root = Path(temporary)
            shared, index, table = fixtures(root, index="# Shared feedback")
            write(table, HEADER.rstrip("\n"))
            proposals = write(
                root / "proposals.txt",
                "promote | Ship approved work | ship_approved_work | "
                "Use the approved scope \\| finish it. (2026-12-06)\n",
            )
            before = snapshot(root)
            result = run(
                root, CORRECTIONS, "apply",
                "--table", table, "--shared", shared, "--proposals", proposals,
            )
            assert_success(self, result)

            feedback = shared / "feedback_ship_approved_work.md"
            expected_feedback = (
                "---\n"
                "name: ship_approved_work\n"
                "description: Use the approved scope | finish it.\n"
                "type: feedback\n"
                "scope: team-shared\n"
                "established: 2026-12-06\n"
                "---\n\n"
                "## The rule\n\n"
                'Dorian, 2026-12-06: "Use the approved scope | finish it."\n\n'
                "## Why\n\n"
                "Dorian corrected this once; a second time makes it a build "
                "(XE-051).\n\n"
                "## Enforcement\n\n"
                "None.\n"
            )
            expected_index = (
                "# Shared feedback\n"
                "- [Ship approved work](feedback_ship_approved_work.md) "
                "Use the approved scope | finish it.\n"
            )
            expected_table = (
                HEADER
                + '| Ship approved work | "Use the approved scope \\| finish it." '
                "(2026-12-06) | _shared-memory/feedback_ship_approved_work.md | "
                " | prose-only |\n"
            )
            expected = dict(before)
            expected["_shared-memory/feedback_ship_approved_work.md"] = (
                expected_feedback.encode("utf-8")
            )
            expected["_shared-memory/INDEX.md"] = expected_index.encode("utf-8")
            expected["corrections.md"] = expected_table.encode("utf-8")
            self.assertEqual(snapshot(root), expected)
            self.assertEqual(
                result.stdout,
                f"{feedback}\n{index}\n{table}\n",
            )

    def test_build_sets_planned_and_keeps_check(self):
        """Scenario: Given a `build` proposal applied, then that row's status is `planned`, its source cell ends with the new sighting, and its check cell is unchanged"""
        for status, expected_status in (
            ("prose-only", "planned"),
            ("planned", "planned"),
            ("enforced", "enforced"),
        ):
            with self.subTest(status=status):
                with tempfile.TemporaryDirectory(dir="/tmp") as temporary:
                    root = Path(temporary)
                    original_row = (
                        '| Ship approved work | "First \\| sighting" (2026-12-01) | '
                        "_shared-memory/feedback_ship.md | "
                        f"python check.py --mode a\\|b | {status} |\n"
                    )
                    untouched = (
                        '| Other rule | "Keep" (2026-12-01) | other.md | '
                        "existing-check | enforced |\n"
                        "\nKeep this prose byte for byte.\n"
                    )
                    shared, index, table = fixtures(
                        root, rows=original_row + untouched,
                    )
                    index.unlink()
                    proposals = write(
                        root / "proposals.txt",
                        "build | SHIP APPROVED WORK | stale-status | wrong.md | "
                        "I approved it \\| finish it. (2026-12-06)\n",
                    )
                    before = snapshot(root)
                    result = run(
                        root, CORRECTIONS, "apply",
                        "--table", table,
                        "--shared", shared,
                        "--proposals", proposals,
                    )
                    assert_success(self, result)
                    expected_row = (
                        '| Ship approved work | "First \\| sighting" (2026-12-01); '
                        'again 2026-12-06: "I approved it \\| finish it." | '
                        "_shared-memory/feedback_ship.md | "
                        f"python check.py --mode a\\|b | {expected_status} |\n"
                    )
                    expected = dict(before)
                    expected["corrections.md"] = (
                        HEADER + expected_row + untouched
                    ).encode("utf-8")
                    self.assertEqual(snapshot(root), expected)
                    self.assertEqual(result.stdout, f"{table}\n")

    def test_never_overwrites_a_feedback_file_or_writes_an_em_dash(self):
        """Scenario: A feedback file that already exists being overwritten by apply must never happen
        Scenario: An em dash character written into the table or a feedback file by apply must never happen
        """
        with tempfile.TemporaryDirectory(dir="/tmp") as temporary:
            root = Path(temporary)
            shared, _, table = fixtures(root)
            existing = write(
                shared / "feedback_existing.md",
                "Existing feedback must remain byte for byte.\n",
            )
            proposals = write(
                root / "proposals.txt",
                "promote | Fresh rule | fresh_rule | First. (2026-12-06)\n"
                "promote | Existing rule | existing | Replace it. (2026-12-06)\n",
            )
            before = snapshot(root)
            result = run(
                root, CORRECTIONS, "apply",
                "--table", table, "--shared", shared, "--proposals", proposals,
            )
            self.assertEqual(snapshot(root), before)
            self.assertEqual(result.stdout, "")
            self.assertEqual(result.returncode, 2)
            if not missing_cli(result):
                self.assertEqual(result.stderr, f"exists {existing}\n")

        with tempfile.TemporaryDirectory(dir="/tmp") as temporary:
            root = Path(temporary)
            original_row = (
                '| Existing rule | "First" (2026-12-01) | '
                "_shared-memory/feedback_existing.md | check.py | prose-only |\n"
            )
            shared, index, table = fixtures(root, rows=original_row)
            existing = write(
                shared / "feedback_existing.md",
                "Existing feedback remains intact.\n",
            )
            proposals = write(
                root / "proposals.txt",
                "add | Imported \u2014 rule | Source \u2014 detail \\| more | "
                "_shared-memory/imported\u2014rule.md\n"
                "promote | Release \u2014 scope \\| approval | release_scope | "
                "Ship \u2014 within scope \\| finish. (2026-12-06)\n"
                "build | Existing rule | prose-only | ignored.md | "
                "Again \u2014 finish \\| now. (2026-12-06)\n",
            )
            before = snapshot(root)
            result = run(
                root, CORRECTIONS, "apply",
                "--table", table, "--shared", shared, "--proposals", proposals,
            )
            after = snapshot(root)
            for name, contents in after.items():
                if name == "corrections.md" or name.startswith("_shared-memory/"):
                    self.assertNotIn("\u2014".encode("utf-8"), contents, name)
            self.assertEqual(
                existing.read_bytes(),
                before["_shared-memory/feedback_existing.md"],
            )
            self.assertEqual(
                proposals.read_bytes(),
                before["proposals.txt"],
            )

            if missing_cli(result):
                self.assertEqual(after, before)
            else:
                assert_success(self, result)
                feedback = shared / "feedback_release_scope.md"
                self.assertTrue(feedback.is_file())
                self.assertIn(
                    "Ship U+2014 within scope | finish.",
                    feedback.read_text(encoding="utf-8"),
                )
                self.assertIn(
                    "- [Release U+2014 scope | approval]"
                    "(feedback_release_scope.md) "
                    "Ship U+2014 within scope | finish.\n",
                    index.read_text(encoding="utf-8"),
                )
                table_text = table.read_text(encoding="utf-8")
                self.assertIn(
                    "| Imported U+2014 rule | Source U+2014 detail \\| more | "
                    "_shared-memory/importedU+2014rule.md |  | prose-only |\n",
                    table_text,
                )
                self.assertIn(
                    '| Release U+2014 scope \\| approval | '
                    '"Ship U+2014 within scope \\| finish." (2026-12-06) | '
                    "_shared-memory/feedback_release_scope.md |  | prose-only |\n",
                    table_text,
                )
                self.assertIn(
                    '| Existing rule | "First" (2026-12-01); '
                    'again 2026-12-06: "Again U+2014 finish \\| now." | '
                    "_shared-memory/feedback_existing.md | check.py | planned |\n",
                    table_text,
                )
                self.assertEqual(
                    set(after),
                    set(before) | {"_shared-memory/feedback_release_scope.md"},
                )
                written_paths = result.stdout.splitlines()
                self.assertEqual(len(written_paths), 3)
                self.assertEqual(
                    set(written_paths),
                    {str(table), str(index), str(feedback)},
                )


if __name__ == "__main__":
    unittest.main()
