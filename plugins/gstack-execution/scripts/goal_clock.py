#!/usr/bin/env python3
"""Time budget with wrap-up for goal runs (100x-ideas item 4).

  goal_clock.py set <goal-id> --until <ISO 8601 time>   store the end time in the run folder's clock.json
  goal_clock.py state <goal-id>                          running, wrap-up (from 80% of the span) or over

goal_run.next_step reads clock.json: in wrap-up or over it starts no new item and says how many are done.
A run with no readable clock.json behaves as it did before.

The idea is from github.com/DeadInternetStudios/100x-engineer-skill (MIT); no code is used.

ponytail: real clock only; the tests move the stored times, so there is nothing to inject.
"""
import json
import sys
from datetime import datetime, timezone

WRAP = 0.8


def parse(text):
    """An ISO 8601 time as an aware UTC datetime (no zone reads as UTC); ValueError when it isn't one."""
    if not isinstance(text, str):
        raise ValueError("not text")
    t = datetime.fromisoformat(text.strip().replace("Z", "+00:00").replace("z", "+00:00"))
    return t.replace(tzinfo=timezone.utc) if t.tzinfo is None else t.astimezone(timezone.utc)


def text(t):
    return t.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def read(run_dir):
    """(started, until) from clock.json in run_dir, or None when it is missing, unreadable, lacks a key or
    holds a time that isn't one or an end that isn't after the start."""
    try:
        with open(f"{run_dir}/clock.json", encoding="utf-8") as f:
            c = json.load(f)
        started, until = parse(c["started"]), parse(c["until"])
    except (OSError, ValueError, KeyError, TypeError):
        return None
    return (started, until) if until > started else None


def phase(clock, now=None):
    """running, wrap-up or over for a (started, until) pair."""
    if clock is None:
        return "running"
    started, until = clock
    now = now or datetime.now(timezone.utc)
    if now >= until:
        return "over"
    return "wrap-up" if (now - started) >= (until - started) * WRAP else "running"


def wrap_up(state):
    """`wrap-up: <n> of <m> items done, <m-n> left` from the run state's plan items and done list."""
    items = {i["n"] for i in state["items"]}
    n = len(items & set(state["done"]))
    return f"wrap-up: {n} of {len(items)} items done, {len(items) - n} left"


def main(argv):
    import goal_run   # the run folder is goal_run's; imported here because goal_run imports this module
    try:
        if len(argv) == 4 and argv[0] == "set" and argv[2] == "--until":
            try:
                until = parse(argv[3])
            except ValueError:
                print(f"bad --until: {argv[3]}", file=sys.stderr)
                return 2
            now = datetime.now(timezone.utc).replace(microsecond=0)
            until = until.replace(microsecond=0)   # stored to the second, so judged to the second
            if until <= now:
                print("--until must be after now", file=sys.stderr)
                return 2
            d = goal_run.run_dir(argv[1])
            d.mkdir(parents=True, exist_ok=True)
            (d / "clock.json").write_text(json.dumps({"started": text(now), "until": text(until)}) + "\n")
            return 0
        if len(argv) == 2 and argv[0] == "state":
            print(phase(read(goal_run.run_dir(argv[1]))))
            return 0
    except goal_run.Refused as e:
        print(str(e), file=sys.stderr)
        return 2
    print("usage: goal_clock.py set <goal-id> --until <ISO 8601 time> | state <goal-id>", file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
