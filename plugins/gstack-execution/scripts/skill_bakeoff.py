#!/usr/bin/env python3
"""Blind skill bakeoff (100x-ideas item 6). Calls no model; the agent runs the arms and the judges.

  skill_bakeoff.py init <dir> --briefs <file> --seed <n>   key.json, key.sha256, and judge folders as outputs arrive
  skill_bakeoff.py score <dir>                              map verdicts back through the key and sign-test them

Exit 0 after a verdict, 2 for a refusal (bad briefs, missing or altered key, a `why` naming the arms).

The idea is from github.com/DeadInternetStudios/100x-engineer-skill (MIT); no code is used.
"""
import hashlib
import json
import random
import re
import sys
from math import comb
from pathlib import Path

BANNED = re.compile(r"\b(on|off|skill|arm)\b", re.IGNORECASE)
ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]*$")
QUESTION = ('Which answer does the task better? Reply with a JSON file verdict.json: '
            '{"pick": "a"|"b"|"tie", "why": "<one sentence>"}')


def fail(message):
    print(message, file=sys.stderr)
    return 2


def read_briefs(path):
    """The briefs as a list of {id, task}, or an error message."""
    try:
        briefs = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        return f"cannot read briefs {path}: {e}"
    if not isinstance(briefs, list) or not all(
            isinstance(b, dict) and isinstance(b.get("id"), str) and isinstance(b.get("task"), str) for b in briefs):
        return "briefs must be a JSON list of {\"id\": text, \"task\": text}"
    seen = set()
    for b in briefs:
        if not ID.match(b["id"]) or b["id"] in seen or BANNED.search(b["id"] + "-1"):
            return f"refused brief id: {b['id']}"
        seen.add(b["id"])
    return briefs


def init(d, briefs_path, seed):
    briefs = read_briefs(briefs_path)
    if isinstance(briefs, str):
        return fail(briefs)
    d = Path(d)
    key_path, seal_path = d / "key.json", d / "key.sha256"
    if key_path.exists():
        if not seal_path.exists():
            return fail(f"{seal_path} is missing")
        try:
            key = json.loads(key_path.read_bytes())
            first = key["first"]
        except (ValueError, KeyError, TypeError):
            return fail(f"cannot read {key_path}")
        missing = [b["id"] for b in briefs if b["id"] not in first]
        if missing:
            return fail(f"brief ids not in the key: {', '.join(missing)}")
    else:
        rng = random.Random(seed)
        key = {"seed": seed, "first": {b["id"]: rng.choice(["on", "off"]) for b in briefs}}
        data = (json.dumps(key, indent=2) + "\n").encode()
        d.mkdir(parents=True, exist_ok=True)
        key_path.write_bytes(data)
        seal_path.write_text(hashlib.sha256(data).hexdigest() + "\n")
    for b in briefs:
        runs = d / "runs" / b["id"]
        if not (runs / "on.txt").exists() or not (runs / "off.txt").exists():
            continue
        first = key["first"][b["id"]]
        for order, shown in ((1, [first, "off" if first == "on" else "on"]), (2, ["off" if first == "on" else "on", first])):
            folder = d / "judge" / f"{b['id']}-{order}"
            if folder.exists():
                continue
            folder.mkdir(parents=True)
            (folder / "a.txt").write_bytes((runs / f"{shown[0]}.txt").read_bytes())
            (folder / "b.txt").write_bytes((runs / f"{shown[1]}.txt").read_bytes())
            (folder / "ask.md").write_text(b["task"] + "\n\n" + QUESTION + "\n")
    return 0


def verdict(folder):
    """The pick ("a", "b" or "tie") and why from folder/verdict.json, or None when missing or malformed."""
    try:
        v = json.loads((folder / "verdict.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    if not isinstance(v, dict) or v.get("pick") not in ("a", "b", "tie") or not isinstance(v.get("why"), str):
        return None
    return v["pick"], v["why"]


def raw(folder):
    """The text of folder/verdict.json, or "" when it can't be read: a malformed verdict is still searched."""
    try:
        return (folder / "verdict.json").read_text(encoding="utf-8")
    except (OSError, ValueError):
        return ""


def decoded_why(folder):
    """The rationale after JSON decoding (so an escaped arm name shows), whatever the pick; "" when there is none."""
    try:
        v = json.loads(raw(folder))
    except ValueError:
        return ""
    return v["why"] if isinstance(v, dict) and isinstance(v.get("why"), str) else ""


def score(d):
    d = Path(d)
    for name in ("key.json", "key.sha256"):
        if not (d / name).exists():
            return fail(f"{d / name} is missing")
    data = (d / "key.json").read_bytes()
    if (d / "key.sha256").read_text().strip().lower() != hashlib.sha256(data).hexdigest():
        return fail("key.json does not match key.sha256")
    try:
        first = json.loads(data)["first"]
    except (ValueError, KeyError, TypeError):
        return fail("cannot read key.json")
    folders = {i: [d / "judge" / f"{i}-{n}" for n in (1, 2)] for i in first}
    banned = sorted(f.name for pair in folders.values() for f in pair if BANNED.search(raw(f)))
    banned = sorted(set(banned) | {f.name for pair in folders.values() for f in pair if BANNED.search(decoded_why(f))})
    if banned:
        return fail("\n".join(f"refused: {name}" for name in banned))
    wins = {"on": 0, "off": 0}
    ties, incomplete = 0, []
    for i, (one, two) in folders.items():
        if not one.exists() and not two.exists():
            incomplete.append(i)   # a brief with no outputs yet is named, not scored as nothing
            continue
        other = "off" if first[i] == "on" else "on"
        arms = []
        for folder, shown in ((one, [first[i], other]), (two, [other, first[i]])):
            v = verdict(folder)
            arms.append(None if v is None else dict(zip("ab", shown)).get(v[0], "tie"))
        if None in arms:
            incomplete.append(i)
        if None not in arms and arms[0] == arms[1] != "tie":
            wins[arms[0]] += 1
        else:
            ties += 1
    n = wins["on"] + wins["off"]
    low = min(wins.values())
    p = min(1.0, 2 * sum(comb(n, k) for k in range(low + 1)) / 2 ** n) if n else 1.0
    ahead = n >= 6 and p < 0.05 and wins["on"] > wins["off"]
    for i in incomplete:
        print(f"incomplete {i}", file=sys.stderr)
    print(f"on {wins['on']} off {wins['off']} tie {ties}")
    print(f"p {p:.4f}")
    print("Verdict: ahead" if ahead else "Verdict: not shown")
    return 0


def main(argv):
    if len(argv) == 6 and argv[0] == "init" and argv[2] == "--briefs" and argv[4] == "--seed":
        try:
            return init(argv[1], argv[3], int(argv[5]))
        except ValueError:
            pass
    elif len(argv) == 2 and argv[0] == "score":
        return score(argv[1])
    print("usage: skill_bakeoff.py init <dir> --briefs <file> --seed <n> | score <dir>", file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
