import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


TOOL = "plugins/gstack-execution/scripts/corrections.py"
HOOK = "plugins/gstack-execution/scripts/pstack_hooks.py"
HEADER = (
    "# Corrections\n\n"
    "| Rule | Source | Prose home | Check | Status |\n"
    "| --- | --- | --- | --- | --- |\n"
)


def write(path, content):
    path.write_bytes(content.encode("utf-8") if isinstance(content, str) else content)
    return path


def snapshot(root):
    return {
        path.relative_to(root).as_posix(): path.read_bytes()
        for path in root.rglob("*")
        if path.is_file()
    }


def run(root, script, *args, payload=None, environment=None):
    env = os.environ.copy()
    env.update(
        HOME=str(root / "home"),
        GSTACK_HISTORY_DIR=str(root / "history"),
        CLAUDE_PLUGIN_DATA=str(root / "plugin-data"),
        GSTACK_PSTACK_HOOKS="on",
        PYTHONDONTWRITEBYTECODE="1",
    )
    for key, value in (environment or {}).items():
        if value is None:
            env.pop(key, None)
        else:
            env[key] = str(value)
    return subprocess.run(
        [sys.executable, "-B", script, *(str(arg) for arg in args)],
        cwd=os.environ["GOAL_CANDIDATE"],
        env=env,
        input=json.dumps(payload) if payload is not None else "",
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=120,
    )


class Holdout(unittest.TestCase):
    def assert_result(self, result, code, stdout, stderr=""):
        self.assertEqual(
            (result.returncode, result.stdout, result.stderr),
            (code, stdout, stderr),
        )

    def test_propose_order_verbatim_sources_and_exact_rule_identity(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            shared = root / "shared"
            shared.mkdir()
            index = write(
                shared / "INDEX.md",
                "# Index\r\n"
                "Ignore this prose.\r\n"
                "- [Unlisted](feedback_unlisted.md) Summary\r\n"
                "- [Named](feedback_named.md) Summary\r\n"
                "- [Missing](feedback_missing.md) Summary\r\n",
            )
            write(
                shared / "feedback_unlisted.md",
                "---\r\n"
                "description: Fallback must not win\r\n"
                "---\r\n"
                ' \tDorian, 2026-12-06: "A | B"  \t\r\n'
                'Dorian, 2026-12-07: "Later must not win"\r\n',
            )
            write(
                shared / "feedback_named.md",
                "---\r\n"
                "name: 'internal_alias'\r\n"
                'description: "Fallback | description"\r\n'
                "---\r\n"
                "name: not_frontmatter\r\n",
            )
            table = write(
                root / "corrections.md",
                HEADER
                + "| Keep \\| scope | first | first\\|home.md | check | planned |\n"
                + "| KEEP \\| SCOPE | second | second.md | other | enforced |\n"
                + "| ---: | --- | --- | --- | --- |\n"
                + "| Locked | old | locked.md | lock-check | enforced |\n"
                + "| Keep U+2014 pace | old | literal.md | check | planned |\n"
                + "| STRASSE | old | street.md | check | planned |\n",
            )
            items = write(
                root / "items.json",
                json.dumps([
                    {"rule": " keep | SCOPE ", "quote": "First | repeat", "at": "2026-12-07"},
                    {"rule": "New rule", "quote": "First new quote", "at": "2026-12-06"},
                    {"rule": "INTERNAL_ALIAS", "quote": "Already indexed by name", "at": "2026-12-07"},
                    {"rule": "NAMED", "quote": "Already indexed by title", "at": "2026-12-07"},
                    {"rule": "---:", "quote": "Colon is a row", "at": "2026-12-07"},
                    {"rule": "New rule", "quote": "Second new quote", "at": "2026-12-07"},
                    {"rule": "Locked", "quote": "Still report this", "at": "2026-12-07"},
                    {"rule": "Keep \u2014 pace", "quote": "Distinct before cleaning", "at": "2026-12-07"},
                    {"rule": "Stra\u00dfe", "quote": "Lower is not casefold", "at": "2026-12-07"},
                ]),
            )
            before = snapshot(root)
            result = run(
                root, TOOL, "propose",
                "--index", index, "--table", table, "--items", items,
            )
            self.assert_result(
                result, 0,
                'add | Unlisted |  \tDorian, 2026-12-06: "A \\| B"  \t | '
                "_shared-memory/feedback_unlisted.md\n"
                "add | Named | Fallback \\| description | "
                "_shared-memory/feedback_named.md\n"
                "add | Missing |  | _shared-memory/feedback_missing.md\n"
                "promote | New rule | new_rule | First new quote (2026-12-06)\n"
                "promote | New rule | new_rule | Second new quote (2026-12-07)\n"
                "promote | Keep U+2014 pace | keep_pace | "
                "Distinct before cleaning (2026-12-07)\n"
                "promote | Stra\u00dfe | stra_e | Lower is not casefold (2026-12-07)\n"
                "build | keep \\| SCOPE | planned | first\\|home.md | "
                "First \\| repeat (2026-12-07)\n"
                "build | ---: | --- | --- | Colon is a row (2026-12-07)\n"
                "build | Locked | enforced | locked.md | Still report this (2026-12-07)\n",
            )
            self.assertEqual(snapshot(root), before)

    def test_errors_use_stderr_exit_two_and_never_partially_write(self):
        good_item = {"rule": "New", "quote": "Valid", "at": "2026-12-07"}
        bad_items = [
            {},
            {"rule": "New", "quote": "Missing date"},
            {"rule": "", "quote": "Quote", "at": "2026-12-07"},
            {"rule": " \t", "quote": "Quote", "at": "2026-12-07"},
            {"rule": "New", "quote": "", "at": "2026-12-07"},
            {"rule": "New", "quote": "Quote", "at": "2026-12-07\n"},
            {"rule": "New", "quote": "Quote", "at": "2026-1-07"},
            {"rule": "New", "quote": "Quote", "at": 20261207},
            {"rule": "\u2014", "quote": "No slug", "at": "2026-12-07"},
        ]
        propose_cases = [
            ("bad-item-" + str(i), json.dumps([good_item, item]), None, "bad item 1")
            for i, item in enumerate(bad_items)
        ]
        propose_cases += [
            ("invalid-json", b"[", None, "items"),
            ("invalid-utf8", b"\xff", None, "items"),
            ("four-cells", "[]", "| a | b | c | d |\n", "bad row 5"),
            ("colon-four-cells", "[]", "| ---: | --- | --- | --- |\n", "bad row 5"),
            ("missing-index", "[]", None, "index"),
            ("missing-table", "[]", None, "table"),
            ("missing-items", "[]", None, "items"),
        ]
        for label, items_text, extra_row, error in propose_cases:
            with self.subTest(propose=label), tempfile.TemporaryDirectory() as temp:
                root = Path(temp)
                index = write(root / "INDEX.md", "- [Pending](missing.md) Summary\n")
                table = write(root / "corrections.md", HEADER + (extra_row or ""))
                items = write(root / "items.json", items_text)
                paths = {"index": index, "table": table, "items": items}
                if label.startswith("missing-"):
                    paths[label.removeprefix("missing-")].unlink()
                expected_error = (
                    "cannot read " + str(paths[error])
                    if error in paths else error
                )
                before = snapshot(root)
                result = run(
                    root, TOOL, "propose",
                    "--index", index, "--table", table, "--items", items,
                )
                self.assert_result(result, 2, "", expected_error + "\n")
                self.assertEqual(snapshot(root), before)

        prefix = (
            "promote | Fresh | fresh | Must remain unwritten (2026-12-07)\n"
            "build | Existing | ignored | ignored | Must remain unapplied (2026-12-07)\n"
            "add | Added | source | added.md\n"
        )
        apply_cases = [
            ("unknown", "status | Existing | planned\n", "bad proposal 4"),
            ("add-count", "add | R | source | home | extra\n", "bad proposal 4"),
            ("promote-count", "promote | R | slug\n", "bad proposal 4"),
            ("build-count", "build | Existing | planned | quote (2026-12-07)\n", "bad proposal 4"),
            ("date-missing", "promote | R | slug | quote\n", "bad proposal 4"),
            ("date-not-final", "promote | R | slug | quote (2026-12-07) tail\n", "bad proposal 4"),
            ("date-short", "build | Existing | x | y | quote (2026-1-07)\n", "bad proposal 4"),
            ("empty-rule", "add |  | source | home\n", "bad proposal 4"),
            ("empty-slug", "promote | R |  | quote (2026-12-07)\n", "bad proposal 4"),
            ("duplicate-slug", "promote | Different | fresh | second (2026-12-07)\n", "fresh"),
            ("existing-file", "promote | Taken | taken | second (2026-12-07)\n", "taken"),
            ("missing-row", "build | Absent | x | y | quote (2026-12-07)\n", "no row Absent"),
            ("new-row-not-on-disk", "build | Added | x | y | quote (2026-12-07)\n", "no row Added"),
            ("missing-index", "", "index"),
            ("missing-table", "", "table"),
            ("missing-proposals", "", "proposals"),
        ]
        for label, suffix, error in apply_cases:
            with self.subTest(apply=label), tempfile.TemporaryDirectory() as temp:
                root = Path(temp)
                shared = root / "shared"
                shared.mkdir()
                index = write(shared / "INDEX.md", "# Index\r\n")
                table = write(
                    root / "corrections.md",
                    HEADER + "| Existing | old | home.md | check | prose-only |\n",
                )
                write(shared / "feedback_taken.md", b"Preserve exactly.\r\n")
                proposals = write(root / "proposals.txt", prefix + suffix)
                paths = {"index": index, "table": table, "proposals": proposals}
                if label.startswith("missing-") and label != "missing-row":
                    paths[label.removeprefix("missing-")].unlink()
                if error in paths:
                    expected_error = "cannot read " + str(paths[error])
                elif error in {"fresh", "taken"}:
                    expected_error = "exists " + str(shared / ("feedback_" + error + ".md"))
                else:
                    expected_error = error
                before = snapshot(root)
                result = run(
                    root, TOOL, "apply",
                    "--table", table, "--shared", shared, "--proposals", proposals,
                )
                self.assert_result(result, 2, "", expected_error + "\n")
                self.assertEqual(snapshot(root), before)

    def test_build_uses_first_disk_row_preserves_cells_and_line_endings(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            shared = root / "shared"
            shared.mkdir()
            initial = (
                HEADER.replace("\n", "\r\n")
                + "|  Keep \\| scope  | old \u2014 source | a\\|b.md | check\\|one | prose-only |\r\n"
                + "| KEEP \\| SCOPE | second | second.md | second-check | enforced |\r\n"
                + "| Locked | original | locked.md | locked-check | enforced |\r\n"
                + "| Dash \u2014 rule | raw | raw.md | raw-check | prose-only |\r\n"
                + "| Dash U+2014 rule | literal | literal.md | literal-check | planned |\r\n"
                + "Untouched footer \t  \r\n"
            )
            table = write(root / "corrections.md", initial)
            proposals = write(
                root / "proposals.txt",
                "\n"
                "build | KEEP \\| SCOPE | enforced | wrong.md | "
                "First \\| quote \u2014 kept (2026-12-06)\n"
                "build | keep \\| scope | ignored | also-wrong.md | "
                "Second (aside) (2026-12-07)\n"
                "build | Locked | prose-only | wrong.md | Still enforced (2026-12-07)\n"
                "build | Dash \u2014 rule | planned | wrong.md | Exact match (2026-12-07)\n"
                "add | Added \u2014 rule | A \\| B | prose\\|home.md\n",
            )
            table_arg = str(root) + "/./corrections.md"
            before = snapshot(root)
            result = run(
                root, TOOL, "apply",
                "--table", table_arg, "--shared", shared, "--proposals", proposals,
            )
            self.assert_result(result, 0, table_arg + "\n")
            expected = dict(before)
            expected["corrections.md"] = (
                HEADER.replace("\n", "\r\n")
                + '| Keep \\| scope | old \u2014 source; again 2026-12-06: '
                '"First \\| quote U+2014 kept"; again 2026-12-07: '
                '"Second (aside)" | a\\|b.md | check\\|one | planned |\r\n'
                + "| KEEP \\| SCOPE | second | second.md | second-check | enforced |\r\n"
                + '| Locked | original; again 2026-12-07: "Still enforced" | '
                "locked.md | locked-check | enforced |\r\n"
                + '| Dash \u2014 rule | raw; again 2026-12-07: "Exact match" | '
                "raw.md | raw-check | planned |\r\n"
                + "| Dash U+2014 rule | literal | literal.md | literal-check | planned |\r\n"
                + "Untouched footer \t  \r\n"
                + "| Added U+2014 rule | A \\| B | prose\\|home.md |  | prose-only |\r\n"
            ).encode("utf-8")
            self.assertEqual(snapshot(root), expected)
            self.assertFalse((shared / "INDEX.md").exists())

    def test_promote_exact_artifacts_lexical_paths_and_unterminated_files(self):
        for ending in ("", "\r\n"):
            with self.subTest(ending=repr(ending)), tempfile.TemporaryDirectory() as temp:
                root = Path(temp)
                shared = root / "shared"
                shared.mkdir()
                index = write(shared / "INDEX.md", "# Index" + ending)
                table = write(
                    root / "corrections.md",
                    HEADER.replace("\n", "\r\n") + "Footer" + ending,
                )
                proposals = write(
                    root / "proposals.txt",
                    "\n"
                    "promote | Preserve \u2014 A \\| B | preserve_a_b | "
                    "Keep A \\| B \u2014 exactly (aside) (2026-12-07)\n\n",
                )
                shared_arg = str(root) + "/./shared"
                table_arg = str(root) + "/./corrections.md"
                feedback_arg = os.path.join(shared_arg, "feedback_preserve_a_b.md")
                index_arg = os.path.join(shared_arg, "INDEX.md")
                before = snapshot(root)
                result = run(
                    root, TOOL, "apply",
                    "--table", table_arg, "--shared", shared_arg,
                    "--proposals", proposals,
                )
                self.assert_result(
                    result, 0,
                    feedback_arg + "\n" + index_arg + "\n" + table_arg + "\n",
                )
                quote = "Keep A | B U+2014 exactly (aside)"
                expected = dict(before)
                expected["shared/feedback_preserve_a_b.md"] = (
                    "---\n"
                    "name: preserve_a_b\n"
                    f"description: {quote}\n"
                    "type: feedback\n"
                    "scope: team-shared\n"
                    "established: 2026-12-07\n"
                    "---\n\n"
                    "## The rule\n\n"
                    f'Dorian, 2026-12-07: "{quote}"\n\n'
                    "## Why\n\n"
                    "Dorian corrected this once; a second time makes it a build (XE-051).\n\n"
                    "## Enforcement\n\n"
                    "None.\n"
                ).encode("utf-8")
                terminator = ending or "\n"
                separator = "" if ending else "\n"
                expected["shared/INDEX.md"] += (
                    separator
                    + "- [Preserve U+2014 A | B](feedback_preserve_a_b.md) "
                    + quote + terminator
                ).encode("utf-8")
                expected["corrections.md"] += (
                    separator
                    + '| Preserve U+2014 A \\| B | '
                    '"Keep A \\| B U+2014 exactly (aside)" (2026-12-07) | '
                    "_shared-memory/feedback_preserve_a_b.md |  | prose-only |"
                    + terminator
                ).encode("utf-8")
                self.assertEqual(snapshot(root), expected)

                items = write(
                    root / "items.json",
                    json.dumps([{
                        "rule": " preserve u+2014 a | b ",
                        "quote": "Second observation",
                        "at": "2026-12-08",
                    }]),
                )
                before = snapshot(root)
                result = run(
                    root, TOOL, "propose",
                    "--index", index, "--table", table, "--items", items,
                )
                self.assert_result(
                    result, 0,
                    "build | preserve u+2014 a \\| b | prose-only | "
                    "_shared-memory/feedback_preserve_a_b.md | "
                    "Second observation (2026-12-08)\n",
                )
                self.assertEqual(snapshot(root), before)

    def test_hook_boundaries_deduplication_fallbacks_and_exception_stream(self):
        positives = [
            "Please record [CoRrEcTiOn] use tabs.",
            "\t\n\u2003/correct",
            "\v/correct\tfix the table",
            "What part of" + "\n" + "." * 119 + "did you miss",
            "WHAT PART OF this don't you get",
            "what part of this don\u2019t you get",
            "what part of this dont you get",
            "STOP THAT",
            "Stop asking.",
            "Stop stopping.",
            "I approved.",
            "I've already approved.",
            "I\u2019ve approved.",
            "Ive approved.",
            "I have already approved.",
            "Why did you pause?",
            "Why do you pause?",
            "Why are you pausing?",
            "Why would you pause?",
            "You need to continue.",
            "Again?\t\n",
            "Bullshit.",
        ]
        negatives = [
            "how's it going?",
            "what's going on?",
            "We ready to close this?",
            "/corrections are due",
            "/correctly",
            "again? later",
            "what part of" + "\n" + "." * 120 + "did you miss",
        ]
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            expected = []
            inbox = root / "history" / "corrections-inbox.jsonl"
            for number, prompt in enumerate(positives + negatives):
                with self.subTest(prompt=prompt):
                    session = "phrase-" + str(number)
                    result = run(
                        root, HOOK, "prompt",
                        payload={"prompt": prompt, "session_id": session, "cwd": str(root)},
                    )
                    self.assert_result(result, 0, "")
                    if number < len(positives):
                        expected.append((prompt[:500], session))
                    records = (
                        [json.loads(line) for line in inbox.read_bytes().decode("utf-8").splitlines()]
                        if inbox.exists() else []
                    )
                    self.assertEqual(
                        [(record["text"], record["session"]) for record in records],
                        expected,
                    )
                    for record in records:
                        self.assertEqual(set(record), {"at", "session", "cwd", "text"})
                        self.assertEqual(record["cwd"], str(root))
                        self.assertRegex(
                            record["at"],
                            r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$",
                        )

        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            inbox = root / "history" / "corrections-inbox.jsonl"
            inbox.parent.mkdir()
            seed = b'[]\nnull\n42\n"not an object"\n'
            write(inbox, seed)
            cut = "[correction] " + "x" * 487
            self.assertEqual(len(cut), 500)
            calls = [
                (cut + "first tail", "same", 1),
                (cut + "different tail", "same", 1),
                (cut + "third tail", "another", 2),
                ("/correct resume the GO-030 goal", "resume", 3),
                ("/correct resume the GO-030 goal", "resume", 3),
            ]
            previous = seed
            for prompt, session, count in calls:
                with self.subTest(session=session, prompt=prompt[-40:]):
                    result = run(
                        root, HOOK, "prompt",
                        payload={"prompt": prompt, "session_id": session, "cwd": str(root)},
                    )
                    self.assert_result(result, 0, "")
                    data = inbox.read_bytes()
                    self.assertTrue(data.startswith(seed))
                    records = [
                        json.loads(line)
                        for line in data[len(seed):].decode("utf-8").splitlines()
                    ]
                    self.assertEqual(len(records), count)
                    if count == len(previous[len(seed):].splitlines()):
                        self.assertEqual(data, previous)
                    previous = data
            self.assertEqual(
                [(record["text"], record["session"]) for record in records],
                [
                    (cut, "same"),
                    (cut, "another"),
                    ("/correct resume the GO-030 goal", "resume"),
                ],
            )

        for location in ("history", "plugin-data", "home/.gstack"):
            with self.subTest(location=location), tempfile.TemporaryDirectory() as temp:
                root = Path(temp)
                environment = {}
                if location != "history":
                    environment["GSTACK_HISTORY_DIR"] = None
                if location == "home/.gstack":
                    environment["CLAUDE_PLUGIN_DATA"] = None
                result = run(
                    root, HOOK, "prompt",
                    payload={
                        "prompt": "[correction] retain this",
                        "session_id": "fallback",
                        "cwd": str(root),
                    },
                    environment=environment,
                )
                self.assert_result(result, 0, "")
                expected_path = root / location / "corrections-inbox.jsonl"
                self.assertEqual(
                    sorted(path.relative_to(root).as_posix()
                           for path in root.rglob("corrections-inbox.jsonl")),
                    [expected_path.relative_to(root).as_posix()],
                )
                records = [
                    json.loads(line)
                    for line in expected_path.read_bytes().decode("utf-8").splitlines()
                ]
                self.assertEqual(len(records), 1)
                self.assertEqual(records[0]["text"], "[correction] retain this")

        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            blocker = write(root / "not-a-directory", b"Preserve me.")
            result = run(
                root, HOOK, "prompt",
                payload={
                    "prompt": "[correction] cannot append here",
                    "session_id": "failure",
                    "cwd": str(root),
                },
                environment={"GSTACK_HISTORY_DIR": blocker},
            )
            self.assertEqual(result.returncode, 0)
            self.assertEqual(result.stdout, "")
            self.assertTrue(result.stderr.strip())
            self.assertEqual(blocker.read_bytes(), b"Preserve me.")


if __name__ == "__main__":
    unittest.main()
