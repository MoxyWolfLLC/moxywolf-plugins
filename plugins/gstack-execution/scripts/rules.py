#!/usr/bin/env python3
"""XE-082: the standing rules as an OKF 0.3 bundle: one Markdown file per rule, in ../rules.

  rules.py lookup <action> [--repo <plugins checkout> [--ref <commit>]]
      every rule for that action, with its exceptions, conflicts and check. With --repo, also each file of
      the plugins' instructions that uses one of the rule's `terms`, so a passage that contradicts the
      rule is on the list to read.
  rules.py check          exit 1 on a broken rule or relationship
  rules.py table          print docs/corrections.md, which is generated from the rule files
  rules.py propose --index <INDEX.md> --items <items.json>      /correct's proposals, from the rule files
  rules.py apply --shared <dir> --proposals <file> --items <items.json>
      check every changed rule, then write them, _shared-memory and the generated table; or write nothing
  rules.py inbox <file.jsonl>...   inbox lines (session, text) that no rule file names and nobody dismissed
  rules.py dismiss <key> "<why it is not a correction>"
  rules.py absorb <table> bring rows another branch added to the table into the rule files
  rules.py counts         rules per outcome and status, then each repeated rule still open, most repeated first
  rules.py hook           PreToolUse hook: refuse a call that a rule's `forbids` matches

Pinned to OKF 0.3 (open-knowledge-format/open-knowledge-format at dfef2d15). Its section 12.2 leaves typed
relationships to extension keys, and a consumer must accept broken links and unknown keys, so our keys are
`x-moxywolf-*` and `check` is what holds them. A rule enters by a person's correction, through
/correct, never derived from other rules, and `check` refuses one with no outcome: a check that runs, a merge, a proposal to retire it, the owner's
own words retiring it, a check still to build, or `judgment`, meaning code can't enforce it.

`forbids` is {"in": "command"|"file"|"message", "pattern": <regex>, "path": <regex, for file>, "miss": <a
call it must refuse>, "ok": <a near call it must allow>, "skip-fences" and "skip-quotes": true to leave out
fenced code, and inline code, quoted words, links and web addresses}. test_rules.py fires every miss and ok through
hooks.json.

ponytail: each frontmatter value is JSON on one line, which is valid YAML 1.2, so no YAML library; the hook
reads every rule file per call, about 90 small files. Cache them if the hook ever takes over 100 ms.
"""
import argparse
import collections
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path
from xml.etree import ElementTree

sys.path.insert(0, str(Path(__file__).resolve().parent))
import corrections as co  # noqa: E402  one reader and writer of the table's cells

BUNDLE = Path(__file__).resolve().parent.parent / "rules"
TABLE = BUNDLE.parent.parent.parent / "docs/corrections.md"
X = "x-moxywolf-"
ACTIONS = {"ask-owner", "build", "change-data", "commit", "debug", "deploy", "design", "merge", "open-review",
           "post", "report", "run-command", "run-goal", "run-review", "use-service", "write-code", "write-prose"}
OUTCOMES = {"check", "check-to-build", "merged", "retire-proposed", "retired", "judgment"}
RETIRED = re.compile(r'retired: ".+" \(\d{4}-\d{2}-\d{2}\)')  # XE-083: the owner's words, then the date
STATUSES = {"enforced", "planned", "prose-only"}
PLACES = (":(glob)plugins/*/commands/*.md", ":(glob)plugins/*/skills/**/*.md")
FENCE = re.compile(r"^(```|~~~).*?^\1", re.S | re.M)
# A line break that stays inside one block: no blank line, list item, heading, quote, fence or masked text comes next.
SOFT = r"\n(?![ \t]*(?:\n|\Z|(?:[-*+>]|1[.)])[ \t]|#{1,6}[ \t]|```|~~~|(?:---|===)[-=]*[ \t]*(?:\n|\Z)|\0))"
# XE-084: what a message check leaves out: code (matching backtick runs, inside one paragraph), a quoted line, quoted words on
# one line (an apostrophe sits inside a word), a link with its text, and a web address. As in GitHub's Markdown, punctuation that
# ends an address belongs to the sentence, so "Is it https://a.com/b?c=1?" asks; a last ? that the sentence runs on from
# (a lowercase word or more punctuation follows) is the address's own.
QUOTED = re.compile(rf"""(?<!`)(`+)(?!`)(?:.|{SOFT})*?(?<!`)\1(?!`)|""" r"""^[ \t]*>.*$|"[^"\n]*"|\u201c[^\u201d\n]*\u201d"""
                    r"""|\u2018(?:[^\u2019\n]|\u2019(?=\w))*\u2019|(?<!\w)'(?:[^'\n]|(?<=\w)'(?=\w))*'(?!\w)"""
                    rf"""|\[(?:\\.|[^\[\]\\\n]|{SOFT}|\[[^\[\]\n]*\])*\]\((?:\\.|[^()\\\n]|{SOFT}|\([^()\n]*\))*\)"""
                    r"""|(?:https?://|(?<![\w.-])[\w-]+(?:\.[\w-]+)+/)\S*(?:[^\s?.,!;:*_)\]"'\u201d\u2019]|\?(?=[.,;:]|(?:[ \t]+|[ \t]*\n[ \t]*)[a-z]))""", re.M)
# The pieces of Markdown that prose() reads.
WORDS = rf"(?:\\.|[^\[\]\\\n]|{SOFT})"
TITLE = rf"""(?:"(?:[^"\n]|{SOFT})*"|'(?:[^'\n]|{SOFT})*'|\((?:[^()\n]|{SOFT})*\))"""
ITEM = re.compile(r"( *(?:[-*+]|\d{1,9}[.)]))( +)")
OPENS = re.compile(r" *(`{3,}(?=[^`]*$)|~{3,})")
APART = re.compile(r" *(?:#{1,6}(?: |$)|(?:- *)+$|(?:\* *){3,}$|(?:_ *){3,}$|\0)")   # a heading, a rule or masked text: no paragraph goes on after it
REF = re.compile(rf"[ \t]*\[({WORDS}+)\]:[ \t]*(?:{SOFT}[ \t]*)?(?:<[^<>\n]*>|[^\s<]\S*)"   # [name]: address "title"
                 rf"(?:[ \t]*[ \t\n][ \t]*{TITLE})?[ \t]*(?=\n|\Z)")
LABEL = re.compile(rf"\[((?:{WORDS}|\[[^\[\]\n]*\])+)\](?:\[({WORDS}*)\])?(?!\()")   # [text][name], [name][] or [name]
# What prose() smooths at the end, so a phrase reads the same in bold or over a line break: a line break inside a paragraph
# becomes a space (unless a tag may follow it), and the marks around a bold or italic word go. A tag stays as written.
PLAIN = re.compile(r"(\((?:reserved|escalated):[^)]*\))|(?<=\S)[ \t]*\n[ \t]*(?=[^\s(])|(?<![^\W_])[*_]+(?=[^\W_])|(?<=[^\W_])[*_]+(?![^\W_])")
SHELLS = ("Bash", "mcp__remote-devices__device_bash", "mcp__remote-devices__Desktop_Commander__start_process")
MESSAGES = ("mcp__hearthbot__post_message", "mcp__hearthbot__edit_message", "mcp__hearthbot__post_widget",
            "SendUserMessage")
CARDS = ("mcp__hearthbot__request_decision", "mcp__hearthbot__ask_decision")
TICKETS = ("__createJiraIssue", "__editJiraIssue")   # XE-093: how the tool's name ends; the connector's name differs between sessions


def parse(text):
    lines = text.split("\n")
    if lines[0] != "---" or "---" not in lines[1:]:
        raise ValueError("no frontmatter")
    out, k = {}, None
    # XE-088: Claude's installer writes some lists one item to a line, under a bare `key:`
    for line in lines[1:lines.index("---", 1)]:
        if line.startswith("- ") and isinstance(out.get(k), list):
            out[k].append(json.loads(line[2:]))
            continue
        k, _, v = line.partition(": ")
        if line.endswith(":") and not v:
            k, v = line[:-1], "[]"
        if k in out:
            raise ValueError(f"repeated key {k}")
        out[k] = json.loads(v)
    return out


def render(r):
    return "---\n" + "".join(f"{k}: {json.dumps(v, ensure_ascii=False)}\n" for k, v in r.items()) + "---\n"


def load(bundle=BUNDLE, broken=None):
    """Every rule by name. A file that can't be read is an error, or is left out and named in `broken` when that's given."""
    out = {}
    for p in sorted(Path(bundle).glob("*.md")):
        if p.name != "index.md":
            try:
                out[p.stem] = parse(p.read_text(encoding="utf-8"))
            except ValueError as e:
                if broken is None:
                    raise ValueError(f"{p.name}: {e}") from e
                broken.append(f"{p.name}: {e}")
    return out


def links(r, k):
    return [Path(t).stem for t in r.get(X + k, [])]


def check(rules):
    bad = []
    for n, r in rules.items():
        say = lambda why: bad.append(f"{n}: {why}")  # noqa: E731
        if r.get("type") != "Rule" or not r.get("title"):
            say("needs type Rule and a title")
        if r.get(X + "outcome") not in OUTCOMES:
            say(f"outcome {r.get(X + 'outcome')!r} is not one of {', '.join(sorted(OUTCOMES))}")
        if r.get(X + "status") not in STATUSES:
            say(f"status {r.get(X + 'status')!r} is not one of {', '.join(sorted(STATUSES))}")
        if not r.get(X + "applies-to") or not set(r[X + "applies-to"]) <= ACTIONS:
            say(f"applies-to {r.get(X + 'applies-to')} needs one or more known actions")
        for k in ("exception-to", "conflicts-with", "merged-into"):
            for t in links(r, k):
                if t not in rules or t == n:
                    say(f"{k} names no other rule: {t}")
                elif k == "conflicts-with" and n not in links(rules[t], k):
                    say(f"{t} does not name the conflict back")
                elif k == "merged-into" and rules[t].get(X + "outcome") == "merged":
                    say(f"merged into {t}, which is itself merged")
        if (r.get(X + "outcome") == "merged") != bool(links(r, "merged-into")):
            say("a merged rule, and only one, names merged-into")
        if (r.get(X + "outcome") == "check") != (r.get(X + "status") == "enforced") or (r.get(X + "outcome") == "check") > bool(r.get(X + "check")):
            say("outcome check, status enforced and a named check go together")
        retired, words = r.get(X + "outcome") == "retired", r.get(X + "check") or ""
        if retired != words.startswith("retired:") or retired and not (RETIRED.fullmatch(words) and r.get(X + "status") == "prose-only"):
            say('a retired rule, and only one, is prose-only with the check `retired: "<the owner\'s words>" (<date>)`')
        f = r.get(X + "forbids")
        if f and (f["in"] not in ("command", "file", "message", "ticket") or not f["miss"] or not f["ok"] or r[X + "status"] == "prose-only"):
            say("forbids needs in, pattern, miss and ok, on an enforced rule or one reopened by a repeat")
    return bad


def lookup(rules, action, repo=None, ref=None):
    if action not in ACTIONS:
        raise SystemExit(f"unknown action {action}; one of {', '.join(sorted(ACTIONS))}")
    out = []
    for n, r in rules.items():
        if action not in r[X + "applies-to"] or r[X + "outcome"] in ("merged", "retired"):
            continue
        out.append(f"{r['title']} [{r[X + 'outcome']}] ({n}.md)")
        out += [f"  exception to: {rules[t]['title']}" for t in links(r, "exception-to")]
        out += [f"  exception: {o['title']}" for o in rules.values() if n in links(o, "exception-to")]
        out += [f"  CONFLICTS with: {rules[t]['title']}" for t in links(r, "conflicts-with")]
        if repo and r.get(X + "terms"):
            cmd = ["git", "-C", str(repo), "grep", "-nIF"] + [a for t in r[X + "terms"] for a in ("-e", t)] + ([ref] if ref else [])
            g = subprocess.run(cmd + ["--", *PLACES], capture_output=True, text=True)
            if g.returncode > 1:
                raise SystemExit(g.stderr.strip())
            seen = collections.defaultdict(list)
            for line in g.stdout.splitlines():
                path, no, _ = (line[len(ref) + 1:] if ref else line).split(":", 2)
                seen[path].append(no)
            out += [f"  written in {p}: {', '.join(v)}" for p, v in seen.items()]
    return out


def table(rules, bundle=BUNDLE):
    intro = (Path(bundle) / "index.md").read_text(encoding="utf-8").split("\n---\n", 1)[1].strip()
    rows = [(r["title"], *(r.get(X + k, "") for k in ("source", "prose-home", "check", "status"))) for r in rules.values()]
    return (intro + "\n\n| rule | source | prose home | check | status |\n|---|---|---|---|---|\n"
            + "".join("| " + " | ".join(c) + " |\n" for c in rows))


def slug(title):
    return re.sub(r"[^a-z0-9]+", "-", title.replace("U+2014", " ").lower()).strip("-")[:70].strip("-")


def absorb(text, bundle=BUNDLE):
    """Table rows into rule files. A new row arrives with no outcome, so `check` refuses it until given one.
    Nothing is written when two titles shorten to one file name: the second would replace the first."""
    rules, out = load(bundle), {}
    by = {co.key(r["title"]): n for n, r in rules.items()}
    for _, (rule, source, home, chk, status) in co.table_rows(text):
        n = by.get(co.key(rule)) or slug(rule)
        if n in out or n == "index" or co.key(rule) not in by and n in rules:
            raise co.Refused(f"{rule!r} gets the same file name as another rule, {n}.md; reword the title")
        r = rules.get(n) or {"type": "Rule", "title": rule, X + "applies-to": [], X + "outcome": ""}
        r = {**r, X + "source": source, X + "prose-home": home, X + "check": chk, X + "status": status}
        if status == "planned" and r[X + "outcome"] == "check":
            r[X + "outcome"] = "check-to-build"  # a repeat got past the check
        if status == "planned" and chk.startswith("retired:"):  # on the text: `apply` absorbs the same row twice
            r[X + "outcome"], r[X + "check"] = "check-to-build", ""  # corrected again, so back in force
        out[n] = render(r)
    for n, text in out.items():
        (Path(bundle) / f"{n}.md").write_text(text, encoding="utf-8")


FROM_ITEM = ("applies-to", "outcome", "exception-to", "conflicts-with", "missed-at", "unneeded-when")


def classify(items, bundle):
    """What /correct decided about each corrected rule goes on its file; a conflict is written on both sides."""
    rules = load(bundle)
    by = {co.key(r["title"]): n for n, r in rules.items()}
    for it in items:
        n = by.get(co.key(co.clean(it["rule"])))
        if not n:
            continue
        if it.get("inbox"):
            rules[n][X + "from"] = sorted({*rules[n].get(X + "from", []), *it["inbox"]})
        for k in FROM_ITEM:
            if k not in it:
                continue
            if k in ("exception-to", "conflicts-with"):
                it[k] = [f"./{Path(t).stem}.md" for t in it[k]]
            rules[n][X + k] = it[k]
            for t in links(rules[n], k) if k == "conflicts-with" else ():
                back = f"./{n}.md"
                if t in rules and back not in rules[t].get(X + k, []):
                    rules[t].setdefault(X + k, []).append(back)
    for n, r in rules.items():
        (Path(bundle) / f"{n}.md").write_text(render(r), encoding="utf-8")


def inbox_key(line):
    """One key for a line wherever it was read, the shared table or a local file. A hash: this repository is
    public, and a session id and somebody's exact words are not for it."""
    return hashlib.sha256(f"{line['session']}\n{line['text']}".encode()).hexdigest()[:12]


def dismissed(bundle=BUNDLE):
    return parse((Path(bundle) / "index.md").read_text(encoding="utf-8")).get(X + "not-corrections", {})


def inbox(paths, bundle=BUNDLE):
    done = {k for r in load(bundle).values() for k in r.get(X + "from", [])} | set(dismissed(bundle))
    lines = [json.loads(x) for p in paths for x in co.read(p).splitlines() if x.strip()]
    return [f"{k} {v.get('at', '')} {json.dumps(v['text'], ensure_ascii=False)}"
            for k, v in {inbox_key(v): v for v in lines}.items() if k not in done]


def dismiss(k, why, bundle=BUNDLE):
    if not re.fullmatch(r"[0-9a-f]{12}", k) or not why.strip():
        raise co.Refused("dismiss needs a 12-character key from `inbox` and a reason")
    p = Path(bundle) / "index.md"
    text = p.read_text(encoding="utf-8")
    p.write_text(render({**parse(text), X + "not-corrections": {**dismissed(bundle), k: why}})
                 + text.split("\n---\n", 1)[1], encoding="utf-8")


def items_of(path):
    co.load_items(path)  # refuses a malformed one
    items = json.loads(co.read(path))
    rules, known = load(), []
    for i, it in enumerate(items):
        if not it.get("applies-to") or not it.get("missed-at"):
            raise co.Refused(f"item {i} needs applies-to (the action it was about) and missed-at (where judgment went wrong)")
        known.append([r["title"] for r in rules.values() if set(it["applies-to"]) & set(r[X + "applies-to"])])
    return items, known


def propose(index, items_path):
    items, known = items_of(items_path)
    with tempfile.TemporaryDirectory() as t:
        now = Path(t, "table.md")
        co.write(now, table(load()))
        lines = co.propose(index, now, items_path)
    new = {co.key(co.parse_proposals(line)[0][1]) for line in lines if line.startswith("promote | ")}
    for it, titles in zip(items, known):
        if co.key(co.clean(it["rule"])) in new:
            print(f"new rule: {it['rule']}. Is it a repeat of, an exception to, or in conflict with one of these?", file=sys.stderr)
            print("".join(f"  {x}\n" for x in titles), end="", file=sys.stderr)
    return lines


def apply(shared, proposals, items_path, bundle=BUNDLE, out=TABLE):
    """Everything happens in a copy first, so a rule that fails `check` leaves nothing written anywhere."""
    items, _ = items_of(items_path)
    with tempfile.TemporaryDirectory() as t:
        copy, now, trial = Path(t, "rules"), Path(t, "table.md"), Path(t, "shared")
        shutil.copytree(bundle, copy)
        shutil.copytree(shared, trial)
        co.write(now, table(load(bundle), bundle))
        co.apply(now, trial, proposals)
        after = co.read(now)
        absorb(after, copy)
        classify(items, copy)
        absorb(after, copy)
        bad = check(load(copy))
        if bad:
            raise co.Refused("\n".join(bad))
        co.write(now, table(load(bundle), bundle))
        paths = [p for p in co.apply(now, shared, proposals) if p != str(now)]
        for p in sorted(copy.glob("*.md")):
            to = Path(bundle, p.name)
            if not to.exists() or to.read_bytes() != p.read_bytes():
                shutil.copy2(p, to)
                paths.append(str(to))
    co.write(out, table(load(bundle), bundle))
    return paths + [str(out)]


def prose(text):
    """XE-084: the text with \\0 for whatever isn't the writer's own words. Code blocks and reference links go here, line by
    line, because they depend on what is open above them; QUOTED takes the rest."""
    out, names, lists, open_paragraph, fence, inside, at = [], set(), [], False, None, 0, 0   # lists: where each open item's own text starts
    while at < len(text):
        end = text.find("\n", at) % (len(text) + 1)
        line, start, at = text[at:end], at, end + 1
        bare = line.expandtabs(4)
        indent = len(bare) - len(bare.lstrip())
        if fence and bare.strip() and indent < inside:   # the list item that holds the block is over
            fence = None
        if fence:
            closes = bare.strip()
            fence = None if len(closes) >= len(fence) and not closes.strip(fence[0]) and indent < inside + 4 else fence
            out.append("\0")
            continue
        if not bare.strip():
            open_paragraph = False
            out.append(line)
            continue
        column = lists[-1] if lists else 0
        if open_paragraph and indent >= column + 4:   # still the paragraph, whatever the line looks like
            out.append(line)
            continue
        if not open_paragraph or any(p.match(bare) for p in (ITEM, OPENS, APART)):
            while lists and indent < lists[-1]:
                lists.pop()
        column = lists[-1] if lists else 0
        if indent >= column + 4 and not open_paragraph:
            out.append("\0")
            continue
        item, begins = ITEM.match(bare), 0
        while item:
            code = len(item[2]) > 4   # five spaces after the marker: one, then indented code
            begins = item.end(1) + 1 if code else item.end()
            lists.append(begins)
            if code:
                line = bare = bare[:begins] + "\0"
            item = ITEM.match(bare, begins)
        found = None if open_paragraph and not begins else REF.match(text, at_column(text, start, begins))
        if found:
            names.add(name(found[1]))
            out.append("\0")
            open_paragraph, at = False, found.end() + 1
            continue
        opens = OPENS.match(bare, begins)
        if opens:
            fence, line, inside = opens[1], "\0", lists[-1] if lists else 0
        underline = open_paragraph and not bare.strip().strip("=")
        open_paragraph = not (opens or underline or APART.match(bare, begins))
        out.append(line)
    text = LABEL.sub(lambda m: "\0" if name(m[2] or m[1]) in names else m[0], "\n".join(out))
    return PLAIN.sub(lambda m: m[1] or (" " if "\n" in m[0] else ""), QUOTED.sub("\0", text))


def at_column(text, at, column):
    """The place in the text where a line that starts at `at` reaches a column, tabs counted."""
    seen = 0
    while seen < column:
        seen += 4 - seen % 4 if text[at] == "\t" else 1
        at += 1
    return at


def name(label):
    return " ".join(label.casefold().split())


def wont_open(path):
    """XE-092: why a .docx, .pptx or .xlsx can't open, or None. All three are a zip of XML parts, and one broken
    part is enough. ponytail: well-formed only; a file whose parts disagree with each other still passes."""
    try:
        with zipfile.ZipFile(path) as z:
            z.getinfo("[Content_Types].xml")
            for part in z.infolist():   # not by name: a second part of the same name would hide the first
                data = z.read(part)   # checks the part's checksum
                if part.filename.lower().endswith((".xml", ".rels")):
                    ElementTree.fromstring(data)
    except OSError:   # it can't be read from here, which says nothing about the file
        return None
    except Exception as e:  # a bad zip, checksum, encoding or part: each library raises its own
        return str(e) or type(e).__name__


def parsed(value):
    """A field that a connector may take as an object or as that object's JSON."""
    try:
        return json.loads(value) if isinstance(value, str) and value.lstrip().startswith("{") else value
    except ValueError:
        return value


def address(attrs, name):
    """A link's address with nothing in it that Markdown would read as its end."""
    return re.sub(r"[][()<>|\s]", "-", str((attrs or {}).get(name) or ""))


def plain(node):
    """XE-093: a description as text. It's Markdown already, or Jira's document format, a tree of nodes."""
    if isinstance(node, list):   # bold in the middle of a link splits it into pieces with the same address: one link again
        return re.sub(r"\]\(([^\s()]*)\)\[(?=[^][]*\]\(\1\))", "", "".join(map(plain, node)))
    if not isinstance(node, dict):
        return node if isinstance(node, str) else ""
    kind = node.get("type")
    if kind == "text":
        to = [address(m.get("attrs"), "href") for m in node.get("marks") or () if m.get("type") == "link"]
        said = node.get("text") or ""
        label = re.sub(r"[][|\s]+", " ", said)
        return f"[{label}]({to[0]})" if to else said
    attrs = node.get("attrs") or {}
    if kind == "inlineCard":
        return f" {address(attrs, 'url')} "
    if kind in ("blockCard", "embedCard"):
        return f"\n{address(attrs, 'url')}\n"
    if kind in ("mention", "emoji", "status", "date"):  # they sit in a line of words
        return attrs.get("text") or "?"
    return ("- [ ] " if kind == "taskItem" else "") + plain(node.get("content")) + "\n"


# XE-092: a shell joins a line that ends in a backslash to the next one, but not in single quotes or a comment
JOIN = re.compile(r"""'[^']*'|"(?:\\[\s\S]|[^"\\])*"|(?<![^\s;&|()])#[^\n]*|\\[\s\S]""")


def joined(m):
    return m[0] if m[0][0] in "'#" else re.sub(r"\\([\s\S])", lambda c: "" if c[1] == "\n" else c[0], m[0])


def refused(rules, hook):
    """Every (rule name, rule) that this tool call breaks, so one rewrite can mend them all."""
    tool, inp, before, after = hook.get("tool_name") or "", hook.get("tool_input") or {}, "", ""
    if tool in SHELLS:
        kind, path, text = "command", "", JOIN.sub(joined, inp.get("command") or "")
        if tool == "Bash" and os.environ.get("NODE_ENV") == "production":   # XE-092: this shell exports it already
            text = "export NODE_ENV=production\n" + text
    elif tool in ("Write", "Edit"):
        kind, path, text = "file", inp.get("file_path") or "", inp.get("content" if tool == "Write" else "new_string") or ""
        old = inp.get("old_string")
        if tool == "Edit" and old and os.path.isfile(path):   # XE-092: `#fff` to `#000` breaks a rule only in its place
            before = Path(path).read_text(errors="replace")
            after = before.replace(old, text, -1 if inp.get("replace_all") else 1)
    elif tool in MESSAGES:
        kind, path, text = "message", "", inp.get("text") or inp.get("message") or ""
        for ref in (o.get("ref") or "" for o in inp.get("attached_outputs") or ()):   # XE-092: a rule's pattern reads this line
            why = ref.lower().endswith((".docx", ".pptx", ".xlsx")) and os.path.isfile(ref) and wont_open(ref)
            text += f"\n\n[won't open: {os.path.basename(ref)}: {why}]" if why else ""
    elif tool in CARDS:   # one paragraph that asks: the dots keep a blank field or a leading "#" from ending it. The `?`s are ask_gate.py's to check
        options = [o.get(k) for o in inp.get("options") or () for k in ("label", "consequence")]
        said = [inp.get("question"), inp.get("context"), *options, inp.get("reason"), "Please answer."]
        kind, path, text = "message", "", "\n".join(" ".join([".", *s.split()]) for s in said if s).replace("?", ".")
    elif tool == "mcp__hearthbot__start_thread":   # `instructions` is written for the thread's Claude
        kind, path, text = "message", "", "\n\n".join(inp.get(k) or "" for k in ("title", "project_ack", "thread_ack"))
    elif tool.endswith(TICKETS):
        fields = parsed(inp.get("fields"))
        said = plain([parsed(inp.get("description")), "\n", parsed(fields.get("description")) if isinstance(fields, dict) else ""])
        kind, path, text = "ticket", "", re.sub(r"\r\n?", "\n", said)
    else:
        return []
    hits = []
    for n, r in rules.items():
        f = r.get(X + "forbids")
        if f and f["in"] == kind and re.search(f.get("path", ""), path):
            seen = FENCE.sub("", text) if f.get("skip-fences") and not f.get("skip-quotes") else text   # prose() reads fences itself
            found = lambda t: len(re.findall(f["pattern"], t, re.M))  # noqa: E731, B023
            if found(prose(seen) if f.get("skip-quotes") else seen) or found(after) > found(before):   # what was there stays
                hits.append((n, r))
    return hits


def hook_main():
    broken, hits, out = [], [], {}
    try:
        hits = refused(load(broken=broken), json.loads(sys.stdin.read()))
    except Exception as e:  # a broken gate must not stop a session
        print(f"rules hook: {e!r}", file=sys.stderr)
    if broken:   # XE-088: once, one unreadable file stopped every rule and nothing said so
        out["systemMessage"] = "gstack-execution can't read these standing rules, so it isn't checking them: " + "; ".join(broken)
    if hits:
        out["hookSpecificOutput"] = {"hookEventName": "PreToolUse", "permissionDecision": "deny",
              "permissionDecisionReason": "\n".join(
                  f"Standing rule: {r['title']}. {r[X + 'forbids']['do']} (plugins/gstack-execution/rules/{n}.md; "
                  "if the rule is wrong here, its pattern is what to fix.)" for n, r in hits)}
    if out:
        print(json.dumps(out))
    return 0


def main(argv=None):
    p = argparse.ArgumentParser()
    p.add_argument("command", choices=["lookup", "check", "table", "absorb", "counts", "hook", "propose", "apply", "inbox", "dismiss"])
    p.add_argument("args", nargs="*")
    p.add_argument("--repo")
    p.add_argument("--ref")
    for o in ("--index", "--items", "--shared", "--proposals"):
        p.add_argument(o)
    a = p.parse_args(argv)
    a.arg = (a.args or [""])[0]
    if a.command == "hook":
        return hook_main()
    if a.command in ("absorb", "propose", "apply", "inbox", "dismiss"):
        try:
            print("\n".join(absorb(co.read(a.arg)) or ["absorbed"] if a.command == "absorb" else
                            propose(a.index, a.items) if a.command == "propose" else
                            apply(a.shared, a.proposals, a.items) if a.command == "apply" else
                            inbox(a.args) if a.command == "inbox" else dismiss(a.arg, " ".join(a.args[1:])) or ["dismissed"]))
            return 0
        except co.Refused as e:
            print(e, file=sys.stderr)
            return 2
    rules = load()
    if a.command == "table":
        sys.stdout.write(table(rules))
    elif a.command == "lookup":
        print("\n".join(lookup(rules, a.arg, a.repo, a.ref)))
    elif a.command == "counts":
        for k in ("outcome", "status"):
            print(k + ": " + ", ".join(f"{v} {n}" for v, n in sorted(collections.Counter(r[X + k] for r in rules.values()).items())))
        again = {r["title"]: len(co.AGAIN.findall(r.get(X + "source", ""))) for r in rules.values() if r[X + "status"] != "enforced"}
        for t, n in sorted(again.items(), key=lambda x: -x[1]):
            if n:
                print(f"open, repeated {n}: {t}")
    else:
        bad = check(rules)
        print("\n".join(bad) or f"{len(rules)} rules, no problem found")
        return int(bool(bad))
    return 0


if __name__ == "__main__":
    sys.exit(main())
