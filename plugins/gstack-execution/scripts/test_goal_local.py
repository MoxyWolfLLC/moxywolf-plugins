#!/usr/bin/env python3
"""GO-010: goal mode's local checks for a repository with no onboarding."""
import os
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import goal_local as gl

BRIEF = "# g\n\n## Allowed paths\n- src/*.ts\n"


def repo(t):
    r = Path(t) / "r"
    r.mkdir()
    for c in (["init", "-q", "-b", "main"], ["config", "user.email", "t@t"], ["config", "user.name", "t"],
              ["config", "maintenance.auto", "false"], ["config", "gc.auto", "0"]):
        subprocess.run(["git", *c], cwd=r, check=True, capture_output=True)
    return r


def commit(r, files, msg="c"):
    for f, body in files.items():
        Path(r, f).parent.mkdir(parents=True, exist_ok=True)
        Path(r, f).write_text(body)
    subprocess.run(["git", "add", "-A"], cwd=r, check=True, capture_output=True)
    subprocess.run(["git", "commit", "-qm", msg], cwd=r, check=True, capture_output=True)
    return subprocess.run(["git", "rev-parse", "HEAD"], cwd=r, capture_output=True, text=True).stdout.strip()


class Local(unittest.TestCase):
    def test_envelope_without_codeowners_guards_the_gate_and_allowed_paths(self):
        with tempfile.TemporaryDirectory() as t:
            r = repo(t)
            commit(r, {"README.md": "x\n"})
            subprocess.run(["git", "switch", "-qc", "goal/g"], cwd=r, check=True)
            head = commit(r, {"src/a.ts": "1\n", ".github/workflows/x.yml": "y\n", "docs/n.md": "z\n"})
            errors, n = gl.envelope(r, "g", head, "main", BRIEF)
            self.assertEqual(n, 1)
            self.assertEqual(sorted(e.split(" ", 2)[2] for e in errors),
                             [".github/workflows/x.yml, a gate path", "docs/n.md, outside Allowed paths"])

    def test_envelope_passes_inside_allowed_paths(self):
        with tempfile.TemporaryDirectory() as t:
            r = repo(t)
            commit(r, {"README.md": "x\n"})
            subprocess.run(["git", "switch", "-qc", "goal/g"], cwd=r, check=True)
            head = commit(r, {"src/a.ts": "1\n"})
            self.assertEqual(gl.envelope(r, "g", head, "main", BRIEF), ([], 1))

    def test_manifests_are_the_install_files_only_and_refuse_a_symlink(self):
        with tempfile.TemporaryDirectory() as t:
            r = repo(t)
            commit(r, {"package.json": "{}", "apps/a/package.json": "{}", "pnpm-lock.yaml": "x", "pnpm-workspace.yaml": "x",
                       ".npmrc": "x", "src/a.ts": "1", "apps/a/index.ts": "1"})
            self.assertEqual(sorted(gl.manifests(r)), [".npmrc", "apps/a/package.json", "package.json",
                                                        "pnpm-lock.yaml", "pnpm-workspace.yaml"])
            os.symlink("/etc/passwd", Path(r, "packages/b/package.json").parent.mkdir(parents=True) or Path(r, "packages/b/package.json"))
            commit(r, {}, "link")
            with self.assertRaises(SystemExit):
                gl.manifests(r)

    def test_workspace_links_point_at_the_sandbox_copy(self):
        with tempfile.TemporaryDirectory() as t:
            r = repo(t)
            commit(r, {"package.json": "{}", "pnpm-lock.yaml": "x", "packages/u/package.json": "{}"})

            def fake(cmd, **kw):              # stands in for the networked pnpm container
                deps = Path(cmd[cmd.index("-v") + 1].split(":")[0])
                (deps / "node_modules" / "@r").mkdir(parents=True)
                os.symlink("../../packages/u", deps / "node_modules" / "@r" / "u")
                os.symlink("left-pad-real", deps / "node_modules" / "left-pad")
                (deps / "node_modules" / "left-pad-real").mkdir()
                return subprocess.CompletedProcess(cmd, 0, "", "")
            deps = gl.pnpm_deps(r, run=fake)
            self.assertEqual(os.readlink(deps / "node_modules" / "@r" / "u"), "/tmp/candidate/packages/u")
            self.assertEqual(os.readlink(deps / "node_modules" / "left-pad"), "left-pad-real")


class ReviewFixes(unittest.TestCase):
    def test_baseline_refuses_an_outcome_that_did_not_run(self):
        real = gl.check
        gl.check = lambda *a, **k: {"tests": {"t::A.o": {"kind": "outcome", "result": "not_run"},
                                              "t::A.i": {"kind": "invariant", "result": "passed"}}}
        gl.git = (lambda real_git: (lambda repo, *args: "abc\n" if args[:1] == ("rev-parse",) else ""))(gl.git)
        try:
            out = gl.baseline(Path("."), "g", "x")
        finally:
            gl.check = real
            import importlib; importlib.reload(gl)
        self.assertEqual(len(out["errors"]), 1)
        self.assertIn("not_run", out["errors"][0])

    def test_an_ordinary_codeowners_keeps_the_fixed_gate(self):
        with tempfile.TemporaryDirectory() as t:
            r = repo(t)
            commit(r, {".github/CODEOWNERS": "/docs/ @someone\n"})
            subprocess.run(["git", "switch", "-qc", "goal/g"], cwd=r, check=True)
            head = commit(r, {".github/workflows/x.yml": "y\n", "src/a.ts": "1\n"})
            errors, _ = gl.envelope(r, "g", head, "main", BRIEF)
            self.assertEqual([e.split(" ", 2)[2] for e in errors], [".github/workflows/x.yml, a gate path"])

    def test_brief_passes_a_valid_goal_in_a_repo_without_codeowners(self):
        site = gl.PLUGINS                          # an approved goal folder from this checkout, CODEOWNERS left behind
        with tempfile.TemporaryDirectory() as t:
            r = repo(t)
            import shutil
            shutil.copytree(site / "goals/vault-review-list-2", r / "goals/vault-review-list-2")
            shutil.copy(site / "DESIGN.md", r / "DESIGN.md")
            self.assertEqual(gl.main(["brief", str(r), "vault-review-list-2"]), 0)

    def test_a_failed_check_still_reports_json(self):
        with tempfile.TemporaryDirectory() as t:
            r = repo(t)
            commit(r, {"README.md": "x\n"})
            out = gl.check(r, "g", "0" * 40)
            self.assertFalse(out["passed"])
            self.assertTrue(out["error"])

    def test_the_marketplace_version_stays_put(self):
        with tempfile.TemporaryDirectory() as t:
            r = repo(t)
            commit(r, {".claude-plugin/marketplace.json": '{"version": "1.0.0"}'})
            subprocess.run(["git", "switch", "-qc", "goal/g"], cwd=r, check=True)
            head = commit(r, {".claude-plugin/marketplace.json": '{"version": "1.1.0"}'})
            brief = BRIEF + "- .claude-plugin/marketplace.json\n"
            errors, _ = gl.envelope(r, "g", head, "main", brief)
            self.assertEqual(len(errors), 1)
            self.assertIn("top-level version (1.0.0 -> 1.1.0)", errors[0])

    def test_sentinel_file_ownership_does_not_switch_the_gate_off(self):
        """review F8: CODEOWNERS owning only the three files the old check sampled."""
        with tempfile.TemporaryDirectory() as t:
            r = repo(t)
            commit(r, {".github/CODEOWNERS": "/.github/CODEOWNERS @dorianatmoxywolf\n/goals/g/GOAL.md @dorianatmoxywolf\n"
                                             "/goal-runs/g/RESULT.md @dorianatmoxywolf\n", "goals/g/GOAL.md": BRIEF})
            subprocess.run(["git", "switch", "-qc", "goal/g"], cwd=r, check=True)
            head = commit(r, {".github/workflows/x.yml": "y\n"})
            errors, _ = gl.envelope(r, "g", head, "main", BRIEF)
            self.assertEqual([e.split(" ", 2)[2] for e in errors], [".github/workflows/x.yml, a gate path"])

    def test_a_partly_gated_repository_gets_the_fixed_gate(self):
        with tempfile.TemporaryDirectory() as t:
            r = repo(t)
            commit(r, {".github/CODEOWNERS": "/goals/ @dorianatmoxywolf\n", "goals/g/GOAL.md": BRIEF})
            subprocess.run(["git", "switch", "-qc", "goal/g"], cwd=r, check=True)
            head = commit(r, {".github/workflows/x.yml": "y\n"})
            errors, _ = gl.envelope(r, "g", head, "main", BRIEF)
            self.assertEqual([e.split(" ", 2)[2] for e in errors], [".github/workflows/x.yml, a gate path"])

    def test_codeowners_at_the_root_or_in_docs_counts(self):
        for where in ("CODEOWNERS", "docs/CODEOWNERS"):
            with self.subTest(where=where), tempfile.TemporaryDirectory() as t:
                r = repo(t)
                commit(r, {where: "/src/secret.ts @someone\n"})
                subprocess.run(["git", "switch", "-qc", "goal/g"], cwd=r, check=True)
                head = commit(r, {"src/secret.ts": "1\n", "src/a.ts": "1\n"})
                errors, _ = gl.envelope(r, "g", head, "main", BRIEF)
                self.assertEqual([e.split(" ", 2)[2] for e in errors], ["src/secret.ts, a gate path"])

    def test_full_codeowners_patterns(self):
        rs = gl.co_rules("* @all\n*.ts @ts\n/src/open/ \ndocs/ @docs\n/src/**/deep.ts @deep\nlib/*.py @lib\n")
        own = lambda p: gl.co_owners(rs, p)
        self.assertEqual(own("README.md"), ["@all"])                 # catch-all
        self.assertEqual(own("a/b/c.ts"), ["@ts"])                   # unanchored, any depth
        self.assertEqual(own("src/open/x.ts"), [])                   # a later rule with no owner unowns
        self.assertEqual(own("x/docs/y.md"), ["@docs"])              # folder name at any depth
        self.assertEqual(own("src/a/b/deep.ts"), ["@deep"])          # ** in the middle
        self.assertEqual(own("lib/x.py"), ["@lib"])                  # inner slash anchors
        self.assertEqual(own("pkg/lib/x.py"), ["@all"])

    def test_a_single_level_wildcard_does_not_unown_nested_files(self):
        rs = gl.co_rules("/src/private/ @owner\n/src/*\n")
        self.assertEqual(gl.co_owners(rs, "src/private/a.ts"), ["@owner"])
        self.assertEqual(gl.co_owners(rs, "src/top.ts"), [])
        with tempfile.TemporaryDirectory() as t:
            r = repo(t)
            commit(r, {".github/CODEOWNERS": "/src/private/ @owner\n/src/*\n"})
            subprocess.run(["git", "switch", "-qc", "goal/g"], cwd=r, check=True)
            head = commit(r, {"src/private/a.ts": "1\n"})
            brief = BRIEF + "- src/private/*.ts\n"
            errors, _ = gl.envelope(r, "g", head, "main", brief)
            self.assertEqual([e.split(" ", 2)[2] for e in errors], ["src/private/a.ts, a gate path"])

    def test_a_dangling_pnpm_lock_link_is_refused(self):
        with tempfile.TemporaryDirectory() as t:
            r = repo(t)
            os.symlink("/nonexistent/lock", r / "pnpm-lock.yaml")
            with self.assertRaises(SystemExit):
                gl.deps_for(r)



class BaseBranch(unittest.TestCase):
    """GO-034.2, .3: local mode reads the goal's base from its brief."""
    def goal(self, t, base=None):
        g = Path(t) / "goal"
        g.mkdir()
        (g / "GOAL.md").write_text(BRIEF + (f"\n## Base branch\n{base}\n" if base else ""))
        return g

    def baseline_calls(self, goal_dir):
        seen = {"git": [], "check": None}
        real_check, real_git = gl.check, gl.git
        def fake_check(repo, gid, head, *a, **k):
            seen["check"] = (head, k.get("base"))
            return {"tests": {"t::A.o": {"kind": "outcome", "result": "failed"}}}
        def fake_git(repo, *args):
            seen["git"].append(args)
            return "abc\n" if args[:1] == ("rev-parse",) else ""
        gl.check, gl.git = fake_check, fake_git
        try:
            return gl.baseline(Path("."), "g", str(goal_dir)), seen
        finally:
            gl.check, gl.git = real_check, real_git

    def test_baseline_runs_against_the_briefs_base(self):
        with tempfile.TemporaryDirectory() as t:
            out, seen = self.baseline_calls(self.goal(t, "site-v2"))
        self.assertIn(("fetch", "-q", "origin", "site-v2"), seen["git"])
        self.assertIn(("rev-parse", "origin/site-v2"), seen["git"])
        self.assertEqual(seen["check"][1], "origin/site-v2")
        self.assertEqual(out["base"], "origin/site-v2")

    def test_baseline_with_no_section_runs_against_main(self):
        with tempfile.TemporaryDirectory() as t:
            out, seen = self.baseline_calls(self.goal(t))
        self.assertIn(("fetch", "-q", "origin", "main"), seen["git"])
        self.assertEqual(out["base"], "origin/main")

    def fixture(self, t):
        r = repo(t)
        commit(r, {"README.md": "x\n"})
        subprocess.run(["git", "update-ref", "refs/remotes/origin/site-v2", "HEAD"], cwd=r, check=True)
        subprocess.run(["git", "update-ref", "refs/remotes/origin/main", "HEAD"], cwd=r, check=True)
        head = commit(r, {"src/a.ts": "1\n"})
        return r, head

    def test_check_takes_the_base_from_the_goal_dir(self):
        ran = lambda *a, **k: subprocess.CompletedProcess(a, 0, '{"t::A.o": {"kind": "outcome", "result": "passed"}}\n', "")
        with tempfile.TemporaryDirectory() as t:
            r, head = self.fixture(t)
            out = gl.check(r, "g", head, goal_dir=str(self.goal(t, "site-v2")), run=ran)
        self.assertEqual(out["base"], "origin/site-v2")
        self.assertEqual(out["envelope"]["commits"], 1)

    def test_check_refuses_a_base_the_brief_did_not_name(self):
        ran = lambda *a, **k: self.fail("no goal test may run on a base the brief didn't name")
        with tempfile.TemporaryDirectory() as t:
            r, head = self.fixture(t)
            out = gl.check(r, "g", head, base="origin/main", goal_dir=str(self.goal(t, "site-v2")), run=ran)
        self.assertFalse(out["passed"])
        self.assertEqual(out["tests"], {})
        self.assertIn("--base origin/site-v2", out["error"])

    def test_check_never_runs_a_same_id_goal_from_this_checkout(self):   # review F2
        gid = sorted(d.name for d in (gl.PLUGINS / "goals").iterdir() if (d / "GOAL.md").is_file())[0]
        ran = lambda *a, **k: self.fail("no goal test may run when the base has no such goal")
        with tempfile.TemporaryDirectory() as t:
            r, head = self.fixture(t)
            out = gl.check(r, gid, head, run=ran)
        self.assertFalse(out["passed"])
        self.assertEqual(out["tests"], {})
        self.assertIn("is not on origin/main", out["error"])

    def test_check_with_no_section_honours_any_base(self):
        ran = lambda *a, **k: subprocess.CompletedProcess(a, 0, '{"t::A.o": {"kind": "outcome", "result": "passed"}}\n', "")
        with tempfile.TemporaryDirectory() as t:
            r, head = self.fixture(t)
            out = gl.check(r, "g", head, base="origin/site-v2", goal_dir=str(self.goal(t)), run=ran)
        self.assertNotIn("error", out)
        self.assertEqual(out["base"], "origin/site-v2")


LOCK = "lockfileVersion: '9.0'\n\npatchedDependencies:\n  file-type@21.3.4:\n    hash: abc\n    path: {path}\n\nimporters:\n  .: {{}}\n"


class PatchesAndPinnedBaseline(unittest.TestCase):
    """GO-035: the lockfile's patches reach the install container; a baseline can be pinned."""
    def test_lockfile_patches_reach_the_install_files(self):
        with tempfile.TemporaryDirectory() as t:
            r = repo(t)
            commit(r, {"package.json": "{}", "pnpm-lock.yaml": LOCK.format(path="patches/file-type@21.3.4.patch"),
                       "patches/file-type@21.3.4.patch": "diff\n", "patches/other.patch": "x\n"})
            self.assertEqual(sorted(gl.manifests(r)), ["package.json", "patches/file-type@21.3.4.patch", "pnpm-lock.yaml"])

    def test_a_lockfile_without_patches_copies_what_it_did(self):
        with tempfile.TemporaryDirectory() as t:
            r = repo(t)
            commit(r, {"package.json": "{}", "pnpm-lock.yaml": "lockfileVersion: '9.0'\n", "patches/x.patch": "x\n"})
            self.assertEqual(sorted(gl.manifests(r)), ["package.json", "pnpm-lock.yaml"])

    def test_a_bad_patch_path_is_refused_and_named(self):
        for path in ("/etc/passwd", "../outside.patch", "patches/untracked.patch"):
            with tempfile.TemporaryDirectory() as t:
                r = repo(t)
                commit(r, {"package.json": "{}", "pnpm-lock.yaml": LOCK.format(path=path)})
                with self.assertRaisesRegex(SystemExit, path.replace(".", r"\.")):
                    gl.manifests(r)

    def test_comments_neither_open_nor_end_the_patch_block(self):   # review F1
        lock = ("lockfileVersion: '9.0'\n\npatchedDependencies: # patches\n# dependency patches\n  a@1:\n"
                "    hash: x\n    path: patches/a.patch # the one\n\nimporters:\n  .: {}\n")
        with tempfile.TemporaryDirectory() as t:
            r = repo(t)
            commit(r, {"package.json": "{}", "pnpm-lock.yaml": lock, "patches/a.patch": "d\n"})
            self.assertIn("patches/a.patch", gl.manifests(r))

    def test_a_quoted_patch_path_keeps_its_hash(self):   # review F7
        for q in ("'", '"'):
            lock = ("patchedDependencies:\n  a@1:\n    hash: x\n"
                    f"    path: {q}patches/a #1.patch{q} # note\n")
            with tempfile.TemporaryDirectory() as t:
                r = repo(t)
                commit(r, {"package.json": "{}", "pnpm-lock.yaml": lock, "patches/a #1.patch": "d\n", "patches/a": "x\n"})
                self.assertIn("patches/a #1.patch", gl.manifests(r))
                self.assertNotIn("patches/a", gl.manifests(r))

    def test_quoted_patch_paths_are_decoded(self):   # second review F1
        for raw, name in (("'patches/a''b #1.patch'", "patches/a'b #1.patch"),
                          ('"patches/c\\"d #2.patch"', 'patches/c"d #2.patch')):
            lock = f"patchedDependencies:\n  a@1:\n    hash: x\n    path: {raw}\n"
            with tempfile.TemporaryDirectory() as t:
                r = repo(t)
                commit(r, {"package.json": "{}", "pnpm-lock.yaml": lock, name: "d\n"})
                self.assertIn(name, gl.manifests(r))

    def test_yaml_double_quoted_escapes_are_decoded(self):   # third review F1
        self.assertEqual(gl.yaml_double('"patches/\\x61\\u0062\\U00000063\\"\\\\\\/\\ .patch"'), 'patches/abc"\\/ .patch')
        self.assertEqual(gl.yaml_double('"a\\tb\\nc\\_d"'), "a\tb\nc\xa0d")
        for bad in ('"a\\qb"', '"a\\x6"', '"a\\"'):
            with self.assertRaisesRegex(SystemExit, "escape YAML doesn't define"):
                gl.yaml_double(bad)
        with tempfile.TemporaryDirectory() as t:
            r = repo(t)
            commit(r, {"package.json": "{}", "patches/a.patch": "d\n",
                       "pnpm-lock.yaml": 'patchedDependencies:\n  a@1:\n    path: "patches/\\x61.patch"\n'})
            self.assertIn("patches/a.patch", gl.manifests(r))

    def test_a_plain_path_with_a_quote_still_drops_its_comment(self):   # fourth review F1
        for name in ("patches/o'brien.patch", 'patches/say"hi.patch'):
            with tempfile.TemporaryDirectory() as t:
                r = repo(t)
                commit(r, {"package.json": "{}", name: "d\n",
                           "pnpm-lock.yaml": f"patchedDependencies:\n  a@1:\n    path: {name} # note\n"})
                self.assertIn(name, gl.manifests(r))

    def test_plain_paths_with_quotes_anywhere_and_bad_quoted_values(self):   # fifth review F1
        for name in ("patches/o-'brien.patch", "patches/x:'y.patch", 'patches/a-"b.patch'):
            with tempfile.TemporaryDirectory() as t:
                r = repo(t)
                commit(r, {"package.json": "{}", name: "d\n",
                           "pnpm-lock.yaml": f"patchedDependencies:\n  a@1:\n    path: {name} # note\n"})
                self.assertIn(name, gl.manifests(r))
        for bad in ("'patches/a.patch", "'patches/a.patch'junk", '"patches/a.patch" x'):
            with tempfile.TemporaryDirectory() as t:
                r = repo(t)
                commit(r, {"package.json": "{}", "patches/a.patch": "d\n",
                           "pnpm-lock.yaml": f"patchedDependencies:\n  a@1:\n    path: {bad}\n"})
                with self.assertRaisesRegex(SystemExit, "isn't a quoted path"):
                    gl.manifests(r)

    def test_a_dot_slash_patch_path_is_the_tracked_file(self):   # sixth review F1
        with tempfile.TemporaryDirectory() as t:
            r = repo(t)
            commit(r, {"package.json": "{}", "patches/a.patch": "d\n",
                       "pnpm-lock.yaml": LOCK.format(path="./patches//a.patch")})
            self.assertIn("patches/a.patch", gl.manifests(r))

    def test_baseline_names_a_refused_patch(self):   # review F2: through the command's entry point
        with tempfile.TemporaryDirectory() as t:
            r = repo(t)
            tip = commit(r, {"package.json": "{}", "pnpm-lock.yaml": LOCK.format(path="../outside.patch")})
            subprocess.run(["git", "update-ref", "refs/remotes/origin/main", tip], cwd=r, check=True)
            g = Path(t) / "goal"; g.mkdir(); (g / "GOAL.md").write_text(BRIEF)
            real_git = gl.git
            gl.git = lambda repo_, *args: "" if args[:1] == ("fetch",) else real_git(repo_, *args)
            try:
                out = gl.baseline(r, "g", str(g))
            finally:
                gl.git = real_git
        self.assertTrue(any("../outside.patch" in e for e in out["errors"]), out["errors"])

    def test_a_symlinked_patch_is_refused(self):
        with tempfile.TemporaryDirectory() as t:
            r = repo(t)
            Path(r, "patches").mkdir()
            os.symlink("/etc/passwd", Path(r, "patches/p.patch"))
            commit(r, {"package.json": "{}", "pnpm-lock.yaml": LOCK.format(path="patches/p.patch")})
            with self.assertRaisesRegex(SystemExit, "patches/p.patch"):
                gl.manifests(r)

    def pinned(self, t, at_ancestor):
        r = repo(t)
        before = commit(r, {"README.md": "x\n"})
        subprocess.run(["git", "switch", "-qc", "side"], cwd=r, check=True)
        side = commit(r, {"side.txt": "s\n"})
        subprocess.run(["git", "switch", "-q", "main"], cwd=r, check=True)
        tip = commit(r, {"src/a.ts": "1\n"})
        subprocess.run(["git", "update-ref", "refs/remotes/origin/main", tip], cwd=r, check=True)
        g = Path(t) / "goal"; g.mkdir(); (g / "GOAL.md").write_text(BRIEF)
        seen = []
        real_check, real_git = gl.check, gl.git
        gl.check = lambda repo_, gid, head, *a, **k: seen.append(head) or {"tests": {"t::A.o": {"kind": "outcome", "result": "failed"}}}
        gl.git = lambda repo_, *args: "" if args[:1] == ("fetch",) else real_git(repo_, *args)
        try:
            return gl.baseline(r, "g", str(g), at=before if at_ancestor else side), seen, before
        finally:
            gl.check, gl.git = real_check, real_git

    def test_a_pinned_baseline_runs_at_an_ancestor(self):
        with tempfile.TemporaryDirectory() as t:
            out, seen, before = self.pinned(t, True)
        self.assertEqual(seen, [before])
        self.assertEqual((out["at"], out["head"], out["errors"]), (before, before, []))

    def test_a_pin_off_the_base_is_refused_with_no_test_run(self):
        with tempfile.TemporaryDirectory() as t:
            with self.assertRaisesRegex(SystemExit, "not on origin/main"):
                self.pinned(t, False)

    def test_an_unpinned_baseline_reports_at_null(self):
        with tempfile.TemporaryDirectory() as t:
            r = repo(t)
            tip = commit(r, {"README.md": "x\n"})
            subprocess.run(["git", "update-ref", "refs/remotes/origin/main", tip], cwd=r, check=True)
            g = Path(t) / "goal"; g.mkdir(); (g / "GOAL.md").write_text(BRIEF)
            real_check, real_git = gl.check, gl.git
            gl.check = lambda *a, **k: {"tests": {"t::A.o": {"kind": "outcome", "result": "failed"}}}
            gl.git = lambda repo_, *args: "" if args[:1] == ("fetch",) else real_git(repo_, *args)
            try:
                out = gl.baseline(r, "g", str(g))
            finally:
                gl.check, gl.git = real_check, real_git
        self.assertIsNone(out["at"])
        self.assertEqual(out["head"], tip)


class RootPnpm(unittest.TestCase):
    """GO-036: a root pnpm workspace that pins pnpm gets it in the goal tests' container."""
    def install(self, t, package_json):
        import json as js
        r = repo(t)
        commit(r, {"package.json": package_json, "pnpm-lock.yaml": "lockfileVersion: '9.0'\n"})
        seen = []
        def fake(cmd, **k):
            seen.append(cmd)
            deps = Path(cmd[cmd.index("-v") + 1].split(":")[0])
            (deps / "node_modules").mkdir()
            if "COREPACK_HOME=/deps/.corepack" in cmd:
                (deps / ".corepack" / "v1" / "pnpm" / "10.10.0").mkdir(parents=True)
            return subprocess.CompletedProcess(cmd, 0, "", "")
        deps = gl.pnpm_deps(r, run=fake)
        return deps, seen[0]

    def test_a_pinned_root_workspace_keeps_its_pnpm(self):
        with tempfile.TemporaryDirectory() as t:
            deps, cmd = self.install(t, '{"packageManager": "pnpm@10.10.0+sha512.abc123"}')
            self.assertIn("COREPACK_HOME=/deps/.corepack", cmd)
            import json as js
            self.assertEqual(js.loads((deps / gl.gc.PNPM_MANIFEST).read_text()), {"pnpm": "10.10.0", "folders": []})

    def test_no_pin_writes_no_manifest(self):
        for pj in ("{}", '{"packageManager": "yarn@4.0.0"}'):
            with tempfile.TemporaryDirectory() as t:
                deps, cmd = self.install(t, pj)
                self.assertFalse((deps / gl.gc.PNPM_MANIFEST).exists())
                self.assertIn("COREPACK_HOME=/tmp/corepack", cmd)   # review F1: no cache kept either
                self.assertFalse((deps / ".corepack").exists())

    def test_writable_puts_the_pinned_pnpm_on_path(self):
        with tempfile.TemporaryDirectory() as t:
            deps, _ = self.install(t, '{"packageManager": "pnpm@10.10.0"}')
            cand = Path(t, "cand"); cand.mkdir(); (cand / "package.json").write_text("{}")
            tmp = Path(t, "sbx"); tmp.mkdir()
            old = os.environ.get("PATH", "")
            try:
                out = gl.gc.writable(str(cand), deps=str(deps), tmp=str(tmp))
                self.assertTrue(os.environ["PATH"].startswith(str(tmp / "bin")))
            finally:
                os.environ["PATH"] = old
            self.assertIn("corepack pnpm@10.10.0", (tmp / "bin" / "pnpm").read_text())
            self.assertTrue((Path(out) / "node_modules").is_symlink())


class ProcessLimit(unittest.TestCase):
    """GO-037: local mode runs the goal tests and the holdout with --pids-limit 1024 and --memory 4g."""
    def check_adjusted(self, base):
        out = gl.with_memory(list(base))
        self.assertEqual(out[out.index("--pids-limit") + 1], "1024")
        self.assertEqual(out[out.index("--memory") + 1], "4g")
        rest = lambda c: [x for i, x in enumerate(c) if i not in (c.index("--pids-limit") + 1, c.index("--memory") + 1)]
        self.assertEqual(rest(out), rest(list(base)))

    def test_goal_test_container(self):
        self.check_adjusted(gl.gc.sandbox_cmd("/m", "/c", "g", "/d"))

    def test_holdout_container(self):
        self.check_adjusted(gl.gc.holdout_cmd("/m", "/c", "/d"))

    def test_goal_checks_commands_keep_their_own_limits(self):
        self.assertEqual(gl.gc.sandbox_cmd("/m", "/c", "g")[gl.gc.sandbox_cmd("/m", "/c", "g").index("--pids-limit") + 1], "256")

class ImageBeforeInstall(unittest.TestCase):
    """GO-038: the sandbox image is ensured before either install; a symlinked lockfile is refused first."""
    def calls(self, r):
        seen = []
        with mock.patch.object(gl.gc, "ensure_image", lambda *a, **k: seen.append("image")), \
             mock.patch.object(gl, "pnpm_deps", lambda cand, *a, **k: seen.append("pnpm")), \
             mock.patch.object(gl.gc, "install_deps", lambda cand, *a, **k: seen.append("npm")):
            try:
                gl.deps_for(r)
            except SystemExit:
                seen.append("refused")
        return seen

    def test_image_before_the_pnpm_install(self):
        with tempfile.TemporaryDirectory() as t:
            r = repo(t)
            (r / "pnpm-lock.yaml").write_text("lockfileVersion: '9.0'\n")
            self.assertEqual(self.calls(r), ["image", "pnpm"])

    def test_image_before_the_npm_install(self):
        with tempfile.TemporaryDirectory() as t:
            self.assertEqual(self.calls(repo(t)), ["image", "npm"])

    def test_a_symlinked_lockfile_is_refused_before_any_image(self):
        with tempfile.TemporaryDirectory() as t:
            r = repo(t)
            os.symlink("/nonexistent/lock", r / "pnpm-lock.yaml")
            self.assertEqual(self.calls(r), ["refused"])


class OnBase(unittest.TestCase):
    """GO-042: a sealed test's own setup runs against the goal's base before the goal is approved."""
    def test_it_runs_the_source_on_the_briefs_base_and_leaves_no_worktree(self):
        with tempfile.TemporaryDirectory() as t:
            r = repo(t)
            commit(r, {"a.txt": "main\n"})
            subprocess.run(["git", "switch", "-qc", "next"], cwd=r, check=True)
            commit(r, {"a.txt": "next\n"})
            subprocess.run(["git", "clone", "-q", str(r), t + "/c"], check=True, capture_output=True)
            seen = []
            def run(cmd, **kw):
                tree = next(a for a in cmd if a.endswith(":/candidate:ro")).split(":")[0]
                seen.append((Path(tree, "a.txt").read_text(), Path(tree, ".git").exists(), kw["input"]))
                return subprocess.CompletedProcess(cmd, 0, 'noise\n{"result": "failed", "detail": "d"}\n', "")
            with mock.patch.object(gl, "deps_for", lambda c: None):
                out = gl.on_base(Path(t, "c"), "## Base branch\nnext\n", "SOURCE", run=run)
                silent = gl.on_base(Path(t, "c"), "", "SOURCE", run=lambda cmd, **kw: subprocess.CompletedProcess(cmd, 1, "", "boom"))
            self.assertEqual(out, {"result": "failed", "detail": "d"})
            self.assertEqual(seen, [("next\n", False, "SOURCE")])
            self.assertEqual(silent, {"result": "did_not_report", "detail": "boom"})
            trees = subprocess.run(["git", "worktree", "list"], cwd=t + "/c", capture_output=True, text=True).stdout
            self.assertEqual(len(trees.splitlines()), 1)


if __name__ == "__main__":
    unittest.main()
