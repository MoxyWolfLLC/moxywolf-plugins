#!/usr/bin/env python3
"""GO-039: a build that goes wrong is kept as a version and started over, never deleted.

  goal_versions.py restart <repo-dir> <goal-id> --why "<what went wrong>" --next "<what to do differently>"
        (--resource <name> <monthly usd | unknown> <test | retained>)... | --no-resources
        [--spent-usd <total so far>] [--head <the failed item's commit, when it never reached goal/<id>>]
      Keeps origin's goal/<id> as the annotated tag attempt/<id>/1 and puts one new commit on goal/<id> whose
      files are origin/<the goal's base>'s, in one push that does both or neither, so the next attempt starts
      clean and stages already merged stay. No history is rewritten, reset or deleted. The goal, its tests, its
      limits and its spending carry over: a goal run by goal_run.py keeps its state folder, and in local mode
      --spent-usd says the total, which can't be checked, only held to the brief's Spend cap.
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
import goal_clock  # noqa: E402
import goal_envelope as ge  # noqa: E402
import goal_run as gr  # noqa: E402
import peer_review as pr  # noqa: E402

Refused = gr.Refused
SEEN = "refs/goal-versions"   # origin's attempt/* tags, as last fetched
HEADS = "refs/goal-heads"     # origin's branches, apart from refs/remotes so a prune drops no reference anyone else keeps
FIELDS = {"goal", "attempt", "why", "next", "base", "start", "spent_usd", "spend_lines", "resources"}


def git(repo, *args, ok=False, text=None):
    r = subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True, input=text)
    if r.returncode and not ok:
        raise Refused(f"git {args[0]} failed: {r.stderr.strip()}")
    return r.stdout.strip() if not r.returncode else None


def base_has(repo, base, commit):
    """True when some commit on base already held everything in `commit`, however it was merged: merging `commit`
    into it changes nothing. Each base commit is asked, so later work on the same lines doesn't hide a squash.
    ponytail: a squash whose conflicts were settled by hand isn't seen; GitHub's merge record would show it."""
    fork = git(repo, "merge-base", base, commit)
    for c in [base, *git(repo, "rev-list", "--first-parent", f"{fork}..{base}").splitlines()]:
        r = subprocess.run(["git", "-C", str(repo), "merge-tree", "--write-tree", c, commit], capture_output=True, text=True)
        if r.returncode not in (0, 1):                     # 1 is a conflict
            raise Refused(f"git merge-tree failed (it needs git 2.38 or later): {r.stderr.strip()}")
        if not r.returncode and r.stdout.strip() == git(repo, "rev-parse", f"{c}^{{tree}}"):
            return True
    return False


def note(what, found):
    """One line naming up to 20 things and counting the rest, or no line when there are none."""
    return [f"{what}: {', '.join(found[:20])}" + (f" and {len(found) - 20} more" if len(found) > 20 else "")] if found else []


def only_here(repo):
    """What this clone holds and origin doesn't, for a person to look at: refs with commits no branch on origin or kept
    version has, other worktrees' detached commits, and each worktree's uncommitted files. Nothing is changed."""
    out = git(repo, "-c", "log.showSignature=false", "log", "--all", "--format=%H|%P|%D", "--decorate=full", "--decorate-refs=refs/", "--not", f"--glob={HEADS}", f"--glob={SEEN}")
    rows = [ln.split("|", 2) for ln in out.splitlines()]
    parents = {p for _, ps, _ in rows for p in ps.split()}
    refs = []
    for sha, _, names in rows:
        named = [n.removeprefix("HEAD -> ").removeprefix("tag: ") for n in names.split(", ") if n and n != "HEAD"]
        refs += named or ([f"detached commit {sha[:12]}"] if sha not in parents else [])
    files = []
    for ln in git(repo, "worktree", "list", "--porcelain").splitlines():
        if ln.startswith("worktree "):
            at = ln.removeprefix("worktree ")
            if Path(at).exists():                            # one whose folder is gone has nothing to read
                state = git(at, "status", "--porcelain", "--untracked-files=normal", ok=True)
                files += [f"{at} (can't be read)"] if state is None else [f"{at}: {f.split(maxsplit=1)[-1]}" for f in state.splitlines()]
    left = "so not in the kept version, and left as they are"
    return note(f"commits no branch on origin has, {left}", refs) + note(f"files not committed, {left}", files)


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
    git(repo, "fetch", "-q", "--no-tags", "--prune", "--refmap=", "origin", f"+refs/tags/attempt/*:{SEEN}/*")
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
    if any(m.get("trigger") == "review_cap" for m in state.get("messages", [])):   # a blocked item leaves a parallel run open
        raise Refused("an item's review rounds ran out, which ends the goal and is reported (XE-049.6)")
    stuck = [n for n, cause in state.get("blocked", {}).items() if cause != "build" and int(n) not in state["done"]]
    if stuck:
        raise Refused(f"item {stuck[0]} is blocked, and not because its code couldn't be made to work; end the goal and report it")
    if len(state["done"]) >= state["max_items"] and len(state["done"]) < len(state["items"]):   # next would end it as exhausted
        raise Refused(f"the goal's Max items ({state['max_items']}) are used with plan items left; end the goal and report it")
    if goal_clock.phase(goal_clock.read(str(d))) != "running":
        raise Refused("the goal's time budget is in wrap-up or over, so no new attempt starts")
    if stop:
        raise Refused("spend reached its stop, which ends the goal (XE-049.6): " + "; ".join(reasons))
    return totals


def restart(repo, goal_id, why, then, resources, spent=None, dropped=None, month_spent=None):
    if not ge.GOAL_ID.match(goal_id):
        raise Refused(f"not a goal id: {goal_id!r}")
    if not why.strip() or not then.strip():
        raise Refused("say what went wrong and what the next attempt does differently")
    held = [n for n, _, holds in resources if holds == "retained"]
    if held:
        raise Refused(f"{', '.join(held)} holds retained content: back it up and move it; a goal with it never starts over")
    if any(holds != "test" for _, _, holds in resources):
        raise Refused("each resource holds `test` or `retained` content")
    if any(not n.strip() for n, _, _ in resources):
        raise Refused("a resource has no name; name each one so it can be found")
    if len({n for n, _, _ in resources}) != len(resources):
        raise Refused("two resources have the same name; name each one so it can be found")
    if spent == "unknown":
        raise Refused("'unknown' isn't an amount in dollars; without the total a goal can't be held to its cap")
    spent = usd(spent) if spent is not None else None
    kept = [{"name": n, "monthly_usd": usd(cost)} for n, cost, _ in resources]
    git(repo, "fetch", "-q", "--no-tags", "--prune", "--refmap=", "origin", f"+refs/heads/*:{HEADS}/*")
    # before anything is pushed: a bare repository has no work tree, and a shallow one can't show an earlier restart
    git(repo, "status", "--porcelain")
    if git(repo, "rev-parse", "--is-shallow-repository") != "false":
        raise Refused("this is a shallow clone, so an earlier restart may not show; run git fetch --unshallow first")
    branch, tag = f"goal/{goal_id}", f"attempt/{goal_id}/1"
    tip = git(repo, "rev-parse", "-q", "--verify", f"{HEADS}/{branch}^{{commit}}", ok=True)
    if not tip:
        raise Refused(f"origin has no {branch}")
    base = base_of(repo, goal_id, branch)
    start = git(repo, "rev-parse", f"{HEADS}/{base}^{{commit}}")
    state = run_state(repo, goal_id, start)
    if state and state.get("attempts"):
        raise Refused(f"{goal_id} already started over once; end the goal and report it")
    if state:
        if git(repo, "rev-parse", f"{start}:goals/{goal_id}") != state["tree"]:
            raise Refused(f"goals/{goal_id}/ on {base} isn't the goal this run was started on; a changed goal is a new goal")
        spent = may_restart(state).get("total")
    elif spent is None:
        raise Refused("local mode keeps no spending record: pass --spent-usd with the goal's total so far, which carries over")
    else:
        try:
            cap = gr.gs.limits(git(repo, "show", f"{start}:goals/{goal_id}/GOAL.md"))[1]
        except (KeyError, AttributeError, InvalidOperation) as e:
            raise Refused(f"the brief's Spend cap can't be read ({e!r})")
        if Decimal(spent) >= gr.gs.STOP_AT * cap:
            over = f"spend reached its stop: ${spent} of the ${cap} Spend cap (stop at 80%)"
            try:                                           # GA-015: another cap's worth, inside the month's limit
                gr.gs.month_limit("aigateway")
                if month_spent is None:
                    raise Refused(f"{over}; raise the limit with --month-spent <what Vercel cost this month> (GA-015)")
                gr.gs.room("aigateway", cap, month_spent)
            except gr.gs.Refused as e:
                raise Refused(f"{over}, which ends the goal (XE-049.6): {e}")
    notes = []
    seen = versions(repo)
    here = only_here(repo)                                 # everything is read before the push, so nothing can fail right after it
    record = next((v for v in seen if v["tag"] == tag), None)
    begun = f"{goal_id}: start over from {base}"            # stays in the branch's history if the tag is ever deleted
    done = record or begun in git(repo, "log", "--format=%s", tip).splitlines()   # all of it: a merged stage puts it on the base too
    # with a run state that doesn't know of it, it's a first try that stopped before the state was written
    if done and not (state and record and git(repo, "merge-base", "--is-ancestor", record["start"], tip, ok=True) is not None):
        raise Refused(f"{goal_id} already started over once ({tag}); end the goal and report it")
    if not record:
        old = git(repo, "rev-parse", "-q", "--verify", f"{dropped}^{{commit}}", ok=True) if dropped else tip
        if not old or not git(repo, "for-each-ref", f"--contains={old}", HEADS):
            raise Refused(f"{dropped} isn't on origin; push the failed item's branch first")
        if git(repo, "merge-base", "--is-ancestor", tip, old, ok=True) is None:
            raise Refused(f"{dropped} doesn't hold everything on {branch}; the kept version must")
        if begun in git(repo, "log", "--format=%s", old).splitlines():
            raise Refused(f"{goal_id} already started over once ({dropped} holds that restart); end the goal and report it")
        if git(repo, "rev-parse", "-q", "--verify", f"{old}:goals/{goal_id}", ok=True) != git(repo, "rev-parse", f"{start}:goals/{goal_id}"):
            raise Refused(f"goals/{goal_id}/ at {dropped or branch} isn't the one on {base}, and a build never edits its own goal; put it back in a new commit first")
        mine = [ref for ref in ("HEAD", f"refs/heads/{branch}") if git(repo, "rev-parse", "-q", "--verify", ref, ok=True)
                and git(repo, "rev-list", "-1", ref, "--not", f"--glob={HEADS}")]
        if mine:
            raise Refused(f"local {', '.join(mine)} has commits no branch on origin has; push them first, so the kept version can have them")
        if base_has(repo, start, old):
            raise Refused(f"{branch} has nothing {base} doesn't; name the failed item's commit with --head")
        made = [f for f in git(repo, "log", "--format=", "-c", "--name-only", f"{start}..{old}").splitlines()   # every commit, merges too: one may be removed again
                if "supabase/migrations/" in f.lower()]
        if made and not kept:
            raise Refused(f"the attempt holds a database migration ({made[0]}): name the database it ran on with --resource, a local one at 0")
        first = git(repo, "rev-list", "--reverse", f"{start}..{old}").splitlines()[0]
        here += note("built on this attempt, on origin and not in the kept version", git(
            repo, "for-each-ref", "--format=%(refname:lstrip=2)", f"--contains={first}", f"--no-merged={old}", HEADS).splitlines())
        new = git(repo, "commit-tree", f"{start}^{{tree}}", "-p", old, "-p", start, "-F", "-",
                  text=f"{begun}\n\nThe dropped attempt is kept as {tag}.\nWhy: {why}\nNext: {then}\n")
        record = {"goal": goal_id, "attempt": 1, "why": why, "next": then, "base": start, "start": new, "spent_usd": spent,
                  "spend_lines": gr.ledger_lines(gr.run_dir(goal_id) / "spend.jsonl") if state else None, "resources": kept}
        kept_tag = git(repo, "mktag", text=f"object {old}\ntype commit\ntag {tag}\ntagger {git(repo, 'var', 'GIT_COMMITTER_IDENT')}\n\n"
                                           + json.dumps(record, indent=1) + "\n")
        # Both or neither, and only while the branch is where it was read. The lease never forces here: `new` descends from old, which holds tip.
        git(repo, "push", "-q", "--atomic", "--no-follow-tags", f"--force-with-lease=refs/heads/{branch}:{tip}", "origin",
            f"{kept_tag}:refs/tags/{tag}", f"{new}:refs/heads/{branch}")
        record["commit"] = old
    since = git(repo, "rev-list", f"{record['start']}..{tip}").splitlines() if done else []   # a first try got as far as the push
    if since:
        notes.append(f"built on {branch} since the first try and counted for no item, so check it before item 1: {', '.join(c[:12] for c in since)}")
    notes += here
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
                     main_at_start=record["base"], blocked={})
        state["delivery"]["changes"]["final"]["base"] = record["base"]
        gr.save(state)
    return {"kept": tag, "commit": record["commit"], "branch": branch, "head": record["start"], "spent_usd": record["spent_usd"], "notes": notes,
            "next": f"build from the new start: git fetch origin, then git merge --ff-only origin/{branch} in any checkout of it"}


def base_of(repo, goal_id, branch):
    """The approved brief's base branch. The goal branch was cut from it, so both hold the same goal
    folder; when they differ, the goal changed or the build edited its own copy."""
    path = f"goals/{goal_id}"
    brief = git(repo, "show", f"{HEADS}/{branch}:{path}/GOAL.md", ok=True)
    try:
        base = gb.base_branch(brief) if brief is not None else None
    except ValueError as e:
        raise Refused(f"the brief's {e}")
    tree = [git(repo, "rev-parse", "-q", "--verify", f"{HEADS}/{ref}:{path}", ok=True) for ref in (branch, base)] if base else [None]
    if base and git(repo, "ls-tree", "--name-only", f"{HEADS}/{base}", "--", f"{path}/HALT"):   # a failed read refuses
        raise Refused(f"{path}/HALT is on {base}")
    if not tree[0] or tree[0] != tree[-1]:
        raise Refused(f"{path}/ on {branch} isn't the one on {base or 'its base'}; a changed goal is a new goal")
    return base


def monthly(resources):
    """The recorded cost of some resources in dollars a month, and the names of those whose cost isn't known."""
    return {"monthly_usd": str(sum((Decimal(r["monthly_usd"]) for r in resources if r["monthly_usd"] != "unknown"), Decimal(0))),
            "cost_unknown": sorted(r["name"] for r in resources if r["monthly_usd"] == "unknown")}


def listing(repo):
    rows = [{**v, **monthly(v["resources"])} for v in versions(repo)]
    total = monthly([{**r, "name": f"{v['tag']}: {r['name']}"} for v in rows for r in v["resources"]])
    return {"versions": rows, "recorded_monthly_usd": total["monthly_usd"], "cost_unknown": total["cost_unknown"],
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
    r.add_argument("--month-spent", help="GA-015: what Vercel cost this month, when the total is at the brief's stop")
    r.add_argument("--head", help="the failed item's last commit on origin, when it never reached goal/<id>")
    sub.add_parser("list").add_argument("repo")
    a = ap.parse_args(argv)
    try:
        out = listing(a.repo) if a.cmd == "list" else restart(
            a.repo, a.goal, a.why, a.then, a.resource or [], a.spent_usd, a.head, a.month_spent)
    except Refused as e:
        print(f"REFUSED: {e}", file=sys.stderr)
        return 1
    print(json.dumps(out, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
