#!/usr/bin/env python3
"""XE-072: a rewrite is checked against the version before it, and nothing approved goes missing.

    rewrite_guard.py save <file>
        copy the file, byte for byte, to versions/<stem> (before rewrite <YYYY-MM-DD HHMM>)<ext> beside it
        and print the copy's path. Exit 2 if the file is missing or the copy's name is taken.

    rewrite_guard.py check <before> <after> [--map <content-map>] [--trim-approved "<Dorian's words>"]
        exit 1, naming each problem, when an item of the content map (a list item or a heading below level
        one, which is the map's title) is missing from the rewrite, or the
        rewrite has under 90% of the words of the version before it and no --trim-approved was given.
        Headings the rewrite no longer has are listed as moved or renamed, never as a failure.

Dorian, 2026-12-14, after a rewrite cut the six ideas and Yu's material to a skeleton: "And where the fuck
is all of the earlier content we had about the six stages and all of Yu's material?"

ponytail: an item is present when its key words are, so a rewrite that keeps the words and changes the
meaning passes; the cross-check on meaning is still Dorian's read.
"""
import argparse
import re
import shutil
import sys
from datetime import datetime
from pathlib import Path

MIN_SHARE = 0.90
STOP = {"about", "after", "also", "been", "before", "being", "between", "both", "each", "every", "from",
        "have", "into", "more", "most", "only", "other", "over", "same", "some", "such", "than", "that",
        "their", "them", "then", "there", "these", "they", "this", "those", "through", "under", "very",
        "what", "when", "where", "which", "while", "with", "without", "would", "your"}
WORD = re.compile(r"[A-Za-z][A-Za-z'’]*")
ITEM = re.compile(r"^\s*(?:#{2,6}\s+|[-*+]\s+|\d+[.)]\s+)(.+?)\s*#*\s*$")  # a level-one heading is the map's title
HEADING = re.compile(r"^\s*#{1,6}\s+(.+?)\s*#*\s*$")


def words(text):
    """Lowercased words; a quote at either end of a word is punctuation, an apostrophe inside it is kept."""
    return [w for w in (w.lower().replace("’", "'").strip("'") for w in WORD.findall(text)) if w]


def key_words(item):
    return [w for w in words(item) if len(re.sub(r"'s$", "", w)) >= 4 and w not in STOP]


def map_items(text):
    """Each list item, with its indented continuation lines, and each heading below level one."""
    items, open_list_item = [], False
    for line in text.splitlines():
        m = ITEM.match(line)
        if m:
            items.append(m.group(1))
            open_list_item = not line.lstrip().startswith("#")
        elif open_list_item and line[:1].isspace() and line.strip():
            items[-1] += " " + line.strip()
        else:
            open_list_item = False
    return [i for i in items if key_words(i)]


def save(file):
    src = Path(file)
    if not src.is_file():
        print(f"refused: no file at {src}", file=sys.stderr)
        return 2
    dest = src.parent / "versions" / f"{src.stem} (before rewrite {datetime.now():%Y-%m-%d %H%M}){src.suffix}"
    if dest.exists():
        print(f"refused: {dest} is taken", file=sys.stderr)
        return 2
    dest.parent.mkdir(exist_ok=True)
    shutil.copyfile(src, dest)
    print(dest)
    return 0


def check(before, after, map_path=None, trim=None):
    old, new = Path(before).read_text(encoding="utf-8"), Path(after).read_text(encoding="utf-8")
    present = set(words(new))
    problems, found, lost = [], [], []
    if map_path:
        for item in map_items(Path(map_path).read_text(encoding="utf-8")):
            missing = [w for w in key_words(item) if w not in present]
            (lost if missing else found).append(item)
            if missing:
                problems.append(f"missing from the rewrite: {item} (no {', '.join(missing)})")
    n_old, n_new = len(words(old)), len(words(new))
    if n_old and n_new < MIN_SHARE * n_old and not trim:
        problems.append(f"the rewrite is {100 - round(100 * n_new / n_old)}% shorter ({n_new} words, was {n_old}) "
                        "and Dorian didn't approve a shorter version (--trim-approved)")
    print(f"words: {n_old} before, {n_new} after" + (f"; shorter version approved: \"{trim}\"" if trim else ""))
    if map_path:
        print(f"content map: {len(found)} found, {len(lost)} missing")
    new_heads = {m.group(1).lower() for m in map(HEADING.match, new.splitlines()) if m}
    gone = [m.group(1) for m in map(HEADING.match, old.splitlines()) if m and m.group(1).lower() not in new_heads]
    for h in gone:
        print(f"heading moved or renamed (not a failure): {h}")
    for p in problems:
        print(f"FAIL: {p}")
    return 1 if problems else 0


def main(argv):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("save")
    s.add_argument("file")
    c = sub.add_parser("check")
    c.add_argument("before")
    c.add_argument("after")
    c.add_argument("--map")
    c.add_argument("--trim-approved")
    a = ap.parse_args(argv)
    return save(a.file) if a.cmd == "save" else check(a.before, a.after, a.map, a.trim_approved)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
