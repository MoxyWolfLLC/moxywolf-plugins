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
  post-edit   PostToolUse   an edit to a plugin's SKILL.md, command or agent file that adds a rule
              (Write|Edit)  in prose is pointed at no-prose.

Reads the hook JSON on stdin. Says nothing when nothing applies. GSTACK_PSTACK_HOOKS=off turns
all four off. Any exception exits 0 and writes to stderr: a broken hook must not stop a session.

Evidence convention: a verification run writes its proof under .gstack/verify-evidence/ in the
repo (create-verification-skill's Evidence section names the folder per product).

ponytail: regexes, not a classifier. A missed correction costs one row /correct doesn't propose;
a false one costs a line in a local inbox /correct reads and discards.
"""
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
    r"don'?t ever|never do that|that'?s not what i (asked|said)|not what i asked)\b", re.I)
RESUME_GOAL = re.compile(
    r"\b(resume|pick up|continue|back to|carry on with)\b.{0,40}\bgoal\b|\bgoal/[A-Za-z0-9._-]+", re.I)
PROSE_RULE = re.compile(r"\b(always|never|must|do not|don'?t)\b", re.I)
PLUGIN_PROSE = re.compile(r"/plugins/[^/]+/(skills/[^/]+/SKILL\.md|commands/[^/]+\.md|agents/[^/]+\.md)$")
DOCS = (".md", ".txt", ".rst")


def git(cwd, *args):
    r = subprocess.run(["git", "-C", str(cwd), *args], capture_output=True, text=True, timeout=10)
    return r.stdout if r.returncode == 0 else None


def context(event, text):
    return {"hookSpecificOutput": {"hookEventName": event, "additionalContext": text}}


def on_stop(hook):
    if hook.get("stop_hook_active"):
        return None
    root = git(hook.get("cwd") or ".", "rev-parse", "--show-toplevel")
    if not root:
        return None
    root = Path(root.strip())
    skills = sorted(root.glob(".claude/skills/verify-*/SKILL.md"))
    if not skills:
        return None
    changed = []
    for line in (git(root, "status", "--porcelain") or "").splitlines():
        rel = line[3:].split(" -> ")[-1].strip('"')
        p = root / rel
        if rel.startswith((".gstack/", ".claude/")) or rel.endswith(DOCS) or not p.is_file():
            continue
        changed.append(p)
    if not changed:
        return None
    newest_change = max(p.stat().st_mtime for p in changed)
    evidence = [p for p in (root / ".gstack" / "verify-evidence").rglob("*") if p.is_file()]
    if evidence and max(p.stat().st_mtime for p in evidence) >= newest_change:
        return None
    names = ", ".join(s.parent.name for s in skills)
    return {"decision": "block", "reason": (
        f"XE-056: product files changed ({len(changed)}) and no verification evidence is newer "
        f"than the change. Run {names} on the feature you touched and keep its proof under "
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


def on_prompt(hook):
    prompt = hook.get("prompt") or ""
    if CORRECTION.search(prompt):
        path = inbox_path()
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("a") as f:
            f.write(json.dumps({"at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                                "session": hook.get("session_id"), "cwd": hook.get("cwd"),
                                "text": prompt[:500]}) + "\n")
    if RESUME_GOAL.search(prompt):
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


MODES = {"stop": on_stop, "subagent": on_subagent, "prompt": on_prompt, "post-edit": on_post_edit}


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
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
