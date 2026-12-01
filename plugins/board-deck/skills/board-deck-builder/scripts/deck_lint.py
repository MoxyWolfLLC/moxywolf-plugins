"""Deck lint and cross-file check for board-deck-builder (FF-001.6).

  python3 deck_lint.py <slides.json> <data.json> [--source <liveplan.json>]

slides.json is the slide text the deck will show, a list of {"title", "body"}. data.json is the deck's
data JSON (references/data-schema.md), with an optional "raise" block: {"amount", "useOfFunds":
[{"label", "amount"}]}. --source is a LivePlan export as JSON. Exit 0 clean, 1 with findings.

Rules (method borrowed from Jakeschincariol/seed-skill's seed-deck and seed-plan, MIT; no code copied):
  [words]       at most 35 words in a slide's body (the title doesn't count)
  [trace]       every number on a slide is a value in data.json (rounded is fine: $8.5B for 8,520,000,000);
                years and counts of 10 or less aren't checked
  [funds]       the use-of-funds lines sum to the raise
  [cross-file]  a key path holding a number in both data.json and the source holds the same number

ponytail: a regex for numbers and a flat walk of the JSON. Good for a ten-slide deck.
"""
import argparse
import json
import re
import sys
from decimal import Decimal, ROUND_HALF_UP

MAX_WORDS = 35
NUM = re.compile(r"(?<![\w.])\$?(\d{1,3}(?:,\d{3})+|\d+)(?:\.(\d+))?([KMB](?![a-z]))?(%|x\b)?")
SCALE = {"K": 1e3, "M": 1e6, "B": 1e9, None: 1}


def leaves(obj, path=""):
    """{dotted path: number} for every numeric leaf."""
    out = {}
    if isinstance(obj, dict):
        for k, v in obj.items():
            out.update(leaves(v, f"{path}.{k}" if path else str(k)))
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            out.update(leaves(v, f"{path}[{i}]"))
    elif isinstance(obj, (int, float)) and not isinstance(obj, bool):
        out[path] = obj
    return out


def rounded(x, places):
    return Decimal(str(x)).quantize(Decimal(1).scaleb(-places), rounding=ROUND_HALF_UP)


def traces(token, values):
    whole, frac, suffix, unit = token.groups()
    places = len(frac or "")
    shown = Decimal(whole.replace(",", "") + ("." + frac if frac else ""))
    if not token.group(0).startswith("$") and not suffix and not unit and not frac:
        n = int(shown)
        if n <= 10 or 1900 <= n <= 2100:
            return True
    scale = SCALE[suffix]
    for x in values:
        for cand in ((x, x * 100) if unit == "%" else (x,)):
            if rounded(cand / scale, places) == shown:
                return True
    return False


def lint(slides, data, source=None):
    findings, values = [], list(leaves(data).values())
    for i, s in enumerate(slides, 1):
        body, title = s.get("body", ""), s.get("title", f"slide {i}")
        words = len(body.split())
        if words > MAX_WORDS:
            findings.append(("words", f"slide {i} ({title}): {words} words in the body, over {MAX_WORDS}"))
        for t in NUM.finditer(body):
            if not traces(t, values):
                findings.append(("trace", f"slide {i} ({title}): {t.group(0)} isn't in the data JSON"))
    r = data.get("raise")
    if r:
        total = sum(line.get("amount", 0) for line in r.get("useOfFunds", []))
        if total != r.get("amount"):
            findings.append(("funds", f"use of funds sums to {total:,}, the raise is {r.get('amount'):,}"))
    if source is not None:
        ours, theirs = leaves(data), leaves(source)
        for k in sorted(ours.keys() & theirs.keys()):
            if ours[k] != theirs[k]:
                findings.append(("cross-file", f"{k}: {ours[k]:,} in the data JSON, {theirs[k]:,} in the source"))
    return findings


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("slides")
    ap.add_argument("data")
    ap.add_argument("--source")
    a = ap.parse_args(argv)
    load = lambda p: json.load(open(p, encoding="utf-8"))
    findings = lint(load(a.slides), load(a.data), load(a.source) if a.source else None)
    for rule, msg in findings:
        print(f"[{rule}] {msg}")
    print(f"deck lint: {len(findings)} finding(s)")
    return 1 if findings else 0


if __name__ == "__main__":
    sys.exit(main())
