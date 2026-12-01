# DC-004 criterion 8: the ask gate in a live Cowork session

Recorded 2026-11-30, in a cloud Cowork session on the MW Plugins project (session 01JPBmVWsmDTdHj2LnM8cTUa), with council 0.19.0 synced into the session. `plugins/council/hooks/hooks.json` in that copy carries the `AskUserQuestion` matcher that runs `ask_gate.py`, at main `f7ee43a`.

## 1. An unmarked card is denied and goes to the council

The session sent one AskUserQuestion card with no `metadata.source`:

> DC-004 live check: what format should the criterion 8 evidence file under docs/evidence/ in moxywolf-plugins take?
> Options: "Markdown record", "Markdown + raw JSON"

The card never reached Dorian. The tool call came back as a hook error whose text opens:

```
PreToolUse:AskUserQuestion hook error: DC-004 ask gate: this card isn't marked as Dorian's, so the decider council answers it, not him.
```

The rest of the text is `REASON` from `plugins/council/scripts/ask_gate.py`, word for word, with the reserved categories filled in: delete, deploy, design, production, public, release, secret, spend, waiver.

Following that text, the session ran `decider_council.py ask --caller ask_gate --ref dc004-live-2026-11-30` through device_bash with the gateway key on the shared drive:

- Ledger line `e16dbb46b6a1`, at 2026-11-30T23:57:04Z, written to `MW Plugins/06 – Engineering/peer-reviews/decisions/202611.jsonl` in MoxyWolfLLC/Projects on the shared drive.
- Quorum full: typesafe-ai/jev, perplexity/pplx-decider-v1.2 and openai/gpt-6-luna-decisions all answered "Markdown record".
- `gate --caller ask_gate` didn't pass yet (`insufficient_history`, 0 of 20 lines), so the session acted on Jev's answer, the same one. Outcome recorded with `outcome --line e16dbb46b6a1 --result '{"chosen": {"q1": "Markdown record"}}'`.

This file is the format the council chose.

## 2. A reserved:design card reaches Dorian

The session then sent one card with `metadata.source` set to `reserved:design`:

> DC-004 criterion 8 test card: this card is marked reserved:design only to prove a reserved card gets past the gate and reaches you. Nothing depends on the answer. Did it reach you?

The gate let it through. Dorian answered it from his side in the same session, using the free-text option (he passed along a report from another session). A reply can only come from a card he saw.

## Not shown here

The run uses the gate as it shipped in `f7ee43a`. It doesn't exercise `GSTACK_ASK_GATE=off` or a card marked `escalated:<id>`; `plugins/council/scripts/test_ask_gate.py` covers those.
