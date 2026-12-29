#!/usr/bin/env python3
"""GO-010: goal mode in any repository, with no onboarding.

A repository that hasn't been set up for goal mode (no goal workflows, gate CODEOWNERS or rulesets)
still runs a goal. The checks GitHub runs in CI for an onboarded repository run here instead, on the
Release Owner's Mac, in the same containers, with the verdict scripts from THIS moxywolf-plugins
checkout and never from the repository under test. Dorian's approvals of the goal pull request and of
the final pull request are the gates; GitHub enforces nothing extra in such a repository.

  goal_local.py check <repo-dir> <goal-id> <head> [--holdout <file>] [--base <ref>] [--goal-dir <dir>]
      every goal test, then (with --holdout) the holdout, against <head> of <repo-dir>, plus the
      envelope over <base>..<head>. The goal folder is read from <base>, where the approved goal PR put
      it, or from --goal-dir before that PR merges. <base> defaults to origin/<the brief's Base branch>
      with --goal-dir and to origin/main without it (GO-034). A brief that names a base other than
      <base> is refused with no test run. Prints one JSON object and exits 0 only when every goal test,
      the holdout when given, and the envelope passed; 1 otherwise.
  goal_local.py baseline <repo-dir> <goal-id> --goal-dir <dir> [--at <commit>]
      the goal tests against origin/<the brief's Base branch, main when it names none> before any
      work: every invariant must pass and every outcome test must fail, or the tests can't show the
      goal happened. Exit 0 when that holds. --at pins it to a commit on that base's history, from
      before work that already landed there (GO-035).
  goal_local.py brief <repo-dir> <goal-id>
      goal_brief.py check on <repo-dir>/goals/<goal-id>/, with that repository's DESIGN.md and CODEOWNERS.
  Exit 2 on bad arguments.

Run it from a moxywolf-plugins checkout. Stdlib plus Docker.
"""
import hashlib
import json
import os
import posixpath
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import goal_brief as gb  # noqa: E402
import goal_checks as gc  # noqa: E402
import goal_envelope as ge  # noqa: E402

PLUGINS = Path(__file__).resolve().parents[3]
MEMORY = "4g"   # ponytail: a monorepo typecheck needs more than goal-tests' 1g; raise it here if one OOMs
PIDS = "1024"   # GO-037: a Next.js dev compile, Chromium and PostgreSQL together pass 256; still bounded


def git(repo, *args):
    return subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True, check=True).stdout


def manifests(cand):
    """The files that say what a pnpm workspace installs: every tracked package.json, the lockfile,
    the workspace file and .npmrc. Nothing else reaches the networked install container."""
    names = git(cand, "ls-files", "-z").split("\0")
    keep = [n for n in names if n and (n.endswith("/package.json") or n in
            ("package.json", "pnpm-lock.yaml", "pnpm-workspace.yaml", ".npmrc"))]
    for n in keep:
        if Path(cand, n).is_symlink():
            raise SystemExit(f"refused: {n} in the candidate is a symlink; the install takes regular files only")
    tracked = set(names)
    for n in lock_patches(cand):                 # GO-035: a frozen install reads these too
        rel = posixpath.normpath(n) if n and not n.startswith("/") and ".." not in n.split("/") else None
        if rel is None or rel not in tracked or Path(cand, rel).is_symlink():
            raise SystemExit(f"refused: the lockfile's patch {n} must be a tracked regular file inside the repository")
        keep.append(rel)                         # review: ./patches/a.patch is patches/a.patch
    return keep


def path_value(v, line):
    """The YAML scalar at the start of v, with any comment after it dropped. A value that starts with a quote
    runs to its closing quote ('' and backslash escapes inside); any other value is plain and ends at the
    first # that follows whitespace. Quotes inside a plain value are ordinary characters (GO-035 reviews)."""
    if v[:1] in ("'", '"'):
        q, j, n = v[0], 1, len(v)
        while j < n:
            if q == "'" and v[j] == "'" and v[j + 1:j + 2] == "'":
                j += 2
            elif q == '"' and v[j] == "\\":
                j += 2
            elif v[j] == q:
                break
            else:
                j += 1
        rest = v[j + 1:]
        if j >= n or (rest.strip() and not re.match(r"\s+#", rest)):
            raise SystemExit(f"refused: the lockfile line {line.strip()!r} isn't a quoted path this reader decodes")
        return v[1:j].replace("''", "'") if q == "'" else yaml_double(v[:j + 1])
    m = re.search(r"\s#", v)
    return (v[:m.start()] if m else v).rstrip()


YAML_ESCAPES = {"0": "\0", "a": "\a", "b": "\b", "t": "\t", "\t": "\t", "n": "\n", "v": "\v", "f": "\f",
                "r": "\r", "e": "\x1b", " ": " ", '"': '"', "/": "/", "\\": "\\", "N": "\x85",
                "_": "\xa0", "L": "\u2028", "P": "\u2029"}
YAML_HEX = {"x": 2, "u": 4, "U": 8}


def yaml_double(value):
    """YAML 1.2's double-quoted scalar, its complete escape table (second review F1); anything else refuses."""
    body, out, i = value[1:-1], [], 0
    while i < len(body):
        ch = body[i]
        if ch != "\\":
            out.append(ch)
            i += 1
            continue
        nxt = body[i + 1:i + 2]
        if nxt in YAML_ESCAPES:
            out.append(YAML_ESCAPES[nxt])
            i += 2
        elif nxt in YAML_HEX and len(digits := body[i + 2:i + 2 + YAML_HEX[nxt]]) == YAML_HEX[nxt] \
                and all(c in "0123456789abcdefABCDEF" for c in digits):
            out.append(chr(int(digits, 16)))
            i += 2 + YAML_HEX[nxt]
        else:
            raise SystemExit(f"refused: the lockfile's patch path {value} has an escape YAML doesn't define")
    return "".join(out)


def lock_patches(cand):
    """GO-035: each `path:` under pnpm-lock.yaml's top-level `patchedDependencies:` block."""
    lock = Path(cand, "pnpm-lock.yaml")
    if not lock.is_file() or lock.is_symlink():
        return []
    out, inside = [], False
    for line in lock.read_text().splitlines():
        s = line.strip()
        if not s or s.startswith("#"):          # a comment line neither opens nor ends the block
            continue
        if not line[0].isspace():
            inside = re.fullmatch(r"patchedDependencies:\s*(#.*)?", line.rstrip()) is not None
        elif inside and s.startswith("path:"):
            out.append(path_value(s[len("path:"):].lstrip(), line))
    return out


def pnpm_deps(cand, run=subprocess.run):
    """A pnpm workspace's dependencies, installed hoisted (one flat node_modules, like npm's) from its
    manifests only, scripts off. Workspace packages link to each other through node_modules; those links
    are re-pointed at /tmp/candidate, where goal_checks.writable puts the candidate's copy in the sandbox."""
    deps = Path(tempfile.mkdtemp(prefix="goal-deps-"))
    for n in manifests(cand):
        Path(deps, n).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(Path(cand, n), Path(deps, n), follow_symlinks=False)
    for d in [deps, *[p for p in deps.rglob("*") if p.is_dir()]]:
        os.chmod(d, 0o777)                 # the container runs as uid 65534
    try:                                         # GO-036 review F1: decided before the install
        pin = json.loads(Path(cand, "package.json").read_text()).get("packageManager") or ""
    except (OSError, ValueError, AttributeError):
        pin = ""
    pinned = gc.PNPM_PIN.fullmatch(pin) if isinstance(pin, str) else None
    home = "/deps/.corepack" if pinned else "/tmp/corepack"   # only a pinned pnpm is kept in the deps folder
    r = run(["docker", "run", "--rm", "--read-only", "--tmpfs", "/tmp", "--cap-drop", "ALL",
             "--security-opt", "no-new-privileges", "--user", "65534:65534", "--pids-limit", "512",
             "--memory", MEMORY, "-e", "HOME=/tmp", "-e", f"COREPACK_HOME={home}", "-w", "/deps",
             "-v", f"{deps.resolve()}:/deps", gc.IMAGE,
             "corepack", "pnpm", "install", "--frozen-lockfile", "--ignore-scripts",
             "--config.node-linker=hoisted", "--store-dir", "/tmp/store"],
            capture_output=True, text=True, timeout=1800)
    if r.returncode != 0:
        raise SystemExit(f"pnpm install failed in the install container: {(r.stderr or r.stdout)[-1500:]}")
    if pinned:                                   # GO-036: the pinned pnpm reaches the goal tests' container
        (deps / gc.PNPM_MANIFEST).write_text(json.dumps({"pnpm": pinned.group(1), "folders": []}))
    nm = (deps / "node_modules").resolve()
    for link in [p for p in nm.rglob("*") if p.is_symlink()]:
        target = (link.parent / os.readlink(link)).resolve()
        if target.is_relative_to(deps.resolve()) and not target.is_relative_to(nm):
            link.unlink()
            link.symlink_to(Path("/tmp/candidate") / target.relative_to(deps.resolve()))
    return deps


def deps_for(cand):
    lock = Path(cand, "pnpm-lock.yaml")
    if lock.is_symlink():             # review F5: a link, dangling or not, never picks the installer
        raise SystemExit("refused: pnpm-lock.yaml in the candidate is a symlink; the install takes regular files only")
    gc.ensure_image()                 # GO-038: both installs run in the sandbox image, so build it first
    if lock.is_file():
        return pnpm_deps(cand)
    return gc.install_deps(cand)


def with_memory(cmd):
    """Local mode's container limits: MEMORY, and (GO-037) PIDS processes and threads."""
    cmd = list(cmd)
    cmd[cmd.index("--memory") + 1] = MEMORY
    cmd[cmd.index("--pids-limit") + 1] = PIDS
    return cmd


CODEOWNERS_AT = (".github/CODEOWNERS", "CODEOWNERS", "docs/CODEOWNERS")   # GitHub's own precedence


def codeowners_text(read):
    """The first CODEOWNERS file GitHub would use (review F1), via read(path) -> text or None."""
    return next((t for t in (read(p) for p in CODEOWNERS_AT) if t), "")


def co_rules(text):
    """[(regex, owners)] in file order. Full CODEOWNERS pattern syntax (review F2): * and ** anywhere,
    ?, a pattern with no inner slash matches at any depth, a leading / anchors it, a trailing / means
    everything under that folder, a literal name also covers what's inside it, and a wildcard last
    segment stays at its own level."""
    out = []
    for line in text.splitlines():
        line = line.split("#", 1)[0].strip()
        if not line:
            continue
        pat, *owners = line.split()
        anchored = pat.startswith("/") or "/" in pat.strip("/")
        body, folder = pat.strip("/"), pat.endswith("/")
        rx, i = "", 0
        while i < len(body):
            if body.startswith("**/", i):
                rx, i = rx + "(?:.*/)?", i + 3
            elif body.startswith("**", i):
                rx, i = rx + ".*", i + 2
            elif body[i] == "*":
                rx, i = rx + "[^/]*", i + 1
            elif body[i] == "?":
                rx, i = rx + "[^/]", i + 1
            else:
                rx, i = rx + re.escape(body[i]), i + 1
        # review F2: a last segment with a wildcard (`/src/*`, `*.ts`) matches at that level only; a
        # literal last segment may name a folder, so it also covers what's inside (GitHub's semantics)
        tail = "/.*" if folder else ("" if "*" in body.rsplit("/", 1)[-1] else "(?:/.*)?")
        rx = ("" if anchored else "(?:.*/)?") + rx + tail
        out.append((re.compile("^" + rx + "$"), owners))
    return out


def co_owners(rules, path):
    """The owners of path: the last matching rule wins, and a rule with no owners unowns it."""
    found = []
    for rx, owners in rules:
        if rx.match(path):
            found = owners
    return found


GATED = (".github/", "goals/", "goal-runs/")   # always the gate in local mode, whatever CODEOWNERS says
LOCAL_CODEOWNERS = "".join(f"/{g} @dorianatmoxywolf\n" for g in GATED)


def envelope(repo, gid, head, base, brief_text):
    """Files the goal changed outside its Allowed paths, or on the gate: .github/, goals/ and goal-runs/
    always, plus any path the repository's own CODEOWNERS assigns an owner. One rule for every
    repository (review F2, F7, F8): no attempt to judge whether a CODEOWNERS file already guards the
    gate, so no partial CODEOWNERS can switch the fixed gate off. Local mode has no finalize commit (the
    holdout runs from the Mac and is never committed), so goal_envelope's finalize exception has nothing
    to apply to; its marketplace rule is kept below."""
    rs = co_rules(codeowners_text(lambda p: ge.at(repo, base, p)))
    errors = []
    allowed = [g.strip("`") for g in ge.bullet_lines("Allowed paths", ge.sections(brief_text).get("Allowed paths", ""), errors)]
    if not allowed:
        return errors + ["the brief lists no Allowed paths"], 0
    commits = ge.goal_commits(repo, base, head)
    if any(ge.MARKETPLACE in files for _, files in commits):
        top = lambda ref: (json.loads(ge.at(repo, ref, ge.MARKETPLACE) or "{}") or {}).get("version")
        fork = git(repo, "merge-base", base, head).strip()
        if top(head) != top(fork):
            errors.append(f"the goal changes {ge.MARKETPLACE}'s top-level version ({top(fork)} -> {top(head)}); it moves "
                          f"only in the release bump after the goal merges (GO-004.1)")
    for sha, files in commits:
        for f in files:
            if f.startswith(GATED) or co_owners(rs, f):
                errors.append(f"{sha[:12]} changes {f}, a gate path")
            elif not any(ge.path_in(g, f) for g in allowed):
                errors.append(f"{sha[:12]} changes {f}, outside Allowed paths")
    return errors, len(commits)


def check(repo, gid, head, holdout_file=None, base=None, run=subprocess.run, goal_dir=None):
    """Never raises for an operational failure (review F4): it lands in the JSON as `error`, not passed."""
    try:
        return _check(repo, gid, head, holdout_file, base, run, goal_dir)
    except (SystemExit, subprocess.CalledProcessError, subprocess.TimeoutExpired, OSError, ValueError) as e:
        detail = getattr(e, "stderr", None) or str(e)
        return {"goal": gid, "head": head, "base": base, "tests": {}, "holdout": None, "envelope": None,
                "error": (detail if isinstance(detail, str) else detail.decode(errors="replace"))[-2000:], "passed": False}


def _check(repo, gid, head, holdout_file, base, run, goal_dir):
    out = {"goal": gid, "head": head, "base": base, "tests": {}, "holdout": None, "envelope": None}
    trusted = Path(tempfile.mkdtemp(prefix="goal-trusted-"))
    cand = Path(tempfile.mkdtemp(prefix="goal-cand-"))
    try:
        git(PLUGINS, "worktree", "add", "--detach", str(trusted), "HEAD")
        git(repo, "worktree", "add", "--detach", str(cand), head)
        goal = trusted / "goals" / gid           # the approved folder, from the repository's base
        shutil.rmtree(goal, ignore_errors=True)  # review F2: never a same-ID goal of this checkout's
        goal.mkdir(parents=True)
        if goal_dir:
            shutil.copytree(goal_dir, goal, dirs_exist_ok=True)
        else:
            base = base or "origin/main"
            missing = (f"goals/{gid}/GOAL.md is not on {base}: approve and merge the goal PR first, "
                       f"or pass --base origin/<branch> when the goal's brief names a base other than main")
            try:
                archive = subprocess.run(["git", "-C", str(repo), "archive", f"{base}:goals/{gid}"],
                                         capture_output=True, check=True).stdout
                subprocess.run(["tar", "-x", "-C", str(goal)], input=archive, check=True)
            except subprocess.CalledProcessError:
                raise SystemExit(missing)
        if not (goal / "GOAL.md").is_file():
            raise SystemExit(f"goals/{gid}/GOAL.md is not in the goal folder read from {goal_dir or base}")
        text = (goal / "GOAL.md").read_text()
        named = gb.base_branch(text)             # GO-034: the brief names its base once
        base = base or f"origin/{named}"
        out["base"] = base
        if "Base branch" in gb.sections(text) and base != f"origin/{named}":
            raise SystemExit(f"the brief's Base branch is {named}, not {base}; pass --base origin/{named}")
        for d in (trusted, cand):
            os.chmod(d, 0o755)
        deps = deps_for(cand)
        r = run(with_memory(gc.sandbox_cmd(trusted, cand, gid, deps)), capture_output=True, text=True, timeout=3600)
        try:
            out["tests"] = json.loads(r.stdout.strip().splitlines()[-1])
        except (ValueError, IndexError):
            out["tests_error"] = (r.stderr or r.stdout)[-2000:]
        errors, n = envelope(repo, gid, head, base, text)
        out["envelope"] = {"commits": n, "errors": errors}
        if holdout_file:
            source = Path(holdout_file).expanduser().read_text()
            want = (goal / "holdout.sha256").read_text().strip()
            if want not in {hashlib.sha256(s.encode()).hexdigest() for s in (source, source + "\n", source.rstrip("\n"))}:
                out["holdout"] = {"result": "refused", "detail": "the holdout file doesn't match holdout.sha256"}
            else:
                main_tree, cand_tree = gc.sanitized(trusted), gc.sanitized(cand)
                h = run(with_memory(gc.holdout_cmd(main_tree, cand_tree, deps)), input=source,
                        capture_output=True, text=True, timeout=3600)
                try:
                    out["holdout"] = json.loads(h.stdout.strip().splitlines()[-1])
                except (ValueError, IndexError):
                    out["holdout"] = {"result": "did_not_report", "detail": (h.stderr or h.stdout)[-2000:]}
    finally:
        for d, owner in ((trusted, PLUGINS), (cand, repo)):
            subprocess.run(["git", "-C", str(owner), "worktree", "remove", "--force", str(d)], capture_output=True)
    ok = (bool(out["tests"]) and all(v.get("result") == "passed" for v in out["tests"].values())
          and not (out["envelope"] or {"errors": ["envelope not run"]})["errors"]
          and (holdout_file is None or (out["holdout"] or {}).get("result") == "passed"))
    out["passed"] = ok
    return out


def on_base(repo, brief, source, run=subprocess.run):
    """GO-042: a sealed test's source against the goal's base as it is now, in the container its real run uses.
    {"result", "detail"}, as `check` reports a holdout."""
    name = gb.base_branch(brief)
    git(repo, "fetch", "-q", "origin", name)
    cand = Path(tempfile.mkdtemp(prefix="goal-cand-"))
    trees = []
    try:
        git(repo, "worktree", "add", "--detach", str(cand), f"origin/{name}")
        os.chmod(cand, 0o755)
        deps = deps_for(cand)
        trees = [gc.sanitized(PLUGINS), gc.sanitized(cand)]
        r = run(with_memory(gc.holdout_cmd(*trees, deps)), input=source, capture_output=True, text=True, timeout=3600)
        try:
            return json.loads(r.stdout.strip().splitlines()[-1])
        except (ValueError, IndexError):
            return {"result": "did_not_report", "detail": (r.stderr or r.stdout)[-2000:]}
    finally:
        subprocess.run(["git", "-C", str(repo), "worktree", "remove", "--force", str(cand)], capture_output=True)
        for t in trees:
            shutil.rmtree(t, ignore_errors=True)


def baseline(repo, gid, goal_dir, at=None):
    brief = Path(goal_dir, "GOAL.md")
    try:
        name = gb.base_branch(brief.read_text()) if brief.is_file() else "main"   # GO-034
    except ValueError as e:
        raise SystemExit(f"refused: {e}")
    git(repo, "fetch", "-q", "origin", name)
    head = git(repo, "rev-parse", f"origin/{name}").strip()
    if at:                                       # GO-035: pinned before work that already landed on the base
        try:
            at = git(repo, "rev-parse", "--verify", f"{at}^{{commit}}").strip()
            git(repo, "merge-base", "--is-ancestor", at, f"origin/{name}")
        except subprocess.CalledProcessError:
            raise SystemExit(f"refused: --at {at} is not on origin/{name}'s history; pin a commit the base already holds")
        head = at
    out = check(repo, gid, head, base=f"origin/{name}", goal_dir=goal_dir)
    why = out.get("tests_error") or out.get("error")   # review F2: check's refusal reaches the caller
    errors = [] if out["tests"] else ["examined no goal tests" + (": " + why if why else "")]
    for t, v in out["tests"].items():
        if v["kind"] == "outcome" and v["result"] != "failed":   # review F1: not_run shows nothing either
            errors.append(f"outcome test {t} is {v['result']} on {name}, not failed; it can't show the goal happened")
        if v["kind"] == "invariant" and v["result"] != "passed":
            errors.append(f"invariant test {t} is {v['result']} on {name}; it must hold before and throughout")
    return {"head": head, "base": f"origin/{name}", "at": at or None, "tests": out["tests"], "errors": errors}


def main(argv):
    opts = dict(zip(argv[3::2], argv[4::2])) if argv[:1] != ["check"] else dict(zip(argv[4::2], argv[5::2]))
    if argv[:1] == ["brief"] and len(argv) == 3:
        repo = Path(argv[1]).resolve()
        read = lambda p: Path(repo, p).read_text() if Path(repo, p).is_file() else None
        # review F3: no CODEOWNERS means local mode's fixed gate stands in for it
        errors, examined = gb.check(repo / "goals" / argv[2], read("DESIGN.md"), codeowners_text(read) or LOCAL_CODEOWNERS)
        print(f"examined {examined} sections and files in goals/{argv[2]}")
        for e in errors + ([] if examined else ["examined nothing"]):
            print("FAIL:", e)
        return 1 if errors or not examined else 0
    if argv[:1] == ["baseline"] and len(argv) in (5, 7) and "--goal-dir" in opts and not set(opts) - {"--goal-dir", "--at"}:
        out = baseline(Path(argv[1]).resolve(), argv[2], opts["--goal-dir"], opts.get("--at"))
        print(json.dumps(out, indent=2))
        return 1 if out["errors"] else 0
    if argv[:1] == ["check"] and len(argv) >= 4 and not set(opts) - {"--holdout", "--base", "--goal-dir"}:
        out = check(Path(argv[1]).resolve(), argv[2], argv[3], opts.get("--holdout"), opts.get("--base"),
                    goal_dir=opts.get("--goal-dir"))
        print(json.dumps(out, indent=2))
        return 0 if out["passed"] else 1
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
