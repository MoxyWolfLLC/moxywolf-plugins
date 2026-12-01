# DC-004.6: the team rule, as it will be committed to MoxyWolfLLC/Projects

This is the text of `_shared-memory/feedback_questions_go_to_council.md` and its `INDEX.md` line, committed locally in a Projects clone as `e60af2a` and pushed only after this pull request merges, so the rule never points at an `ask_gate.py` that is not on main. It is here so the review can read it (review `dsecnrwx` F2).

## INDEX.md line (under *Goal mode and Dorian's approvals*)

- [Questions that aren't Dorian's go to the council, not to him](feedback_questions_go_to_council.md) – test every question, card or prose, against the reserved list in `council/scripts/ask_gate.py` (delete, secret, deploy, spend, public, production, release, design, waiver). Not reserved: put it to the decider council as `ask_gate`, act on the answer, tell him in one line. Ask him only on a tie or an unavailable answer. The council's hook enforces this for cards (DC-004); this rule is the only check on prose questions. Added 2026-11-30.

## feedback_questions_go_to_council.md

````markdown
---
name: Questions that aren't Dorian's go to the council, not to him
description: Before asking Dorian anything, in a question card or in prose, test it against the reserved list (delete, secret, deploy, spend, public, production, release, design, waiver). A question that isn't reserved goes to the decider council as caller ask_gate and the session acts on the answer. The council's PreToolUse hook enforces this for cards (DC-004); this rule covers prose questions, which no hook sees. Established 2026-11-30.
type: feedback
scope: team-shared
established: 2026-11-30
---

## The rule

Dorian, 2026-11-30: "I'm still getting asked questions in Claude CoWork when those questions should be going to a swarm of other agents to build consensus. We need to fix that."

1. Before you ask Dorian anything, check it against the reserved list in `moxywolf-plugins/plugins/council/scripts/ask_gate.py` (`RESERVED`): `delete`, `secret`, `deploy`, `spend`, `public`, `production`, `release`, `design`, `waiver`. You, the session asking, make that call.
2. **Reserved:** ask him. On a card, set `metadata.source` to `reserved:<category>`. A card holds only reserved questions; put routine ones on a separate path.
3. **Not reserved:** don't ask him, in a card or in prose. Put it to the decider council as caller `ask_gate` (the deny reason `ask_gate.py` prints gives the exact steps), act on Jev's answer until `decider_council.py gate --caller ask_gate` passes and on the majority after, and tell him in one line what was decided and the ledger line id.
4. **The council can't settle it** (a tie or an unavailable answer on the one you'd act on, or `ask` can't run): then ask him, with each voice's answer, as `escalated:<line id>` or `escalated:unrun`.
5. When he reverses a council decision, write the outcome with his pick (`{"chosen": {...}, "reversed": true}`). `/session-end` closes the rest.

## Why

A routine judgment call (which layout, which of two fixes, which wording) is cheap to get wrong and cheap to redo, and every one that reaches him costs his attention. The council costs cents and leaves a ledger line that shows later whether it was right.

## Where it's enforced

DC-004 in `moxywolf-plugins/DESIGN.md`: `plugins/council/hooks/hooks.json` runs `ask_gate.py` before every `AskUserQuestion` card and denies any card not marked `reserved:` or `escalated:`. No hook sees a question written in a reply, so this rule is the only check on those.
````
