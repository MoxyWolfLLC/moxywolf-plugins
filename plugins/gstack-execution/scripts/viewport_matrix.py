#!/usr/bin/env python3
"""Screen-size check for QA (100x-ideas item 3).

  viewport_matrix.py matrix <phone|tablet|desktop|all>   one WIDTHxHEIGHT per line
  viewport_matrix.py check <results.json>                name each defect; exit 1 on a broken one

results.json is {"states": [{"viewport": "390x844", "state": "initial", "elements": 120, "overflow": 0,
"small_targets": 2, "small_text": 0, "console_errors": 0}]}. Broken: overflow or console_errors above 0, or
a state with no elements examined. Weak: small_targets above 0, and small_text above 0 at 480 wide or less.

The idea is from github.com/DeadInternetStudios/100x-engineer-skill (MIT); no code is used.
"""
import json
import re
import sys

MATRICES = {"phone": ["390x844", "320x568", "844x390"], "tablet": ["768x1024", "1024x768"],
            "desktop": ["1280x800", "1920x1080"]}
MATRICES["all"] = MATRICES["phone"] + MATRICES["tablet"] + MATRICES["desktop"]
KEYS = ("viewport", "state", "elements", "overflow", "small_targets", "small_text", "console_errors")
USAGE = "usage: viewport_matrix.py matrix <name> | check <results.json>"


class Bad(Exception):
    pass


def load(path):
    try:
        with open(path, encoding="utf-8") as f:
            text = f.read()
    except (OSError, UnicodeDecodeError):
        print(f"unreadable: {path}", file=sys.stderr)
        raise SystemExit(2)
    try:
        data = json.loads(text)
    except ValueError as e:
        raise Bad(f"not valid JSON: {e}")
    if not isinstance(data, dict):
        raise Bad("the top level is not an object")
    states = data.get("states")
    if not isinstance(states, list) or not states:
        raise Bad("states is missing, not a list or empty")
    for i, s in enumerate(states):
        if not isinstance(s, dict):
            raise Bad(f"state {i} is not an object")
        for k in KEYS:
            if k not in s:
                raise Bad(f"state {i} lacks {k}")
        if not isinstance(s["state"], str):
            raise Bad(f"state {i}: state is not text")
        if not isinstance(s["viewport"], str) or not re.fullmatch(r"[0-9]+x[0-9]+", s["viewport"]) \
                or 0 in map(int, s["viewport"].split("x")):
            raise Bad(f"state {i}: viewport is not <width>x<height> of whole numbers above 0")
        for k in KEYS[2:]:
            if type(s[k]) is not int or s[k] < 0:
                raise Bad(f"state {i}: {k} is not a non-negative whole number")
    return states


def check(path):
    try:
        states = load(path)
    except Bad as e:
        print(f"bad shape: {e}", file=sys.stderr)
        return 2
    out, broken = [], False
    for s in states:
        v, name = s["viewport"], s["state"]
        narrow = int(v.split("x")[0]) <= 480
        if s["elements"] == 0:
            out.append(f"BROKEN {v} {name} elements 0")
            broken = True
        for kind, metric in (("BROKEN", "overflow"), ("BROKEN", "console_errors"), ("WEAK", "small_targets"),
                             ("WEAK", "small_text")):
            if s[metric] and (metric != "small_text" or narrow):
                out.append(f"{kind} {v} {name} {metric} {s[metric]}")
                broken |= kind == "BROKEN"
    if out:
        print("\n".join(out))
    return 1 if broken else 0


def main(argv):
    if len(argv) == 2 and argv[0] == "matrix":
        if argv[1] not in MATRICES:
            print(f"unknown matrix {argv[1]}", file=sys.stderr)
            return 2
        print("\n".join(MATRICES[argv[1]]))
        return 0
    if len(argv) == 2 and argv[0] == "check":
        return check(argv[1])
    print(USAGE, file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
