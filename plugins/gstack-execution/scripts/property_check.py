#!/usr/bin/env python3
"""Six properties in design items (100x-ideas item 5).

  property_check.py check <DESIGN.md> --items <id>[,<id>...]

An item with a `Properties:` line is logic-heavy: it is `Properties: not applicable, <reason of 3+ words>` or the
six lines State, Transitions, Preconditions, Postconditions, Invariants, Liveness directly after it, each with a
value of 4+ words that is not tbd, n/a, none or todo. Prints `MISSING <id> <Property>` then `VAGUE <id> <Property>`.
Exit 0 all pass, 1 something printed, 2 bad argument, missing file or an id with no heading.

The idea is from github.com/DeadInternetStudios/100x-engineer-skill (MIT); no code is used.
"""
import re
import sys

NAMES = ["State", "Transitions", "Preconditions", "Postconditions", "Invariants", "Liveness"]
HEAD = re.compile(r"^### (\S+) [–-](?: .*)?$")
END = re.compile(r"^#{2,3}(?!#)")
USAGE = "usage: property_check.py check <DESIGN.md> --items <id>[,<id>...]"


def item_lines(lines, item_id):
    """Lines under the first `### <id> – <title>` heading, up to the next ## or ### heading; None if no heading."""
    for n, line in enumerate(lines):
        m = HEAD.match(line)
        if m and m.group(1) == item_id:
            body = []
            for rest in lines[n + 1:]:
                if END.match(rest):
                    break
                body.append(rest)
            return body
    return None


def vague(value):
    return value.lower() in ("", "tbd", "n/a", "none", "todo") or len(value.split()) < 4


def judge(item_id, body):
    """(MISSING lines, VAGUE lines) for one item body."""
    start = next((n for n, l in enumerate(body) if l.startswith("Properties:")), None)
    if start is None:
        return [], []
    rest = body[start][len("Properties:"):].strip()
    if rest.startswith("not applicable"):
        tail = rest[len("not applicable"):]
        reason = tail[1:] if tail.startswith(",") else ""
        return [], ([] if len(reason.split()) >= 3 else [f"VAGUE {item_id} Properties"])
    missing, vag = [], []
    for k, name in enumerate(NAMES):
        line = body[start + 1 + k] if start + 1 + k < len(body) else ""
        if not line.startswith(name + ":"):
            missing.append(f"MISSING {item_id} {name}")
        elif vague(line[len(name) + 1:].strip()):
            vag.append(f"VAGUE {item_id} {name}")
    return missing, vag


def main(argv):
    ids = argv[3].split(",") if len(argv) == 4 and argv[0] == "check" and argv[2] == "--items" else None
    if not ids or "" in ids:
        print(USAGE, file=sys.stderr)
        return 2
    try:
        with open(argv[1], encoding="utf-8") as f:
            lines = f.read().splitlines()
    except (OSError, ValueError) as e:
        print(f"cannot read {argv[1]}: {e}", file=sys.stderr)
        return 2
    printed, absent = False, False
    for item_id in ids:
        body = item_lines(lines, item_id)
        if body is None:
            print(f"no such item {item_id}", file=sys.stderr)
            absent = True
            continue
        if not any(l.startswith("Properties:") for l in body):
            print(f"skipped {item_id}: no Properties line", file=sys.stderr)
        for out in sum(judge(item_id, body), []):
            print(out)
            printed = True
    return 2 if absent else 1 if printed else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
