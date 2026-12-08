#!/usr/bin/env python3
"""XE-060: /correct's proposing and applying, as code a goal test can run.

  corrections.py propose --index <INDEX.md> --table <corrections.md> [--items <file>]
      prints, one per line and nothing else: `add | <rule> | <source> | <prose home>` for an index
      rule with no row; `promote | <rule> | <slug> | <quote> (<at>)` for an item whose rule is in
      neither the table nor the index; `build | <rule> | <status> | <prose home> | <quote> (<at>)`
      for an item whose rule has a row. Order: adds, promotes, builds. A `|` in a field is `\\|`.
  corrections.py apply --table <corrections.md> --shared <dir> --proposals <file>
      applies those lines: `add` appends a prose-only row; `promote` writes feedback_<slug>.md,
      appends the INDEX line and a prose-only row; `build` appends the sighting to the row's source
      and sets its status to planned (an enforced row stays enforced). Every proposal is checked
      before anything is written. Prints each path written, once, in order.

Exit 0 on success, 2 on any refusal (the reason on stderr, nothing on stdout). Judgment (which
rule a correction names) stays with the agent, in the items file; this script only moves text.

ponytail: a markdown table is read by lines and written back by lines, so an untouched line stays
byte for byte; no table library, no YAML library.
"""
import json
import re
import sys
from pathlib import Path

INDEX_LINE = re.compile(r"^- \[(?P<title>[^\]]+)\]\((?P<file>[^)]+\.md)\)\s*(?P<summary>.*)$")
DATE = re.compile(r"\d{4}-\d{2}-\d{2}")
AT = re.compile(r"^\d{4}-\d{2}-\d{2}$")
TRAILING_AT = re.compile(r"^(?P<quote>.*) \((?P<at>\d{4}-\d{2}-\d{2})\)$", re.S)
SPLIT = re.compile(r"(?<!\\)\|")
COLUMNS = 5


class Refused(Exception):
    pass


def key(s):
    return s.strip().lower()


def clean(s):
    """Control characters become one space; the em dash becomes its code point's name (XE-051)."""
    s = re.sub(r"[\x00-\x1f\x7f]+", " ", s)
    return s.replace("—", "U+2014")


def esc(s):
    return s.replace("|", "\\|")


def unesc(s):
    return s.replace("\\|", "|")


def read(path):
    try:
        return Path(path).read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        raise Refused(f"cannot read {path}")


def split_row(line):
    cells = SPLIT.split(line)
    return [c.strip() for c in cells[1:-1]]


def table_rows(text):
    """(line index, cells) for each data row; the header and separator are skipped."""
    rows, header_seen = [], False
    for i, line in enumerate(text.splitlines()):
        if not line.startswith("|"):
            continue
        if not header_seen:
            header_seen = True
            continue
        cells = split_row(line)
        if cells and all(set(c) <= {"-", ":"} and c for c in cells):
            continue
        if len(cells) != COLUMNS:
            raise Refused(f"bad row {i + 1}")
        rows.append((i, cells))
    return rows


def index_rules(text):
    out = []
    for line in text.splitlines():
        m = INDEX_LINE.match(line.strip())
        if m:
            out.append((m.group("title"), m.group("file"), m.group("summary")))
    return out


def frontmatter(text):
    if not text.startswith("---"):
        return {}
    parts = text.split("\n---", 1)
    fm = {}
    for line in parts[0].splitlines()[1:]:
        if ":" in line:
            k, v = line.split(":", 1)
            fm[k.strip()] = v.strip()
    return fm


def source_of(feedback_text):
    for line in feedback_text.splitlines():
        if DATE.search(line) and '"' in line:
            return line.strip()
    return frontmatter(feedback_text).get("description", "")


def load_items(path):
    try:
        items = json.loads(read(path))
    except ValueError:
        raise Refused(f"cannot read {path}")
    if not isinstance(items, list):
        raise Refused(f"cannot read {path}")
    out = []
    for i, it in enumerate(items):
        if not isinstance(it, dict):
            raise Refused(f"bad item {i}")
        rule, quote, at = it.get("rule"), it.get("quote"), it.get("at")
        if not (isinstance(rule, str) and rule.strip() and isinstance(quote, str) and quote.strip()
                and isinstance(at, str) and AT.match(at)):
            raise Refused(f"bad item {i}")
        out.append((clean(rule).strip(), clean(quote).strip(), at, i))
    return out


def slug_of(rule):
    s = re.sub(r"[^a-z0-9]+", "_", rule.lower()).strip("_")
    return s


def propose(index_path, table_path, items_path):
    index_dir = Path(index_path).parent
    rules = index_rules(read(index_path))
    rows = table_rows(read(table_path))
    row_keys = {}
    for _, cells in rows:
        row_keys.setdefault(key(cells[0]), cells)
    lines = []
    for title, file, _ in rules:
        if key(title) in row_keys:
            continue
        try:
            fb = Path(index_dir, file).read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            fb = ""
        lines.append("add | " + " | ".join(esc(x) for x in (title, source_of(fb), f"_shared-memory/{file}")))
    if items_path is None:
        return lines
    known = set(row_keys) | {key(t) for t, _, _ in rules}
    for _, file, _ in rules:
        try:
            name = frontmatter(Path(index_dir, file).read_text(encoding="utf-8")).get("name", "")
        except (OSError, UnicodeDecodeError):
            name = ""
        if name:
            known.add(key(name))
    promotes, builds, seen = [], [], set()
    for rule, quote, at, i in load_items(items_path):
        k = key(rule)
        if k in row_keys:
            cells = row_keys[k]
            builds.append("build | " + " | ".join(esc(x) for x in (rule, cells[4], cells[2], f"{quote} ({at})")))
        elif k not in known and k not in seen:
            slug = slug_of(rule)
            if not slug:
                raise Refused(f"bad item {i}")
            seen.add(k)
            promotes.append("promote | " + " | ".join(esc(x) for x in (rule, slug, f"{quote} ({at})")))
    return lines + promotes + builds


def parse_proposals(text):
    out = []
    for n, line in enumerate(text.splitlines(), 1):
        if not line.strip():
            continue
        fields = [unesc(f.strip()) for f in SPLIT.split(line)]
        kind = fields[0]
        if kind == "add" and len(fields) == 4 and fields[1]:
            out.append(("add", fields[1], fields[2], fields[3]))
            continue
        if kind in ("promote", "build") and len(fields) == (4 if kind == "promote" else 5) and fields[1]:
            m = TRAILING_AT.match(fields[-1])
            if m and (kind == "build" or fields[2]):
                out.append((kind, fields[1], fields[2], m.group("quote"), m.group("at")))
                continue
        raise Refused(f"bad proposal {n}")
    return out


def feedback_text(slug, quote, at):
    return (f"---\nname: {slug}\ndescription: {quote}\ntype: feedback\nscope: team-shared\n"
            f"established: {at}\n---\n\n## The rule\n\nDorian, {at}: \"{quote}\"\n\n## Why\n\n"
            "Dorian corrected this once; a second time makes it a build (XE-051).\n\n## Enforcement\n\nNone.\n")


def appended(text, line):
    if text and not text.endswith("\n"):
        text += "\n"
    return text + line + "\n"


def apply(table_path, shared, proposals_path):
    proposals = parse_proposals(read(proposals_path))
    table = read(table_path)
    rows = table_rows(table)
    index_path = Path(shared, "INDEX.md")
    index = read(index_path) if any(p[0] == "promote" for p in proposals) else None
    # Check everything first (criterion 3): nothing is written on a refusal.
    slugs = set()
    for p in proposals:
        if p[0] == "promote":
            slug = p[2]
            fb = Path(shared, f"feedback_{slug}.md")
            if fb.exists() or slug in slugs:
                raise Refused(f"exists {fb}")
            slugs.add(slug)
        elif p[0] == "build" and not any(key(cells[0]) == key(p[1]) for _, cells in rows):
            raise Refused(f"no row {p[1]}")
    written, writes = [], {}

    def note(path, text):
        writes[str(path)] = text
        if str(path) not in written:
            written.append(str(path))

    # Builds edit existing lines (the table as on disk); adds and promotes append after them.
    lines = table.splitlines(keepends=True)
    for p in proposals:
        if p[0] != "build":
            continue
        _, rule, _, quote, at = p
        i, cells = next((i, c) for i, c in rows if key(c[0]) == key(rule))
        cells[1] = f"{cells[1]}; again {at}: \"{esc(clean(quote))}\""
        if cells[4] != "enforced":
            cells[4] = "planned"
        lines[i] = "| " + " | ".join(cells) + " |" + ("\n" if lines[i].endswith("\n") else "")
    table = "".join(lines)
    for p in proposals:
        if p[0] == "build":
            note(table_path, table)
        elif p[0] == "add":
            _, rule, source, home = p
            table = appended(table, f"| {esc(clean(rule))} | {esc(clean(source))} | {esc(clean(home))} |  | prose-only |")
            note(table_path, table)
        else:
            _, rule, slug, quote, at = p
            rule, quote = clean(rule), clean(quote)
            note(Path(shared, f"feedback_{slug}.md"), feedback_text(slug, quote, at))
            index = appended(index, f"- [{rule}](feedback_{slug}.md) {quote}")
            note(index_path, index)
            table = appended(table, f"| {esc(rule)} | \"{esc(quote)}\" ({at}) | _shared-memory/feedback_{slug}.md |  | prose-only |")
            note(table_path, table)
    for path in written:
        Path(path).write_text(writes[path], encoding="utf-8")
    return written


def main(argv):
    def opt(name, required=True):
        if name in argv:
            return argv[argv.index(name) + 1]
        if required:
            raise Refused(f"usage: {__doc__.strip().splitlines()[2].strip()}")
        return None
    try:
        if argv[:1] == ["propose"]:
            for line in propose(opt("--index"), opt("--table"), opt("--items", required=False)):
                print(line)
            return 0
        if argv[:1] == ["apply"]:
            for path in apply(opt("--table"), opt("--shared"), opt("--proposals")):
                print(path)
            return 0
        raise Refused("usage: corrections.py propose|apply ...")
    except Refused as e:
        print(e, file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
