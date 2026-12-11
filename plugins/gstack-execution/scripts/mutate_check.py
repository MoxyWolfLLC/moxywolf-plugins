#!/usr/bin/env python3
"""Planted-bug check (100x-ideas item 1): does a check notice when the code under it is broken?

  mutate_check.py run --file <path> --lines <from>-<to> [--timeout <seconds>] -- <check argv>

Plants one small edit at a time in a temporary copy of the repository, runs the check on each copy, and
says which edits the check did not notice. The working tree is never written.

The idea is from github.com/DeadInternetStudios/100x-engineer-skill (MIT); no code is used.

ponytail: ast plus tokenize, one process per edit, no parallelism. Fine for a file's worth of lines; an
f-string is skipped whole, so an edit inside one is never planted.
"""
import ast
import bisect
import io
import os
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import time
import tokenize

KINDS = ["compare", "and-or", "or-and", "int-plus", "int-minus", "drop-operand", "raise-return"]
COMPARE = {ast.Lt: ">=", ast.Gt: "<=", ast.LtE: ">", ast.GtE: "<", ast.Eq: "!=", ast.NotEq: "=="}
SYMBOL = {ast.Lt: "<", ast.Gt: ">", ast.LtE: "<=", ast.GtE: ">=", ast.Eq: "==", ast.NotEq: "!="}
USAGE = "usage: mutate_check.py run --file <path> --lines <from>-<to> [--timeout <seconds>] -- <check argv>"


class Fail(Exception):
    pass


class Interrupted(Exception):
    pass


def fail(message):
    raise Fail(message)


def parse(argv):
    if len(argv) < 1 or argv[0] != "run" or "--" not in argv:
        fail(USAGE)
    head, check = argv[1:argv.index("--")], argv[argv.index("--") + 1:]
    opts = {}
    if not check or len(head) % 2:
        fail(USAGE)
    for name, value in zip(head[::2], head[1::2]):
        if name not in ("--file", "--lines", "--timeout") or name in opts:
            fail(USAGE)
        opts[name] = value
    if "--file" not in opts or "--lines" not in opts:
        fail(USAGE)
    m = re.fullmatch(r"(\d+)-(\d+)", opts["--lines"])
    if not m or int(m.group(1)) < 1 or int(m.group(1)) > int(m.group(2)):
        fail("bad --lines: " + opts["--lines"])
    limit = None
    if "--timeout" in opts:
        if not re.fullmatch(r"\d+", opts["--timeout"]) or not 1 <= int(opts["--timeout"]) <= 600:
            fail("bad --timeout: whole seconds from 1 to 600")
        limit = int(opts["--timeout"])
    return opts["--file"], int(m.group(1)), int(m.group(2)), limit, check


def git(*args):
    r = subprocess.run(["git", *args], capture_output=True)
    if r.returncode:
        fail("git " + " ".join(args) + " failed: " + r.stderr.decode(errors="replace").strip())
    return r.stdout


def listed_files(root):
    out = git("-C", root, "ls-files", "--cached", "--others", "--exclude-standard", "-z")
    names = sorted({n.decode() for n in out.split(b"\0") if n})
    return [n for n in names if os.path.islink(os.path.join(root, n)) or os.path.isfile(os.path.join(root, n))]


def copy_tree(root, names, dest, replaced=None):
    for n in names:
        src, dst = os.path.join(root, n), os.path.join(dest, n)
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        if os.path.islink(src):
            os.symlink(os.readlink(src), dst)
        else:
            shutil.copy2(src, dst)
    if replaced:
        name, text = replaced
        target = os.path.join(dest, name)
        if os.path.islink(target):
            os.unlink(target)   # write a plain file here, never through the link to the original
        with open(target, "w", encoding="utf-8", newline="") as f:
            f.write(text)


CURRENT = []   # the check process now running, so a signal can end its whole group


def run_check(argv, cwd, limit):
    """(exit code, seconds); exit code None when the limit was passed."""
    started = time.monotonic()
    proc = subprocess.Popen(argv, cwd=cwd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                            stdin=subprocess.DEVNULL, start_new_session=True)
    CURRENT.append(proc)
    try:
        try:
            code = proc.wait(timeout=limit)
        except subprocess.TimeoutExpired:
            code = None
    finally:
        try:
            os.killpg(proc.pid, signal.SIGKILL)
        except (ProcessLookupError, PermissionError):
            pass
        proc.wait()
        CURRENT.remove(proc)
    return code, time.monotonic() - started


class Source:
    """Offsets for a source text: ast columns are utf-8 bytes, tokenize columns are characters."""

    def __init__(self, text):
        self.text = text
        self.starts = [0] + [m.end() for m in re.finditer(r"\r\n|\r|\n", text)]
        self.lines = len(self.starts) - (1 if self.starts[-1] == len(text) else 0)
        self.masked = text   # the text with every comment blanked, so a scan for parentheses steps over comments
        try:
            for t in tokenize.generate_tokens(io.StringIO(text, newline="").readline):
                if t.type == tokenize.COMMENT:
                    a = self.starts[t.start[0] - 1] + t.start[1]
                    self.masked = self.masked[:a] + " " * len(t.string) + self.masked[a + len(t.string):]
        except (tokenize.TokenError, IndentationError):
            pass

    def line_of(self, offset):
        return bisect.bisect_right(self.starts, offset)

    def node(self, line, col):
        row = re.split(r"\r\n|\r|\n", self.text[self.starts[line - 1]:], maxsplit=1)[0]
        return self.starts[line - 1] + len(row.encode()[:col].decode(errors="ignore"))

    def span(self, n):
        return self.node(n.lineno, n.col_offset), self.node(n.end_lineno, n.end_col_offset)


SPACE = " \t\r\n\f\\"


def opens(text, start, floor):
    """Where an operand starts: its own opening parentheses, then no space before them, but not before floor."""
    while start > floor and text[start - 1] in SPACE + "(":
        start -= 1
    while text[start] in SPACE:
        start += 1
    return start


def closes(text, end, ceiling):
    """Where an operand ends: after its own closing parentheses, and before any comment or operator."""
    done, i = end, end
    while i < ceiling and text[i] in SPACE + ")":
        i += 1
        if text[i - 1] == ")":
            done = i
    return done


def line_text(text, line):
    parts = re.split(r"\r\n|\r|\n", text)
    return parts[line - 1].strip() if line - 1 < len(parts) else ""


def edits_of(src, low, high):
    """Every edit inside the line range: (line, column, kind order, start, end, new text, kind), sorted."""
    text = src.text
    try:
        tree = ast.parse(text)
    except SyntaxError as e:
        fail("unreadable file: " + str(e))
    tokens = [(src.starts[t.start[0] - 1] + t.start[1], src.starts[t.end[0] - 1] + t.end[1], t.string)
              for t in tokenize.generate_tokens(io.StringIO(text, newline="").readline)
              if t.type in (tokenize.OP, tokenize.NAME)]
    begins = [t[0] for t in tokens]

    def token(word, after, before):
        i = bisect.bisect_left(begins, after)
        while i < len(tokens) and tokens[i][1] <= before:
            if tokens[i][2] == word:
                return tokens[i][0], tokens[i][1]
            i += 1
        return None

    found = []

    def add(kind, start, end, new, first, last, line, col):
        if low <= first and last <= high:
            found.append((line, col, KINDS.index(kind), start, end, new, kind))

    def at(offset):
        line = src.line_of(offset)
        return line, offset - src.starts[line - 1]

    def visit(n):
        if isinstance(n, ast.JoinedStr) and sys.version_info < (3, 12):
            return   # before 3.12 the nodes inside an f-string carry no usable positions
        if isinstance(n, ast.Compare):
            edge = src.span(n.left)[1]
            for op, right in zip(n.ops, n.comparators):
                t = token(SYMBOL[type(op)], edge, src.span(right)[0]) if type(op) in COMPARE else None
                if t:
                    add("compare", t[0], t[1], COMPARE[type(op)], at(t[0])[0], at(t[1] - 1)[0], *at(t[0]))
                edge = src.span(right)[1]
        elif isinstance(n, ast.BoolOp):
            word = "and" if isinstance(n.op, ast.And) else "or"
            gaps = [token(word, src.span(a)[1], src.span(b)[0]) for a, b in zip(n.values, n.values[1:])]
            if all(gaps):
                for g in gaps:
                    add("and-or" if word == "and" else "or-and", g[0], g[1], "or" if word == "and" else "and",
                        at(g[0])[0], at(g[1] - 1)[0], *at(g[0]))
                text = src.masked
                lo = [src.span(n)[0]] + [opens(text, src.span(v)[0], g[1]) for v, g in zip(n.values[1:], gaps)]
                hi = [closes(text, src.span(v)[1], g[0]) for v, g in zip(n.values, gaps)] + [src.span(n)[1]]
                for i, v in enumerate(n.values):
                    if i < len(gaps):   # the operand, its operator and the space up to the next operand
                        s, e = lo[i], lo[i + 1]
                        first, last = at(s)[0], at(gaps[i][1] - 1)[0]
                    else:               # the operator and the last operand
                        s, e = hi[i - 1], hi[i]
                        first, last = at(gaps[i - 1][0])[0], at(e - 1)[0]
                    add("drop-operand", s, e, "", first, last, v.lineno, v.col_offset)
        elif isinstance(n, ast.Constant) and type(n.value) is int:
            s, e = src.span(n)
            for kind, delta in (("int-plus", 1), ("int-minus", -1)):
                add(kind, s, e, str(n.value + delta), at(s)[0], at(e - 1)[0], *at(s))
        elif isinstance(n, ast.Raise):
            s, e = src.span(n)
            add("raise-return", s, e, "return", at(s)[0], at(e - 1)[0], *at(s))
        for c in ast.iter_child_nodes(n):
            visit(c)

    visit(tree)
    return sorted(found)


def main(argv):
    name, low, high, limit, check = parse(argv)
    if not name.endswith(".py"):
        fail("not a python file: " + name)
    root = git("rev-parse", "--show-toplevel").decode().strip()
    parts = name.replace(os.altsep, os.sep).split(os.sep) if os.altsep else name.split(os.sep)
    if os.path.isabs(name) or ".." in parts or any(
            os.path.islink(os.path.join(root, *parts[:i])) for i in range(1, len(parts))):
        fail("bad --file: a path inside the repository, not " + name)
    rel = os.path.relpath(os.getcwd(), root)
    try:
        with open(os.path.join(root, name), encoding="utf-8", newline="") as f:
            text = f.read()
    except (OSError, UnicodeDecodeError) as e:
        fail("unreadable file: " + str(e))
    src = Source(text)
    if high > src.lines:
        fail("range outside the file: %d-%d" % (low, high))
    edits = edits_of(src, low, high)
    if not edits:
        fail("no edit generated")
    names = listed_files(root)
    if rel == ".." or rel.startswith(".." + os.sep) or (
            rel != "." and not any(n.startswith(rel.replace(os.sep, "/") + "/") for n in names)):
        print("mutate_check: the current directory holds no file git lists, so the check has nowhere to run: "
              + rel, file=sys.stderr)
        return 1
    temps = []

    def fresh(replaced=None):
        d = tempfile.mkdtemp(prefix="mutate-")
        temps.append(d)
        copy_tree(root, names, d, replaced)
        return os.path.normpath(os.path.join(d, rel))

    def stop(signum, frame):
        raise Interrupted()

    old = [signal.signal(s, stop) for s in (signal.SIGINT, signal.SIGTERM)]
    try:
        code, seconds = run_check(check, fresh(), limit)
        if code != 0:
            fail("baseline failed")
        cap = limit if limit else seconds * 3 + 5
        killed = survived = invalid = 0
        lost = []
        for line, col, order, s, e, new, kind in edits:
            edited = text[:s] + new + text[e:]
            try:
                compile(edited, name, "exec")
            except (SyntaxError, ValueError):
                invalid += 1
                continue
            code, _ = run_check(check, fresh((name, edited)), cap)
            if code == 0:
                survived += 1
                lost.append("SURVIVED %s:%d %s %s -> %s" % (name, line, kind, line_text(text, line),
                                                          line_text(edited, line)))
            else:
                killed += 1
        print("killed %d survived %d invalid %d" % (killed, survived, invalid))
        if killed == 0 and survived == 0:
            return 2
        for l in lost:
            print(l)
        return 1 if survived else 0
    except Interrupted:
        for p in list(CURRENT):
            try:
                os.killpg(p.pid, signal.SIGKILL)
            except (ProcessLookupError, PermissionError):
                pass
        print("interrupted", file=sys.stderr)
        return 2
    finally:
        for s, h in zip((signal.SIGINT, signal.SIGTERM), old):
            signal.signal(s, h)
        for d in temps:
            shutil.rmtree(d, ignore_errors=True)


if __name__ == "__main__":
    try:
        sys.exit(main(sys.argv[1:]))
    except Fail as e:
        print(str(e), file=sys.stderr)
        sys.exit(2)
