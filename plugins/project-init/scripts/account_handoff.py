#!/usr/bin/env python3
"""SM-015: hand work to Dorian's other Cowork account, as one Agent2Agent message in one pull request.

  account_handoff.py accounts
  account_handoff.py send --to <account> --project <folder> --task <slug> --body <file>
                          --ref <owner/repo>:<branch>:<sha> [--ref ...] [--from <account>] [--dry-run]

The pull request's title wakes a scheduled task in the other account. Whether that task is on can't be
checked from here. Exit codes: 0 sent (or a clean dry run), 2 refused with nothing written, 4 GitHub failed.

ponytail: stdlib and the shell's own `gh` login. The branch goes up with `git push` from a throwaway bare
repository, because a cloud session's proxy refuses branch writes over the API (measured 2026-12-22).
It looks for a duplicate in the 100 newest handoffs, merged ones too: the other account merges within a minute or two.
"""
import argparse
import base64
import json
import os
import re
import secrets
import subprocess
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import quote

sys.path.insert(0, str(Path(__file__).resolve().parent))
from session_record import redact_text  # noqa: E402

REPO = "repos/MoxyWolfLLC/Projects"
URL = "https://github.com/MoxyWolfLLC/Projects.git"
LOG, RULES = "agent2agent", "agents"        # branches: the messages, and the README, cards and validator
SECTIONS = ("Goal", "Done so far", "Next step", "Access", "Watch out for")
SLUG = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")
REF = re.compile(r"([\w.-]+/[\w.-]+):([^:\s]+):([0-9a-f]{40})")


class Refused(Exception):
    pass


class GitHub(Exception):
    pass


def gh(method, path, data=None):
    cmd = ["gh", "api", "-X", method, path] + (["--input", "-"] if data is not None else [])
    try:
        r = subprocess.run(cmd, input=None if data is None else json.dumps(data), capture_output=True, text=True, timeout=60)
    except FileNotFoundError:
        raise GitHub("gh isn't installed in this shell")
    except subprocess.TimeoutExpired:
        raise GitHub(f"{method} {path}: no answer in 60s")
    if r.returncode:
        raise GitHub(f"{method} {path}: {(r.stderr or r.stdout).strip()[-300:]}")
    try:
        return json.loads(r.stdout)
    except ValueError:
        raise GitHub(f"{method} {path}: the answer wasn't JSON")


def git(d, *args, stdin=None, env=None):
    base = {k: v for k, v in os.environ.items() if k not in ("GIT_DIR", "GIT_INDEX_FILE", "GIT_WORK_TREE", "GIT_OBJECT_DIRECTORY")}
    cmd = ["git", "-C", d, "-c", "credential.helper=", "-c", "credential.helper=!gh auth git-credential", *args]
    try:
        r = subprocess.run(cmd, input=stdin, capture_output=True, text=True, timeout=300, env={**base, "GIT_TERMINAL_PROMPT": "0", **(env or {})})
    except (FileNotFoundError, subprocess.TimeoutExpired) as e:
        raise GitHub(f"git {args[0]}: {type(e).__name__}")
    if r.returncode:
        raise GitHub(f"git {args[0]}: {(r.stderr or r.stdout).strip()[-300:]}")
    return r.stdout.strip()


def push_message(path, message, subject, user, branch):
    """One commit on top of the log branch that adds one file, pushed as a new branch."""
    name, mail = user["login"], f"{user['id']}+{user['login']}@users.noreply.github.com"
    who = {f"GIT_{r}_{k}": v for r in ("AUTHOR", "COMMITTER") for k, v in (("NAME", name), ("EMAIL", mail))}
    with tempfile.TemporaryDirectory() as d:
        git(d, "init", "-q", "--bare")
        git(d, "remote", "add", "origin", URL)
        git(d, "fetch", "-q", "--depth=1", "--filter=blob:none", "origin", f"+refs/heads/{LOG}:refs/heads/base")
        git(d, "read-tree", "base")
        blob = git(d, "hash-object", "-w", "--stdin", stdin=message)
        git(d, "update-index", "--add", "--cacheinfo", f"100644,{blob},{path}")
        tree = git(d, "write-tree", "--missing-ok")
        commit = git(d, "commit-tree", tree, "-p", "base", "-m", subject, env=who)
        git(d, "push", "-q", "origin", f"{commit}:refs/heads/{branch}")


def created(branch):
    """What a failed send left behind, asked of GitHub: a write can land although its answer is lost."""
    try:
        if not gh("GET", f"{REPO}/git/matching-refs/heads/{branch}"):
            return "nothing"
        prs = gh("GET", f"{REPO}/pulls?state=all&head=MoxyWolfLLC:{branch}")
    except GitHub:
        return f"unknown, because GitHub didn't answer; look for the branch {branch} and a pull request from it"
    return f"the branch {branch}, with the message on it" + (f", and its pull request {prs[0]['html_url']}" if prs else "")


def text_at(path, branch):
    return base64.b64decode(gh("GET", f"{REPO}/contents/{quote(path)}?ref={branch}")["content"]).decode("utf-8")


def accounts():
    names = [f["name"] for f in gh("GET", f"{REPO}/contents/_agent2agent/cards?ref={RULES}")]
    return sorted(n[len("cowork-"):-3] for n in names if n.startswith("cowork-") and n.endswith(".md"))


def pick_sender(have, to, sender):
    if to not in have:
        raise Refused(f"no card for the account {to}; there are: {', '.join(have) or 'none'}")
    others = [a for a in have if a != to]
    if sender is None:
        if len(others) != 1:
            raise Refused("pass --from: the sender isn't clear from the cards")
        return others[0]
    if sender not in others:
        raise Refused(f"no other account has the card {sender}")
    return sender


def check_body(body):
    parts = re.split(r"(?m)^## (.+?)\s*$", body)
    if parts[0].strip() or tuple(parts[1::2]) != SECTIONS or not all(p.strip() for p in parts[2::2]):
        raise Refused("the body needs these sections, in order, none empty: " + ", ".join(SECTIONS))


def check_refs(refs):
    out = []
    for r in refs:
        m = REF.fullmatch(r)
        if not m:
            raise Refused(f"--ref must be <owner/repo>:<branch>:<full commit SHA>, not {r}")
        try:
            found = gh("GET", f"repos/{m[1]}/commits/{m[3]}").get("sha")
        except GitHub as e:
            raise Refused(f"the ref {r} doesn't resolve: {e}")
        if found != m[3]:
            raise Refused(f"the ref {r} doesn't resolve to that commit")
        out.append(m.groups())
    return out


def compose(mid, a, sender, created, refs, body):
    lines = "".join(f"  - repo: {r}\n    branch: {b}\n    commit: {s}\n" for r, b, s in refs)
    return (f"---\nid: {mid}\ntask: {mid}\nprev:\nproject: {a.project}\nfrom: cowork-{sender}\nto: cowork-{a.to}\n"
            f"type: handoff\nstate: submitted\ncreated: {created}\ntakeover: false\nrefs:\n{lines}needs_human: []\n---\n\n"
            f"{body.strip()}\n")


def validate(name, message):
    """The log's own validator, as it stands on its branch."""
    with tempfile.TemporaryDirectory() as d:
        v, m = Path(d) / "validate_message.py", Path(d) / name
        v.write_text(text_at("_agent2agent/validate_message.py", RULES), encoding="utf-8")
        m.write_text(message, encoding="utf-8")
        r = subprocess.run([sys.executable, "-I", str(v), str(m)], capture_output=True, text=True, timeout=60)
        if r.returncode:
            raise Refused("the log's validator refused the message: " + (r.stdout + r.stderr).replace(d, "").strip())


def cmd_send(a):
    if not SLUG.fullmatch(a.task):
        raise Refused("--task must be lowercase letters and digits with single dashes")
    try:
        body = Path(a.body).read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as e:
        raise Refused(f"can't read the body: {type(e).__name__}")
    check_body(body)
    sender = pick_sender(accounts(), a.to, a.sender)
    owner = re.search(r"(?m)^github:\s*(\S+)", text_at(f"_agent2agent/cards/cowork-{sender}.md", RULES))
    user = gh("GET", "user")
    login = user.get("login")
    if not owner or login != owner[1]:
        raise Refused(f"gh is signed in as {login}, but {sender}'s card says {owner[1] if owner else 'nothing'}")
    if a.project not in [f["name"] for f in gh("GET", f"{REPO}/contents?ref=main") if f["type"] == "dir"]:
        raise Refused(f"{a.project} isn't a top-level folder in Projects")
    refs = check_refs(a.ref)
    now = datetime.now(timezone.utc)
    mid = f"{now:%Y%m%dT%H%M%SZ}--cowork-{sender}--handoff--{a.task}--{secrets.token_hex(3)}"
    message = compose(mid, a, sender, f"{now:%Y-%m-%dT%H:%M:%SZ}", refs, body)
    if redact_text(message, "", []) != message:
        raise Refused("the message looks like it holds a secret; the match isn't shown")
    validate(f"{mid}.md", message)
    title = f"handoff to {a.to}: {a.task}"
    for p in gh("GET", f"{REPO}/pulls?state=all&base={LOG}&per_page=100"):
        if p["title"] == title:
            raise Refused(f"already sent: {p['html_url']}; a new handoff of the same work needs a new --task")
    if a.dry_run:
        print(f"{title}\n\n{message}\ndry run: nothing was written")
        return 0
    branch = f"claude/handoff-{a.task}-{mid[-6:]}"
    try:
        push_message(f"_agent2agent/log/{mid}.md", message, f"a2a: cowork-{sender} handoff {a.task}", user, branch)
        pr = gh("POST", f"{REPO}/pulls", {
            "title": title, "head": branch, "base": LOG,
            "body": f"A handoff from cowork-{sender} to cowork-{a.to}. It adds one message to the Agent2Agent log. "
                    "The receiving session checks it, merges it and does the work."})
    except GitHub as e:
        raise GitHub(f"{e}\ncreated: {created(branch)}")
    print(f"sent: {pr['html_url']}\nmessage: {mid}\nIt wakes {a.to} only if that account's handoff task is on; look for its claim in the log.")
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("accounts")
    p = sub.add_parser("send")
    for n in ("to", "project", "task", "body"):
        p.add_argument(f"--{n}", required=True)
    p.add_argument("--ref", action="append", required=True)
    p.add_argument("--from", dest="sender")
    p.add_argument("--dry-run", action="store_true")
    a = ap.parse_args(argv)
    try:
        if a.cmd == "accounts":
            print("\n".join(accounts()))
            return 0
        return cmd_send(a)
    except Refused as e:
        print(f"refused, nothing was written: {e}", file=sys.stderr)
        return 2
    except GitHub as e:
        print(f"GitHub failed: {e}", file=sys.stderr)
        return 4


if __name__ == "__main__":
    sys.exit(main())
