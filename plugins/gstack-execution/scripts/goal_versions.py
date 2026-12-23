#!/usr/bin/env python3
"""GO-039: a build that goes wrong is kept as a version and started over, never deleted.

  goal_versions.py restart <repo-dir> <goal-id> --why "<what went wrong>" --next "<what to do differently>"
        (--resource <name> <monthly usd | unknown> <test | retained>)... | --no-resources
        [--spent-usd <total so far>] [--head <the failed item's commit, when it never reached goal/<id>>]
      Keeps origin's goal/<id> as the annotated tag attempt/<id>/1 and puts one new commit on goal/<id> whose
      files are origin/<the goal's base>'s, in one push that does both or neither, so the next attempt starts
      clean and stages already merged stay. No history is rewritten, reset or deleted. The goal, its tests, its spending and its counts carry
      over: a goal run by goal_run.py keeps its state folder, and in local mode --spent-usd says the total.
      Once per goal. Run it under agent_token.py exec, like any push. Safe to run again after a failure.
  goal_versions.py list <repo-dir>
      Every kept version, why it was dropped, what it still holds and what that costs a month.

There is no delete command: deleting old versions is one batch the Release Owner approves.
Exit 0 done, 1 refused, 2 bad arguments.
"""
import argparse
import json
import os
import subprocess
import sys
from decimal import Decimal, InvalidOperation
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import goal_brief as gb  # noqa: E402
import goal_envelope as ge  # noqa: E402
import goal_run as gr  # noqa: E402
import peer_review as pr  # noqa: E402

Refused = gr.Refused
SEEN = "refs/goal-versions"   # origin's attempt/* tags, as last fetched
FIELDS = {"goal", "attempt", "why", "next", "base", "start", "spent_usd", "spend_lines", "resources"}


def git(repo, *args, ok=False, text=None):
    r = subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True, input=text)
    if r.returncode and not ok:
        raise Refused(f"git {args[0]} failed: {r.stderr.strip()}")
    return r.stdout.strip() if not r.returncode else None


def usd(value):
    if value == "unknown":
        return value
    try:
        d = Decimal(value)
    except InvalidOperation:
        d = Decimal(-1)
    if not d.is_finite() or d < 0:
        raise Refused(f"{value!r} isn't an amount in dollars")
    return str(d)


def versions(repo):
    """The record in every attempt/* tag on origin, read into refs of its own so no local tag is touched."""
    git(repo, "fetch", "-q", "--no-tags", "--prune", "origin", f"+refs/tags/attempt/*:{SEEN}/*")
    out = []
    for ref in git(repo, "for-each-ref", "--format=%(refname)", SEEN).splitlines():
        name = "attempt/" + ref[len(SEEN) + 1:]
        try:
            rec = json.loads(git(repo, "for-each-ref", "--format=%(contents)", ref))
        except ValueError:
            rec = None
        if git(repo, "cat-file", "-t", ref) != "tag" or not isinstance(rec, dict) or set(rec) != FIELDS \
                or name != f"attempt/{rec['goal']}/{rec['attempt']}":
            raise Refused(f"tag {name} on origin carries no record this script wrote")
        out.append({**rec, "tag": name, "commit": git(repo, "rev-parse", f"{ref}^{{commit}}")})
    return out


def run_state(repo, goal_id, base):
    """goal_run.py's state for this goal, or None in local mode, which keeps none. A repository set up for
    goal mode has one, so a missing one there is a refusal, never local mode."""
    if os.environ.get("GSTACK_GOAL_RUN_DIR") and (gr.run_dir(goal_id) / "state.json").is_file():
        state, name = gr.load(goal_id), pr.github_name(str(repo))
        if name and name.casefold() != state["delivery"]["changes"]["final"]["repo"].casefold():
            raise Refused(f"{goal_id}'s run record is for another repository, not {name}")
        return state
    if pr.set_up_for_goals({"path": repo, "base": base}, goal_id):
        raise Refused(f"this repository runs goals through goal_run.py and {goal_id}'s run record isn't there; set GSTACK_GOAL_RUN_DIR")
    return None


def may_restart(state):
    """XE-049.6 stands: a failed holdout, a spend stop and a whole-goal review out of rounds end the goal."""
    if state.get("finalized_head") or state.get("final_pr"):
        raise Refused("the goal was already finalized; a failed holdout or whole-goal review ends the goal and is reported (XE-049.6)")
    if state["outcome"] and not state.get("may_restart"):
        raise Refused(f"the run ended and doesn't start over: {state['outcome']}: {state['reason']}")
    gr.refuse_if_held(state)
    if gr.gcalls.waiting(state.get("calls", [])):          # as next_step does
        raise Refused("a judgment call waits for Dorian's answer")
    d = gr.run_dir(state["goal"])
    stop, reasons, totals = gr.gs.status(d / "spend.jsonl", (d / "goal" / "GOAL.md").read_text())
    running = gr.runs_in_progress()                        # GO-031: a stopped run becomes a running one again
    if state["goal"] not in running and len(running) >= gr.RUN_CAP:
        raise Refused(f"{len(running)} goal runs are in progress: {', '.join(running)}")
    if stop:
        raise Refused("spend reached its stop, which ends the goal (XE-049.6): " + "; ".join(reasons))
    return totals


def restart(repo, goal_id, why, then, resources, spent=None, dropped=None):
    if not ge.GOAL_ID.match(goal_id):
        raise Refused(f"not a goal id: {goal_id!r}")
    if not why.strip() or not then.strip():
        raise Refused("say what went wrong and what the next attempt does differently")
    held = [n for n, _, holds in resources if holds == "retained"]
    if held:
        raise Refused(f"{', '.join(held)} holds retained content: back it up and move it; a goal with it never starts over")
    if any(holds != "test" for _, _, holds in resources):
        raise Refused("each resource holds `test` or `retained` content")
    if len({n for n, _, _ in resources}) != len(resources):
        raise Refused("two resources have the same name; name each one so it can be found")
    kept = [{"name": n, "monthly_usd": usd(cost)} for n, cost, _ in resources]
    git(repo, "fetch", "-q", "--no-tags", "--prune", "origin", "+refs/heads/*:refs/remotes/origin/*")
    branch, tag = f"goal/{goal_id}", f"attempt/{goal_id}/1"
    tip = git(repo, "rev-parse", "-q", "--verify", f"refs/remotes/origin/{branch}^{{commit}}", ok=True)
    if not tip:
        raise Refused(f"origin has no {branch}")
    base = base_of(repo, goal_id, branch)
    start = git(repo, "rev-parse", f"refs/remotes/origin/{base}^{{commit}}")
    state = run_state(repo, goal_id, start)
    if state and state.get("attempts"):
        raise Refused(f"{goal_id} already started over once; end the goal and report it")
    if state:
        if git(repo, "rev-parse", f"{start}:goals/{goal_id}") != state["tree"]:
            raise Refused(f"goals/{goal_id}/ on {base} isn't the goal this run was started on; a changed goal is a new goal")
        spent = may_restart(state).get("total")
    elif spent is None:
        raise Refused("local mode keeps no spending record: pass --spent-usd with the goal's total so far, which carries over")
    record = next((v for v in versions(repo) if v["tag"] == tag), None)
    begun = f"{goal_id}: start over from {base}"            # stays in the branch's history if the tag is ever deleted
    done = record or begun in git(repo, "log", "--format=%s", f"{start}..{tip}").splitlines()
    # with a run state that doesn't know of it, it's a first try that stopped before the state was written
    if done and not (state and record and git(repo, "merge-base", "--is-ancestor", record["start"], tip, ok=True) is not None):
        raise Refused(f"{goal_id} already started over once ({tag}); end the goal and report it")
    if not record:
        mine = git(repo, "rev-parse", "-q", "--verify", f"refs/heads/{branch}", ok=True)
        if mine and git(repo, "merge-base", "--is-ancestor", mine, tip, ok=True) is None:
            raise Refused(f"local {branch} has commits origin doesn't; push them first, so the kept version has them")
        old = git(repo, "rev-parse", "-q", "--verify", f"{dropped}^{{commit}}", ok=True) if dropped else tip
        if not old or not git(repo, "for-each-ref", f"--contains={old}", "refs/remotes/origin"):
            raise Refused(f"{dropped} isn't on origin; push the failed item's branch first")
        if git(repo, "merge-base", "--is-ancestor", tip, old, ok=True) is None:
            raise Refused(f"{dropped} doesn't hold everything on {branch}; the kept version must")
        if git(repo, "merge-base", "--is-ancestor", old, start, ok=True) is not None:
            raise Refused(f"{branch} has nothing {base} doesn't; name the failed item's commit with --head")
        new = git(repo, "commit-tree", f"{start}^{{tree}}", "-p", tip, "-p", start, "-F", "-",
                  text=f"{begun}\n\nThe dropped attempt is kept as {tag}.\nWhy: {why}\nNext: {then}\n")
        record = {"goal": goal_id, "attempt": 1, "why": why, "next": then, "base": start, "start": new, "spent_usd": spent,
                  "spend_lines": gr.ledger_lines(gr.run_dir(goal_id) / "spend.jsonl") if state else None, "resources": kept}
        kept_tag = git(repo, "mktag", text=f"object {old}\ntype commit\ntag {tag}\ntagger {git(repo, 'var', 'GIT_COMMITTER_IDENT')}\n\n"
                                           + json.dumps(record, indent=1) + "\n")
        # Both or neither, and only while the branch is where it was read. The lease never forces here: `new` descends from tip.
        git(repo, "push", "-q", "--atomic", "--no-follow-tags", f"--force-with-lease=refs/heads/{branch}:{tip}", "origin",
            f"{kept_tag}:refs/tags/{tag}", f"{new}:refs/heads/{branch}")
        record["commit"] = old
    if state:
        d = gr.run_dir(goal_id)
        # ponytail: a goal has one coordinator, so this check stands in for a lock; add one if two ever share a run
        if gr.load(goal_id) != state:
            raise Refused("the run's state changed while it was starting over; run this again")
        (d / "attempt-1.state.json").write_text(json.dumps(state, indent=1))
        if (d / "swarm").is_dir():
            (d / "swarm").rename(d / "swarm-attempt-1")
        state["attempts"] = [{"tag": tag, "why": record["why"], "next": record["next"], "spend_lines": record["spend_lines"]}]
        state.update(outcome=None, reason=None, may_restart=False, done=[], passing=[], results=[], brief_checks={},
                     main_at_start=record["base"])
        state["delivery"]["changes"]["final"]["base"] = record["base"]
        gr.save(state)
    return {"kept": tag, "commit": record["commit"], "branch": branch, "head": record["start"], "spent_usd": record["spent_usd"],
            "next": f"build from the new start: git fetch origin, then git merge --ff-only origin/{branch} in any checkout of it"}


def base_of(repo, goal_id, branch):
    """The approved brief's base branch. The goal branch was cut from it, so both hold the same goal
    folder; when they differ, the goal changed or the build edited its own copy."""
    path = f"goals/{goal_id}"
    brief = git(repo, "show", f"refs/remotes/origin/{branch}:{path}/GOAL.md", ok=True)
    try:
        base = gb.base_branch(brief) if brief is not None else None
    except ValueError as e:
        raise Refused(f"the brief's {e}")
    tree = [git(repo, "rev-parse", "-q", "--verify", f"refs/remotes/origin/{ref}:{path}", ok=True) for ref in (branch, base)] if base else [None]
    if base and git(repo, "cat-file", "-e", f"refs/remotes/origin/{base}:{path}/HALT", ok=True) is not None:
        raise Refused(f"{path}/HALT is on {base}")
    if not tree[0] or tree[0] != tree[-1]:
        raise Refused(f"{path}/ on {branch} isn't the one on {base or 'its base'}; a changed goal is a new goal")
    return base


def listing(repo):
    rows = versions(repo)
    costs = {f"{v['tag']}: {r['name']}": r["monthly_usd"] for v in rows for r in v["resources"]}
    return {"versions": rows, "recorded_monthly_usd": str(sum((Decimal(c) for c in costs.values() if c != "unknown"), Decimal(0))),
            "cost_unknown": sorted(n for n, c in costs.items() if c == "unknown"),
            "to_delete": "Ask the Release Owner once for the whole batch. Then delete each resource with its provider, and "
                         "each tag with: git push origin --delete <tag>. A dropped attempt's commits stay in its goal branch's history."}


def main(argv):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("restart")
    r.add_argument("repo"); r.add_argument("goal")
    r.add_argument("--why", required=True); r.add_argument("--next", required=True, dest="then")
    g = r.add_mutually_exclusive_group(required=True)
    g.add_argument("--resource", nargs=3, action="append", metavar=("NAME", "MONTHLY_USD", "HOLDS"))
    g.add_argument("--no-resources", action="store_true")
    r.add_argument("--spent-usd")
    r.add_argument("--head", help="the failed item's last commit on origin, when it never reached goal/<id>")
    sub.add_parser("list").add_argument("repo")
    a = ap.parse_args(argv)
    try:
        out = listing(a.repo) if a.cmd == "list" else restart(
            a.repo, a.goal, a.why, a.then, a.resource or [], usd(a.spent_usd) if a.spent_usd else None, a.head)
    except Refused as e:
        print(f"REFUSED: {e}", file=sys.stderr)
        return 1
    print(json.dumps(out, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
