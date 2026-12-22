#!/usr/bin/env python3
"""XE-078: codex_coordinator.py against a fake Codex. No network, no real thread."""
import json
import os
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
SCRIPT = HERE / "codex_coordinator.py"

# One executable stands in for `codex queue`, `codex login status` and `codex app-server`.
# Its thread is a JSON file; `held` in it plays the Codex app holding the writer lock.
FAKE = r'''#!/usr/bin/env python3
import json, os, sys
P = os.environ["FAKE_CODEX_STATE"]
def load(): return json.load(open(P))
def save(s): json.dump(s, open(P, "w"))
def run_queue(s):
    for m in s["queue"]:
        n = len(s["turns"])
        first = m.splitlines()[0]
        rid = first[first.index("[[ccd:") + 6:first.index("]]")]
        req = json.loads(m[m.index("<request>") + 9:m.index("</request>")])
        a = {"request_id": rid, "base_sha": req["base_sha"], "head_sha": req["head_sha"], "verdict": "clear",
             "findings": [], "resolutions": [{"id": f["id"], "status": "resolved", "evidence": "x"} for f in req["prior_findings"]]}
        a.update(s.get("answer", {}))
        for k in s.get("drop", []): a.pop(k, None)
        text = s["raw"] if s.get("raw") else s.get("before", "") + json.dumps(a) + s.get("after", "")
        tid = "turn-%d" % n
        s["turns"].append({"id": tid, "status": s.get("status", "completed"), "completedAt": s.get("completed_at", 1), "items": [
            {"type": "userMessage", "content": [{"type": "text", "text": m}]},
            {"type": "agentMessage", "text": text, "phase": "final_answer"}]})
        with open(s["rollout"], "a") as f:
            f.write(json.dumps({"type": "turn_context", "payload": {"turn_id": tid, "model": s.get("model", "gpt-6-astra"),
                    "sandbox_policy": {"type": s.get("sandbox", "read-only")}, "approval_policy": "never"}}) + "\n")
    s["queue"] = []
a = sys.argv[1:]
if a[:1] == ["--version"]: print("codex-cli 0.179.0"); sys.exit(0)
if a[:2] == ["login", "status"]: sys.exit(0 if load().get("login", True) else 1)
if a[0] == "queue":
    s = load(); s["queue_calls"] += 1
    if s.get("fail", 0) > 0:
        s["fail"] -= 1; save(s); sys.stderr.write("temporarily unreachable\n"); sys.exit(1)
    s["queue"].append(a[a.index("--message") + 1])
    if s["held"] and not s.get("busy"): run_queue(s)
    if s.get("kill_queue"):         # `codex queue` itself dies after Codex took the message
        s["kill_queue"] = False; save(s); os.kill(os.getpid(), 9)
    if s.get("kill_sender"):        # the sender dies right after Codex took the message
        s["kill_sender"] = False; save(s); os.kill(os.getppid(), 9); sys.exit(0)
    save(s); print("Queued message q for thread t."); sys.exit(0)
for line in sys.stdin:
    r = json.loads(line)
    if "id" not in r: continue
    s = load(); m = r["method"]; p = r.get("params") or {}; out = {}; err = None
    if m == s.get("mute"): continue
    if m == "thread/start":
        s["starts"] += 1; s["start_params"] = p; out = {"thread": {"id": "thread-1"}, "model": "gpt-6-astra",
            "sandbox": {"type": "readOnly", "networkAccess": s.get("network", False)}}
    elif m == "turn/start":
        s["setup_turn"] = {"id": "setup", "status": "completed", "items": [
            {"type": "userMessage", "content": [{"type": "text", "text": p["input"][0]["text"]}]}]}
    elif m == "thread/resume":
        if s["held"]: err = {"code": -32600, "message": "thread thread-1 already has an active writer"}
        else:
            s["resumes"] += 1; run_queue(s); out = {"thread": {"id": "thread-1"}}
    elif m == "thread/read" and s.get("unreadable"): err = {"code": -32600, "message": "no rollout found"}
    elif m == "thread/read": out = {"thread": {"id": "thread-1", "path": s["rollout"], "model": s.get("thread_model", s.get("model", "gpt-6-astra"))}}
    elif m == "thread/turns/list" and s["held"] and s.get("running", 0) > 0 and s["turns"]:
        # What Codex 0.179 shows a process that isn't the thread's writer while a turn runs.
        s["running"] -= 1
        out = {"data": [{**s["turns"][-1], "status": "interrupted", "completedAt": None, "items": s["turns"][-1]["items"][:1]}], "nextCursor": None}
    elif m == "thread/turns/list": out = {"data": list(reversed(s["turns"])) + ([s["setup_turn"]] if s.get("setup_turn") else []), "nextCursor": None}
    save(s)
    print(json.dumps({"id": r["id"], "error": err} if err else {"id": r["id"], "result": out}), flush=True)
'''


def git(repo, *a):
    return subprocess.run(["git", "-C", str(repo), "-c", "user.name=t", "-c", "user.email=t@t", "-c", "maintenance.auto=false",
                           "-c", "gc.auto=0", *a], check=True, capture_output=True, text=True).stdout.strip()


class Coordinator(unittest.TestCase):
    def setUp(self):
        self.t = tempfile.TemporaryDirectory()
        self.d = Path(self.t.name).resolve()
        self.repo = self.d / "repo"
        self.repo.mkdir()
        git(self.repo, "init", "-q")
        (self.repo / "GOAL.md").write_text("approved: blue\n")
        git(self.repo, "add", "."), git(self.repo, "commit", "-qm", "a")
        self.base = git(self.repo, "rev-parse", "HEAD")
        (self.repo / "f.txt").write_text("x\n")
        git(self.repo, "add", "."), git(self.repo, "commit", "-qm", "b")
        self.head = git(self.repo, "rev-parse", "HEAD")
        self.fake = self.d / "codex"
        self.fake.write_text(FAKE.replace("#!/usr/bin/env python3", "#!" + sys.executable, 1))
        self.fake.chmod(0o755)
        self.fstate = self.d / "fake.json"
        self.rollout = self.d / "rollout.jsonl"
        self.rollout.write_text("")
        self.fset(held=False, queue=[], turns=[], queue_calls=0, starts=0, resumes=0, rollout=str(self.rollout))
        self.records = self.d / "records"
        self.env = {**os.environ, "CODEX_COORDINATOR_BIN": str(self.fake), "FAKE_CODEX_STATE": str(self.fstate),
                    "CODEX_COORDINATOR_DIR": str(self.d / "state"), "CODEX_COORDINATOR_BACKOFF": "0"}

    def tearDown(self):
        self.t.cleanup()

    def fget(self):
        return json.loads(self.fstate.read_text())

    def fset(self, **kw):
        s = self.fget() if self.fstate.exists() else {}
        s.update(kw)
        self.fstate.write_text(json.dumps(s))

    def run_(self, *a):
        return subprocess.run([sys.executable, str(SCRIPT), *map(str, a)], env=self.env, capture_output=True, text=True, timeout=60)

    def request(self, rid="r1", **kw):
        r = {"request_id": rid, "sender": "claude", "recipient": "codex-coordinator", "project": "MW Plugins", "goal": "g1",
             "kind": "review", "repo": str(self.repo), "base_sha": self.base, "head_sha": self.head, "ask": "Review it.",
             "acceptance_criteria": ["f.txt exists"], "exclusions": [], "prior_findings": [],
             "context_refs": [{"repo": str(self.repo), "commit": self.base, "path": "GOAL.md"}],
             "limits": {"timeout_seconds": 20, "max_requests": 5}}
        r.update(kw)
        p = self.d / (rid + ".json")
        p.write_text(json.dumps(r))
        return p

    def send(self, p):
        return self.run_("send", p, "--records", self.records)

    def response(self, rid="r1"):
        return json.loads((self.records / (rid + ".response.json")).read_text())

    def ready(self):
        self.assertEqual(self.run_("setup").returncode, 0)

    # 1
    def test_setup_is_read_only_and_happens_once(self):
        self.ready()
        p = self.fget()["start_params"]
        self.assertEqual((p["sandbox"], p["approvalPolicy"]), ("read-only", "never"))
        again = self.run_("setup")
        self.assertEqual(again.returncode, 0)
        self.assertIn("kept", again.stdout)
        self.assertEqual(self.fget()["starts"], 1)
        self.fset(unreadable=True)
        self.assertIn("kept", self.run_("setup").stdout)
        self.assertEqual(self.run_("health").returncode, 1)
        self.assertEqual(self.fget()["starts"], 1)

    def test_setup_refuses_a_thread_with_network(self):
        self.fset(network=True)
        self.assertEqual(self.run_("setup").returncode, 4)
        self.assertEqual(self.send(self.request()).returncode, 2)       # nothing was kept

    # 2
    def test_bad_requests_are_refused_before_delivery(self):
        self.ready()
        token = "ghp_" + "a" * 36
        full = json.loads(self.request().read_text())
        for key in full:
            r = {k: v for k, v in full.items() if k != key}
            p = self.d / "missing.json"
            p.write_text(json.dumps(r))
            out = self.send(p)
            self.assertEqual(out.returncode, 2, key)
            self.assertIn(key, out.stderr)
        for kw in ({"head_sha": self.head[:8]}, {"head_sha": "0" * 40}, {"recipient": "dex"}, {"kind": "approve"}, {"ask": "use " + token},
                   {"ask": "read ~/.goal-holdouts/x"}, {"request_id": "../x"}, {"limits": {"timeout_seconds": 20}},
                   {"context_refs": [{"repo": str(self.repo), "commit": self.base, "path": "nope.md"}]}):
            p = self.d / "bad.json"
            p.write_text(json.dumps({**full, **kw}))
            out = self.send(p)
            self.assertEqual(out.returncode, 2, kw)
            self.assertNotIn(token, out.stdout + out.stderr)
        self.assertEqual(self.fget()["queue_calls"], 0)
        self.assertFalse(self.records.exists())

    def test_a_tag_id_is_not_a_commit(self):
        self.ready()
        git(self.repo, "tag", "-a", "v1", "-m", "x")
        tag = git(self.repo, "rev-parse", "v1")     # 40 characters, but an annotated tag's own id
        self.assertNotEqual(tag, self.head)
        ref = [{"repo": str(self.repo), "commit": tag, "path": "GOAL.md"}]
        for kw in ({"base_sha": tag}, {"head_sha": tag}, {"context_refs": ref}):
            self.assertEqual(self.send(self.request(**kw)).returncode, 2, kw)
        self.assertEqual(self.fget()["queue_calls"], 0)

    # 3, 6
    def test_unheld_thread_is_resumed_and_the_record_names_the_real_turn(self):
        self.ready()
        out = self.send(self.request())
        self.assertEqual(out.returncode, 0, out.stderr)
        r = self.response()
        self.assertEqual(r["network"], "off")
        self.assertEqual((r["outcome"], r["provider"], r["model"], r["thread_id"], r["turn_id"], r["sandbox"], r["reviewed_head"],
                          r["independent_review"]), ("answered", "openai-codex", "gpt-6-astra", "thread-1", "turn-0", "read-only", self.head, False))
        self.assertEqual(self.fget()["resumes"], 1)

    def test_thread_held_by_the_app_is_answered_without_resuming(self):
        self.ready()
        self.fset(held=True)
        self.assertEqual(self.send(self.request()).returncode, 0)
        self.assertEqual(self.fget()["resumes"], 0)

    def test_a_running_turn_in_the_app_reads_interrupted_and_is_waited_for(self):
        self.ready()
        self.fset(held=True, running=2)
        self.assertEqual(self.send(self.request()).returncode, 0)
        self.assertEqual(self.response()["verdict"], "clear")

    def test_a_turn_really_cut_off_is_invalid(self):
        self.ready()
        self.fset(status="interrupted", completed_at=None)      # we hold the thread, so it has ended
        self.assertEqual(self.send(self.request()).returncode, 3)
        self.assertIn("interrupted", self.response()["reason"])

    # 4
    def test_duplicate_delivers_nothing_and_changed_content_is_refused(self):
        self.ready()
        self.send(self.request())
        first = self.response()
        self.assertEqual(self.send(self.request()).returncode, 0)
        self.assertEqual(self.response(), first)
        self.assertEqual(self.fget()["queue_calls"], 1)
        self.assertEqual(self.send(self.request(ask="Something else.")).returncode, 2)
        self.assertEqual(self.fget()["queue_calls"], 1)

    def test_crash_after_delivery_collects_instead_of_resending(self):
        self.ready()
        self.send(self.request())
        (self.records / "r1.response.json").unlink()
        self.assertEqual(self.send(self.request()).returncode, 0)
        self.assertEqual(self.fget()["queue_calls"], 1)
        self.assertEqual(self.response()["turn_id"], "turn-0")

    def test_a_failed_request_keeps_its_id_in_every_folder(self):
        self.ready()
        self.fset(fail=4)
        self.assertEqual(self.send(self.request()).returncode, 4)
        changed = self.request(ask="Something else.")
        self.assertEqual(self.run_("send", changed, "--records", self.d / "elsewhere").returncode, 2)
        self.assertEqual(self.fget()["turns"], [])
        self.assertEqual(self.send(self.request()).returncode, 0)       # unchanged, it goes out

    def test_a_resend_to_another_folder_is_recorded_there(self):
        self.ready()
        self.send(self.request())
        there = self.d / "elsewhere"
        self.assertEqual(self.run_("send", self.request(), "--records", there).returncode, 0)
        self.assertEqual((there / "r1.request.json").read_text(), (self.records / "r1.request.json").read_text())
        self.assertEqual(json.loads((there / "r1.response.json").read_text())["turn_id"], "turn-0")
        self.assertEqual(self.fget()["queue_calls"], 1)

    def test_a_recorded_answer_is_replayed_never_judged_again(self):
        self.ready()
        self.fset(thread_model="gpt-5.5")
        self.assertEqual(self.send(self.request()).returncode, 3)
        self.fset(thread_model="gpt-6-astra", unreadable=True, mute="thread/turns/list")     # nothing to ask Codex, and it would pass now
        there = self.d / "elsewhere"
        self.assertEqual(self.run_("send", self.request(), "--records", there).returncode, 3)
        self.assertEqual((there / "r1.response.json").read_text(), (self.records / "r1.response.json").read_text())

    def test_queue_killed_after_taking_the_message_is_not_run_again(self):
        self.ready()
        self.fset(kill_queue=True)
        self.assertEqual(self.send(self.request()).returncode, 0)
        self.assertEqual((self.fget()["queue_calls"], len(self.fget()["turns"])), (1, 1))

    def test_killed_right_after_delivery_is_collected_and_never_sent_twice(self):
        self.ready()
        self.fset(held=True, busy=True, kill_sender=True)       # the app is on another turn, so no turn exists yet
        self.request = lambda f=self.request: f(limits={"timeout_seconds": 3, "max_requests": 5})
        self.assertEqual(self.send(self.request()).returncode, -9)
        self.assertFalse((self.records / "r1.response.json").exists())
        self.assertEqual(self.send(self.request()).returncode, 5)       # still waiting its turn: looked for, not resent
        self.assertEqual(self.fget()["queue_calls"], 1)
        self.fset(held=False, busy=False)       # the app lets go; whoever resumes runs what is queued
        self.assertEqual(self.send(self.request()).returncode, 0)
        self.assertEqual((self.fget()["queue_calls"], len(self.fget()["turns"])), (1, 1))

    def test_a_wait_ends_on_time(self):
        self.ready()
        lim = {"timeout_seconds": 2, "max_requests": 50}
        for rid, kw in (("busy", {"held": True, "busy": True}), ("mute1", {"mute": "thread/turns/list"}), ("mute2", {"mute": "thread/resume"}),
                        ("mute3", {"mute": "initialize"}), ("mute4", {"mute": "thread/read"})):
            self.fset(**{"held": False, "busy": False, "mute": None, **kw})
            t = time.monotonic()
            self.assertEqual(self.send(self.request(rid, limits=lim)).returncode, 5, rid)
            self.assertLess(time.monotonic() - t, 8, rid)
            self.assertFalse((self.records / (rid + ".response.json")).exists())
        self.assertIn("open: busy", self.run_("status", "--records", self.records).stdout)
        self.fset(mute=None)
        self.assertEqual(self.send(self.request("mute4", limits=lim)).returncode, 0)        # the answer was there all along

    def test_reading_the_session_file_stops_at_the_deadline_too(self):
        sys.path.insert(0, str(HERE))
        import codex_coordinator as cc
        self.rollout.write_text('{"type": "turn_context", "payload": {"turn_id": "x"}}\n')

        class Slow:     # thread/read answers just as time runs out
            def call(s, method, params, timeout):
                time.sleep(0.3)
                return {"thread": {"path": str(self.rollout), "model": "gpt-6-astra"}}
        with self.assertRaises(cc.Late):
            cc.turn_context(Slow(), "t", "x", time.monotonic() + 0.2)

    # 5
    def test_answers_that_do_not_match_are_invalid(self):
        self.ready()
        prior = [{"id": "F1", "what": "x"}]
        cases = [dict(answer={"head_sha": self.base}), dict(answer={"base_sha": self.head}), dict(answer={"request_id": "other"}),
                 dict(answer={"verdict": "approved"}), dict(drop=["verdict"]), dict(raw="Looks good to me!"),
                 dict(answer={"resolutions": []}), dict(answer={"verdict": "cannot_answer", "resolutions": []}),
                 dict(before="Here you go: "), dict(after=" Hope that helps."), dict(before="```json\n", after="\n```"), dict(answer={"resolutions": [{"id": "F1", "status": "resolved"}] * 2})]
        for i, c in enumerate(cases):
            self.fset(**{"answer": {}, "drop": [], "raw": None, "before": "", "after": "", **c})
            rid = "bad%d" % i
            p = self.request(rid, kind="verify", prior_findings=prior, limits={"timeout_seconds": 20, "max_requests": 50})
            self.assertEqual(self.send(p).returncode, 3, c)
            self.assertEqual(self.response(rid)["outcome"], "invalid_response", c)
            self.assertNotEqual(self.run_("check", self.records / (rid + ".response.json"), "--head", self.head).returncode, 0)

    def test_check_passes_only_for_clear_at_the_exact_head(self):
        self.ready()
        self.send(self.request())
        rec = self.records / "r1.response.json"
        self.assertEqual(self.run_("check", self.records / "none.json", "--head", self.head).returncode, 2)
        self.assertEqual(self.run_("check", rec, "--head", self.head).returncode, 0)
        self.assertNotEqual(self.run_("check", rec, "--head", self.base).returncode, 0)
        self.fset(answer={"verdict": "findings", "findings": [{"id": "F1", "what": "x"}]})
        self.assertEqual(self.send(self.request("r2")).returncode, 0)
        self.assertNotEqual(self.run_("check", self.records / "r2.response.json", "--head", self.head).returncode, 0)

    def test_verdict_must_agree_with_findings_and_resolutions(self):
        self.ready()
        prior = [{"id": "F1", "what": "x"}]
        for i, a in enumerate(({"verdict": "clear", "findings": [{"id": "F2", "what": "y"}]}, {"verdict": "findings", "findings": []},
                               {"verdict": "clear", "resolutions": [{"id": "F1", "status": "unresolved"}]})):
            self.fset(answer=a)
            p = self.request("v%d" % i, kind="verify", prior_findings=prior)
            self.assertEqual(self.send(p).returncode, 3, a)

    def test_an_answer_with_a_likely_secret_leaves_only_a_stub(self):
        self.ready()
        token = "ghp_" + "b" * 36
        for i, c in enumerate((dict(answer={"notes": token}), dict(before=token + " "), dict(raw=token))):
            self.fset(**{"answer": {}, "before": "", "raw": None, **c})
            for _ in range(2):      # the resend returns the stub
                out = self.send(self.request("s%d" % i))
                self.assertEqual(out.returncode, 3)
                rec = (self.records / ("s%d.response.json" % i)).read_text()
                self.assertNotIn(token, out.stdout + out.stderr + rec)
                self.assertIn("likely-secret", rec)
        self.assertEqual(self.fget()["queue_calls"], 3)

    def test_release_code_never_reads_a_coordinator_record(self):
        text = (HERE / "peer_review.py").read_text(encoding="utf-8")
        for word in ("codex_coordinator", "codex-coordinator", ".response.json"):
            self.assertNotIn(word, text)

    # 6
    def test_writable_sandbox_or_low_model_is_invalid_and_details_stay_out_of_the_record(self):
        self.ready()
        for i, c in enumerate(({"sandbox": "workspace-write"}, {"sandbox": "read-only", "model": "gpt-5.5", "thread_model": "gpt-6-astra"},
                               {"model": "gpt-6-astra", "thread_model": "gpt-5.5"})):
            self.fset(**c)
            self.assertEqual(self.send(self.request("m%d" % i)).returncode, 3, c)
        # What came from Codex's session file is only in the owner's state folder.
        rec = (self.records / "m0.response.json").read_text() + (self.records / "m1.response.json").read_text()
        self.assertNotIn("workspace-write", rec)
        self.assertNotIn("gpt-5.5", rec)
        kept = json.loads((self.d / "state" / "state.json").read_text())["delivered"]
        self.assertEqual((kept["m0"]["turn"]["sandbox"], kept["m1"]["turn"]["model"]), ("workspace-write", "gpt-5.5"))
        self.assertEqual((self.d / "state").stat().st_mode & 0o077, 0)

    # 7
    def test_delivery_failure_recovers_then_gives_up_after_three_retries(self):
        self.ready()
        self.fset(fail=2)
        self.assertEqual(self.send(self.request()).returncode, 0)
        self.assertEqual(self.fget()["queue_calls"], 3)
        self.fset(fail=99, queue_calls=0)
        out = self.send(self.request("r2"))
        self.assertEqual(out.returncode, 4)
        self.assertIn("temporarily unreachable", out.stderr)
        self.assertEqual(self.fget()["queue_calls"], 4)

    def test_request_cap_per_goal(self):
        self.ready()
        lim = {"timeout_seconds": 20, "max_requests": 1}
        self.assertEqual(self.send(self.request("a", limits=lim)).returncode, 0)
        out = self.send(self.request("b", limits=lim))
        self.assertEqual(out.returncode, 2)
        self.assertIn("max_requests", out.stderr)
        self.assertEqual(self.send(self.request("c", goal="g2", limits=lim)).returncode, 0)
        # Neither a bigger cap on a later request nor another records folder buys more.
        more = self.request("d", limits={"timeout_seconds": 20, "max_requests": 50})
        self.assertEqual(self.send(more).returncode, 2)
        self.assertEqual(self.run_("send", more, "--records", self.d / "elsewhere").returncode, 2)
        self.assertEqual(self.send(self.request("a", limits=lim)).returncode, 0)     # a resend is free

    def test_a_refused_request_still_lowers_the_cap(self):
        self.ready()
        five, one = ({"timeout_seconds": 20, "max_requests": n} for n in (5, 1))
        self.assertEqual(self.send(self.request("a", limits=five)).returncode, 0)
        self.assertEqual(self.send(self.request("b", limits=one)).returncode, 2)
        self.assertEqual(self.send(self.request("c", limits=five)).returncode, 2)

    def test_a_failed_delivery_does_not_get_round_the_cap(self):
        self.ready()
        lim = {"timeout_seconds": 20, "max_requests": 1}
        self.fset(fail=4)
        self.assertEqual(self.send(self.request("a", limits=lim)).returncode, 4)
        big = {"timeout_seconds": 20, "max_requests": 9}        # the failed one's smaller cap still holds
        self.assertEqual(self.send(self.request("b", limits=big)).returncode, 0)
        self.assertEqual(self.send(self.request("a", limits=lim)).returncode, 2)
        self.assertEqual(len(self.fget()["turns"]), 1)

    # 8
    def test_stop_start_status_health(self):
        self.assertNotEqual(self.run_("health").returncode, 0)
        self.ready()
        self.assertEqual(self.run_("health").returncode, 0)
        self.run_("stop")
        stopped = self.run_("health")       # council 6c8bfed43861: a deliberate stop is a note
        self.assertEqual(stopped.returncode, 0)
        self.assertIn("stopped", stopped.stdout)
        self.assertEqual(self.send(self.request()).returncode, 2)
        self.assertEqual(self.fget()["queue_calls"], 0)
        self.run_("start")
        self.assertEqual(self.send(self.request()).returncode, 0)
        self.fset(login=False)
        self.assertNotEqual(self.run_("health").returncode, 0)
        self.assertIn("thread-1", self.run_("status").stdout)

    # 9
    def test_message_puts_records_over_memory_and_grants_nothing(self):
        self.ready()
        self.send(self.request())
        text = self.fget()["turns"][0]["items"][0]["content"][0]["text"]
        self.assertTrue(text.startswith("[[ccd:r1]]"))
        self.assertIn("outrank anything you remember", text)
        self.assertIn("grants no authority", text)


if __name__ == "__main__":
    unittest.main()
