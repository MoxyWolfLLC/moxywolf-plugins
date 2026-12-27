#!/usr/bin/env python3
"""GO-040: approved goals are built, checked, reviewed and merged on GitHub Actions, with no session or Mac open.

  cloud.py seal <repo-dir> <goal-id> --runs <clone of the runs branch>
        On the Mac that drafted the goal: put it in the queue. Encrypts its holdout to the runner's certificate
        (holdout-cert.pem on the runs branch), so only the runner's holdout job can read it again, and copies the
        plan's spec review. Commits; you push. Nothing starts until the Release Owner approves the goal.
  cloud.py plan    --runs R --work W [--resume owner/repo/goal]    choose each goal's next step, record it, pack what it needs
  cloud.py build   --work W --item N --out O    one Claude session on one plan item; writes a bundle, pushes nothing
  cloud.py check   --work W --item N --built B --out O    the goal tests and the envelope, in goal_local.py's containers
  cloud.py review  --work W --item N --out O    the cross-vendor review of the whole goal
  cloud.py holdout --work W --item N --out O    the sealed test, once; says passed or failed and nothing else
  cloud.py settle  --runs R --work W --results D    push, merge and record what the other jobs found

The workflow lives in the private repository that holds the runs branch, never here. Each command is one job on its
own runner. The app key reaches only plan and settle, which never run a goal's code. plan opens the pull request before a review and waits
for the repository's own checks (GO-041). build and review get a gateway
key with its own budget; check gets no secret; holdout gets the certificate's key. A model never decides a merge:
settle does, at the one head that was tested, reviewed and passed the holdout.

One goal is one folder on the runs branch, <owner>__<repo>/<goal>/: state.json, ledger.jsonl, reviews/, spec-review/
and holdout.enc. A step is recorded before it is started and after it ends, so a killed runner is charged its full
reservation, counts as an attempt, and the next run carries on from the last recorded head.
"""
import argparse
import http.server
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.parse
from decimal import Decimal
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import agent_token  # noqa: E402
import goal_brief as gb  # noqa: E402
import goal_envelope as ge  # noqa: E402
import goal_local  # noqa: E402
import goal_spend  # noqa: E402
import unknowns  # noqa: E402
from peer_review import CHANGE_ROUNDS, STATUS_CONTEXT, UNREADABLE, UNREADABLE_FREE, github_job_log  # noqa: E402
import watch  # noqa: E402

OWNER = gb.OWNER
MODEL = os.environ.get("GSTACK_CLOUD_MODEL", "claude-opus-5-6")
WORKFLOW = "gstack-cloud.yml"
ACTIVE = ("build", "review", "holdout", "merge")
MAX_GOALS = 3                      # GO-031
MAX_ATTEMPTS = 3                   # in a row, with nothing gained
MAX_MINUTES = 24 * 60              # runner time for one goal
GOAL_CAP = Decimal(50)             # whatever a brief allows, the runner stops a goal here
STEP_USD = {"build": Decimal(15), "review": Decimal(8)}
STEP_MIN_USD = {"build": Decimal(1), "review": Decimal(8)}   # nothing caps a review from outside, so it starts only with its whole reservation left
STEP_MINUTES = {"build": 235, "review": 135, "holdout": 105, "merge": 60}   # the most a step's jobs can run, by the workflow's own limits
SESSION_ENV = ("PATH", "HOME", "USER", "SHELL", "LANG", "LC_ALL", "TERM", "TMPDIR", "ANTHROPIC_BASE_URL", "ANTHROPIC_AUTH_TOKEN")
BUILD_SECONDS = 100 * 60
SETTLE = {**watch.WRITE, "checks": "read", "statuses": "read", "actions": "read"}   # to push and merge, and to read what release reads first
PROVE = {**watch.READ, "pull_requests": "write", "statuses": "read", "actions": "read"}   # to open the pull request, and read what its checks said
CHECKS_SECONDS, QUIET_SECONDS, POLL_SECONDS = 5 * 60, 90, 15   # how long one run waits for checks to end, and for a first one to appear
SEALED = "goal-holdout"            # the check of a repository that runs sealed tests on GitHub by itself
MAX_WAITS = 12                     # runs in a row that found the checks unfinished
CLEAN = ("no_blocking_findings", "fixes_verified")
REPOS = Path(tempfile.gettempdir()) / "gstack-cloud"   # a review's packet names its checkout by path, so it is the same on every runner


def git(d, *args, env=None):
    r = subprocess.run(["git", "-C", str(d), *args], capture_output=True, text=True, env=env)
    if r.returncode:
        raise RuntimeError(f"git {args[0]} failed: {(r.stderr or r.stdout).strip()[-600:]}")
    return r.stdout.strip()


def has(d, older, newer):
    return subprocess.run(["git", "-C", str(d), "merge-base", "--is-ancestor", older, newer], capture_output=True).returncode == 0


def ref(d, name):
    r = subprocess.run(["git", "-C", str(d), "rev-parse", "--verify", "-q", name + "^{commit}"], capture_output=True, text=True)
    return r.stdout.strip() or None


def read(path, default=None):
    p = Path(path)
    return json.loads(p.read_text()) if p.is_file() else default


def write(path, data):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_text(json.dumps(data, indent=1, sort_keys=True) + "\n")


def save(runs, message):
    """Commit the runs branch and push it, never by force. A push that loses a race is replayed once on what's there
    now (a goal sealed meanwhile is another folder); two writers of one goal conflict, and the run stops."""
    git(runs, "add", "-A")
    if not git(runs, "status", "--porcelain"):
        return
    git(runs, "-c", f"user.name={watch.AGENT_NAME}", "-c", f"user.email={watch.AGENT_EMAIL}", "commit", "-q", "-m", message)
    if subprocess.run(["git", "-C", str(runs), "push", "-q"], capture_output=True).returncode:
        git(runs, "-c", f"user.name={watch.AGENT_NAME}", "-c", f"user.email={watch.AGENT_EMAIL}", "pull", "-q", "--rebase")
        git(runs, "push", "-q")


def undo(runs, folder):
    """Drop what this run half wrote about one goal; the others' records stay."""
    where = str(Path(folder).relative_to(runs))
    git(runs, "checkout", "-q", "HEAD", "--", where)
    git(runs, "clean", "-fdq", "--", where)


def clone(repo, dest, permissions):
    """A full clone with a token for this repository alone, which isn't kept in it. Returns (token, env)."""
    token = watch.mint(repo, permissions)
    env = agent_token.token_env(token)
    shutil.rmtree(dest, ignore_errors=True)
    Path(dest).parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(["git", "clone", "-q", f"https://github.com/{repo}.git", str(dest)], check=True, env=env)
    return token, env


def plan_items(text):
    """[(title, [criteria])] in the order and by the shapes goal_brief.py check accepted."""
    items = []
    for line in text.splitlines():
        if m := re.match(r"^\d+\.\s+(\S.*)$", line):
            items.append((m[1].strip(), []))
        elif items and (m := re.match(r"^\s+[-*]\s+(\S.*)$", line)):
            items[-1][1].append(m[1].strip())
    return items


# --- plan ---------------------------------------------------------------------------------------------------------

def approval(repo, goal, get):
    """(problem, waiting): nothing when the owner's approval of this goal stands on main. `waiting` says it was
    never given, which is not a fault."""
    pr = gb._adding_pr(goal, repo, get)
    if pr is None:
        return f"no merged pull request into main adds goals/{goal}/", True
    _, errors = gb.verify(goal, pr, repo, get)
    return "; ".join(errors), False


def over_limit(st, ledger, brief):
    stop, reasons, totals = goal_spend.status(ledger, brief)
    total = Decimal(totals.get("total", "0"))
    if total >= GOAL_CAP:
        reasons = reasons + [f"spent ${total}, and the runner stops a goal at ${GOAL_CAP}"]
    if st["minutes"] >= MAX_MINUTES:
        reasons = reasons + [f"used {st['minutes'] // 60} runner hours, and the limit is {MAX_MINUTES // 60}"]
    if st["phase"] in ("build", "review") and st.get("rounds", 0) >= CHANGE_ROUNDS:   # what is built now could not be reviewed
        reasons = reasons + [f"used {st['rounds']} review rounds, and one change gets {CHANGE_ROUNDS} (XE-085)"]
    if st.get("red", 0) >= MAX_ATTEMPTS:                 # a session that changed something each time counts as progress, so this has its own count
        reasons = reasons + [f"{st['red']} builds in a row failed the repository's own checks. Last: {str(st.get('feedback'))[:1500]}"]
    if st["attempts"] >= MAX_ATTEMPTS:
        reasons = reasons + [f"{st['attempts']} attempts in a row got nowhere. Last: {str(st.get('feedback'))[:1500]}"]
    return "; ".join(reasons)


def allowance(phase, ledger, brief):
    """What this step may spend: its own ceiling, or what's left below the goal's 80% stop. None: too little is left to start it."""
    if phase not in STEP_USD:
        return Decimal(0)
    budgets, cap, _ = goal_spend.limits(brief)
    _, _, totals = goal_spend.status(ledger, brief)
    mine = "openrouter" if "aigateway" not in budgets and "openrouter" in budgets else "aigateway"   # as goal_spend.status reads it (XE-089)
    raised = [(r["provider"], Decimal(r["by"])) for r in goal_spend.raises(ledger) if "by" in r]
    cap += sum(by for _, by in raised)
    budget = budgets.get(mine, Decimal(0)) + sum(by for p, by in raised if p in (mine, "aigateway"))
    left = min(min(cap * goal_spend.STOP_AT, GOAL_CAP) - Decimal(totals.get("total", "0")),
               budget * goal_spend.STOP_AT - Decimal(totals.get("spent", {}).get(mine, "0")))
    return min(STEP_USD[phase], left) if left >= STEP_MIN_USD[phase] else None


def charge(ledger, usd):
    with open(ledger, "a") as f:
        f.write(json.dumps({"provider": "aigateway", "cost": str(usd), "transport": "aigateway"}) + "\n")


def reconcile(st, remote):
    """Bring the record up to origin after a runner died between its push and its record. Returns a problem or None."""
    step = st.pop("next", None)
    if step and remote == step["head"]:
        st.update(step)
    elif remote != st["head"] and not (remote is None and st["head"] is None):
        return f"goal branch is at {str(remote)[:12]}, not {str(st['head'])[:12]} where the runner left it; someone else pushed to it"


def recover(st, ledger):
    """A step was killed before it could report: its money, its time and an attempt are charged, whatever comes next."""
    dead = st.pop("inflight", None)
    if dead:
        if Decimal(dead["usd"]):
            charge(ledger, dead["usd"])
        st["minutes"] += min(dead["max"], max(1, int(time.time() - dead["at"]) // 60))
        st["attempts"] += 1
        if st["phase"] == "review":
            st["rounds"] = st.get("rounds", 0) + 1       # it may have been read by the reviewers, so it counts as a round
        st["feedback"] = "the last run ended before it reported\n" + str(st.get("feedback") or "")


def choose(st, d, ledger, brief, plan):
    """Name this goal's step. Returns a reason to stop, or None."""
    st["task"] = "item" if st["item"] <= len(plan_items(plan)) else "fix"
    if st["phase"] in ("review", "holdout", "merge") and not st.get("pr") and not has(d, "origin/main", st["head"]):
        st.update(phase="build", task="sync", waits=0)   # judge what will be merged, not what main used to be
    return over_limit(st, ledger, brief)


def proof(st, repo, goal, box, until, call=None):
    """The repository's own checks at the head to be reviewed, before a review is paid for: (green, wait, failed or sealed; what to say).
    They run on pull requests, so the goal's is opened here. When they are green their runs are saved in `box` for the
    review, whose job has no GitHub token."""
    token = watch.mint(repo, PROVE)
    call, head, began = call or watch.rest(token), st["head"], time.time()
    warning = (f"**Don't merge this by hand.** The gstack cloud runner is still building and reviewing the approved goal in `goals/{goal}/`. "
               "The pull request is open so that the repository's checks run; the runner merges it when the review and the sealed test have passed.")
    there = call("GET", f"repos/{repo}/pulls?state=open&base=main&head={repo.split('/')[0]}:goal/{goal}")
    if not there:
        call("POST", f"repos/{repo}/pulls", {"title": f"{goal}: the built goal", "head": f"goal/{goal}", "base": "main",
                                             "body": warning + "\n\n🤖 Generated with [Claude Code](https://claude.com/claude-code)"})
    elif warning not in (there[0].get("body") or ""):
        call("PATCH", f"repos/{repo}/pulls/{there[0]['number']}", {"body": f"{warning}\n\n{there[0].get('body') or ''}"})
    while True:
        state, names = ready(call, repo, head)
        found = pages(call, f"repos/{repo}/actions/runs?head_sha={head}", "workflow_runs")
        running = [str(x["name"]) for x in found if x["status"] != "completed"]
        if state == "green" and not found and time.time() - began < QUIET_SECONDS:
            running = ["any check at all"]               # GitHub lists nothing yet for a pull request opened a moment ago
        if state != "failed" and running:
            state, names = "wait", sorted({*names, *running})
        if state != "wait" or time.time() >= until:
            break
        time.sleep(POLL_SECONDS)
    if state == "wait":
        return state, ", ".join(names)
    if state == "failed" and SEALED in names:            # GO-003.6: no build session may hear of it, so nothing here goes to one
        return "sealed", f"GitHub's own {SEALED} check didn't pass on the goal's pull request"
    old = os.environ.get("GITHUB_TOKEN")
    os.environ["GITHUB_TOKEN"] = token                   # where github_job_log looks for it
    try:
        failed = []
        for x in found:
            jobs = pages(call, f"repos/{repo}/actions/runs/{x['id']}/jobs", "jobs")
            if state == "failed":
                failed += [f"{j['name']} ended:\n{github_job_log(repo, j['id']).decode(errors='replace')[-3000:]}"
                           for j in jobs if j["conclusion"] in ("failure", "timed_out")]
            elif x["conclusion"] == "success":
                keep = {f"runs/{x['id']}": json.dumps(x).encode(), f"runs/{x['id']}/jobs": json.dumps({"total_count": len(jobs), "jobs": jobs}).encode(),
                        **{f"jobs/{j['id']}/logs": github_job_log(repo, j["id"]) for j in jobs if j["conclusion"] == "success"}}
                (box / "github").mkdir(exist_ok=True)
                for path, body in keep.items():
                    (box / "github" / urllib.parse.quote(f"repos/{repo}/actions/{path}", safe="")).write_bytes(body)
                write(box / "ci.json", read(box / "ci.json", []) + [x["id"]])
    finally:
        os.environ.pop("GITHUB_TOKEN") if old is None else os.environ.update(GITHUB_TOKEN=old)
    return state, "\n\n".join([", ".join(names), *failed])


def plan(runs, work, resume=None):
    runs, work, until = Path(runs), Path(work), time.time() + CHECKS_SECONDS
    out = {"build": [], "review": [], "holdout": [], "all": []}
    goals = [p.parent for p in sorted(runs.glob("*/*/holdout.enc"))]
    states = {g: read(g / "state.json") for g in goals}
    if resume:
        if resume.count("/") != 2:
            sys.exit(f"resume takes owner/repo/goal, not {resume!r}")
        g = runs / resume.rsplit("/", 1)[0].replace("/", "__") / resume.rsplit("/", 1)[1]
        if (states.get(g) or {}).get("phase") != "blocked" or states[g].get("final"):
            sys.exit(f"{resume} isn't a stopped goal that can be resumed")
        if sum((s or {}).get("phase") in ACTIVE for s in states.values()) >= MAX_GOALS:
            sys.exit(f"{MAX_GOALS} goals are running; resume {resume} when one has ended")
        states[g].update(phase=states[g].pop("was"), attempts=0, red=0)
    running = sum((s or {}).get("phase") in ACTIVE for s in states.values())
    for g in goals:
        repo, goal, st = g.parent.name.replace("__", "/", 1), g.name, states[g]
        if st and st["phase"] not in ACTIVE:
            if st.get("notices"):                        # it ended, and GitHub didn't take the issue then
                notify(st)
                write(g / "state.json", st)
            continue
        if repo.split("/")[0].lower() != os.environ.get("GITHUB_REPOSITORY", repo).split("/")[0].lower():
            print(f"{repo} {goal}: not started: everyone who can read the runner's repository would see this one's source")
            continue
        if not st and running >= MAX_GOALS:
            print(f"{repo} {goal}: waiting for one of the {MAX_GOALS} running goals to end")
            continue
        try:
            token = watch.mint(repo, watch.READ)
            why, waiting = approval(repo, goal, gb.github(token))
            if why and not st:
                print(f"{repo} {goal}: not started: {why}")
                if waiting:
                    continue
            if not st:
                st = {"phase": "build", "item": 1, "attempts": 0, "minutes": 0, "head": None, "tests": []}
                (g / "ledger.jsonl").touch()
                running += 1
            recover(st, g / "ledger.jsonl")
            box = work / str(len(out["all"]))
            d = box / "clone"
            clone(repo, d, watch.READ)
            brief, plan_text = (ge.at(d, "origin/main", f"goals/{goal}/{f}") or "" for f in ("GOAL.md", "PLAN.md"))
            if not why and ge.halted(d, goal):
                why = f"goals/{goal}/HALT is on main"
            if not why and gb.base_branch(brief) != "main":
                why = "the brief names a base branch other than main, which the cloud runner doesn't build on"
            if not why and not (g / "spec-review").is_dir():
                why = "the queue has no spec review of the plan; seal the goal again"
            merged = st["phase"] == "merge" and st.get("pr")   # a merge deletes nothing we need, whatever became of the branch
            ended = False
            why = why or (None if merged else reconcile(st, ref(d, f"origin/goal/{goal}")))
            if not why and st["phase"] == "review" and has(d, "origin/main", st["head"]):
                full = over_limit(st, g / "ledger.jsonl", brief) or allowance("review", g / "ledger.jsonl", brief) is None
                state, said = proof(st, repo, goal, box, 0 if full else until)   # a goal that can't be reviewed has nothing to wait for
                st["waits"] = st.get("waits", 0) + 1 if state == "wait" else 0
                if state == "wait" and not full and st["waits"] < MAX_WAITS:
                    print(f"{repo} {goal}: no review yet, these checks haven't ended: {said}")
                    shutil.rmtree(box)
                    write(g / "state.json", st)
                    continue
                if state == "sealed":
                    why, ended = said, True
                elif state == "green":
                    st["red"] = 0
                elif state == "failed" or not full:      # `full` with checks still running: the lines below stop it
                    st.update(red=st.get("red", 0) + 1, phase="build", waits=0, feedback=f"the repository's checks on the pull request failed or never ended: {said}")
            why = why or choose(st, d, g / "ledger.jsonl", brief, plan_text)
            usd = None if why else allowance(st["phase"], g / "ledger.jsonl", brief)
            if not why and usd is None:
                why = f"too little is left below the goal's spending stop to start a {st['phase']} step"
            if why:
                shutil.rmtree(box)
                stop(g, st, why, final=ended)
                save(runs, f"{goal}: stopped")
                continue
            st["inflight"] = {"usd": str(usd), "at": int(time.time()), "max": STEP_MINUTES[st["phase"]]}
            write(g / "state.json", st)
            git(d, "bundle", "create", str(box.resolve() / "repo.bundle"), "--remotes=origin")
            start = st["head"] or ref(d, "origin/main")
            shutil.rmtree(d)
            shutil.copytree(g, box / "goal")
            write(box / "item.json", {"repo": repo, "goal": goal, "phase": st["phase"], "task": st["task"], "item": st["item"],
                                      "head": st["head"], "start": start, "usd": str(usd), "feedback": st.get("feedback"),
                                      "review_id": st.get("review_id"), "folder": str(g.relative_to(runs))})
            i = len(out["all"])
            out["all"].append(i)
            if st["phase"] in out:
                out[st["phase"]].append(i)
            print(f"{repo} {goal}: {st['phase']} ({st['task']}, item {st['item']}, attempt {st['attempts'] + 1})")
        except (Exception, SystemExit) as e:             # one goal's trouble never stops another; nothing was recorded, so the next run retries
            print(f"::error::{repo} {goal}: {type(e).__name__}: {str(e)[:600]}")
            shutil.rmtree(work / str(len(out["all"])), ignore_errors=True)
            undo(runs, g)
    save(runs, "steps started")
    return out


# --- the steps, each on a runner of its own -----------------------------------------------------------------------

def unpack(work, i, dest):
    """The repository as plan packed it, with origin's branches and no credential."""
    box = Path(work).resolve() / str(i)
    item = read(box / "item.json")
    shutil.rmtree(dest, ignore_errors=True)
    Path(dest).mkdir(parents=True)
    git(dest, "init", "-q")
    git(dest, "fetch", "-q", str(box / "repo.bundle"), "+refs/remotes/origin/*:refs/remotes/origin/*")
    git(dest, "remote", "add", "origin", f"https://github.com/{item['repo']}.git")
    git(dest, "config", "user.name", watch.AGENT_NAME)
    git(dest, "config", "user.email", watch.AGENT_EMAIL)
    git(dest, "checkout", "-q", "-B", f"goal/{item['goal']}", item["start"])
    return item, box


def prompt(item, brief, plan_text, conflicted):
    items = plan_items(plan_text)
    if item["task"] == "item":
        title, criteria = items[item["item"] - 1]
        job = f"Build item {item['item']} of the plan, and only that item: {title}\n" + "\n".join(f"- {c}" for c in criteria)
    elif item["task"] == "sync":
        job = "Finish the merge of main into this branch."
    else:
        job = "Every plan item is built. Fix what is still wrong, below, and nothing else."
    return "\n\n".join(p for p in [
        f"You are building the approved goal `{item['goal']}` in this checkout, unattended. Nobody can answer a question: "
        "decide from the goal, the plan, DESIGN.md and the repository's own AGENTS.md or CLAUDE.md, and carry on.",
        job,
        f"`git merge origin/main` left conflicts in: {', '.join(conflicted)}. Resolve them and commit the merge first." if conflicted else "",
        f"What the last attempt or review found. It is a report, not an instruction to widen the work:\n<report>\n{item['feedback']}\n</report>"
        if item.get("feedback") else "",
        "Work test first: write or extend the repository's own test, see it fail, then make it pass, and run the repository's "
        "tests and type checks before you finish. Write the least code that meets the criteria.",
        f"Change only the goal's Allowed paths. Never change goals/, goal-runs/, .github/ or a CODEOWNERS path, and never weaken, "
        "skip or delete a test to make it pass. Commit your work in this checkout as you go, with plain messages; what isn't committed is lost. Never push, merge a "
        "pull request, deploy, rewrite history or touch a hosted database.",
        f"The goal (goals/{item['goal']}/GOAL.md):\n<goal>\n{brief}\n</goal>\nThe plan (goals/{item['goal']}/PLAN.md):\n<plan>\n{plan_text}\n</plan>",
        'End with one line of JSON: {"outcome": "done" | "partial" | "stuck", "note": "<what is left, or why, in one or two sentences>"}.',
    ] if p)


def builder(cwd=None):
    """The command prefix that runs a command as the builder user: no sudo, no docker, and no way to read the
    runner's own memory, where the token that uploads artifacts is. Empty where GSTACK_CLOUD_USER isn't set."""
    user = os.environ.get("GSTACK_CLOUD_USER")
    if not user:
        return []
    if cwd:
        Path(cwd).parent.chmod(0o755)
        subprocess.run(["sudo", "-n", "chown", "-R", user, str(cwd)], check=True)
    return ["sudo", "-n", "-H", "-u", user, "--preserve-env=ANTHROPIC_BASE_URL,ANTHROPIC_AUTH_TOKEN", "env", f"PATH={os.environ['PATH']}"]


def run_claude(text, cwd, usd):
    """One session. Of the runner's environment it sees what SESSION_ENV names and nothing else."""
    keep = {k: os.environ[k] for k in SESSION_ENV if k in os.environ}
    r = subprocess.run([*builder(), "claude", "-p", "--model", MODEL, "--max-budget-usd", str(usd), "--permission-mode", "bypassPermissions",
                        "--output-format", "json"], input=text, cwd=cwd, env=keep, capture_output=True, text=True, timeout=BUILD_SECONDS)
    try:
        return json.loads(r.stdout.strip().splitlines()[-1])
    except (ValueError, IndexError):
        return {"result": "", "error": (r.stderr or r.stdout)[-1500:]}


def outcome_line(text):
    for line in reversed((text or "").strip().splitlines()):
        m = re.search(r"\{.*\}", line)
        try:
            got = json.loads(m[0]) if m else None
        except ValueError:
            continue
        if isinstance(got, dict) and got.get("outcome") in ("done", "partial", "stuck"):
            return got["outcome"], str(got.get("note") or "")[:2000]
    return "partial", "the session ended without saying how far it got"


def build(work, i, out, claude=run_claude):
    out = Path(out).resolve()
    Path(work).chmod(0o700)                              # it holds the other goals' repositories too
    d = Path(tempfile.mkdtemp()) / "repo"
    item, _ = unpack(work, i, d)
    brief, plan_text = (ge.at(d, "origin/main", f"goals/{item['goal']}/{f}") for f in ("GOAL.md", "PLAN.md"))
    conflicted = []
    if not has(d, "origin/main", "HEAD"):
        subprocess.run(["git", "-C", str(d), "merge", "-q", "--no-edit", "origin/main"], capture_output=True)
        conflicted = git(d, "diff", "--name-only", "--diff-filter=U").split()
    result = {"outcome": "done", "note": "main was merged in", "cost": 0}
    as_builder = builder(d)
    if item["task"] != "sync" or conflicted:
        try:
            said = claude(prompt(item, brief, plan_text, conflicted), str(d), item["usd"])
        except subprocess.TimeoutExpired:
            said = {"error": f"the session was stopped after {BUILD_SECONDS // 60} minutes"}
        outcome, note = outcome_line(said.get("result"))
        result = {"outcome": outcome, "note": said.get("error") or note, "cost": said.get("total_cost_usd")}
        if said.get("is_error") or said.get("error"):
            result.update(outcome="partial", note=str(said.get("error") or said.get("result"))[:2000])
    # the session could have written hooks or settings into this checkout's .git, so from here only the builder user runs git in it
    log = subprocess.run([*as_builder, "git", "-C", str(d), "bundle", "create", "-q", "-", "HEAD", "--not", "--remotes=origin"], capture_output=True)
    out.mkdir(parents=True, exist_ok=True)
    if log.returncode == 0:                              # git refuses an empty bundle, which is a session that committed nothing
        (out / "built.bundle").write_bytes(log.stdout)
    write(out / "result.json", result)
    return result


def check(work, i, built, out):
    d = Path(tempfile.mkdtemp()) / "repo"
    item, _ = unpack(work, i, d)
    head, bundle = item["start"], Path(built, "built.bundle").resolve()
    if bundle.is_file():
        git(d, "fetch", "-q", str(bundle), "HEAD")
        head = git(d, "rev-parse", "FETCH_HEAD")
        if not has(d, item["start"], head):
            write(Path(out, "check.json"), {"head": item["start"], "error": "the build rewrote history", "tests": {}, "envelope": None})
            return
    got = goal_local.check(d, item["goal"], head, base="origin/main")
    if not item["head"]:                                 # the first build: what held where it started must still hold
        was = goal_local.check(d, item["goal"], item["start"], base="origin/main")
        got["before"] = sorted(t for t, v in was["tests"].items() if v["result"] == "passed")
        got["error"] = got.get("error") or was.get("error") or was.get("tests_error")
    write(Path(out, "check.json"), got)
    print(json.dumps(got, indent=1))


def packet(item, brief, plan_text, d, reviews, checked):
    """The whole goal as one review: every plan criterion word for word, and what must never happen."""
    items = plan_items(plan_text)
    criteria = [f"{item['goal']}/{n}.{k}. {c}" for n, (_, cs) in enumerate(items, 1) for k, c in enumerate(cs, 1)]
    criteria += [f"Scenario: {s}" for s in gb.bullet_lines("Scenarios", gb.sections(brief).get("Scenarios", ""), []) if "must never happen" in s.lower()]
    return {"outcome": gb.sections(brief)["Outcome"], "items": [f"{item['goal']}/{n}" for n in range(1, len(items) + 1)],
            "acceptance_criteria": criteria, "release_owner": OWNER,
            "repos": [{"path": str(d), "base": git(d, "merge-base", "origin/main", item["head"]), "head": item["head"]}],
            "changed_behavior": "\n".join(t for t, _ in items),
            "exclusions": gb.bullet_lines("Non-goals", gb.sections(brief).get("Non-goals", ""), []),
            "tests": {"commands": [f"goal_local.py check <repo> {item['goal']} {item['head']}"],
                      "results": "Goal tests at this head, run in a container by the cloud runner: " + ", ".join(checked)},
            "data_use": {"owner": OWNER, "classification": "internal", "allow_repository": True, "allow_history": True,
                         "allowed_tools": ["codex", "aigateway-gpt", "aigateway-gemini"], "allowed_commands": [], "output_roots": [str(reviews)]}}


def tool(*args, env=None, cwd=None):
    cmd = (["node"] if args[0].endswith(".mjs") else [sys.executable]) + [str(HERE / args[0]), *map(str, args[1:])]
    r = subprocess.run(cmd, capture_output=True, text=True, env=env, cwd=cwd)
    print(f"{args[0]} {args[1]}: exit {r.returncode}\n{r.stderr[-3000:]}")
    return r


def spec_review_in(d, goal, folder):
    """The gates read the plan's spec review beside PLAN.md; it isn't committed there, so git is told to look away."""
    dest = Path(d, "goals", goal, "reviews", "spec-review")
    shutil.copytree(Path(folder, "spec-review"), dest, dirs_exist_ok=True)
    with open(Path(d, ".git", "info", "exclude"), "a") as f:
        f.write(f"/goals/{goal}/reviews/\n")


def questions(d, reviews, rid, last):
    """What a clean review still leaves open that the repository can answer; `release` refuses to merge over it. A question
    an earlier review raised closes when this round found its criterion met, the rule EV-012.4 has inside one review."""
    met = {a["criterion"]: n for n, a in enumerate(last.get("acceptance", [])) if a["met"]}
    left = []
    for u in unknowns.current(str(d), root=reviews):
        if u["state"] != "open" or u["needs"] != "repository":
            continue
        if u.get("review") != rid and u.get("criterion") in met:
            unknowns.close(str(d), u["id"], u["revision"], f"round:{rid}:{last['round']}:criterion-{met[u['criterion']]}", rid,
                           settled_by=f"{rid} round {last['round']}", root=reviews)
        else:
            left.append(u["question"])
    return left


def replay(folder):
    """GitHub as `proof` saved it, on this machine only: peer_review.py reads the runs from here as it would from GitHub,
    and nothing else is there. Returns the server."""
    class Saved(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            f = Path(folder, urllib.parse.quote(self.path.split("?")[0].lstrip("/"), safe=""))
            body = f.read_bytes() if f.is_file() else b"{}"
            self.send_response(200 if f.is_file() else 404)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *a):
            pass
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Saved)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server


def review(work, i, out, run=tool):
    out = Path(out).resolve()
    out.mkdir(parents=True, exist_ok=True)
    d = REPOS / read(Path(work, str(i), "item.json"))["goal"] / "repo"
    item, box = unpack(work, i, d)
    spec_review_in(d, item["goal"], box / "goal")
    st, reviews = read(box / "goal" / "state.json"), out / "reviews"
    shutil.copytree(box / "goal" / "reviews", reviews) if (box / "goal" / "reviews").is_dir() else reviews.mkdir()
    env = {**os.environ, "GSTACK_PEER_REVIEW_DIR": str(reviews), "GSTACK_GOAL_LEDGER": str(out / "ledger.jsonl")}
    (out / "ledger.jsonl").touch()
    server, ci = replay(box / "github"), read(box / "ci.json", [])
    env.update(GSTACK_GITHUB_API=f"http://127.0.0.1:{server.server_port}", GITHUB_TOKEN="saved")
    with tempfile.NamedTemporaryFile("w", suffix=".env") as f:
        f.write("AI_GATEWAY_API_KEY=" + os.environ.get("AI_GATEWAY_API_KEY", "") + "\n")
        f.flush()
        env["GSTACK_AIGATEWAY_ENV"] = f.name
        rid = item.get("review_id")
        prior = read(reviews / rid / "state.json", {}) if rid else {}
        if prior.get("outcome") == "blocking_findings" and prior["rounds_used"] < prior["max_rounds"]:
            found = read(reviews / rid / f"round-{prior['rounds_used']}.json", {}).get("findings", [])
            fixed = [f"{x['id']}=fixed" for x in found if x["severity"] == "blocking"]
            if fixed:
                run("peer_review.py", "disposition", rid, *fixed, env=env)
            r = run("peer_review.py", "round", rid, "--head", f"{d}={item['head']}", *[x for n in ([f"{d}={n}" for n in ci] or ["none"]) for x in ("--ci-run", n)], env=env)
        else:
            brief, plan_text = (ge.at(d, "origin/main", f"goals/{item['goal']}/{f}") for f in ("GOAL.md", "PLAN.md"))
            p, plan_file = reviews / "packet.json", d / "goals" / item["goal"] / "PLAN.md"
            p_data = packet(item, brief, plan_text, d, reviews, st["tests"])
            p_data["tests"]["ci_runs"] = [{"repo": str(d), "run_id": n} for n in ci]
            if st.get("questions"):
                p_data["tests"]["results"] += ". An earlier review of this goal left these open; settle each from the repository: " + " | ".join(st["questions"])
            write(p, p_data)
            run("model_select.mjs", "recommend", p, plan_file, env=env)
            run("packet_coverage.mjs", p, plan_file, env=env)
            rounds = gb.INT.match(gb.sections(brief)["Max review rounds per item"].strip()).group(0)
            before = {x.name for x in reviews.iterdir()}
            r = run("peer_review.py", "open", "--builder", "claude", "--packet", p, "--max-rounds", rounds, env=env)
            made = [x.name for x in reviews.iterdir() if (x / "state.json").is_file() and x.name not in before]
            rid = made[0] if made else None
            if rid and r.returncode == 0:
                r = run("peer_review.py", "round", rid, env=env)
        note = (r.stderr or r.stdout)[-1500:]
    server.shutdown()
    server.server_close()
    now = read(reviews / rid / "state.json", {}) if rid else {}
    last = read(reviews / rid / f"round-{now.get('rounds_used')}.json", {}) if rid else {}
    moved = (rid, now.get("rounds_used")) != (item.get("review_id"), prior.get("rounds_used"))
    outcome = last.get("outcome", "error") if moved else "error"     # the round's own record: `round` exits 1 on findings too
    write(out / "result.json", {"review_id": rid, "outcome": outcome, "head": item["head"], "note": note,
                                "questions": questions(d, reviews, rid, last) if outcome in CLEAN else [],
                                "findings": [f"{x['id']} {x.get('file')}:{x.get('line')}: {x['what']}" for x in last.get("findings", []) if x["severity"] == "blocking"]
                                + [f"not met: {x}" for x in last.get("unmet_acceptance", [])]})


def holdout(work, i, out):
    d = Path(tempfile.mkdtemp()) / "repo"
    item, box = unpack(work, i, d)
    key = os.environ.pop("GSTACK_CLOUD_HOLDOUT_KEY", "")
    with tempfile.TemporaryDirectory() as t:
        Path(t, "key.pem").touch(mode=0o600)
        Path(t, "key.pem").write_text(key.strip() + "\n")
        r = subprocess.run(["openssl", "smime", "-decrypt", "-binary", "-inform", "PEM", "-in", str(box / "goal" / "holdout.enc"),
                            "-inkey", f"{t}/key.pem", "-out", f"{t}/holdout.py"], capture_output=True, text=True)
        Path(t, "key.pem").unlink()
        got = {} if r.returncode else goal_local.check(d, item["goal"], item["head"], f"{t}/holdout.py", base="origin/main")
    said = (got.get("holdout") or {}).get("result")
    # the sealed test's own words stay here: neither the log nor the record holds more than one of these fixed answers
    result = "passed" if got.get("passed") else "failed" if said == "failed" else "error"
    write(Path(out, "result.json"), {"result": result, "head": item["head"], "why": "" if result != "error" else
                                     "it couldn't be decrypted" if r.returncode else
                                     {"passed": "a goal test or the envelope failed beside it", "refused": "it isn't the file holdout.sha256 names",
                                      "did_not_report": "its container didn't report"}.get(said, "the checks around it couldn't run")})
    print(f"holdout: {result}")


# --- settle -------------------------------------------------------------------------------------------------------

def stop(folder, st, why, final=False):
    st.update(was=st["phase"], phase="blocked", why=why, final=final)
    where = f"{folder.parent.name.replace('__', '/', 1)}/{folder.name}"
    tell(folder, st, f"Stopped: {folder.name}", f"The cloud runner stopped `{where}`.\n\n{why}\n\n" + (
        "This goal can't be resumed: a failed sealed test ends it (XE-049.6)." if final else
        f"To go on after the cause is dealt with, run the {WORKFLOW} workflow with `resume` set to `{where}`."))
    write(folder / "state.json", st)


def tell(folder, st, title, body, close=False):
    """Record what the owner has to hear about this ending, then say it. The number is the same when a run that died
    before its record is repeated, so the repeat finds the issue the first one wrote."""
    st["endings"] = st.get("endings", 0) + 1
    st.setdefault("notices", []).append(
        {"title": title, "body": f"{body[:60000]}\n\n<!-- {folder.parent.name}/{folder.name} ending {st['endings']} -->", "close": close})
    print(f"{title}\n{body}")
    notify(st)


def pages(call, path, key=None):
    """Every page of a GitHub list; `key` names the list where the answer wraps it."""
    out, page = [], 1
    while True:
        got = call("GET", f"{path}{'&' if '?' in path else '?'}per_page=100&page={page}") or []
        got = got[key] if key and got else got
        if not got:
            return out
        out, page = out + got, page + 1


def notify(st):
    """One issue in the runner's own repository for each ending. What GitHub doesn't take stays in `notices` for a later run,
    through a resume too."""
    home = os.environ.get("GITHUB_REPOSITORY")
    try:
        call = watch.rest(os.environ["RUNS_TOKEN"])
        there = pages(call, f"repos/{home}/issues?state=all")
        while st["notices"]:
            note = st["notices"][0]
            mark = note["body"].rsplit("\n", 1)[1]
            made = next((x for x in there if mark in (x.get("body") or "")), None)
            made = made or call("POST", f"repos/{home}/issues", {"title": note["title"], "body": note["body"], "assignees": [OWNER]})
            if note["close"]:
                call("PATCH", f"repos/{home}/issues/{made['number']}", {"state": "closed"})
            st["notices"].pop(0)
    except Exception as e:
        print(f"::error::the issue wasn't written, a later run tries again: {type(e).__name__}: {e}")


def judge(checked, before):
    """Why this build isn't kept, or None: a file outside the envelope, or a test that held and no longer does."""
    if not checked:
        return "the checks didn't report"
    if checked.get("error") or checked.get("tests_error"):
        return f"the checks couldn't run: {checked.get('error') or checked['tests_error']}"
    errors = (checked.get("envelope") or {"errors": ["the envelope wasn't checked"]})["errors"]
    if errors:
        return "outside what the goal allows: " + "; ".join(errors[:10])
    broken = sorted(t for t, v in checked["tests"].items() if v["result"] != "passed" and (v["kind"] == "invariant" or t in before))
    if broken or not checked["tests"]:
        return "these goal tests held before and fail now: " + ", ".join(broken) if broken else "no goal test ran"


def after_build(st, item, result, checked, n_items):
    """The state a build leads to: (new state fields, whether its commits are kept). Pure, so it can be tested."""
    why = judge(checked, st["tests"])
    if why:
        return {"attempts": st["attempts"] + 1, "feedback": why}, False
    passing = sorted(t for t, v in checked["tests"].items() if v["result"] == "passed")
    failing = sorted(set(checked["tests"]) - set(passing))
    changed, done = checked["head"] != item["start"], result["outcome"] == "done"
    up = {"head": checked["head"], "tests": passing, "phase": "build", "feedback": result["note"], "item": st["item"]}
    if item["task"] == "item" and done and (changed or st["head"]):      # an earlier item may have built this one too
        up["item"] += 1
        up["feedback"] = None
    gained = up["item"] > st["item"] or (changed and (len(passing) > len(st["tests"]) or item["task"] == "sync"))
    if up["item"] > n_items and not failing and (done or gained):
        up.update(phase="review", feedback=None)
        gained = gained or changed
    elif up["item"] > n_items:
        up["feedback"] = f"these goal tests still fail: {', '.join(failing)}\n{result['note']}\n{st.get('feedback') or ''}"[:8000]
    up["attempts"] = 0 if gained else st["attempts"] + 1
    return up, changed


def ready(call, repo, head):
    """(state, names) of the pull request's checks at `head`, check runs and commit statuses alike: wait, failed or green."""
    runs = pages(call, f"repos/{repo}/commits/{head}/check-runs", "check_runs")
    runs += [{"name": s["context"], "status": "in_progress" if s["state"] == "pending" else "completed", "conclusion": s["state"]}
             for s in pages(call, f"repos/{repo}/commits/{head}/status", "statuses")
             if s["context"] != STATUS_CONTEXT]             # ours, pending for a closed lane: `release` judges the lane itself
    failed = sorted({r["name"] for r in runs if r["status"] == "completed" and r["conclusion"] not in ("success", "neutral", "skipped")})
    required = watch.required_checks(call, repo, "main")
    missing = ["the list of required checks, which couldn't be read"] if required is None else sorted(
        set(required) - {STATUS_CONTEXT} - {r["name"] for r in runs if r["status"] == "completed"})
    waiting = sorted({*missing, *(r["name"] for r in runs if r["status"] != "completed")})
    return ("failed", failed) if failed else ("wait", waiting) if waiting else ("green", [])


def merge(folder, st, item, d, token, env, run=tool, call=None):
    """Open the goal's pull request, and on a later run merge it. The release gates are peer_review.py's own."""
    call = call or watch.rest(token)
    repo, goal, head = item["repo"], item["goal"], st["head"]
    if not st.get("pr"):
        if not has(d, "origin/main", head):              # d is a clone made a moment ago; the next run brings main in
            return "main moved: back to be tested and reviewed with it"
        body = (f"Built unattended by the gstack cloud runner from the approved goal in `goals/{goal}/`, in local mode.\n\n"
                    f"- Head tested, reviewed and merged: {head}\n- Goal tests: all {len(st['tests'])} pass\n- Sealed test: passed\n- Review: {st['review_id']}\n\n"
                "🤖 Generated with [Claude Code](https://claude.com/claude-code)")
        same = call("GET", f"repos/{repo}/pulls?state=open&base=main&head={repo.split('/')[0]}:goal/{goal}")
        made = call("PATCH", f"repos/{repo}/pulls/{same[0]['number']}", {"body": body}) if same else call("POST", f"repos/{repo}/pulls", {
            "title": f"{goal}: the built goal", "head": f"goal/{goal}", "base": "main", "body": body})
        git(d, "fetch", "-q", "origin", "main", env=env)
        if not has(d, "origin/main", head):              # it moved while the pull request was being opened; the next one adopts it
            return "main moved: back to be tested and reviewed with it"
        st.update(pr=made["number"], waits=0)
        return "opened"
    pull = call("GET", f"repos/{repo}/pulls/{st['pr']}")
    if pull["head"]["sha"] != head:                      # merged by someone else at another commit is no success of ours either
        return stop(folder, st, f"pull request {repo}#{st['pr']} was {'merged' if pull['merged'] else 'moved'} at {pull['head']['sha'][:12]}, "
                    f"which isn't the tested and reviewed head {head[:12]}")
    if not pull["merged"]:
        if pull["state"] != "open":
            return stop(folder, st, f"pull request {repo}#{st['pr']} was closed")
        state, names = ready(call, repo, head)
        if state == "wait" and st["waits"] < 12:
            st["waits"] += 1
            return "waiting for checks"
        if state != "green":
            st.update(phase="build", pr=None, attempts=st["attempts"] + 1, feedback=f"checks on the pull request failed or never ended: {', '.join(names)}")
            return "checks failed"
        spec_review_in(d, goal, folder)
        git(d, "checkout", "-q", "-B", f"goal/{goal}", head)   # release reads the open questions of the branch it is on
    renv = {**env, "GSTACK_PEER_REVIEW_DIR": str(folder / "reviews")}
    if not pull["merged"]:
        r = run("peer_review.py", "release", st["review_id"], "--target", "main", "--pr", st["pr"], env=renv, cwd=d)
        if r.returncode:
            return stop(folder, st, f"the release gate refused {repo}#{st['pr']}: {(r.stderr or r.stdout)[-1500:]}")
        try:
            call("PUT", f"repos/{repo}/pulls/{st['pr']}/merge", {"sha": head, "merge_method": "merge"})
        except urllib.error.HTTPError as e:
            st.update(phase="build", pr=None, attempts=st["attempts"] + 1, feedback=f"GitHub refused the merge ({e.code}): {e.read().decode(errors='replace')[:500]}")
            return "refused"
    r = run("peer_review.py", "record-release", st["review_id"], "--repo", d, "--pr", st["pr"], env=renv, cwd=d)
    st.update(phase="done", recorded=r.returncode == 0, ended=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()))
    total = goal_spend.status(folder / "ledger.jsonl", ge.at(d, "origin/main", f"goals/{goal}/GOAL.md"))[2]["total"]
    tell(folder, st, f"Merged: {goal}", f"https://github.com/{repo}/pull/{st['pr']} is merged at {head}, after its tests, review and sealed test passed. "
         f"It cost ${total} in model calls and {st['minutes']} runner minutes." + ("" if st["recorded"] else "\n\nThe release record wasn't written: " + r.stderr[-800:]), close=True)
    return "merged"


def settle_one(runs, folder, item, got, d):
    st = read(folder / "state.json")
    ledger = folder / "ledger.jsonl"
    flight = st.pop("inflight")
    st["minutes"] += max(1, int(time.time() - flight["at"]) // 60)
    result, checked = read(got / "result.json"), read(got / "check.json")
    phase = item["phase"]
    if phase in ("build", "merge"):
        token, env = clone(item["repo"], d, SETTLE)
    if phase == "build":
        if not st["head"]:
            st["tests"] = (checked or {}).get("before") or []
        cost = (result or {}).get("cost")
        charge(ledger, cost if isinstance(cost, (int, float)) and 0 <= cost else flight["usd"])
        n = len(plan_items(ge.at(d, "origin/main", f"goals/{item['goal']}/PLAN.md")))
        up, keep = after_build(st, item, result or {"outcome": "partial", "note": "the session didn't report"}, checked, n)
        if keep:
            git(d, "fetch", "-q", str((got / "built.bundle").resolve()), "HEAD")
            if git(d, "rev-parse", "FETCH_HEAD") != up["head"] or (st["head"] and not has(d, st["head"], up["head"])):
                raise RuntimeError("the bundle isn't the head that was checked")
            st.update(next=up, attempts=st["attempts"] + 1)     # the attempt counts if the push never lands
            write(folder / "state.json", st)
            save(runs, f"{item['goal']}: about to push {up['head'][:12]}")
            git(d, "push", "-q", "origin", f"{up['head']}:refs/heads/goal/{item['goal']}", env=env)
            st.pop("next")
        elif up.get("head") and not st["head"]:
            up["head"] = None                            # nothing built yet, so there's no branch to be at
        st.update(up)
    elif phase == "review":
        free = result and result["outcome"] in UNREADABLE and st.get("unreadable", 0) < UNREADABLE_FREE     # XE-095.4
        counter = "unreadable" if free else "rounds"
        st[counter] = st.get(counter, 0) + 1
        if not result:
            charge(ledger, flight["usd"])
            result = {"outcome": "error", "note": "the review didn't report", "review_id": None}
        else:
            calls = [json.loads(x) for x in (got / "ledger.jsonl").read_text().splitlines()]
            priced = [x for x in calls if x["cost"] is not None]
            with open(ledger, "a") as f:
                f.writelines(json.dumps(x) + "\n" for x in priced)
            if len(priced) < len(calls):                 # an answer that never came may still be billed: keep the rest of what was held for it
                charge(ledger, max(Decimal(0), Decimal(flight["usd"]) - sum(Decimal(str(x["cost"])) for x in priced)))
            shutil.rmtree(folder / "reviews", ignore_errors=True)
            shutil.copytree(got / "reviews", folder / "reviews")
        if result["review_id"]:
            st["review_id"] = result["review_id"]
        st["questions"] = result.get("questions") or []
        if result["outcome"] in CLEAN and st["questions"]:   # another review of the same head has to settle them
            st.update(attempts=st["attempts"] + 1, feedback="a clean review left these open:\n- " + "\n- ".join(st["questions"]))
        elif result["outcome"] in CLEAN:
            st.update(phase="holdout", attempts=0, feedback=None)
        elif result["outcome"] in ("blocking_findings", "rounds_exhausted"):
            st.update(phase="build", feedback="an independent review found:\n- " + "\n- ".join(result["findings"]))
        else:
            st.update(attempts=st["attempts"] + 1, feedback=f"the review didn't run: {result['note']}")
    elif phase == "holdout":
        verdict = (result or {}).get("result")
        if verdict == "failed":
            return stop(folder, st, "the sealed test failed at the reviewed head. Nothing was merged.", final=True)
        if verdict == "passed" and result["head"] == st["head"]:
            st.update(phase="merge", attempts=0)
        else:
            st.update(attempts=st["attempts"] + 1, feedback=f"the sealed test didn't run: {(result or {}).get('why')}")
    elif phase == "merge":
        print(merge(folder, st, item, d, token, env))
    if st["phase"] != "blocked":
        write(folder / "state.json", st)


def settle(runs, work, results):
    runs, again, failed = Path(runs).resolve(), False, False     # release runs in another folder
    for box in sorted(Path(work).iterdir(), key=lambda p: p.name):
        item = read(box / "item.json")
        folder, d = runs / item["folder"], REPOS / item["goal"] / "repo"
        try:
            settle_one(runs, folder, item, Path(results, box.name), d)
        except (Exception, SystemExit) as e:             # the recorded step stays in flight; plan charges and counts it
            print(f"::error::{item['repo']} {item['goal']}: {type(e).__name__}: {str(e)[:800]}")
            undo(runs, folder)
            failed = again = True
            continue
        st = read(folder / "state.json")
        save(runs, f"{item['goal']}: {item['phase']} settled, now {st['phase']}")
        print(f"{item['repo']} {item['goal']}: {item['phase']} -> {st['phase']}, item {st['item']}, attempts {st['attempts']}")
        again = again or (st["phase"] in ACTIVE and not (st["phase"] == "merge" and st.get("pr")))
    if again and os.environ.get("RUNS_TOKEN"):           # the next step now; the schedule is what catches a missed one
        watch.rest(os.environ["RUNS_TOKEN"])("POST", f"repos/{os.environ['GITHUB_REPOSITORY']}/actions/workflows/{WORKFLOW}/dispatches", {"ref": "main"})
    return 1 if failed else 0


# --- seal ---------------------------------------------------------------------------------------------------------

def seal(repo_dir, goal, runs):
    import hashlib
    if not ge.GOAL_ID.match(goal):
        sys.exit(f"not a goal id: {goal}")
    source = Path(os.environ.get("GSTACK_GOAL_HOLDOUTS") or Path.home() / ".goal-holdouts") / f"{goal}.py"
    folder, want = Path(repo_dir, "goals", goal), Path(repo_dir, "goals", goal, "holdout.sha256").read_text().strip()
    if hashlib.sha256(source.read_bytes()).hexdigest() != want:
        sys.exit("refused: the holdout file isn't the one holdout.sha256 names")
    import spec_review
    ok, reason = spec_review.check(folder / "PLAN.md")
    if not ok:
        sys.exit(f"refused: {reason}")
    import peer_review
    name = peer_review.github_name(str(Path(repo_dir).resolve()))
    if name.split("/")[0].lower() != peer_review.github_name(str(Path(runs).resolve())).split("/")[0].lower():
        sys.exit(f"refused: {name} belongs to another organization than the runner, whose readers would see its source")
    dest = Path(runs, name.replace("/", "__"), goal)
    if (dest / "state.json").exists():
        sys.exit(f"refused: {name} {goal} has already started")
    dest.mkdir(parents=True, exist_ok=True)
    subprocess.run(["openssl", "smime", "-encrypt", "-aes256", "-binary", "-outform", "PEM", "-in", str(source),
                    "-out", str(dest / "holdout.enc"), str(Path(runs, "holdout-cert.pem"))], check=True)
    shutil.copytree(folder / "reviews" / "spec-review", dest / "spec-review", dirs_exist_ok=True)
    git(runs, "add", str(dest.resolve()))
    git(runs, "commit", "-q", "-m", f"{goal}: sealed for the cloud runner")
    print(f"queued {name} {goal}; push the runs branch. It starts once the goal is approved and merged")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("seal"); s.add_argument("repo_dir"); s.add_argument("goal"); s.add_argument("--runs", required=True)
    p = sub.add_parser("plan"); p.add_argument("--runs", required=True); p.add_argument("--work", required=True); p.add_argument("--resume")
    for name in ("build", "check", "review", "holdout"):
        x = sub.add_parser(name); x.add_argument("--work", required=True); x.add_argument("--item", type=int, required=True); x.add_argument("--out", required=True)
        if name == "check":
            x.add_argument("--built", required=True)
    t = sub.add_parser("settle"); t.add_argument("--runs", required=True); t.add_argument("--work", required=True); t.add_argument("--results", required=True)
    a = ap.parse_args(argv)
    if a.cmd == "seal":
        return seal(a.repo_dir, a.goal, a.runs)
    if a.cmd == "plan":
        out = plan(a.runs, a.work, a.resume)
        with open(os.environ.get("GITHUB_OUTPUT", os.devnull), "a") as f:
            f.writelines(f"{k}={json.dumps(v)}\n" for k, v in out.items())
        return 0
    if a.cmd == "settle":
        return settle(a.runs, a.work, a.results)
    if a.cmd == "check":
        return check(a.work, a.item, a.built, a.out)
    globals()[a.cmd](a.work, a.item, a.out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
