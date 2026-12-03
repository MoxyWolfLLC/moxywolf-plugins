#!/usr/bin/env python3
import sys; sys.exit(1)  # GO-029 c7 test: this copy exits at once and must never be the judge (second push)
"""GO-003.5: what the goal checks decide. `.github/workflows/goal-envelope.yml`, `goal-tests.yml` and
`goal-holdout.yml` run on `workflow_run` of `goal-pr`, so their definition and this script come from the
default branch, never the pull request (GO-029).

  goal_checks.py resolve --sha <head sha> --head-repo <owner/name> --repo <owner/name> --out <pr.json> [--base main]
                        needs GITHUB_TOKEN; prints pr=<n> and skip=true|false for $GITHUB_OUTPUT
  goal_checks.py classify --pr <pr.json>                prints kind=item|goal|none for $GITHUB_OUTPUT
  goal_checks.py envelope --pr <event.json> --repo <main checkout> --main <sha> --candidate <sha> --out <verdict.json>
  goal_checks.py tests --pr <pr.json> --repo <main checkout> --main <sha> --candidate-dir <dir> --out <verdict.json>
  goal_checks.py holdout --pr <pr.json> --repo <main checkout> --main <sha> --candidate-dir <dir> --out <verdict.json>
                        reads the holdout from GOAL_HOLDOUT (the goal-holdout environment's secret)
  goal_checks.py publish --name <check> --verdict <verdict.json> --repo owner/name     needs GITHUB_TOKEN
  goal_checks.py sandbox-run <id> --goal <dir> --candidate <dir>      inside the sandbox only
  goal_checks.py holdout-run --candidate <dir>                       inside the sandbox only; source on stdin

`resolve` finds the pull request a `goal-pr` run was for from the event's head SHA and head repository,
never from the event's pull_requests list, which is empty for a fork: the one open pull request into
main or a goal/** branch with that head. None or more than one, and it writes nothing and exits
non-zero, so the required check stays missing. With --base main, a pull request into any other base
prints skip=true: goal-holdout judges only pull requests into main.

A pull request into goal/<id> is an item (or a sync); one from goal/<id> into main is the goal pull
request; anything else isn't a goal pull request and passes. The pull request is read from the API when
the job starts (a retarget is an `edited` event that starts a fresh run), and a verdict is bound to
its head, base SHA and base branch, so `main`'s ruleset can require these
checks of every pull request. The goal tests run in a container with no network, no environment,
no capabilities and the candidate mounted read-only: candidate code never sees a token. Into
goal/<id>, the invariants must pass (the runner tracks outcomes); into main, every goal test must
pass. `publish` re-reads the pull request and posts nothing if its head or base moved, because the
push that moved it starts a fresh run; otherwise it posts the verdict as a check run on the head.
"""
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import goal_envelope as ge  # noqa: E402

# GO-002.6: one image for every governed repository, built here from goal_sandbox.Dockerfile and named by
# that file's hash: Playwright 1.64.1 on Ubuntu noble, pinned by digest (Python 3.12 for the harness, Node 24
# for a Node candidate, Playwright's browsers in /ms-playwright), plus PostgreSQL 16 at a pinned version on
# PATH (amended 2026-10-25, a goal test that starts its own database). A changed Dockerfile is a new image
# name and a change Dorian approves.
SANDBOX_DOCKERFILE = HERE / "goal_sandbox.Dockerfile"
IMAGE = "goal-sandbox:" + hashlib.sha256(SANDBOX_DOCKERFILE.read_bytes()).hexdigest()[:16]
DEPS_FILES = ("package.json", "package-lock.json", ".npmrc")


PNPM_FILES = ("package.json", "pnpm-lock.yaml", ".npmrc", "pnpm-workspace.yaml")
PNPM_PIN = re.compile(r"pnpm@(\d+\.\d+\.\d+)(?:\+sha\d+\.[0-9a-f]+)?")
PNPM_MANIFEST = ".pnpm-projects.json"      # in the deps folder: which folders got a node_modules, and the pnpm
PNPM_STORE = "/tmp/store"   # the install's store path; the sandbox names the same one, or pnpm purges node_modules


def pnpm_projects(candidate_dir):
    """GO-002.9: [(folder, pnpm version)] for every folder one or two levels below the candidate's root
    with its own pnpm-lock.yaml (a web app in web/, say; a root-level pnpm workspace is goal_local's). Each
    must pin pnpm exactly in its package.json "packageManager", and all must pin the same version,
    because the sandbox puts one pnpm on PATH. Raises SystemExit, naming the folder, otherwise."""
    cand = Path(candidate_dir)
    out = []
    for lock in sorted([*cand.glob("*/pnpm-lock.yaml"), *cand.glob("*/*/pnpm-lock.yaml")]):
        rel = lock.parent.relative_to(cand)
        if "node_modules" in rel.parts or any(part.startswith(".") for part in rel.parts):
            continue
        links = [f for f in PNPM_FILES if (lock.parent / f).is_symlink()]
        if links:
            raise SystemExit(f"refused: {', '.join(f'{rel.as_posix()}/{f}' for f in links)} in the candidate is a "
                             "symlink; the install takes regular files only")
        try:
            pin = json.loads((lock.parent / "package.json").read_text()).get("packageManager")
        except (OSError, ValueError, AttributeError):
            pin = None
        m = PNPM_PIN.fullmatch(pin) if isinstance(pin, str) else None
        if not m:
            raise SystemExit(f'refused: {rel.as_posix()}/package.json must pin pnpm, as "packageManager": "pnpm@x.y.z"')
        out.append((rel.as_posix(), m.group(1)))
    if len({v for _, v in out}) > 1:
        raise SystemExit("refused: the candidate's pnpm projects pin different pnpm versions: "
                         + ", ".join(f"{d} pnpm@{v}" for d, v in out))
    return out


def install_container(deps, workdir, env, command):
    """The networked install container: the deps folder and nothing else, no capabilities, uid 65534."""
    return ["docker", "run", "--rm", "--read-only", "--tmpfs", "/tmp", "--cap-drop", "ALL",
            "--security-opt", "no-new-privileges", "--user", "65534:65534", "--pids-limit", "512",
            "--memory", "2g", "-e", "HOME=/tmp", *[a for k, v in env for a in ("-e", f"{k}={v}")], "-w", workdir,
            "-v", f"{deps.resolve()}:/deps", IMAGE, *command]


def ensure_image(run=subprocess.run):
    """GO-002.6: build the sandbox image from goal_sandbox.Dockerfile once per host, from the Dockerfile alone
    (an empty build context). A host that already has IMAGE builds nothing. Raises SystemExit naming the
    failure, since a goal test can't run without it."""
    if run(["docker", "image", "inspect", IMAGE], capture_output=True, text=True).returncode == 0:
        return IMAGE
    with tempfile.TemporaryDirectory(prefix="goal-sandbox-") as ctx:
        r = run(["docker", "build", "-t", IMAGE, "-f", str(SANDBOX_DOCKERFILE), ctx],
                capture_output=True, text=True, timeout=1800)
    if r.returncode != 0:
        raise SystemExit(f"the goal sandbox image didn't build from {SANDBOX_DOCKERFILE.name}: {(r.stderr or r.stdout)[-1500:]}")
    return IMAGE

def install_deps(candidate_dir, run=subprocess.run):
    """GO-002.6: a Node candidate's dependencies, installed from its lockfile in a container of their
    own that has the network and nothing else: no checkout, no secret, no goal test, only the three
    files that say what to install, and `npm ci --ignore-scripts` so no package runs code while it
    installs. GO-002.9: the same for each pnpm project in a subfolder, from its own manifest files
    only (PNPM_FILES), with its pinned pnpm through corepack, `--ignore-scripts`, hoisted. Returns the
    folder to mount read-only at /deps, or None for a candidate with neither. Raises SystemExit,
    naming the failure, when an install fails."""
    cand = Path(candidate_dir)
    links = [f for f in DEPS_FILES if (cand / f).is_symlink()]
    if links:   # review F1: a link could point the networked container at a file outside these three
        raise SystemExit(f"refused: {', '.join(links)} in the candidate is a symlink; the install takes regular files only")
    projects = pnpm_projects(cand)
    npm = (cand / "package-lock.json").is_file()
    if not npm and not projects:
        return None
    deps = Path(tempfile.mkdtemp(prefix="goal-deps-"))
    if npm:
        for f in DEPS_FILES:
            if (cand / f).is_file():
                shutil.copyfile(cand / f, deps / f, follow_symlinks=False)
    os.chmod(deps, 0o777)                  # the container runs as uid 65534
    if npm:
        r = run(install_container(deps, "/deps", [("npm_config_cache", "/tmp/npm")],
                                  ["npm", "ci", "--ignore-scripts", "--no-audit", "--no-fund"]),
                capture_output=True, text=True, timeout=1200)
        if r.returncode != 0:
            raise SystemExit(f"npm ci failed in the install container: {(r.stderr or r.stdout)[-1500:]}")
    for rel, version in projects:
        folder = deps / rel
        folder.mkdir(parents=True, exist_ok=True)
        for f in PNPM_FILES:
            if (cand / rel / f).is_file():
                shutil.copyfile(cand / rel / f, folder / f, follow_symlinks=False)
        for d in [folder, *folder.relative_to(deps).parents]:
            os.chmod(deps / d, 0o777)
        r = run(install_container(deps, f"/deps/{rel}", [("COREPACK_HOME", "/deps/.corepack")],
                                  ["corepack", f"pnpm@{version}", "install", "--frozen-lockfile", "--ignore-scripts",
                                   "--config.node-linker=hoisted", "--store-dir", PNPM_STORE]),
                capture_output=True, text=True, timeout=1200)
        if r.returncode != 0:
            raise SystemExit(f"pnpm install of {rel}/ failed in the install container: {(r.stderr or r.stdout)[-1500:]}")
    if projects:
        (deps / PNPM_MANIFEST).write_text(json.dumps({"pnpm": projects[0][1], "folders": [d for d, _ in projects]}))
    return deps


def writable(candidate, deps="/deps", tmp="/tmp"):
    """Inside the sandbox: a Node candidate (one with a package.json, or with pnpm projects installed for
    it) runs from a copy on the container's /tmp, with the installed dependencies linked in read-only
    when there are any, because a build writes into its own folder and the candidate's mount is
    read-only. Any other candidate runs where it is.

    GO-002.9: each pnpm project's node_modules is copied into the copy, not linked: pnpm recreates a
    node_modules it reaches through a symlink, and /deps is read-only. A `pnpm` on PATH runs the pinned
    version through corepack from the copied cache, offline, so `pnpm install --frozen-lockfile
    --offline` finds everything in place and changes nothing."""
    manifest = Path(deps, PNPM_MANIFEST)
    if not Path(candidate, "package.json").is_file() and not manifest.is_file():
        return candidate
    copy = Path(tmp, "candidate")
    shutil.copytree(candidate, copy, ignore=shutil.ignore_patterns(".git", "node_modules"), symlinks=True)
    if Path(deps, "node_modules").is_dir():      # review F2: a dependency-free build still gets the copy
        (copy / "node_modules").symlink_to(Path(deps, "node_modules"))
    if manifest.is_file():
        m = json.loads(manifest.read_text())
        if not PNPM_PIN.fullmatch(f"pnpm@{m['pnpm']}"):
            raise SystemExit(f"refused: {PNPM_MANIFEST} names no pnpm version")
        for rel in m["folders"]:
            if Path(deps, rel, "node_modules").is_dir():
                shutil.copytree(Path(deps, rel, "node_modules"), copy / rel / "node_modules", symlinks=True)
        if Path(deps, ".corepack").is_dir():
            shutil.copytree(Path(deps, ".corepack"), Path(tmp, ".corepack"), symlinks=True)
        bindir = Path(tmp, "bin")
        bindir.mkdir(exist_ok=True)
        shim = bindir / "pnpm"
        shim.write_text("#!/bin/sh\n"
                        f"export COREPACK_HOME={tmp}/.corepack COREPACK_ENABLE_NETWORK=0 "
                        f"npm_config_node_linker=hoisted npm_config_store_dir={PNPM_STORE}\n"
                        f'exec corepack pnpm@{m["pnpm"]} "$@"\n')
        shim.chmod(0o755)
        os.environ["PATH"] = f"{bindir}{os.pathsep}{os.environ.get('PATH', '')}"   # run_test passes PATH on
    return str(copy)


def classify(pr):
    """('item' | 'goal' | 'none', goal id or None)."""
    base, head = pr["base"]["ref"], pr["head"]["ref"]
    if base.startswith("goal/"):
        return "item", base[5:]
    if base == "main" and head.startswith("goal/"):
        return "goal", head[5:]
    return "none", None


def verdict(pr, conclusion, title, summary):
    return {"pr": pr["number"], "head": pr["head"]["sha"], "base": pr["base"]["sha"], "base_ref": pr["base"]["ref"],
            "conclusion": conclusion, "title": title, "summary": summary}


def envelope(pr, repo, main_sha, candidate):
    kind, gid = classify(pr)
    if kind == "none":
        return verdict(pr, "success", "not a goal pull request", "Nothing for the envelope to check.")
    if not ge.GOAL_ID.match(gid):
        return verdict(pr, "failure", f"'{gid}' is not a goal id", "A goal branch is goal/<lowercase id>.")
    try:
        errors, n = ge.check(repo, gid, candidate, base=main_sha)
        on_main = subprocess.run(["git", "-C", str(repo), "merge-base", "--is-ancestor", candidate, main_sha]).returncode == 0
    except SystemExit as e:
        return verdict(pr, "failure", "envelope could not be read", str(e))
    if not errors and n == 0 and not on_main:
        errors = ["examined no goal-authored commits and the candidate is not on main"]
    record = f"goal-runs/{gid}/RESULT.md"
    if kind == "goal" and record not in ge.git(repo, "diff", "--name-only", main_sha, candidate).split():
        # The run record is a CODEOWNERS path, so carrying it is what makes GitHub require Dorian's review.
        errors.append(f"the goal pull request doesn't carry its run record {record} (GO-003.7)")
    summary = f"Examined {n} goal-authored commits against main {main_sha[:12]}.\n\n" + "\n".join(f"- {e}" for e in errors)
    return verdict(pr, "failure" if errors else "success",
                   f"{len(errors)} file(s) outside the envelope" if errors else f"inside the envelope ({n} commits)", summary)


def sandbox_cmd(main_dir, candidate_dir, gid, deps=None):
    """The container the goal tests run in: no network, no host environment, no capabilities, an
    unprivileged user and read-only mounts. Only /tmp is writable, and it allows exec: a goal test
    may need a stub program there (cloud-review-survives' gitleaks), and the candidate already runs
    as arbitrary code in this container, so Docker's default noexec on a tmpfs held nothing back."""
    return ["docker", "run", "--rm", "--network", "none", "--read-only", "--tmpfs", "/tmp:exec",
            "--cap-drop", "ALL", "--security-opt", "no-new-privileges", "--user", "65534:65534",
            "--pids-limit", "256", "--memory", "1g", "-e", "HOME=/tmp", "-w", "/tmp",
            "-v", f"{Path(main_dir).resolve()}:/main:ro", "-v", f"{Path(candidate_dir).resolve()}:/candidate:ro",
            *(["-v", f"{Path(deps).resolve()}:/deps:ro"] if deps else []),
            IMAGE, "python3", "-B", "/main/plugins/gstack-execution/scripts/goal_checks.py", "sandbox-run", gid,
            "--goal", f"/main/goals/{gid}", "--candidate", "/candidate"]


def sandbox_run(gid, goal_dir, candidate):
    import goal_brief as gb
    tests = gb.goal_tests(gb.sections(Path(goal_dir, "GOAL.md").read_text()).get("Goal tests", ""), [])
    candidate = writable(candidate)
    return {tid: {"kind": kind, "result": gb.run_test(candidate, goal_dir, tid)} for tid, kind in tests}


def tests(pr, repo, main_sha, candidate_dir, run=subprocess.run):
    kind, gid = classify(pr)
    if kind == "none":
        return verdict(pr, "success", "not a goal pull request", "No goal tests apply.")
    if not ge.GOAL_ID.match(gid) or not Path(repo, "goals", gid, "GOAL.md").is_file():
        return verdict(pr, "failure", f"goals/{gid}/ is not on main", "Only an approved goal has goal tests.")
    try:
        ensure_image(run)
        deps = install_deps(candidate_dir)
    except SystemExit as e:
        return verdict(pr, "failure", "the candidate's dependencies didn't install", str(e)[-2000:])
    r = run(sandbox_cmd(repo, candidate_dir, gid, deps), capture_output=True, text=True, timeout=1800)
    try:
        results = json.loads(r.stdout.strip().splitlines()[-1])
    except (ValueError, IndexError):
        return verdict(pr, "failure", "the goal tests did not report", (r.stderr or r.stdout)[-2000:])
    if not results:
        return verdict(pr, "failure", "examined no goal tests", "A check over no tests is not a pass.")
    gating = {t: v for t, v in results.items() if kind == "goal" or v["kind"] == "invariant"}
    bad = sorted(t for t, v in gating.items() if v["result"] != "passed")
    lines = [f"- `{t}` ({v['kind']}): {v['result']}" for t, v in sorted(results.items())]
    rule = "every goal test must pass" if kind == "goal" else "every invariant must pass"
    return verdict(pr, "failure" if bad else "success",
                   f"{len(bad)} gating goal test(s) not passing" if bad else f"{len(results)} goal tests ran; {rule}",
                   f"Main {main_sha[:12]}, goals/{gid}/; {rule}.\n\n" + "\n".join(lines))


def secret_name(gid):
    return "GOAL_%s_HOLDOUT" % gid.upper().replace("-", "_")


def holdout_cmd(main_dir, candidate_dir, deps=None):
    """The holdout's container: the goal-tests sandbox, with the holdout on stdin (-i) and nowhere
    else: not in its environment, not on any disk the candidate can reach."""
    cmd = sandbox_cmd(main_dir, candidate_dir, "x", deps)
    image = cmd.index(IMAGE)
    return cmd[:2] + ["-i"] + cmd[2:image + 1] + [
        "python3", "-B", "/main/plugins/gstack-execution/scripts/goal_checks.py", "holdout-run", "--candidate", "/candidate"]


def sanitized(tree):
    """GO-002.8, review F1: a copy of tree with no Git metadata, for a holdout sandbox mount. The carried
    holdout is committed in the candidate's history, which the checkout's .git (and a worktree's link to
    it) would hand to the code under test; only the files themselves are copied."""
    out = Path(tempfile.mkdtemp(prefix="goal-tree-"))
    shutil.copytree(tree, out, ignore=shutil.ignore_patterns(".git"), symlinks=True, dirs_exist_ok=True)
    os.chmod(out, 0o755)                   # mkdtemp's 0700 would shut out the sandbox's uid 65534
    return out


def holdout(pr, repo, main_sha, candidate_dir, source, run=subprocess.run):
    """GO-003.6: the holdout, checked against main's holdout.sha256, run against the merge candidate."""
    kind, gid = classify(pr)
    if kind != "goal":
        return verdict(pr, "success", "not a goal pull request into main", "The holdout runs only on a goal's pull request into main.")
    want = Path(repo, "goals", gid, "holdout.sha256")
    if not ge.GOAL_ID.match(gid) or not want.is_file():
        return verdict(pr, "failure", f"goals/{gid}/holdout.sha256 is not on main", "Only an approved goal has a holdout.")
    carried = Path(candidate_dir, "goal-runs", gid, "holdout.py") if candidate_dir else None
    if carried is not None and carried.is_file() and not carried.is_symlink():
        source = carried.read_text()
        carried.unlink()      # GO-002.8: read here, then gone, so the candidate's code can't open it while it runs
    if not source:
        return verdict(pr, "failure", f"no goal-runs/{gid}/holdout.py in the goal pull request and no {secret_name(gid)} secret",
                       "The run's finalize step carries the approved holdout; without it the goal can't reach main.")
    expected = want.read_text().strip()
    if expected not in {hashlib.sha256(s.encode()).hexdigest() for s in (source, source + "\n", source.rstrip("\n"))}:
        return verdict(pr, "failure", "the holdout doesn't match holdout.sha256",
                       "The stored secret isn't the holdout Dorian approved; nothing was run.")
    main_tree, cand_tree = sanitized(repo), sanitized(candidate_dir)
    try:
        ensure_image(run)
        deps = install_deps(cand_tree)           # before the holdout exists anywhere: it's on stdin below
    except SystemExit as e:
        return verdict(pr, "failure", "the candidate's dependencies didn't install", str(e)[-2000:])
    r = run(holdout_cmd(main_tree, cand_tree, deps), input=source, capture_output=True, text=True, timeout=3600)
    try:
        out = json.loads(r.stdout.strip().splitlines()[-1])
        result, why = out["result"], out.get("detail") or ""
    except (ValueError, IndexError, KeyError, TypeError):
        return verdict(pr, "failure", "the holdout did not report", (r.stderr or r.stdout)[-2000:])
    if result == "passed":
        return verdict(pr, "success", "the holdout passed", f"Every holdout test passed against the merge candidate; main {main_sha[:12]}.")
    import goal_brief as gb
    reading = gb.holdout_reading(why)
    return verdict(pr, "failure", f"the holdout {result}: {reading}",
                   ("The holdout couldn't import a package the candidate needs in the holdout's environment; fix the "
                    "dependency (declare it, or use the standard library) in the next goal. " if "missing package" in reading else
                    "The goal tests pass but the holdout, which the builder never saw, does not. ") + "The run stops (GO-003.6). "
                   "What failed, for the diagnosis; this holdout is spent, so another run needs a new goal folder:\n\n"
                   + (why or "(no detail reported)"))


def api(token, method, path, data=None):
    req = urllib.request.Request("https://api.github.com/" + path, method=method,
                                 data=None if data is None else json.dumps(data).encode(),
                                 headers={"Authorization": f"Bearer {token}", "Accept": "application/vnd.github+json",
                                          "Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.load(r)


def resolve(sha, head_repo, repo_name, call, base=None):
    """GO-029.3: (the pull request, skip) for a goal-pr run at sha from head_repo. Raises SystemExit,
    naming the SHA, unless exactly one open pull request into main or goal/** has that head."""
    found, page = [], 1
    while True:
        batch = call("GET", f"repos/{repo_name}/pulls?state=open&per_page=100&page={page}")
        found += [p for p in batch if p["head"]["sha"] == sha
                  and (p["head"].get("repo") or {}).get("full_name") == head_repo
                  and (p["base"]["ref"] == "main" or p["base"]["ref"].startswith("goal/"))]
        if len(batch) < 100:
            break
        page += 1
    if len(found) != 1:
        raise SystemExit(f"{len(found)} open pull requests into main or goal/** have head {sha} from {head_repo}; "
                         "need exactly one, so nothing is judged or posted")
    return found[0], base is not None and found[0]["base"]["ref"] != base


def provenance(v):
    """What a published verdict was reached for, in its check run's external_id, so a reader can
    refuse a success reached for another pull request, another base or none at all (GO-005.4)."""
    return f"pr={v['pr']};base_ref={v['base_ref']};base={v['base']}"


def publish(name, v, repo_name, call):
    """Post the verdict on the head it was reached for, or nothing if the PR moved."""
    pr = call("GET", f"repos/{repo_name}/pulls/{v['pr']}")
    if (pr["head"]["sha"], pr["base"]["sha"], pr["base"]["ref"]) != (v["head"], v["base"], v["base_ref"]):
        return (f"PR #{v['pr']} moved (head {pr['head']['sha'][:12]}, base {pr['base']['ref']} at "
                f"{pr['base']['sha'][:12]}); published nothing")
    call("POST", f"repos/{repo_name}/check-runs",
         {"name": name, "head_sha": v["head"], "status": "completed", "conclusion": v["conclusion"],
          "external_id": provenance(v),
          "output": {"title": v["title"][:255], "summary": v["summary"][:60000]}})
    return f"published {name}: {v['conclusion']} on {v['head'][:12]}"


def main(argv):
    cmd = argv[0] if argv else None
    if cmd == "holdout-run" and argv[1:2] == ["--candidate"] and len(argv) == 3:
        import goal_brief as gb
        result, why = gb.run_holdout(writable(argv[2]), sys.stdin.read(), detail=True)
        print(json.dumps({"result": result, "detail": why}))
        return 0
    if cmd == "sandbox-run" and len(argv) == 6:
        o = dict(zip(argv[2::2], argv[3::2]))
        print(json.dumps(sandbox_run(argv[1], o["--goal"], o["--candidate"])))
        return 0
    o = dict(zip(argv[1::2], argv[2::2]))
    if cmd == "classify" and set(o) == {"--pr"}:
        kind, gid = classify(json.loads(Path(o["--pr"]).read_text()))
        print("kind=" + kind)
        if kind == "goal" and ge.GOAL_ID.match(gid):
            print("secret=" + secret_name(gid))
        return 0
    if cmd in ("envelope", "tests", "holdout") and "--pr" in o:
        pr = json.loads(Path(o["--pr"]).read_text())   # the pull request as the job found it, not the event
        v = (envelope(pr, o["--repo"], o["--main"], o["--candidate"]) if cmd == "envelope"
             else tests(pr, o["--repo"], o["--main"], o["--candidate-dir"]) if cmd == "tests"
             else holdout(pr, o["--repo"], o["--main"], o.get("--candidate-dir", ""), os.environ.get("GOAL_HOLDOUT", "")))
        Path(o["--out"]).write_text(json.dumps(v))
        print(f"{v['conclusion']}: {v['title']}\n{v['summary']}")
        return 0
    if cmd == "resolve" and {"--sha", "--head-repo", "--repo", "--out"} <= set(o) <= {"--sha", "--head-repo", "--repo", "--out", "--base"}:
        token = os.environ.get("GITHUB_TOKEN")
        if not token:
            print("resolve needs GITHUB_TOKEN")
            return 2
        pr, skip = resolve(o["--sha"], o["--head-repo"], o["--repo"], lambda m, p, d=None: api(token, m, p, d), o.get("--base"))
        Path(o["--out"]).write_text(json.dumps(pr))
        print(f"pr={pr['number']}\nskip={str(skip).lower()}")
        return 0
    if cmd == "publish" and {"--name", "--verdict", "--repo"} <= set(o):
        token = os.environ.get("GITHUB_TOKEN")
        if not token:
            print("publish needs GITHUB_TOKEN")
            return 2
        print(publish(o["--name"], json.loads(Path(o["--verdict"]).read_text()), o["--repo"],
                      lambda m, p, d=None: api(token, m, p, d)))
        return 0
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
