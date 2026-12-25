#!/usr/bin/env python3
"""GO-003: the goal runner. The agent drives a goal with it, one step at a time, under
`agent_token.py exec --` so git and the GitHub API act as the bot.

  goal_run.py start <id> --pr N --builder <family>/<model> [--repo owner/name]
        verifies the goal (GO-001.3), refuses a builder from the family that drafted or read the
        goal tests and a token with a secrets permission (GO-003.3), opens goal/<id> from main
  goal_run.py next <id>
        exit 0 with the next PLAN.md item (JSON) to build and commit straight onto goal/<id> (XE-049.5: no pull
        request and no review per item; the whole-goal review gates the goal pull request), or
        with {"step": "finish"} when every goal test passes; exit 3 while a judgment call waits for
        Dorian; exit 1 with the outcome when the run has ended (stopped or exhausted). Checks, in order: HALT on main (GO-004.3), the goal folder
        unchanged on main (GO-002.5), the spend ledger (GO-004.2), Max items.
  goal_run.py merged <id> --item N --head <sha> --unsure <text> [--review <review-id>]
        after item N's commits were pushed to goal/<id>, now at <sha> (XE-049.5): refuses a head that doesn't
        descend from the last recorded one, runs the goal tests at that head
        and stops the run on a failing invariant or an outcome test that passed and now fails
        (GO-003.4). N must be the item `next` issued and <sha> a head not already recorded. --unsure
        is what the agent is least sure of in the item, for its digest (GO-006.1); --review names the
        item's review, whose blocking findings' files are compared with the previous item's
  goal_run.py brief-check <id> --item N --brief <file>
        XE-049.16: a fresh model reads item N's builder brief (brief_check.py) and its entries are kept in run state;
        `next` won't hand out item N (or a swarm with it) until every entry is settled
  goal_run.py settle <id> --item N --entry B<k> --as settled|needs_dorian --how <text>
        the coordinator settles one entry: `settled` with the change it made to the builder's brief (or Dorian's
        words), `needs_dorian` with the question only he can answer (it reaches him; the item waits)
  goal_run.py why <id> --failure <text> --answer <text> [--item N] [--family <answering agent's family>]
        XE-049.17: the failing agent's answer to "why did you make that choice?", with the failure it quotes; it
        goes into the run record, to Dorian, and into the brief of any later attempt at the item
  goal_run.py blocked <id> --item N --reason <text> [--cause build|rounds_exhausted|other]
        GO-017, a parallel run only: item N can't go on; Dorian is told at once (a review cap escalates as
        review_cap) and independent items continue. failed ends the run once nothing else can proceed
  goal_run.py failed <id> --item N --reason <text> [--cause <the same three>]
        item N's build ended without a merge (rounds_exhausted, review_unavailable, ...): the run
        stops with that reason
  goal_run.py call <id> --question <text> --options <json list> --proposed-by <fam/model>
                  --framed-by <fam/model> --head <sha>
        records a judgment call (GO-005): code types the change at <sha> and names the decider
  goal_run.py council <id> --call N --votes <json list>
        the council's two votes on an in_envelope_code call: unanimous decides, split escalates
  goal_run.py answer <id> --call N --choice <option> --words <Dorian's words>
        Dorian's answer to a call that's his; until then `next` exits 3 and the run waits
  goal_run.py finalize <id> [--repo owner/name]
        every goal test passes: commits the run record, goal-runs/<id>/RESULT.md, the approved holdout
        and, when the brief's Release companion is marketplace, the marketplace's top-level version
        bumped above main's, as one commit straight onto goal/<id> (GO-003.7, XE-049.5); no pull request
  goal_run.py propose <id> [--repo owner/name]
        after finalize: opens the goal pull request from goal/<id> into main, which the goal checks,
        the holdout and a fresh cross-vendor review gate
  goal_run.py sync <id>
        main moved while the goal pull request is open: merges main into goal/<id> on the finalized head,
        bumps the top-level version again above main's when it moves on the goal branch, pushes, and
        rebinds the goal pull request through resync (GO-004.1 as amended by XE-049.5)
  goal_run.py may <id> --action <class> --resource <r> [--head <sha> --review <review-id> --pr <n>] [--repo owner/name]
        before every push, pull request, merge or outside call the agent makes in a run (GO-005.4, .5):
        exit 0 if the goal ledger grants it (an item merge: into goal/<id>, after a clean review at
        <sha>); exit 1 if it's Dorian's, or if what a push, pull request or merge sets off changed
        since the start, which stops the run. Resources: vcs.push <branch>; pr.open <base><-<head>;
        merge <target>; net.connect <host>; review.send_code <tool>; external.model_call <model>
  goal_run.py resync <id> --head <sha>
  goal_run.py resume <id> [--repo owner/name]
        GO-003.12: pick the delivery up from its persisted record: re-observe GitHub and the review
        records, record a merge only from GitHub's own answer, and print the next supervisor action with
        delivery_status; an unreadable budget or authority record blocks; a goal-run token is required
        the goal pull request's head moved because a sync from main merged into goal/<id>
        (GO-004.1): accepts the new head only if it merges the recorded head with a commit on main,
        keeps the run record and passes the envelope check
  goal_run.py refused <id> --pr N [--repo owner/name]
        a pull request into goal/<id> that goal-envelope refused: escalates a change outside the
        envelope (GO-006.2), quoting GitHub's own check output, not the agent's words, into the run
        record; the run holds until Dorian acknowledges it
  goal_run.py holdout-failed <id> --detail <text>
        goal-holdout failed on the goal pull request: escalates and ends the run (GO-003.6, GO-006.2); the
        next goal is Dorian's (XE-049.6 retired GO-011.9's successors)
  goal_run.py review-failed <id> --review <review id> --detail <text>
        the whole-goal review blocked after finalize, where no fix can land: ends the run the same way
  goal_run.py ack <id> --escalation N --words <Dorian's words>
        Dorian's acknowledgement of an escalation that holds the run; until then `next` exits 3
  Every command also prints {"messages": [...]}, when there are new ones: GO-006's digests and
  escalations, for the agent to relay to Dorian. They're kept in the run record either way.
  goal_run.py stop <id> --reason <text>
        ends a run that hasn't ended, e.g. when goal-holdout fails (a possible reward hack, GO-003.6)
  goal_run.py complete <id> --pr N --merge <sha> [--repo owner/name]
        records the goal merge once GitHub shows the goal pull request from goal/<id> merged into main
        as <sha> at the finalized head (GO-003.8); with a delivery record the run stays open and
        `resume` ends it once the release record and the checkouts are observed (GO-012.4)
  goal_run.py record <id>
        prints the run record, goal-runs/<id>/RESULT.md

Run it from a checkout of the repository it governs; an installed plugin copy has no main,
CODEOWNERS or goal folder to read and refuses. State lives in GSTACK_GOAL_RUN_DIR/<id>/ (a durable folder, like the review records): state.json,
the frozen copy of the approved goal folder, and the spend ledger. Every exit but 0 means stop.
"""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
if not (Path(__file__).resolve().parents[3] / ".github" / "CODEOWNERS").is_file():
    # an installed plugin copy has no repository around it: the runner reads main, CODEOWNERS and
    # the goal folder from the checkout it lives in, so it runs only from inside one
    sys.exit("goal_run.py runs from a checkout of the repository it governs "
             "(plugins/gstack-execution/scripts/goal_run.py there), not from an installed plugin copy")
import goal_brief as gb  # noqa: E402
import goal_envelope as ge  # noqa: E402
import goal_spend as gs  # noqa: E402
import goal_calls as gcalls  # noqa: E402
import goal_guard as gguard  # noqa: E402

OUTCOMES = ("complete", "stopped", "exhausted")
def _origin_repo():
    """owner/name of the checkout goal_run.py lives in, from origin: the governed repository (GO-008)."""
    r = subprocess.run(["git", "-C", str(Path(__file__).resolve().parents[3]), "remote", "get-url", "origin"],
                       capture_output=True, text=True)
    m = re.search(r"github\.com[:/]([\w.-]+/[\w.-]+?)(?:\.git)?$", r.stdout.strip())
    return m.group(1) if m else "MoxyWolfLLC/moxywolf-plugins"


REPO = _origin_repo()


def checkout_repo(repo, repo_name):
    """GO-012.1 (review F2): the governed repository is the one the supplied checkout's origin names,
    a github.com repository. `repo_name` may only agree with it. A checkout with no origin, or one
    that isn't on github.com, is refused: a label is never written in its place."""
    import goal_delivery
    r = subprocess.run(["git", "-C", str(repo), "remote", "get-url", "origin"], capture_output=True, text=True)
    url = r.stdout.strip() if r.returncode == 0 else ""
    # review F2 (round 3): the whole URL must be a github.com remote (goal_delivery.GITHUB_REMOTE, one home,
    # matched in full), so a local mirror path or another host that merely contains "github.com/o/r" is refused
    if not goal_delivery.github_repo(url):
        raise Refused(f"the checkout's origin {url or 'is unset and'} names no github.com repository; a goal run is "
                      "governed by the repository its checkout's origin names")
    name = goal_delivery.GITHUB_REMOTE.fullmatch(url).group(1)      # as spelled, case kept
    if repo_name and name.lower() != repo_name.lower():
        raise Refused(f"the checkout's origin is {name}, not {repo_name}; the delivery record names the checkout's repository")
    return name


Refused = gguard.Refused


def run_dir(goal_id):
    root = os.environ.get("GSTACK_GOAL_RUN_DIR")
    if not root:
        raise Refused("set GSTACK_GOAL_RUN_DIR to a durable folder (the vault), not the session's home")
    if not ge.GOAL_ID.match(goal_id):
        raise Refused(f"goal id must be lowercase letters, digits and hyphens, got: {goal_id}")
    return Path(root, goal_id)


RUN_CAP = 3   # GO-031: goal runs in progress at once (council line 0245ff182f8f)
VERSION = re.compile(r"^(.+)-([1-9][0-9]*)$")


def runs_in_progress():
    """GO-031: the goal ids whose run folder holds a state.json with a null outcome, sorted. A folder
    with no state.json isn't a run; a state.json that can't be read as an object with an outcome refuses.
    ponytail: a crashed run with no outcome counts until `goal_run.py stop` ends it."""
    root = os.environ.get("GSTACK_GOAL_RUN_DIR")
    if not root:
        raise Refused("set GSTACK_GOAL_RUN_DIR to a durable folder (the vault), not the session's home")
    running = []
    for d in sorted(Path(root).iterdir()) if Path(root).is_dir() else ():
        f = d / "state.json"
        if not d.is_dir() or not f.is_file():
            continue
        try:
            s = json.loads(f.read_text())
            if not isinstance(s, dict) or "outcome" not in s:
                raise ValueError(f)
        except (OSError, ValueError):
            raise Refused(f"cannot read {f}")
        if s["outcome"] is None:
            running.append(d.name)
    return sorted(running)


def start_check(goal_id):
    """GO-031: before start fetches, verifies or writes anything: every run's state is read, this goal's
    too (review F3), then this goal's own run and the cap refuse. The CLI calls it before its token
    and permission checks (review F4)."""
    running = runs_in_progress()
    if goal_id in running:
        raise Refused(f"{goal_id} already has a run in progress")
    if len(running) >= RUN_CAP:
        raise Refused(f"{len(running)} goal runs are in progress: {', '.join(running)}")


def earlier_versions(goal_id):
    """GO-031: `<base>` and `<base>-2` .. `<base>-(n-1)` for `<base>-<n>`, n of 2 or more; else none."""
    m = VERSION.match(goal_id)
    if not m or int(m.group(2)) < 2:
        return set()
    base, n = m.group(1), int(m.group(2))
    return {base} | {f"{base}-{k}" for k in range(2, n)}


def superseded(goal_id, prs):
    """GO-031: the numbers, ascending, of the open pull requests into main whose head is exactly an
    earlier version's goal branch."""
    heads = {f"goal/{v}" for v in earlier_versions(goal_id)}
    return sorted(p["number"] for p in prs if isinstance(p, dict) and p.get("state") == "open"
                  and p.get("base") == "main" and p.get("head") in heads)


def load(goal_id):
    f = run_dir(goal_id) / "state.json"
    if not f.is_file():
        raise Refused(f"no run of {goal_id}; start it first")
    return json.loads(f.read_text())


def save(state):
    d = run_dir(state["goal"])
    d.mkdir(parents=True, exist_ok=True)
    tmp = d / "state.json.tmp"
    tmp.write_text(json.dumps(state, indent=1))
    tmp.replace(d / "state.json")


def plan_items(text):
    """[(title, [criteria])] from a PLAN.md that goal_brief.py check accepted."""
    items = []
    for line in text.splitlines():
        if re.match(r"^\d+\.\s+\S", line):
            items.append([re.sub(r"^\d+\.\s+", "", line).strip(), []])
        elif items and re.match(r"^\s+[-*]\s+\S", line):
            items[-1][1].append(re.sub(r"^\s+[-*]\s+", "", line).strip())
    return items


def granted_beyond(granted):
    """Permissions a goal run's token must not hold: anything reaching secrets (GO-003.3) and the
    workflows permission (GO-003.5), so no workflow of the agent's runs before a merge-time check."""
    return sorted(k for k in granted if "secret" in k.lower() or k == "workflows")


def tree_on(repo, ref, goal_id):
    r = subprocess.run(["git", "-C", str(repo), "rev-parse", "--verify", "--quiet", f"{ref}:goals/{goal_id}"],
                       capture_output=True, text=True)
    return r.stdout.strip() or None


def start(repo, goal_id, pr, builder, verify, granted, create_branch, base="origin/main", repo_name=REPO, *, environments,
          list_prs=None, close_pr=None):
    d = run_dir(goal_id)
    start_check(goal_id)                               # GO-031: before anything is fetched or written
    if base.startswith("origin/"):                     # GO-005.5 assesses current main, so fetch it first
        b = base.split("/", 1)[1]
        try:
            ge.git(repo, "fetch", "--no-tags", "origin", f"+refs/heads/{b}:refs/remotes/{base}")
        except SystemExit as e:
            raise Refused(f"can't fetch {b} to check what the run would set off: {e}")
    import goal_successor as gsucc
    if gsucc.SUCCESSOR.match(goal_id):                 # XE-049.6: no successor starts without Dorian's word
        raise Refused(f"{goal_id} is a successor goal; successors are retired (XE-049.6), the next goal is one Dorian approves")
    record, errors = verify(goal_id, pr, repo_name)
    if errors:
        raise Refused("verify refused the goal: " + "; ".join(errors))
    family = builder.split("/", 1)[0].lower()
    if family in record["drafted_by"] or family == record["read_by"]:
        raise Refused(f"the builder's family {family} drafted or read the goal tests "
                      f"(drafted by {sorted(record['drafted_by'])}, read by {record['read_by']})")
    if granted_beyond(granted):
        raise Refused(f"the token holds {granted_beyond(granted)}; a goal run's token holds contents and "
                      f"pull_requests only")
    if tree_on(repo, base, goal_id) != record["tree"]:
        raise Refused(f"goals/{goal_id}/ on {base} isn't the tree Dorian approved; fetch main")
    main_sha = ge.git(repo, "rev-parse", f"{base}^{{commit}}").strip()
    goal = d / "goal"
    if goal.exists():
        shutil.rmtree(goal)
    goal.mkdir(parents=True)
    archive = subprocess.run(["git", "-C", str(repo), "archive", record["tree"]], capture_output=True, check=True).stdout
    subprocess.run(["tar", "-x", "-C", str(goal)], input=archive, check=True)
    brief = (goal / "GOAL.md").read_text()
    try:
        named = gb.base_branch(brief)
    except ValueError as e:
        raise Refused(f"the brief's {e}")
    if named != "main":                                # GO-034: onboarded mode's gates live on main
        raise Refused(f"the brief names base branch {named}; onboarded goal mode runs against main only. "
                      f"Run this goal in local mode (goal_local.py, /gstack-goal's local mode section)")
    problems, triggers = gguard.assess(repo, base, brief, environments())    # GO-005.5
    if problems:
        raise Refused("a goal push, pull request or merge would set off more than the checks: " + "; ".join(problems))
    budgets, cap, max_calls = gs.limits(brief)
    secs = gb.sections(brief)
    state = {"goal": goal_id, "pr": pr, "builder": builder, "tree": record["tree"], "approved_head": record["head"],
             "review_id": record["review_id"], "approval_pr": record.get("approval_pr", pr),
             "approval_head": record.get("approval_head", record["head"]), "drafted_by": record["drafted_by"], "read_by": record["read_by"],
             "branch": f"goal/{goal_id}", "main_at_start": main_sha,
             "items": [{"n": i + 1, "title": t, "criteria": c} for i, (t, c) in enumerate(plan_items((goal / "PLAN.md").read_text()))],
             "max_items": int(secs["Max items"]), "max_rounds": int(secs["Max review rounds per item"]),
             "tests": gb.goal_tests(secs["Goal tests"], []), "done": [], "passing": [], "results": [],
             "outcome": None, "reason": None, "merge": None, "calls": [], "triggers": triggers, "spent": [],
             "brief_checks": {}, "whys": []}
    if (goal / "DEPS.json").is_file():                 # GO-017: an approved dependency plan runs in parallel
        import swarm
        plan = swarm.load_plan(goal)                   # refuses a cycle, a missing prerequisite or an unordered overlap
        by_id = {i["id"]: i["n"] for i in plan["items"]}
        before = {i["id"]: set(i["start_after"]) | set(i["integrate_after"]) for i in plan["items"]}
        for a, b in plan["order"]:
            before[b].add(a)
        state["parallel"] = {str(i["n"]): {"id": i["id"], "integrate_after": sorted(by_id[x] for x in before[i["id"]])}
                             for i in plan["items"]}
    state["delivery"] = initial_delivery(repo, checkout_repo(repo, repo_name), record, state, secs)    # GO-012.1, before any side effect
    if list_prs and close_pr:                          # GO-031: every other check passed; close superseded run PRs
        try:
            prs = list_prs()
        except Exception as e:
            raise Refused(f"can't read the open pull requests: {e}")
        for n in superseded(goal_id, prs):
            try:
                close_pr(n, f"Superseded by goal {goal_id}.")
            except Exception as e:
                raise Refused(f"could not close superseded pull request #{n}: {e}")
    gguard.open_ledger(d / "ledger.jsonl", goal_id, pr, builder)               # GO-005.4
    gguard.granted(d / "ledger.jsonl", "vcs.push", f"goal/{goal_id}", [])
    create_branch(f"goal/{goal_id}", main_sha)
    (d / "spend.jsonl").touch()
    save(state)
    return state


def initial_delivery(repo, repo_name, record, state, secs):
    """GO-012.1: the delivery record, written by the run that will use it, from the approval `start`
    already verified. One change, `final` (goal/<id> into main); a brief's `## Release companion`
    (`marketplace`, or `none`) now only says whether finalize bumps the top-level version (XE-049.5); `## Required checkouts`
    lists one checkout per line as `name path host branch`. Plan items are not repeated here: the run
    keeps them in items, done and results. Each later phase binds its own fact into `final`
    (GO-012.2): propose the finalized head and pull request, may-merge-main the review id, resume the
    merge GitHub reports."""
    def change(target, final=False):
        return {"repo": repo_name, "path": str(Path(repo).resolve()), "base": state["main_at_start"], "head": None,
                "target": target, "pr": None, "review_id": None, "final": final, "review_attempts": [],
                "original_findings": [], "merge": None, "release_record": None}
    companion = (secs.get("Release companion") or "none").strip().split()[0].lower()
    if companion not in ("none", "marketplace"):
        raise Refused(f"Release companion is {companion!r}; it is `marketplace` or `none`")
    changes = {"final": change("main", final=True)}
    # XE-049.5: the marketplace companion is the top-level version bump, and finalize makes it on the goal
    # branch, so no companion change follows the goal pull request
    state["top_level_bump"] = companion == "marketplace"
    checkouts = []
    for line in (secs.get("Required checkouts") or "").splitlines():
        parts = line.strip().lstrip("-").split()
        if not parts:
            continue
        if len(parts) != 4:
            raise Refused(f"Required checkouts line {line.strip()!r} isn't `name path host branch`")
        if any(c["name"] == parts[0] for c in checkouts):   # review 20261028-075808 F1: observations are keyed by name
            raise Refused(f"Required checkouts names {parts[0]!r} twice; each checkout has one name")
        checkouts.append({"name": parts[0], "path": parts[1], "host": parts[2], "branch": parts[3], "repo": repo_name})
    return {"schema_version": 1, "goal": state["goal"],
            "approval": {"repo": repo_name, "pr": state.get("approval_pr", state["pr"]), "review_id": record["review_id"],
                         "head": state.get("approval_head", record["head"]),
                         "owner": gb.OWNER},
            "max_review_rounds": state["max_rounds"], "active_seconds": 0, "source_bindings": [],
            "changes": changes, "release_companion": None,
            "required_checkouts": checkouts}


def notify(state, kind, text, trigger=None, item=None, waits=False):
    """GO-006: a digest or an escalation, written into the run's state (so the run record carries
    it) and printed by the CLI for the agent to relay to Dorian. A digest never waits; an escalation
    with waits=True holds the run until Dorian acknowledges it."""
    from datetime import datetime, timezone
    msgs = state.setdefault("messages", [])
    msgs.append({"n": len(msgs) + 1, "kind": kind, "trigger": trigger, "item": item, "text": text,
                 "at": datetime.now(timezone.utc).isoformat(timespec="seconds"), "waits": waits,
                 "status": "open" if waits else "noted", "words": None, "delivered": False})
    return msgs[-1]


def escalate(state, trigger, text, waits=False):
    return notify(state, "escalation", text, trigger=trigger, waits=waits)


def digest(state, item=None, unsure=None):
    """GO-006.1: which calls were close, what the agent is least sure of, what changed against the
    brief. Dissent is shown. It asks nothing and gates nothing."""
    close = [c for c in state.get("calls", []) if c.get("dissent")]
    lines = ["Close calls: " + ("none" if not close else
                                "; ".join(f"#{c['n']} {c['question']} ({c['status']}{', ' + c['choice'] if c['choice'] else ''})"
                                          for c in close))]
    lines += [f"  dissent on #{c['n']}: {x}" for c in close for x in c["dissent"]]
    lines.append("Least sure of: " + (unsure or "the agent didn't say"))
    ids = [t for t, _ in state["tests"]]
    d = run_dir(state["goal"])
    _, _, totals = gs.status(d / "spend.jsonl", (d / "goal" / "GOAL.md").read_text())
    lines.append(f"Against the brief: {len(state['done'])} of {len(state['items'])} items merged; "
                 f"{len(set(ids) & set(state['passing']))} of {len(ids)} goal tests passing"
                 + (f" ({', '.join(sorted(set(ids) - set(state['passing'])))} still failing)" if set(ids) - set(state["passing"]) else "")
                 + f"; spend ${totals.get('total', '?')}, {totals.get('calls', '?')} counted calls"
                 + (f"; outcome {state['outcome']}: {state['reason']}" if state["outcome"] else ""))
    head = f"Item {item} merged" if item else f"Run {state['outcome'] or 'ended'}"
    return notify(state, "digest", head + "\n" + "\n".join(lines), item=item)


def end(state, outcome, reason, may_restart=False):
    """`may_restart`: the build itself went wrong, so goal_versions.py restart may start it over (GO-039)."""
    d = run_dir(state["goal"])
    stop, reasons, _ = gs.status(d / "spend.jsonl", (d / "goal" / "GOAL.md").read_text())
    if stop and not any(m["trigger"] == "spend" for m in state.get("messages", [])) \
            and not gs.can_raise(d / "spend.jsonl", (d / "goal" / "GOAL.md").read_text()):
        escalate(state, "spend", "Spend reached its stop: " + "; ".join(reasons))   # whichever path ends the run
    state["outcome"], state["reason"], state["may_restart"] = outcome, reason, may_restart
    last = next((r for r in reversed(state["results"]) if r.get("unsure")), {})
    digest(state, unsure=last.get("unsure"))            # GO-006.1: one at the end, whatever the outcome
    save(state)
    return {"outcome": outcome, "reason": reason}


def outbox(goal_id):
    """Messages not yet printed; printing marks them delivered. Missed ones stay in the record."""
    try:
        state = load(goal_id)
    except Refused:
        return []
    out = [m for m in state.get("messages", []) if not m["delivered"]]
    for m in out:
        m["delivered"] = True
    if out:
        save(state)
    return out


def held(state):
    """Open escalations that hold the run; progress refuses while there are any."""
    return [m for m in state.get("messages", []) if m["kind"] == "escalation" and m["status"] == "open"]


def refuse_if_held(state):
    h = held(state)
    if h:
        raise Refused(f"escalation {h[0]['n']} ({h[0]['trigger']}) holds the run until Dorian acknowledges it")


def acknowledge(goal_id, n, words):
    """Dorian's acknowledgement, in his words, of an escalation that holds the run."""
    state = load(goal_id)
    hit = [m for m in state.get("messages", []) if m["n"] == n and m["kind"] == "escalation"]
    if not hit or hit[0]["status"] != "open":
        raise Refused(f"no open escalation {n}")
    if not str(words or "").strip():
        raise Refused("record Dorian's acknowledgement in his own words")
    hit[0].update(status="acknowledged", words=words)
    save(state)
    return hit[0]


def next_step(repo, goal_id, base="origin/main"):
    state = load(goal_id)
    if state["outcome"]:
        return False, {"outcome": state["outcome"], "reason": state["reason"]}
    d = run_dir(goal_id)
    try:
        if ge.halted(repo, goal_id, base):
            return False, end(state, "stopped", f"goals/{goal_id}/HALT is on main")
        if tree_on(repo, base, goal_id) != state["tree"]:
            return False, end(state, "stopped", f"goals/{goal_id}/ changed on main mid-run; a changed goal is a new goal")
    except SystemExit as e:
        return False, end(state, "stopped", str(e))
    stop, reasons, totals = gs.status(d / "spend.jsonl", (d / "goal" / "GOAL.md").read_text())
    if stop and gs.can_raise(d / "spend.jsonl", (d / "goal" / "GOAL.md").read_text()):   # GA-015: the agent's own call
        return None, {"step": "raise-limit", "why": reasons, "run": "goal_spend.py raise " + f"{d / 'spend.jsonl'} {d / 'goal' / 'GOAL.md'} "
                      "<provider> <new Spend cap> --month-spent <what the service cost this month> --why <reason>; then next again"}
    if stop:
        escalate(state, "spend", "Spend reached its stop: " + "; ".join(reasons))
        return False, end(state, "stopped", "; ".join(reasons))
    pending = gcalls.waiting(state.get("calls", []))
    holds = held(state)
    if pending or holds:                               # GO-005.3, GO-006.2: the run waits for Dorian, it doesn't end
        return None, {"waiting": [{k: c[k] for k in ("n", "question", "options", "type", "type_reasons", "dissent")}
                                  for c in pending],
                      "escalations": [{k: m[k] for k in ("n", "trigger", "text")} for m in holds]}
    import goal_clock   # the time budget (100x-ideas item 4): in wrap-up or over, no new item starts
    if goal_clock.phase(goal_clock.read(str(d))) != "running":
        return True, {"step": "finish", "branch": state["branch"], "spend": totals, "wrap_up": goal_clock.wrap_up(state)}
    ids = [t for t, _ in state["tests"]]
    remaining = [i for i in state["items"] if i["n"] not in state["done"]]
    capped = len(state["done"]) >= state["max_items"]
    # GO-003.3: every plan item is built, even after the goal tests pass; an item the tests don't
    # reach (cloud-review-survives' instructions) is still part of the goal Dorian approved.
    if ids and set(ids) <= set(state["passing"]) and (not remaining or capped):
        return True, {"step": "finish", "branch": state["branch"], "spend": totals}
    if not remaining or capped:
        failing = sorted(set(ids) - set(state["passing"]))
        return False, end(state, "exhausted", f"the plan ran out with goal tests still failing: {failing}", may_restart=not remaining)
    gate = brief_gate(state, remaining if state.get("parallel") else remaining[:1])
    if gate:
        return gate
    if state.get("parallel"):                          # GO-017: the coordinator dispatches; goal_run still gates each merge
        return True, {"step": "swarm", "whys": whys_by_item(state), "items": remaining, "swarm_run": str(d / "swarm"), "goal_dir": str(d / "goal"),
                      "base_branch": state["branch"], "max_rounds": state["max_rounds"], "ledger": str(d / "spend.jsonl"),
                      "spend": totals}
    item = remaining[0]
    return True, {"step": "build", "item": item, "base_branch": state["branch"], "branch_from": f"origin/{state['branch']}",
                  "commit_to": state["branch"],        # XE-049.5: straight onto the goal branch, no item pull request
                  "whys": whys_by_item(state).get(str(item["n"]), []),   # XE-049.17: what earlier attempts said
                  "max_rounds": state["max_rounds"],
                  # MR-001.6: a launched builder reads the routing mode here; the tier itself comes from
                  # model_select.mjs once the item's packet exists
                  "model_routing": "route" if os.environ.get("GSTACK_MODEL_ROUTING") == "route" else "shadow",
                  "ledger": str(d / "spend.jsonl"), "spend": totals}


def brief_gate(state, items):
    """XE-049.16: None when every given item's brief check is settled; otherwise the step that settles it. A run
    started before XE-049.16 has no brief_checks and isn't gated."""
    bc = state.get("brief_checks")
    if bc is None:
        return None
    unchecked = [i["n"] for i in items if str(i["n"]) not in bc]
    if unchecked:
        return True, {"step": "brief_check", "items": unchecked}
    pending = {i["n"]: [e for e in bc[str(i["n"])]["entries"] if e["settlement"] != "settled"] for i in items}
    opened = {n: [e for e in es if e["settlement"] == "open"] for n, es in pending.items()}
    if any(opened.values()):
        return True, {"step": "settle", "entries": {str(n): es for n, es in opened.items() if es}}
    if any(pending.values()):                          # only Dorian can answer these; the items wait
        return None, {"waiting_on_brief": {str(n): es for n, es in pending.items() if es}}
    return None


def _plan_item(state, item):
    if item not in [i["n"] for i in state["items"]] or item in state["done"]:
        raise Refused(f"item {item} isn't an unmerged item of this plan")


def brief_check(goal_id, item, brief, call=None):
    import brief_check as bcheck
    state = load(goal_id)
    if state["outcome"]:
        raise Refused(f"the run already ended: {state['outcome']}")
    _plan_item(state, item)
    try:
        entries = bcheck.check(brief, call)
    except bcheck.Refused as e:
        raise Refused(f"brief check: {e}")
    state.setdefault("brief_checks", {})[str(item)] = {"entries": entries}
    save(state)
    return {"item": item, "entries": entries}


def settle(goal_id, item, entry, how_settled, how):
    state = load(goal_id)
    if how_settled not in ("settled", "needs_dorian") or not how.strip():
        raise Refused("--as is settled or needs_dorian, and --how says the change made or the question for Dorian")
    e = next((x for x in state.get("brief_checks", {}).get(str(item), {}).get("entries", []) if x["id"] == entry), None)
    if e is None:
        raise Refused(f"item {item} has no brief-check entry {entry}")
    e.update(settlement=how_settled, how=how)
    if how_settled == "needs_dorian":                 # GO-006: after approval, only Dorian can settle it; the item waits
        escalate(state, "brief", f"Item {item}'s builder can't launch until you answer. Its brief says "
                                 f"\u201c{e['quote']}\u201d: {how}")
    save(state)
    return {"item": item, "entry": e}


def why(goal_id, failure, answer, item=None, family=None):
    """XE-049.17: kept even after the run ended, since a failed holdout or review ends it first. The answer is
    transcript-derived: it stays in this owner-only run state. Only this command's output (for the proposal to
    Dorian) carries its text; the escalation, the run record and later briefs name where it is."""
    state = load(goal_id)
    if not failure.strip() or not answer.strip():
        raise Refused("--failure and --answer are both required")
    whys = state.setdefault("whys", [])
    at = f"{run_dir(goal_id) / 'state.json'} whys[{len(whys)}]"
    whys.append({"item": item, "failure": failure, "answer": answer, "at": at, "family": family or state["builder"].split("/")[0]})
    escalate(state, "why", f"{'Item ' + str(item) if item else 'The goal'} failed: {failure}\n"
                           f"The agent's answer to why is in the run state, {at}")
    save(state)
    return whys[-1]


def whys_by_item(state):
    """For a later attempt's brief: the failure and where its answer is, never the answer's text."""
    out = {}
    for w in state.get("whys", []):
        # only a builder of this family, on this machine and account, may open it (XE-049.17)
        out.setdefault(str(w["item"]), []).append({"failure": w["failure"], "answer_at": w["at"],
                                                   "readable_by_family": w.get("family")})
    return out


BRANCH_RE = re.compile(r"^(?!/|.*(?:\.\.|//|@\{|\.lock$|/$|\.$)|\.|.*/\.)[A-Za-z0-9._/-]+$")
HOST_RE = re.compile(r"^(?:https?://)?[A-Za-z0-9.-]+(?::\d+)?(?:/\S*)?$")
MAY_SHAPES = {"vcs.push": "<branch>", "pr.open": "<base><-<head>", "merge": "<target branch> with --head <sha> --pr <n>",
              "net.connect": "<host or URL>"}


def valid_branch(name):
    """A branch name git itself accepts (`git check-ref-format --branch`), not starting with `-` and
    holding no whitespace, which a regex alone got wrong (review 20261102-095221 F2: `-topic`,
    `topic.lock/child`, a trailing newline)."""
    if not name or name.startswith("-") or re.search(r"\s", name) or not BRANCH_RE.fullmatch(name):
        return False
    return subprocess.run(["git", "check-ref-format", "--branch", name], capture_output=True).returncode == 0


def pr_comments(get, name, number):
    """GA-011 review 20261102-105211 F1: every issue comment on a pull request, page by page until a
    short page says it's done (a page is not a total), or None when a page can't be read, so a closed
    lane fails closed rather than missing an instruction posted as comment 101 or 2,001."""
    out, page = [], 0
    while True:
        page += 1
        try:
            got = get(f"repos/{name}/issues/{number}/comments?per_page=100&page={page}")
        except Exception:
            return None
        if not isinstance(got, list):
            return None
        out += got
        if len(got) < 100:
            return out


def goal_approval(get, name, path, review, p):
    """GA-014: goal_guard.goal_authority for the goal pull request `p` into main, read only when the
    whole-goal review closed the lane, and only on what closed it in this repository. release_relation
    and checks_green judge the head, so the pull request's own is accepted here."""
    lane = (review or {}).get("release_lane") or {}
    if lane.get("lane") != "closed":
        return None
    others = sorted({m.get("repo") for m in lane.get("matched") or ()} - {Path(path).resolve().name})
    if others and len((review.get("packet") or {}).get("repos") or ()) > 1:   # one repository can sit in a worktree of another name
        return {"ok": False, "goal": None, "problems": [f"the review's lane is also closed by {', '.join(map(str, others))}"]}
    head = p["head"]["sha"]
    f = Path(os.environ.get("GSTACK_PEER_REVIEW_DIR") or "", review.get("review_id") or "", "release.json")
    backup = ((json.loads(f.read_text()) if f.is_file() else {}).get("goal_authority") or {}).get("backup")   # GA-015: what `release` checked
    return gguard.goal_authority({"path": str(path), "head": head}, name, p, get, review.get("release_owner"), {head},
                                 (review.get("packet") or {}).get("acceptance_criteria") or (), backup)


def may_usage(opts):
    """GO-013: what's wrong with a `may` call's shape, or None. Checked before anything is read or
    written, so a wrong class (`push` for `vcs.push`) or a wrong resource form exits 2 with the form
    expected and never reaches the ledger, where it would read as an ungranted action and escalate."""
    import governance as gov
    klass, resource = opts.get("--action", ""), opts.get("--resource", "")
    if klass not in gov.GRANT_CLASSES:
        return f"--action {klass!r} isn't an action class; one of {', '.join(sorted(gov.GRANT_CLASSES))}"
    want = MAY_SHAPES.get(klass, "<name>")
    if klass in ("vcs.push", "merge"):
        ok = valid_branch(resource)
    elif klass == "pr.open":
        base, sep, head = resource.partition("<-")
        ok = bool(sep and valid_branch(base) and valid_branch(head))
    elif klass == "net.connect":
        ok = bool(HOST_RE.fullmatch(resource)) and "\n" not in resource
    else:
        ok = bool(resource) and not re.search(r"\s", resource)
    if not ok:
        return f"--action {klass} takes --resource {want}, not {resource!r}"
    if klass == "merge":
        if not re.fullmatch(r"[0-9a-f]{7,40}", opts.get("--head", "")) or not opts.get("--pr", "").isdigit():
            return f"--action merge takes --resource {want}"
    elif {"--head", "--review", "--pr", "--sync"} & set(opts):
        return f"--head, --review, --pr and --sync go with --action merge only"
    return None


def act(repo, goal_id, klass, resource, environments, base="origin/main", head=None, review=None, checks=None, pr=None,
        sync=False, comments=None, authority=None):
    """GO-005.4 and .5 before an action the runner or a builder takes: a push, pull request or merge
    first rechecks what it would set off and stops the run if that changed since the start; then the
    ledger (or, for an item merge, DR-113's conditions) must allow it, or it's Dorian's."""
    state = load(goal_id)
    if state["outcome"]:
        raise Refused(f"the run already ended: {state['outcome']}")
    refuse_if_held(state)
    d = run_dir(goal_id)
    stop, reasons, _ = gs.status(d / "spend.jsonl", (d / "goal" / "GOAL.md").read_text())
    if stop and gs.can_raise(d / "spend.jsonl", (d / "goal" / "GOAL.md").read_text()):   # GA-015: the agent's own call
        raise Refused("raise the limit first (goal_spend.py raise, GA-015): " + "; ".join(reasons))
    if stop:                                          # GO-006.2: at once, not at the next item
        escalate(state, "spend", "Spend reached its stop: " + "; ".join(reasons))
        end(state, "stopped", "; ".join(reasons))
        raise Refused("the run stopped: " + "; ".join(reasons))
    if klass in ("vcs.push", "pr.open", "merge"):
        brief = (run_dir(goal_id) / "goal" / "GOAL.md").read_text()
        problems, now = gguard.assess(repo, base, brief, environments())
        if problems or now != state.get("triggers"):   # review F2: a problem stops it even if the fingerprint held
            end(state, "stopped", f"what a {klass} sets off changed since the run started"
                + (": " + "; ".join(problems) if problems else ""))
            raise Refused(f"the run stopped: the workflows or deployment environments changed since the start")
    if klass == "merge" and sync:
        if head is None or checks is None or pr is None:
            raise Refused("a sync merge names its pull request, its head and the checks at that head")
        changed = [f for f in ge.git(repo, "diff", "--name-only", base, head).split() if f]
        tip = ge.git(repo, "rev-parse", f"{base}^{{commit}}").strip()
        parents = ge.git(repo, "rev-list", "--parents", "-n", "1", head).split()[1:]
        tree = lambda c: ge.git(repo, "rev-parse", f"{c}^{{tree}}").strip()
        if parents != [tip] or tree(head) != tree(tip):
            raise Refused(f"a sync's head is one empty commit on main's tip {tip[:12]}; {head[:12]} isn't")
        gguard.sync_allowed(state["branch"], resource, head, checks, pr, changed)
        return {"allowed": klass, "resource": resource, "by": "GO-004.1 sync"}
    if klass == "merge" and resource == "main" and state.get("final_pr"):
        if head is None or review is None or checks is None or pr is None:
            raise Refused("a merge into main names its pull request, its head, its review and the checks at that head")
        gguard.final_merge_allowed(release_relation(repo, goal_id, state, review, head, pr), review, checks, pr, comments,
                                    authority)
        bind_final(state, review_id=review.get("review_id"))     # GO-012.2: the review that allowed the merge
        return {"allowed": klass, "resource": resource, "by": "GO-011.2"}
    if klass == "merge":
        if head is None or review is None or checks is None or pr is None:
            raise Refused("an item merge names its pull request, its head, its review and the checks at that head")
        gguard.merge_allowed(state["branch"], resource, head, review, checks, pr)
        return {"allowed": klass, "resource": resource, "by": "DR-113"}
    try:
        row = gguard.granted(run_dir(goal_id) / "ledger.jsonl", klass, resource, state["spent"])
    except Refused as e:
        escalate(state, "dorian_call", f"The goal ledger refused {klass} on {resource}: {e}", waits=True)
        save(state)
        raise
    if row and row["scope"] == "once":
        state["spent"].append(row["id"])
        save(state)
    return {"allowed": klass, "resource": resource, "by": row and row["id"]}


def final_review_scope(repo, goal_id, state, review, head, pr):
    """Problems with what the whole-goal review covered (review F1): its packet (peer_review.py open
    writes packet.json with review_base = base, and fix rounds keep it; its self-test checks that)
    names every plan item
    of this goal, one repository, and a base that is where main and the goal head meet, so the
    reviewed diff is the whole goal and not one item's."""
    packet = review.get("packet") or {}
    want = {f"{goal_id}/{i['n']}" for i in state["items"]}
    problems = []
    if not want <= set(packet.get("items") or []):
        problems.append(f"the review's packet doesn't name every item of {goal_id} ({sorted(want - set(packet.get('items') or []))} missing)")
    if state.get("review_lanes") is not None and packet.get("review_lanes") != state["review_lanes"]:   # XE-049.13
        problems.append(f"the review's packet sets review_lanes {packet.get('review_lanes')}, not {state['review_lanes']} as propose computed")
    repos = packet.get("repos") or []
    meet = subprocess.run(["git", "-C", str(repo), "merge-base", str(pr.get("base")), head], capture_output=True, text=True).stdout.strip()
    if len(repos) != 1 or not meet or repos[0].get("review_base", repos[0].get("base")) != meet:   # review F8
        problems.append(f"the review's base isn't {meet[:12] or 'where main and the goal head meet'}, so it isn't the whole goal")
    return problems


def final_review_pinned(repo, goal_id, state, review):
    """GO-011.2 and review F2: the whole-goal review's last head is the goal head without its holdout.
    Before any resync that's the head where the goal tests passed (the finalize commit's parent); once
    main has been synced in, it's a commit whose one parent is the current goal head and which only
    deletes the holdout, so whatever the sync brought is in the reviewed surface."""
    last = (review.get("heads") or [[]])[-1]
    if not state.get("resyncs"):
        return state["results"][-1]["head"] in last
    for h in last:
        p = subprocess.run(["git", "-C", str(repo), "rev-list", "--parents", "-n", "1", h], capture_output=True, text=True)
        if p.returncode or p.stdout.split()[1:] != [state["finalized_head"]]:
            continue
        d = ge.git(repo, "diff", "--name-status", state["finalized_head"], h).split("\n")
        if [x for x in d if x] == [f"D\t{holdout_path(goal_id)}"]:
            return True
    return False


def release_relation(repo, goal_id, state, review, head, pr):
    """GO-012.3: the goal pull request's release relationship, read once here for every caller: the
    pinned and whole-goal readings this module owns, judged by goal_guard.release_relationship."""
    return gguard.release_relationship(state, head, pr, final_review_pinned(repo, goal_id, state, review),
                                       final_review_scope(repo, goal_id, state, review, head, pr))


def bind_final(state, unbind=(), **facts):
    """GO-012.2: a phase binds the facts it establishes into the delivery's `final` change and saves;
    `unbind` names facts a phase withdraws (a resync withdraws the review). A run started before
    GO-012 has no record; nothing is invented for it."""
    final = ((state.get("delivery") or {}).get("changes") or {}).get("final")
    if isinstance(final, dict):
        final.update({k: v for k, v in facts.items() if v is not None})
        final.update({k: None for k in unbind})
        save(state)


def current_item(state, item, merging=True):
    if state["outcome"]:
        raise Refused(f"the run already ended: {state['outcome']}")
    remaining = [i for i in state["items"] if i["n"] not in state["done"]]
    if not remaining:
        raise Refused("no item is in progress")
    if state.get("parallel"):                          # GO-017: any item whose integration prerequisites have merged
        entry = state["parallel"].get(str(item))
        if entry is None or item not in [i["n"] for i in remaining]:
            raise Refused(f"item {item} isn't an unmerged item of this plan")
        waiting = [n for n in entry["integrate_after"] if n not in state["done"]]
        if waiting and merging:                        # an item that can't go on may always be reported failed
            raise Refused(f"item {item} integrates after item(s) {waiting}, not merged yet")
        return [next(i for i in remaining if i["n"] == item)] + [i for i in remaining if i["n"] != item]
    if item != remaining[0]["n"]:
        raise Refused(f"item {item} isn't the item in progress; that's item {remaining[0]['n']}")
    return remaining


CAUSES = ("build", "rounds_exhausted", "other")   # GO-039: only build may start over


def failed(goal_id, item, reason, cause="other"):
    """An item build that ended without a merge ends the run. Cause `build`: the code itself couldn't be made to
    work, so the run may start over (GO-039); a review out of rounds or anything else is reported."""
    state = load(goal_id)
    current_item(state, item, merging=False)
    capped = cause == "rounds_exhausted" or "rounds_exhausted" in reason
    if str(item) in state.get("blocked", {}):
        state["blocked"][str(item)] = cause
    if capped:
        escalate(state, "review_cap", f"Item {item} reached the review cap: {reason}")
    return end(state, "stopped", f"item {item} ended without a merge: {reason}",
               may_restart=cause == "build" and not capped)


def blocked(goal_id, item, reason, cause="other"):
    """GO-017: in a swarm, an item that can't go on is told to Dorian at once (a review cap escalates, as three blocking
    rounds always have) while independent items continue; failed ends the run once nothing else can proceed."""
    state = load(goal_id)
    if not state.get("parallel"):
        raise Refused("blocked is for a parallel run; a serial item that can't go on is failed")
    current_item(state, item, merging=False)
    escalate(state, "review_cap" if cause == "rounds_exhausted" or "rounds_exhausted" in reason or "review cap" in reason else "item_blocked",
             f"Item {item} is blocked: {reason}. Independent items continue; its dependents wait.")
    state.setdefault("blocked", {})[str(item)] = cause     # GO-039 reads it: the run itself stays open
    save(state)
    return {"item": item, "blocked": reason}


SANDBOXED = True   # GO-003.11; the unit tests set it False and test the container in test_goal_checks


def merged(repo, goal_id, head, item, unsure="", review_files=()):
    """Run the goal tests at head; stop on a failing invariant or a regressed outcome."""
    state = load(goal_id)
    remaining = current_item(state, item)
    if head in {r["head"] for r in state["results"]}:
        raise Refused(f"{head[:12]} was already recorded; one merge advances one item")
    # XE-049.5: items land on goal/<id> with no pull request, so the head must build on the last recorded one.
    # ponytail: the envelope is checked once, by goal-envelope on the goal pull request into main, not per item;
    # run goal_envelope.py check here if a goal ever wastes items before that check stops it
    prev = state["results"][-1]["head"] if state["results"] else state["main_at_start"]
    if subprocess.run(["git", "-C", str(repo), "merge-base", "--is-ancestor", prev, head], capture_output=True).returncode:
        raise Refused(f"{head[:12]} doesn't descend from {prev[:12]}, the goal branch's last recorded head")
    goal = run_dir(goal_id) / "goal"
    wt = tempfile.mkdtemp(prefix="goal-head-")
    ge.git(repo, "worktree", "add", "--detach", wt, head)
    trusted = tempfile.mkdtemp(prefix="goal-main-") if SANDBOXED else None
    try:
        # GO-003.11: the same container, with the candidate's dependencies, that goal-tests uses in CI
        # and baseline uses at start. On the host the worktree has no node_modules, so a test that runs
        # the candidate's `tsc` failed here and stopped no-em-dashes-2 on a regression that wasn't one.
        # The verdict script runs from main as the run started, never from the candidate: a candidate's
        # scripts/json.py beside goal_checks.py would otherwise print its own results (review F1).
        if SANDBOXED:
            ge.git(repo, "worktree", "add", "--detach", trusted, state["main_at_start"])
            run = gb.sandboxed(goal, trusted, candidate=wt)
        else:
            run = gb.run_test
        results = {tid: run(wt, goal, tid) for tid, _ in state["tests"]}
    finally:
        for d in (wt, trusted):
            if d:
                subprocess.run(["git", "-C", str(repo), "worktree", "remove", "--force", d], capture_output=True)
    state["done"].append(remaining[0]["n"])
    state["results"].append({"item": remaining[0]["n"], "head": head, "results": results, "unsure": unsure,
                             "blocking_files": sorted(set(review_files)),
                             "spend_lines": ledger_lines(run_dir(goal_id) / "spend.jsonl")})   # GO-033
    kinds = dict(state["tests"])
    bad = [f"invariant {t} {r}" for t, r in results.items() if kinds[t] == "invariant" and r != "passed"]
    bad += [f"outcome {t} passed before and is now {r}" for t, r in results.items()
            if kinds[t] == "outcome" and t in state["passing"] and r != "passed"]
    state["passing"] = sorted(t for t, r in results.items() if r == "passed")
    if bad:
        digest(state, item=remaining[0]["n"], unsure=unsure)
        escalate(state, "regression", f"Goal tests regressed at {head[:12]} after item {remaining[0]['n']}: " + "; ".join(bad))
        return end(state, "stopped", "regression at " + head[:12] + ": " + "; ".join(bad), may_restart=True)
    digest(state, item=remaining[0]["n"], unsure=unsure)
    # ponytail: a finding's file stands in for its category, which findings don't carry
    if len(state["results"]) >= 2:
        again = sorted(set(state["results"][-1]["blocking_files"]) & set(state["results"][-2]["blocking_files"]))
        if again:
            escalate(state, "repeat_finding", f"Blocking findings in {', '.join(again)} on items "
                     f"{state['results'][-2]['item']} and {remaining[0]['n']} in a row", waits=True)
    save(state)
    return {"item": remaining[0]["n"], "results": results}


def ledger_lines(path):
    """GO-033: the non-blank lines of a spend ledger, the count merged records as spend_lines."""
    p = Path(path)
    return sum(1 for ln in p.read_text().splitlines() if ln.strip()) if p.is_file() else 0


def spend_by_item(goal_id):
    """GO-033: the ledger's cost and calls per item, split at each result's spend_lines in merge order.
    A result with no spend_lines (recorded before GO-033) has its lines in the next item that has one."""
    from decimal import Decimal, InvalidOperation
    state, f = load(goal_id), run_dir(goal_id) / "spend.jsonl"
    if not f.is_file():
        raise Refused(f"no spend ledger at {f}")
    costs = []
    for k, ln in enumerate(f.read_text().splitlines(), 1):
        if not ln.strip():
            continue
        try:
            e = json.loads(ln)
        except ValueError:
            raise Refused(f"spend.jsonl line {k}: not JSON")
        if not isinstance(e, dict) or "cost" not in e:
            raise Refused(f"spend.jsonl line {k}: no cost")
        c = e["cost"]
        if c is not None:
            try:
                c = Decimal(c) if isinstance(c, str) else None
            except InvalidOperation:
                c = None
            if c is None or not c.is_finite() or c < 0:
                raise Refused(f"spend.jsonl line {k}: cost {e['cost']!r} isn't a decimal string")
        costs.append(c)

    def bucket(seg):
        return {"cost": str(sum((c for c in seg if c is not None), Decimal(0))), "calls": len(seg)}
    items, unattributed, prev, seen = {}, set(), 0, {}
    for k, a in enumerate(state.get("attempts") or [], 1):   # GO-039: a dropped attempt's spend stays counted
        seen[f"attempt {k}"], prev = costs[prev:a["spend_lines"]], a["spend_lines"]
    for r in state.get("results") or []:
        s = r.get("spend_lines")
        if s is None:
            unattributed.add(r["item"])
            continue
        if s < prev:
            raise Refused(f"spend_lines goes down at item {r['item']} ({prev} to {s})")
        seen.setdefault(str(r["item"]), []).extend(costs[prev:s])
        prev = s
    items = {n: bucket(seg) for n, seg in seen.items()}
    return {"items": items, "after_last_item": bucket(costs[prev:]), "unattributed_items": sorted(unattributed)}


def finishing(goal_id):
    state = load(goal_id)
    ids = [t for t, _ in state["tests"]]
    if state["outcome"]:
        raise Refused(f"the run already ended: {state['outcome']}")
    if not ids or not set(ids) <= set(state["passing"]):
        raise Refused("the finish needs every goal test passing at the last merged head")
    left = [i["n"] for i in state["items"] if i["n"] not in state["done"]]
    if left and len(state["done"]) < state["max_items"]:
        raise Refused(f"the finish needs every plan item built; item {left[0]} isn't")
    return state


def holdout_path(goal_id):
    return f"goal-runs/{goal_id}/holdout.py"


def holdout_source(goal_id):
    """GO-002.8: the approved holdout, read by code from GSTACK_GOAL_HOLDOUTS (default ~/.goal-holdouts) only
    when the run finishes, and only if it matches the holdout.sha256 Dorian approved with the goal. Never
    printed. Refused, naming why, when it's missing or doesn't match."""
    import hashlib
    f = Path(os.environ.get("GSTACK_GOAL_HOLDOUTS", "~/.goal-holdouts")).expanduser() / f"{goal_id}.py"
    if not f.is_file() or f.is_symlink():
        raise Refused(f"no holdout at {f}; it's drafted with the goal (goal_new.py holdout) and kept there until the run finishes")
    src = f.read_text()
    want = (run_dir(goal_id) / "goal" / "holdout.sha256").read_text().strip()
    if hashlib.sha256(src.encode()).hexdigest() != want:
        raise Refused(f"{f} doesn't match the approved holdout.sha256; nothing was committed")
    return src


def record_files(goal_id, state):
    """What the finalize commit may change: the run record, the holdout and, when the top-level version
    moves on the goal branch, the marketplace (XE-049.5)."""
    files = [f"goal-runs/{goal_id}/RESULT.md", holdout_path(goal_id)]
    return files + [ge.MARKETPLACE] if state.get("top_level_bump") else files


def finalize(repo, goal_id, post=None, repo_name=REPO, *, environments, base="origin/main"):
    """XE-049.5: commit RESULT.md, the approved holdout and the top-level version bump straight onto
    goal/<id>, on the head where the goal tests passed. No pull request: the holdout never enters a
    review surface because the whole-goal review is pinned to the tested head (GO-002.8)."""
    state = finishing(goal_id)
    if state.get("finalized_head"):
        raise Refused(f"already finalized at {state['finalized_head'][:12]}")
    branch, path = state["branch"], f"goal-runs/{goal_id}/RESULT.md"
    ge.git(repo, "fetch", "--no-tags", "origin", f"+refs/heads/{branch}:refs/remotes/origin/{branch}")
    head = ge.git(repo, "rev-parse", f"origin/{branch}").strip()
    if head != state["results"][-1]["head"]:
        raise Refused(f"{branch} is at {head[:12]}, not {state['results'][-1]['head'][:12]} where the goal tests passed")
    hold = holdout_source(goal_id)
    act(repo, goal_id, "vcs.push", branch, environments, base)
    wt = tempfile.mkdtemp(prefix="goal-finalize-")
    ge.git(repo, "worktree", "add", "--detach", wt, head)
    try:
        Path(wt, path).parent.mkdir(parents=True, exist_ok=True)
        Path(wt, path).write_text(record(goal_id))
        Path(wt, holdout_path(goal_id)).write_text(hold)
        if state.get("top_level_bump"):
            m = Path(wt, ge.MARKETPLACE)
            top = lambda t: json.loads(t).get("version")
            m.write_text(ge.set_top(m.read_text(), ge.bump(top(m.read_text()), top(ge.at(repo, base, ge.MARKETPLACE) or "{}"))))
        ge.git(wt, "add", *record_files(goal_id, state))
        ge.git(wt, "commit", "-q", "-m", f"Run record, holdout and release version for goal {goal_id}")
        final = ge.git(wt, "rev-parse", "HEAD").strip()
        ge.git(wt, "push", "origin", f"{final}:refs/heads/{branch}")
    finally:
        subprocess.run(["git", "-C", str(repo), "worktree", "remove", "--force", wt], capture_output=True)
    state = load(goal_id)
    state["finalized_head"] = final
    save(state)
    return {"finalized_head": final, "branch": branch}


def review_lanes(repo, goal_id, state, base):
    """XE-049.13: the whole-goal review's parallel lanes, min(10, files the goal changes, max(2, its worker
    width)). peer_review.py runs the review in lanes when the packet's review_lanes is 2 or more."""
    import swarm
    width = swarm.load_plan(run_dir(goal_id) / "goal")["max_workers"]
    files = [f for f in ge.git(repo, "diff", "--name-only", f"{base}...{state['results'][-1]['head']}").split("\n") if f]
    return min(10, len(files), max(2, width))


def propose(goal_id, get, post, repo_name=REPO, *, repo, environments, base="origin/main"):
    """Open the goal pull request into main once finalize has committed the run record onto goal/<id>."""
    state = finishing(goal_id)
    if not state.get("finalized_head"):
        raise Refused("finalize first: the goal pull request carries the run record")
    if state.get("final_pr"):
        raise Refused(f"the goal pull request is already #{state['final_pr']}")
    tested, final = state["results"][-1]["head"], state["finalized_head"]
    files = [x["filename"] for x in (get(f"repos/{repo_name}/compare/{tested}...{final}") or {}).get("files", [])]
    if sorted(files) != sorted(record_files(goal_id, state)):
        raise Refused(f"between the tested head and {final[:12]}, {state['branch']} changed {files}, not only {record_files(goal_id, state)}")
    lanes = review_lanes(repo, goal_id, state, base)
    act(repo, goal_id, "pr.open", f"main<-{state['branch']}", environments, base)
    state = load(goal_id)
    state["review_lanes"] = lanes
    pr = post(f"repos/{repo_name}/pulls", {
        "title": f"Goal {goal_id}", "head": state["branch"], "base": "main",
        "body": record(goal_id) + "\nThis pull request reaches main only with goal-envelope, goal-tests and goal-holdout "
                                  "green and a fresh whole-goal cross-vendor review with no blocking findings; then it merges as the bot (GO-011.2)."})
    state["final_pr"] = pr["number"]
    save(state)
    bind_final(state, head=final, pr=pr["number"], base=ge.git(repo, "rev-parse", f"{base}^{{commit}}").strip())   # GO-012.2: main as the PR opened
    return {"final_pr": pr["number"], "review_lanes": lanes}


def from_main(repo, commit, base):
    """A commit on main, or a sync's empty commit whose one parent is on main (GO-004.1)."""
    def on_main(c):
        return subprocess.run(["git", "-C", str(repo), "merge-base", "--is-ancestor", c, base]).returncode == 0
    if on_main(commit):
        return True
    parents = ge.git(repo, "rev-list", "--parents", "-n", "1", commit).split()[1:]
    return (len(parents) == 1 and on_main(parents[0])
            and ge.git(repo, "rev-parse", f"{commit}^{{tree}}").strip() == ge.git(repo, "rev-parse", f"{parents[0]}^{{tree}}").strip())


def resync(repo, goal_id, head, base="origin/main"):
    """Rebind the goal pull request to a head that only a sync from main moved."""
    state = finishing(goal_id)
    refuse_if_held(state)
    if not (state.get("final_pr") and state.get("finalized_head")):
        raise Refused("resync applies only after propose")
    parents = ge.git(repo, "rev-list", "--parents", "-n", "1", head).split()
    record_path = f"goal-runs/{goal_id}/RESULT.md"
    if len(parents) != 3 or parents[1] != state["finalized_head"]:
        raise Refused(f"{head[:12]} isn't a merge onto the recorded head {state['finalized_head'][:12]}")
    if not from_main(repo, parents[2], base):
        raise Refused(f"{head[:12]} merges {parents[2][:12]}, which isn't on main or main's tip plus an empty commit")
    if ge.git(repo, "diff", "--name-only", state["finalized_head"], head, "--", record_path).strip():
        raise Refused(f"{head[:12]} changes the run record")
    errors, _ = ge.check(repo, goal_id, head, base)
    if errors:
        escalate(state, "outside_envelope", f"The goal branch moved to {head[:12]} with changes outside the envelope: "
                 + "; ".join(errors), waits=True)
        save(state)
        raise Refused("the envelope check refuses the new head: " + "; ".join(errors))
    state.setdefault("resyncs", []).append({"from": state["finalized_head"], "to": head})
    state["finalized_head"] = head
    save(state)
    # GO-012.2 (review F1): the delivery's final change follows the moved head; the review that passed
    # at the old head is unbound, because GO-011.2 needs a fresh review of the new head without its holdout
    bind_final(state, head=head, base=ge.git(repo, "rev-parse", f"{base}^{{commit}}").strip(), review_id=None, unbind=("review_id",))
    return {"finalized_head": head}


def sync(repo, goal_id, environments, base="origin/main"):
    """GO-004.1 as amended by XE-049.5: merge main into goal/<id> on the finalized head. When the top-level
    version moves on the goal branch, the marketplace is merged with that line held at main's and then
    bumped again above main's, so it never conflicts; any other conflict refuses. Pushes the merge
    straight onto goal/<id> and rebinds the goal pull request through resync."""
    state = finishing(goal_id)
    if not (state.get("final_pr") and state.get("finalized_head")):
        raise Refused("sync applies only after propose")
    branch, ours = state["branch"], state["finalized_head"]
    act(repo, goal_id, "vcs.push", branch, environments, base)
    theirs = ge.git(repo, "rev-parse", f"{base}^{{commit}}").strip()
    wt = tempfile.mkdtemp(prefix="goal-sync-")
    ge.git(repo, "worktree", "add", "--detach", wt, ours)
    try:
        r = subprocess.run(["git", "-C", wt, "merge", "--no-ff", "--no-commit", theirs], capture_output=True, text=True)
        conflicts = [f for f in ge.git(wt, "diff", "--name-only", "--diff-filter=U").split("\n") if f]
        if r.returncode and set(conflicts) - {ge.MARKETPLACE}:
            raise Refused(f"merging main into {branch} conflicts in {conflicts}; that's a fix for Dorian, not a sync")
        if state.get("top_level_bump"):
            fork = ge.git(repo, "merge-base", ours, theirs).strip()
            at = lambda ref: ge.at(repo, ref, ge.MARKETPLACE) or "{}"
            main_top = json.loads(at(theirs)).get("version")
            parts = []
            for ref in (ours, fork, theirs):       # hold the top-level line at main's so only plugin entries merge
                f = Path(tempfile.mkstemp(prefix="mkt-")[1])
                f.write_text(ge.set_top(at(ref), main_top))
                parts.append(str(f))
            m = subprocess.run(["git", "merge-file", "-p", *parts], capture_output=True, text=True)
            for f in parts:
                Path(f).unlink()
            if m.returncode:
                raise Refused(f"main and {branch} change the same plugin entry in {ge.MARKETPLACE}; that's a fix for Dorian")
            Path(wt, ge.MARKETPLACE).write_text(ge.set_top(m.stdout, ge.bump(main_top, json.loads(at(ours)).get("version"))))
            ge.git(wt, "add", ge.MARKETPLACE)
        elif conflicts:
            raise Refused(f"merging main into {branch} conflicts in {conflicts}")
        ge.git(wt, "commit", "-q", "--no-edit", "-m", f"Sync main into {branch}")
        head = ge.git(wt, "rev-parse", "HEAD").strip()
        ge.git(wt, "push", "origin", f"{head}:refs/heads/{branch}")
    finally:
        subprocess.run(["git", "-C", str(repo), "worktree", "remove", "--force", wt], capture_output=True)
    return resync(repo, goal_id, head, base)


def open_call(repo, goal_id, question, options, proposed_by, framed_by, head, base="origin/main"):
    state = load(goal_id)
    if state["outcome"]:
        raise Refused(f"the run already ended: {state['outcome']}")
    kind, reasons = gcalls.action_type(repo, goal_id, head, base)
    commits = [sha for sha, _ in ge.goal_commits(repo, base, head)]
    try:
        call = gcalls.new_call(len(state.setdefault("calls", [])) + 1, question, options, proposed_by, framed_by,
                               kind, reasons, commits)
    except ValueError as e:
        raise Refused(str(e))
    state["calls"].append(call)
    if call["decider"] == "dorian":
        outside = any("outside the envelope" in r for r in reasons)
        escalate(state, "outside_envelope" if outside else "dorian_call",
                 f"Call #{call['n']} is Dorian's ({kind}): {question} Options: {', '.join(options)}. "
                 f"Typed by code: {'; '.join(reasons)}")
    save(state)
    return call


def _call(state, n):
    hit = [c for c in state.get("calls", []) if c["n"] == n]
    if not hit:
        raise Refused(f"no call {n}")
    return hit[0]


def council_votes(goal_id, n, votes):
    state = load(goal_id)
    try:
        call = gcalls.council(_call(state, n), votes, state["builder"])
    except ValueError as e:
        raise Refused(str(e))
    if call["status"] == "escalated":
        escalate(state, "dorian_call", f"The council split on call #{n}, {call['question']}: " + "; ".join(call["dissent"]))
    save(state)
    return call


def dorian_answers(goal_id, n, choice, words):
    state = load(goal_id)
    try:
        call = gcalls.answer(_call(state, n), choice, words)
    except ValueError as e:
        raise Refused(str(e))
    save(state)
    return call


def refused(goal_id, pr, get, repo_name=REPO):
    """GO-006.2's change outside the envelope, for an item pull request: escalates with goal-envelope's
    refusal quoted from its newest run at the pull request's head, reached for this pull request.
    The escalation holds the run until Dorian acknowledges it."""
    state = load(goal_id)
    p = get(f"repos/{repo_name}/pulls/{pr}")
    if p["base"]["ref"] != state["branch"]:
        raise Refused(f"PR #{pr} targets {p['base']['ref']}, not {state['branch']}")
    if pr in state.get("refusals", []):
        raise Refused(f"PR #{pr}'s refusal is already in the run record")
    head = p["head"]["sha"]
    bound = f"pr={pr};base_ref={state['branch']}"    # checks sit on the head sha, which other PRs can share
    # filter=all: GitHub's default lists only the newest run of a name, which may be another PR's.
    # ponytail: one page of 100 goal-envelope runs on one head; page if a head ever carries more.
    runs = [r for r in get(f"repos/{repo_name}/commits/{head}/check-runs?check_name=goal-envelope&filter=all&per_page=100")["check_runs"]
            if r["name"] == "goal-envelope" and (r.get("external_id") or "").split(";base=")[0] == bound]
    run = max(runs, key=lambda r: r["id"], default=None)
    if not run:
        raise Refused(f"no goal-envelope run for PR #{pr} into {state['branch']} at {head[:12]}")
    if run.get("status") != "completed" or run.get("conclusion") != "failure":
        raise Refused(f"goal-envelope didn't refuse PR #{pr} at {head[:12]}: {run.get('conclusion') or run.get('status')}")
    out = run.get("output") or {}
    escalate(state, "outside_envelope", f"PR #{pr} ({p.get('title', '')}) at {head[:12]}, refused by goal-envelope: "
           f"{out.get('title', '')}\n{out.get('summary', '')}".rstrip(), waits=True)
    state.setdefault("refusals", []).append(pr)
    save(state)
    return {"refused": pr, "check": run["id"]}


def holdout_failed(goal_id, detail):
    state = load(goal_id)
    if state["outcome"]:
        raise Refused(f"the run already ended: {state['outcome']}")
    escalate(state, "holdout", f"goal-holdout failed, {gb.holdout_reading(detail)}: {detail}. {NEXT_IS_DORIANS}")
    return end(state, "stopped", f"goal-holdout failed: {detail}")


# XE-049.6: GO-011.9's successors are retired; a failed goal ends and the next goal is one Dorian approves
NEXT_IS_DORIANS = ("The run has ended. Next: report what failed to Dorian with a proposal; a new goal "
                   "starts only on his approval (XE-049.6), never as a successor")


def review_failed(goal_id, review_id, detail):
    """GO-011.9: the whole-goal review blocked after finalize, where no code fix can land (the goal tests and the
    holdout passed at a head the fix would move). The run ends like a failed holdout and goes to Dorian (XE-049.6)."""
    state = load(goal_id)
    if state["outcome"]:
        raise Refused(f"the run already ended: {state['outcome']}")
    escalate(state, "review", f"the whole-goal review {review_id} blocked: {detail}. {NEXT_IS_DORIANS}")
    return end(state, "stopped", f"whole-goal review {review_id} blocked: {detail}")


def stop(goal_id, reason):
    state = load(goal_id)
    if state["outcome"]:
        raise Refused(f"the run already ended: {state['outcome']}")
    return end(state, "stopped", reason)


def complete(goal_id, pr, merge_sha, get, repo_name=REPO):
    """Record `complete` only on GitHub's word that this goal's pull request merged into main as
    merge_sha, from goal/<id> at the head whose goal tests last passed."""
    state = load(goal_id)
    ids = [t for t, _ in state["tests"]]
    if state["outcome"]:
        raise Refused(f"the run already ended: {state['outcome']}")
    if not ids or not set(ids) <= set(state["passing"]):
        raise Refused("complete needs every goal test passing at the last merged head")
    if not (state.get("final_pr") and state.get("finalized_head")):
        raise Refused("complete needs the finish: finalize, then propose, then the goal pull request's merge")
    p = get(f"repos/{repo_name}/pulls/{pr}")
    final = ((state.get("delivery") or {}).get("changes") or {}).get("final") or {}
    review = _review_record(final.get("review_id"))[0] if final.get("review_id") else None
    if review is None:
        raise Refused("complete needs the goal merge's review bound in the delivery record; `may merge main` binds it")
    # GO-012.3: the same relationship the merge gate read, not a second comparison
    relation = release_relation(Path(final.get("path") or "."), goal_id, state, review, p["head"]["sha"],
                                {"number": pr, "base": (p.get("base") or {}).get("sha")})
    problems = list(relation["problems"]) + [m for ok, m in [
        (p["base"]["ref"] == "main", f"PR #{pr} targets {p['base']['ref']}, not main"),
        (p["head"]["ref"] == state["branch"], f"PR #{pr} is from {p['head']['ref']}, not {state['branch']}"),
        (p.get("merged") is True, f"PR #{pr} is not merged"),
        (p.get("merge_commit_sha") == merge_sha, f"PR #{pr} merged as {(p.get('merge_commit_sha') or 'nothing')[:12]}, not {merge_sha[:12]}"),
    ] if not ok]
    if problems:
        raise Refused("; ".join(problems))
    state["merge"], state["final_pr"] = merge_sha, pr
    if isinstance(state.get("delivery"), dict):
        # GO-011.8 / GO-012.4: the goal merge is recorded here, and only resume ends the run, once the
        # release record, the release companion and every required checkout are observed complete
        import goal_delivery as gd
        save(state)
        return {"merge_recorded": merge_sha, "pr": pr, **gd.delivery_status(state["delivery"])}
    return end(state, "complete", f"PR #{pr} merged to main in {merge_sha[:12]}")


def record(goal_id):
    state, d = load(goal_id), run_dir(goal_id)
    _, _, totals = gs.status(d / "spend.jsonl", (d / "goal" / "GOAL.md").read_text())
    lines = [f"# Goal run: {goal_id}", "",
             f"- Outcome: {state['outcome'] or 'running'}" + (f" ({state['reason']})" if state["reason"] else ""),
             (f"- Approved in PR #{state['pr']} by review {state['review_id']} at {state['approved_head'][:12]}, tree {state['tree'][:12]}"
              if state.get("approval_pr", state["pr"]) == state["pr"] else
              f"- Added in PR #{state['pr']} at {state['approved_head'][:12]}, tree {state['tree'][:12]}; a successor (GO-011.9) "
              f"approved by review {state['review_id']} on its root goal's PR #{state['approval_pr']} at {str(state.get('approval_head'))[:12]}"),
             f"- Goal tests drafted by {', '.join(state['drafted_by'])}, read by {state['read_by']}",
             f"- Builder: {state['builder']}", f"- Goal branch: {state['branch']} from {state['main_at_start'][:12]}",
             f"- Spend: ${totals.get('total', '?')} across {json.dumps(totals.get('spent', {}))}; {totals.get('calls', '?')} counted calls",
             *(f"- Started over once: {a['why']} Kept as {a['tag']}. Next: {a['next']}" for a in state.get("attempts") or ()),
             "", "## Items", ""]
    for i in state["items"]:
        lines.append(f"{i['n']}. {i['title']} - {'merged' if i['n'] in state['done'] else 'not built'}")
    lines += ["", "## Goal tests at the last merged head", ""]
    last = state["results"][-1]["results"] if state["results"] else {}
    for t, k in state["tests"]:
        lines.append(f"- `{t}` ({k}): {last.get(t, 'not run')}")
    if state.get("calls"):
        lines += ["", "## Judgment calls", ""]
        for c in state["calls"]:
            lines.append(f"{c['n']}. {c['question']} ({c['type']}, decided by {c['decider']}): "
                         f"{c['choice'] or c['status']}" + (f"; Dorian: \u201c{c['words']}\u201d" if c["words"] else ""))
            lines.append(f"   - options: {', '.join(c['options'])}; proposed by {c['proposed_by']}, framed by {c['framed_by']}")
            lines.append(f"   - type by code: {'; '.join(c['type_reasons'])}")
            lines.append(f"   - commits: {', '.join(x[:12] for x in c['commits']) or 'none'}")
            lines += [f"   - vote: {v['model']} ({v['role']}): {v['choice']} - {v.get('reason', '')}" for v in c["votes"]]
            lines += [f"   - dissent: {x}" for x in c["dissent"]]
    if state.get("brief_checks"):                      # XE-049.16
        lines += ["", "## Brief checks", ""]
        for n, c in sorted(state["brief_checks"].items(), key=lambda kv: int(kv[0])):
            lines.append(f"- item {n}: " + (f"{len(c['entries'])} entries" if c["entries"] else "clear"))
            lines += [f"  - {e['id']} {e['kind']}: \u201c{e['quote']}\u201d: {e['settlement']}" + (f", {e['how']}" if e["how"] else "")
                      for e in c["entries"]]
    if state.get("messages"):
        lines += ["", "## Digests and escalations", ""]
        for m in state["messages"]:
            what = m["kind"] + (f" ({m['trigger']})" if m["trigger"] else "")
            lines.append(f"{m['n']}. {m['at']} {what}" + (f", acknowledged: \u201c{m['words']}\u201d" if m["words"] else
                                                          ", waiting for Dorian" if m["status"] == "open" else ""))
            lines += [f"   {ln}" for ln in m["text"].splitlines()]
    dl = state.get("delivery")
    if isinstance(dl, dict):                            # GO-011.8: merge, record and sync, each on its own line
        lines += ["", "## Delivery", ""]
        for cid, ch in (dl.get("changes") or {}).items():
            m, r = ch.get("merge") or {}, ch.get("release_record") or {}
            lines.append(f"- {cid} (PR #{ch.get('pr')} into {ch.get('target')}"
                         + (", release companion" if cid == dl.get("release_companion") else "") + ")")
            lines.append(f"  - merge: " + (f"verified, {str(m.get('sha'))[:12]} from {m.get('observed_from')}" if m.get("verified")
                                           else "contradicted by GitHub" if m.get("contradicted") else
                                           "requested, not yet observed" if ch.get("merge_requested") else "not merged"))
            lines.append(f"  - release record: " + (f"{r.get('outcome') or 'recorded'}, {r.get('path')}" if r.get("verified") else "not recorded"))
        for spec in dl.get("required_checkouts") or ():
            s = spec.get("sync") or {}
            lines.append(f"- checkout {spec.get('name')} ({spec.get('path')}), as last recorded, not a fresh observation: "
                         + (f"synced at {str(s.get('sha'))[:12]}" if s.get("status") == "synced"
                            else f"{s.get('status')}: {s.get('reason')}" if s else "not synchronized"))
    if state["merge"]:
        lines += ["", "## Rolling back", "", "```", ge.revert_commands(state["merge"]), "```"]
    try:                                               # GO-033: the record ends with it (build review F2)
        split = json.dumps({"spend_by_item": spend_by_item(goal_id)}, indent=1)
    except Refused as e:
        split = json.dumps({"spend_by_item": None, "unavailable": str(e)})
    lines += ["", "## Spend by item", "", "```json", split, "```"]
    return "\n".join(lines) + "\n"


GITHUB_API = os.environ.get("GSTACK_GITHUB_API", "https://api.github.com").rstrip("/")


def _github_get(token):
    """A reader of GitHub for the delivery: the configured API base (GSTACK_GITHUB_API, so a fixture
    can stand in), 404 as None, any other failure raised, never read as an answer."""
    import urllib.request, urllib.error
    def get(path):
        req = urllib.request.Request(f"{GITHUB_API}/{path}", headers={
            "Authorization": f"Bearer {token}", "Accept": "application/vnd.github+json"})
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                return json.load(r)
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return None
            raise
    return get


def observe(delivery, get, repo_name):
    """What the delivery can see right now, read from GitHub and the review records, never from a
    declaration, keyed by change id (review F5: two repositories may share a pull request number or
    a commit). A review is observed with the repository and head it passed at (review F2). A read
    that fails is reported as unobserved, not as false."""
    observed = {"prs": {}, "checks": {}, "reviews": {}, "checkouts": {}, "errors": []}
    rdir = os.environ.get("GSTACK_PEER_REVIEW_DIR")
    for cid, ch in (delivery.get("changes") or {}).items():
        name = ch.get("repo") or repo_name
        try:
            pr = get(f"repos/{name}/pulls/{ch['pr']}")
            if pr is not None:
                observed["prs"][cid] = pr
            runs = get(f"repos/{name}/commits/{ch['head']}/check-runs") or {}
            observed["checks"][cid] = gguard.latest_checks(runs.get("check_runs") or [])   # repair 2: (conclusion, binding)
        except Exception as e:   # the observation failed; next_action sees nothing, which is pending
            observed["errors"].append(f"{cid}: {type(e).__name__}: {e}")
        if rdir and ch.get("review_id"):
            observed["reviews"][cid] = review_evidence(Path(rdir, ch["review_id"]), ch, observed["errors"], cid)
    return observed


def _observe_checkouts(delivery, observed, repo_name=None):
    """Repair 5: each required checkout is read as it is now (goal_delivery.observe_checkout); a saved
    synced record is history, not an observation. Repair 8: against every verified merge of its own
    repository into its branch (goal_delivery.required_merges), never another repository's, never only
    the newest. A checkout that can't be bound to a repository is pending, with the reason."""
    import goal_delivery as gd
    for spec in delivery.get("required_checkouts") or ():
        try:
            merges = gd.required_merges(delivery, spec, repo_name)
        except gd.Blocked as e:
            observed["checkouts"][spec["name"]] = {"status": "sync_pending", "name": spec["name"], "reason": str(e)}
            continue
        if merges:
            observed["checkouts"][spec["name"]] = gd.observe_checkout(spec, merges)


def _observe_finalized(goal_id, state, delivery, observed):
    """GO-012.3: for the goal pull request's change (`final`), the release relationship as the merge
    gate reads it (release_relation), judged against the observed pull request. next_action reads
    this instead of the exact-head rule, for that change only; the comparison isn't restated here."""
    for cid, ch in (delivery.get("changes") or {}).items():
        ev = (observed.get("reviews") or {}).get(cid)
        if not ch.get("final") or not isinstance(ev, dict):
            continue
        try:
            review, _ = _review_record(ch.get("review_id"))
            seen = (observed.get("prs") or {}).get(cid) or {}
            prd = {"number": seen.get("number", ch.get("pr")), "base": (seen.get("base") or {}).get("sha")}   # act's shape
            ev["finalized"] = release_relation(Path(ch.get("path") or "."), goal_id, state, review, ch.get("head"), prd)
        except (Refused, KeyError, IndexError, ValueError, OSError) as e:
            ev["finalized"] = {"ok": False, "finalized_head": state.get("finalized_head"), "problems": [f"{type(e).__name__}: {e}"]}


def review_evidence(d, ch, errors, cid):
    """What a review record says about THIS change's repository (review F2, F8): its outcome, the
    head it passed at and the base it reviewed from, read at the index of the change's repository
    in the retained packet. A record with no packet, no matching repository or an ambiguous match
    is incomplete evidence, and says so, rather than defaulting to the first repository."""
    if not (d / "state.json").is_file():
        return None
    try:
        st = json.loads((d / "state.json").read_text())
        pk = json.loads((d / "packet.json").read_text()) if (d / "packet.json").is_file() else None
    except ValueError:
        errors.append(f"{cid}: review record {d.name} unreadable")
        return {"outcome": None, "review_id": d.name, "incomplete": "unreadable"}
    out = {"outcome": st.get("outcome"), "review_id": d.name}
    if not pk or not pk.get("repos"):
        return dict(out, incomplete="the review record has no packet, so its repository and range are unknown")
    want = Path(ch.get("path") or "").resolve() if ch.get("path") else None
    matches = [i for i, r in enumerate(pk["repos"]) if want is not None and Path(r.get("path", "")).resolve() == want]
    if len(matches) != 1:
        return dict(out, incomplete=f"{len(matches)} of the review's {len(pk['repos'])} repositories match {ch.get('path')}")
    i = matches[0]; r = pk["repos"][i]; heads = st.get("heads") or []
    head = heads[-1][i] if heads and i < len(heads[-1]) else r.get("head")
    return dict(out, head=head, base=r.get("review_base") or r.get("base"), repo=r.get("path"))


def establish_authority(goal_id, state, delivery, get, repo_name):
    """Review F1: the delivery acts under one approval and one ledger, and resume establishes both
    before anything else. The embedded approval must be the run's (same pull request, review id,
    approved head), GitHub must still show that review as APPROVED by the owner at that head, the
    goal ledger must grant pushes to the goal branch, and the spend ledger must be under its stops.
    Anything that can't be read or doesn't agree blocks; nothing defaults."""
    d = run_dir(goal_id)
    approval = delivery.get("approval") or {}
    for key, mine in (("pr", state.get("approval_pr", state.get("pr"))), ("review_id", state.get("review_id")),
                      ("head", state.get("approval_head", state.get("approved_head")))):   # GO-011.9: a successor's is its root's
        if approval.get(key) != mine:
            raise Refused(f"the delivery's approval {key} ({approval.get(key)}) is not this run's ({mine}); authority not established")
    name = approval.get("repo") or repo_name
    try:
        review = get(f"repos/{name}/pulls/{approval['pr']}/reviews/{approval['review_id']}")
    except Exception as e:
        raise Refused(f"the approval could not be read from GitHub ({type(e).__name__}: {e}); authority not established")
    if not review or review.get("state") != "APPROVED" or review.get("commit_id") != approval["head"]             or (review.get("user") or {}).get("login") != approval.get("owner"):
        raise Refused(f"GitHub does not show review {approval['review_id']} on #{approval['pr']} as APPROVED by "
                      f"{approval.get('owner')} at {str(approval['head'])[:12]}; authority not established")
    try:
        gguard.granted(d / "ledger.jsonl", "vcs.push", state.get("branch") or f"goal/{goal_id}", state.get("spent") or [])
    except Refused as e:
        raise Refused(f"the goal ledger grants no push to the goal branch ({e}); authority not established")
    brief = d / "goal" / "GOAL.md"
    if not brief.is_file():
        raise Refused("the run's copy of GOAL.md is missing; the budget cannot be read")
    stop, reasons, totals = gs.status(d / "spend.jsonl", brief.read_text())
    if stop:
        raise Refused("the budget blocks: " + "; ".join(reasons))
    return {"approval": {"review": review.get("id"), "state": review.get("state"), "commit_id": review.get("commit_id"),
                         "by": (review.get("user") or {}).get("login")}, "spend": totals}


def _mark_merges(delivery, observed, repo_name):
    """A merge is verified only by GitHub's own answer about THIS change's pull request, repository
    and target (repair 1), and unmarked when GitHub contradicts it."""
    import goal_delivery as gd
    for cid, ch in delivery["changes"].items():
        pr = observed["prs"].get(cid)
        if pr is None:
            continue
        if gd.merged_here(ch, pr):
            if not (ch.get("merge") or {}).get("verified"):
                ch["merge"] = {"verified": True, "head": ch["head"], "sha": pr.get("merge_commit_sha"),
                               "merged_by": (pr.get("merged_by") or {}).get("login"), "merged_at": pr.get("merged_at"),
                               "observed_from": f"{GITHUB_API}/repos/{ch.get('repo') or repo_name}/pulls/{ch['pr']}"}
        elif (ch.get("merge") or {}).get("verified"):
            # review F3: GitHub contradicts the record; the record loses, and says so
            ch["merge"] = {"verified": False, "contradicted": True, "was": ch["merge"],
                           "observed": {"merged": pr.get("merged"), "head": pr.get("head", {}).get("sha")}}


def _review_record(review_id):
    rdir = os.environ.get("GSTACK_PEER_REVIEW_DIR")
    f = Path(rdir or "", review_id or "", "state.json")
    if not rdir or not review_id or not f.is_file():
        raise Refused(f"no review record {review_id} under GSTACK_PEER_REVIEW_DIR")
    review = json.loads(f.read_text())
    pk = f.with_name("packet.json")
    review["packet"] = json.loads(pk.read_text()) if pk.is_file() else None
    return review, f.parent


AUTHORIZED_RELEASE = {"human_merge_recorded", "agent_merge_on_instruction", "agent_merge_autonomous"}


def _execute(goal_id, state, action, observed, get, put, repo_name):
    """GO-003.12 / GO-011.8: carry out the one allowed delivery action through the existing gates.
    Returns (state, stop): stop is a reason the loop ends without another action. A merge goes
    through act() (the same gate `may merge` uses), is persisted as requested before the request is
    sent, and is requested once per observation that GitHub has not merged it; a lost response is
    found by the next observation, never answered with a second request. record-release only reads
    GitHub (peer_review.py), and an existing record of this merge is reused, not rewritten."""
    import goal_delivery as gd
    delivery = state["delivery"]
    kind = action.get("action")
    if kind == "merge":
        cid = action["change"]; ch = delivery["changes"][cid]; name = ch.get("repo") or repo_name
        pr = observed["prs"][cid]
        review, _ = _review_record(ch.get("review_id"))
        runs = get(f"repos/{name}/commits/{ch['head']}/check-runs?per_page=100") or {}
        checks = gguard.latest_checks(runs.get("check_runs") or [])
        prd = {"number": pr["number"], "head": pr["head"]["sha"], "base_ref": pr["base"]["ref"], "base": pr["base"]["sha"]}
        comments = pr_comments(get, name, prd["number"]) if ch["target"] == "main" else None   # GA-011
        approval = goal_approval(get, name, ch.get("path") or ".", review, pr) if ch["target"] == "main" else None   # GA-014
        save(state)
        act(Path(ch.get("path") or "."), goal_id, "merge", ch["target"], environments_of(get, name),
            base=prd["base"], head=ch["head"], review=review, checks=checks, pr=prd, comments=comments,
            authority=approval)
        state = load(goal_id); delivery = state["delivery"]; ch = delivery["changes"][cid]
        ch["merge_requested"] = {"at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "head": ch["head"], "pr": ch["pr"]}
        save(state)
        try:
            put(f"repos/{name}/pulls/{ch['pr']}/merge", {"sha": ch["head"], "merge_method": "merge"})
        except Exception as e:   # the answer is GitHub's next observation, not this response
            ch["merge_requested"]["response"] = f"{type(e).__name__}: {e}"
            save(state)
        return state, None
    if kind == "record_release":
        cid = action["change"]; ch = delivery["changes"][cid]; name = ch.get("repo") or repo_name
        _, rdir = _review_record(ch.get("review_id"))
        f = rdir / f"release-{name.replace('/', '-')}-{ch['pr']}.json"
        if not f.is_file():
            p = subprocess.run([sys.executable, str(Path(__file__).with_name("peer_review.py")), "record-release",
                                ch["review_id"], "--repo", str(ch.get("path") or "."), "--pr", str(ch["pr"])],
                               capture_output=True, text=True, stdin=subprocess.DEVNULL, timeout=300)
            if p.returncode or not f.is_file():
                return state, f"record-release for {cid} refused: {(p.stderr or p.stdout).strip()[-300:]}"
        rec = json.loads(f.read_text())
        merge = ch.get("merge") or {}
        if rec.get("head") != ch["head"] or (merge.get("sha") and rec.get("merge_commit") != merge["sha"]):
            return state, f"{f.name} records {str(rec.get('head'))[:12]} merged as {str(rec.get('merge_commit'))[:12]}, not this change's merge"
        # review F3 (20261027-124210): a record speaks for this change only when it is this change's review
        # and repository and its outcome is an authorized merge; an out-of-lane record is kept, and blocks
        if rec.get("review_id") != ch.get("review_id") or rec.get("repo") != name:
            return state, f"{f.name} is the record of review {rec.get('review_id')} in {rec.get('repo')}, not {ch.get('review_id')} in {name}"
        if rec.get("outcome") not in AUTHORIZED_RELEASE:
            return state, f"{f.name} records {rec.get('outcome')!r}, not an authorized merge; it is kept unchanged and delivery stops here"
        ch["release_record"] = {"verified": True, "path": str(f), "merge_commit": rec.get("merge_commit"), "outcome": rec.get("outcome")}
        save(state)
        return state, None
    if kind == "sync_checkout":
        spec = next(s for s in delivery.get("required_checkouts") or () if s.get("name") == action["checkout"])
        try:
            merges = gd.required_merges(delivery, spec, repo_name)   # repair 8: this repository's, all of them
        except gd.Blocked as e:
            return state, str(e)
        if not merges:
            return state, f"no verified merge of {spec.get('repo') or spec.get('remote')} into {spec.get('branch') or 'main'} to synchronize {spec.get('name')} to"
        spec["sync"] = gd.sync_checkout(spec, merges)
        save(state)
        return state, None if spec["sync"]["status"] == "synced" else spec["sync"]["reason"]
    return state, None


def resume(goal_id, get, repo_name, put=None):
    """GO-003.12: pick the delivery up from its persisted record. Loads the run state, establishes
    the approval and the ledgers (readable and meaning what they must), re-observes GitHub and the
    local prerequisites, records what was observed into the delivery, and saves. Without `put` it
    returns the next supervisor action and executes nothing. With `put` (the CLI's GitHub writer) it
    carries out each allowed action in turn, re-observing after each, until the delivery is
    complete, pending, blocked or stopped; when it is complete the run ends complete with the goal
    merge recorded (GO-011.8)."""
    import goal_delivery as gd
    state = load(goal_id)
    delivery = state.get("delivery")
    if not isinstance(delivery, dict):
        raise Refused(f"{goal_id} has no delivery record to resume")
    d = run_dir(goal_id)
    for required in ("spend.jsonl", "ledger.jsonl"):
        f = d / required
        if not f.is_file():
            raise Refused(f"{required} is missing: an unreadable budget or authority record blocks further action")
        try:
            [json.loads(l) for l in f.read_text().splitlines() if l.strip()]
        except ValueError as e:
            raise Refused(f"{required} is unreadable ({e}): the budget or authority record blocks further action")
    authority = establish_authority(goal_id, state, delivery, get, repo_name)
    refused = (f"the run has ended ({state['outcome']})" if state.get("outcome")
               else f"escalation {held(state)[0]['n']} holds the run until Dorian acknowledges it" if held(state) else None)
    if refused:
        # Repair 3: an ended or held run advances nothing: no merge, release record or sync, and
        # its persisted delivery state is left exactly as it is. It can still be read.
        observed = observe(delivery, get, repo_name)
        _mark_merges(delivery, observed, repo_name); _observe_checkouts(delivery, observed, repo_name)
        _observe_finalized(goal_id, state, delivery, observed)
        status, decision = gd.delivery_status(delivery, observed), gd.next_action(delivery, observed)
        if decision.get("action") != "complete" and status["delivery_status"] == "complete":
            status = dict(status, delivery_status="in_progress",
                          missing=[decision.get("pending") or decision.get("blocked") or f"next action {decision.get('action')}"])
        return {"goal": goal_id, "next": decision, **status, "executed": [], "stopped_by": None,
                "refused": refused, "observation_errors": observed["errors"]}
    stop, steps, requested = None, [], set()
    for _ in range(12):   # ponytail: each pass is one action; a delivery has a handful
        observed = observe(delivery, get, repo_name)
        _mark_merges(delivery, observed, repo_name)
        _observe_checkouts(delivery, observed, repo_name)
        _observe_finalized(goal_id, state, delivery, observed)
        action = gd.next_action(delivery, observed)
        status = gd.delivery_status(delivery, observed)
        state["delivery"] = delivery
        save(state)
        if put is None or "action" not in action or action["action"] == "complete" or stop:
            break
        if action["action"] == "merge" and action["change"] in requested:
            # one request per change per process: GitHub still showing it unmerged is an answer to
            # read again later, never a reason to ask twice (a lost response looks exactly like this)
            stop = f"merge of {action['change']} was requested and GitHub doesn't show it merged yet; resume again to re-observe"
            break
        earlier = delivery["changes"][action["change"]].get("merge_requested") if action["action"] == "merge" else None
        if earlier and earlier.get("head") == delivery["changes"][action["change"]]["head"]:
            # Repair 4: a request an earlier process persisted (it may have died mid-request, or lost the
            # answer) is never sent again automatically; GitHub's next observation answers it
            stop = (f"a merge of {action['change']} at {earlier['head'][:12]} was requested by an earlier process at "
                    f"{earlier.get('at')} and GitHub doesn't show it merged; it is not sent again. Re-observe, or Dorian decides")
            break
        if action["action"] == "merge":
            requested.add(action["change"])
        state, stop = _execute(goal_id, state, action, observed, get, put, repo_name)
        delivery = state["delivery"]
        steps.append({k: action.get(k) for k in ("action", "change", "checkout") if action.get(k)})
    if action.get("action") != "complete" and status["delivery_status"] == "complete":
        # review F2 (20261027-124210): the decision governs; saved records don't make a pending one complete
        status = dict(status, delivery_status="in_progress",
                      missing=[action.get("pending") or action.get("blocked") or f"next action {action.get('action')}"])
    if put is not None and action.get("action") == "complete" and status["delivery_status"] == "complete" and not state.get("outcome"):
        final = next((c for c in delivery["changes"].values() if c.get("pr") == state.get("final_pr")), None)
        if final and (final.get("merge") or {}).get("verified"):
            state["merge"] = final["merge"]["sha"]
            end(state, "complete", f"PR #{final['pr']} merged to main in {final['merge']['sha'][:12]}; "
                                   "release recorded and required checkouts synchronized")
            state = load(goal_id); delivery = state["delivery"]
    delivery["last_observed"] = {"at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "errors": observed["errors"],
                                 "authority": authority, "next": action, "delivery_status": status["delivery_status"],
                                 "steps": steps, "stopped_by": stop}
    state["delivery"] = delivery
    save(state)
    return {"goal": goal_id, "next": action, **status, "executed": steps, "stopped_by": stop,
            "observation_errors": observed["errors"]}


def _api(token, method, path, data):
    import urllib.request
    req = urllib.request.Request(f"{GITHUB_API}/" + path, method=method, data=json.dumps(data).encode(),
                                 headers={"Authorization": f"Bearer {token}", "Accept": "application/vnd.github+json",
                                          "Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.load(r)


def blocking_files(review_id):
    """Repo-relative files named by a review's blocking findings, every round, from the review
    record (the bound subject's path where there is one)."""
    rdir = os.environ.get("GSTACK_PEER_REVIEW_DIR")
    d = Path(rdir or "", review_id)
    if not rdir or not (d / "state.json").is_file():
        raise Refused(f"no review record {review_id} under GSTACK_PEER_REVIEW_DIR")
    files = set()
    for f in sorted(d.glob("round-*.json")):
        rec = json.loads(f.read_text())
        for x in rec.get("findings", []):
            if x.get("severity") == "blocking":
                s = (rec.get("subjects") or {}).get(x["id"]) or {}
                files.add(s["path"] if s.get("bound") else x["file"])
    return sorted(files)


def environments_of(get, name):
    """Every deployment environment GitHub reports for the repository: its environments and the
    environments its deployments name. A read that fails stops the caller; it never reads as none."""
    def read():
        envs, deps = get(f"repos/{name}/environments"), get(f"repos/{name}/deployments?per_page=100")
        if not isinstance(envs, dict) or not isinstance(deps, list):   # a 404 or an odd answer is unread, never none
            raise Refused(f"can't read {name}'s deployment environments; the gate can't assess what a merge sets off")
        return sorted({e["name"] for e in envs.get("environments") or []} | {x["environment"] for x in deps})
    return read


def main(argv, repo=gb.ROOT):
    rc = _main(argv, repo)
    if rc == 2 and argv[:1] == ["may"]:
        return rc                                     # GO-013 review F3: a usage error reads and delivers nothing
    if rc and argv[:1] == ["start"]:
        return rc                                     # GO-031 build review F1: a refused start reads and writes no run state
    goal_id = (argv + [None, None])[1]
    if goal_id and argv[0] not in ("record", "superseded", "spend") and ge.GOAL_ID.match(goal_id or "") and os.environ.get("GSTACK_GOAL_RUN_DIR"):
        msgs = outbox(goal_id)
        if msgs:                                      # GO-006: relay each one to Dorian
            print(json.dumps({"messages": [{k: m[k] for k in ("n", "kind", "trigger", "waits", "text")} for m in msgs]}))
    return rc


def _main(argv, repo=gb.ROOT):
    cmd, goal_id = (argv + [None, None])[:2]
    opts = dict(zip(argv[2::2], argv[3::2]))
    try:
        if cmd == "runs" and goal_id is None:          # GO-031
            running = runs_in_progress()
            print(json.dumps({"in_progress": running, "cap": RUN_CAP}))
            return 3 if len(running) >= RUN_CAP else 0
        if cmd == "superseded" and goal_id and set(opts) == {"--prs"}:
            try:
                prs = json.loads(Path(opts["--prs"]).read_text())
                if not isinstance(prs, list):
                    raise ValueError("not a list")
            except (OSError, ValueError):
                raise Refused(f"cannot read {opts['--prs']}")
            print(json.dumps(superseded(goal_id, prs)))
            return 0
        if cmd == "start" and goal_id and {"--pr", "--builder"} <= set(opts) <= {"--pr", "--builder", "--repo"}:
            start_check(goal_id)                       # GO-031 review F4: before the token and permission checks
            token = os.environ.get("GITHUB_TOKEN")
            if not token or os.environ.get("GSTACK_GOAL_RUN_TOKEN") != "1":
                raise Refused("start needs a goal-run token: run it under agent_token.py exec --goal-run --")
            name = opts.get("--repo", REPO)
            get = gb.github(token)
            perms = subprocess.run([sys.executable, str(Path(__file__).with_name("agent_token.py")), "permissions",
                                    "--goal-run", "--repo", name], capture_output=True, text=True)
            if perms.returncode:
                raise Refused(f"can't read the token's permissions: {perms.stderr.strip()[-300:]}")
            granted = dict(re.findall(r"^\s{2}(\w+)\s+(\w+)\s*$", perms.stdout, re.M))

            def create_branch(ref, sha):
                ge.git(repo, "push", "origin", f"{sha}:refs/heads/{ref}")

            def list_prs():                            # GO-031: page by page until a short page
                out, page = [], 1
                while True:
                    batch = get(f"repos/{name}/pulls?state=open&base=main&per_page=100&page={page}")
                    if not isinstance(batch, list):
                        raise ValueError(f"page {page} isn't a list")
                    out += [{"number": p["number"], "state": p["state"], "head": p["head"]["ref"],
                             "base": p["base"]["ref"]} for p in batch]
                    if len(batch) < 100:
                        return out
                    page += 1

            def close_pr(n, body):
                _api(token, "POST", f"repos/{name}/issues/{n}/comments", {"body": body})
                _api(token, "PATCH", f"repos/{name}/pulls/{n}", {"state": "closed"})

            start(repo, goal_id, int(opts["--pr"]), opts["--builder"],
                  lambda g, p, n: gb.verify(g, p, n, get), granted, create_branch, repo_name=name,
                  environments=environments_of(get, name), list_prs=list_prs, close_pr=close_pr)
            print(json.dumps({"started": goal_id}))
            return 0
        if cmd == "resume" and goal_id and set(opts) <= {"--repo"}:
            token = os.environ.get("GITHUB_TOKEN")
            if not token or os.environ.get("GSTACK_GOAL_RUN_TOKEN") != "1":
                raise Refused("resume needs a goal-run token: run it under agent_token.py exec --goal-run --")
            out = resume(goal_id, _github_get(token), opts.get("--repo", REPO),
                         put=lambda path, data: _api(token, "PUT", path, data))
            print(json.dumps(out, indent=1))
            return 0 if out.get("delivery_status") == "complete" or ("action" in out.get("next", {}) and not out.get("refused")) else 3
        if cmd == "next" and goal_id and not opts:
            ok, out = next_step(repo, goal_id)
            print(json.dumps(out))
            return 0 if ok else 3 if ok is None else 1
        if cmd == "call" and goal_id and set(opts) == {"--question", "--options", "--proposed-by", "--framed-by", "--head"}:
            print(json.dumps(open_call(repo, goal_id, opts["--question"], json.loads(opts["--options"]),
                                       opts["--proposed-by"], opts["--framed-by"], opts["--head"])))
            return 0
        if cmd == "council" and goal_id and set(opts) == {"--call", "--votes"}:
            print(json.dumps(council_votes(goal_id, int(opts["--call"]), json.loads(opts["--votes"]))))
            return 0
        if cmd == "answer" and goal_id and set(opts) == {"--call", "--choice", "--words"}:
            print(json.dumps(dorian_answers(goal_id, int(opts["--call"]), opts["--choice"], opts["--words"])))
            return 0
        if cmd == "merged" and goal_id and {"--head", "--item", "--unsure"} <= set(opts) <= {"--head", "--item", "--unsure", "--review"}:
            files = blocking_files(opts["--review"]) if "--review" in opts else ()
            out = merged(repo, goal_id, opts["--head"], int(opts["--item"]), opts["--unsure"], files)
            print(json.dumps(out))
            return 1 if out.get("outcome") else 0
        if cmd in ("blocked", "failed") and opts.get("--cause", "other") not in CAUSES:
            raise Refused(f"--cause is one of {', '.join(CAUSES)}")
        if cmd == "failed" and goal_id and set(opts) in ({"--item", "--reason"}, {"--item", "--reason", "--cause"}):
            print(json.dumps(failed(goal_id, int(opts["--item"]), opts["--reason"], opts.get("--cause", "other"))))
            return 1
        if cmd == "sync" and goal_id and not opts:
            token = os.environ.get("GITHUB_TOKEN")
            if not token or os.environ.get("GSTACK_GOAL_RUN_TOKEN") != "1":
                raise Refused("sync needs a goal-run token: run it under agent_token.py exec --goal-run --")
            envs = environments_of(gb.github(token), REPO)
            ge.git(repo, "fetch", "--no-tags", "origin", "+refs/heads/main:refs/remotes/origin/main")
            print(json.dumps(sync(repo, goal_id, envs)))
            return 0
        if cmd in ("finalize", "propose") and goal_id and set(opts) <= {"--repo"}:
            token = os.environ.get("GITHUB_TOKEN")
            if not token or os.environ.get("GSTACK_GOAL_RUN_TOKEN") != "1":
                raise Refused(f"{cmd} needs a goal-run token: run it under agent_token.py exec --goal-run --")
            name = opts.get("--repo", REPO)
            post = lambda path, data: _api(token, "POST", path, data)
            get = gb.github(token)
            envs = environments_of(get, name)
            ge.git(repo, "fetch", "--no-tags", "origin", "+refs/heads/main:refs/remotes/origin/main")
            out = (finalize(repo, goal_id, post, name, environments=envs) if cmd == "finalize"
                   else propose(goal_id, get, post, name, repo=repo, environments=envs))
            print(json.dumps(out))
            return 0
        if cmd == "may" and goal_id and {"--action", "--resource"} <= set(opts) <= {"--action", "--resource", "--head", "--review", "--pr", "--repo", "--sync"}:
            bad = ("every option takes a value (a dangling option was given)" if len(argv[2:]) % 2
                   else may_usage(opts))     # GO-013: a malformed call is the caller's mistake, not Dorian's call
            if bad:
                print(f"usage: {bad}", file=sys.stderr)
                return 2
            token = os.environ.get("GITHUB_TOKEN")
            if not token:
                raise Refused("may needs GITHUB_TOKEN to read the deployment environments: run it under agent_token.py exec --")
            review = None
            if "--review" in opts:
                rdir = os.environ.get("GSTACK_PEER_REVIEW_DIR")
                f = Path(rdir or "", opts["--review"], "state.json")
                if not rdir or not f.is_file():
                    raise Refused(f"no review record {opts['--review']} under GSTACK_PEER_REVIEW_DIR")
                review = json.loads(f.read_text())
                pk = f.with_name("packet.json")
                review["packet"] = json.loads(pk.read_text()) if pk.is_file() else None
            ge.git(repo, "fetch", "--no-tags", "origin", "+refs/heads/main:refs/remotes/origin/main")
            get, name = gb.github(token), opts.get("--repo", REPO)
            checks = pr = None
            if opts["--action"] == "merge" and "--head" in opts and "--pr" in opts:
                checks = gguard.latest_checks(get(f"repos/{name}/commits/{opts['--head']}/check-runs?per_page=100")["check_runs"])
                p = get(f"repos/{name}/pulls/{int(opts['--pr'])}")
                pr = {"number": p["number"], "head": p["head"]["sha"], "base_ref": p["base"]["ref"], "base": p["base"]["sha"]}
                ge.git(repo, "fetch", "--no-tags", "origin", f"+refs/pull/{pr['number']}/head:refs/remotes/origin/pr/{pr['number']}")
            comments = (pr_comments(get, name, pr["number"])   # GA-011: a closed goal lane's instruction
                        if pr and opts["--resource"] == "main" else None)
            approval = goal_approval(get, name, repo, review, p) if pr and opts["--resource"] == "main" else None   # GA-014
            print(json.dumps(act(repo, goal_id, opts["--action"], opts["--resource"], environments_of(get, name),
                                 head=opts.get("--head"), review=review, checks=checks, pr=pr, sync="--sync" in opts,
                                 comments=comments, authority=approval)))
            return 0
        if cmd == "resync" and goal_id and set(opts) == {"--head"}:
            print(json.dumps(resync(repo, goal_id, opts["--head"])))
            return 0
        if cmd == "refused" and goal_id and {"--pr"} <= set(opts) <= {"--pr", "--repo"}:
            token = os.environ.get("GITHUB_TOKEN")
            if not token:
                raise Refused("refused needs GITHUB_TOKEN: run it under agent_token.py exec --")
            print(json.dumps(refused(goal_id, int(opts["--pr"]), gb.github(token), opts.get("--repo", REPO))))
            return 0
        if cmd == "brief-check" and goal_id and set(opts) == {"--item", "--brief"}:
            print(json.dumps(brief_check(goal_id, int(opts["--item"]), Path(opts["--brief"]).read_text()), indent=1))
            return 0
        if cmd == "settle" and goal_id and set(opts) == {"--item", "--entry", "--as", "--how"}:
            print(json.dumps(settle(goal_id, int(opts["--item"]), opts["--entry"], opts["--as"], opts["--how"])))
            return 0
        if cmd == "why" and goal_id and {"--failure", "--answer"} <= set(opts) <= {"--failure", "--answer", "--item", "--family"}:
            print(json.dumps(why(goal_id, opts["--failure"], opts["--answer"],
                                 int(opts["--item"]) if "--item" in opts else None, opts.get("--family"))))
            return 0
        if cmd == "blocked" and goal_id and set(opts) in ({"--item", "--reason"}, {"--item", "--reason", "--cause"}):
            print(json.dumps(blocked(goal_id, int(opts["--item"]), opts["--reason"], opts.get("--cause", "other")))); return 0
        if cmd == "holdout-failed" and goal_id and set(opts) == {"--detail"}:
            print(json.dumps(holdout_failed(goal_id, opts["--detail"])))
            return 1
        if cmd == "review-failed" and goal_id and set(opts) == {"--review", "--detail"}:
            print(json.dumps(review_failed(goal_id, opts["--review"], opts["--detail"])))
            return 1
        if cmd == "ack" and goal_id and set(opts) == {"--escalation", "--words"}:
            print(json.dumps(acknowledge(goal_id, int(opts["--escalation"]), opts["--words"])))
            return 0
        if cmd == "stop" and goal_id and set(opts) == {"--reason"}:
            print(json.dumps(stop(goal_id, opts["--reason"])))
            return 1
        if cmd == "complete" and goal_id and {"--pr", "--merge"} <= set(opts) <= {"--pr", "--merge", "--repo"}:
            token = os.environ.get("GITHUB_TOKEN")
            if not token:
                raise Refused("complete needs GITHUB_TOKEN: run it under agent_token.py exec --")
            print(json.dumps(complete(goal_id, int(opts["--pr"]), opts["--merge"], gb.github(token),
                                      opts.get("--repo", REPO))))
            return 0
        if cmd == "spend" and goal_id and not opts:    # GO-033
            print(json.dumps(spend_by_item(goal_id)))
            return 0
        if cmd == "record" and goal_id and not opts:
            print(record(goal_id), end="")
            return 0
    except Refused as e:
        print(f"REFUSED: {e}")
        return 1
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
