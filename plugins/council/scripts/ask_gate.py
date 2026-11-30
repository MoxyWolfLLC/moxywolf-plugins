#!/usr/bin/env python3
"""DC-004: the ask gate. PreToolUse hook on AskUserQuestion.

A question card reaches Dorian only when it's marked as his (reserved:<category>) or the
council couldn't settle it (escalated:<line id>). Every other card is denied, and the deny
reason tells the session how to put it to the decider council instead.

Reads the hook JSON on stdin. Allow = exit 0 with no output. Deny = exit 0 with
hookSpecificOutput.permissionDecision "deny". Input that isn't JSON, or any exception,
allows the card: a broken gate must not stop Dorian from being asked (DC-004.4).
GSTACK_ASK_GATE=off allows every card.
"""
import json
import os
import sys

# DC-004.2: the one list of what is Dorian's to answer.
RESERVED = {
    "delete": "deleting files, data, branches or records",
    "secret": "credentials and keys",
    "deploy": "a deploy",
    "spend": "any new cost or a budget change",
    "public": "anything published or sent outside MoxyWolf",
    "production": "migrations, loads, writes to production data",
    "release": "a Release Owner decision (GA-010 to GA-012), a rounds exception, a CODEOWNERS approval, a goal PR into main",
    "design": "approving, editing or declining a design amendment (/gstack-build Step 2)",
    "waiver": "anything a rule says needs Dorian's words verbatim, such as check_ledger.py retire",
}

REASON = """DC-004 ask gate: this card isn't marked as Dorian's, so the decider council answers it, not him.

If any question here IS his (one of: {cats}), re-send just those questions as their own card with metadata.source "reserved:<category>". Otherwise:

1. Write a questions file, one entry per card question, choices = the option labels verbatim:
   [{{"type": "choice", "name": "q1", "instructions": "<the question text>", "choices": [{{"value": "<label>"}}, ...]}}]
2. Write an input file: the card text and your own short summary of what bears on the choice. No secret values, no pasted transcript: it goes to three outside vendors and stays on the ledger.
3. Run it yourself. In a cloud session use device_bash (the gateway key lives on the device):
   export GSTACK_AIGATEWAY_ENV="$HOME/mnt/MoxyWolf Vault/_Shared Knowledge/Agents and Plugins/aigateway.env"
   export GSTACK_HISTORY_DIR="$HOME/mnt/GitHub/Projects/MW Plugins/06 – Engineering/peer-reviews"   # MR-006, the one ledger home
   export DC="$HOME/mnt/GitHub/moxywolf-plugins/plugins/council/scripts/decider_council.py"
   python3 "$DC" ask --caller ask_gate --ref <session or item id> --input <input file> --questions <questions file>
   (On the Mac, set the same three variables to the Drive paths of the same files.) Every command below needs those three variables; each device_bash call starts fresh, so put the exports at the top of every call.
4. Check the gate: python3 "$DC" gate --caller ask_gate (exit 0 = passes). Until it passes, act on Jev's answer (typesafe-ai/jev); once it passes, act on the majority.
5. Tell Dorian in one line what was decided and the ledger line id. Don't ask him.
6. Only if the answer you'd act on is a tie or unavailable: write {{"escalated": true}} as that line's outcome (python3 "$DC" outcome --line <id> --result '{{"escalated": true}}') and re-send the card with metadata.source "escalated:<line id>", each voice's answer in the question text. If ask can't run at all (no device shell, key file missing), re-send it as "escalated:unrun" and say why in the question text.
7. If Dorian later reverses a council decision: python3 "$DC" outcome --line <id> --result '{{"chosen": {{"q1": "<his pick>"}}, "reversed": true}}'"""


def decide(hook):
    """Returns None to allow, or the deny reason."""
    if os.environ.get("GSTACK_ASK_GATE") == "off":
        return None
    meta = (hook.get("tool_input") or {}).get("metadata")
    source = meta.get("source") if isinstance(meta, dict) else None
    if isinstance(source, str):
        kind, _, rest = source.partition(":")
        if kind == "reserved" and rest in RESERVED:
            return None
        if kind == "escalated" and rest.strip():
            return None
    return REASON.format(cats=", ".join(sorted(RESERVED)))


def main():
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
