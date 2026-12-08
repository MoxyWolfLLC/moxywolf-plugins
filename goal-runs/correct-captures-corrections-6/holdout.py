"""Black-box holdout draft. Execution against a candidate is unverified."""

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
HEADER = (
    "| Rule | Source | Prose home | Check | Status |\n"
    "| --- | --- | --- | --- | --- |\n"
)


def wire(value):
    return value.replace("\\", "\\\\").replace("|", "\\|")


def feedback(slug, quote):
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
    ).encode("utf-8")


class Holdout(unittest.TestCase):
    def setUp(self):
        self.candidate = os.path.abspath(os.environ["GOAL_CANDIDATE"])
        temporary = tempfile.TemporaryDirectory(
            prefix="correct-holdout-", dir="/tmp"
        )
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.env = os.environ.copy()
        self.env.update({
            "HOME": str(self.root),
            "TMPDIR": str(self.root),
            "GSTACK_HISTORY_DIR": str(self.root / "history"),
            "CLAUDE_PLUGIN_DATA": str(self.root / "plugin-data"),
            "GSTACK_PSTACK_HOOKS": "on",
            "PYTHONDONTWRITEBYTECODE": "1",
            "PYTHONIOENCODING": "utf-8",
        })

    def layout(self, name):
        self.case = self.root / name
        self.shared = self.case / "shared"
        self.shared.mkdir(parents=True)
        self.index = self.shared / "INDEX.md"
        self.table = self.case / "corrections.md"
        self.items = self.case / "items.json"
        self.proposals = self.case / "proposals.txt"
        self.index.write_bytes(b"# Shared memory\n")
        self.table.write_bytes(HEADER.encode("utf-8"))
        self.items.write_bytes(b"[]")
        self.proposals.write_bytes(b"")

    def run_program(self, script, *args, stdin=b"", env=None):
        return subprocess.run(
            [sys.executable, script, *(str(arg) for arg in args)],
            cwd=self.candidate,
            env=self.env if env is None else env,
            input=stdin,
            capture_output=True,
            timeout=120,
        )

    def assert_result(self, result, code=0, stdout=b"", stderr=b""):
        if isinstance(stdout, str):
            stdout = stdout.encode("utf-8")
        if isinstance(stderr, str):
            stderr = stderr.encode("utf-8")
        self.assertEqual(
            (result.returncode, result.stdout, result.stderr),
            (code, stdout, stderr),
        )

    def snapshot(self):
        result = {}
        for path in self.case.rglob("*"):
            self.assertFalse(path.is_symlink(), str(path))
            if path.is_file():
                result[str(path.relative_to(self.case))] = path.read_bytes()
        return result

    def write_items(self, values):
        self.items.write_bytes(
            json.dumps(values, ensure_ascii=False).encode("utf-8")
        )

    def propose(self, with_items=False):
        args = ["propose", "--index", self.index, "--table", self.table]
        if with_items:
            args.extend(["--items", self.items])
        return self.run_program(SCRIPT, *args)

    def apply(self):
        return self.run_program(
            SCRIPT, "apply", "--table", self.table,
            "--shared", self.shared, "--proposals", self.proposals,
        )

    def prompt(self, text, session="session-one", env=None):
        return self.run_program(
            HOOK, "prompt",
            stdin=json.dumps({
                "prompt": text,
                "session_id": session,
                "cwd": str(self.case),
            }).encode("utf-8"),
            env=env,
        )

    def test_hook_phrases_truncation_deduplication_and_inbox_precedence(self):
        self.layout("hook")
        inbox = self.root / "history" / "corrections-inbox.jsonl"
        inbox.parent.mkdir()
        seed = b'null\n[]\n42\n"not an object"\n'
        inbox.write_bytes(seed)
        expected = []

        prompts = (
            "\u00a0\t/correct",
            "\n/correct\tresume the GO-030 goal",
            "An explicit [CoRrEcTiOn] belongs in the inbox.",
            "WHAT PART OF" + " " + "x" * 118 + "\n" + "DID YOU MISS",
            "what part of this don't you get",
            "what part of this don’t you get",
            "what part of this dont you get",
            "Stop this.",
            "STOP THAT.",
            "stop asking.",
            "stop stopping.",
            "I approved.",
            "I've approved.",
            "Ive already approved.",
            "I’ve already approved.",
            "I have approved.",
            "I have already approved.",
            "Why did you pause?",
            "Why do you pause?",
            "Why are you pausing?",
            "Why would you pause?",
            "You need to finish.",
            "This is bullshit.",
            "Again?\t\n",
            "  [correction] " + "é" * 600,
        )
        for prompt in prompts:
            with self.subTest(prompt=prompt[:80]):
                self.assert_result(self.prompt(prompt))
                expected.append(("session-one", prompt[:500]))

        for prompt in (
            "how's it going?",
            "what's going on?",
            "We ready to close this?",
            "/corrections are due",
        ):
            with self.subTest(plain=prompt):
                before = inbox.read_bytes()
                self.assert_result(self.prompt(prompt))
                self.assertEqual(inbox.read_bytes(), before)

        before = inbox.read_bytes()
        self.assert_result(self.prompt(prompts[1]))
        self.assert_result(self.prompt(prompts[-1][:500] + "different suffix"))
        self.assertEqual(inbox.read_bytes(), before)

        self.assert_result(self.prompt(prompts[-1], session="session-two"))
        expected.append(("session-two", prompts[-1][:500]))
        data = inbox.read_bytes()
        self.assertTrue(data.startswith(seed))
        self.assertTrue(data.endswith(b"\n"))
        rows = [
            json.loads(line)
            for line in data[len(seed):].decode("utf-8").split("\n")
            if line
        ]
        self.assertEqual(
            [(row["session"], row["text"]) for row in rows], expected
        )
        for row in rows:
            self.assertEqual(set(row), {"at", "session", "cwd", "text"})
            self.assertEqual(row["cwd"], str(self.case))
            self.assertRegex(
                row["at"],
                r"\A[0-9]{4}-[0-9]{2}-[0-9]{2}T"
                r"[0-9]{2}:[0-9]{2}:[0-9]{2}Z\Z",
            )

        for mode in ("history", "plugin", "home"):
            with self.subTest(inbox_precedence=mode):
                self.layout("fallback-" + mode)
                env = self.env.copy()
                home = self.case / "home"
                history = self.case / "history"
                plugin = self.case / "plugin-data"
                env["HOME"] = str(home)
                env["GSTACK_HISTORY_DIR"] = str(history)
                env["CLAUDE_PLUGIN_DATA"] = str(plugin)
                if mode in ("plugin", "home"):
                    env.pop("GSTACK_HISTORY_DIR")
                if mode == "home":
                    env.pop("CLAUDE_PLUGIN_DATA")
                target_dir = {
                    "history": history,
                    "plugin": plugin,
                    "home": home / ".gstack",
                }[mode]
                self.assert_result(self.prompt("[correction] retain this", env=env))
                target = target_dir / "corrections-inbox.jsonl"
                lines = target.read_bytes().decode("utf-8").split("\n")
                self.assertEqual(lines[-1], "")
                self.assertEqual(len(lines), 2)
                self.assertEqual(
                    json.loads(lines[0])["text"], "[correction] retain this"
                )
                for other in (history, plugin, home / ".gstack"):
                    if other != target_dir:
                        self.assertFalse(
                            (other / "corrections-inbox.jsonl").exists()
                        )

        self.layout("hook-exception")
        blocked = self.case / "not-a-directory"
        blocked.write_bytes(b"keep this")
        env = self.env.copy()
        env["GSTACK_HISTORY_DIR"] = str(blocked)
        result = self.prompt("[correction] cannot append here", env=env)
        self.assertEqual(result.returncode, 0)
        self.assertEqual(result.stdout, b"")
        self.assertTrue(result.stderr)
        self.assertEqual(blocked.read_bytes(), b"keep this")

    def test_propose_orders_groups_and_compares_before_cleaning(self):
        self.layout("propose-order")
        self.index.write_bytes(
            b"# Shared memory\r\n"
            b"- [Z fallback](fallback.md) Summary\r\n"
            b"- [M dated](dated.md) Summary\r\n"
            b"- [A absent](missing.md) Summary\r\n"
        )
        (self.shared / "fallback.md").write_bytes((
            "---\r\n"
            "name: 'alias_name'\r\n"
            'description: "  fallback | \u2014 text  "\r\n'
            "---\r\n"
        ).encode("utf-8"))
        source = ' \t2026-12-03: "A\\|B\t\vZ"\x00\x1f\r'
        (self.shared / "dated.md").write_bytes((
            "---\r\nname: dated_alias\r\n"
            "description: Do not choose this.\r\n---\r\n"
            + source + "\r\n"
            + '2026-12-04: "Do not choose this later line."\r\n'
        ).encode("utf-8"))
        self.table.write_bytes((
            HEADER
            + "| Gate U+2014 A\\|B | first | old\\|home.md | first.py | enforced |\n"
            + "| GATE U+2014 A\\|B | second | second.md | second.py | planned |\n"
            + "| A B | source | spacing.md |  | prose-only |\n"
            + "| STRASSE | source | letters.md |  | prose-only |\n"
            + "| :--- | --- | --- | --- | --- |\n"
        ).encode("utf-8"))
        controls = "".join(chr(value) for value in range(32)) + "\x7f"
        self.write_items([
            {"rule": "  gate \u2014 A|B  ", "quote": "repeat", "at": DATE},
            {"rule": "ALIAS_NAME", "quote": "already indexed by name", "at": DATE},
            {"rule": "z FALLBACK", "quote": "already indexed by title", "at": DATE},
            {"rule": "A\tB", "quote": "distinct before cleaning", "at": DATE},
            {"rule": "Straße", "quote": "lower is not casefold", "at": DATE},
            {
                "rule": "Fresh",
                "quote": "L" + controls + "\u0085\u2028R",
                "at": DATE,
            },
            {"rule": ":---", "quote": "colon is a row", "at": DATE},
        ])
        before = self.snapshot()
        expected = (
            "add | Z fallback | "
            + wire("  fallback | U+2014 text  ")
            + " | _shared-memory/fallback.md\n"
            + "add | M dated | " + wire(source)
            + " | _shared-memory/dated.md\n"
            + "add | A absent |  | _shared-memory/missing.md\n"
            + "promote | A B | a_b | distinct before cleaning (2026-12-07)\n"
            + "promote | Straße | stra_e | lower is not casefold (2026-12-07)\n"
            + "promote | Fresh | fresh | L" + " " * 33
            + "\u0085\u2028R (2026-12-07)\n"
            + "build | gate U+2014 A\\|B | enforced | old\\|home.md | "
            + "repeat (2026-12-07)\n"
            + "build | :--- | --- | --- | colon is a row (2026-12-07)\n"
        )
        self.assert_result(self.propose(with_items=True), stdout=expected)
        self.assertEqual(self.snapshot(), before)

    def test_apply_preserves_content_and_reports_first_write_order(self):
        for number, (ending, status, final_status) in enumerate((
            ("\r\n", "prose-only", "planned"),
            ("\n", "enforced", "enforced"),
            ("", "prose-only", "planned"),
        )):
            with self.subTest(last_terminator=repr(ending), status=status):
                self.layout("apply-bytes-" + str(number))
                prefix = "# Retain this\t \r\n" + HEADER.replace("\n", "\r\n")
                original_row = (
                    "| Gate \\| A | original | old\u2014home.md | "
                    f"check\\|arg | {status} |\r\n"
                )
                duplicate = (
                    "| GATE \\| A | duplicate | second.md | second.py | "
                    "prose-only |\r\n"
                )
                tail = "tail\t  " + ending
                original = prefix + original_row + duplicate + tail
                self.table.write_bytes(original.encode("utf-8"))
                self.index.write_bytes(b"# Shared memory")

                quote = r"  A \| B" + "\u2014\t\r  "
                cleaned_quote = r"  A \| B" + "U+2014    "
                proposals = (
                    "add | Added\r | source\r\r\t\x00 | new.md\r\r\n"
                    "promote | Fresh\r | fresh | "
                    + wire(quote) + f" ({DATE})\r\n"
                    + "build | Gate \\| A | enforced | ignored-one.md | "
                    + f" first\r ({DATE})\r\n"
                    + "build | gate \\| a | prose-only | ignored-two.md | "
                    + f"second\r\r ({DATE})\r\n"
                )
                self.proposals.write_bytes(proposals.encode("utf-8"))
                shared_arg = str(self.case) + "/./shared"
                table_arg = str(self.case) + "/./corrections.md"
                result = self.run_program(
                    SCRIPT, "apply", "--table", table_arg,
                    "--shared", shared_arg, "--proposals", self.proposals,
                )
                expected_paths = (
                    table_arg + "\n"
                    + os.path.join(shared_arg, "feedback_fresh.md") + "\n"
                    + os.path.join(shared_arg, "INDEX.md") + "\n"
                )
                self.assert_result(result, stdout=expected_paths)

                edited_row = (
                    '| Gate \\| A | original; again 2026-12-07: " first "; '
                    'again 2026-12-07: "second  " | old\u2014home.md | '
                    f"check\\|arg | {final_status} |\r\n"
                )
                append_ending = "\r\n" if ending == "\r\n" else "\n"
                table_quote = cleaned_quote.replace("|", "\\|")
                appended = (
                    "| Added  | source     | new.md  |  | prose-only |"
                    + append_ending
                    + f'| Fresh  | "{table_quote}" ({DATE}) | '
                    + "_shared-memory/feedback_fresh.md |  | prose-only |"
                    + append_ending
                )
                expected_table = (
                    prefix + edited_row + duplicate + tail
                    + ("\n" if not ending else "") + appended
                ).encode("utf-8")
                self.assertEqual(self.table.read_bytes(), expected_table)
                self.assertEqual(
                    (self.shared / "feedback_fresh.md").read_bytes(),
                    feedback("fresh", cleaned_quote),
                )
                self.assertEqual(
                    self.index.read_bytes(),
                    (
                        "# Shared memory\n"
                        f"- [Fresh ](feedback_fresh.md) {cleaned_quote}\n"
                    ).encode("utf-8"),
                )
                self.assertEqual(set(self.snapshot()), {
                    "shared/INDEX.md",
                    "shared/feedback_fresh.md",
                    "corrections.md",
                    "items.json",
                    "proposals.txt",
                })

                # With no line terminator, both final CRs are field content.
                self.proposals.write_bytes(
                    b"add | Last | value\r | home.md\r\r"
                )
                self.assert_result(
                    self.apply(), stdout=f"{self.table}\n"
                )
                self.assertEqual(
                    self.table.read_bytes(),
                    expected_table
                    + (
                        "| Last | value  | home.md   |  | prose-only |"
                        + append_ending
                    ).encode("utf-8"),
                )

    def test_propose_errors_use_stderr_and_emit_no_partial_proposals(self):
        valid = {"rule": "Ready", "quote": "ready", "at": DATE}
        invalid_items = [
            {"quote": "q", "at": DATE},
            {"rule": "r", "at": DATE},
            {"rule": "r", "quote": "q"},
            {"rule": "", "quote": "q", "at": DATE},
            {"rule": "\t \r", "quote": "q", "at": DATE},
            {"rule": 17, "quote": "q", "at": DATE},
            {"rule": "r", "quote": "", "at": DATE},
            {"rule": "r", "quote": "\t \r", "at": DATE},
            {"rule": "r", "quote": None, "at": DATE},
            {"rule": "r", "quote": "q", "at": DATE + "\n"},
            {"rule": "r", "quote": "q", "at": DATE + "\r"},
            {"rule": "r", "quote": "q", "at": "2026-1-07"},
            {"rule": "r", "quote": "q", "at": 20261207},
            {"rule": "\u2014", "quote": "no ASCII slug", "at": DATE},
        ]
        for number, invalid in enumerate(invalid_items):
            with self.subTest(item=invalid):
                self.layout("bad-item-" + str(number))
                self.index.write_bytes(
                    b"- [Pending add](missing.md) This would otherwise print.\n"
                )
                self.write_items([valid, invalid])
                before = self.snapshot()
                self.assert_result(
                    self.propose(with_items=True),
                    code=2, stderr="bad item 1\n",
                )
                self.assertEqual(self.snapshot(), before)

        for number, bad_row in enumerate((
            "| a | b | c | d |\n",
            "| a | b | c | d | e | f |\n",
            "| :--- | --- | --- | --- |\n",
        )):
            with self.subTest(row=bad_row):
                self.layout("bad-row-" + str(number))
                self.table.write_bytes(
                    ("\n# Corrections\n" + HEADER + bad_row).encode("utf-8")
                )
                before = self.snapshot()
                self.assert_result(
                    self.propose(), code=2, stderr="bad row 5\n"
                )
                self.assertEqual(self.snapshot(), before)

        for which in ("index", "table", "items"):
            for failure in ("missing", "utf8"):
                with self.subTest(file=which, failure=failure):
                    self.layout("read-" + which + "-" + failure)
                    path = getattr(self, which)
                    if failure == "missing":
                        path.unlink()
                    else:
                        path.write_bytes(b"\xff")
                    before = self.snapshot()
                    self.assert_result(
                        self.propose(with_items=True),
                        code=2, stderr=f"cannot read {path}\n",
                    )
                    self.assertEqual(self.snapshot(), before)

        self.layout("invalid-json")
        self.items.write_bytes(b'[{"rule":')
        before = self.snapshot()
        self.assert_result(
            self.propose(with_items=True),
            code=2, stderr=f"cannot read {self.items}\n",
        )
        self.assertEqual(self.snapshot(), before)

    def test_apply_validates_every_line_before_writing_any_file(self):
        prefix = (
            "\n"
            "add | Queued | source | queued.md\n"
            "promote | Fresh | queued | evidence (2026-12-07)\n"
        )
        malformed = (
            "status | Queued | enforced | check.py\n",
            "add | only | three\n",
            "add | rule | source | home | extra\n",
            "promote | rule | slug | quote (2026-12-07) | extra\n",
            "promote | rule | slug | quote without date\n",
            "promote | rule | slug | quote (2026-12-07) trailing\n",
            "promote | rule |  | quote (2026-12-07)\n",
            "add |  | source | home\n",
            "build | rule | status | home | quote (2026-1-07)\n",
            "add\t|\trule\t|\tsource\t|\thome\n",
        )
        for number, bad_line in enumerate(malformed):
            with self.subTest(proposal=bad_line):
                self.layout("bad-proposal-" + str(number))
                self.proposals.write_bytes((prefix + bad_line).encode("utf-8"))
                before = self.snapshot()
                self.assert_result(
                    self.apply(), code=2, stderr="bad proposal 4\n"
                )
                self.assertEqual(self.snapshot(), before)

        for mode in ("duplicate-slug", "existing-file", "missing-row", "new-row"):
            with self.subTest(refusal=mode):
                self.layout(mode)
                if mode == "duplicate-slug":
                    last = "promote | Another | queued | again (2026-12-07)\n"
                    error = f"exists {self.shared / 'feedback_queued.md'}\n"
                elif mode == "existing-file":
                    existing = self.shared / "feedback_existing.md"
                    existing.write_bytes(b"Do not overwrite.\r\n")
                    last = "promote | Existing | existing | again (2026-12-07)\n"
                    error = f"exists {existing}\n"
                else:
                    rule = "Missing" if mode == "missing-row" else "Queued"
                    last = (
                        f"build | {rule} | ignored | ignored | "
                        "again (2026-12-07)\n"
                    )
                    error = f"no row {rule}\n"
                self.proposals.write_bytes((prefix + last).encode("utf-8"))
                before = self.snapshot()
                self.assert_result(self.apply(), code=2, stderr=error)
                self.assertEqual(self.snapshot(), before)

        for which in ("table", "index", "proposals"):
            with self.subTest(unreadable=which):
                self.layout("apply-missing-" + which)
                self.proposals.write_bytes(prefix.encode("utf-8"))
                path = getattr(self, which)
                path.unlink()
                before = self.snapshot()
                self.assert_result(
                    self.apply(), code=2, stderr=f"cannot read {path}\n"
                )
                self.assertEqual(self.snapshot(), before)

        self.layout("apply-bad-row")
        self.table.write_bytes(
            (HEADER + "| a | b | c | d |\n").encode("utf-8")
        )
        self.proposals.write_bytes(prefix.encode("utf-8"))
        before = self.snapshot()
        self.assert_result(self.apply(), code=2, stderr="bad row 3\n")
        self.assertEqual(self.snapshot(), before)

        self.layout("index-not-needed")
        self.index.unlink()
        self.proposals.write_bytes(b"\n\r\n")
        before = self.snapshot()
        self.assert_result(self.apply())
        self.assertEqual(self.snapshot(), before)

        self.proposals.write_bytes(b"add | Alone | source | home.md\n")
        self.assert_result(self.apply(), stdout=f"{self.table}\n")
        self.assertFalse(self.index.exists())
        self.assertEqual(
            self.table.read_bytes(),
            (
                HEADER
                + "| Alone | source | home.md |  | prose-only |\n"
            ).encode("utf-8"),
        )


if __name__ == "__main__":
    unittest.main()
