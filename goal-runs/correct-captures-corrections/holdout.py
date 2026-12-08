"""Black-box holdouts for PLAN.md's executable contracts.

Fixtures and observations stay outside GOAL_CANDIDATE. Documentation, version
changes, and changed-path restrictions require separate repository review.
"""

import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


HOOK = "plugins/gstack-execution/scripts/pstack_hooks.py"
CLI = "plugins/gstack-execution/scripts/corrections.py"
HEADER = (
    "# Corrections\n\n"
    "| rule | source | prose home | check | status |\n"
    "| --- | --- | --- | --- | --- |\n"
)


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(text.encode("utf-8"))
    return path


def snapshot(root):
    return {
        path.relative_to(root).as_posix(): path.read_bytes()
        for path in root.rglob("*")
        if path.is_file()
    }


def fixture(root, rows="", index="# Feedback\n"):
    shared = root / "shared"
    index_path = write(shared / "INDEX.md", index)
    table = write(root / "corrections.md", HEADER + rows)
    return shared, index_path, table


def run(root, script, *arguments, stdin=None, overrides=None):
    env = os.environ.copy()
    env.pop("GSTACK_PSTACK_HOOKS", None)
    env.update({
        "HOME": str(root),
        "GSTACK_HISTORY_DIR": str(root / "history"),
        "CLAUDE_PLUGIN_DATA": str(root / "plugin-data"),
        "PYTHONDONTWRITEBYTECODE": "1",
        "PYTHONIOENCODING": "utf-8",
    })
    for key, value in (overrides or {}).items():
        if value is None:
            env.pop(key, None)
        else:
            env[key] = str(value)
    return subprocess.run(
        [sys.executable, script, *(str(arg) for arg in arguments)],
        cwd=os.environ["GOAL_CANDIDATE"],
        env=env,
        input=stdin,
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=120,
    )


class Holdout(unittest.TestCase):
    def assert_result(self, result, stdout="", stderr="", code=0):
        self.assertEqual(
            (result.returncode, result.stdout, result.stderr),
            (code, stdout, stderr),
        )

    def test_hook_boundaries_routing_deduplication_and_fail_open(self):
        positives = [
            "what part of" + "\n" * 120 + "did you miss",
            "what part of" + " " * 120 + "don't you get",
            "What part of this don’t you get?",
            "what part of this dont you get",
            "STOP THAT.",
            "stop asking.",
            "stop stopping.",
            "I approved.",
            "I've approved.",
            "I’ve already approved.",
            "Ive already approved.",
            "I have approved.",
            "why did you",
            "WHY DO YOU",
            "why are you",
            "you need to",
            "bullshit!",
            "Again?\t\n",
            "\u2003\f/correct\tuse tabs",
            "prefix [CoRrEcTiOn] suffix",
            "I already told you",
            "I asked you",
            "I said not",
            "how many times",
            "stop doing",
            "you keep",
            "dont ever",
            "never do that",
            "that's not what i said",
            "not what i asked",
        ]
        negatives = [
            "what part of" + "\n" * 121 + "did you miss",
            "what part of" + " " * 121 + "dont you get",
            "somewhat part of this did you miss",
            "what part of this did you missing",
            "stop thisness",
            "stop  asking",
            "stop\tasking",
            "why would younger",
            "why  do you",
            "you need tools",
            "bullshitting",
            "again? later",
            "again?!",
            "again ?",
            "regain?",
            "/correctly",
            "/correct?",
            "please /correct",
            "/corrections are due",
        ]
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            inbox = root / "history" / "corrections-inbox.jsonl"
            expected_texts = []
            for number, prompt in enumerate(positives + negatives):
                with self.subTest(prompt=prompt):
                    result = run(
                        root, HOOK, "prompt",
                        stdin=json.dumps({
                            "prompt": prompt,
                            "session_id": str(number),
                            "cwd": str(root),
                        }),
                    )
                    self.assert_result(result)
                    if number < len(positives):
                        expected_texts.append(prompt[:500])
                    rows = [
                        json.loads(line)
                        for line in inbox.read_text(encoding="utf-8").splitlines()
                    ] if inbox.exists() else []
                    self.assertEqual(
                        [row["text"] for row in rows], expected_texts
                    )
                    for row in rows:
                        self.assertEqual(
                            set(row), {"at", "session", "cwd", "text"}
                        )
                        self.assertEqual(row["cwd"], str(root))

        routes = [
            ({}, "history"),
            ({"GSTACK_HISTORY_DIR": None}, "plugin-data"),
            ({
                "GSTACK_HISTORY_DIR": None,
                "CLAUDE_PLUGIN_DATA": None,
            }, ".gstack"),
        ]
        for overrides, folder in routes:
            with self.subTest(route=folder):
                with tempfile.TemporaryDirectory() as temporary:
                    root = Path(temporary)
                    inbox = write(
                        root / folder / "corrections-inbox.jsonl",
                        'null\n[]\n17\n"not an object"\n{}\n',
                    )
                    prefix = inbox.read_bytes()
                    cut_text = "[correction] " + "x" * 487
                    self.assertEqual(len(cut_text), 500)
                    for session, suffix, count in [
                        ("one", " first suffix", 1),
                        ("one", " different suffix", 1),
                        ("two", " different suffix", 2),
                    ]:
                        result = run(
                            root, HOOK, "prompt",
                            stdin=json.dumps({
                                "prompt": cut_text + suffix,
                                "session_id": session,
                                "cwd": str(root),
                            }),
                            overrides=overrides,
                        )
                        self.assert_result(result)
                        contents = inbox.read_bytes()
                        self.assertTrue(contents.startswith(prefix))
                        rows = [
                            json.loads(line)
                            for line in contents[len(prefix):].splitlines()
                        ]
                        self.assertEqual(len(rows), count)
                        self.assertEqual(
                            [row["session"] for row in rows],
                            ["one", "two"][:count],
                        )
                        self.assertTrue(
                            all(row["text"] == cut_text for row in rows)
                        )
                    for other in ("history", "plugin-data", ".gstack"):
                        if other != folder:
                            self.assertFalse(
                                (root / other / "corrections-inbox.jsonl").exists()
                            )

        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            blocked = write(root / "blocked", "a file, not a directory\n")
            before = snapshot(root)
            result = run(
                root, HOOK, "prompt",
                stdin=json.dumps({
                    "prompt": "[correction] use tabs",
                    "session_id": "failure",
                    "cwd": str(root),
                }),
                overrides={"GSTACK_HISTORY_DIR": blocked},
            )
            self.assertEqual(result.returncode, 0)
            self.assertEqual(result.stdout, "")
            self.assertTrue(result.stderr.strip())
            self.assertEqual(snapshot(root), before)

    def test_propose_sources_identity_and_group_order(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            shared, index, table = fixture(
                root,
                rows=(
                    "| Repeat | First | first.md | first-check | enforced |\n"
                    "| REPEAT | Second | second.md | second-check | planned |\n"
                    "| Straße | Earlier | street.md | check | prose-only |\n"
                    "| Other | Earlier | other.md | check | planned |\n"
                ),
                index=(
                    "# Feedback\n"
                    "Ignore this paragraph.\n"
                    "- [Quoted](quoted.md) Summary is not the source\n"
                    "- [Fallback](fallback.md) Neither is this summary\n"
                    "- [Missing](missing.md) Not a fallback\n"
                    "- [No frontmatter](plain.md) Not a source\n"
                    "- [  REPEAT  ](repeat.md) Already represented\n"
                    "* [Not a rule](ignored.md) Wrong list marker\n"
                ),
            )
            write(
                shared / "quoted.md",
                "---\nname: quoted_alias\ndescription: Wrong source\n---\n"
                'An undated "quote"\n'
                'Dorian, 2026-12-03: "First | dated quote"\n'
                'Dorian, 2026-12-04: "Later quote"\n',
            )
            write(
                shared / "fallback.md",
                "---\nname: fallback_alias\n"
                "description: Use the fallback | exactly\n---\n"
                "2026-12-05 without a quotation mark\n",
            )
            write(shared / "plain.md", "name: phantom_alias\nPlain body.\n")
            items = write(root / "items.json", json.dumps([
                {"rule": "Repeat", "quote": "First repeat", "at": "2026-12-06"},
                {"rule": "Zéro / A+B", "quote": "New | first", "at": "2026-99-88"},
                {"rule": " QUOTED_ALIAS ", "quote": "Alias", "at": "2026-12-06"},
                {"rule": " fallback ", "quote": "Title", "at": "2026-12-06"},
                {"rule": "STRASSE", "quote": "Not casefold", "at": "2026-12-06"},
                {"rule": "Other", "quote": "Second repeat", "at": "2026-12-06"},
                {"rule": "phantom_alias", "quote": "Body only", "at": "2026-12-06"},
            ]))
            before = snapshot(root)
            result = run(
                root, CLI, "propose",
                "--index", index, "--table", table, "--items", items,
            )
            self.assert_result(
                result,
                'add | Quoted | Dorian, 2026-12-03: "First \\| dated quote"'
                " | _shared-memory/quoted.md\n"
                "add | Fallback | Use the fallback \\| exactly"
                " | _shared-memory/fallback.md\n"
                "add | Missing |  | _shared-memory/missing.md\n"
                "add | No frontmatter |  | _shared-memory/plain.md\n"
                "promote | Zéro / A+B | z_ro_a_b | New \\| first (2026-99-88)\n"
                "promote | STRASSE | strasse | Not casefold (2026-12-06)\n"
                "promote | phantom_alias | phantom_alias | Body only (2026-12-06)\n"
                "build | Repeat | enforced | first.md | First repeat (2026-12-06)\n"
                "build | Other | planned | other.md | Second repeat (2026-12-06)\n",
            )
            self.assertEqual(snapshot(root), before)

            write(index, "- [ repeat ](repeat.md) Already represented\n")
            before = snapshot(root)
            self.assert_result(run(
                root, CLI, "propose", "--index", index, "--table", table,
            ))
            self.assertEqual(snapshot(root), before)

    def test_propose_errors_are_stderr_only_without_partial_output(self):
        valid = {"rule": "New", "quote": "Keep this", "at": "2026-12-06"}
        bad_items = [
            {},
            {"rule": "Bad", "quote": "Missing date"},
            {"rule": "", "quote": "Empty rule", "at": "2026-12-06"},
            {"rule": "Bad", "quote": "", "at": "2026-12-06"},
            {"rule": 42, "quote": "Wrong type", "at": "2026-12-06"},
            {"rule": "Bad", "quote": [], "at": "2026-12-06"},
            {"rule": "Bad", "quote": "Wrong type", "at": 20261206},
            {"rule": "Bad", "quote": "Short month", "at": "2026-1-06"},
            {"rule": "Bad", "quote": "Suffix", "at": "2026-12-06T00:00:00Z"},
            {"rule": "!!!", "quote": "Empty slug", "at": "2026-12-06"},
        ]
        cases = [
            ("missing-index", None),
            ("missing-table", None),
            ("missing-items", None),
            ("invalid-json", None),
            ("bad-row", None),
        ] + [("bad-item", item) for item in bad_items]
        for kind, bad_item in cases:
            with self.subTest(kind=kind, item=bad_item):
                with tempfile.TemporaryDirectory() as temporary:
                    root = Path(temporary)
                    _, index, table = fixture(
                        root,
                        index="- [Imported](missing.md) Creates an add\n",
                    )
                    items = write(root / "items.json", json.dumps([valid]))
                    error = ""
                    if kind.startswith("missing-"):
                        path = {
                            "missing-index": index,
                            "missing-table": table,
                            "missing-items": items,
                        }[kind]
                        path.unlink()
                        error = f"cannot read {path}\n"
                    elif kind == "invalid-json":
                        write(items, '[{"rule":')
                        error = f"cannot read {items}\n"
                    elif kind == "bad-row":
                        write(
                            table,
                            HEADER
                            + "| Fine | source | home | check | planned |\n"
                            + "\n"
                            + "| Broken | only | four | cells |\n",
                        )
                        error = "bad row 7\n"
                    else:
                        write(items, json.dumps([valid, bad_item]))
                        error = "bad item 1\n"
                    before = snapshot(root)
                    result = run(
                        root, CLI, "propose",
                        "--index", index, "--table", table, "--items", items,
                    )
                    self.assert_result(result, stderr=error, code=2)
                    self.assertEqual(snapshot(root), before)

    def test_apply_preflights_every_line_before_any_write(self):
        malformed = [
            "unknown | Rule | source | home",
            "add | Rule | source",
            "add | Rule | source | home | extra",
            "promote | Rule | slug | Quote",
            "promote | Rule | slug | Quote (2026-1-06)",
            "promote | Rule | slug | Quote (2026-12-06) trailing",
            "promote | Rule | | Quote (2026-12-06)",
            "promote | | slug | Quote (2026-12-06)",
            "add | | source | home",
            "build | | planned | home | Quote (2026-12-06)",
            "build | Rule | planned | home",
            "build | Rule | planned | home | Quote",
        ]
        cases = [("malformed", line) for line in malformed] + [
            ("duplicate-slug", None),
            ("existing-feedback", None),
            ("missing-row", None),
            ("newly-added-row", None),
            ("missing-index", None),
            ("missing-table", None),
            ("missing-proposals", None),
        ]
        for kind, bad_line in cases:
            with self.subTest(kind=kind, line=bad_line):
                with tempfile.TemporaryDirectory() as temporary:
                    root = Path(temporary)
                    shared, index, table = fixture(
                        root,
                        rows="| Existing | old | existing.md | check | planned |\n",
                    )
                    first = (
                        "promote | Fresh | fresh | First (2026-12-06)\n"
                    )
                    text = first + "\n"
                    if kind == "malformed":
                        text += bad_line + "\n"
                        error = "bad proposal 3\n"
                    elif kind == "duplicate-slug":
                        text += (
                            "promote | Different | fresh | Second (2026-12-06)\n"
                        )
                        error = f"exists {shared / 'feedback_fresh.md'}\n"
                    elif kind == "existing-feedback":
                        existing = write(
                            shared / "feedback_taken.md", "Keep these bytes.\n"
                        )
                        text += (
                            "promote | Taken | taken | Second (2026-12-06)\n"
                        )
                        error = f"exists {existing}\n"
                    elif kind == "missing-row":
                        text += (
                            "build | Absent | planned | ignored | Again (2026-12-06)\n"
                        )
                        error = "no row Absent\n"
                    elif kind == "newly-added-row":
                        text = (
                            "add | Added | source | home.md\n"
                            "build | Added | planned | ignored | Again (2026-12-06)\n"
                        )
                        error = "no row Added\n"
                    elif kind == "missing-index":
                        index.unlink()
                        error = f"cannot read {index}\n"
                    elif kind == "missing-table":
                        table.unlink()
                        error = f"cannot read {table}\n"
                    proposals = write(root / "proposals.txt", text)
                    if kind == "missing-proposals":
                        proposals.unlink()
                        error = f"cannot read {proposals}\n"
                    before = snapshot(root)
                    result = run(
                        root, CLI, "apply",
                        "--table", table,
                        "--shared", shared,
                        "--proposals", proposals,
                    )
                    self.assert_result(result, stderr=error, code=2)
                    self.assertEqual(snapshot(root), before)

    def test_apply_preserves_old_cells_and_reports_first_write_order(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            first = (
                "| Repeat | Old — source \\| retained | old—home.md | "
                "check --a\\|b — literal | enforced |\n"
            )
            second = (
                "|  REPEAT  | duplicate source | second.md | other | prose-only |\n"
            )
            tail = "\nKeep this prose — exactly.\nNo final newline."
            shared, index, table = fixture(
                root, rows=first + second + tail, index="# Feedback"
            )
            proposals = write(
                root / "proposals.txt",
                "\n"
                "add | Imported — rule | Source — detail \\| extra | home—file.md\n"
                "promote | New — rule \\| detail | new_rule | "
                "Keep — this \\| text (2020-01-01) literally (2026-99-88)\n"
                "build | repeat | prose-only | wrong.md | "
                "Again — now \\| please (2026-12-06)\n",
            )
            before = snapshot(root)
            result = run(
                root, CLI, "apply",
                "--table", table,
                "--shared", shared,
                "--proposals", proposals,
            )
            feedback = shared / "feedback_new_rule.md"
            self.assert_result(
                result, f"{table}\n{feedback}\n{index}\n"
            )
            expected = dict(before)
            quote = "Keep U+2014 this | text (2020-01-01) literally"
            expected["shared/feedback_new_rule.md"] = (
                "---\n"
                "name: new_rule\n"
                f"description: {quote}\n"
                "type: feedback\n"
                "scope: team-shared\n"
                "established: 2026-99-88\n"
                "---\n\n"
                "## The rule\n\n"
                f'Dorian, 2026-99-88: "{quote}"\n\n'
                "## Why\n\n"
                "Dorian corrected this once; a second time makes it a build "
                "(XE-051).\n\n"
                "## Enforcement\n\n"
                "None.\n"
            ).encode("utf-8")
            expected["shared/INDEX.md"] = (
                "# Feedback\n"
                "- [New U+2014 rule | detail](feedback_new_rule.md) "
                + quote + "\n"
            ).encode("utf-8")
            expected["corrections.md"] = (
                HEADER
                + '| Repeat | Old — source \\| retained; again 2026-12-06: '
                '"Again U+2014 now \\| please" | old—home.md | '
                "check --a\\|b — literal | enforced |\n"
                + second + tail + "\n"
                "| Imported U+2014 rule | Source U+2014 detail \\| extra | "
                "homeU+2014file.md |  | prose-only |\n"
                '| New U+2014 rule \\| detail | "Keep U+2014 this \\| text '
                '(2020-01-01) literally" (2026-99-88) | '
                "_shared-memory/feedback_new_rule.md |  | prose-only |\n"
            ).encode("utf-8")
            self.assertEqual(snapshot(root), expected)

        for status, expected_status in [
            ("prose-only", "planned"),
            ("planned", "planned"),
            ("enforced", "enforced"),
        ]:
            with self.subTest(status=status):
                with tempfile.TemporaryDirectory() as temporary:
                    root = Path(temporary)
                    shared, index, table = fixture(
                        root,
                        rows=(
                            "| Rule | source | home.md | check \\| retained | "
                            + status + " |\n"
                        ),
                    )
                    index.unlink()
                    proposals = write(
                        root / "proposals.txt",
                        "build |  RULE  | ignored | ignored | "
                        "Quote (2026-12-06)\n",
                    )
                    before = snapshot(root)
                    result = run(
                        root, CLI, "apply",
                        "--table", table,
                        "--shared", shared,
                        "--proposals", proposals,
                    )
                    self.assert_result(result, f"{table}\n")
                    expected = dict(before)
                    expected["corrections.md"] = (
                        HEADER
                        + '| Rule | source; again 2026-12-06: "Quote" | '
                        "home.md | check \\| retained | "
                        + expected_status + " |\n"
                    ).encode("utf-8")
                    self.assertEqual(snapshot(root), expected)

        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            shared, index, table = fixture(root)
            index.unlink()
            proposals = write(
                root / "proposals.txt", "add | Rule | Source | home.md\n"
            )
            before = snapshot(root)
            result = run(
                root, CLI, "apply",
                "--table", table, "--shared", shared, "--proposals", proposals,
            )
            self.assert_result(result, f"{table}\n")
            expected = dict(before)
            expected["corrections.md"] = (
                HEADER + "| Rule | Source | home.md |  | prose-only |\n"
            ).encode("utf-8")
            self.assertEqual(snapshot(root), expected)

            write(proposals, "\n \n")
            before = snapshot(root)
            self.assert_result(run(
                root, CLI, "apply",
                "--table", table, "--shared", shared, "--proposals", proposals,
            ))
            self.assertEqual(snapshot(root), before)


if __name__ == "__main__":
    unittest.main()
