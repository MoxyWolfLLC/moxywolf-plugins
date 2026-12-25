#!/usr/bin/env python3
"""GO-004.2: the runner counts what a goal run spends and stops near the cap.

  goal_spend.py status <ledger> <GOAL.md>   exit 0 only when the run may take its next step; any
                                            other exit stops it (80% of a budget, the cap or Max
                                            calls, a ledger or brief it can't read, or a crash,
                                            which Python reports as 1), and prints the totals
  goal_spend.py raise <ledger> <GOAL.md> <provider> <new Spend cap> --month-spent <USD> --why "<reason>"
                                            GA-015: raise this run's cap, and that provider's budget
                                            by the same amount, without asking the owner, while the
                                            month stays inside the limit they set for the service

During a goal run the runner names a ledger file in GSTACK_GOAL_LEDGER and the dispatchers append
one JSON line per model call: the provider, the cost the provider reported for that call (null
when it reported none) and the transport. A subscription CLI, and a metered call that reports no
cost, count against Max calls. Outside a goal run GSTACK_GOAL_LEDGER is unset and record() does
nothing. The team key's own credit limit at the provider stays the backstop outside the agent.
"""
import fcntl
import json
import os
import re
import sys
from decimal import Decimal, InvalidOperation
from pathlib import Path

LEDGER_ENV = "GSTACK_GOAL_LEDGER"
STOP_AT = Decimal("0.8")
# GA-015: the service whose monthly limit each provider's dollars count against
SYSTEM = {"aigateway": "vercel", "anthropic": "claude", "claude": "claude", "codex": "codex"}


class Refused(Exception):
    pass


class LedgerError(BaseException):
    """Not an Exception, so a caller's `except Exception` can't swallow it: a goal run that can't
    count what it spent must not keep spending."""


def record(provider, cost, transport):
    """Append one call to the run's ledger; a write that fails raises LedgerError."""
    path = os.environ.get(LEDGER_ENV)
    if not path:
        return
    line = {"provider": str(provider).lower(), "cost": None if cost is None else str(cost), "transport": transport}
    try:
        with open(path, "a") as f:
            f.write(json.dumps(line) + "\n")
    except OSError as e:
        raise LedgerError(f"cannot record a model call in {path}: {e}")


def reported_cost(reply):
    """usage.cost from an AI Gateway reply, or None when the reply never arrived, didn't decode,
    or carried no cost: an attempt that can't be priced still counts against Max calls."""
    usage = reply.get("usage") if isinstance(reply, dict) else None
    return usage.get("cost") if isinstance(usage, dict) else None


def limits(brief_text):
    """({provider: budget}, cap, max_calls) from a goal brief that goal_brief.py check accepted."""
    # imported here, not at the top: peer_review imports this module for record(), and goal_brief
    # needs the repository's .github, which an installed plugin doesn't have
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from goal_brief import INT, MONEY, bullet_lines, sections
    b, errors = sections(brief_text), []
    budgets = {}
    for line in bullet_lines("Provider budgets", b.get("Provider budgets", ""), errors):
        name, _, amount = line.partition(":")
        budgets[name.strip().lower()] = Decimal(MONEY.match(amount.strip()).group(1))
    cap = Decimal(MONEY.match(b["Spend cap"].strip()).group(1))
    max_calls = int(INT.match(b["Max calls"].strip()).group(0))
    return budgets, cap, max_calls


def usd(text):
    try:
        n = Decimal(str(text).strip().lstrip("$").replace(",", ""))
    except InvalidOperation:
        n = None
    if n is None or not n.is_finite() or n < 0:
        raise Refused(f"{text!r} isn't an amount in dollars")
    return n


def month_limit(provider):
    """The owner's monthly limit for this provider's service, from the one private file that holds them, while
    their approval to spend inside it stands. Refused when any of that can't be read: then it's theirs to say."""
    import goal_guard as gg                                # here for the reason limits() gives
    try:
        if not gg.on_record("standing:spending"):
            raise Refused("the approval log has no standing:spending approval, or a later line stops it")
        file = gg.approval_log().parent.parent / "_shared-memory" / "spending-limits.md"
        text = file.read_text(encoding="utf-8")
    except (gg.Refused, OSError, UnicodeDecodeError) as e:
        raise Refused(f"the monthly limits can't be read ({e})")
    rows = dict(re.findall(r"^\|\s*([\w ]+?)\s*\|\s*(\$[\d,.]+)\s*\|", text.lower(), re.M))
    system = SYSTEM.get(provider)
    if system not in rows:
        raise Refused(f"there's no monthly limit for {system or provider}; the owner sets one")
    return system, usd(rows[system])


def room(provider, extra, month_spent):
    """GA-015: refuse `extra` dollars that would take the month past the owner's limit. `month_spent` is what
    the service has cost this calendar month across every project, as the agent read it; no code can check it."""
    system, limit = month_limit(provider)
    after = usd(month_spent) + extra
    if after > limit:
        raise Refused(f"${after} would go past the ${limit} a month for {system}; that is the owner's to decide")
    return system, limit


def raises(ledger):
    f = Path(f"{ledger}.raises")
    return [json.loads(x) for x in f.read_text().splitlines()] if f.exists() else []


def can_raise(ledger, brief_text):
    """Is this stop one the agent tries `raise` on first? Until a refusal is kept, yes, unless it's Max calls."""
    stop, reasons, totals = status(ledger, brief_text)
    return bool(stop and totals and not any("Max calls" in r for r in reasons) and not any("refused" in r for r in raises(ledger)))


def raise_limit(ledger, brief_text, provider, to, month_spent, why):
    if not Path(ledger).is_file():
        raise Refused(f"there's no spend ledger at {ledger}")
    with open(f"{ledger}.raises", "a") as f:
        fcntl.flock(f, fcntl.LOCK_EX)                      # two at once would each find the same room in the month
        return _raise_limit(f, ledger, brief_text, provider, to, month_spent, why)


def _raise_limit(kept, ledger, brief_text, provider, to, month_spent, why):
    stop, reasons, totals = status(ledger, brief_text)
    if not totals:
        raise Refused("; ".join(reasons))
    done = raises(ledger)
    cap = limits(brief_text)[1] + sum(Decimal(r["by"]) for r in done if "by" in r)
    to = usd(to)
    if to <= cap:
        raise Refused(f"${to} doesn't raise the ${cap} limit")
    extra = to - Decimal(totals["total"])
    usd(month_spent)                                       # a typing mistake is refused before it's kept
    row = {"provider": provider, "month_spent": str(month_spent), "why": why}
    try:
        system, limit = room(provider, extra, month_spent)
    except Refused as e:
        kept.write(json.dumps({**row, "refused": str(e)}) + "\n")   # so the run stops and asks instead of waiting here
        raise
    kept.write(json.dumps({**row, "by": str(to - cap)}) + "\n")
    return (f"raised this work's limit from ${cap} to ${to}: ${totals['total']} of it is spent, and {system} is at ${month_spent} of "
            f"${limit} this month. Tell the owner the new figure in your next update; don't ask")


def status(ledger, brief_text):
    """(stop, reasons, totals). Fails closed: a missing or malformed ledger is a stop."""
    try:
        budgets, cap, max_calls = limits(brief_text)
    except (KeyError, AttributeError, InvalidOperation) as e:
        return True, [f"the brief's Spend cap, Provider budgets or Max calls can't be read ({e!r})"], {}
    try:
        entries = [json.loads(line) for line in Path(ledger).read_text().splitlines() if line.strip()]
        spent, calls = {}, 0
        for e in entries:
            if e["cost"] is None or e["transport"] == "subscription":
                calls += 1
            if e["cost"] is not None:
                c = Decimal(e["cost"])
                if not c.is_finite() or c < 0:
                    raise ValueError(f"cost {e['cost']}")
                spent[e["provider"]] = spent.get(e["provider"], Decimal(0)) + c
    except (OSError, ValueError, KeyError, TypeError, InvalidOperation) as e:
        return True, [f"the spend ledger {ledger} can't be read ({e}); a run that can't count stops"], {}
    # XE-089: a goal approved before the move named its budget openrouter; the same calls now go through aigateway
    old = "aigateway" not in budgets and "openrouter" in budgets
    if old and "aigateway" in spent:
        spent["openrouter"] = spent.get("openrouter", Decimal(0)) + spent.pop("aigateway")
    try:
        for r in raises(ledger):                           # GA-015
            if "by" in r:
                p = "openrouter" if old and r["provider"] == "aigateway" else r["provider"]
                budgets[p] = budgets.get(p, Decimal(0)) + Decimal(r["by"])
                cap += Decimal(r["by"])
    except (OSError, ValueError, KeyError, TypeError, InvalidOperation) as e:
        return True, [f"the raised limits {ledger}.raises can't be read ({e})"], {}
    reasons = []
    for p, amount in sorted(spent.items()):
        if p not in budgets:
            reasons.append(f"{p} was charged ${amount} and has no Provider budget")
        elif amount >= STOP_AT * budgets[p]:
            reasons.append(f"{p} spent ${amount} of its ${budgets[p]} budget (stop at 80%)")
    total = sum(spent.values(), Decimal(0))
    if total >= STOP_AT * cap:
        reasons.append(f"spent ${total} of the ${cap} Spend cap (stop at 80%)")
    if calls >= STOP_AT * max_calls:
        reasons.append(f"{calls} of {max_calls} Max calls used (stop at 80%)")
    return bool(reasons), reasons, {"entries": len(entries), "spent": {k: str(v) for k, v in spent.items()},
                                    "total": str(total), "calls": calls}


def main(argv):
    if argv[:1] == ["status"] and len(argv) == 3:
        try:
            brief = Path(argv[2]).read_text()
        except OSError as e:
            print(f"STOP: the brief can't be read ({e})")
            return 1
        stop, reasons, totals = status(argv[1], brief)
        print(f"examined {totals.get('entries', 0)} ledger entries: {json.dumps(totals)}")
        for r in reasons:
            print("STOP:", r)
        return 1 if stop else 0
    if argv[:1] == ["raise"] and len(argv) == 9 and argv[5::2] == ["--month-spent", "--why"]:
        try:
            print(raise_limit(argv[1], Path(argv[2]).read_text(), argv[3].lower(), argv[4], argv[6], argv[8]))
            return 0
        except (Refused, OSError, ValueError) as e:
            print(f"REFUSED: {e}", file=sys.stderr)
            return 1
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
