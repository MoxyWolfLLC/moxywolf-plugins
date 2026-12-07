# drafted-by: gpt/gpt-6-astra
import hashlib
import json
import os
from pathlib import Path
import random
import re
import signal
import stat
import subprocess
import sys
import tempfile
import time
import unittest
from datetime import datetime, timedelta, timezone


SCRIPTS = "plugins/gstack-execution/scripts"

BRIEF = """## Goal tests
- `tests/test_fixture.py::Fixture.test_result` (outcome)

## Spend cap
$50

## Provider budgets
- openrouter: $50

## Max calls
40

## Max items
3

## Max review rounds per item
3
"""

PLAN = """1. First item
   - Complete the first item.
2. Second item
   - Complete the second item.
3. Third item
   - Complete the third item.
"""


def environment(root):
    env = {
        key: value
        for key, value in os.environ.items()
        if not key.startswith("GIT_")
        and not key.startswith("GSTACK_")
        and key not in ("PYTHONPATH", "PYTHONHOME")
    }
    for name in ("tmp", "reviews", "runs"):
        (root / name).mkdir(exist_ok=True)
    env.update(
        PYTHONDONTWRITEBYTECODE="1",
        TMPDIR=str(root / "tmp"),
        GSTACK_PEER_REVIEW_DIR=str(root / "reviews"),
        GSTACK_GOAL_RUN_DIR=str(root / "runs"),
        GIT_CONFIG_NOSYSTEM="1",
        GIT_CONFIG_GLOBAL=os.devnull,
        LC_ALL="C",
    )
    return env


def script(name):
    return os.path.join(
        os.path.abspath(os.environ["GOAL_CANDIDATE"]), SCRIPTS, name
    )


def command(name, *args):
    return [sys.executable, "-B", script(name), *map(str, args)]


def run(name, *args, cwd, env, timeout=120):
    return subprocess.run(
        command(name, *args),
        cwd=cwd,
        env=env,
        capture_output=True,
        text=True,
        timeout=timeout,
    )


def diagnostic(result):
    return (
        f"exit={result.returncode}\n"
        f"stdout:\n{result.stdout}\nstderr:\n{result.stderr}"
    )


def git(repo, env, *args):
    result = subprocess.run(
        ["git", "-C", str(repo), *args],
        env=env,
        capture_output=True,
        text=True,
        timeout=30,
    )
    if result.returncode:
        raise AssertionError(diagnostic(result))
    return result.stdout.strip()


def new_repo(root, env, files):
    repo = root / "fixture"
    repo.mkdir()
    git(repo, env, "init", "-q", "-b", "main")
    git(repo, env, "config", "user.name", "Goal fixture")
    git(repo, env, "config", "user.email", "fixture@example.invalid")
    git(repo, env, "config", "commit.gpgsign", "false")
    git(repo, env, "config", "core.hooksPath", os.devnull)
    for name, content in files.items():
        path = repo / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
    git(repo, env, "add", ".")
    git(repo, env, "commit", "-q", "-m", "Fixture")
    return repo


def write_json(path, value):
    path.write_text(json.dumps(value), encoding="utf-8")


def utc_text(value):
    return value.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def snapshot(repo):
    result = {}
    for path in sorted(repo.rglob("*")):
        relative = path.relative_to(repo)
        if relative.parts[0] == ".git":
            continue
        mode = path.lstat().st_mode
        if stat.S_ISLNK(mode):
            data = os.readlink(path)
        elif stat.S_ISREG(mode):
            data = path.read_bytes()
        else:
            data = None
        result[relative.as_posix()] = (mode, data)
    return result


class Ideas(unittest.TestCase):
    def test_surviving_edit_fails_the_check(self):
        """Scenario: Given a check that passes whatever the code does, then the planted-bug check reports survived edits and exits non-zero"""
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            env = environment(root)
            repo = new_repo(
                root, env,
                {"subject.py": "def allowed(value):\n    return value < 10\n"},
            )
            args = (
                "run", "--file", "subject.py", "--lines", "2-2",
                "--timeout", "5", "--",
            )
            result = run(
                "mutate_check.py", *args,
                sys.executable, "-c", "print('check output')",
                cwd=repo, env=env,
            )
            self.assertEqual(result.returncode, 1, diagnostic(result))
            self.assertEqual(
                result.stdout.splitlines(),
                [
                    "killed 0 survived 3 invalid 0",
                    "SURVIVED subject.py:2 compare "
                    "return value < 10 -> return value >= 10",
                    "SURVIVED subject.py:2 int-plus "
                    "return value < 10 -> return value < 11",
                    "SURVIVED subject.py:2 int-minus "
                    "return value < 10 -> return value < 9",
                ],
            )

            detecting_check = (
                "from pathlib import Path; "
                "ns = {}; exec(Path('subject.py').read_text(), ns); "
                "assert [ns['allowed'](x) for x in (9, 10, 11)] "
                "== [True, False, False]"
            )
            result = run(
                "mutate_check.py", *args, sys.executable, "-c",
                detecting_check, cwd=repo, env=env,
            )
            self.assertEqual(result.returncode, 0, diagnostic(result))
            self.assertEqual(result.stdout.strip(), "killed 3 survived 0 invalid 0")

            result = run(
                "mutate_check.py", *args,
                sys.executable, "-c", "raise SystemExit(1)",
                cwd=repo, env=env,
            )
            self.assertEqual(result.returncode, 2, diagnostic(result))
            self.assertIn("baseline failed", result.stderr)

    def test_stale_status_after_covered_change(self):
        """Scenario: Given a ledger run whose covered files changed after it passed, then the status for that check is stale, and it is current again only after a later passing run at the new content"""
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            env = environment(root)
            repo = new_repo(
                root, env,
                {"src/value.py": "VALUE = 10\n", "notes.txt": "Uncovered.\n"},
            )
            check = [
                sys.executable, "-c",
                "from pathlib import Path; "
                "raise SystemExit(int(Path('fail.flag').exists()))",
            ]
            run_args = (
                "run", "--repo", repo, "--covers", "src", "--", *check
            )
            result = run("check_ledger.py", *run_args, cwd=repo, env=env)
            self.assertEqual(result.returncode, 0, diagnostic(result))

            ledger = root / "reviews" / "ledger" / "fixture" / "main.jsonl"
            rows = [json.loads(line) for line in ledger.read_text().splitlines()]
            first_id = rows[-1]["id"]
            self.assertEqual(rows[-1]["covers"], ["src"])
            file_hash = hashlib.sha256(b"VALUE = 10\n").hexdigest()
            covered_hash = hashlib.sha256(
                f"src/value.py\t{file_hash}\n".encode()
            ).hexdigest()
            self.assertEqual(rows[-1]["covers_sha256"], covered_hash)

            def status(expected, run_id):
                result = run(
                    "check_ledger.py", "status", "--repo", repo,
                    cwd=repo, env=env,
                )
                self.assertEqual(
                    result.returncode, 0 if expected == "current" else 1,
                    diagnostic(result),
                )
                lines = result.stdout.splitlines()
                self.assertEqual(len(lines), 1, diagnostic(result))
                self.assertTrue(lines[0].startswith(expected + "  .: "), lines)
                self.assertTrue(lines[0].endswith(f"  (run {run_id})"), lines)

            status("current", first_id)
            (repo / "notes.txt").write_text("Still uncovered.\n")
            status("current", first_id)

            source = repo / "src" / "value.py"
            source.write_text("VALUE = 11\n")
            status("stale", first_id)

            (repo / "fail.flag").write_text("fail\n")
            result = run("check_ledger.py", *run_args, cwd=repo, env=env)
            self.assertEqual(result.returncode, 1, diagnostic(result))
            status("stale", first_id)

            (repo / "fail.flag").unlink()
            result = run("check_ledger.py", *run_args, cwd=repo, env=env)
            self.assertEqual(result.returncode, 0, diagnostic(result))
            rows = [json.loads(line) for line in ledger.read_text().splitlines()]
            later_id = rows[-1]["id"]
            self.assertNotEqual(later_id, first_id)
            status("current", later_id)

            extra = repo / "src" / "new.py"
            extra.write_text("NEW = True\n")
            status("stale", later_id)
            extra.unlink()
            status("current", later_id)
            source.unlink()
            status("stale", later_id)
            source.write_text("VALUE = 11\n")
            status("current", later_id)

    def test_viewport_defects_named(self):
        """Scenario: Given a viewport result that has overflow, a tap target under 44 px or a console error, then the screen-size check names each one and exits non-zero"""
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            env = environment(root)
            path = root / "results.json"
            state = {
                "viewport": "390x844",
                "state": "menu-open",
                "elements": 120,
                "overflow": 2,
                "small_targets": 3,
                "small_text": 4,
                "console_errors": 1,
            }
            write_json(path, {"states": [state]})
            result = run("viewport_matrix.py", "check", path, cwd=root, env=env)
            self.assertEqual(result.returncode, 1, diagnostic(result))
            self.assertEqual(
                result.stdout.splitlines(),
                [
                    "BROKEN 390x844 menu-open overflow 2",
                    "BROKEN 390x844 menu-open console_errors 1",
                    "WEAK 390x844 menu-open small_targets 3",
                    "WEAK 390x844 menu-open small_text 4",
                ],
            )

            state.update(overflow=0, console_errors=0)
            write_json(path, {"states": [state]})
            result = run("viewport_matrix.py", "check", path, cwd=root, env=env)
            self.assertEqual(result.returncode, 0, diagnostic(result))
            self.assertEqual(
                result.stdout.splitlines(),
                [
                    "WEAK 390x844 menu-open small_targets 3",
                    "WEAK 390x844 menu-open small_text 4",
                ],
            )

            state.update(viewport="1280x800", small_targets=0)
            write_json(path, {"states": [state]})
            result = run("viewport_matrix.py", "check", path, cwd=root, env=env)
            self.assertEqual(result.returncode, 0, diagnostic(result))
            self.assertEqual(result.stdout, "")

            state.update(elements=0, small_text=0)
            write_json(path, {"states": [state]})
            result = run("viewport_matrix.py", "check", path, cwd=root, env=env)
            self.assertEqual(result.returncode, 1, diagnostic(result))
            self.assertEqual(
                result.stdout.strip(), "BROKEN 1280x800 menu-open elements 0"
            )

            write_json(path, {"states": []})
            result = run("viewport_matrix.py", "check", path, cwd=root, env=env)
            self.assertEqual(result.returncode, 2, diagnostic(result))
            self.assertIn("bad shape:", result.stderr)

    def test_no_new_item_after_wrap_up(self):
        """Scenario: Given a goal run with an end time, then at 80 percent of the time it starts no new item and writes a wrap-up line with the count of items done"""
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            env = environment(root)
            goal_id = "clock-fixture"
            repo = new_repo(
                root, env,
                {
                    f"goals/{goal_id}/GOAL.md": BRIEF,
                    f"goals/{goal_id}/PLAN.md": PLAN,
                },
            )
            git(repo, env, "update-ref", "refs/remotes/origin/main", "HEAD")
            tree = git(repo, env, "rev-parse", f"HEAD:goals/{goal_id}")
            run_dir = root / "runs" / goal_id
            (run_dir / "goal").mkdir(parents=True)
            (run_dir / "goal" / "GOAL.md").write_text(BRIEF)
            (run_dir / "goal" / "PLAN.md").write_text(PLAN)
            (run_dir / "spend.jsonl").write_text("")
            (run_dir / "ledger.jsonl").write_text("")
            test_id = "tests/test_fixture.py::Fixture.test_result"
            state = {
                "goal": goal_id,
                "tree": tree,
                "branch": f"goal/{goal_id}",
                "items": [
                    {"n": n, "title": f"Item {n}", "criteria": ["Complete item."]}
                    for n in (1, 2, 3)
                ],
                "done": [1],
                "tests": [[test_id, "outcome"]],
                "passing": [test_id],
                "max_items": 3,
                "max_rounds": 3,
                "results": [],
                "outcome": None,
                "reason": None,
                "calls": [],
                "messages": [],
                "whys": [],
                "brief_checks": {
                    str(n): {"entries": []} for n in (1, 2, 3)
                },
            }
            state_path = run_dir / "state.json"
            write_json(state_path, state)

            # Redirect the runner's Git reads to a literal fixture repository.
            # No candidate module is imported and its checkout is not modified.
            env.update(
                GIT_DIR=str(repo / ".git"),
                GIT_WORK_TREE=str(repo),
            )
            result = run("goal_run.py", "next", goal_id, cwd=repo, env=env)
            self.assertEqual(result.returncode, 0, diagnostic(result))
            decision = json.loads(result.stdout)
            self.assertEqual(decision["step"], "build")
            self.assertEqual(decision["item"]["n"], 2)
            self.assertNotIn("wrap_up", decision)

            until = utc_text(datetime.now(timezone.utc) + timedelta(days=1))
            result = run(
                "goal_clock.py", "set", goal_id, "--until", until,
                cwd=repo, env=env,
            )
            self.assertEqual(result.returncode, 0, diagnostic(result))
            clock_path = run_dir / "clock.json"
            clock_record = json.loads(clock_path.read_text())
            self.assertEqual(clock_record["until"], until)
            self.assertRegex(
                clock_record["started"],
                r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$",
            )

            for phase, elapsed, remaining in (
                ("running", 70000, 30000),
                ("wrap-up", 80000, 20000),
                ("over", 100001, -1),
            ):
                with self.subTest(phase=phase):
                    now = datetime.now(timezone.utc).replace(microsecond=0)
                    write_json(
                        clock_path,
                        {
                            "started": utc_text(now - timedelta(seconds=elapsed)),
                            "until": utc_text(now + timedelta(seconds=remaining)),
                        },
                    )
                    result = run(
                        "goal_clock.py", "state", goal_id, cwd=repo, env=env
                    )
                    self.assertEqual(result.returncode, 0, diagnostic(result))
                    self.assertEqual(result.stdout, phase + "\n")
                    before = state_path.read_bytes()
                    for _ in range(2):
                        result = run(
                            "goal_run.py", "next", goal_id, cwd=repo, env=env
                        )
                        self.assertEqual(result.returncode, 0, diagnostic(result))
                        decision = json.loads(result.stdout)
                        if phase == "running":
                            self.assertEqual(decision["step"], "build")
                            self.assertEqual(decision["item"]["n"], 2)
                            self.assertNotIn("wrap_up", decision)
                        else:
                            self.assertEqual(decision["step"], "finish")
                            self.assertNotIn("item", decision)
                            self.assertNotIn("items", decision)
                            self.assertEqual(
                                decision["wrap_up"],
                                "wrap-up: 1 of 3 items done, 2 left",
                            )
                    self.assertEqual(state_path.read_bytes(), before)

    def test_missing_property_named(self):
        """Scenario: Given a design item for logic-heavy work that leaves out one of the six properties, then the check names the missing property"""
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            env = environment(root)
            path = root / "DESIGN.md"
            design = """# Design
### A1 – Retry state machine
Properties:
State: Pending jobs have zero attempts.
Transitions: A failed attempt increments attempts.
Preconditions: Attempts must remain below three.
Postconditions: Successful jobs enter completed state.
Invariants: Completed jobs never reenter pending.
"""
            path.write_text(design, encoding="utf-8")
            result = run(
                "property_check.py", "check", path, "--items", "A1",
                cwd=root, env=env,
            )
            self.assertEqual(result.returncode, 1, diagnostic(result))
            self.assertEqual(result.stdout.splitlines(), ["MISSING A1 Liveness"])

            complete = design + "Liveness: Three failures eventually mark failure.\n"
            path.write_text(complete, encoding="utf-8")
            result = run(
                "property_check.py", "check", path, "--items", "A1",
                cwd=root, env=env,
            )
            self.assertEqual(result.returncode, 0, diagnostic(result))
            self.assertEqual(result.stdout, "")

            path.write_text(
                complete.replace(
                    "Liveness: Three failures eventually mark failure.",
                    "Liveness: TBD",
                ),
                encoding="utf-8",
            )
            result = run(
                "property_check.py", "check", path, "--items", "A1",
                cwd=root, env=env,
            )
            self.assertEqual(result.returncode, 1, diagnostic(result))
            self.assertEqual(result.stdout.splitlines(), ["VAGUE A1 Liveness"])

    def test_bakeoff_counts_only_agreeing_pairs(self):
        """Scenario: Given blind pairs judged in both orders, then a pair counts for a side only when both orders pick it, and the key's hash is written before any verdict"""
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            env = environment(root)
            directory = root / "bakeoff"
            briefs = root / "briefs.json"
            ids = [f"b{n:02d}" for n in range(10)]
            tasks = [
                {"id": identifier, "task": "Explain why the queue terminates."}
                for identifier in ids
            ]
            write_json(briefs, tasks)
            seed = 37
            init_args = (
                "init", directory, "--briefs", briefs, "--seed", str(seed)
            )
            result = run("skill_bakeoff.py", *init_args, cwd=root, env=env)
            self.assertEqual(result.returncode, 0, diagnostic(result))

            key_path = directory / "key.json"
            seal_path = directory / "key.sha256"
            key_bytes = key_path.read_bytes()
            seal_bytes = seal_path.read_bytes()
            self.assertEqual(
                seal_bytes,
                (hashlib.sha256(key_bytes).hexdigest() + "\n").encode(),
            )
            rng = random.Random(seed)
            self.assertEqual(
                json.loads(key_bytes),
                {
                    "seed": seed,
                    "first": {
                        identifier: rng.choice(["on", "off"])
                        for identifier in ids
                    },
                },
            )
            self.assertEqual(list(directory.rglob("verdict.json")), [])

            outputs = {
                "on": b"Answer with an explicit decreasing counter.\n",
                "off": b"Answer describing a queue.\n",
            }
            for identifier in ids:
                output_dir = directory / "runs" / identifier
                output_dir.mkdir(parents=True, exist_ok=True)
                for side, content in outputs.items():
                    (output_dir / f"{side}.txt").write_bytes(content)

            result = run("skill_bakeoff.py", *init_args, cwd=root, env=env)
            self.assertEqual(result.returncode, 0, diagnostic(result))
            self.assertEqual(key_path.read_bytes(), key_bytes)
            self.assertEqual(seal_path.read_bytes(), seal_bytes)
            question = (
                'Which answer does the task better? Reply with a JSON file '
                'verdict.json: {"pick": "a"|"b"|"tie", '
                '"why": "<one sentence>"}'
            )
            folders = {}
            for identifier in ids:
                pair = []
                for order in (1, 2):
                    folder = directory / "judge" / f"{identifier}-{order}"
                    pair.append(folder)
                    a = (folder / "a.txt").read_bytes()
                    b = (folder / "b.txt").read_bytes()
                    self.assertEqual({a, b}, set(outputs.values()))
                    self.assertEqual(
                        (folder / "ask.md").read_text(),
                        tasks[0]["task"] + "\n\n" + question + "\n",
                    )
                    self.assertIsNone(
                        re.search(
                            r"\b(on|off|skill|arm)\b",
                            folder.name + "\n" + (folder / "ask.md").read_text(),
                            re.IGNORECASE,
                        )
                    )
                self.assertEqual(
                    (pair[0] / "a.txt").read_bytes(),
                    (pair[1] / "b.txt").read_bytes(),
                )
                folders[identifier] = pair

            def verdict(folder, side=None, pick=None):
                if pick is None:
                    pick = (
                        "a" if (folder / "a.txt").read_bytes() == outputs[side]
                        else "b"
                    )
                write_json(
                    folder / "verdict.json",
                    {"pick": pick, "why": "The explanation is more precise."},
                )

            for identifier in ids[:6]:
                for folder in folders[identifier]:
                    verdict(folder, side="on")
            for folder in folders[ids[6]]:
                verdict(folder, side="off")
            for folder in folders[ids[7]]:
                verdict(folder, pick="a")
            verdict(folders[ids[8]][0], pick="tie")
            verdict(folders[ids[8]][1], side="on")
            verdict(folders[ids[9]][0], side="on")

            result = run(
                "skill_bakeoff.py", "score", directory, cwd=root, env=env
            )
            self.assertEqual(result.returncode, 0, diagnostic(result))
            self.assertEqual(
                result.stdout.splitlines(),
                ["on 6 off 1 tie 3", "p 0.1250", "Verdict: not shown"],
            )
            self.assertIn("incomplete b09", result.stderr)

            for side, expected in (
                ("on", ["on 10 off 0 tie 0", "p 0.0020", "Verdict: ahead"]),
                ("off", ["on 0 off 10 tie 0", "p 0.0020", "Verdict: not shown"]),
            ):
                for pair in folders.values():
                    for folder in pair:
                        verdict(folder, side=side)
                result = run(
                    "skill_bakeoff.py", "score", directory, cwd=root, env=env
                )
                self.assertEqual(result.returncode, 0, diagnostic(result))
                self.assertEqual(result.stdout.splitlines(), expected)

            refused = folders[ids[0]][0]
            write_json(
                refused / "verdict.json",
                {"pick": "a", "why": "The SKILL helped."},
            )
            result = run(
                "skill_bakeoff.py", "score", directory, cwd=root, env=env
            )
            self.assertEqual(result.returncode, 2, diagnostic(result))
            self.assertEqual(result.stdout, "")
            self.assertIn("refused: b00-1", result.stderr)
            verdict(refused, side="off")

            key_path.write_bytes(key_bytes + b"\n")
            result = run(
                "skill_bakeoff.py", "score", directory, cwd=root, env=env
            )
            self.assertEqual(result.returncode, 2, diagnostic(result))
            self.assertEqual(result.stdout, "")
            self.assertTrue(result.stderr.strip())
            key_path.write_bytes(key_bytes)

            seal_path.unlink()
            result = run(
                "skill_bakeoff.py", "score", directory, cwd=root, env=env
            )
            self.assertEqual(result.returncode, 2, diagnostic(result))
            self.assertEqual(result.stdout, "")
            self.assertIn("key.sha256", result.stderr)

    def test_mutation_never_touches_working_tree(self):
        """Scenario: A planted-bug check that edits the real working tree instead of a copy must never happen"""
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            env = environment(root)
            checker = """import json
import os
from pathlib import Path
import time

original = Path(os.environ["FIXTURE_ORIGINAL"])
source = Path("subject.py").read_bytes()
entry = {
    "cwd": str(Path.cwd().resolve()),
    "original": (original / "subject.py").read_text(),
    "mode": (original / "subject.py").stat().st_mode,
    "source": source.decode(),
}
with Path(os.environ["FIXTURE_TRACE"]).open("a") as stream:
    stream.write(json.dumps(entry) + "\\n")
Path("check-output.txt").write_text("Created by the check.\\n")
if os.environ.get("FIXTURE_PAUSE") == "1" and source != b"VALUE = 11\\n":
    Path(os.environ["FIXTURE_READY"]).write_text("ready\\n")
    time.sleep(30)
"""
            repo = new_repo(
                root, env,
                {
                    "subject.py": "VALUE = 10\n",
                    "check.py": checker,
                    ".gitignore": "ignored.txt\n",
                },
            )
            source = repo / "subject.py"
            source.write_text("VALUE = 11\n")
            source.chmod(0o751)
            (repo / "untracked.txt").write_text("Keep this untracked file.\n")
            (repo / "ignored.txt").write_text("Keep this ignored file.\n")
            before = snapshot(repo)
            trace = root / "observations.jsonl"
            ready = root / "ready"
            env.update(
                FIXTURE_ORIGINAL=str(repo),
                FIXTURE_TRACE=str(trace),
                FIXTURE_READY=str(ready),
            )
            args = (
                "run", "--file", "subject.py", "--lines", "1-1",
                "--timeout", "60", "--", sys.executable, "-B", "check.py",
            )
            result = run("mutate_check.py", *args, cwd=repo, env=env)
            self.assertEqual(snapshot(repo), before)

            # Absence is safe today. Outcome tests separately require the tool.
            missing = (
                result.returncode == 2
                and not result.stdout
                and "can't open file" in result.stderr
                and script("mutate_check.py") in result.stderr
                and "[Errno 2]" in result.stderr
            )
            if missing:
                self.assertFalse(trace.exists())
                return

            self.assertEqual(result.returncode, 1, diagnostic(result))
            entries = [
                json.loads(line) for line in trace.read_text().splitlines()
            ]
            self.assertGreaterEqual(len(entries), 3)
            self.assertEqual(entries[0]["source"], "VALUE = 11\n")
            self.assertTrue(
                any(entry["source"] != "VALUE = 11\n" for entry in entries)
            )
            for entry in entries:
                self.assertEqual(entry["original"], "VALUE = 11\n")
                self.assertEqual(entry["mode"], before["subject.py"][0])
                self.assertNotEqual(entry["cwd"], str(repo.resolve()))

            trace.unlink()
            env["FIXTURE_PAUSE"] = "1"
            process = subprocess.Popen(
                command("mutate_check.py", *args),
                cwd=repo,
                env=env,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                start_new_session=True,
            )
            try:
                deadline = time.monotonic() + 15
                while (
                    not ready.exists()
                    and process.poll() is None
                    and time.monotonic() < deadline
                ):
                    time.sleep(0.02)
                self.assertTrue(
                    ready.exists(),
                    "The interrupt fixture never reached a planted edit.",
                )
                self.assertEqual(snapshot(repo), before)
                process.send_signal(signal.SIGTERM)
                try:
                    process.communicate(timeout=5)
                except subprocess.TimeoutExpired:
                    os.killpg(process.pid, signal.SIGKILL)
                    process.communicate(timeout=5)
            finally:
                try:
                    os.killpg(process.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
                process.communicate(timeout=5)

            self.assertEqual(snapshot(repo), before)
            entries = [
                json.loads(line) for line in trace.read_text().splitlines()
            ]
            self.assertTrue(
                any(entry["source"] != "VALUE = 11\n" for entry in entries)
            )
            for entry in entries:
                self.assertEqual(entry["original"], "VALUE = 11\n")
                self.assertEqual(entry["mode"], before["subject.py"][0])
                self.assertNotEqual(entry["cwd"], str(repo.resolve()))
