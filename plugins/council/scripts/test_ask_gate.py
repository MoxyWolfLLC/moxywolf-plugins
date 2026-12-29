#!/usr/bin/env python3
"""DC-004.7: ask_gate.py run as the hook runs it, a subprocess reading hook JSON on stdin."""
import hashlib
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

GATE = Path(__file__).with_name("ask_gate.py")
sys.path.insert(0, str(GATE.parent))
from ask_gate import RESERVED  # noqa: E402


def card(source=None, metadata=True):
    ti = {"questions": [{"question": "Which file layout?", "header": "Layout", "multiSelect": False,
                         "options": [{"label": "flat"}, {"label": "nested"}]}]}
    if metadata is not True:
        if metadata is not None:
            ti["metadata"] = metadata
    else:
        ti["metadata"] = {} if source is None else {"source": source}
    return {"hook_event_name": "PreToolUse", "tool_name": "AskUserQuestion", "tool_input": ti}


def run(stdin, **env):
    e = {k: v for k, v in os.environ.items() if k not in ("GSTACK_ASK_GATE", "GSTACK_GATE_LOG")}
    e.update(env)
    return subprocess.run([sys.executable, str(GATE)], input=stdin, capture_output=True, text=True, env=e, timeout=30)


class AskGate(unittest.TestCase):
    def assertAllowed(self, r):
        self.assertEqual((r.returncode, r.stdout), (0, ""), r.stderr)

    def assertDenied(self, r):
        self.assertEqual(r.returncode, 0, r.stderr)
        out = json.loads(r.stdout)["hookSpecificOutput"]
        self.assertEqual((out["hookEventName"], out["permissionDecision"]), ("PreToolUse", "deny"))
        return out["permissionDecisionReason"]

    def test_each_reserved_category_is_allowed(self):
        self.assertEqual(sorted(RESERVED), sorted(["delete", "secret", "deploy", "spend", "public",
                                                   "production", "release", "design", "waiver"]))
        for c in RESERVED:
            with self.subTest(c):
                self.assertAllowed(run(json.dumps(card(f"reserved:{c}"))))

    def test_an_unmarked_card_is_denied_and_routed_to_the_council(self):
        reason = self.assertDenied(run(json.dumps(card())))
        # F1 (review dsecnrwx): every command is runnable as written, through the one path variable
        self.assertIn('export DC="$G/GitHub/moxywolf-plugins/plugins/council/scripts/decider_council.py"', reason)
        self.assertIn('python3 "$DC" ask --caller ask_gate', reason)
        self.assertIn('python3 "$DC" gate --caller ask_gate', reason)
        self.assertIn('python3 "$DC" outcome --line <id> --result \'{"escalated": true}\'', reason)
        self.assertIn('python3 "$DC" outcome --line <id> --result \'{"chosen": {"q1": "<his pick>"}, "reversed": true}\'', reason)
        for cmd in ("ask", "gate", "outcome"):
            self.assertNotIn(f" decider_council.py {cmd}", reason, "a bare command the shell can't find")
        self.assertIn("escalated:<line id>", reason)

    def test_the_reason_sends_the_council_to_the_mac_shell_first(self):
        # DC-006.2: the Mac's own shell first, device_bash only as the fallback, ledger_unreadable named
        reason = self.assertDenied(run(json.dumps(card())))
        mac, dev = reason.find("Mac's own shell"), reason.find("use device_bash")
        self.assertGreaterEqual(mac, 0, "the reason names the Mac's own shell")
        self.assertGreater(dev, mac, "device_bash comes after the Mac shell, as the fallback")
        self.assertIn("Desktop Commander", reason)
        self.assertIn('"refused": "ledger_unreadable"', reason)
        self.assertIn("run the same command once in the Mac shell", reason)
        self.assertIn('for d in "$HOME"/Library/CloudStorage/GoogleDrive-*/"Shared drives"', reason)

    def test_the_reason_says_an_approved_goal_covers_its_own_reserved_decisions(self):
        # DC-004.10: inside an approved goal the lead decides; only the four stop conditions reach Dorian
        reason = self.assertDenied(run(json.dumps(card())))
        self.assertIn("DC-004.10", reason)
        self.assertIn("approved goal", reason)
        for stop in ("his own GitHub login", "outside the approved goal", "irreversible", "a monthly limit he set"):
            self.assertIn(stop, reason)
        self.assertIn("ask_gate.py approval --scope", reason)

    def test_a_reserved_question_inside_a_recorded_goal_scope_does_not_reach_dorian(self):
        # DC-004.10: the approval is a line in the gate log, read by the gate itself, not relay text
        with tempfile.TemporaryDirectory() as d:
            log = Path(d) / "gate-decisions.jsonl"
            words = "I approve it fully. You need no further interaction on DC-004 from me"
            subprocess.run([sys.executable, str(GATE), "approve", "--scope", "GO-099", "--words", words,
                            "--said-at", "2026-12-03T06:04:00-08:00", "--log", str(log)], check=True,
                           capture_output=True, text=True, input="", timeout=30)
            line = log.read_text().splitlines()[-1]
            lid = hashlib.sha256(line.encode()).hexdigest()[:12]
            env = {"GSTACK_GATE_LOG": str(log)}
            inside = card("reserved:delete")
            inside["tool_input"]["metadata"]["scope"] = "GO-099"
            reason = self.assertDenied(run(json.dumps(inside), **env))
            self.assertIn(lid, reason)
            self.assertIn(words, reason)
            # a stop condition still reaches him
            for stop in ("login", "outside", "irreversible", "spend"):
                with self.subTest(stop):
                    s = card("reserved:delete")
                    s["tool_input"]["metadata"].update(scope="GO-099", stop=stop)
                    self.assertAllowed(run(json.dumps(s), **env))
            bad = card("reserved:delete")
            bad["tool_input"]["metadata"].update(scope="GO-099", stop="convenience")
            self.assertDenied(run(json.dumps(bad), **env))
            # no approval recorded for the scope, or no scope on the card: Dorian is asked, as before
            other = card("reserved:delete")
            other["tool_input"]["metadata"]["scope"] = "GO-100"
            self.assertAllowed(run(json.dumps(other), **env))
            self.assertAllowed(run(json.dumps(card("reserved:delete")), **env))
            # the helper's own check reads the same line
            r = subprocess.run([sys.executable, str(GATE), "approval", "--scope", "GO-099", "--log", str(log)],
                               capture_output=True, text=True, input="", timeout=30)
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertEqual(json.loads(r.stdout)["line"], lid)
            r = subprocess.run([sys.executable, str(GATE), "approval", "--scope", "GO-100", "--log", str(log)],
                               capture_output=True, text=True, input="", timeout=30)
            self.assertEqual(r.returncode, 1)

    def test_approve_goes_through_the_writer_beside_the_log(self):
        # review F1: record_decision.py's CLI contract (GitHub/Projects/_gate-log, 2026-10-28), copied as a stub:
        # the same flags and choices; it records its argv so the call is checked, not just the row.
        stub = '''import argparse, json, os, sys
p = argparse.ArgumentParser()
for f in ("--skill", "--action", "--approver"): p.add_argument(f, required=True)
p.add_argument("--tier", required=True, choices=["high-stakes", "side-effectful-gated"])
p.add_argument("--decision", required=True, choices=["edited", "overridden", "signed", "stopped"])
for f in ("--target", "--requested-at", "--outcome", "--note"): p.add_argument(f, default="")
p.add_argument("--log", required=True)
a = p.parse_args()
open(a.log + ".argv", "w").write(json.dumps(sys.argv[1:]))
row = {"recorded_at": "2026-12-03T14:30:47Z", "requested_at": a.requested_at, "skill": a.skill, "tier": a.tier,
       "action": a.action, "target": a.target, "decision": a.decision, "approver": a.approver, "outcome": a.outcome, "note": a.note}
open(a.log, "a").write(json.dumps(row, ensure_ascii=False) + "\\n")
'''
        with tempfile.TemporaryDirectory() as d:
            log = Path(d) / "gate-decisions.jsonl"
            (Path(d) / "record_decision.py").write_text(stub)
            r = subprocess.run([sys.executable, str(GATE), "approve", "--scope", "DC-004", "--words", "I approve it fully.",
                                "--said-at", "2026-12-03T06:04:00-08:00", "--log", str(log)],
                               capture_output=True, text=True, input="", timeout=30)
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertTrue((Path(d) / "gate-decisions.jsonl.argv").exists(), "approve didn't call the writer")
            out = json.loads(r.stdout)
            line = log.read_text().splitlines()[-1]
            self.assertEqual(out["line"], hashlib.sha256(line.encode()).hexdigest()[:12])
            self.assertEqual((out["skill"], out["decision"], out["approver"], out["target"], out["note"]),
                             ("council:lead", "signed", "Dorian Cougias", "DC-004", "I approve it fully."))

    def test_only_a_signed_lead_approval_by_dorian_counts(self):
        with tempfile.TemporaryDirectory() as d:
            log = Path(d) / "gate-decisions.jsonl"
            rows = [{"skill": "council:lead", "decision": "stopped", "approver": "Dorian Cougias", "target": "GO-099", "note": "no"},
                    {"skill": "board-deck:send", "decision": "signed", "approver": "Dorian Cougias", "target": "GO-099", "note": "yes"},
                    {"skill": "council:lead", "decision": "signed", "approver": "Someone Else", "target": "GO-099", "note": "yes"}]
            log.write_text("".join(json.dumps(r) + "\n" for r in rows) + "not json\n")
            inside = card("reserved:delete")
            inside["tool_input"]["metadata"]["scope"] = "GO-099"
            self.assertAllowed(run(json.dumps(inside), GSTACK_GATE_LOG=str(log)))

    def test_a_later_stopped_line_revokes_the_approval(self):
        # spec review A1: Dorian's last council:lead line for the scope decides
        with tempfile.TemporaryDirectory() as d:
            log = Path(d) / "gate-decisions.jsonl"
            row = {"skill": "council:lead", "approver": "Dorian Cougias", "target": "GO-099"}
            log.write_text(json.dumps(dict(row, decision="signed", note="go")) + "\n")
            inside = card("reserved:delete")
            inside["tool_input"]["metadata"]["scope"] = "GO-099"
            self.assertDenied(run(json.dumps(inside), GSTACK_GATE_LOG=str(log)))
            with log.open("a") as f:
                f.write(json.dumps(dict(row, decision="stopped", note="hold on")) + "\n")
            self.assertAllowed(run(json.dumps(inside), GSTACK_GATE_LOG=str(log)))

    def test_a_later_line_that_cant_be_read_may_be_the_one_that_stops_it(self):   # GA-015
        with tempfile.TemporaryDirectory() as d:
            log = Path(d) / "gate-decisions.jsonl"
            signed = json.dumps({"skill": "council:lead", "approver": "Dorian Cougias", "target": "GO-099", "decision": "signed", "note": "go"}) + "\n"
            inside = card("reserved:delete")
            inside["tool_input"]["metadata"]["scope"] = "GO-099"
            for damaged in ('{"skill": "council:lead", "decision": "sto\n', '"stopped"\n'):
                log.write_text(signed + damaged)
                self.assertAllowed(run(json.dumps(inside), GSTACK_GATE_LOG=str(log)))
                log.write_text(damaged + signed + "\n")
                self.assertDenied(run(json.dumps(inside), GSTACK_GATE_LOG=str(log)))

    def test_an_unknown_category_is_denied(self):
        self.assertDenied(run(json.dumps(card("reserved:convenience"))))
        self.assertDenied(run(json.dumps(card("reserved:"))))
        self.assertDenied(run(json.dumps(card("other-thing"))))

    def test_escalated_needs_an_id(self):
        self.assertAllowed(run(json.dumps(card("escalated:20261130-ab12"))))
        self.assertAllowed(run(json.dumps(card("escalated:unrun"))))
        self.assertDenied(run(json.dumps(card("escalated:"))))
        self.assertDenied(run(json.dumps(card("escalated:   "))))

    def test_a_card_with_no_metadata_or_a_bad_one_is_unmarked(self):
        self.assertDenied(run(json.dumps(card(metadata=None))))
        self.assertDenied(run(json.dumps(card(metadata="reserved:design"))))
        self.assertDenied(run(json.dumps(card(metadata={"source": 7}))))

    def test_malformed_input_is_allowed_with_stderr(self):
        for bad in ["", "not json", "[1, 2]"]:
            with self.subTest(bad):
                r = run(bad)
                self.assertAllowed(r)
                self.assertIn("ask_gate: allowing the card", r.stderr)

    def test_the_switch_turns_the_gate_off(self):
        self.assertAllowed(run(json.dumps(card()), GSTACK_ASK_GATE="off"))
        self.assertDenied(run(json.dumps(card()), GSTACK_ASK_GATE="on"))

    # DC-010: fired through hooks.json, as the harness does it, because the miss was the matcher and
    # not the script: the script refused this card all along and nothing ever called it.
    PROJECT_CARD = "mcp__hearthbot__request_decision"

    def fire(self, question, card=PROJECT_CARD):
        """Each PreToolUse command whose matcher names the project card tool, run on that card; the deny reasons."""
        root = GATE.parent.parent
        event = json.dumps({"hook_event_name": "PreToolUse", "tool_name": card, "tool_input": {
            "question": question, "recommended": 0, "update_type": "needs_you",
            "options": [{"label": "Flat", "consequence": "One folder."}, {"label": "Nested", "consequence": "Two."}]}})
        env = {k: v for k, v in os.environ.items() if k not in ("GSTACK_ASK_GATE", "GSTACK_GATE_LOG")}
        reasons = []
        for entry in json.loads((root / "hooks" / "hooks.json").read_text())["hooks"]["PreToolUse"]:
            if entry["matcher"] != "*" and card not in entry["matcher"].split("|"):
                continue
            for h in entry["hooks"]:
                r = subprocess.run(h["command"], shell=True, input=event, capture_output=True, text=True,
                                   env=dict(env, CLAUDE_PLUGIN_ROOT=str(root)), timeout=30)
                if r.stdout.strip():
                    reasons.append(self.assertDenied(r))
        return reasons

    def test_an_unmarked_project_card_is_denied_through_the_hook(self):
        reasons = self.fire("Choose the file layout for the helper")
        self.assertEqual(len(reasons), 1, "the project decision card reached him: no hook refused it")
        self.assertIn("(reserved: <category>)", reasons[0])   # the card has no metadata field to mark

    def test_the_project_chat_card_is_held_to_the_same_mark(self):   # XE-086
        chat = "mcp__hearthbot__ask_decision"
        self.assertEqual(len(self.fire("Choose the file layout for the helper", chat)), 1, "no hook refused the project chat's card")
        self.assertEqual(self.fire("Approve the extra $20? (reserved: spend)", chat), [])

    def test_a_marked_project_card_passes_through_the_hook(self):
        for q in ("Approve the extra $20? (reserved: spend)", "Choose the layout (escalated: 1a2b3c)",
                  "Choose the layout (escalated: unrun)  "):
            with self.subTest(q):
                self.assertEqual(self.fire(q), [])

    def test_a_bad_or_misplaced_project_mark_is_denied(self):
        for q in ("Choose the layout (reserved: layout)", "Choose the layout (escalated: )",
                  "(reserved: spend) Choose the layout"):
            with self.subTest(q):
                self.assertEqual(len(self.fire(q)), 1)

    def test_the_hook_is_declared_on_the_card_tool(self):
        h = json.loads((GATE.parent.parent / "hooks" / "hooks.json").read_text())["hooks"]["PreToolUse"]
        ask = [x for x in h if "AskUserQuestion" in x["matcher"].split("|")]  # DC-005.4: the lead gate sits beside it
        self.assertEqual(len(ask), 1)
        self.assertIn("scripts/ask_gate.py", ask[0]["hooks"][0]["command"])
        # F3 (review dsecnrwx): the loader auto-loads hooks/hooks.json; declaring it logs a duplicate (README)
        m = json.loads((GATE.parent.parent / ".claude-plugin" / "plugin.json").read_text())
        self.assertNotIn("hooks", m)



class StopGate(unittest.TestCase):
    """DC-009.7: ask_gate.py stop, run as the Stop hook runs it, on transcripts in a temporary folder."""

    def stop(self, text, active=False, transcript=True, stdin=None, **env):
        d = Path(tempfile.mkdtemp())
        t = d / "t.jsonl"
        if transcript:
            lines = [{"type": "user", "message": {"role": "user", "content": "go"}},
                     {"type": "assistant", "message": {"role": "assistant", "content": [{"type": "text", "text": "earlier?"}]}},
                     {"type": "assistant", "message": {"role": "assistant", "content": [{"type": "tool_use", "name": "Bash", "input": {}}]}},
                     {"type": "assistant", "message": {"role": "assistant", "content": [{"type": "text", "text": text}]}}]
            t.write_text("\n".join(json.dumps(x) for x in lines) + "\n")
        hook = {"hook_event_name": "Stop", "transcript_path": str(t), "stop_hook_active": active}
        e = {k: v for k, v in os.environ.items() if k != "GSTACK_ASK_GATE"}
        e.update(env)
        return subprocess.run([sys.executable, str(GATE), "stop"], input=json.dumps(hook) if stdin is None else stdin,
                              capture_output=True, text=True, env=e, timeout=30)

    def passed(self, r):
        self.assertEqual((r.returncode, r.stdout), (0, ""), r.stderr)

    def held(self, r):
        self.assertEqual(r.returncode, 0, r.stderr)
        out = json.loads(r.stdout)
        self.assertEqual(out["decision"], "block")
        self.assertIn("decider_council.py ask --caller ask_gate", out["reason"])
        return out["reason"]

    def test_an_untagged_question_is_held_and_quoted(self):
        reason = self.held(self.stop("Done. Which layout do you want, flat or nested?"))
        self.assertIn("Which layout do you want, flat or nested?", reason)
        self.assertIn("(reserved: <category>)", reason)

    def test_each_tag_form_passes(self):
        for cat in RESERVED:
            self.passed(self.stop(f"Should I merge #532? (reserved: {cat})"))
        self.passed(self.stop("Flat or nested? (escalated: 5b09e5193c35)"))
        self.passed(self.stop("Flat or nested? (escalated: unrun)"))
        self.passed(self.stop("**Merge it?** (reserved: release)"))

    def test_an_unknown_category_or_empty_id_is_held(self):
        self.held(self.stop("Merge it? (reserved: whim)"))
        self.held(self.stop("Merge it? (escalated: )"))

    def test_a_tag_covers_only_the_question_it_follows(self):
        reason = self.held(self.stop("Flat or nested? Merge it? (reserved: release)"))
        self.assertIn("Flat or nested?", reason)
        self.assertNotIn("Merge it?", reason)

    def test_code_and_quotes_are_not_questions(self):
        for text in ["Run this:\n```\nwhy?\n```\nDone.", "The flag is `--ask?` now.", "> Why are you asking me?\nNoted.",
                     'He said "why are you asking me?" and I fixed it.', "He said \u201cwhy?\u201d so I fixed it.",
                     "See https://example.com/a?b=1 for it."]:
            self.passed(self.stop(text))

    def test_no_question_passes(self):
        self.passed(self.stop("Merged. Nothing else to do."))

    def test_the_second_stop_always_passes(self):
        self.passed(self.stop("Which layout?", active=True))

    def test_the_switch_passes(self):
        self.passed(self.stop("Which layout?", GSTACK_ASK_GATE="off"))

    def test_a_broken_input_passes_loudly(self):
        r = self.stop("x", stdin="not json")
        self.passed(r)
        self.assertIn("ask_gate", r.stderr)
        r = self.stop("Which layout?", transcript=False)
        self.passed(r)
        self.assertIn("ask_gate", r.stderr)


class StopGateReview(StopGate):
    """DC-009 review 20261218-101137-60815d1-25pd78ho: F1/F8 adjacent tags, F2 multi-line quotes, F3 double
    backticks, F4 the reason quotes the whole question."""

    def test_an_adjacent_tag_is_read(self):
        self.passed(self.stop("Merge it?(reserved: release)"))
        self.held(self.stop("Merge it?(reserved: whim)"))
        self.held(self.stop("Merge it?(escalated: )"))
        self.held(self.stop("Why?(unrelated aside)"))

    def test_a_quote_across_lines_is_not_a_question(self):
        self.passed(self.stop('He said "Which layout?\nFlat or nested?" and I recorded it.'))
        self.passed(self.stop("She wrote \u2018why now?\u2019 in the doc."))

    def test_double_backtick_code_is_not_a_question(self):
        self.passed(self.stop("The literal is ``why?`` today."))

    def test_the_reason_quotes_the_whole_question(self):
        reason = self.held(self.stop("Done.\n\nWhich layout should\nwe use?"))
        self.assertIn("Which layout should we use?", reason)
        reason = self.held(self.stop('Should I choose "flat" or "nested"?'))
        self.assertIn('Should I choose "flat" or "nested"?', reason)


class StopGateReview2(StopGate):
    """DC-009 review round 2: F2 straight single quotes, F4 a question that starts with a quote or code."""

    def test_straight_single_quotes_are_quotes_and_apostrophes_are_not(self):
        self.passed(self.stop("She wrote 'why now?' in the doc."))
        self.held(self.stop("It's done, isn't it?"))

    def test_the_reason_keeps_a_leading_quote_or_code(self):
        reason = self.held(self.stop('"Flat" or "nested"?'))
        self.assertIn('"Flat" or "nested"?', reason)
        reason = self.held(self.stop("`--fast` or `--full`?"))
        self.assertIn("`--fast` or `--full`?", reason)

if __name__ == "__main__":
    unittest.main()
