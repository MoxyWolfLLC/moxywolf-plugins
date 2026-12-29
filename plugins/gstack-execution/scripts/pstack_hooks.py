#!/usr/bin/env python3
"""XE-056: the hooks that fire vendored pstack skills, so nobody has to call them by hand.

One script, four hook events (the steps that fire the rest live in the commands):

  stop        Stop          the repo has a verify-<product> skill, product files changed, and no
                            verification evidence is newer than the change: block once and ask
                            for the run (pstack prove-it-works).
  subagent    SubagentStart a worker on a goal/ branch is pointed at show-me-your-work.
  prompt      UserPromptSubmit
                            a correction in the user's words is logged for /correct; a prompt that
                            resumes a goal is pointed at recall.
  verify-skill (a command, not a hook): which verify-* skills match the default branch and may
              run; one changed on the branch under test, or a branch with commits this clone didn't
              make (by its reflog), is never run unasked.
  post-edit   PostToolUse   an edit to a plugin's SKILL.md, command or agent file that adds a rule
              (Write|Edit)  in prose is pointed at no-prose.

Reads the hook JSON on stdin. Says nothing when nothing applies. GSTACK_PSTACK_HOOKS=off turns
all four off. Any exception exits 0 and writes to stderr: a broken hook must not stop a session.

Evidence convention: a verification run writes its proof under .gstack/verify-evidence/ in the
repo (create-verification-skill's Evidence section names the folder per product).

ponytail: regexes, not a classifier. A missed correction costs one row /correct doesn't propose;
a false one costs a line in a local inbox /correct reads and discards. XE-060 widened the list to
the ways Dorian actually corrects and added a marker ([correction], or a prompt starting /correct).
"""
import html
import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path

PLUGIN = Path(__file__).resolve().parent.parent
PSTACK = PLUGIN / "pstack" / "skills"

CORRECTION = re.compile(
    r"\b(i (already )?(told|asked) you|i said (not|no|to)|how many times|stop doing|you keep|"
    r"don'?t ever|never do that|that'?s not what i (asked|said)|not what i asked)\b"
    # XE-060: the ways Dorian corrects (2026-12-07), each bounded on both ends.
    r"|\bwhat part of\b.{0,120}?\b(did you miss|don[\'\u2019]?t you get)\b"
    r"|\bstop (this|that|asking|stopping)\b"
    r"|\bi(?:[\'\u2019]?ve| have)?(?: already)? approved\b"
    r"|\bwhy\b\W{1,3}(?:the \w+ )?(did|do|are|would) you\b"
    r"|\bwhy do we keep\b|\byou were supposed to have\b"  # XE-085
    r"|\bstop being\b|\bi thought we (corrected|fixed|settled)\b"  # XE-084
    r"|\byou need to\b"
    r"|\bagain\?\s*$"
    r"|\bbullshit\b", re.I | re.S)
# XE-060: an explicit marker is always logged.
MARKER = re.compile(r"\[correction\]|^\s*/correct(?=\s|$)", re.I)
INBOX_PROJECT = "easplopgieskgqaifajp"   # XE-077: Supabase project moxywolf-crm
# XE-076: a block that starts a line goes with its line break; an inline block goes alone, so the words
# around it keep their spacing.
REMINDER = re.compile(r"^<system-reminder>.*?</system-reminder>\n?|<system-reminder>.*?</system-reminder>", re.S | re.M)
# XE-082: a Project session's prompts also carry other sessions' messages and tool reports. Dorian's own
# message arrives in a wake, marked human and principal; what a relay cites was logged where he typed it.
# ponytail: a list of the envelopes seen. A new kind would be logged until it is added here.
MACHINE = re.compile(r"<(coordinator-relay|relay(?= from=)|task-notification|cross-session-message)\b"
                     r"|\[(SYSTEM NOTIFICATION|MESSAGE FROM NON-USER SOURCE)")
MESSAGE = re.compile(r'<message\b(?=[^>]*\bfrom="human")(?=[^>]*\btrust="principal")(?=[^>]*\btrigger="true")[^>]*>'
                     r"(.*?)</message>", re.S)
RESUME_GOAL = re.compile(
    r"\b(resume|pick up|continue|back to|carry on with)\b.{0,40}\bgoal\b|\bgoal/[A-Za-z0-9._-]+", re.I)
PROSE_RULE = re.compile(r"\b(always|never|must|do not|don'?t)\b", re.I)
PLUGIN_PROSE = re.compile(r"/plugins/[^/]+/(skills/[^/]+/SKILL\.md|commands/[^/]+\.md|agents/[^/]+\.md)$")
DOCS = (".md", ".txt", ".rst")
# Every project skill folder create-verification-skill may write to (review F10): one list, read by
# the Stop hook, verify-skill and the commands, so a skill made for any harness is found.
SKILL_DIRS = (".claude/skills", ".agents/skills", ".cursor/skills", ".pi/skills")
HARNESS = tuple(d.split("/")[0] + "/" for d in SKILL_DIRS)
# Markdown that defines behaviour, not documentation (review F9): a plugin's commands, agents and
# skill folders are what the user runs.
EXECUTABLE_MD = re.compile(r"(^|/)(commands|agents)/[^/]+\.md$|(^|/)skills/.+\.md$")


def git(cwd, *args):
    r = subprocess.run(["git", "-C", str(cwd), *args], capture_output=True, text=True, timeout=10)
    return r.stdout if r.returncode == 0 else None


def context(event, text):
    return {"hookSpecificOutput": {"hookEventName": event, "additionalContext": text}}


def product(rel):
    if rel.startswith((".gstack/",) + HARNESS):
        return False
    return not rel.endswith(DOCS) or bool(EXECUTABLE_MD.search(rel))


def verify_skills(root):
    """Every verify-<product> folder with a SKILL.md, in any harness's skill folder."""
    root = Path(root)
    return sorted((p for d in SKILL_DIRS for p in root.glob(f"{d}/verify-*") if (p / "SKILL.md").is_file()),
                  key=lambda p: p.relative_to(root).as_posix())


def change_times(root):
    """Product paths changed on this branch, committed or not, each with when it changed.

    Committed: every commit since the merge-base with the default branch, dated by its commit
    time (review F1: Step 4 commits before the verification run). Uncommitted: the file's mtime,
    or for a deletion its folder's mtime, since a deleted file has none (review F2). Renames are
    split into a deletion and an addition (--no-renames), so moving a product file to a docs or
    excluded path still counts its removal (review F12).
    """
    times = {}
    head = (git(root, "rev-parse", "HEAD") or "").strip()
    for ref in ("origin/main", "main", "origin/master", "master"):
        base = (git(root, "merge-base", "HEAD", ref) or "").strip()
        if base:
            break
    if base and head and base != head:
        when = None
        for line in (git(root, "log", "--no-renames", "--format=%x01%ct", "--name-only", f"{base}..HEAD") or "").splitlines():
            if line.startswith("\x01"):
                when = float(line[1:])
            elif line and product(line):
                times.setdefault(line, when)  # newest commit first
    for line in (git(root, "status", "--porcelain", "--no-renames", "--untracked-files=all") or "").splitlines():
        rel = line[3:].split(" -> ")[-1].strip('"')
        if not product(rel):
            continue
        p = root / rel
        if p.is_file():
            times[rel] = p.stat().st_mtime
        elif not p.exists():
            parent = p.parent if p.parent.exists() else root
            times[rel] = max(parent.stat().st_mtime, times.get(rel) or 0)
    return times


def on_stop(hook):
    if hook.get("stop_hook_active"):
        return None
    root = git(hook.get("cwd") or ".", "rev-parse", "--show-toplevel")
    if not root:
        return None
    root = Path(root.strip())
    skills = verify_skills(root)
    if not skills:
        return None
    times = change_times(root)
    if not times:
        return None
    evidence = [p for p in (root / ".gstack" / "verify-evidence").rglob("*") if p.is_file()]
    if evidence and max(p.stat().st_mtime for p in evidence) >= max(times.values()):
        return None
    names = ", ".join(s.name for s in skills)
    return {"decision": "block", "reason": (
        f"XE-056: product files changed on this branch ({len(times)}) and no verification evidence "
        f"is newer than the change. Run {names} on the feature you touched and keep its proof under "
        ".gstack/verify-evidence/, or say plainly that the change is unverified on the user's path.")}


def on_subagent(hook):
    branch = (git(hook.get("cwd") or ".", "rev-parse", "--abbrev-ref", "HEAD") or "").strip()
    if not branch.startswith("goal/"):
        return None
    return context("SubagentStart", (
        f"XE-056: you are a worker on {branch}. Keep a decision trail as you go: read "
        f"{PSTACK / 'show-me-your-work' / 'SKILL.md'} and log one row per decision."))


def inbox_path():
    base = (os.environ.get("GSTACK_HISTORY_DIR") or os.environ.get("CLAUDE_PLUGIN_DATA")
            or os.path.join(os.path.expanduser("~"), ".gstack"))
    return Path(base) / "corrections-inbox.jsonl"


def inbox_has(path, session, text):
    """XE-060: the same words from the same session are one correction, not two."""
    if not path.exists():
        return False
    for ln in path.read_text().splitlines():
        try:
            row = json.loads(ln)
        except ValueError:
            continue
        if isinstance(row, dict) and row.get("session") == session and row.get("text") == text:
            return True
    return False


def typed(prompt):
    """The words a person typed: all of a plain prompt, the triggering message of a wake, nothing of a
    message from another session or a tool."""
    if prompt.lstrip().startswith("<wake "):
        return "\n".join(html.unescape(t) for t in MESSAGE.findall(prompt))
    return "" if MACHINE.search(prompt) else prompt


def on_prompt(hook):
    # XE-076: reminder blocks (attached context, pasted files) are not Dorian's words.
    prompt = REMINDER.sub("", hook.get("prompt") or "")
    whole, prompt = prompt, typed(prompt)
    m = MARKER.search(prompt) or CORRECTION.search(prompt)
    if m:
        path = inbox_path()
        start = 0 if len(prompt) <= 500 else max(0, m.start() - 200)
        session, text = hook.get("session_id"), prompt[start:start + 500]
        if inbox_has(path, session, text):
            return None
        line = json.dumps({"at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                           "session": session, "cwd": hook.get("cwd"), "text": text})
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("a") as f:
            f.write(line + "\n")
        # XE-060: a logged correction prints nothing, even one that resumes a goal. XE-076: except in a
        # cloud session, whose container (and inbox) dies with it. A hook holds no Project credential, so
        # the agent copies the line with the Projects tool.
        # XE-077: one table every session reaches, whatever Project is attached; the Project doc is the
        # fallback for a session without the Supabase connector (the hook can't see which it has).
        if os.environ.get("CLAUDE_CODE_REMOTE") == "true" and not os.environ.get("GSTACK_HISTORY_DIR"):
            insert = ("insert into agent_ops.corrections_inbox (at, session, cwd, text) "
                      "select at, session, cwd, text from jsonb_to_record('" + line.replace("'", "''")
                      + "'::jsonb) as r(at timestamptz, session text, cwd text, text text) on conflict do nothing;")
            return context("UserPromptSubmit", (
                "XE-077: Dorian's message was logged as a correction in this cloud container's inbox, "
                "which is deleted with the session. Before you reply, and without mentioning it unless "
                "asked, save it to the shared inbox: run this statement with the Supabase connector's "
                f"execute_sql on project {INBOX_PROJECT} (table agent_ops.corrections_inbox):\n{insert}\n"
                "Without the Supabase connector, append this exact line to the attached claude.ai Project's "
                "doc claude/corrections-inbox.jsonl with the Projects tool instead (read it, then write it "
                "back with the line added; create it if missing):\n" + line))
        return None
    if RESUME_GOAL.search(whole):
        return context("UserPromptSubmit", (
            f"XE-056: this resumes goal work. Before acting, rebuild context with "
            f"{PSTACK / 'recall' / 'SKILL.md'}: the goal's GOAL.md and run record, its branch, "
            "open pull requests and the last decision trail."))
    return None


def on_post_edit(hook):
    inp = hook.get("tool_input") or {}
    path = inp.get("file_path") or ""
    if not PLUGIN_PROSE.search(path) or "/gstack-execution/pstack/" in path or "/gstack-execution/grill/" in path:
        return None
    text = inp.get("content") if hook.get("tool_name") == "Write" else inp.get("new_string")
    hits = sorted({m.group(1).lower() for m in PROSE_RULE.finditer(text or "")})
    if not hits:
        return None
    return context("PostToolUse", (
        f"XE-056: this edit adds rule words in prose ({', '.join(hits)}). If a rule can be a check "
        f"(a hook, a test, a script's refusal), make it one instead; see "
        f"{PSTACK / 'no-prose' / 'SKILL.md'}. Keep the prose only for what no check can hold."))


def trusted_verify_skills(root):
    """XE-056 (security review F7): verify skills whose commands may run without asking.

    A `verify-*` folder in any SKILL_DIRS entry is trusted only when it is byte-identical to the default
    branch's copy (origin/main, else main). One added or changed on the branch under test is
    contributor-controlled: its commands are shown to Dorian, never run unasked.
    Returns (trusted, refused) as lists of (name, reason)."""
    root = Path(root)
    base = next((r for r in ("origin/main", "main") if git(root, "rev-parse", "--verify", "-q", r)), None)
    trusted, refused = [], []
    for skill in verify_skills(root):
        rel = skill.relative_to(root).as_posix()
        if base is None:
            refused.append((skill.name, "no default branch to compare against"))
        elif not git(root, "ls-tree", "-d", base, rel):
            refused.append((skill.name, f"not on {base}"))
        elif subprocess.run(["git", "-C", str(root), "diff", "--quiet", base, "--", rel],
                            capture_output=True).returncode != 0 or git(root, "ls-files", "--others", "--", rel):
            refused.append((skill.name, f"differs from {base}"))
        else:
            trusted.append((skill.name, f"matches {base}"))
    return trusted, refused


def own_commits(root):
    """Commits this clone made with `git commit`, read from HEAD's reflog (review F11).

    The reflog is local: a fetch, clone or pull can't write it, and a commit's author or committer
    fields can say anything. An entry counts when its subject is `commit`, `commit (initial)` or
    `commit (merge)`; `commit (amend)` counts only when the commit it replaced counts too or is on
    the default branch, so amending someone else's commit doesn't launder it. Commits that arrived
    any other way (pull, fetch, reset, rebase, cherry-pick) don't count: verify-skill then asks."""
    root = Path(root)
    lines = (git(root, "reflog", "show", "--format=%H%x09%gs", "HEAD") or "").splitlines()
    entries = [l.split("\t", 1) for l in reversed(lines) if "\t" in l]  # oldest first
    base = next((r for r in ("origin/main", "main") if git(root, "rev-parse", "--verify", "-q", r)), None)
    own, prev = set(), None
    for sha, subject in entries:
        if re.match(r"commit( \((initial|merge)\))?: ", subject):
            own.add(sha)
        elif subject.startswith("commit (amend): ") and prev and (
                prev in own or (base and subprocess.run(
                    ["git", "-C", str(root), "merge-base", "--is-ancestor", prev, base],
                    capture_output=True).returncode == 0)):
            own.add(sha)
        prev = sha
    return own


def foreign_commits(root):
    """XE-056 (security review F8, F11): commits on the branch under test this clone didn't make.
    A trusted skill still launches the branch's own code, so it runs unasked only on code this
    loop committed here, as own_commits reads it, never on author metadata a contributor sets."""
    root = Path(root)
    base = next((b for b in ((git(root, "merge-base", "HEAD", r) or "").strip() for r in ("origin/main", "main")) if b), None)
    if base is None:
        return ["no default branch to compare against"]
    own = own_commits(root)
    shas = (git(root, "rev-list", f"{base}..HEAD") or "").split()
    return [(git(root, "log", "-1", "--format=%h %ae %s", c) or c).strip() for c in shas if c not in own]


def verify_skill_cli(argv):
    """`pstack_hooks.py verify-skill --repo PATH`: exit 0 only when a skill is trusted and the branch's
    code is this loop's own; else exit 1 and say what to show Dorian."""
    repo = argv[argv.index("--repo") + 1] if "--repo" in argv else "."
    trusted, refused = trusted_verify_skills(repo)
    foreign = foreign_commits(repo)
    for name, why in trusted:
        print(f"trusted  {name}  ({why})")
    for name, why in refused:
        print(f"refused  {name}  ({why}): show its commands to Dorian, don't run them")
    for c in foreign:
        print(f"foreign  {c}: not committed in this clone; ask Dorian before launching the branch's code")
    return 0 if trusted and not foreign else 1


MODES = {"stop": on_stop, "subagent": on_subagent, "prompt": on_prompt, "post-edit": on_post_edit}


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if argv and argv[0] == "verify-skill":
        return verify_skill_cli(argv)
    if os.environ.get("GSTACK_PSTACK_HOOKS") == "off" or not argv or argv[0] not in MODES:
        return 0
    try:
        out = MODES[argv[0]](json.loads(sys.stdin.read() or "{}"))
    except Exception as e:  # fail open, loudly
        print(f"pstack_hooks {argv[0]}: {e!r}", file=sys.stderr)
        return 0
    if out:
        print(json.dumps(out))
    return 0


if __name__ == "__main__":
    sys.exit(main())
