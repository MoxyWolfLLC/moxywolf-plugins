# drafted-by: gpt/gpt-6-astra
import os
import stat
import subprocess
import sys
import tempfile
import unittest
from contextlib import contextmanager
from pathlib import Path
from types import SimpleNamespace


CENSUS = "plugins/project-init/scripts/clone_census.py"
SAFE_PUSH = "plugins/gstack-execution/scripts/safe_push.py"
MIRROR = "plugins/gstack-execution/scripts/mirror_design.py"
AGENT_TOKEN = "plugins/gstack-execution/scripts/agent_token.py"


def _git(env, cwd, *args):
    result = subprocess.run(
        ["git", *map(str, args)],
        cwd=str(cwd),
        env=env,
        capture_output=True,
        text=True,
        timeout=120,
    )
    if result.returncode:
        raise AssertionError(
            "Fixture git command failed: {!r}\nstdout:\n{}\nstderr:\n{}".format(
                args, result.stdout, result.stderr
            )
        )
    return result.stdout


def _candidate(env, script, *args):
    return subprocess.run(
        [sys.executable, script, *map(str, args)],
        cwd=os.environ["GOAL_CANDIDATE"],
        env=env,
        capture_output=True,
        text=True,
        timeout=120,
    )


def _diagnostic(result):
    return "exit={}\nstdout:\n{}\nstderr:\n{}".format(
        result.returncode, result.stdout, result.stderr
    )


def _write(path, content):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")


def _snapshot(root):
    """Record external fixture contents, including indexes, refs and reflogs."""
    result = {}

    def visit(path):
        info = path.lstat()
        relative = path.relative_to(root).as_posix()
        mode = stat.S_IMODE(info.st_mode)
        if stat.S_ISLNK(info.st_mode):
            result[relative] = ("symlink", mode, os.readlink(path))
        elif stat.S_ISDIR(info.st_mode):
            result[relative] = ("directory", mode)
            for child in sorted(path.iterdir()):
                visit(child)
        else:
            result[relative] = (
                "file",
                mode,
                info.st_mtime_ns,
                path.read_bytes(),
            )

    visit(root)
    return result


def _census_args(fixture):
    args = []
    for root in fixture.roots:
        args.extend(["--root", str(root)])
    return args


def _duplicate_line(fixture):
    normalized = str(fixture.origin)
    if normalized.endswith("/"):
        normalized = normalized[:-1]
    if normalized.endswith(".git"):
        normalized = normalized[:-4]
    return "duplicate {} {}".format(
        normalized, " ".join(sorted(map(str, fixture.clones)))
    )


@contextmanager
def _fixture():
    with tempfile.TemporaryDirectory(prefix="no-stranded-work-") as temporary:
        base = Path(temporary).resolve()
        home = base / "home"
        home.mkdir()
        env = {
            key: value
            for key, value in os.environ.items()
            if not key.startswith("GIT_")
        }
        env.update(
            {
                "HOME": str(home),
                "XDG_CONFIG_HOME": str(home / ".config"),
                "GIT_CONFIG_NOSYSTEM": "1",
                "GIT_CONFIG_GLOBAL": os.devnull,
                "GIT_TERMINAL_PROMPT": "0",
                "GIT_OPTIONAL_LOCKS": "0",
                "GIT_AUTHOR_NAME": "Goal Test",
                "GIT_AUTHOR_EMAIL": "goal-test@example.invalid",
                "GIT_COMMITTER_NAME": "Goal Test",
                "GIT_COMMITTER_EMAIL": "goal-test@example.invalid",
                "LC_ALL": "C",
                "TZ": "UTC",
            }
        )
        origin = base / "origin.git"
        seed = base / "seed"
        _git(env, base, "init", "--bare", "--initial-branch=main", origin)
        _git(env, base, "init", "--initial-branch=main", seed)
        for name, content in {
            ".gitignore": "ignored/\n",
            "cki/DESIGN-cki.md": "Original mirror\n",
            "cki/tracked.txt": "Original project work\n",
            "cki/remove me.txt": "Keep this file\n",
            "cki2/outside.txt": "Other project\n",
            "notes/staged.txt": "Original staged fixture\n",
            "notes/unstaged.txt": "Original unstaged fixture\n",
        }.items():
            _write(seed / name, content)
        _git(env, seed, "add", "--all")
        _git(env, seed, "commit", "-m", "Initial fixture")
        _git(env, seed, "remote", "add", "origin", origin)
        _git(env, seed, "push", "-u", "origin", "main")

        roots = [base / "GitHub", base / "Drive GitHub"]
        clones = []
        for root in roots:
            root.mkdir()
            clone = root / "Projects"
            _git(env, base, "clone", origin, clone)
            clones.append(clone)

        yield SimpleNamespace(
            base=base,
            env=env,
            origin=origin,
            roots=roots,
            clones=clones,
        )


class NoStrandedWork(unittest.TestCase):
    def test_census_names_stranded_file_with_its_clone_and_exits_3(self):
        """Scenario: Given a file under the folder passed to `clone_census.py --folder` is modified or untracked in either of two clones, then `clone_census.py --strict` prints the file with the clone that holds it and exits 3"""
        with _fixture() as fixture:
            first, second = fixture.clones
            _write(first / "cki/DESIGN-cki.md", "Uncommitted Drive mirror\n")
            _write(second / "cki/UCF extraction 01.txt", "Untracked extraction\n")
            for clone in fixture.clones:
                _write(clone / "cki2/outside.txt", "Unrelated modification\n")
                _write(clone / "cki2/untracked.txt", "Unrelated scratch\n")

            expected = [
                "stranded {} branch=main ahead=0 behind=0 modified=1 untracked=0".format(
                    first
                ),
                "   M cki/DESIGN-cki.md",
                "stranded {} branch=main ahead=0 behind=0 modified=0 untracked=1".format(
                    second
                ),
                "  ?? cki/UCF extraction 01.txt",
                _duplicate_line(fixture),
            ]
            for folder in ("cki", "./cki/"):
                with self.subTest(folder=folder):
                    result = _candidate(
                        fixture.env,
                        CENSUS,
                        *_census_args(fixture),
                        "--folder",
                        folder,
                        "--strict",
                    )
                    self.assertEqual(result.returncode, 3, _diagnostic(result))
                    self.assertEqual(result.stdout.splitlines(), expected)
                    self.assertEqual(result.stderr, "")

    def test_census_repeats_repo_sync_problem_lines(self):
        """Scenario: Given a repo-sync status file holding `DIRTY`, `FF-FAIL`, `UNPUSHED` or `DIVERGED` lines, then `clone_census.py --status-file` prints each of those lines prefixed `repo-sync: `"""
        with _fixture() as fixture:
            problems = [
                "DIRTY /Drive GitHub/Projects: cki/DESIGN-cki.md",
                "FF-FAIL /GitHub/Projects: local changes would be overwritten",
                "UNPUSHED /GitHub/Projects: 2 commits",
                "DIVERGED /Drive GitHub/Projects: ahead=1 behind=2",
                "FETCH-FAIL /GitHub/Projects: remote unavailable",
                "DIRTY /GitHub/Projects: cki/UCF extraction 01.txt",
            ]
            status_file = fixture.base / "repo-sync status.txt"
            _write(
                status_file,
                "OK /GitHub/Elsewhere\n"
                + problems[0]
                + "\nINFO ignored\n"
                + "\n".join(problems[1:])
                + "\n  DIRTY not a prefix match\n",
            )
            result = _candidate(
                fixture.env,
                CENSUS,
                *_census_args(fixture),
                "--status-file",
                status_file,
                "--strict",
            )
            self.assertEqual(result.returncode, 0, _diagnostic(result))
            expected = [
                "clean {} branch=main ahead=0 behind=0".format(clone)
                for clone in fixture.clones
            ]
            expected.append(_duplicate_line(fixture))
            expected.extend("repo-sync: " + line for line in problems)
            self.assertEqual(result.stdout.splitlines(), expected)
            self.assertEqual(result.stderr, "")

    def test_census_names_both_clones_of_one_origin(self):
        """Scenario: Given the same repository cloned under two roots passed with `--root`, then `clone_census.py` prints one `duplicate` line naming both clones"""
        with _fixture() as fixture:
            _git(
                fixture.env,
                fixture.clones[1],
                "remote",
                "set-url",
                "origin",
                str(fixture.origin) + "/",
            )
            result = _candidate(
                fixture.env, CENSUS, *_census_args(fixture)
            )
            self.assertEqual(result.returncode, 0, _diagnostic(result))
            duplicates = [
                line
                for line in result.stdout.splitlines()
                if line.startswith("duplicate ")
            ]
            self.assertEqual(duplicates, [_duplicate_line(fixture)])
            for clone in fixture.clones:
                self.assertIn(
                    "clean {} branch=main ahead=0 behind=0".format(clone),
                    result.stdout.splitlines(),
                )

    def test_safe_push_refuses_a_range_that_deletes_a_file(self):
        """Scenario: Given a commit range that deletes a file, then `safe_push.py` exits 5, names the deleted file on stderr and pushes nothing"""
        with _fixture() as fixture:
            clone = fixture.clones[0]
            _git(fixture.env, clone, "rm", "--", "cki/remove me.txt")
            _write(clone / "cki/tracked.txt", "Allowed project edit\n")
            _write(clone / "notes/outside.txt", "Outside allowed project\n")
            _git(fixture.env, clone, "add", "--all")
            _git(fixture.env, clone, "commit", "-m", "Delete and edit files")
            remote_before = _snapshot(fixture.origin)
            clone_before = _snapshot(clone)

            for allowed, offenders in (
                ("*", ["D cki/remove me.txt"]),
                (
                    "cki/*",
                    ["D cki/remove me.txt", "A notes/outside.txt"],
                ),
            ):
                with self.subTest(allowed=allowed):
                    result = _candidate(
                        fixture.env,
                        SAFE_PUSH,
                        "--repo",
                        clone / "cki",
                        "--base",
                        "origin/main",
                        "--allow-path",
                        allowed,
                        "--",
                        "origin",
                        "HEAD:main",
                    )
                    self.assertEqual(result.returncode, 5, _diagnostic(result))
                    self.assertEqual(result.stderr.splitlines(), offenders)
                    self.assertEqual(_snapshot(fixture.origin), remote_before)
                    self.assertEqual(_snapshot(clone), clone_before)

            accepted = _candidate(
                fixture.env,
                SAFE_PUSH,
                "--repo",
                clone,
                "--base",
                "origin/main",
                "--allow-path",
                "*",
                "--allow-delete",
                "--dry-run",
                "--",
                "origin",
                "HEAD:main",
            )
            self.assertEqual(accepted.returncode, 0, _diagnostic(accepted))
            self.assertEqual(
                accepted.stdout.splitlines(),
                [
                    "D cki/remove me.txt",
                    "M cki/tracked.txt",
                    "A notes/outside.txt",
                    "would push",
                ],
            )
            self.assertEqual(_snapshot(fixture.origin), remote_before)
            self.assertEqual(_snapshot(clone), clone_before)

    def test_mirror_commits_only_the_mirror_and_pulls_back(self):
        """Scenario: Given a workspace clone with a local bare remote, then `mirror_design.py --push-with git` commits only the mirror file, the remote holds that commit, and the clone ends clean and level with the remote"""
        for unrelated_changes in (False, True):
            with self.subTest(unrelated_changes=unrelated_changes):
                with _fixture() as fixture:
                    clone = fixture.clones[0]
                    source = fixture.base / "DESIGN.md"
                    content = "# Design\n\nMirror this exact content.\n"
                    _write(source, content)
                    destination = "cki/DESIGN-cki.md"
                    before_head = _git(
                        fixture.env, clone, "rev-parse", "HEAD"
                    ).strip()

                    if unrelated_changes:
                        _write(
                            clone / "notes/staged.txt",
                            "Preserve the staged version\n",
                        )
                        _git(
                            fixture.env, clone, "add", "--", "notes/staged.txt"
                        )
                        _write(
                            clone / "notes/staged.txt",
                            "Preserve a different working version\n",
                        )
                        _write(
                            clone / "notes/unstaged.txt",
                            "Preserve unstaged work\n",
                        )
                        _write(
                            clone / "notes/untracked.txt",
                            "Preserve untracked work\n",
                        )

                    status_before = _git(
                        fixture.env,
                        clone,
                        "status",
                        "--porcelain=v1",
                        "-z",
                        "--untracked-files=all",
                    )
                    notes_before = _snapshot(clone / "notes")
                    staged_before = _git(
                        fixture.env, clone, "show", ":notes/staged.txt"
                    )

                    result = _candidate(
                        fixture.env,
                        MIRROR,
                        "--source",
                        source,
                        "--clone",
                        clone,
                        "--dest",
                        destination,
                        "--push-with",
                        "git",
                    )
                    self.assertEqual(result.returncode, 0, _diagnostic(result))
                    head = _git(
                        fixture.env, clone, "rev-parse", "HEAD"
                    ).strip()
                    self.assertNotEqual(head, before_head)
                    self.assertEqual(
                        _git(fixture.env, clone, "rev-parse", "HEAD^").strip(),
                        before_head,
                    )
                    self.assertEqual(
                        _git(
                            fixture.env,
                            clone,
                            "diff-tree",
                            "--no-commit-id",
                            "--name-only",
                            "-r",
                            "-z",
                            "HEAD",
                        ),
                        destination + "\0",
                    )
                    self.assertEqual(
                        _git(
                            fixture.env,
                            fixture.origin,
                            "rev-parse",
                            "refs/heads/main",
                        ).strip(),
                        head,
                    )
                    self.assertEqual(
                        _git(
                            fixture.env,
                            fixture.origin,
                            "show",
                            "refs/heads/main:" + destination,
                        ),
                        content,
                    )
                    self.assertEqual(
                        (clone / destination).read_bytes(),
                        content.encode("utf-8"),
                    )
                    self.assertEqual(
                        _git(
                            fixture.env,
                            clone,
                            "rev-parse",
                            "refs/remotes/origin/main",
                        ).strip(),
                        head,
                    )
                    self.assertEqual(
                        _git(
                            fixture.env,
                            clone,
                            "rev-list",
                            "--left-right",
                            "--count",
                            "HEAD...@{upstream}",
                        ).split(),
                        ["0", "0"],
                    )
                    self.assertEqual(
                        _git(
                            fixture.env,
                            clone,
                            "status",
                            "--porcelain=v1",
                            "-z",
                            "--untracked-files=all",
                        ),
                        status_before,
                    )
                    self.assertEqual(_snapshot(clone / "notes"), notes_before)
                    self.assertEqual(
                        _git(
                            fixture.env, clone, "show", ":notes/staged.txt"
                        ),
                        staged_before,
                    )
                    if not unrelated_changes:
                        self.assertEqual(status_before, "")

    def test_census_leaves_every_clone_unchanged(self):
        """Scenario: `clone_census.py` stashing, resetting, deleting, committing or overwriting anything in a clone it examines must never happen"""
        with _fixture() as fixture:
            for number, clone in enumerate(fixture.clones):
                _write(clone / "cki/tracked.txt", "Existing stash content\n")
                _git(
                    fixture.env,
                    clone,
                    "stash",
                    "push",
                    "-m",
                    "Existing user stash",
                )
                _write(
                    clone / "cki/tracked.txt",
                    "Staged work in clone {}\n".format(number),
                )
                _git(fixture.env, clone, "add", "--", "cki/tracked.txt")
                _write(
                    clone / "cki/tracked.txt",
                    "Unstaged work over staged work {}\n".format(number),
                )
                _git(fixture.env, clone, "rm", "--", "cki/remove me.txt")
                _write(clone / "cki/untracked.txt", "Do not lose this\n")
                _write(clone / "ignored/private.txt", "Ignored work\n")
                _write(clone / "notes/unstaged.txt", "Outside folder work\n")

            before = {
                str(clone): _snapshot(clone) for clone in fixture.clones
            }
            remote_before = _snapshot(fixture.origin)
            result = _candidate(
                fixture.env,
                CENSUS,
                *_census_args(fixture),
                "--folder",
                "cki",
                "--strict",
            )
            self.assertEqual(result.returncode, 3, _diagnostic(result))
            for clone in fixture.clones:
                self.assertIn("stranded {} ".format(clone), result.stdout)
                self.assertEqual(_snapshot(clone), before[str(clone)])
            self.assertEqual(_snapshot(fixture.origin), remote_before)

    def test_census_reports_clean_clones_clean_and_exits_0(self):
        """Scenario: A clean clone being reported as anything but clean, or `clone_census.py --strict` exiting non-zero on clean clones, must never happen"""
        with _fixture() as fixture:
            expected = [
                "clean {} branch=main ahead=0 behind=0".format(clone)
                for clone in fixture.clones
            ] + [_duplicate_line(fixture)]
            result = _candidate(
                fixture.env,
                CENSUS,
                *_census_args(fixture),
                "--strict",
            )
            self.assertEqual(result.returncode, 0, _diagnostic(result))
            self.assertEqual(result.stdout.splitlines(), expected)
            self.assertEqual(result.stderr, "")

            for clone in fixture.clones:
                _write(clone / "cki2/outside.txt", "Unrelated tracked edit\n")
                _write(clone / "cki2/scratch.txt", "Unrelated untracked file\n")
                _write(clone / "notes/new.txt", "Other project work\n")
            scoped = _candidate(
                fixture.env,
                CENSUS,
                *_census_args(fixture),
                "--folder",
                "cki",
                "--strict",
            )
            self.assertEqual(scoped.returncode, 0, _diagnostic(scoped))
            self.assertEqual(scoped.stdout.splitlines(), expected)
            self.assertEqual(scoped.stderr, "")

    def test_agent_token_selftest_still_passes(self):
        """Scenario: `agent_token.py --selftest` failing must never happen"""
        result = _candidate(os.environ.copy(), AGENT_TOKEN, "--selftest")
        self.assertEqual(result.returncode, 0, _diagnostic(result))


if __name__ == "__main__":
    unittest.main()
