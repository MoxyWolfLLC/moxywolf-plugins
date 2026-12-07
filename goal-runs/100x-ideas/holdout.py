import hashlib
import json
import os
from pathlib import Path
import random
import subprocess
import sys
import tempfile
import unittest


SCRIPTS = "plugins/gstack-execution/scripts"
QUESTION = (
    'Which answer does the task better? Reply with a JSON file '
    'verdict.json: {"pick": "a"|"b"|"tie", "why": "<one sentence>"}'
)


class Holdout(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix="100x-holdout-")
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.candidate = Path(os.environ["GOAL_CANDIDATE"]).resolve()
        self.env = {
            key: value
            for key, value in os.environ.items()
            if not key.startswith(("GIT_", "GSTACK_"))
            and key not in ("PYTHONPATH", "PYTHONHOME")
        }
        for name in ("tmp", "reviews", "runs"):
            (self.root / name).mkdir()
        self.env.update(
            PYTHONDONTWRITEBYTECODE="1",
            TMPDIR=str(self.root / "tmp"),
            GSTACK_PEER_REVIEW_DIR=str(self.root / "reviews"),
            GSTACK_GOAL_RUN_DIR=str(self.root / "runs"),
            GIT_CONFIG_NOSYSTEM="1",
            GIT_CONFIG_GLOBAL=os.devnull,
            LC_ALL="C",
        )

    def _run(self, name, *args, cwd=None):
        return subprocess.run(
            [
                sys.executable,
                "-B",
                str(self.candidate / SCRIPTS / name),
                *map(str, args),
            ],
            cwd=self.candidate if cwd is None else cwd,
            env=self.env,
            capture_output=True,
            text=True,
            timeout=120,
        )

    def _result(self, result, code, stdout=None, stderr=None):
        detail = (
            f"exit={result.returncode}\n"
            f"stdout={result.stdout!r}\nstderr={result.stderr!r}"
        )
        self.assertEqual(result.returncode, code, detail)
        if stdout is not None:
            self.assertEqual(result.stdout, stdout, detail)
        if stderr is not None:
            self.assertEqual(result.stderr, stderr, detail)

    def _git(self, repo, *args):
        result = subprocess.run(
            ["git", "-C", str(repo), *map(str, args)],
            env=self.env,
            capture_output=True,
            text=True,
            timeout=30,
        )
        self._result(result, 0)
        return result.stdout.strip()

    def _repo(self, files):
        repo = self.root / "fixture"
        repo.mkdir()
        self._git(repo, "init", "-q", "-b", "main")
        self._git(repo, "config", "user.name", "Holdout fixture")
        self._git(repo, "config", "user.email", "fixture@example.invalid")
        self._git(repo, "config", "commit.gpgsign", "false")
        self._git(repo, "config", "core.hooksPath", os.devnull)
        for name, content in files.items():
            path = repo / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(content, encoding="utf-8")
        self._git(repo, "add", ".")
        self._git(repo, "commit", "-q", "-m", "Fixture")
        return repo

    def _json(self, path, value):
        path.write_text(json.dumps(value), encoding="utf-8")

    def test_mutation_kinds_ranges_and_error_exits(self):
        source = (
            "def compare(a, b, c):\n"
            "    return a < b <= c\n"
            "def both(a, b):\n"
            "    return a and b\n"
            "def either(a, b):\n"
            "    return a or b\n"
            "def fail():\n"
            '    raise RuntimeError("bad")\n'
            "VALUE = 7\n"
            'LABEL = "11 and 13"  # 17 < 19\n'
        )
        repo = self._repo({
            "subject.py": source,
            "sub/keep.txt": "tracked\n",
            ".gitignore": "ignored.txt\n",
            "plain.txt": "VALUE = 7\n",
            "invalid_edit.py": 'raise RuntimeError("bad")\n',
        })
        (repo / "sub" / "extra.txt").write_text("untracked\n")
        (repo / "ignored.txt").write_text("ignored\n")
        trace = self.root / "copies.jsonl"
        self.env["HOLDOUT_TRACE"] = str(trace)
        checker = (
            "import json, os, sys; from pathlib import Path; "
            "assert Path('keep.txt').read_text() == 'tracked\\n'; "
            "assert Path('extra.txt').read_text() == 'untracked\\n'; "
            "assert not Path('../ignored.txt').exists(); "
            "p = Path('../subject.py'); "
            "f = open(os.environ['HOLDOUT_TRACE'], 'a'); "
            "f.write(json.dumps({'cwd': str(Path.cwd()), "
            "'source': p.read_text()}) + '\\n'); f.close(); "
            "print('child stdout'); print('child stderr', file=sys.stderr)"
        )
        result = self._run(
            "mutate_check.py", "run", "--file", "subject.py",
            "--lines", "1-10", "--timeout", "5", "--",
            sys.executable, "-B", "-c", checker,
            cwd=repo / "sub",
        )
        self._result(result, 1, stderr="")
        lines = result.stdout.splitlines()
        self.assertEqual(lines[0], "killed 0 survived 11 invalid 0")
        expected_positions = [
            ("2", "compare"), ("2", "compare"),
            ("4", "and-or"), ("4", "drop-operand"), ("4", "drop-operand"),
            ("6", "or-and"), ("6", "drop-operand"), ("6", "drop-operand"),
            ("8", "raise-return"),
            ("9", "int-plus"), ("9", "int-minus"),
        ]
        self.assertEqual(len(lines), len(expected_positions) + 1)
        for line, (number, kind) in zip(lines[1:], expected_positions):
            prefix = f"SURVIVED subject.py:{number} {kind} "
            self.assertTrue(line.startswith(prefix), line)
            original, separator, changed = line[len(prefix):].partition(" -> ")
            self.assertEqual(separator, " -> ")
            self.assertEqual(original, source.splitlines()[int(number) - 1].strip())
            self.assertEqual(changed, changed.strip())
            self.assertNotEqual(original, changed)
        self.assertEqual(
            lines[1:3],
            [
                "SURVIVED subject.py:2 compare "
                "return a < b <= c -> return a >= b <= c",
                "SURVIVED subject.py:2 compare "
                "return a < b <= c -> return a < b > c",
            ],
        )
        self.assertEqual(
            lines[-2:],
            [
                "SURVIVED subject.py:9 int-plus VALUE = 7 -> VALUE = 8",
                "SURVIVED subject.py:9 int-minus VALUE = 7 -> VALUE = 6",
            ],
        )
        observations = [json.loads(line) for line in trace.read_text().splitlines()]
        self.assertEqual(len(observations), 12)
        self.assertEqual(observations[0]["source"], source)
        for observation in observations:
            self.assertNotEqual(
                Path(observation["cwd"]).resolve(), (repo / "sub").resolve()
            )
            self.assertEqual(Path(observation["cwd"]).name, "sub")
            self.assertFalse(Path(observation["cwd"]).exists())
        self.assertEqual((repo / "subject.py").read_text(), source)
        self.assertEqual((repo / "sub" / "extra.txt").read_text(), "untracked\n")
        self.assertEqual((repo / "ignored.txt").read_text(), "ignored\n")

        result = self._run(
            "mutate_check.py", "run", "--file", "subject.py",
            "--lines", "9-9", "--", sys.executable, "-c",
            "from pathlib import Path; "
            "assert Path('subject.py').read_text().splitlines()[8] == 'VALUE = 7'",
            cwd=repo,
        )
        self._result(result, 0, "killed 2 survived 0 invalid 0\n", "")

        result = self._run(
            "mutate_check.py", "run", "--file", "invalid_edit.py",
            "--lines", "1-1", "--", sys.executable, "-c", "pass",
            cwd=repo,
        )
        self._result(result, 2, "killed 0 survived 0 invalid 1\n")

        result = self._run(
            "mutate_check.py", "run", "--file", "subject.py",
            "--lines", "9-9", "--", sys.executable, "-c",
            "import sys; print('child'); sys.exit(9)",
            cwd=repo,
        )
        self._result(result, 2, "")
        self.assertIn("baseline failed", result.stderr)

        for filename, span, timeout in [
            ("subject.py", "10-10", "5"),
            ("subject.py", "0-1", "5"),
            ("subject.py", "3-2", "5"),
            ("subject.py", "1-11", "5"),
            ("subject.py", "-1-2", "5"),
            ("missing.py", "1-1", "5"),
            ("plain.txt", "1-1", "5"),
            ("subject.py", "9-9", "0"),
            ("subject.py", "9-9", "601"),
            ("subject.py", "9-9", "1.5"),
        ]:
            with self.subTest(filename=filename, span=span, timeout=timeout):
                result = self._run(
                    "mutate_check.py", "run", "--file", filename,
                    "--lines", span, "--timeout", timeout, "--",
                    sys.executable, "-c", "pass", cwd=repo,
                )
                self._result(result, 2)
                self.assertTrue(result.stderr.strip())
                if filename == "plain.txt":
                    self.assertIn("not a python file", result.stderr)

    def test_ledger_normalization_identity_and_legacy_status(self):
        repo = self._repo({
            "src/a.py": "A = 1\n",
            "other.py": "B = 2\n",
            ".gitignore": "src/ignored.py\n",
            "check.py": (
                "from pathlib import Path\n"
                "raise SystemExit(int(Path('fail.flag').exists()))\n"
            ),
        })
        ledger = self.root / "reviews" / "ledger" / "fixture" / "main.jsonl"

        def status():
            return self._run("check_ledger.py", "status", "--repo", repo, cwd=repo)

        self._result(status(), 0, "", "")
        (repo / "src" / "extra.py").write_text("C = 3\n")
        (repo / "src" / "ignored.py").write_text("IGNORED = 4\n")
        check = [sys.executable, "-B", "check.py"]
        result = self._run(
            "check_ledger.py", "run", "--repo", repo,
            "--covers", "./src/", "--covers", "./other.py",
            "--", *check, cwd=repo,
        )
        self._result(result, 0)
        rows = [json.loads(line) for line in ledger.read_text().splitlines()]
        covered_id = rows[-1]["id"]
        self.assertEqual(rows[-1]["covers"], ["./other.py", "./src/"])
        hashed_lines = "".join(
            f"{name}\t{hashlib.sha256(content).hexdigest()}\n"
            for name, content in [
                ("other.py", b"B = 2\n"),
                ("src/a.py", b"A = 1\n"),
                ("src/extra.py", b"C = 3\n"),
            ]
        )
        self.assertEqual(
            rows[-1]["covers_sha256"],
            hashlib.sha256(hashed_lines.encode()).hexdigest(),
        )

        (repo / "fail.flag").write_text("fail\n")
        result = self._run(
            "check_ledger.py", "run", "--repo", repo,
            "--covers", "./src/", "--covers", "./other.py",
            "--", *check, cwd=repo,
        )
        self._result(result, 1)
        failing_argv = [sys.executable, "-c", "raise SystemExit(7)"]
        result = self._run(
            "check_ledger.py", "run", "--repo", repo,
            "--", *failing_argv, cwd=repo,
        )
        self._result(result, 7)
        rows = [json.loads(line) for line in ledger.read_text().splitlines()]
        unproven_id = rows[-1]["id"]

        legacy_argv = [sys.executable, "-c", "pass"]
        result = self._run(
            "check_ledger.py", "run", "--repo", repo,
            "--", *legacy_argv, cwd=repo,
        )
        self._result(result, 0)
        rows = [json.loads(line) for line in ledger.read_text().splitlines()]
        legacy_id = rows[-1]["id"]
        self.assertNotIn("covers", rows[-1])
        self.assertNotIn("covers_sha256", rows[-1])

        def expect(states):
            result = status()
            self._result(result, 1, stderr="")
            lines = result.stdout.splitlines()
            self.assertEqual(len(lines), 3)
            for line, state, run_id in zip(
                lines, states, [covered_id, unproven_id, legacy_id]
            ):
                self.assertTrue(line.startswith(f"{state}  .: "), line)
                self.assertTrue(line.endswith(f"  (run {run_id})"), line)

        expect(["current", "unproven", "current"])
        self._git(repo, "commit", "--allow-empty", "-q", "-m", "Move HEAD")
        expect(["current", "unproven", "stale"])
        (repo / "src" / "a.py").unlink()
        expect(["stale", "unproven", "stale"])
        (repo / "src" / "a.py").write_text("A = 1\n")
        expect(["current", "unproven", "stale"])

        marker = self.root / "must-not-run"
        before = ledger.read_bytes()
        for cover in ("absent.py", "../outside.py"):
            with self.subTest(cover=cover):
                result = self._run(
                    "check_ledger.py", "run", "--repo", repo,
                    "--covers", cover, "--", sys.executable, "-c",
                    f"from pathlib import Path; Path({str(marker)!r}).touch()",
                    cwd=repo,
                )
                self._result(result, 2)
                self.assertFalse(marker.exists())
                self.assertEqual(ledger.read_bytes(), before)

        ledger.write_text("")
        self._result(status(), 0, "", "")
        ledger.write_text("{this is not JSON}\n")
        result = status()
        self._result(result, 2)
        self.assertTrue(result.stderr.strip())

    def test_viewport_matrices_boundaries_and_shape_errors(self):
        matrices = {
            "phone": "390x844\n320x568\n844x390\n",
            "tablet": "768x1024\n1024x768\n",
            "desktop": "1280x800\n1920x1080\n",
        }
        matrices["all"] = "".join(matrices.values())
        for name, expected in matrices.items():
            with self.subTest(matrix=name):
                self._result(
                    self._run("viewport_matrix.py", "matrix", name),
                    0, expected, "",
                )
        self._result(
            self._run("viewport_matrix.py", "matrix", "watch"),
            2, "", "unknown matrix watch\n",
        )
        for args in ((), ("unknown",), ("matrix",), ("check",)):
            with self.subTest(args=args):
                result = self._run("viewport_matrix.py", *args)
                self._result(result, 2, "")
                self.assertIn("usage", result.stderr.lower())

        path = self.root / "results.json"
        clean = {
            "viewport": "480x800",
            "state": "drawer",
            "elements": 12,
            "overflow": 0,
            "console_errors": 0,
            "small_targets": 0,
            "small_text": 0,
        }
        self._json(path, {"states": [
            dict(clean, small_text=2, small_targets=1),
            dict(clean, viewport="481x800", state="wide", small_text=9),
        ]})
        self._result(
            self._run("viewport_matrix.py", "check", path),
            0,
            "WEAK 480x800 drawer small_targets 1\n"
            "WEAK 480x800 drawer small_text 2\n",
            "",
        )
        self._json(path, {"states": [
            dict(clean, viewport="1024x768", overflow=2, console_errors=3),
            dict(clean, state="empty", elements=0),
        ]})
        self._result(
            self._run("viewport_matrix.py", "check", path),
            1,
            "BROKEN 1024x768 drawer overflow 2\n"
            "BROKEN 1024x768 drawer console_errors 3\n"
            "BROKEN 480x800 empty elements 0\n",
            "",
        )

        invalid = [
            None, [], {}, {"states": {}}, {"states": []},
            {"states": [None]}, {"states": ["initial"]},
        ]
        for key in clean:
            state = dict(clean)
            del state[key]
            invalid.append({"states": [state]})
        for viewport in ("0x844", "390x0", "-1x844", "390", "390X844", 390):
            invalid.append({"states": [dict(clean, viewport=viewport)]})
        for key in ("elements", "overflow", "console_errors", "small_targets", "small_text"):
            for value in (-1, 0.5, "1", None, True):
                invalid.append({"states": [dict(clean, **{key: value})]})
        for value in invalid:
            with self.subTest(value=value):
                self._json(path, value)
                result = self._run("viewport_matrix.py", "check", path)
                self._result(result, 2, "")
                self.assertTrue(result.stderr.startswith("bad shape:"), result.stderr)

        path.write_text('{"states":')
        result = self._run("viewport_matrix.py", "check", path)
        self._result(result, 2, "")
        self.assertTrue(result.stderr.startswith("bad shape:"))
        path.unlink()
        self._result(
            self._run("viewport_matrix.py", "check", path),
            2, "", f"unreadable: {path}\n",
        )

    def test_properties_scope_order_and_mixed_error_streams(self):
        path = self.root / "DESIGN.md"
        path.write_text(
            "# Design\n"
            "### A – Parser - with a secondary separator\n"
            "#### Details do not terminate the item\n"
            "Properties:\n"
            "State: TODO\n"
            "Transitions: Accepted tokens advance the cursor.\n"
            "Preconditions: Input bytes must decode successfully.\n"
            "Postconditions: Parsed records contain required fields.\n"
            "Invariants: none\n"
            "### B - Explanation\n"
            "Properties: not applicable, too short\n"
            "### C – Cosmetic change\n"
            " Properties:\n"
            "State: TODO\n"
            "### D - Exempt item\n"
            "Properties: not applicable, only edits explanatory prose\n"
            "### E – First block wins\n"
            "Properties: not applicable, only edits static labels\n"
            "Properties:\n"
            "State: TODO\n"
            "### F – Ends at a section\n"
            "## Separate section\n"
            "Properties:\n"
            "State: TODO\n",
            encoding="utf-8",
        )
        self._result(
            self._run(
                "property_check.py", "check", path,
                "--items", "B,A,absent,C,D,E,F",
            ),
            2,
            "VAGUE B Properties\n"
            "MISSING A Liveness\n"
            "VAGUE A State\n"
            "VAGUE A Invariants\n",
            "no such item absent\n",
        )
        self._result(
            self._run("property_check.py", "check", path, "--items", "C,D,E,F"),
            0, "", "",
        )
        self._result(
            self._run("property_check.py", "check", path, "--items", "A,B"),
            1,
            "MISSING A Liveness\n"
            "VAGUE A State\n"
            "VAGUE A Invariants\n"
            "VAGUE B Properties\n",
            "",
        )

        path.write_text(
            "### X - Before does not count\n"
            "State: Pending jobs have zero attempts.\n"
            "Transitions: Failed attempts increment the counter.\n"
            "Preconditions: Attempts must remain below three.\n"
            "Postconditions: Successful jobs enter completed state.\n"
            "Invariants: Completed jobs never reenter pending.\n"
            "Liveness: Three failures eventually mark failure.\n"
            "Properties:\n",
            encoding="utf-8",
        )
        self._result(
            self._run("property_check.py", "check", path, "--items", "X"),
            1,
            "".join(
                f"MISSING X {name}\n"
                for name in (
                    "State", "Transitions", "Preconditions",
                    "Postconditions", "Invariants", "Liveness",
                )
            ),
            "",
        )

        for form in (
            "Properties: not applicable",
            "Properties: not applicable,",
            "Properties: not applicable, two words",
        ):
            with self.subTest(form=form):
                path.write_text(f"### X - Exemption\n{form}\n", encoding="utf-8")
                self._result(
                    self._run("property_check.py", "check", path, "--items", "X"),
                    1, "VAGUE X Properties\n", "",
                )

        for args in (
            ("check", path),
            ("check", path, "--items", ""),
            ("check", path, "--items", "X,"),
            ("check", path, "--items", ",X"),
            ("check", path, "--items", "X,,Y"),
            ("unknown", path, "--items", "X"),
        ):
            with self.subTest(args=args):
                result = self._run("property_check.py", *args)
                self._result(result, 2, "")
                self.assertIn("usage", result.stderr.lower())
        path.unlink()
        result = self._run("property_check.py", "check", path, "--items", "X")
        self._result(result, 2, "")
        self.assertTrue(result.stderr.strip())

    def test_bakeoff_seal_reruns_refusals_and_significance_boundary(self):
        directory = self.root / "bakeoff"
        briefs_path = self.root / "briefs.json"
        ids = [f"q{i}" for i in range(6)]
        task = "Explain the on-site skill and the robot arm."
        briefs = [{"id": identifier, "task": task} for identifier in ids]
        self._json(briefs_path, briefs)
        seed = 91

        def initialize(seed_value=seed):
            return self._run(
                "skill_bakeoff.py", "init", directory,
                "--briefs", briefs_path, "--seed", seed_value,
            )

        def score():
            return self._run("skill_bakeoff.py", "score", directory)

        self._result(initialize(), 0)
        key_path = directory / "key.json"
        seal_path = directory / "key.sha256"
        key_bytes = key_path.read_bytes()
        seal_bytes = seal_path.read_bytes()
        rng = random.Random(seed)
        first = {identifier: rng.choice(["on", "off"]) for identifier in ids}
        self.assertEqual(json.loads(key_bytes), {"seed": seed, "first": first})
        self.assertEqual(
            seal_bytes, (hashlib.sha256(key_bytes).hexdigest() + "\n").encode()
        )
        self.assertFalse(list(directory.rglob("verdict.json")))

        outputs = {
            "on": "On-site skill output.\r\nCafé.\r\n".encode("utf-8"),
            "off": b"The robot arm is off.\nNo final newline",
        }
        for identifier in ids:
            folder = directory / "runs" / identifier
            folder.mkdir(parents=True, exist_ok=True)
            for side, content in outputs.items():
                (folder / f"{side}.txt").write_bytes(content)
        self._result(initialize(), 0)

        for identifier in ids:
            for order in (1, 2):
                folder = directory / "judge" / f"{identifier}-{order}"
                side = first[identifier]
                if order == 2:
                    side = "off" if side == "on" else "on"
                other = "off" if side == "on" else "on"
                self.assertEqual((folder / "a.txt").read_bytes(), outputs[side])
                self.assertEqual((folder / "b.txt").read_bytes(), outputs[other])
                self.assertEqual(
                    (folder / "ask.md").read_bytes(),
                    (task + "\n\n" + QUESTION + "\n").encode(),
                )

        def verdict(identifier, order, side="on", why="The skills disarm doubts."):
            shown = first[identifier]
            if order == 2:
                shown = "off" if shown == "on" else "on"
            pick = "tie" if side == "tie" else ("a" if side == shown else "b")
            path = directory / "judge" / f"{identifier}-{order}" / "verdict.json"
            self._json(path, {"pick": pick, "why": why})
            return path

        for identifier in ids:
            for order in (1, 2):
                verdict(identifier, order, "on" if identifier != ids[-1] else "tie")
        self._result(
            score(), 0, "on 5 off 0 tie 1\np 0.0625\nVerdict: not shown\n", ""
        )
        for order in (1, 2):
            verdict(ids[-1], order)
        self._result(
            score(), 0, "on 6 off 0 tie 0\np 0.0312\nVerdict: ahead\n", ""
        )

        judge_before = {
            path.relative_to(directory).as_posix(): path.read_bytes()
            for path in (directory / "judge").rglob("*") if path.is_file()
        }
        (directory / "runs" / ids[0] / "on.txt").write_bytes(b"Changed output\n")
        self._result(initialize(seed + 1), 0)
        self.assertEqual(key_path.read_bytes(), key_bytes)
        self.assertEqual(seal_path.read_bytes(), seal_bytes)
        self.assertEqual(
            {
                path.relative_to(directory).as_posix(): path.read_bytes()
                for path in (directory / "judge").rglob("*") if path.is_file()
            },
            judge_before,
        )

        seal_path.write_text(seal_bytes.decode().upper().rstrip() + " \n\t")
        self._result(
            score(), 0, "on 6 off 0 tie 0\np 0.0312\nVerdict: ahead\n", ""
        )
        seal_path.write_bytes(seal_bytes)

        malformed_path = directory / "judge" / "q5-2" / "verdict.json"
        for malformed in (
            "[]", '{"pick":"c","why":"Unclear."}',
            '{"pick":"a","why":42}', "{",
        ):
            with self.subTest(malformed=malformed):
                malformed_path.write_text(malformed)
                self._result(
                    score(), 0,
                    "on 5 off 0 tie 1\np 0.0625\nVerdict: not shown\n",
                    "incomplete q5\n",
                )
        malformed_path.unlink()
        self._result(
            score(), 0,
            "on 5 off 0 tie 1\np 0.0625\nVerdict: not shown\n",
            "incomplete q5\n",
        )
        verdict("q5", 2)

        verdict("q1", 2, why="An ARM helped.")
        verdict("q0", 1, why="The on-site explanation helped.")
        self._result(
            score(), 2, "", "refused: q0-1\nrefused: q1-2\n"
        )
        key_path.write_bytes(key_bytes + b"\n")
        result = score()
        self._result(result, 2, "")
        self.assertTrue(result.stderr.strip())
        self.assertNotIn("refused: q0-1", result.stderr)
        self.assertNotIn("refused: q1-2", result.stderr)
        key_path.write_bytes(key_bytes)

        for identifier in ids:
            for order in (1, 2):
                verdict(identifier, order, "off")
        self._result(
            score(), 0, "on 0 off 6 tie 0\np 0.0312\nVerdict: not shown\n", ""
        )
        for identifier in ids:
            for order in (1, 2):
                verdict(identifier, order, "tie")
        self._result(
            score(), 0, "on 0 off 0 tie 6\np 1.0000\nVerdict: not shown\n", ""
        )

        self._json(briefs_path, briefs + [{"id": "new", "task": "Explain a queue."}])
        self._result(initialize(), 2)
        self.assertEqual(key_path.read_bytes(), key_bytes)
        self.assertEqual(seal_path.read_bytes(), seal_bytes)
        self._json(briefs_path, briefs)

        seal_path.unlink()
        result = initialize()
        self._result(result, 2)
        self.assertEqual(key_path.read_bytes(), key_bytes)
        self.assertFalse(seal_path.exists())
        result = score()
        self._result(result, 2, "")
        self.assertIn("key.sha256", result.stderr)
        seal_path.write_bytes(seal_bytes)
        key_path.unlink()
        result = score()
        self._result(result, 2, "")
        self.assertIn("key.json", result.stderr)


if __name__ == "__main__":
    unittest.main()
