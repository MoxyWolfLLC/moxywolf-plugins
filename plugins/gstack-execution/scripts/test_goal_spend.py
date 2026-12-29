"""GO-004.2: the runner counts what a goal run spends and stops near the cap. Stub server only;
no provider is called."""
import json
import os
import subprocess
import sys
import tempfile
import threading
import unittest
import time
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
import goal_spend as gs  # noqa: E402
import peer_review as pr  # noqa: E402
import test_aigateway_transport as tot  # noqa: E402  its stub server and canned replies

BRIEF = "## Spend cap\n$5\n\n## Provider budgets\n- aigateway: $3\n- gemini: $2\n\n## Max calls\n10\n"


class Ledger(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.ledger = Path(self.tmp.name, "spend.jsonl")
        self.ledger.write_text("")

    def tearDown(self):
        self.tmp.cleanup()

    def add(self, provider, cost, transport="aigateway", n=1):
        with open(self.ledger, "a") as f:
            for _ in range(n):
                f.write(json.dumps({"provider": provider, "cost": cost, "transport": transport}) + "\n")


class Status(Ledger):
    def test_under_eighty_percent_continues(self):
        self.add("aigateway", "1.00"); self.add("gemini", "0.50"); self.add("codex", None, "subscription", 3)
        stop, reasons, t = gs.status(self.ledger, BRIEF)
        self.assertEqual((stop, reasons), (False, []))
        self.assertEqual((t["entries"], t["total"], t["calls"]), (5, "1.50", 3))

    def test_an_empty_ledger_continues_and_says_so(self):
        self.assertEqual(gs.status(self.ledger, BRIEF)[:2], (False, []))

    def test_each_provider_stops_at_its_own_budget(self):
        self.add("gemini", "1.59")
        self.assertFalse(gs.status(self.ledger, BRIEF)[0])
        self.add("gemini", "0.01")                                         # $1.60 of $2 is 80%
        stop, reasons, _ = gs.status(self.ledger, BRIEF)
        self.assertTrue(stop)
        self.assertEqual(reasons, ["gemini spent $1.60 of its $2 budget (stop at 80%)"])
        self.ledger.write_text("")
        self.add("aigateway", "2.40")
        self.assertEqual(gs.status(self.ledger, BRIEF)[1], ["aigateway spent $2.40 of its $3 budget (stop at 80%)"])

    def test_max_calls_counts_subscriptions_and_unpriced_calls(self):
        self.add("codex", None, "subscription", 7)
        self.assertFalse(gs.status(self.ledger, BRIEF)[0])
        self.add("aigateway", None)                                       # metered, no cost reported
        stop, reasons, _ = gs.status(self.ledger, BRIEF)
        self.assertTrue(stop)
        self.assertEqual(reasons, ["8 of 10 Max calls used (stop at 80%)"])

    def test_a_charge_to_a_provider_with_no_budget_stops(self):
        self.add("anthropic", "0.01")
        self.assertEqual(gs.status(self.ledger, BRIEF)[1], ["anthropic was charged $0.01 and has no Provider budget"])

    def test_a_goal_approved_with_an_openrouter_budget_spends_it_through_the_gateway(self):
        """XE-089: both routes count against the one budget the goal was approved with."""
        old = BRIEF.replace("- aigateway: $3", "- openrouter: $3")
        self.assertNotEqual(old, BRIEF)
        self.add("openrouter", "1.00"); self.add("aigateway", "1.00")
        self.assertFalse(gs.status(self.ledger, old)[0])
        self.add("aigateway", "0.40")
        self.assertEqual(gs.status(self.ledger, old)[1], ["openrouter spent $2.40 of its $3 budget (stop at 80%)"])

    def test_a_ledger_that_cant_be_read_stops(self):
        for text in ("not json\n", json.dumps({"provider": "aigateway"}) + "\n",
                     json.dumps({"provider": "aigateway", "cost": "-1", "transport": "aigateway"}) + "\n",
                     json.dumps({"provider": "aigateway", "cost": "NaN", "transport": "aigateway"}) + "\n"):
            with self.subTest(text=text):
                self.ledger.write_text(text)
                stop, reasons, _ = gs.status(self.ledger, BRIEF)
                self.assertTrue(stop)
                self.assertIn("can't be read", reasons[0])
        self.ledger.unlink()
        self.assertTrue(gs.status(self.ledger, BRIEF)[0])

    def test_cli_exit_zero_is_the_only_continue(self):
        brief = Path(self.tmp.name, "GOAL.md"); brief.write_text(BRIEF)
        run = lambda *a: subprocess.run([sys.executable, gs.__file__, "status", *a], capture_output=True, text=True)
        self.assertEqual(run(str(self.ledger), str(brief)).returncode, 0)
        self.add("gemini", "1.60")
        r = run(str(self.ledger), str(brief))
        self.assertEqual(r.returncode, 1)
        self.assertIn("STOP: gemini spent", r.stdout)
        self.assertEqual(run(str(self.ledger), str(brief) + ".missing").returncode, 1)


MODE = {"delay": 0, "raw": None}


LIMITS = "# Limits\n\n| System | Dollars a month |\n| --- | --- |\n| Vercel | $900 |\n| Claude | $900 |\n"


def standing(root, limits=LIMITS, decision="signed"):
    """GA-015: a Projects folder with the owner's monthly limits and the approval to spend within them."""
    (root / "_gate-log").mkdir(parents=True, exist_ok=True); (root / "_shared-memory").mkdir(exist_ok=True)
    if limits is not None:
        (root / "_shared-memory" / "spending-limits.md").write_text(limits)
    log = root / "_gate-log" / "gate-decisions.jsonl"
    log.write_text(json.dumps({"skill": "council:lead", "approver": "Dorian Cougias", "target": "standing:spending",
                               "decision": decision, "requested_at": "2026-12-24T21:46:00Z", "note": "private words"}) + "\n")
    return {"GSTACK_GATE_LOG": str(log)}


class Raise(Ledger):
    """GA-015: a work limit inside the month's is the agent's to raise. The case: a $40 limit with $40.78
    spent, in a month far under its limit, was put to the owner as a question."""
    WORK = "## Spend cap\n$40\n\n## Provider budgets\n- aigateway: $40\n\n## Max calls\n10\n"

    def setUp(self):
        super().setUp()
        self.live(standing(Path(self.tmp.name, "Projects")))
        self.add("aigateway", "40.78")

    def live(self, env):
        p = mock.patch.dict(os.environ, env); p.start(); self.addCleanup(p.stop)

    def up(self, to="60", month="150", provider="aigateway", brief=None):
        return gs.raise_limit(self.ledger, brief or self.WORK, provider, to, month, "the review found two more faults")

    def test_the_work_limit_that_was_asked_about_is_raised_without_asking(self):
        self.assertTrue(gs.status(self.ledger, self.WORK)[0])
        self.assertTrue(gs.can_raise(self.ledger, self.WORK))              # so nothing goes to the owner
        said = self.up()
        self.assertIn("$40 to $60", said); self.assertNotIn("private words", said)
        self.assertEqual(gs.status(self.ledger, self.WORK)[:2], (False, []))
        self.add("aigateway", "8")                                         # the new limit stops at 80% as the old one did
        self.assertEqual(len(gs.status(self.ledger, self.WORK)[1]), 2)

    def test_past_the_months_limit_it_is_the_owners(self):
        self.up(month="880.78")                                            # 880.78 + 19.22 is exactly 900
        self.add("aigateway", "20")
        with self.assertRaisesRegex(gs.Refused, "past the \\$900 a month"):
            self.up(to="70", month="895")
        self.assertFalse(gs.can_raise(self.ledger, self.WORK))             # the refusal is kept, so the run asks

    def test_a_system_with_no_monthly_limit_a_missing_file_or_a_stopped_approval_is_the_owners(self):
        with self.assertRaisesRegex(gs.Refused, "no monthly limit"):
            self.up(provider="gemini")
        root = Path(self.tmp.name)
        for n, (kw, why) in enumerate([({"limits": None}, "can't be read"), ({"limits": "none yet"}, "no monthly limit"),
                                       ({"decision": "stopped"}, "standing:spending")]):
            with self.subTest(why):
                self.live(standing(root / str(n), **kw))
                Path(f"{self.ledger}.raises").unlink(missing_ok=True)
                self.assertTrue(gs.can_raise(self.ledger, self.WORK))      # nothing is refused yet, so the agent tries
                with self.assertRaisesRegex(gs.Refused, why):
                    self.up()
                self.assertFalse(gs.can_raise(self.ledger, self.WORK))     # and what refused it is kept

    def test_two_raises_at_once_are_judged_one_after_the_other(self):
        room, said = gs.room, []
        def slow(*a):
            time.sleep(0.3)                                                # both would have read the old limit by now
            return room(*a)
        def go():
            try:
                said.append(self.up(to="100", month="840.78"))             # leaves $59.22 to spend: exactly the month's $900
            except gs.Refused as e:
                said.append(str(e))
        with mock.patch.object(gs, "room", slow):
            both = [threading.Thread(target=go) for _ in range(2)]
            [t.start() for t in both]; [t.join() for t in both]
        self.assertEqual(sum("raised this work's limit" in s for s in said), 1, said)
        self.assertEqual([r["by"] for r in gs.raises(self.ledger)], ["60"])

    def test_a_bad_amount_or_a_lower_limit_is_refused(self):
        for to, month in (("40", "1"), ("30", "1"), ("60", "-1"), ("60", "unknown"), ("NaN", "1"), ("60", "NaN")):
            with self.subTest((to, month)), self.assertRaises(gs.Refused):
                self.up(to, month)
        self.assertTrue(gs.can_raise(self.ledger, self.WORK), "a typing mistake isn't the month's limit")

    def test_calls_and_an_unreadable_ledger_still_stop(self):
        self.add("codex", None, "subscription", 8)
        self.assertFalse(gs.can_raise(self.ledger, self.WORK))
        self.ledger.write_text("not json\n")
        self.assertFalse(gs.can_raise(self.ledger, self.WORK))
        with self.assertRaises(gs.Refused):
            self.up()

    def test_an_old_openrouter_budget_is_raised_through_the_gateway(self):
        old = self.WORK.replace("- aigateway", "- openrouter")
        self.up(brief=old)
        self.assertFalse(gs.status(self.ledger, old)[0])

    def test_the_command(self):
        brief = Path(self.tmp.name, "GOAL.md"); brief.write_text(self.WORK)
        run = lambda *a: subprocess.run([sys.executable, gs.__file__, *map(str, a)], capture_output=True, text=True)
        r = run("raise", self.ledger, brief, "aigateway", "60", "--month-spent", "150", "--why", "two more faults")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(run("status", self.ledger, brief).returncode, 0)
        self.assertEqual(run("raise", self.ledger, brief, "aigateway", "900", "--month-spent", "150", "--why", "more").returncode, 1)


class Slow(tot.Stub):
    """The stub, able to stall after reading the request or answer with bytes that aren't JSON."""
    def do_POST(self):
        if MODE["raw"] is None and not MODE["delay"]:
            return super().do_POST()
        self.rfile.read(int(self.headers["Content-Length"]))
        time.sleep(MODE["delay"])
        try:
            self.send_response(200); self.end_headers()
            self.wfile.write(MODE["raw"] or b"{}")
        except OSError:
            pass


class Recording(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.srv = HTTPServer(("127.0.0.1", 0), Slow)
        threading.Thread(target=cls.srv.serve_forever, daemon=True).start()
        cls.tmp = tempfile.TemporaryDirectory()
        key = Path(cls.tmp.name, "key.env"); key.write_text('AI_GATEWAY_API_KEY="sk-test-not-a-real-key"\n')
        cls.saved = {k: os.environ.get(k) for k in ("GSTACK_AIGATEWAY_ENV", gs.LEDGER_ENV)}
        os.environ["GSTACK_AIGATEWAY_ENV"] = str(key)
        cls.url, pr.AIGATEWAY_URL = pr.AIGATEWAY_URL, f"http://127.0.0.1:{cls.srv.server_port}/v1/chat/completions"

    @classmethod
    def tearDownClass(cls):
        cls.srv.shutdown()
        pr.AIGATEWAY_URL = cls.url
        for k, v in cls.saved.items():
            os.environ.pop(k, None) if v is None else os.environ.__setitem__(k, v)
        cls.tmp.cleanup()

    def setUp(self):
        self.ledger = Path(self.tmp.name, f"{self.id()}.jsonl")
        os.environ[gs.LEDGER_ENV] = str(self.ledger)
        MODE.update(delay=0, raw=None)

    def surface(self):
        d = Path(tempfile.mkdtemp(dir=self.tmp.name))
        (d / "CHANGE.diff").write_text("--- a/x\n+++ b/x\n+one\n")
        return d

    def lines(self):
        return [json.loads(x) for x in self.ledger.read_text().splitlines()]

    def test_an_aigateway_review_records_its_reported_cost(self):
        tot.NEXT.update(status=200, body=tot.ok('{"x": 1}', usage={"total_tokens": 3, "cost": 0.0123}))
        pr.run_aigateway("aigateway-deepseek", "p", self.surface(), 30, {"type": "object"})
        self.assertEqual(tot.SEEN.get("usage"), {"include": True})
        self.assertEqual(self.lines(), [{"provider": "aigateway", "cost": "0.0123", "transport": "aigateway"}])

    def test_a_reply_with_no_cost_is_recorded_as_unpriced(self):
        tot.NEXT.update(status=200, body=tot.ok('{"x": 1}'))
        pr.run_aigateway("aigateway-deepseek", "p", self.surface(), 30, {"type": "object"})
        self.assertEqual(self.lines()[0]["cost"], None)

    def test_a_refused_reply_is_still_counted(self):
        tot.NEXT.update(status=200, body={"error": {"message": "nope"}, "usage": {"cost": 0.002}})
        with self.assertRaises(pr.ReviewError):
            pr.run_aigateway("aigateway-deepseek", "p", self.surface(), 30, {"type": "object"})
        self.assertEqual(self.lines()[0]["cost"], "0.002")

    def test_the_reducer_records_and_cant_swallow_a_ledger_failure(self):
        tot.NEXT.update(status=200, body=tot.ok('{"r": 1}', usage={"total_tokens": 3, "cost": 0.001}))
        pr.reducer_ask("i", "r")
        self.assertEqual(self.lines()[0]["cost"], "0.001")
        os.environ[gs.LEDGER_ENV] = self.tmp.name                       # a directory: the write fails
        with self.assertRaises(gs.LedgerError):
            pr.reducer_ask("i", "r")                                     # it catches Exception, not this

    def test_a_cli_reviewer_counts_as_a_subscription_call(self):
        saved, pr._SELFTEST = pr._SELFTEST, True
        os.environ["GSTACK_PEER_REVIEW_FAKE_CMD"] = "echo '{}'"
        try:
            try:
                pr.run_reviewer("codex", "p", self.surface(), 30)
            except pr.ReviewError:
                pass
        finally:
            pr._SELFTEST = saved
            os.environ.pop("GSTACK_PEER_REVIEW_FAKE_CMD")
        self.assertEqual(self.lines(), [{"provider": "codex", "cost": None, "transport": "subscription"}])

    def test_a_review_call_that_times_out_still_counts(self):  # review F1
        MODE.update(delay=3)
        with self.assertRaises(pr.ReviewError):
            pr.run_aigateway("aigateway-deepseek", "p", self.surface(), 1, {"type": "object"})
        self.assertEqual(self.lines(), [{"provider": "aigateway", "cost": None, "transport": "aigateway"}])

    def test_a_reply_that_doesnt_decode_still_counts(self):  # review F1
        MODE.update(raw=b"<html>gateway error</html>")
        with self.assertRaises(ValueError):
            pr.run_aigateway("aigateway-deepseek", "p", self.surface(), 30, {"type": "object"})
        with self.assertRaises(RuntimeError):
            pr.reducer_ask("i", "r")
        self.assertEqual([x["cost"] for x in self.lines()], [None, None])

    def test_a_cli_reviewer_that_times_out_still_counts(self):  # review F1
        saved, pr._SELFTEST = pr._SELFTEST, True
        os.environ["GSTACK_PEER_REVIEW_FAKE_CMD"] = "sleep 5"
        try:
            with self.assertRaises(pr.ReviewError):
                pr.run_reviewer("codex", "p", self.surface(), 1)
        finally:
            pr._SELFTEST = saved
            os.environ.pop("GSTACK_PEER_REVIEW_FAKE_CMD")
        self.assertEqual(self.lines(), [{"provider": "codex", "cost": None, "transport": "subscription"}])

    def test_outside_a_goal_run_nothing_is_written(self):
        os.environ.pop(gs.LEDGER_ENV)
        tot.NEXT.update(status=200, body=tot.ok('{"x": 1}', usage={"total_tokens": 3, "cost": 0.5}))
        pr.run_aigateway("aigateway-deepseek", "p", self.surface(), 30, {"type": "object"})
        self.assertFalse(self.ledger.exists())


if __name__ == "__main__":
    unittest.main()
