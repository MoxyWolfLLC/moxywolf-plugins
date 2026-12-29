#!/usr/bin/env python3
"""GO-007: draft the parts of a goal folder the agent may not write itself.

The agent drafts GOAL.md and PLAN.md. The goal tests and the holdout come from another family, and the
plain-English reading from a third, so no one model writes the tests, explains them and builds against
them (GO-002, GO-003.3):

  goal_new.py tests <goal dir>    the goal tests, drafted by the gpt family through Codex
  goal_new.py holdout <goal dir>  the holdout, by the same family, written outside the repository with
                                  only its hash entering the folder; the source is never printed. GO-042: before
                                  it is kept, its steps that work today run against the goal's base and the gemini
                                  family checks it against the plan; what's wrong goes back to the drafter, twice
  goal_new.py read <goal dir>     the plain-English reading, by the gemini family through AI Gateway,
                                  printed as the goal pull request's `## Plain-English reading` section
  goal_new.py brief-check <goal dir> [--dorian <json file> | --council <json file>]
                                  XE-049.16, at draft time: each PLAN.md item's brief goes to brief_check.py and
                                  the entries print. GO-027: --council (a JSON list of {item, quote, question,
                                  answer, line, votes}) writes what the decider council settled into GOAL.md's
                                  `## Settled by the council`; --dorian writes `## Questions for Dorian` and
                                  takes only entries marked `reserved: <category in ask_gate.py RESERVED>` or
                                  `escalated: <council line id>` (with votes) or `escalated: unrun|not_choice`
                                  (with a reason), so a question the council can settle never reaches him
  goal_new.py map <goal dir>      GO-028: check goals/<id>/MAP.md, write nothing, print
                                  {open: [ticket ids], resolved, invalid, fog}; exit 0 no open ticket, 3 open
                                  tickets, 1 refused. No dependency graph. Local markdown only (no Jira or GitHub sync)
  goal_new.py intake <goal dir>   GO-030: check goals/<id>/INTAKE.md (Grill, Swimlane, Dorian's entries), write
                                  nothing, print {grill, entries, status, waiting}; exit 0 settled, 3 an entry
                                  waits on Dorian (listed), 1 refused: an unchecked
                                  entry, no mermaid swimlane or a missing lane, a Grill line no one settled
  goal_new.py successor ...       refused: GO-011.9's successors are retired (XE-049.6); a failed goal's
                                  next goal is drafted with Dorian and approved like any goal

Each refuses (exit 1) rather than write a partial folder. `goal_brief.py check` and `baseline` still
decide whether the folder is a goal; nothing here replaces them.
"""
import ast
import hashlib
import os
import re
import subprocess
import sys
import tempfile
import urllib.request
import json
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import goal_brief as gb  # noqa: E402
import goal_checks  # noqa: E402
import goal_guard as gguard  # noqa: E402
import goal_local  # noqa: E402
import peer_review as pr  # noqa: E402

DRAFTER = ("gpt", pr.REVIEWERS["codex"]["model"])
READER_TOOL = "aigateway-gemini"
READER = ("gemini", pr.REVIEWERS[READER_TOOL]["model"])
FILE = re.compile(r"^=====FILE (.*?)=====\s*$", re.M)
TEST_FILE = re.compile(r"tests/[\w.-]+\.py")
RULES = """Goal tests never import the candidate and never open any file in the candidate's checkout. They run it as a
separate program from the checkout named by the GOAL_CANDIDATE environment variable, for example
subprocess.run([sys.executable, "path/to/tool.py", ...], cwd=os.environ["GOAL_CANDIDATE"], capture_output=True, text=True, timeout=120),
and judge only what it prints, its exit code, and what it writes outside its checkout (give it a temporary folder).
Anything the test needs from the repository is copied into the test as a literal, never read at run time.
The tests already run in a container with no network. Never add a network guard of your own (no patching of
socket, no blocked connect): loopback (127.0.0.1, localhost) is how the candidate's own build and server talk to
themselves, and a Next.js build fails without it.
stdlib unittest only."""


def patches_socket(tree):
    """2026-11-02, from wfa-gateway-v1: a drafted test that rebinds anything on the socket module is its
    own network guard, and it blocked Turbopack's loopback, so every Next.js build failed the holdout.
    The container already has no network; the guard only breaks loopback. Refused, not repaired."""
    def flat(t):                                     # review F6: `a, b = ...` and `[a, *b] = ...` rebind too
        if isinstance(t, (ast.Tuple, ast.List)):
            for e in t.elts:
                yield from flat(e)
        elif isinstance(t, ast.Starred):
            yield from flat(t.value)
        else:
            yield t
    names = {"socket"}                              # review 20261102-105211 F2: `import socket as net` too
    for n in ast.walk(tree):
        if isinstance(n, ast.Import):
            names |= {a.asname or a.name for a in n.names if a.name == "socket"}
        elif isinstance(n, ast.Assign) and isinstance(n.value, ast.Name) and n.value.id == "socket":
            names |= {t.id for t in n.targets if isinstance(t, ast.Name)}
    for n in ast.walk(tree):
        targets = (n.targets if isinstance(n, ast.Assign) else [n.target] if isinstance(n, (ast.AugAssign, ast.AnnAssign, ast.For))
                   else [i.optional_vars for i in n.items if i.optional_vars] if isinstance(n, ast.With) else
                   [n.target] if isinstance(n, ast.NamedExpr) else [])
        for t in (x for t in targets for x in flat(t)):
            base = t
            while isinstance(base, ast.Attribute):
                base = base.value
            if isinstance(t, ast.Attribute) and isinstance(base, ast.Name) and base.id in names:
                return True
        if (isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id == "setattr" and n.args
                and isinstance(n.args[0], (ast.Name, ast.Attribute))
                and (getattr(n.args[0], "id", None) in names or getattr(n.args[0], "attr", None) == "socket")):
            return True
    return False


class Refused(SystemExit):
    def __init__(self, why):
        super().__init__(f"refused: {why}")


def holdouts():
    return Path(os.environ.get("GSTACK_GOAL_HOLDOUTS", "~/.goal-holdouts")).expanduser().resolve()


def load(goal_dir):
    """(goal dir, repo root, brief text, plan text, [(test id, kind)]). Refuses a brief with no goal tests."""
    g = Path(goal_dir).resolve()
    if g.parent.name != "goals" or not (g / "GOAL.md").is_file() or not (g / "PLAN.md").is_file():
        raise Refused(f"{goal_dir} is not goals/<id>/ with GOAL.md and PLAN.md")
    text, errors = (g / "GOAL.md").read_text(), []
    tests = gb.goal_tests(gb.sections(text).get("Goal tests", ""), errors)
    if errors or not tests:
        raise Refused("; ".join(errors) or "the brief names no goal tests")
    return g, g.parent.parent, text, (g / "PLAN.md").read_text(), tests


# GA-014: approving the goal is Dorian's one step before the test at the end. A plan line that waits on
# him is refused unless it names, on the same line, which of his own calls it is (`behavior`: the line says
# what the product does when he uses it, not what the build waits for).
STOP_REASONS, STOP_TAG = gguard.STOP_REASONS, gguard.STOP_TAG   # one home: the merge gate reads them too
HIM = r"(?:Dorian|the Release Owner)"
WAITS_ON_HIM = re.compile(
    rf"\bwait(?:s|ing)?\b[^.;]*\b{HIM}\b"
    rf"|\b(?:until|unless|before|after|once|when|if|without)\s+{HIM}(?:'s)?\s+(?:\w+\s+)?(?:say|approv|instruct|confirm|agree|decid|merg|accept|allow|permi|sign|ok|go-ahead|word|yes|review)\w*"
    rf"|\b(?:need|require|ask|await|get|have|has)(?:s|ing)?\s+{HIM}\b"
    rf"|\b{HIM}(?:'s)?\s+(?:own\s+)?(?:must\s+|has to\s+|needs to\s+)?(?:approve|instruct|confirm|merge|decide|permission|instruction|approval|go-ahead|sign-off)\w*", re.I)
NO_WAIT = re.compile(rf"\b(?:not|never|without|nobody|don't|doesn't)\s+(?:\w+\s+)?(?:wait|ask|need)\w*[^.;]*?{HIM}", re.I)


def plan_stops(plan):
    """(kept, refused): PLAN.md's lines that end in a `Stop:` reason, and those that wait on Dorian without one.
    ponytail: text matching, so a wait worded another way passes here; the merge gate holds only for a
    `Stop:` line (goal_guard.plan_holds), so such a line can't close a merge."""
    lines = [ln.strip() for ln in plan.splitlines()]
    return [x for x in lines if STOP_TAG.search(x)], [x for x in lines if WAITS_ON_HIM.search(NO_WAIT.sub(" ", x)) and not STOP_TAG.search(x)]


GAIN = re.compile(r"^When it's done, \S.* can \S", re.M)


def refuse_no_gain(brief):
    """XE-092: a goal says what a person can do when it's done, so supporting work can't become a goal unseen.
    Whether the line is true is for whoever approves it."""
    if not GAIN.search(gb.sections(brief).get("Outcome", "")):
        raise Refused("GOAL.md's Outcome has no line `When it's done, <who> can <do what>.` Name what a person can do "
                      "then that they can't now. If there's nothing to name, this is supporting work: do the cheapest "
                      "version of it inside the goal it supports")


def same_outcome_as_root(goal):
    """XE-092: a successor (`<root>--s<n>`) keeps its root's Outcome word for word, so it can't add the line."""
    root, n = re.subn(r"--s\d+$", "", goal.name)
    briefs = [goal / "GOAL.md", goal.with_name(root) / "GOAL.md"]
    if not n or not briefs[1].is_file():
        return False
    mine, roots = (gb.sections(b.read_text()).get("Outcome") for b in briefs)
    return bool(mine) and mine == roots


def refuse_extra_stops(brief, plan):
    """Refuse a plan that makes Dorian wait for something his approval already covers, and one with
    migrations whose brief doesn't say whether production changes."""
    kept, refused = plan_stops(plan)
    if refused:
        raise Refused("PLAN.md waits on Dorian where his approval of the goal is the instruction (GA-014): "
                      + " | ".join(r[:200] for r in refused) + ". Drop the wait, or end the line with "
                      f"`Stop: <{'|'.join(STOP_REASONS)}>` or `Stop: his words \"<quote>\"` when it's his own call")
    vague = [ln.strip() for ln in plan.splitlines() if re.match(r"\s*[-*]\s+Deletes:", ln) and not gguard.DELETES_LINE.match(ln)]
    if vague:
        raise Refused(f"PLAN.md: {vague[0][:200]!r} isn't `- Deletes: `path`, `path`` and nothing else (GA-014)")
    non_goals = gb.bullet_lines("Non-goals", gb.sections(brief).get("Non-goals", ""), [])
    if re.search(r"\bmigrations?\b", plan, re.I) and not any(x.lower().startswith("production:") for x in non_goals):
        raise Refused("PLAN.md has migrations and GOAL.md's Non-goals have no `production:` line. Write `production: no "
                      "production deployment, database, address or data` when merging into main changes nothing in production; "
                      "otherwise say what it changes there, and those merges need a checked backup (GA-014, GA-015)")
    return kept


def unfence(s):
    s = s.strip()
    s = re.sub(r"^```[\w-]*\n", "", s)
    return re.sub(r"\n```$", "", s).strip() + "\n"


def codex(prompt, cwd, timeout=1500):
    """One Codex run, read-only in the repository. Returns its last message."""
    fd, last = tempfile.mkstemp(prefix="goal-new-", suffix=".txt")
    os.close(fd)
    try:
        r = subprocess.run(["codex", "exec", "-C", str(cwd), "-m", DRAFTER[1], "-c", "model_reasoning_effort=high",
                            "--sandbox", "read-only", "--skip-git-repo-check", "--output-last-message", last, "-"],
                           capture_output=True, text=True, input=prompt, timeout=timeout)   # stdin: argv shows in `ps` and in a timeout's text
        out = Path(last).read_text()
    finally:
        Path(last).unlink(missing_ok=True)
    if r.returncode or not out.strip():
        raise Refused(f"codex failed or returned nothing (rc {r.returncode}): {(r.stderr or '')[-400:]}")
    return out


def aigateway(prompt, timeout=300, max_tokens=8000):
    """One AI Gateway completion on the reader's model. Returns (text, model that ran)."""
    body = {"model": READER[1], "max_tokens": max_tokens, "messages": [{"role": "user", "content": prompt}]}
    req = urllib.request.Request(pr.AIGATEWAY_URL, data=json.dumps(body).encode(),
                                 headers={"Authorization": f"Bearer {pr.aigateway_key()}",
                                          "Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        env = json.loads(r.read().decode())
    return ((env.get("choices") or [{}])[0].get("message") or {}).get("content") or "", env.get("model") or READER[1]


def cmd_tests(goal_dir, ask=codex):
    g, root, brief, plan, tests = load(goal_dir)
    files = sorted({t.split("::")[0] for t, _ in tests})
    listing = "\n".join(f"- {t} ({k})" for t, k in tests)
    prompt = f"""Draft the goal tests for this goal brief and plan. Output only these files, each introduced by a line
`=====FILE <path>=====` and followed by its full Python source, nothing else: {", ".join(files)}.

Write exactly these unittest methods, no others:
{listing}
An `outcome` test must fail against the repository as it is today and pass once the plan is built. An `invariant`
test must pass today and keep passing. Each method's docstring has a line `Scenario: ` followed by one of the brief's
Scenarios, copied verbatim. Do not add a drafted-by line; it is added for you.

{RULES}

The brief:
{brief}

The plan:
{plan}
"""
    out = ask(prompt, root)
    parts = FILE.split(out)
    names = parts[1::2]
    bad = [n for n in names if not TEST_FILE.fullmatch(n)]
    if bad or len(set(names)) != len(names):
        raise Refused(f"the drafter returned sections {names}; each must be one tests/<file>.py, once")
    got = dict(zip(names, map(unfence, parts[2::2])))
    if set(got) != set(files):
        raise Refused(f"the drafter returned {sorted(got)}; the brief names {files}")
    for path, src in got.items():
        src = re.sub(r"^#\s*drafted-by:.*\n", "", src)
        try:
            guarded = patches_socket(ast.parse(src))
        except SyntaxError:
            guarded = False            # a file that doesn't parse fails as a goal test, as before
        if guarded:
            raise Refused(f"{path} patches the socket module: the container already has no network, and a guard of "
                          "its own blocks loopback, which a Next.js build needs; draft it again without one")
        (g / path).parent.mkdir(exist_ok=True)
        (g / path).write_text(f"# drafted-by: {DRAFTER[0]}/{DRAFTER[1]}\n" + src)
    print(f"examined {len(tests)} goal tests in {len(files)} files; wrote {', '.join(files)} "
          f"drafted by {DRAFTER[0]}/{DRAFTER[1]}")
    return 0


def refuse_holdout_shape(hold):
    try:
        tree = ast.parse(hold)
        compile(tree, "holdout", "exec")
    except SyntaxError as e:
        raise Refused(f"the holdout doesn't parse: {e.msg} at line {e.lineno}")
    cls = [n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == "Holdout"]
    if not cls:
        raise Refused("the holdout has no class Holdout")
    if not any(isinstance(n, ast.FunctionDef) and n.name == TODAY for n in cls[-1].body):
        raise Refused(f"the holdout's class has no method {TODAY}")
    if patches_socket(tree):
        raise Refused("the holdout patches the socket module: the container already has no network, and a guard of "
                      "its own blocks loopback, which a Next.js build needs; draft it again without one")


TODAY = "test_works_today"
# appended to the sealed source for the run against the base: unittest's own hook, so nothing else in it runs
ONLY_TODAY = f"\ndef load_tests(loader, tests, pattern):\n    return __import__('unittest').TestSuite([Holdout('{TODAY}')])\n"
DRAFTS = 3


def faults_in(source, brief, plan, post):
    """GO-042: what the plan contradicts in a sealed test, by the reader's family. ([{plan, why}], model that ran)"""
    prompt = f"""A hidden test module was written for this goal by another model. Nothing is built yet. Find where the TEST is wrong:
- an expected value, order, message, stream or exit code that the brief or the plan contradicts. Work each one out by hand from their words;
- something it insists on where the plan leaves the choice open;
- a step that uses the product as it already is (setup included) and isn't also done, with its result checked, in `{TODAY}`.
A test that fails only because the new work doesn't exist yet is not a fault.
Output only JSON: {{"faults": [{{"plan": "<the line of the brief or plan it goes against, copied exactly, or an empty string>", "why": "<the test method and what is wrong, in one or two sentences>"}}]}}
with an empty list when there are none.

The brief:
{brief}

The plan:
{plan}

The hidden test:
{source}
"""
    for _ in range(2):                               # a long answer now and then comes back cut off or as prose
        text, model = post(prompt, timeout=900, max_tokens=64000)
        if not pr.model_ok(READER_TOOL, model):
            raise Refused(f"the check of the holdout came from {model!r}, below the floor ({pr.REVIEWERS[READER_TOOL]['floor_name']})")
        try:
            got = json.loads(unfence(text))["faults"]
            if isinstance(got, list) and all(isinstance(f["plan"], str) and isinstance(f["why"], str) for f in got):
                return got, model
        except (ValueError, KeyError, TypeError):
            pass
    raise Refused("the check of the holdout couldn't be read, twice; run `holdout` again")


def cmd_holdout(goal_dir, ask=codex, post=aigateway, today=goal_local.on_base):
    g, root, brief, plan, tests = load(goal_dir)
    home = holdouts()
    if home == root.resolve() or root.resolve() in home.parents:
        raise Refused(f"{home} is inside the repository; the holdout never lives there")
    prompt = f"""Draft a hidden holdout test module for this goal brief and plan. Output only its Python source.

It catches a build that passes the goal tests without meeting the plan: follow PLAN.md exactly, including which
output stream each message goes to and every exit code it names. One class `Holdout` with 2 to 5 test methods.
You may read goals/{g.name}/tests/ for the approach, copying anything you reuse as literals. No drafted-by line.

One more method, `{TODAY}`, runs against the repository as it is today, before anything is built, and must pass there.
It does every step the other methods take that uses the product as it already is, such as making or saving the data they
need, in the same order and through the same helper methods, and checks each step's result. Read the code to see what the
product accepts today. If the other methods use nothing that exists today, its body is only a docstring that says so.

{RULES}

The brief:
{brief}

The plan:
{plan}
"""
    against, asked, failed = [], prompt, ""
    for n in range(1, DRAFTS + 1):
        try:
            hold = unfence(ask(asked, root))
        except (Refused, OSError, subprocess.SubprocessError) as e:   # its words can hold the draft before it, or this one
            failed = type(e).__name__
            break
        refuse_holdout_shape(hold)
        ran = today(root, brief, hold + ONLY_TODAY)
        if ran["result"] == "did_not_report":
            raise Refused(f"the holdout's `{TODAY}` gave no result against the goal's base; see that Docker runs, then run `holdout` again")
        if ran["result"] == "passed":
            faults, checker = faults_in(hold, brief, plan, post)
        else:                                        # no paid check of a draft that has to change anyway
            faults = [{"plan": "", "why": f"`{TODAY}` doesn't pass against the repository as it is today:\n{ran['detail']}"}]
        if not faults:
            break
        against += [f["plan"].strip() for f in faults]
        asked = f"""{prompt}
Your last draft is below, with what is wrong in it. Return the whole module again with those mistakes corrected. Keep
everything else it checks, and never drop a check to get rid of a mistake.

What is wrong:
""" + "\n".join(f"- {f['why']}" + (f" (against: {f['plan']})" if f["plan"] else "") for f in faults) + f"""

Your last draft:
{hold}"""
    else:
        # the checker's words describe the sealed test, so only lines that are the brief's or the plan's own are shown
        lines = {ln.strip() for ln in (brief + "\n" + plan).splitlines()} - {""}
        shown = [q for q in dict.fromkeys(against) if q in lines]
        raise Refused(f"{DRAFTS} drafts of the holdout were wrong, the last one too. Nothing was written. "
                      + ("They went against: " + " | ".join(shown) + ". Say it more clearly there" if shown else
                         "Say more clearly in PLAN.md what the product does today and what changes") + ", then run `holdout` again")
    if failed:                                       # raised out here, so no traceback carries the drafter's words
        raise Refused(f"the drafter gave no answer ({failed}). Nothing was written; see that `codex` runs, then run `holdout` again")
    home.mkdir(mode=0o700, parents=True, exist_ok=True)
    os.chmod(home, 0o700)
    path = home / f"{g.name}.py"
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w") as f:
        f.write(hold)
    os.chmod(path, 0o600)
    sha = hashlib.sha256(hold.encode()).hexdigest()
    (g / "holdout.sha256").write_text(sha + "\n")
    print(json.dumps({"holdout_file": str(path), "lines": len(hold.splitlines()), "sha256": sha,
                      "kept_until": "the run's finalize step carries it into the goal pull request (GO-002.8)",
                      "drafted_by": f"{DRAFTER[0]}/{DRAFTER[1]}", "drafts": n, "works_today": "passed",
                      "checked_by": checker}, indent=2))
    return 0


def cmd_read(goal_dir, post=aigateway):
    g, root, brief, plan, tests = load(goal_dir)
    refuse_extra_stops(brief, plan)
    fams = gb.drafter(g)
    if not fams or None in fams or READER[0] in fams:
        raise Refused(f"the tests' drafting families are {sorted(map(str, fams))}; the reader must be another family")
    ids = [t for t, _ in tests]
    sources = "\n\n".join(f"=== {f.relative_to(g)} ===\n{f.read_text()}" for f in sorted((g / "tests").glob("*.py")))
    prompt = f"""Read these goal tests and say, in plain English for a non-programmer, exactly what each one checks and
whether it matches its Scenario line in the brief. Name any way a candidate could pass a test without meeting the
scenario. One paragraph per test, each starting with its full ID in backticks: {", ".join(f"`{t}`" for t in ids)}.
No headings, no preamble.

The brief:
{brief}

{sources}"""
    text, model = post(prompt)
    if not pr.model_ok(READER_TOOL, model):
        raise Refused(f"the reading came from {model!r}, below the floor ({pr.REVIEWERS[READER_TOOL]['floor_name']})")
    missed = [t for t in ids if f"`{t}`" not in text]
    if missed:
        raise Refused(f"the reading misses {missed}")
    print(f"## Plain-English reading\n\n{text.strip()}\n\nRead by: {READER[0]}/{model.split('/')[-1]}")
    return 0


QUESTIONS = "## Questions for Dorian"
SETTLED = "## Settled by the council"
# GO-027: the reserved list has one home, DC-004's ask gate in the council plugin, read by path.
ASK_GATE = Path(__file__).resolve().parents[2] / "council" / "scripts" / "ask_gate.py"
ESCALATED_WITHOUT_VOTES = {"unrun", "not_choice"}


def reserved_categories():
    """`RESERVED` from ask_gate.py, parsed rather than imported: the file is another plugin's code."""
    tree = ast.parse(ASK_GATE.read_text())
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(getattr(t, "id", None) == "RESERVED" for t in node.targets):
            return set(ast.literal_eval(node.value))
    raise Refused(f"no RESERVED in {ASK_GATE}")


def _replace_section(text, heading, lines):
    text = re.sub(rf"\n{re.escape(heading)}\n.*?(?=\n## |\Z)", "", text, flags=re.S).rstrip("\n")
    return text + f"\n\n{heading}\n\n" + "\n".join(lines) + "\n"


def _votes(v, name):
    """Each voice's answer as text (review 4rg0plun F1): a map of voice to a non-empty string."""
    if not (isinstance(v, dict) and v and all(isinstance(k, str) and k.strip() and isinstance(a, str) and a.strip()
                                             for k, a in v.items())):
        raise Refused(f"{name}: votes must map each voice to its answer as text")
    return "; ".join(f"{k}: {a}" for k, a in v.items())


def dorian_lines(dorian):
    """GO-027.1: an entry reaches Dorian only when it's reserved, or the council couldn't settle it."""
    cats = reserved_categories()
    lines = []
    for i, q in enumerate(dorian, 1):
        name = f"entry {i} (item {q.get('item')})"
        res, esc = q.get("reserved"), q.get("escalated")
        if res and esc:
            raise Refused(f"{name}: set reserved or escalated, not both")
        if res:
            if res not in cats:
                raise Refused(f"{name}: reserved {res!r} isn't in ask_gate.py RESERVED {sorted(cats)}")
            why = f"reserved: {res}"
        elif isinstance(esc, str) and esc.strip():
            if esc in ESCALATED_WITHOUT_VOTES:
                if not str(q.get("reason") or "").strip():
                    raise Refused(f"{name}: escalated {esc} needs a reason")
                why = f"escalated, {esc}: {q['reason']}"
            else:
                if "votes" not in q:
                    raise Refused(f"{name}: escalated {esc} needs the votes")
                why = f"council line {esc} couldn't settle it ({_votes(q['votes'], name)})"
        else:
            raise Refused(f"{name}: not reserved and not escalated; put it to the council (decider_council.py ask --caller goal_brief)")
        lines.append(f"- Item {q['item']}, \u201c{q['quote']}\u201d: {q['question']} ({why})")
    return lines


def council_lines(council):
    """GO-027.2: what the council settled, so Dorian sees it in the brief he approves."""
    lines = []
    for i, q in enumerate(council, 1):
        missing = [k for k in ("item", "quote", "question", "answer", "line", "votes") if k not in q]
        if missing or not str(q.get("line") or "").strip():
            raise Refused(f"entry {i}: needs item, quote, question, answer, votes and a non-empty line (missing {missing or ['line']})")
        lines.append(f"- Item {q['item']}, \u201c{q['quote']}\u201d: {q['question']} Settled: {q['answer']} "
                     f"(council line {q['line']}; {_votes(q['votes'], f'entry {i}')})")
    return lines


def cmd_brief_check(goal_dir, dorian=None, call=None, council=None):
    import brief_check
    import goal_run
    g = Path(goal_dir)
    for flag, val in (("--dorian", dorian), ("--council", council)):
        if val is not None and not (isinstance(val, list) and all(isinstance(q, dict) and {"item", "quote", "question"} <= set(q) for q in val)):
            raise Refused(f"{flag} is a JSON list of {{item, quote, question, ...}}")
    if dorian is not None:
        lines = dorian_lines(dorian)          # refuses before anything is written
        (g / "GOAL.md").write_text(_replace_section((g / "GOAL.md").read_text(), QUESTIONS, lines))
        return {"questions": len(lines)}
    if council is not None:
        lines = council_lines(council)
        (g / "GOAL.md").write_text(_replace_section((g / "GOAL.md").read_text(), SETTLED, lines))
        return {"settled": len(lines)}
    out = {}
    for n, (title, criteria) in enumerate(goal_run.plan_items((g / "PLAN.md").read_text()), 1):
        brief = f"{title}\n\nAcceptance criteria:\n" + "\n".join(f"- {c}" for c in criteria)
        try:
            out[str(n)] = brief_check.check(brief, call)
        except brief_check.Refused as e:
            raise Refused(f"item {n}: {e}")
    return out


# ---------- GO-028: the goal map ----------
# Idea from Matt Pocock's wayfinder skill (github.com/mattpocock/skills, skills/engineering/wayfinder); no text copied.
MAP_SECTIONS = ("Destination", "Decisions so far", "Not yet specified", "Out of scope", "Tickets")
TICKET_TYPES = {"research", "prototype", "grilling", "task"}
TICKET_STATUSES = {"open", "resolved", "invalid"}
TICKET_FIELDS = ("Type", "Decides", "Status")   # no Blocked by: Dorian ruled it graph work (2026-12-02)
POINTER = re.compile(r"^-\s+(T\d+):\s*\S")
FOG = re.compile(r"^-\s+(F\d+):\s*\S")
SETTLED_BY = re.compile(r"council line \S+|\bDorian\b")


def parse_map(text):
    """GO-028.2/.3: {decisions: {T: line}, fog: {F: line}, tickets: {T: fields}}, or Refused naming what's wrong.
    ponytail: one file, no tracker sync; a Jira mirror is added when a map outgrows one file."""
    secs = gb.sections(text)
    order = [s for s in secs if s in MAP_SECTIONS]
    missing = [s for s in MAP_SECTIONS if s not in secs]
    if missing or order != list(MAP_SECTIONS):
        raise Refused(f"MAP.md needs the sections {', '.join(MAP_SECTIONS)} in that order (missing {missing or 'none'})")
    if not secs["Destination"]:
        raise Refused("MAP.md's Destination is empty")

    def lines(name, pat):
        out = {}
        for ln in filter(str.strip, secs[name].splitlines()):
            m = pat.match(ln.strip())
            if not m:
                raise Refused(f"{name}: {ln.strip()!r} isn't `- <id>: <text>`")
            if m.group(1) in out:
                raise Refused(f"{name}: {m.group(1)} is used twice")
            out[m.group(1)] = ln.strip()
        return out
    decisions, fog = lines("Decisions so far", POINTER), lines("Not yet specified", FOG)
    tickets, cur = {}, None
    for ln in secs["Tickets"].splitlines():
        h = re.match(r"^###\s+(T\d+)\b", ln)
        if h:
            cur = h.group(1)
            if cur in tickets:
                raise Refused(f"ticket {cur} is used twice")
            tickets[cur] = {}
        elif cur and (f := re.match(r"^(Type|Decides|Status|Resolution):\s*(.*?)\s*$", ln)):
            tickets[cur][f.group(1)] = f.group(2)
    for tid, f in tickets.items():
        gone = [k for k in TICKET_FIELDS if not f.get(k)]
        if gone:
            raise Refused(f"ticket {tid} has no {', '.join(gone)}")
        if f["Type"] not in TICKET_TYPES:
            raise Refused(f"ticket {tid}: type {f['Type']!r} isn't one of {sorted(TICKET_TYPES)}")
        if f["Status"] not in TICKET_STATUSES:
            raise Refused(f"ticket {tid}: status {f['Status']!r} isn't one of {sorted(TICKET_STATUSES)}")
        if f["Status"] == "resolved":
            if not f.get("Resolution"):
                raise Refused(f"ticket {tid} is resolved with no Resolution")
            if f["Type"] == "grilling" and not SETTLED_BY.search(f["Resolution"]):
                raise Refused(f"grilling ticket {tid}'s Resolution names neither a council line nor Dorian (GO-027 route)")
            if tid not in decisions:
                raise Refused(f"ticket {tid} is resolved but has no Decisions so far line")
    for tid in decisions:
        if tickets.get(tid, {}).get("Status") != "resolved":
            raise Refused(f"Decisions so far names {tid}, which isn't a resolved ticket")
    return {"decisions": decisions, "fog": fog, "tickets": tickets}


def cmd_map(goal_dir):
    """GO-028.3: exit 0 when no ticket is open, 3 when one is, listing the open tickets. Writes nothing."""
    p = Path(goal_dir) / "MAP.md"
    if not p.is_file():
        raise Refused(f"no MAP.md in {goal_dir}")
    m = parse_map(p.read_text())
    t = m["tickets"]
    count = {s: sum(1 for f in t.values() if f["Status"] == s) for s in TICKET_STATUSES}
    print(json.dumps({"open": [k for k, f in t.items() if f["Status"] == "open"], "resolved": count["resolved"],
                      "invalid": count["invalid"], "fog": len(m["fog"])}))
    return 3 if count["open"] else 0


# ---------- GO-030: the intake, a goal settled before building starts ----------
# Grilling idea from Matt Pocock's grill-with-docs skill (github.com/mattpocock/skills, skills/engineering/grill-with-docs); no text copied.
INTAKE_SECTIONS = ("Grill", "Swimlane", "Dorian's entries")
LANES = ("Dorian", "Lead", "Helpers", "Council", "GitHub/CI")
ENTRY_KINDS = {"secret", "sign-in", "permission", "ruleset", "merge"}
ENTRY_STATUSES = {"done", "pre-approved", "clear", "waiting"}
GRILL = re.compile(r"^-\s+(Q\d+):\s*(.+?)\s+Answer:\s*(.+)\((.+)\)\s*$")
WHERE = re.compile(r"\bDESIGN\.md\b|\bDR-\d+\b|\bGOAL\.md\b|\bPLAN\.md\b")
ENTRY = re.compile(r"^-\s+(E\d+)\s+\(([\w-]+)\):\s*(.+?)\s*$")
CHECKED = re.compile(r"Checked:\s*`([^`]+)`\s+returned\s+(\S.*?)\.\s+Status:\s*([\w-]+)\.?\s*$")


def cmd_intake(goal_dir):
    """GO-030.3: exit 0 when the intake is settled, 3 when an entry waits on Dorian (ids listed), printing the counts.
    Writes nothing.
    ponytail: the swimlane is checked for its five lanes, not its edges; nothing reads the picture's flow."""
    g = Path(goal_dir)
    p = g / "INTAKE.md"
    if not p.is_file():
        raise Refused(f"no INTAKE.md in {goal_dir}")
    secs = gb.sections(p.read_text())
    order = [s for s in secs if s in INTAKE_SECTIONS]
    missing = [s for s in INTAKE_SECTIONS if s not in secs]
    if missing or order != list(INTAKE_SECTIONS):
        raise Refused(f"INTAKE.md needs the sections {', '.join(INTAKE_SECTIONS)} in that order (missing {missing or 'none'})")

    grill, seen = 0, set()
    rows = [ln.strip() for ln in secs["Grill"].splitlines() if ln.strip()]
    if not (len(rows) == 1 and re.match(r"^-\s+none:\s*\S", rows[0])):
        for ln in rows:
            m = GRILL.match(ln)
            if not m:
                raise Refused(f"Grill: {ln!r} isn't `- Q<n>: <question> Answer: <answer> (<who>, <where>)`")
            qid, who = m.group(1), m.group(4)
            if qid in seen:
                raise Refused(f"Grill: {qid} is used twice")
            seen.add(qid)
            if not SETTLED_BY.search(who):
                raise Refused(f"Grill: {qid} names neither a council line nor Dorian as who settled it")
            if not WHERE.search(who):
                raise Refused(f"Grill: {qid} doesn't say where the answer went (DESIGN.md, DR-<n>, GOAL.md or PLAN.md)")
            grill += 1

    block = re.search(r"```mermaid\s*\n(.*?)```", secs["Swimlane"], re.S)
    if not block:
        raise Refused("Swimlane has no ```mermaid block")
    chart = block.group(1)
    if not re.match(r"\s*flowchart\b", chart):
        raise Refused("Swimlane's mermaid block isn't a flowchart")
    titles = set()
    for ln in chart.splitlines():                # review 2u0_valc F2: a lane is one subgraph titled with its name
        m = re.match(r'\s*subgraph\s+(\S+?)(?:\s*\[\s*"?(.*?)"?\s*\])?\s*$', ln)
        if m:
            titles.add((m.group(2) or m.group(1)).strip().lower())
    gone = [lane for lane in LANES if lane.lower() not in titles]
    if gone:
        raise Refused(f"Swimlane has no subgraph for {', '.join(gone)}")

    entries, status, kinds, secrets, waiting, stops = {}, {}, set(), "", [], []
    for ln in filter(str.strip, secs["Dorian's entries"].splitlines()):
        m = ENTRY.match(ln.strip())
        if not m:
            raise Refused(f"Dorian's entries: {ln.strip()!r} isn't `- E<n> (<kind>): <what>. Checked: ...`")
        eid, kind, rest = m.groups()
        if eid in entries:
            raise Refused(f"Dorian's entries: {eid} is used twice")
        if kind not in ENTRY_KINDS:
            raise Refused(f"Dorian's entries: {eid}'s kind {kind!r} isn't one of {sorted(ENTRY_KINDS)}")
        c = CHECKED.search(rest)
        if not c or not c.group(1).strip():          # review 2u0_valc F1: a blank command is no command
            raise Refused(f"Dorian's entries: {eid} is unchecked: it needs Checked: `<command>` returned <result>. Status: <status>.")
        if c.group(3) not in ENTRY_STATUSES:
            raise Refused(f"Dorian's entries: {eid}'s status {c.group(3)!r} isn't one of {sorted(ENTRY_STATUSES)}")
        if c.group(3) == "pre-approved" and kind != "merge":
            raise Refused(f"Dorian's entries: {eid} is a {kind} entry marked pre-approved; only a merge entry may be, "
                          "the rest are done or clear before approval")
        if kind == "merge" and c.group(3) in ("pre-approved", "waiting") and re.search(r"\bmigrat|\bdelet", rest, re.I) \
                and not STOP_TAG.search(rest.split(" Checked:", 1)[0]):
            raise Refused(f"Dorian's entries: {eid} asks for a merge his approval of the goal already covers (GA-014); drop it, "
                          f"or end what it asks with his own call, `Stop: <{'|'.join(STOP_REASONS)}>`")
        entries[eid] = kind
        asks = rest.split(" Checked:", 1)[0].strip()
        if kind == "merge" and STOP_TAG.search(asks):
            stops.append(f"{eid} ({kind}): {asks}")
        if c.group(3) == "waiting":
            waiting.append(eid)
        kinds.add(kind)
        status[c.group(3)] = status.get(c.group(3), 0) + 1
        if kind == "secret":
            secrets += " " + rest
    need = [k for k in ("permission", "ruleset") if k not in kinds]
    if need:
        raise Refused(f"Dorian's entries: no {' or '.join(need)} entry; read it live and record it, status clear if nothing's needed")
    holdout = goal_checks.secret_name(Path(goal_dir).resolve().name)
    if not re.search(rf"\b{re.escape(holdout)}\b", secrets):
        raise Refused(f"Dorian's entries: no secret entry names {holdout}, the goal's holdout secret")
    if (g / "GOAL.md").is_file() and not same_outcome_as_root(g.resolve()):
        refuse_no_gain((g / "GOAL.md").read_text())
    stops += (refuse_extra_stops((g / "GOAL.md").read_text(), (g / "PLAN.md").read_text())
              if (g / "PLAN.md").is_file() and (g / "GOAL.md").is_file() else [])
    print(json.dumps({"grill": grill, "entries": len(entries), "status": dict(sorted(status.items())), "waiting": waiting,
                      **({"stops": stops} if stops else {})}))
    return 3 if waiting else 0


def main(argv):
    if argv[:1] == ["brief-check"] and len(argv) in (2, 4) and (len(argv) == 2 or argv[2] in ("--dorian", "--council")):
        try:
            data = json.loads(Path(argv[3]).read_text()) if len(argv) == 4 else None
            kw = {"council": data} if len(argv) == 4 and argv[2] == "--council" else {"dorian": data}
            print(json.dumps(cmd_brief_check(argv[1], **kw), indent=1))
            return 0
        except Refused as e:
            print(f"REFUSED: {e}")
            return 1
    if argv[:1] == ["map"] and len(argv) == 2:
        try:
            return cmd_map(argv[1])
        except Refused as e:
            print(e.code, file=sys.stderr)
            return 1
    if argv[:1] == ["intake"] and len(argv) == 2:
        try:
            return cmd_intake(argv[1])
        except Refused as e:
            print(e.code, file=sys.stderr)
            return 1
    if argv[:1] == ["successor"]:
        print("successor goals are retired (XE-049.6): draft the next goal with Dorian and open it for his approval",
              file=sys.stderr)
        return 1
    if len(argv) != 2 or argv[0] not in ("tests", "holdout", "read"):
        print(__doc__, file=sys.stderr)
        return 2
    return {"tests": cmd_tests, "holdout": cmd_holdout, "read": cmd_read}[argv[0]](argv[1])


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
