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
      and sets its status to planned, an enforced row included: its check missed this one. Every proposal is checked
      before anything is written. Prints each path written, once, in order.
  corrections.py replays --table <corrections.md> --repo <checkout>
      XE-080: a repeated rule (its source says `again <date>`) may be `enforced` only when its check
      cell names a replay of the miss: replay: `<test file>::<Class.test>` fails at `<commit>`.
      Every replay named is run twice, on this checkout, where it must pass, and on that commit with
      today's test file, where it must fail by assertion. Prints `open: <rule>` for each repeated rule
      not enforced, then `replayed <n>, open <n>`. Needs full git history.

Exit 0 on success, 2 on any refusal (the reason on stderr, nothing on stdout). Judgment (which
rule a correction names) stays with the agent, in the items file; this script only moves text.

ponytail: a markdown table is read by lines and written back by lines, so an untouched line stays
byte for byte; no table library, no YAML library.
"""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

INDEX_LINE = re.compile(r"^- \[(?P<title>[^\]]+)\]\((?P<file>[^)]+\.md)\)\s*(?P<summary>.*)$")
DATE = re.compile(r"\d{4}-\d{2}-\d{2}")
AT = re.compile(r"\d{4}-\d{2}-\d{2}")   # used with fullmatch: exactly ten characters
TRAILING_AT = re.compile(r"^(?P<quote>.*) \((?P<at>\d{4}-\d{2}-\d{2})\)$", re.S)
SPLIT = re.compile(r"(?<!\\)\|")
FIELD_SPLIT = re.compile(r" (?<!\\)\| ")   # a proposal line's separator: one space, a pipe, one space
COLUMNS = 5


class Refused(Exception):
    pass


def key(s):
    """Rule equality: trim, a cell's backslash-pipe as a pipe, the em dash as its name, lower."""
    return s.replace("\\|", "|").strip().replace("\u2014", "U+2014").lower()


def clean(s):
    """Control characters become one space; the em dash becomes its code point's name (XE-051)."""
    s = re.sub(r"[\x00-\x1f\x7f]", " ", s)   # one space per character, never per run (goal -4)
    return s.replace("—", "U+2014")


def esc(s):
    """Lossless: each backslash becomes two, each pipe becomes backslash-pipe (goal -5)."""
    return s.replace("\\", "\\\\").replace("|", "\\|")


def unesc(s):
    """Reverse esc: backslash-pipe to pipe, two backslashes to one, left to right."""
    out, i = [], 0
    while i < len(s):
        if s[i] == "\\" and i + 1 < len(s) and s[i + 1] in "\\|":
            out.append(s[i + 1]); i += 2
        else:
            out.append(s[i]); i += 1
    return "".join(out)


def cell_esc(s):
    """A table cell: a pipe becomes backslash-pipe; a backslash stays (the cell holds the text as markdown shows it)."""
    return s.replace("|", "\\|")


def read(path):
    """Bytes decoded as UTF-8, no newline translation (XE-060 goal -2: a CRLF line stays CRLF)."""
    try:
        return Path(path).read_bytes().decode("utf-8")
    except (OSError, UnicodeDecodeError):
        raise Refused(f"cannot read {path}")


def lines_of(text):
    """Split on LF only, keeping each line's terminator (a CR before the LF stays with it)."""
    parts = text.split("\n")
    out = [l + "\n" for l in parts[:-1]]
    if parts[-1]:
        out.append(parts[-1])
    return out


def body(line):
    """The line without its terminator: exactly a trailing CRLF, else a trailing LF, else nothing."""
    if line.endswith("\r\n"):
        return line[:-2]
    if line.endswith("\n"):
        return line[:-1]
    return line


def write(path, text):
    Path(path).write_bytes(text.encode("utf-8"))


def split_row(line):
    cells = SPLIT.split(line)
    return [c.strip() for c in cells[1:-1]]


def table_rows(text):
    """(line index, cells) for each data row; the header and separator are skipped."""
    rows, header_seen = [], False
    for i, raw in enumerate(lines_of(text)):
        line = body(raw)
        if not line.startswith("|"):
            continue
        if not header_seen:
            header_seen = True
            continue
        cells = split_row(line)
        if cells and all(set(c) == {"-"} for c in cells):
            continue
        if len(cells) != COLUMNS:
            raise Refused(f"bad row {i + 1}")
        rows.append((i, cells))
    return rows


def index_rules(text):
    out = []
    for raw in lines_of(text):
        m = INDEX_LINE.match(body(raw).strip())
        if m:
            out.append((m.group("title"), m.group("file"), m.group("summary")))
    return out


def frontmatter(text):
    """The lines between the first `---` line, wherever it sits, and the next; none without that
    pair (goal -7, review 20261207-225233 F4)."""
    ls = [body(l) for l in lines_of(text)]
    marks = [i for i, l in enumerate(ls) if l.strip() == "---"]
    if len(marks) < 2:
        return {}
    fm = {}
    for line in ls[marks[0] + 1:marks[1]]:
        if ":" in line:
            k, v = line.split(":", 1)
            v = v.strip()
            if len(v) >= 2 and v[0] == v[-1] and v[0] in "\"'":
                v = v[1:-1]
            fm[k.strip()] = v
    return fm


def source_of(feedback_text):
    for raw in lines_of(feedback_text):
        line = body(raw)
        if DATE.search(line) and '"' in line:
            return line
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
                and isinstance(at, str) and AT.fullmatch(at)):
            raise Refused(f"bad item {i}")
        out.append((rule.strip(), quote, at, i))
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
            fb = read(Path(index_dir, file))
        except Refused:
            fb = ""
        lines.append("add | " + " | ".join(esc(x.replace("\u2014", "U+2014")) for x in (title.strip(), source_of(fb), f"_shared-memory/{file}")))
    if items_path is None:
        return lines
    known = set(row_keys) | {key(t) for t, _, _ in rules}
    for _, file, _ in rules:
        try:
            name = frontmatter(read(Path(index_dir, file))).get("name", "")
        except Refused:
            name = ""
        if name:
            known.add(key(name))
    promotes, builds = [], []
    for rule, quote, at, i in load_items(items_path):
        k = key(rule)
        if k in row_keys:
            cells = row_keys[k]
            builds.append("build | " + " | ".join((esc(clean(rule)), cells[4], cells[2], esc(clean(f"{quote} ({at})")))))
        elif k not in known:
            slug = slug_of(rule)
            if not slug:
                raise Refused(f"bad item {i}")
            promotes.append("promote | " + " | ".join(esc(clean(x)) for x in (rule, slug, f"{quote} ({at})")))
    return lines + promotes + builds


def parse_proposals(text):
    out = []
    for n, raw in enumerate(lines_of(text), 1):
        line = body(raw)
        if not line.strip():
            continue
        # Nothing of a field is dropped: a content CR at its end is a control character like any other
        # and becomes one space when the field is cleaned (goal -6, review 20261207-215259 F1).
        fields = [unesc(f) for f in FIELD_SPLIT.split(line)]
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
    """The file's own terminator when its last line has one; LF before and after when it has none."""
    if text and not text.endswith("\n"):
        return text + "\n" + line + "\n"
    nl = "\r\n" if text.endswith("\r\n") else "\n"
    return text + line + nl


def apply(table_path, shared, proposals_path):
    proposals = parse_proposals(read(proposals_path))
    table = read(table_path)
    rows = table_rows(table)
    index_path = os.path.join(shared, "INDEX.md")
    index = read(index_path) if any(p[0] == "promote" for p in proposals) else None
    # Check everything first (criterion 3): nothing is written on a refusal.
    slugs = set()
    for p in proposals:
        if p[0] == "promote":
            slug = p[2]
            fb = os.path.join(shared, f"feedback_{slug}.md")
            if os.path.exists(fb) or slug in slugs:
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
    lines = lines_of(table)
    for p in proposals:
        if p[0] != "build":
            continue
        _, rule, _, quote, at = p
        i, cells = next((i, c) for i, c in rows if key(c[0]) == key(rule))
        cells[1] = f"{cells[1]}; again {at}: \"{cell_esc(clean(quote))}\""
        cells[4] = "planned"
        term = lines[i][len(body(lines[i])):]
        lines[i] = "| " + " | ".join(cells) + " |" + term
    table = "".join(lines)
    for p in proposals:
        if p[0] == "build":
            note(table_path, table)
        elif p[0] == "add":
            _, rule, source, home = p
            table = appended(table, f"| {cell_esc(clean(rule))} | {cell_esc(clean(source))} | {cell_esc(clean(home))} |  | prose-only |")
            note(table_path, table)
        else:
            _, rule, slug, quote, at = p
            rule, quote = clean(rule), clean(quote)
            note(os.path.join(shared, f"feedback_{slug}.md"), feedback_text(slug, quote, at))
            index = appended(index, f"- [{rule}](feedback_{slug}.md) {quote}")
            note(index_path, index)
            table = appended(table, f"| {cell_esc(rule)} | \"{cell_esc(quote)}\" ({at}) | _shared-memory/feedback_{slug}.md |  | prose-only |")
            note(table_path, table)
    for path in written:
        write(path, writes[path])
    return written


AGAIN = re.compile(r"\bagain \d{4}-\d{2}-\d{2}")
REPLAY = re.compile(r"replay: `(?P<file>[^`:]+\.py)::(?P<test>[\w.]+)` fails at `(?P<sha>[0-9a-f]{7,40})`")


TIMEOUT = 300


def git(repo, *args):
    return subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True)


def run_one(root, file, test):
    """'pass', 'fail' (by assertion) or 'other': a crash, a skip or a test that isn't there proves nothing."""
    try:
        r = subprocess.run([sys.executable, str(Path(root, file)), test], cwd=root, capture_output=True, text=True, timeout=TIMEOUT)
    except subprocess.TimeoutExpired:
        return "other"
    last = (r.stderr.strip().splitlines() or [""])[-1]
    if "\nRan 1 test in " not in "\n" + r.stderr:
        return "other"
    if r.returncode == 0 and last == "OK":
        return "pass"
    return "fail" if r.returncode == 1 and re.fullmatch(r"FAILED \(failures=\d+\)", last) else "other"


def linked(root, file):
    """True when the path leaves root or passes through a link, so writing it could change some other file."""
    return Path(file).is_absolute() or Path(root, file).resolve() != Path(root).resolve() / file


def replay_problem(repo, m):
    repo = Path(repo).resolve()  # a replay runs with its own cwd
    file, test, sha = m.group("file", "test", "sha")
    if linked(repo, file):
        return f"{file} is a link or outside the repository"
    if git(repo, "merge-base", "--is-ancestor", sha, "HEAD").returncode:
        return f"{sha} is not in this branch's history"
    if not Path(repo, file).is_file() or run_one(repo, file, test) != "pass":
        return f"{file}::{test} does not pass now"
    tmp = tempfile.mkdtemp(prefix="replay-")
    try:
        old = Path(tmp, "old")
        r = git(repo, "worktree", "add", "--detach", str(old), sha)
        if r.returncode:
            return f"cannot check out {sha}: {r.stderr.strip()[-200:]}"
        if linked(old, file):
            return f"{file} is a link or outside the repository at {sha}"
        if Path(old, file).exists() and not Path(old, file).is_file():
            return f"{file} is not a file at {sha}"
        Path(old, file).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(Path(repo, file), Path(old, file))
        got = run_one(old, file, test)
    finally:
        git(repo, "worktree", "remove", "--force", str(Path(tmp, "old")))
        shutil.rmtree(tmp, ignore_errors=True)
    return {"fail": None, "pass": f"{file}::{test} passes on the old version, so it doesn't replay the miss",
            "other": f"{file}::{test} crashes on the old version instead of failing"}[got]


def replays(table_path, repo):
    problems, lines, ran = [], [], 0
    for _, cells in table_rows(read(table_path)):
        rule, source, _, check, status = cells
        found = list(REPLAY.finditer(check))
        if check.count("replay:") != len(found):
            problems.append(f"{rule}: unreadable replay")
        for m in found:
            ran += 1
            try:
                why = replay_problem(repo, m)
            except (OSError, ValueError) as e:  # an unreadable replay is a refusal, never a traceback
                why = f"{m.group('file')} can't be replayed: {e}"
            if why:
                problems.append(f"{rule}: {why}")
        if AGAIN.search(source):
            if status != "enforced":
                lines.append(f"open: {rule}")
            elif not found:
                problems.append(f"{rule}: repeated and enforced, but names no replay")
    if problems:
        raise Refused("\n".join(problems))
    return lines + [f"replayed {ran}, open {len(lines)}"]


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
        if argv[:1] == ["replays"]:
            for line in replays(opt("--table"), opt("--repo")):
                print(line)
            return 0
        raise Refused("usage: corrections.py propose|apply|replays ...")
    except Refused as e:
        print(e, file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
