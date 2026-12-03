#!/usr/bin/env python3
"""XE-057: refuse git on a mounted folder in the Cowork VM's shell.

PreToolUse hook for mcp__remote-devices__device_bash. Reads the hook JSON on stdin. Allow = exit 0
with no output. Deny = exit 0 with hookSpecificOutput.permissionDecision "deny", as XE-051's
emdash_gate does. A git is denied when its target (its -C, resolved against the last cd before it,
else that cd) or one of its path arguments is a mount path: $HOME/mnt/, ~/mnt/ or
/sessions/<name>/mnt/. A read-only subcommand carrying --no-optional-locks passes.
GSTACK_VM_GIT_GUARD=off allows everything. Input that isn't JSON, or any exception, allows the call
and writes the error to stderr: a broken guard must not stop a session.

ponytail: shlex tokens and a linear scan of each segment; a git reached through a variable, a
script or a symlink passes (DESIGN.md XE-057, Not in this item).
"""
import json
import os
import posixpath
import re
import shlex
import sys

MOUNT = re.compile(r"^(?:\$HOME|~|/sessions/[^/]+)/mnt(?:/|$)")
READ_ONLY = {"status", "log", "show", "diff", "ls-files", "rev-parse", "cat-file"}
GIT_OPTS_WITH_ARG = {"-c", "--exec-path", "--namespace", "--config-env"}
REASON = (
    "XE-057: git on a mounted folder doesn't run in the VM; it can leave the clone with no index "
    "and a lock nobody clears. Run git on the Mac's own shell through Desktop Commander's "
    "start_process, at the clone's Mac path, which drive_roots.py resolves. The clones stay on "
    "Drive. Read-only status, log, show, diff, ls-files, rev-parse and cat-file pass with "
    "--no-optional-locks. GSTACK_VM_GIT_GUARD=off switches the guard off."
)


def is_mount(path):
    return bool(path) and bool(MOUNT.match(path))


def resolve(cwd, path):
    if path.startswith(("/", "~", "$")) or not cwd:
        return path
    return posixpath.join(cwd, path)


def segments(command):
    lex = shlex.shlex(command.replace("\n", " ; "), posix=True, punctuation_chars=True)
    lex.whitespace_split = True
    seg = []
    for tok in lex:
        if tok and all(ch in "();<>|&" for ch in tok):
            if seg:
                yield seg
            seg = []
        else:
            seg.append(tok)
    if seg:
        yield seg


def git_denied(words, cwd):
    """words follow `git`. True when this git touches a mount and isn't a read-only form."""
    target, no_locks, sub, i = cwd, False, None, 0
    paths = []
    while i < len(words):
        w = words[i]
        if w == "-C" and i + 1 < len(words):
            target = resolve(target, words[i + 1])
            i += 2
            continue
        if w in GIT_OPTS_WITH_ARG:
            i += 2
            continue
        if w == "--no-optional-locks":
            no_locks = True
        elif w.startswith(("--git-dir=", "--work-tree=")):
            paths.append(w.split("=", 1)[1])
        elif not w.startswith("-"):
            sub = w
            break
        i += 1
    for a in words[i + 1:] if sub else []:
        paths.append(a.split("=", 1)[1] if a.startswith("-") and "=" in a else a)
    if not (is_mount(target) or any(is_mount(p) for p in paths)):
        return False
    return not (no_locks and sub in READ_ONLY)


def decide(hook):
    if os.environ.get("GSTACK_VM_GIT_GUARD") == "off":
        return None
    command = (hook.get("tool_input") or {}).get("command")
    if not isinstance(command, str) or "git" not in command:
        return None
    cwd = None
    for seg in segments(command):
        while seg and re.match(r"^[A-Za-z_][A-Za-z0-9_]*=", seg[0]):   # VAR=x git ...
            seg = seg[1:]
        if not seg:
            continue
        if seg[0] == "cd":
            cwd = resolve(cwd, seg[1]) if len(seg) > 1 and seg[1] != "-" else None
        elif posixpath.basename(seg[0]) == "git" and git_denied(seg[1:], cwd):
            return REASON
    return None


def main():
    try:
        reason = decide(json.loads(sys.stdin.read()))
    except Exception as e:  # fail open, loudly
        print(f"vm_git_guard: {e!r}", file=sys.stderr)
        return 0
    if reason:
        print(json.dumps({"hookSpecificOutput": {
            "hookEventName": "PreToolUse",
            "permissionDecision": "deny",
            "permissionDecisionReason": reason,
        }}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
