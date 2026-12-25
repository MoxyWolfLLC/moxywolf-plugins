"""GO-005 criteria 4 and 5: the ledger a goal run acts under, and what its pushes, pull requests and
merges would set off.

The ledger is attention, not containment (DESIGN.md, Constraints): it's written by the agent it
governs, so a refusal here sends an action to Dorian, and GitHub's rulesets and the app's
permissions are what actually hold. The trigger check reads the workflows on main and the
deployment environments GitHub reports; a deployment wired up somewhere GitHub doesn't report it
(an app that deploys on push without an environment) is outside what it can see.
"""
import functools
import hashlib
import importlib.util
import json
import re
import subprocess
from collections import Counter
from pathlib import Path

import goal_brief as gb
import goal_envelope as ge
import governance as gov

# The goal checks are the same three files in every governed repository, plus goal-pr.yml, the
# trigger they run on (GO-029), so all four are pinned here.
# The repository's own checks (its `tests` workflow and anything else that runs on a push or pull
# request) differ per repository, so they're pinned in PIN_FILE on that repository's main, a
# CODEOWNERS path (GO-005.5 as amended 2026-10-05). A file name proves nothing about what a workflow
# does: a changed check is a new workflow until its pin moves with it, in a change Dorian approves,
# and test_goal_guard fails CI while a pin and its workflow disagree.
GOAL_WORKFLOWS = {
    "goal-envelope.yml": "077e566f0a6464ea9f32626941ec92e1c39641072425e2127ab6eb4eb8178176",
    "goal-tests.yml": "a7512f0c29c34c8db1eeff7a46de5860830da201d25292c76dbd45ce5fc8163a",
    "goal-holdout.yml": "c3c10ba827bb774f5d0185ee96e1a4a2e6997735097691772d2c71c893e0931f",
    "goal-pr.yml": "a98daaac5ac46434c6e68e3a134d1b610fcbfeba30d470ffb6302a03427fd3ac",
}
PIN_FILE = ".github/goal-checks.json"
TRIGGER = "goal-pr.yml"   # GO-029: pinned like a check, but it posts no check of its own
SHA256 = re.compile(r"[0-9a-f]{64}")


def own_pins(text):
    """The repository's own pins from PIN_FILE's text, `{"checks": {"tests.yml": "<sha256>"}}`. Raises
    ValueError, naming the defect, for a file that doesn't parse, pins a goal check, pins anything but
    a workflow file name to a lowercase sha256, or doesn't pin tests.yml, the `tests` check."""
    try:
        own = json.loads(text)["checks"]
    except (ValueError, KeyError, TypeError) as e:
        raise ValueError(f"{PIN_FILE} doesn't parse as {{\"checks\": {{...}}}}: {e}")
    if not isinstance(own, dict):
        raise ValueError(f"{PIN_FILE}: checks must be an object")
    bad = [k for k, v in own.items() if k in GOAL_WORKFLOWS or not re.fullmatch(r"[\w.-]+\.ya?ml", str(k))
           or not isinstance(v, str) or not SHA256.fullmatch(v)]
    if bad:
        raise ValueError(f"{PIN_FILE} pins {bad}: each must be a workflow file other than a goal check, "
                         "pinned to a lowercase sha256")
    if "tests.yml" not in own:
        raise ValueError(f"{PIN_FILE} doesn't pin tests.yml, the workflow behind the required `tests` check")
    return own


def checks(repo, ref):
    """{workflow file: sha256} of every check a goal may set off on ref: the goal checks pinned above
    and the repository's own checks pinned in PIN_FILE (own_pins). Raises ValueError for a defective
    pin file. No pin file pins no own checks, so the repository's workflows each read as unpinned."""
    text = ge.at(repo, ref, PIN_FILE)
    return {**(own_pins(text) if text is not None else {}), **GOAL_WORKFLOWS}


CHECK_ENVS = {"goal-holdout"}
# XE-059: a workflow is set off by a goal only through one of these events in its top-level `on:`
# block (on_events); the same words in a comment, a job name or a step don't count.
TRIGGERS = {"push", "pull_request", "pull_request_target", "workflow_run", "merge_group"}
UNREADABLE_ON = "an unreadable on: block"
ENV_USE = re.compile(r"^\s*environment:\s*(?:\n\s*name:\s*)?['\"]?([\w.-]+)", re.M)
# Hosts each reviewer reaches: AI Gateway for the aigateway transport, the vendor for a CLI.
CLI_HOSTS = {"gpt": ["api.openai.com", "chatgpt.com"], "claude": ["api.anthropic.com"],
             "gemini": ["generativelanguage.googleapis.com"]}


class Refused(Exception):
    pass


# --- criterion 4: the goal ledger ---------------------------------------------------------

def reviewers(builder):
    """[(tool, model, family, hosts)] for every configured reviewer outside the builder's family."""
    import peer_review
    import goal_calls
    fam = goal_calls.family(builder)
    out = []
    for name, cfg in peer_review.REVIEWERS.items():
        if cfg["family"] == fam:
            continue
        hosts = ["ai-gateway.vercel.sh"] if cfg["transport"] == "aigateway" else CLI_HOSTS.get(cfg["family"], [])
        out.append((name, cfg["model"], cfg["family"], hosts))
    return out


def open_ledger(path, goal_id, pr, builder):
    """The grants a run of goal_id acts under. merge is never granted: it's ONE_SHOT_ONLY, and an
    item merge into goal/<id> rests on DR-113 (merge_allowed), not on the ledger."""
    who = f"Dorian, approving goal {goal_id} in PR #{pr}"
    rows = [("vcs.push", f"goal/{goal_id}", "project"), ("vcs.push", "build/*", "project"),
            ("pr.open", f"goal/{goal_id}<-*", "project"), ("pr.open", f"main<-goal/{goal_id}", "once")]
    for tool, model, _, hosts in reviewers(builder):
        rows += [("review.send_code", tool, "project"), ("external.model_call", model, "project")]
        rows += [("net.connect", h, "project") for h in hosts]
    Path(path).unlink(missing_ok=True)
    return [gov.grant(path, k, r, who, scope=s) for k, r, s in rows]


def granted(path, klass, resource, spent):
    """The grant row for this action, or Refused naming it as Dorian's. A once grant is spent by
    using it: the caller records the returned row's id in `spent`."""
    if klass == "merge":
        raise Refused("merge is never granted by the goal ledger (ONE_SHOT_ONLY); an item merge into the "
                      "goal branch goes through merge_allowed")
    if klass == "net.connect":
        try:
            gov.check_egress({"data_use": {"destinations": []}}, [resource], ledger=path)
        except gov.MissingGrantError as e:
            raise Refused(f"{e}; that's Dorian's call")
        return gov.resolve(path, klass, gov.destination_host(resource))
    if klass not in gov.GRANT_CLASSES:
        raise Refused(f"unknown action class {klass}")
    row = gov.resolve(path, klass, resource, consume=spent)
    if not row:
        raise Refused(f"the goal ledger doesn't grant {klass} on {resource}; that's Dorian's call")
    return row


MERGE_CHECKS = ("tests", "goal-envelope", "goal-tests")


GOAL_CHECKS = ("goal-envelope", "goal-tests")


def latest_checks(check_runs):
    """{name: (conclusion, external_id)} from GitHub's check runs for one commit, the newest run of
    each name; a run still going reads as its status."""
    out = {}
    for run in sorted(check_runs, key=lambda r: r["id"]):
        state = run.get("conclusion") if run.get("status") == "completed" else run.get("status")
        out[run["name"]] = (state, run.get("external_id"))
    return out


def merge_allowed(branch, target, head, review, checks, pr):
    """DR-113 for an item: into the goal branch only, pinned to head, after a clean cross-vendor
    review at that head with coverage checked and the checks green at that head. `review` is the
    review's state.json; `checks` is latest_checks for head; `pr` is the pull request as GitHub has
    it now ({number, head, base_ref, base}). The goal checks count only when their newest run was
    reached for this pull request into the goal branch at its current base, so a 'not a goal pull
    request' pass, another pull request's pass or one from before a retarget doesn't."""
    if target != branch:
        raise Refused(f"an item merges into {branch}, not {target}; the merge into main is the goal pull "
                      f"request's, after propose (GO-011.2)")
    reviewed_merge_allowed(target, head, review, checks, pr)


def reviewed_merge_allowed(target, head, review, checks, pr):
    """DR-113's conditions for one pull request into `target`, pinned to `head`: a clean cross-vendor
    review whose last head is `head` with coverage checked, and the checks green at that head for this
    pull request. Shared by the item gate (into the goal branch) and the companion gate (GO-012.2: the
    declared release companion's own pull request into main, which is not the goal pull request and
    so not release_relationship's)."""
    problems = [m for ok, m in [
        (review.get("outcome") in {"no_blocking_findings", "fixes_verified"},
         f"the review ended {review.get('outcome')}, not clean"),
        (review.get("coverage_checked") is True and review.get("coverage_status") == "covered"
         and not review.get("coverage_overridden"), "the review's coverage wasn't checked and covered"),
        (any(head in hs for hs in (review.get("heads") or [])[-1:]), f"the review's last head isn't {head[:12]}"),
    ] if not ok]
    problems += checks_green(target, head, checks, pr)
    if problems:
        raise Refused("; ".join(problems))


def checks_green(target, head, checks, pr):
    """Problems with the pull request and its checks at head: it must be at head into target, with
    tests, goal-envelope and goal-tests green, the goal checks reached for this pull request at its
    current base."""
    import goal_checks
    problems = []
    if (pr.get("head"), pr.get("base_ref")) != (head, target):
        problems.append(f"PR #{pr.get('number')} is at {str(pr.get('head'))[:12]} into {pr.get('base_ref')}, "
                        f"not {head[:12]} into {target}")
    problems += [f"{c} at {head[:12]} is {(checks.get(c) or ('missing',))[0] or 'missing'}, not success"
                 for c in MERGE_CHECKS if (checks.get(c) or (None,))[0] != "success"]
    bound = goal_checks.provenance({"pr": pr.get("number"), "base_ref": target, "base": pr.get("base")})
    problems += [f"{c} at {head[:12]} was reached for {(checks.get(c) or (None, None))[1] or 'nothing named'}, not {bound}"
                 for c in GOAL_CHECKS if checks.get(c) and checks[c][0] == "success" and checks[c][1] != bound]
    return problems


FINAL_CHECKS = ("goal-holdout",)


def release_relationship(state, head, pr, pinned, scope_problems=()):
    """GO-012.3: the ONE home of the relationship between a goal pull request's merged head and its
    whole-goal review. The pull request is the run's recorded goal pull request; its head is the
    finalized head the run recorded (the tested head plus the run record); the review is pinned to
    the tested head without its holdout (`pinned`, goal_run.final_review_pinned's reading) and covers
    the whole goal (`scope_problems`, goal_run.final_review_scope's, empty when it does). Both are
    passed in because this module can't import goal_run. Every caller that decides a merge, plans a
    delivery, records a release or ends a run reads this and keeps no comparison of its own."""
    final_pr, finalized = state.get("final_pr"), state.get("finalized_head")
    tested = (state.get("results") or [{}])[-1].get("head")
    number = (pr or {}).get("number")
    problems = [m for ok, m in [
        (final_pr is not None and number == final_pr, f"#{number} isn't the recorded goal pull request #{final_pr}"),
        (finalized is not None and head == finalized, f"{str(head)[:12]} isn't the recorded goal head {str(finalized)[:12]}"),
        (bool(pinned), f"the review isn't pinned to the tested head {str(tested)[:12]} without its holdout"),
    ] if not ok] + list(scope_problems)
    return {"ok": not problems, "finalized_head": finalized, "tested_head": tested, "pr": final_pr, "problems": problems}


# --- GA-014: the approval of a goal is the instruction to merge it ------------------------------

PRODUCTION_LINE = re.compile(r"^production:\s*no production deployment\b.*\bdatabase\b", re.I)
# What may sit in a migration that opens on the goal's approval: statements that add things or change a rule,
# and never change or remove a value already stored. Anything else, and anything this can't read, stays closed (review F1, F2).
# Postgres takes every character past ASCII as part of a name, so `x\u00a0$$` starts no string.
SQL_TOKENS = re.compile(r"""(--[^\n\r]*|/\*(?:(?!/\*).)*?\*/)|('(?:[^']|'')*'|(?<![\w$\x80-\U0010ffff])(\$(?:[A-Za-z_]\w*)?\$).*?\3)
                            |"((?:[^"]|"")*)"|(?<![\w$\x80-\U0010ffff])[eE]'""", re.S | re.X)
_NAME, _IF = r"[\w.]+", r"(?:if (?:not )?exists )?"
ADDITIVE = re.compile("|".join((
    r"begin|commit", r"set (?:local )?(?:lock|statement)_timeout (?:=|to) .+",
    rf"create schema {_IF}{_NAME}", rf"create extension {_IF}{_NAME}(?: with)?(?: schema {_NAME})?",
    rf"create type {_NAME} as (?:enum )?\(\)", rf"alter type {_NAME} add value .+", rf"create sequence .+",
    r"create (?:unlogged )?table (?!.*\b(?:as|partition of)\b).+", r"create (?:or replace )?(?:function|procedure|view|(?:constraint )?trigger) (?!\S*pg_catalog).+",
    r"create policy .+", r"comment on .+", r"grant .+", r"revoke .+", r"alter default privileges .+",
    rf"alter publication {_NAME} add table .+", r"drop (?:policy|trigger|function|procedure|index|view) (?!.*\bcascade\b).+")))
ALTERS = re.compile(rf"alter table {_IF}(?:only )?{_NAME} (.+)")
ALTER_ACTION = re.compile("|".join((
    r"add .+", r"(?:enable|force) row level security", rf"drop constraint {_IF}{_NAME}",
    rf"alter (?:column )?{_NAME} (?:set default .+|drop default|set not null|drop not null)")))
INDEXES = re.compile(rf"create (?:unique )?index (?:concurrently )?{_IF}(?:{_NAME} )?on (?:only )?{_NAME}(?: using {_NAME})? ?(\(.+)")
# Postgres's reserved words that may stand before a parenthesis where it works an expression out on rows already
# stored. No function can have one of these names, so nothing there runs a function of the repository's own.
RESERVED = frozenset("""check unique references constraint using with where and or not in any all array then else when on default distinct
    null varchar character char bit numeric decimal float time timestamp interval""".split())
MIGRATION_FILE = re.compile(r"(?:.*/)?supabase/migrations/[^/]+\.sql")   # Postgres, whose text `erases` reads
DELETES_LINE = re.compile(r"^\s*[-*]\s+Deletes:\s*(`[^`]+`(?:\s*,\s*`[^`]+`)*)\.?\s*$", re.M)


# GA-014: how a PLAN.md line says it waits on Dorian for one of Dorian's own calls. goal_new.py refuses any other wait.
STOP_REASONS = ("production", "erase", "spend", "protected", "goal-change", "acceptance", "behavior")
STOP_TAG = re.compile(r"\bStop:\s*(?:(" + "|".join(STOP_REASONS) + r")\b|his words\s+[\"\u201c][^\"\u201d]+[\"\u201d])\s*\.?\s*$", re.I)
MERGES = re.compile(r"\b(?:merg|migrat|delet|stage|main\b)", re.I)


def plan_holds(plan):
    """The approved plan's `Stop:` lines that keep a goal's closed merges for Dorian: Dorian's quoted words, one
    that isn't well formed, and a reason on a line about merging. `acceptance` and `behavior` say what Dorian
    does with the finished goal. A line can't say which pull request it means, so it holds each closed one."""
    out = []
    for line in (ln.strip() for ln in plan.splitlines()):
        if re.search(r"\bStop:", line, re.I):
            m = STOP_TAG.search(line)
            reason = (m.group(1) or "").lower() if m else ""
            if not reason or (reason not in ("acceptance", "behavior") and MERGES.search(line[:m.start()])):
                out.append(line)
    return out


def deletes_named(plan):
    """The paths or globs an approved PLAN.md says it deletes: a `- Deletes: `path`, `path`` criterion
    that holds nothing else. goal_new.py refuses a plan with a malformed one."""
    return [g for line in DELETES_LINE.findall(plan) for g in re.findall(r"`([^`]+)`", line)]


def production_untouched(brief):
    """Whether the approved brief says, among its Non-goals, `production: no production deployment,
    database, ...`. Silence isn't a yes: what a host does with a merge isn't on GitHub to read."""
    return any(PRODUCTION_LINE.match(x) for x in gb.bullet_lines("Non-goals", gb.sections(brief).get("Non-goals", ""), []))


def erases(sql):
    """The first statement of a migration that may erase stored data, or None when each one is on the short
    list of those that can't. ponytail: a reader of statements, not a SQL parser, so what it can't read asks;
    an operator, cast or trigger already in the database that runs code isn't seen."""
    def outer(s):                                        # without what's in parentheses, which can't be its own words
        before = None
        while s != before:
            before, s = s, re.sub(r"\([^()]*\)", "\x00", s)
        return " ".join(s.replace("\x00", " () ").split())
    def token(m):                                        # what's kept here is refused below
        comment, string, dollar, name = m.groups()
        if comment:
            return "/*" if re.match(r"/\*M?!", comment) else " "         # MySQL runs what's inside these
        if string:
            return "\\" if "\\'" in string and not dollar else " _text_ "   # anywhere else a backslash can't move the string's end
        if name and "\\" in name:
            return "\\"
        return m.group(0) if name is None else " _q_" + re.sub(r"\W", "_", name, flags=re.A) + " "     # an escape string keeps its quote
    text = SQL_TOKENS.sub(token, sql)
    if odd := re.search(r"""['"$\\]|/\*|\*/|\b[uU]&|[^\x00-\x7f]""", text):   # Postgres and Python disagree on what other letters are
        return f"text it can't read, at {odd.group(0)}"
    for part in text.split(";"):
        whole = re.sub(r"\s*\.\s*", ".", " ".join(part.lower().split()))
        flat = outer(whole)
        if not flat or ADDITIVE.fullmatch(flat):
            continue
        alter, index = ALTERS.fullmatch(flat), INDEXES.fullmatch(whole)
        if index or alter and all(ALTER_ACTION.fullmatch(a.strip()) for a in alter.group(1).split(",")):
            rows = re.sub(rf"\breferences {_NAME}|:: ?{_NAME}", "references", index.group(1) if index else whole)
            rows = re.sub(r"\b(?:primary|foreign) key\b|(?<=\) )include\b|\bas identity\b|\bcharacter varying\b", "unique", rows)
            rows = re.sub(r"(?<![\w.])(?:now|gen_random_uuid) ?\(\)", "null", rows)    # with nothing passed, the name finds Postgres's own
            dotted = r"[^\W\d]\w*\.\w|\)\."              # `t.f` can call f(t)
            if set(re.findall(r"([\w.]+) ?\(", rows)) <= RESERVED and len(re.findall(dotted, rows)) == (0 if index else len(re.findall(dotted, outer(rows)))):
                continue
        return whole[:80]
    return None


def asked_of(f):
    """The question a review answers for migration or workflow `f`, as one of its packet's acceptance criteria."""
    import peer_review
    return f"{f} {peer_review.KEEPS_RIGHTS if is_workflow(f) else peer_review.KEEPS_DATA}"


# GA-015: what a workflow may not gain on an approval. A new secret's name may appear; a permission, a runner of our
# own, or an event that runs with this repository's rights on someone else's change may not. An anchor, an alias, a
# tag, an escape or a line that runs on inside double quotes can hide any of them, and a runner's label is ours unless
# it's one GitHub lists or an expression, alone.
# ponytail: GitHub's list as its docs gave it on 2026-12-24 (supported-github-runners, larger-runners-table); a label
# it adds later is refused until it's added here.
HOSTED = r"""(?:ubuntu-(?:latest|slim|(?:22|24|26)\.04(?:-arm)?)|windows-(?:latest|2022|2025(?:-vs2026)?|11(?:-vs2026)?-arm)|xcode-27-xlarge|macos-(?:latest(?:-x?large)?|(?:15|26)(?:-(?:intel|x?large))?))"""
# The ways one runner of GitHub's may be written: a label or an expression, quoted or not, alone, in [ ], or as the one
# item of a list, with a new key or nothing after it. Any other text is a runner of ours.
_LABEL = r"""(?P<q>["']?)(?:\$\{\{(?:(?!\}\}).)*\}\}|""" + HOSTED + r""")(?P=q)"""
GITHUBS = (r"""(?:[ \t]*\[[ \t]*""" + _LABEL.replace("q>", "q1>").replace("=q", "=q1") + r"""[ \t]*\]|(?:[ \t]+|\s*\n[ \t]+(?:-[ \t]+)?)""" + _LABEL
            + r""")[ \t]*(?:\Z|\n\s*(?:\Z|["']?[\w-]+["']?\s*:(?:\s|$)))""")
RIGHTS = re.compile(r"""[\w-]+["']?\s*:\s*(?:[|>][-+\d]*\s+)?["']?(?i:write)(?:-all)?\b|\bpull_request_target\b|\bworkflow_run\b|\bself-hosted\b
                        |[\w<-]+["']?\s*:\s+[&*!]\S*
                        |\bruns-on["']?\s*:(?!""" + GITHUBS + r""")\s*[^\n]*
                        |\bsecrets\b(?!\s*\.\s*\w|["']?\s*:\s*(?:$|[#{]))|\\(?:x|u|U)[0-9a-fA-F]{2}|!![a-z]+
                        |^[^"\n]*(?:"[^"\n]*"[^"\n]*)*"[^"\n]*\\$""", re.X | re.M)
LIVE = re.compile(r"\b(?:environment|env|target|name)\b[\s\"':=|>+\-\d]*prod(?:uction)?\b|--prod\b|\bdeploy|\bdb push\b|\bpublish\b", re.I)


def is_workflow(f):
    return "/.github/workflows/" in f"/{f}".casefold()


def _access(text):
    """Every line of a workflow that RIGHTS finds something in, by the keys it sits under. A job that sets no
    `permissions` of its own holds the top-level ones. Refused when the jobs aren't one block each."""
    under, stack, at, own, jobs = [], [], 0, set(), set()
    for ln in text.splitlines():
        m = re.match(r"""((?:\s|-\s)*)["']?([\w-]+)["']?\s*:(?=\s|$)""", ln)
        if m:
            stack = [s for s in stack if s[0] < len(m[1])] + [(len(m[1]), m[2])]
        keys = tuple(k for _, k in stack)
        if ln[:1] in ("{", "?"):
            raise Refused("its keys aren't one to a line, so what each part may do can't be read")
        if keys[:1] == ("jobs",) and ln.strip() and not ln.lstrip().startswith("#"):
            if len(keys) < 3 and not (m and ln.rstrip().endswith(":")):
                raise Refused("its jobs aren't written as one block each, so what each may do can't be read")
            jobs |= {keys[1]} if len(keys) > 1 else set()
            own |= {keys[1]} if keys[2:] == ("permissions",) else set()
        under.append((at, keys))
        at += len(ln) + 1
    found = Counter()
    for m in RIGHTS.finditer(text):
        keys = [k for start, k in under if start <= m.start()][-1]
        a, z = text.rfind("\n", 0, m.start()) + 1, text.find("\n", m.end())
        z = len(text) if z < 0 else z
        if m[0].startswith("runs-on"):                   # its labels may be on the lines below
            indent = re.match(r"[ \t]*", text[a:])[0]
            z = m.end() + re.match(rf"[^\n]*(?:\n(?:[ \t]*$|{indent}(?:[ \t]|-\s)[^\n]*))*", text[m.end():], re.M).end()
        found[keys, " ".join(text[a:z].split())] += 1
    for (keys, line), n in list(found.items()):
        if keys[0:1] == ("permissions",):
            found.update({(("jobs", j) + keys, line): n for j in jobs - own})
    return found


def workflow_problem(path, fork, tip, f):
    """GA-015: why an approval can't open workflow `f`, from its text at the fork point and at `tip`, or None.
    ponytail: a reader of lines, not a YAML parser; the review answers `asked_of(f)` for what it can't see."""
    # a `#` after a quote may be inside it, so what follows is read, not dropped as a comment
    old, new = ("\n".join(ln if re.search(r"""["'].*\s#""", ln) else _code(ln) for ln in (ge.at(path, at, f) or "").splitlines()) for at in (fork, tip))
    try:
        gained = _access(new) - _access(old)
    except Refused as e:
        return f"{f} can't be judged: {e}, and access is the Release Owner's call"
    if gained:
        return f"{f} gains {', '.join(sorted({line for _, line in gained}))}, and access is the Release Owner's call"
    if new and not re.search(r"^permissions\s*:", new, re.M) and (not old or re.search(r"^permissions\s*:", old, re.M)):
        return f"{f} doesn't say what its runs may do in a top-level `permissions:`, and access is the Release Owner's call"
    if live := LIVE.search(new) or LIVE.search(old):
        return f"{f} may change what's live ({live.group(0)}), which is the Release Owner's call"
    return None


def migration_problem(path, tip, f):
    """Why the goal's approval can't open migration `f` at `tip`, from its text alone, or None."""
    text = ge.at(path, tip, f)
    if text is None:                                     # nothing left to read, and a database may already hold it
        return f"it removes the migration {f}, which is the Release Owner's call"
    if not MIGRATION_FILE.fullmatch(f) or ge.git(path, "ls-tree", tip, "--", f)[:6] not in ("100644", "100755"):
        return f"{f} isn't a regular .sql file in supabase/migrations/, the only kind the gate can read"
    found = erases(text)
    return f"{f} may erase stored data ({found}), which is the Release Owner's call" if found else None


def data_questions(repos, lane):
    """The criteria a review must carry for the migrations and workflows in it that an approval could open. One
    `erases` or `workflow_problem` refuses stays the Release Owner's whatever a reviewer says, so it isn't asked about."""
    files = {m["path"] for m in lane["matched"] if m["lane"] == "closed" and m.get("goal_opens") and not m.get("effect")}
    return [asked_of(f) for f in sorted(files) if any(
        (workflow_problem(r["path"], r["base"], r["head"], f) if is_workflow(f) else migration_problem(r["path"], r["head"], f)) is None for r in repos)]


def _pull_request(bad, name, pr, need, owner, heads):
    """The checks every approval makes of the pull request itself. False when it can't be judged further."""
    head = pr.get("head") or {}
    if str((head.get("repo") or {}).get("full_name")).casefold() != name.casefold():
        bad(f"the branch {head.get('ref')} isn't in {name}")
        return False
    if head.get("sha") not in heads:
        bad(f"PR #{pr.get('number')} is at {str(head.get('sha'))[:12]}, not the reviewed head")
    if str(owner or "").casefold() != gb.OWNER:
        bad(f"the review's Release Owner is {owner}, not {gb.OWNER}")
    reviews, page = [], 1
    while True:
        got = need(f"repos/{name}/pulls/{pr['number']}/reviews?per_page=100&page={page}")
        reviews += got
        if len(got) < 100:
            break
        page += 1
    his = [r["state"] for r in reviews if (r.get("user") or {}).get("login") == gb.OWNER
           and r["state"] in ("APPROVED", "CHANGES_REQUESTED", "DISMISSED")]
    if his and his[-1] == "CHANGES_REQUESTED":
        bad(f"{gb.OWNER} requested changes on PR #{pr['number']}")
    return True


def _range(bad, repo, pr, who):
    """(fork, tip, entries): the pull request's own range, once nothing in it is closed to `who`."""
    import peer_review
    tip = pr["head"]["sha"]
    fork = ge.git(repo["path"], "merge-base", pr["base"]["sha"], tip).strip()
    lane = peer_review.release_lane([{"path": repo["path"], "base": fork, "head": tip}])
    shut = sorted({m.get("effect") or m["path"] for m in lane["matched"] if not m.get("goal_opens")}) if lane["lane"] == "closed" else []
    if shut:
        bad(f"{who} doesn't open {', '.join(shut)}")
    return fork, tip, peer_review.diff_entries(ge.git(repo["path"], "diff", "--raw", "-z", f"{fork}..{tip}"))


def _opened(bad, repo, fork, tip, entries, criteria):
    """Judge each migration and workflow in the range by its text and by what the review was asked. Returns
    the migrations, whose way to production the caller judges."""
    import peer_review
    opens = json.loads(peer_review.LANE_TABLE_DEFAULT.read_text(encoding="utf-8"))["lanes"]["closed"]["goal_opens"]
    files = sorted({f for f, _, _ in entries if peer_review._closes(f, opens["paths"])})
    for f in files:
        problem = workflow_problem(repo["path"], fork, tip, f) if is_workflow(f) else migration_problem(repo["path"], tip, f)
        if problem:
            bad(problem)
        elif asked_of(f) not in criteria:
            bad(f"the review wasn't asked whether {f} " + ("changes what's live or what a run may do" if is_workflow(f) else "can erase stored data")
                + "; open a new review, which asks")
    return [f for f in files if not is_workflow(f)]


def goal_authority(repo, name, pr, get, owner, heads=None, criteria=(), backup=None):
    """GA-014: does the Release Owner's approval of a goal cover this goal pull request into main, whose
    lane is closed only by what a goal's approval opens (the lane table's `goal_opens`)? `repo` is
    {path, head}: the checkout and the head the review read. What's judged is the pull request's own range,
    from where it left main to its head, whatever range a caller holds. `pr` is the pull request as GitHub
    has it, `get` reads the API (None on a 404), `heads` are the heads the caller accepts for the pull
    request (the reviewed one, unless it knows better), and `criteria` are the acceptance criteria the
    passing review answered. `backup` is the checked backup a migration that may reach production needs (GA-015).
    Returns {ok, goal, problems, ...} with the
    approving review it stands on. Anything that can't be read is a problem, never a pass, and sets
    `unreadable`. It judges the authority alone: the review, its gates and the required checks are the
    callers' own, as in every other lane."""
    return _judged(_goal_authority, "the goal's approval", repo, name, pr, get, owner, heads, criteria, backup)


def _judged(judge, what, repo, name, pr, get, owner, heads, criteria, backup):
    out = {"ok": False, "goal": None, "problems": [], **({"backup": backup} if backup else {})}
    try:
        judge(out, repo, name, pr, get, owner, heads or {repo["head"]}, criteria, backup)
    except (Exception, SystemExit) as e:
        out["unreadable"] = True
        out["problems"].append(f"{what} couldn't be read: {type(e).__name__}: {e}")
    out["ok"] = not out["problems"]
    return out


# --- GA-015: the Release Owner's request for a piece of work covers merging it --------------------

NEEDS_BACKUP = "take a backup, check it with `check_ledger.py run`, and pass that run's id in --backup-check"
ASK_GATE = Path(__file__).resolve().parents[2] / "council" / "scripts" / "ask_gate.py"


def _gate():
    spec = importlib.util.spec_from_file_location("ask_gate", ASK_GATE)
    gate = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(gate)
    return gate


def approval_log():
    log = _gate().gate_log()
    if not log or not Path(log).is_file():
        raise Refused("there's no approval log here; set GSTACK_GATE_LOG to Projects/_gate-log/gate-decisions.jsonl")
    return Path(log)


def on_record(scope):
    """The Release Owner's standing line for `scope` in the private approval log, as where to find it: never
    its words, which a pull request or a handoff may publish. None when there's no line or a later one stops it."""
    try:
        hit = _gate().approval(scope, str(approval_log()), strict=True)
    except ValueError as e:
        raise Refused(str(e))
    return {"scope": scope, "line": hit["line"], "said_at": hit.get("requested_at")} if hit else None


def request_authority(repo, name, pr, get, owner, heads=None, criteria=(), backup=None, ran=False):
    """GA-015: goal_authority's question for a pull request that isn't a goal's: does the Release Owner's
    request for the work, on record for this pull request, cover merging it into main? The same answer shape,
    with `request` naming the line it stands on. `ran` says the check ledger holds a passing run at the head, for
    a repository whose tests don't run on GitHub."""
    judge = functools.partial(_request_authority, ran=ran)
    return _judged(judge, "the request for this work", repo, name, pr, get, owner, heads, criteria, backup)


def _request_authority(out, repo, name, pr, get, owner, heads, criteria, backup, ran):
    bad = out["problems"].append
    base = pr.get("base") or {}
    if base.get("ref") != "main":
        return bad(f"it goes into {base.get('ref')}, not main")

    def need(path):
        got = get(path)
        if got is None:
            raise Refused(f"GitHub has no {path}")
        return got
    if not _pull_request(bad, name, pr, need, owner, heads):
        return
    scope = f"{base['repo']['full_name']}#{pr['number']}"
    out["request"] = on_record(scope)
    if not out["request"]:
        bad(f"no request for this work is on record. If the Release Owner asked for it, record their words with "
            f"`ask_gate.py approve --scope {scope}`; if they didn't, ask")
    fork, tip, entries = _range(bad, repo, pr, "a request for the work")
    if _opened(bad, repo, fork, tip, entries, criteria) and not backup:
        said = (re.sub(r"^\s*[-*]\s+", "", ln) for ln in (ge.at(repo["path"], fork, "DESIGN.md") or "").splitlines())
        live = production_on_main(name, get)
        if live or not any(PRODUCTION_LINE.match(ln) for ln in said):
            bad((f"GitHub records a deployment of main to {live}" if live else
                 "DESIGN.md on main doesn't say `production: no production deployment, database, ...`")
                + f", so a migration may reach production: {NEEDS_BACKUP}")
    if pr.get("merged") is not True:                     # judged before the merge; afterwards the handoff has the answer
        got = need(f"repos/{name}/commits/{tip}/check-runs?per_page=100")
        runs = got["check_runs"]
        if got.get("total_count", len(runs)) > len(runs):
            raise Refused(f"{tip[:12]} has more check runs than one page")
        waiting = sorted({r["name"] for r in runs if r.get("status") != "completed"})
        failed = sorted({r["name"] for r in runs if r.get("status") == "completed" and r.get("conclusion") not in ("success", "neutral", "skipped")})
        if failed:
            bad(f"checks failed at the head: {', '.join(failed)}")
        if waiting:
            bad(f"checks are still running at the head: {', '.join(waiting)}; run release again when they finish")
        if not ran and not any(r.get("conclusion") == "success" for r in runs):
            bad("no check has passed at the head on GitHub or in the check ledger; run the tests there with `check_ledger.py run`")


def _goal_authority(out, repo, name, pr, get, owner, heads, criteria, backup):
    bad = out["problems"].append
    head, base = pr.get("head") or {}, pr.get("base") or {}
    ref = str(head.get("ref") or "")
    goal_id = ref[len("goal/"):] if ref.startswith("goal/") else ""
    if not ge.GOAL_ID.match(goal_id) or base.get("ref") != "main":
        return bad(f"{ref or 'the pull request'} into {base.get('ref')} isn't a goal branch into main")
    out["goal"] = goal_id

    def need(path):                                      # a 404 where GitHub must have an answer is unread, not empty
        got = get(path)
        if got is None:
            raise Refused(f"GitHub has no {path}")
        return got
    get = gb.believed(get, name)
    if not _pull_request(bad, name, pr, need, owner, heads):
        return
    fork, tip, entries = _range(bad, repo, pr, "a goal's approval")

    adding = gb._adding_pr(goal_id, name, get)
    if adding is None:
        return bad(f"no merged pull request into main adds goals/{goal_id}/, so there is no approval")
    record, errors = gb.verify(goal_id, adding, name, get)
    for e in errors:
        bad(e)
    out.update(approval_pr=record.get("approval_pr") or adding, approval_review=record.get("review_id"),
               approval_head=record.get("approval_head") or record.get("head"))

    def approved(f):                                     # at the approved head, which can't change after verify read it
        text = gb._decode(need(f"repos/{name}/contents/goals/{goal_id}/{f}?ref={record['head']}"))
        if not text.strip():
            raise Refused(f"goals/{goal_id}/{f} came back empty")
        return text
    brief, plan = approved("GOAL.md"), approved("PLAN.md")
    names = {e["name"] for e in need(f"repos/{name}/contents/goals?ref=main")}
    if get(f"repos/{name}/contents/goals/{goal_id}/HALT?ref=main") is not None:
        bad(f"goals/{goal_id}/HALT is on main")
    m = re.match(r"^(.+)-([1-9][0-9]*)$", goal_id)
    stem, n = (m.group(1), int(m.group(2))) if m and int(m.group(2)) > 1 else (goal_id, 1)
    later = sorted(x for x in names if re.fullmatch(re.escape(stem) + r"-[1-9][0-9]*", x) and int(x.rsplit("-", 1)[1]) > n)
    if later:
        bad(f"a later version of this goal is approved: {', '.join(later)}")
    if gb.base_branch(brief) != "main":
        bad(f"the goal's base branch is {gb.base_branch(brief)}, not main")
    for line in plan_holds(plan):
        bad(f"the approved plan keeps this merge for the Release Owner: {line[:200]!r}")

    allowed = [g.strip("`") for g in gb.bullet_lines("Allowed paths", gb.sections(brief).get("Allowed paths", ""), [])]
    allowed += [f"goal-runs/{goal_id}/{f}" for f in ("RESULT.md", "holdout.py")]   # what finalize adds (GO-003.7, GO-002.8)
    outside = sorted({f for f, _, _ in entries if not any(ge.path_in(g, f) for g in allowed)})
    if outside:
        bad(f"outside the goal's Allowed paths: {', '.join(outside[:5])}" + (f" and {len(outside) - 5} more" if len(outside) > 5 else ""))

    if _opened(bad, repo, fork, tip, entries, criteria):
        live = production_on_main(name, get)
        if not production_untouched(brief):
            if not backup:
                bad("the brief's Non-goals don't say `production: no production deployment, database, ...`, so a migration "
                    f"may reach production: {NEEDS_BACKUP}")
        elif live:                                       # the brief promised otherwise, and a backup doesn't change what he approved
            bad(f"GitHub records a deployment of main to {live}, so a migration may reach production, which the approved brief rules out")

    deleted = sorted({f for f, effects, _ in entries if "deletes_tracked_file" in effects})
    if deleted:
        named = deletes_named(plan)
        merged = need(f"repos/{name}/pulls/{adding}")["merge_commit_sha"]
        made = {}
        for f in deleted:
            if not any(ge.path_in(g, f) for g in named) and not _goals_own(repo["path"], name, goal_id, f, merged, fork, get, made):
                bad(f"it deletes {f}, which this goal didn't create and its PLAN.md doesn't name on a `Deletes:` line")


def _goals_own(path, name, goal_id, f, approved_at, fork, get, made):
    """Whether this goal put `f` on main: it wasn't there when the goal was approved, and every commit
    of main that touched it since came in through merged pull requests from goal/<id> alone. `made`
    caches the answer for each commit."""
    ge.git(path, "merge-base", "--is-ancestor", approved_at, fork)       # raises when main's history isn't here
    if ge.at(path, approved_at, f) is not None:
        return False
    commits = ge.git(path, "log", "--first-parent", "--format=%H", f"{approved_at}..{fork}", "--", f).split()
    for c in commits:
        if c not in made:
            into = [p["head"] for p in get(f"repos/{name}/commits/{c}/pulls") or []
                    if p.get("merged_at") and (p.get("base") or {}).get("ref") == "main"]
            made[c] = bool(into) and all(h.get("ref") == f"goal/{goal_id}" and
                                         str((h.get("repo") or {}).get("full_name")).casefold() == name.casefold() for h in into)
    return bool(commits) and all(made[c] for c in commits)


def production_on_main(name, get):
    """The environment, when GitHub records a deployment to a Production environment of a commit main
    holds; else None. It only contradicts a brief: an empty list proves nothing, because a host can
    deploy without telling GitHub, so production_untouched is needed as well."""
    deps, page = [], 1
    while True:
        got = get(f"repos/{name}/deployments?per_page=100&page={page}")
        if not isinstance(got, list):
            raise Refused(f"{name}'s deployments can't be read")
        deps += got
        if len(got) < 100:
            break
        page += 1
    seen = {}
    for d in deps:
        if str(d.get("environment") or "").lower().startswith("production"):
            seen.setdefault(d["sha"], d["environment"])
    for sha, env in seen.items():
        status = (get(f"repos/{name}/compare/{sha}...main") or {}).get("status")
        if status in ("ahead", "identical"):
            return env
        if status not in ("behind", "diverged"):         # no answer isn't "main doesn't hold it" (review F3)
            raise Refused(f"GitHub doesn't say whether main holds {sha[:12]}, deployed to {env}")
    return None


def closed_lane_instructed(review, pr, comments, authority=None):
    """GA-011: the whole-goal review decided its lane over main..goal head, so a goal that carries a
    migration (or any closed path or effect) is closed here, where its items' closed lanes were
    deferred. It merges as the bot only on a merge-instruction the agent posted on this pull request,
    quoting the review's Release Owner and covering this pull request. `comments` is the pull
    request's issue comments as GitHub has them; None means they couldn't be read. Returns the
    problem, or None when the lane isn't closed or an instruction covers it. GA-014: the goal's own
    approval is that instruction when `authority` (goal_authority's answer) is ok."""
    lane = (review.get("release_lane") or {}).get("lane")
    if lane != "closed" or (authority or {}).get("ok"):
        return None
    matched = "; ".join(m.get("effect") or m.get("path") or "?" for m in (review.get("release_lane") or {}).get("matched") or ())
    if comments is None:
        return f"the goal's lane is closed ({matched}) and the pull request's comments couldn't be read for a merge-instruction"
    import peer_review                                  # the one parser of the one producer (XE-008)
    owner = str(review.get("release_owner") or "").casefold()
    for c in comments:
        p = peer_review.parse_merge_instruction(c.get("body"))
        if (p and pr.get("number") in p["covers"] and owner and str(p.get("instructed_by", "")).casefold() == owner
                and (c.get("user") or {}).get("login") == peer_review.AGENT_LOGIN):
            return None
    return (f"the goal's lane is closed ({matched}): it merges into main only on {review.get('release_owner')}'s "
            f"merge-instruction on PR #{pr.get('number')} (GA-011)"
            + (f"; the goal's approval doesn't cover it: {'; '.join(authority['problems'])} (GA-014)" if authority else ""))


def final_merge_allowed(relation, review, checks, pr, comments=None, authority=None):
    """GO-011.2: the goal pull request into main merges as the bot when release_relationship holds
    (recorded goal pull request, finalized head, whole-goal review pinned to the tested head without
    its holdout), the review is clean with coverage covered, and tests, goal-envelope, goal-tests and
    goal-holdout are green at that head for this pull request into main. GA-011: a closed lane also
    needs the goal's approval to cover it (GA-014), or the Release Owner's merge-instruction on the
    pull request."""
    head = relation.get("finalized_head") or ""
    problems = list(relation.get("problems") or ())
    closed = closed_lane_instructed(review, pr, comments, authority)
    if closed:
        problems.append(closed)
    problems += [m for ok, m in [
        (review.get("outcome") in {"no_blocking_findings", "fixes_verified"},
         f"the review ended {review.get('outcome')}, not clean"),
        (review.get("coverage_checked") is True and review.get("coverage_status") == "covered"
         and not review.get("coverage_overridden"), "the review's coverage wasn't checked and covered"),
    ] if not ok]
    problems += checks_green("main", head, checks, pr)
    problems += [f"{c} at {head[:12]} is {(checks.get(c) or ('missing',))[0] or 'missing'}, not success"
                 for c in FINAL_CHECKS if (checks.get(c) or (None,))[0] != "success"]
    import goal_checks                                  # review F6: the holdout reached for this pull request
    bound = goal_checks.provenance({"pr": pr.get("number"), "base_ref": "main", "base": pr.get("base")})
    problems += [f"{c} at {head[:12]} was reached for {checks[c][1] or 'nothing named'}, not {bound}"
                 for c in FINAL_CHECKS if checks.get(c) and checks[c][0] == "success" and checks[c][1] != bound]
    if problems:
        raise Refused("; ".join(problems))


def sync_allowed(branch, target, head, checks, pr, changed):
    """GO-004.1: a sync pull request into the goal branch merges without a new review when it brings
    nothing but main: its head changes no file against main (`changed` is that diff's file list) and
    its checks are green. Its head is main's tip plus an empty commit, so its checks get a check suite
    of their own rather than joining main's push."""
    if target != branch:
        raise Refused(f"a sync merges into {branch}, not {target}")
    problems = [f"the sync's head changes {', '.join(changed)} against main"] if changed else []
    problems += checks_green(target, head, checks, pr)
    if problems:
        raise Refused("; ".join(problems))


# --- criterion 5: what a push, pull request or merge would set off --------------------------

def workflows(repo, ref):
    """{name: text} for every workflow file on ref."""
    out = subprocess.run(["git", "-C", str(repo), "ls-tree", "--name-only", f"{ref}:.github/workflows/"],
                         capture_output=True, text=True).stdout.split()
    return {n: ge.at(repo, ref, f".github/workflows/{n}") or "" for n in out if n.endswith((".yml", ".yaml"))}


MAIN_ONLY = ([["push:", "branches: [main]"]] + [["push:", f"branches: [{q}main{q}]"] for q in "'\""]
             + [["push:", "branches:", f"- {q}main{q}"] for q in ("", "'", '"')])


def _code(line):
    """A line without its comment (a `#` at the start or after a space)."""
    return "" if line.lstrip().startswith("#") else re.sub(r"\s+#.*$", "", line).rstrip()


def _word(tok):
    """A plain word (letters, digits, `_`, `-`), optionally quoted; None for anything else, `null` included."""
    m = re.fullmatch(r"""(["']?)([\w-]+)\1""", tok.strip())
    return m.group(2) if m and m.group(2) != "null" else None


def _split(body):
    """body split at the commas outside any [] or {} or quotes; None when the brackets or quotes
    don't balance (review F1: a quoted bracket must not shift the depth, and a guess is a fail-open)."""
    parts, depth, cur, quote = [], 0, "", ""
    for ch in body:
        if quote:
            if ch == "\\" and quote == '"':
                return None  # an escape could close or hide a quote: not read, so refused (review round 2 F1)
            quote = "" if ch == quote else quote
        elif ch in "\"'":
            quote = ch
        else:
            depth += ch in "[{"
            depth -= ch in "]}"
            if depth < 0:
                return None
            if ch == "," and depth == 0:
                parts.append(cur)
                cur = ""
                continue
        cur += ch
    return None if depth or quote else parts + [cur]


def _names(entries, key):
    """The word of each entry, or None when an entry or the list itself is no good (XE-059.1)."""
    words = [_word(key(e)) for e in entries] if entries else None
    return None if not words or None in words else set(words)


def on_events(text):
    """XE-059.1: the event names in a workflow's top-level `on:` block, or None when it can't be read.
    Reads `on: push`, `on: [a, b]`, `on: {a: .., b: ..}`, a block mapping and a block list; a name is a
    mapping key or a list entry, never a nested value. Anything else, an empty value included, is None,
    so the guard fails closed. ponytail: no YAML parser; multi-line flow forms and anchors read as None."""
    lines = text.splitlines()
    start = next((n for n, ln in enumerate(lines) if re.match(r"""(?:on|"on"|'on')\s*:""", ln)), None)
    if start is None:
        return None
    inline = _code(re.sub(r"""^(?:on|"on"|'on')\s*:""", "", lines[start])).strip()
    rest = []
    for ln in lines[start + 1:]:
        if not _code(ln).strip():
            continue                                     # blank or comment only
        if ln[:1] not in (" ", "\t", "-"):
            break                                        # the next top-level key
        rest.append(_code(ln))
    if inline:
        if rest:
            return None                                  # a value with indented lines beneath it
        if inline.startswith("[") and inline.endswith("]"):
            return _names(_split(inline[1:-1]), lambda e: e)
        if inline.startswith("{") and inline.endswith("}"):
            return _names(_split(inline[1:-1]), lambda e: e.split(":", 1)[0] if ":" in e else "?")
        w = _word(inline)
        return {w} if w else None
    indent = min((len(ln) - len(ln.lstrip()) for ln in rest), default=None)
    entries = [ln.strip() for ln in rest if len(ln) - len(ln.lstrip()) == indent]
    def key(e):
        if e.startswith("- "):
            return e[2:]
        m = re.match(r"""(["']?[\w-]+["']?)\s*:(?:\s|$)""", e)
        return m.group(1) if m else "?"
    return _names(entries, key)


def main_only(text, events):
    """A workflow that runs only on a push to main: its deploy is the goal pull request's merge.
    Read from the top-level on: block with comments and blank lines dropped, which must be exactly
    `push:` with `branches: [main]`; any other shape isn't main-only, so it's refused."""
    block, inside = [], False
    for ln in text.splitlines():
        if inside and ln[:1] not in ("", " ", "\t", "#"):
            break                                        # the next top-level key
        if inside:
            body = ln.split(" #", 1)[0].strip()
            if body and not body.startswith("#"):
                block.append(body)
        elif ln.rstrip() == "on:":
            inside = True
    return events == {"push"} and block in MAIN_ONLY


def assess(repo, ref, brief, environments):
    """(problems, fingerprint). A problem is a workflow or deployment environment that a goal push,
    pull request or merge would set off beyond the repository's checks, unless it runs only on a
    push to main and the brief's Stop conditions name it as Dorian's call. The fingerprint covers
    everything that triggers, so any change to it mid-run is seen."""
    stops = gb.sections(brief).get("Stop conditions", "")
    problems, seen = [], {}
    try:
        pins = checks(repo, ref)
        pin_state = pins
    except ValueError as e:
        problems.append(str(e))
        pins, pin_state = dict(GOAL_WORKFLOWS), f"defective: {e}"
    for name, text in sorted(workflows(repo, ref).items()):
        read = on_events(text)
        unreadable = read is None                        # XE-059.2: fails closed, as a trigger it can't rule out
        events = {UNREADABLE_ON} if unreadable else read & TRIGGERS
        if not events:
            continue                                     # schedule or manual only
        seen[name] = hashlib.sha256(text.encode()).hexdigest()
        envs = sorted(set(ENV_USE.findall(text)) - CHECK_ENVS)
        if pins.get(name) == seen[name]:
            continue
        if not unreadable and main_only(text, events) and name in stops:
            continue
        problems.append(f".github/workflows/{name} runs on {', '.join(sorted(events))}"
                        + (f" with environment {', '.join(envs)}" if envs else "")
                        + (f" and its content isn't the check pinned in {PIN_FILE if name not in GOAL_WORKFLOWS else 'goal_guard'}"
                           if name in pins
                           else " and isn't one of the repository's checks"))
    for env in sorted(set(environments) - CHECK_ENVS):
        if env not in stops:
            problems.append(f"deployment environment {env} isn't named in the brief's Stop conditions")
    fingerprint = hashlib.sha256(json.dumps([seen, sorted(environments), pin_state], sort_keys=True).encode()).hexdigest()
    return problems, fingerprint
