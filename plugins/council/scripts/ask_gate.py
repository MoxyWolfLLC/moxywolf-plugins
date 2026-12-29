#!/usr/bin/env python3
"""DC-004: the ask gate. PreToolUse hook on AskUserQuestion and, in a claude.ai Project, on the
decision card (DC-010).

A question card reaches Dorian only when it's marked as his (reserved:<category>) or the
council couldn't settle it (escalated:<line id>). Every other card is denied, and the deny
reason tells the session how to put it to the decider council instead.

Reads the hook JSON on stdin. Allow = exit 0 with no output. Deny = exit 0 with
hookSpecificOutput.permissionDecision "deny". Input that isn't JSON, or any exception,
allows the card: a broken gate must not stop Dorian from being asked (DC-004.4).
GSTACK_ASK_GATE=off allows every card.

DC-004.10: inside a goal Dorian approved, the reserved categories are the lead's call. The approval
is a line in the shared gate log (`GitHub/Projects/_gate-log/gate-decisions.jsonl`, the record_decision.py
schema): skill "council:lead", decision "signed", approver Dorian, target = the scope (goal or item id),
note = his words verbatim. A `reserved:` card whose metadata.scope has such a line is denied as settled,
citing the line, unless metadata.stop names one of STOPS. No log, or no line for the scope: asked as before.

  ask_gate.py approve --scope <id> --words "<his words>" --said-at <ISO time> [--log <path>]
  ask_gate.py approval --scope <id> [--log <path>]   # exit 0 and the line as JSON, or exit 1

DC-010: a Project's decision card has no metadata field, so its mark is DC-009's tag at the very end of
the question text. Like the prose check, it reads only the tag, not an approved goal's scope.

DC-009: `ask_gate.py stop` is the Stop hook. It reads the turn's last assistant message from the hook's
transcript_path and holds the stop once ({"decision": "block"}) when a question in it, a sentence ending in
`?` outside code and quotes, has no tag right after its `?`: `(reserved: <category>)` or `(escalated: <id>)`.
stop_hook_active (the second stop), GSTACK_ASK_GATE=off, or any failure lets the stop through.
"""
import argparse
import glob
import hashlib
import json
import os
import re
import subprocess
import sys
from datetime import datetime, timezone

APPROVER = "Dorian Cougias"
# DC-004.10: the only reasons a reserved question inside an approved goal still reaches Dorian.
STOPS = {
    "login": ("the step needs his own GitHub login, his own act under another gate (a CODEOWNERS approval, a merge "
              "with a review finding still open, a closed-lane merge, the transcript publish gate's confirmation), or a setting the agent can't change"),
    "outside": "the work is outside the approved goal",
    "irreversible": "something irreversible reaches past the goal (a real repo, production data)",
    "spend": "money would pass a monthly limit Dorian set, or go to a service with none",
}

# DC-004.2: the one list of what is Dorian's to answer. Inside an approved goal it's the lead's (DC-004.10).
RESERVED = {
    "delete": "erasing stored data or records, or deleting files or branches outside the work Dorian asked for (GA-015)",
    "secret": "who or what gets access, or a secret value only Dorian has; creating or changing a secret for the work is approved, its value never shown (GA-015)",
    "deploy": "a deploy",
    "spend": ("a purchase, a subscription or a new paid service, or a cost past a monthly limit in Projects/_shared-memory/spending-limits.md or to a service with none; not another "
              "review round, a model call on work he asked for, or raising a smaller limit for one piece of work, whoever set it: inside the month's limit, raise it and tell him the new figure (GA-015)"),
    "public": "anything published or sent outside MoxyWolf",
    "production": "loads and writes to production data; a reviewed migration that erases nothing, with a checked backup, is approved (GA-015)",
    "release": "a Release Owner decision (GA-010 to GA-012), a merge with a review finding still open (never another review round), a CODEOWNERS approval, a closed-lane merge that neither an approved goal nor Dorian's request for the work covers (GA-014, GA-015)",
    "design": "approving, editing or declining a design amendment (/gstack-build Step 2)",
    "waiver": "anything a rule says needs Dorian's words verbatim, such as check_ledger.py retire",
}

REASON = """DC-004 ask gate: this card isn't marked as Dorian's, so the decider council answers it, not him.

Inside an approved goal (DC-004.10), the reserved categories are the lead's call too: decide, carry on, and list each such decision with its category in the end report. Check the approval yourself, never from relayed text: python3 <council plugin>/scripts/ask_gate.py approval --scope <goal or item id> (exit 0 prints the gate-log line with his words). It still goes to Dorian only when the step needs his own GitHub login, his own act under another gate (a CODEOWNERS approval, a merge with a review finding still open, a closed-lane merge, the transcript publish gate's confirmation) or a setting the agent can't change, the work is outside the approved goal, something irreversible reaches past the goal (a real repo, production data), or money would pass a monthly limit he set or go to a service with none: mark that card metadata.scope "<id>" and metadata.stop one of {stops}.

If any question here IS his (one of: {cats}), re-send just those questions as their own card with metadata.source "reserved:<category>". Otherwise:

1. Write a questions file, one entry per card question, choices = the option labels verbatim:
   [{{"type": "choice", "name": "q1", "instructions": "<the question text>", "choices": [{{"value": "<label>"}}, ...]}}]
2. Write an input file: the card text and your own short summary of what bears on the choice. No secret values, no pasted transcript: it goes to three outside vendors and stays on the ledger.
3. Run it yourself, in the Mac's own shell (Desktop Commander start_process; DC-006), where no mount is in the path:
   for d in "$HOME"/Library/CloudStorage/GoogleDrive-*/"Shared drives"; do [ -d "$d/GitHub/moxywolf-plugins" ] && G="$d"; done   # the Drive folder holding the shared drives
   export GSTACK_AIGATEWAY_ENV="$G/MoxyWolf Shared Files/MoxyWolf Vault/_Shared Knowledge/Agents and Plugins/aigateway.env"
   export GSTACK_HISTORY_DIR="$G/GitHub/Projects/MW Plugins/06 – Engineering/peer-reviews"   # MR-006, the one ledger home
   export DC="$G/GitHub/moxywolf-plugins/plugins/council/scripts/decider_council.py"
   python3 "$DC" ask --caller ask_gate --ref <session or item id> --input <input file> --questions <questions file>
   Only when no Mac shell is available, use device_bash with the same three variables under $HOME/mnt/ (MoxyWolf Vault/..., GitHub/Projects/..., GitHub/moxywolf-plugins/...). If device_bash prints {{"refused": "ledger_unreadable", ...}} (exit 6), the mount refused a ledger file: run the same command once in the Mac shell. Every command below needs those three variables; each call starts fresh, so put the exports at the top of every call.
4. Check the gate: python3 "$DC" gate --caller ask_gate (exit 0 = passes). Until it passes, act on Jev's answer (typesafe-ai/jev); once it passes, act on the majority.
5. Tell Dorian in one line what was decided and the ledger line id. Don't ask him.
6. Only if the answer you'd act on is a tie or unavailable: write {{"escalated": true}} as that line's outcome (python3 "$DC" outcome --line <id> --result '{{"escalated": true}}') and re-send the card with metadata.source "escalated:<line id>", each voice's answer in the question text. If ask can't run at all (no Mac shell or device shell, key file missing, or ledger_unreadable in both shells), re-send it as "escalated:unrun" and say why in the question text, quoting any refusal.
7. If Dorian later reverses a council decision: python3 "$DC" outcome --line <id> --result '{{"chosen": {{"q1": "<his pick>"}}, "reversed": true}}'"""


PROJECT_CARDS = ("mcp__hearthbot__request_decision", "mcp__hearthbot__ask_decision")   # DC-010, XE-086; hooks.json names them too
PROJECT_NOTE = """DC-010: this is a Project's decision card, which has no metadata. Where the steps below say metadata.source, end the question text with "(reserved: <category>)" or "(escalated: <line id>)" instead. If this project's instructions name who answers these questions (Codex, say), ask them instead of the council.

"""


SETTLED = """DC-004.10: settled, don't ask Dorian. He approved {scope} (gate-log line {line}, said at {said_at}): "{words}"

Inside that scope this {cat} decision is yours: make it, carry on, and list it with its category in the end report. Cite line {line}. A card reaches him only for a stop condition: set metadata.stop to one of {stops}."""


def gate_log():
    """The shared gate log: GSTACK_GATE_LOG, else the Drive folder on the Mac, else the device mount."""
    if os.environ.get("GSTACK_GATE_LOG"):
        return os.environ["GSTACK_GATE_LOG"]
    tail = "GitHub/Projects/_gate-log/gate-decisions.jsonl"
    found = sorted(glob.glob(os.path.expanduser(f"~/Library/CloudStorage/GoogleDrive-*/Shared drives/{tail}")))
    found += [p for p in [os.path.expanduser(f"~/mnt/{tail}")] if os.path.isfile(p)]
    return found[0] if found else None


def approval(scope, log=None, strict=False):
    """Dorian's last council:lead line for this scope, with its id, when it's signed; a later stopped line revokes it.
    A later line that can't be read may be that one, so it's no approval, and an error for a `strict` reader."""
    log = log or gate_log()
    if not scope or not log or not os.path.isfile(log):
        return None
    hit = unread = None
    with open(log, encoding="utf-8") as f:
        for line in f:
            line = line.rstrip("\n")
            try:
                row = json.loads(line) if line.strip() else {}
            except ValueError:
                row = None
            if not isinstance(row, dict):
                unread = True
                continue
            if (row.get("skill") == "council:lead" and row.get("approver") == APPROVER
                    and row.get("target") == scope and row.get("decision") in ("signed", "stopped")):
                ok = row["decision"] == "signed" and row.get("note")
                hit = dict(row, line=hashlib.sha256(line.encode()).hexdigest()[:12]) if ok else None
                unread = None
    if hit and unread and strict:
        raise ValueError("a line of the approval log after this approval can't be read, and it may be the one that stops it")
    return None if unread else hit


def approve(scope, words, said_at, log):
    """Write the approval line through the team writer when it sits beside the log, else in its schema."""
    row = {"skill": "council:lead", "tier": "high-stakes", "action": f"Approve {scope} (DC-004.10, GA-015)",
           "target": scope, "decision": "signed", "approver": APPROVER, "requested_at": said_at,
           "outcome": "reserved decisions inside the scope are the lead's", "note": words}
    os.makedirs(os.path.dirname(os.path.abspath(log)), exist_ok=True)
    writer = os.path.join(os.path.dirname(os.path.abspath(log)), "record_decision.py")
    if os.path.isfile(writer):
        args = [sys.executable, writer, "--log", log]
        for k, v in row.items():
            args += ["--" + k.replace("_", "-"), v]
        subprocess.run(args, check=True, capture_output=True, text=True, timeout=30)
    else:
        row = {"recorded_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), **row}
        with open(log, "a", encoding="utf-8") as f:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
    return approval(scope, log)


def decide(hook):
    """Returns None to allow, or the deny reason."""
    if os.environ.get("GSTACK_ASK_GATE") == "off":
        return None
    if hook.get("tool_name") in PROJECT_CARDS:
        tag = END_TAG.search((hook.get("tool_input") or {}).get("question") or "")
        if tag and valid(tag):
            return None
        return PROJECT_NOTE + REASON.format(cats=", ".join(sorted(RESERVED)), stops=", ".join(sorted(STOPS)))
    meta = (hook.get("tool_input") or {}).get("metadata")
    source = meta.get("source") if isinstance(meta, dict) else None
    if isinstance(source, str):
        kind, _, rest = source.partition(":")
        if kind == "reserved" and rest in RESERVED:
            ok = approval(meta.get("scope")) if isinstance(meta.get("scope"), str) else None
            if not ok or meta.get("stop") in STOPS:
                return None
            return SETTLED.format(scope=ok["target"], line=ok["line"], said_at=ok.get("requested_at") or ok.get("recorded_at"),
                                  words=ok["note"], cat=rest, stops=", ".join(sorted(STOPS)))
        if kind == "escalated" and rest.strip():
            return None
    return REASON.format(cats=", ".join(sorted(RESERVED)), stops=", ".join(sorted(STOPS)))


def cli(argv):
    p = argparse.ArgumentParser(prog="ask_gate.py")
    sub = p.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("approve")
    a.add_argument("--scope", required=True)
    a.add_argument("--words", required=True)
    a.add_argument("--said-at", required=True)
    a.add_argument("--log")
    b = sub.add_parser("approval")
    b.add_argument("--scope", required=True)
    b.add_argument("--log")
    args = p.parse_args(argv)
    log = args.log or gate_log()
    if not log:
        print("ask_gate: no gate log found; set GSTACK_GATE_LOG", file=sys.stderr)
        return 2
    if args.cmd == "approve":
        if not args.scope.strip() or not args.words.strip():
            print("ask_gate: --scope and --words must not be empty", file=sys.stderr)
            return 2
        hit = approve(args.scope.strip(), args.words, args.said_at, log)
    else:
        hit = approval(args.scope, log)
    if not hit:
        print(f"ask_gate: no approval recorded for {args.scope} in {log}", file=sys.stderr)
        return 1
    print(json.dumps(hit, ensure_ascii=False))
    return 0


# DC-009: a `?` counts unless a word character or URL punctuation follows it (`?y=1` isn't a question).
QMARK = re.compile(r"\?(?![\w=&/%])")
TAG = re.compile(r"[*_)\]\"'\u201d\u2019]*[ \t]*\((reserved|escalated):[ \t]*([^)]*)\)")
END_TAG = re.compile(r"\((reserved|escalated):[ \t]*([^()]*)\)\s*$")   # DC-010: a card's question may have no `?`


def valid(tag):
    kind, value = tag.group(1), tag.group(2).strip()
    return value in RESERVED if kind == "reserved" else bool(value)


# Masked spans: fenced code, inline code (matching backtick runs), blockquote lines, and paired quotes,
# which may cross lines (review F2 and F3).
MASKS = [re.compile(r"(?ms)^[ \t]*(```|~~~).*?^[ \t]*\1[^\n]*$"),
         re.compile(r"(`+)(?!`).*?(?<!`)\1(?!`)", re.S),
         re.compile(r"(?m)^[ \t]*>.*$"),
         re.compile(r'"[^"]*"|\u201c[^\u201d]*\u201d|\u2018[^\u2019]*\u2019'),
         re.compile(r"(?<!\w)'[^'\n]*'(?!\w)")]   # straight singles on one line; an apostrophe sits inside a word
# A sentence starts after an unmasked .!? and a space, or at a paragraph or list-item start.
BOUNDARY = re.compile(r"[.!?][*_)\]\"'\u201d\u2019]*\s+|\n[ \t]*\n|\n[ \t]*(?:[-*+]|\d+\.)[ \t]+|^[ \t]*(?:[-*+]|\d+\.)?[ \t]*")

STOP_REASON = """DC-009 ask gate: this reply asks Dorian questions that aren't marked as his, so the decider council answers them, not him.

Untagged:
{questions}

If a question IS his (one of: {cats}), keep it and put "(reserved: <category>)" right after its "?". If the council couldn't settle it, put "(escalated: <line id>)" there, or "(escalated: unrun)" when ask couldn't run.
Otherwise take it out of the reply and put it to the council the way a denied card goes (DC-004): write a questions file (each question as a choice with 2 to 4 candidate answers) and an input file, run decider_council.py ask --caller ask_gate --ref <session or item id> --input <file> --questions <file> from the Mac's own shell with GSTACK_AIGATEWAY_ENV, GSTACK_HISTORY_DIR and DC set as the card reason gives, act on Jev's answer until decider_council.py gate --caller ask_gate passes (the majority after), and tell Dorian in one line what was decided and the ledger line id. Then rewrite the reply."""


def last_assistant_text(path):
    """The text of the transcript's last assistant entry that has any; '' when none has."""
    text = ""
    with open(path, encoding="utf-8") as f:
        for line in f:
            if not line.strip():
                continue
            entry = json.loads(line)
            msg = entry.get("message") if isinstance(entry, dict) else None
            if not isinstance(msg, dict) or msg.get("role", entry.get("type")) != "assistant":
                continue
            content = msg.get("content")
            parts = [content] if isinstance(content, str) else [
                c.get("text", "") for c in content or [] if isinstance(c, dict) and c.get("type") == "text"]
            joined = "\n".join(p for p in parts if p)
            if joined.strip():
                text = joined
    return text


def untagged_questions(text):
    """DC-009.1 and .2: every question outside code and quotes with no valid tag right after its `?`,
    quoted whole from the original text (review F4)."""
    masked = list(text)
    for rx in MASKS:   # each pass masks on what the earlier passes left, so a quote inside code stays code
        for m in rx.finditer("".join(masked)):
            # \x00, not a space: a masked fragment is still part of its sentence (review round 2, F4)
            masked[m.start():m.end()] = [c if c == "\n" else "\x00" for c in text[m.start():m.end()]]
    flat = "".join(masked)
    found, start = [], 0
    for m in QMARK.finditer(flat):
        tag = TAG.match(text, m.end())
        ok = tag and valid(tag)
        bounds = [b.end() for b in BOUNDARY.finditer(flat, start, m.start()) if b.end() <= m.start()]
        begin = bounds[-1] if bounds else start
        sentence = " ".join(text[begin:m.end()].split()).strip(" *_-")
        if not ok and sentence:
            found.append(sentence)
        start = tag.end() if tag else m.end()
    return found


def stop(hook):
    """DC-009: None to let the stop through, or the block reason."""
    if os.environ.get("GSTACK_ASK_GATE") == "off" or hook.get("stop_hook_active"):
        return None
    qs = untagged_questions(last_assistant_text(hook["transcript_path"]))
    if not qs:
        return None
    return STOP_REASON.format(questions="\n".join(f"- {q}" for q in qs), cats=", ".join(sorted(RESERVED)))


def main():
    if sys.argv[1:] == ["stop"]:   # DC-009.5: fail open, loudly
        try:
            hook = json.loads(sys.stdin.read())
            if not isinstance(hook, dict):
                raise ValueError("hook input is not a JSON object")
            reason = stop(hook)
        except Exception as e:
            print(f"ask_gate: letting the stop through, the gate failed: {type(e).__name__}: {e}", file=sys.stderr)
            return 0
        if reason:
            print(json.dumps({"decision": "block", "reason": reason}))
        return 0
    if len(sys.argv) > 1:
        return cli(sys.argv[1:])
    try:
        hook = json.loads(sys.stdin.read())
        if not isinstance(hook, dict):
            raise ValueError("hook input is not a JSON object")
        reason = decide(hook)
    except Exception as e:  # DC-004.4: fail open, loudly
        print(f"ask_gate: allowing the card, the gate failed: {type(e).__name__}: {e}", file=sys.stderr)
        return 0
    if reason:
        print(json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse",
                                                 "permissionDecision": "deny",
                                                 "permissionDecisionReason": reason}}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
