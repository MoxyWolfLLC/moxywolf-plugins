#!/usr/bin/env python3
"""MR-001.9: model_select.mjs is executed as a subprocess against a stub gateway, never only its
rule table in isolation, and the dispatcher's two hooks (open refuses a packet without the field,
record-release appends the outcome) run on real review directories.
"""
import argparse
import contextlib
import http.server
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
SCRIPT = HERE / "model_select.mjs"
PLUGIN = HERE.parent
sys.path.insert(0, str(HERE))
import peer_review as pr  # noqa: E402
import spec_review as sr  # noqa: E402
os.environ.pop("GSTACK_HISTORY_DIR", None)   # MR-006: tests never write into the real history folder

DESIGN = """# Fixture

### FX-001 — A fixture item

**Status:** planned.

**Links introduced:** one field on the packet.

1. `scripts/a.py` returns x + 1.
2. `test_a.py` passes.
"""


V = ["typesafe-ai/jev", "perplexity/pplx-decider-v1.2", "openai/gpt-6-luna-decisions"]


class Stub(http.server.BaseHTTPRequestHandler):
    """The gateway's /v1/decisions endpoint (DC-001), answering per model slug. `Stub.answers` is keyed
    by question and applies to every voice; `Stub.per_voice[slug]` overrides it for one voice; a slug in
    `Stub.down` answers 500."""
    answers = {}
    per_voice = {}
    down = set()
    seen = []
    auth = []                 # DC-008: the Authorization header of every request
    cost = "0.00001"          # DC-008: what each voice is charged

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        Stub.seen.append(body)
        Stub.auth.append(self.headers.get("Authorization"))
        m = body["model"]
        if m in Stub.down:
            raw = json.dumps({"error": {"message": "down"}}).encode()
            self.send_response(500); self.send_header("Content-Length", str(len(raw))); self.end_headers(); self.wfile.write(raw); return
        table = Stub.per_voice.get(m, Stub.answers)
        # an int or bool answer is 0.9 / 0.1; a float is the probability verbatim (MR-002 boundary cases)
        out = {"model": m, "answers": [{"type": "predicate", "name": q["name"],
                                        "probability": table[q["name"]] if isinstance(table.get(q["name"]), float) else (0.9 if table.get(q["name"]) else 0.1)}
                                       for q in body["questions"]],
               "usage": {"input_tokens": 12, "output_tokens": 0}, "provider_metadata": {"gateway": {"cost": Stub.cost}}}
        raw = json.dumps(out).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def log_message(self, *a):
        pass


def state_of(body):
    """The inputs the council carried as `input` (a JSON string), and the questions by name."""
    return json.loads(body["input"]), {q["name"]: q for q in body["questions"]}


def repo():
    d = Path(tempfile.mkdtemp(prefix="mr001-")).resolve()   # macOS: /var is /private/var, and record-release resolves --repo
    sh = lambda *c: subprocess.run(["git", "-C", str(d), *c], check=True, capture_output=True, text=True).stdout.strip()
    sh("init", "-q"); sh("config", "user.email", "t@t"); sh("config", "user.name", "t")
    sh("remote", "add", "origin", "https://github.com/fixture-org/fixture-repo.git")
    (d / "a.py").write_text("def f(x):\n    return x\n"); sh("add", "."); sh("commit", "-qm", "base"); base = sh("rev-parse", "HEAD")
    (d / "a.py").write_text("def f(x):\n    return x + 1\n"); sh("commit", "-qam", "head"); head = sh("rev-parse", "HEAD")
    return d, base, head


def packet(d, base, head, **extra):
    pk = {"items": ["FX-001"], "outcome": "f adds one", "acceptance_criteria": ["`scripts/a.py` returns x + 1.", "`test_a.py` passes."],
          "repos": [{"path": str(d), "base": base, "head": head}], "changed_behavior": "f returns x+1", "exclusions": [],
          "tests": {"commands": [], "results": "", "environment": "test"}, "release_owner": "fixture-human", "coverage": {"status": "checked", "criteria": [{"item": "fixture", "criterion_no": 1, "declared": "fixture", "probability": 1.0}]},
          "data_use": {"owner": "fixture-human", "classification": "test", "allow_repository": True, "allow_history": True,
                       "allowed_tools": ["codex", "claude"], "no_fallback": "fixture"}}
    pk.update(extra)
    return pk


class Selector(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not shutil.which("node"):
            raise AssertionError("node is not installed; the selector cannot be tested, and that is a failure, not a skip")
        if not (PLUGIN.parent / "council" / "scripts" / "decider_council.py").is_file():
            raise AssertionError("the decider council script is missing; the selector cannot be tested, and that is a failure, not a skip")
        cls.server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Stub)
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()
        cls.endpoint = f"http://127.0.0.1:{cls.server.server_address[1]}"

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()

    def setUp(self):
        self.d, self.base, self.head = repo()
        (self.d / "DESIGN.md").write_text(DESIGN); sr.seed_clean(self.d / "DESIGN.md", ["FX-001"])   # SR-001
        (self.d / ".git" / "info" / "exclude").write_text("DESIGN.md\nreviews/\n")   # outside the reviewed commits
        self.root = Path(tempfile.mkdtemp(prefix="mr001-root-"))
        self.pfile = self.root / "packet.json"
        self.design = self.root / "DESIGN.md"; self.design.write_text(DESIGN)
        self.pfile.write_text(json.dumps(packet(self.d, self.base, self.head)))
        Stub.answers = {}; Stub.per_voice = {}; Stub.down = set(); Stub.seen = []; Stub.auth = []; Stub.cost = "0.00001"

    def run_select(self, *args, answers=None, **env):
        Stub.answers = answers or {}
        e = {k: v for k, v in os.environ.items() if k not in {"AI_GATEWAY_API_KEY", "GSTACK_AIGATEWAY_ENV", "JEV_ENDPOINT", "GSTACK_MODEL_ROUTING"}
             and not k.startswith("GSTACK_COUNCIL_")}
        e.update(AI_GATEWAY_API_KEY="k-env", JEV_ENDPOINT=self.endpoint, GSTACK_PEER_REVIEW_DIR=str(self.root / "reviews"),
                 GSTACK_HISTORY_DIR=str(self.root / "reviews"))     # MR-006: the gates read the one ledger
        e.update(env)
        r = subprocess.run(["node", str(SCRIPT), *args], capture_output=True, text=True, env=e, cwd=str(HERE))
        return r, json.loads(self.pfile.read_text()).get("model_selection")

    def ledger(self):
        f = self.root / "reviews" / "model-selection" / "fixture-org-fixture-repo.jsonl"
        f.parent.mkdir(parents=True, exist_ok=True)
        return f

    # ---- MR-001.1 and .2: questions reach the model with the inputs; the rule table decides ----

    def test_each_rule_row_from_fixed_answers(self):
        cases = [({"trust_boundary": 1}, "floor", "trust_boundary"),
                 ({"cross_file": 1, "docs_only": 1}, "floor", "cross_file"),
                 ({"docs_only": 1}, "light", "docs_only"),
                 ({"docs_only": 1, "has_tests": 1}, "standard", "default"),
                 ({}, "standard", "default"),
                 ({"has_tests": 1}, "standard", "default")]
        for answers, tier, rule in cases:
            r, ms = self.run_select("recommend", str(self.pfile), str(self.design), answers=answers)
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertEqual((ms["status"], ms["mode"], ms["tier"], ms["rule"], ms["routing"]), ("checked", "shadow", tier, rule, "advice"), ms)
            self.assertEqual(set(ms["answers"]), {"trust_boundary", "cross_file", "docs_only", "has_tests", "risky"})
        body = Stub.seen[-1]
        state, questions = state_of(body)
        self.assertEqual(set(questions), {"trust_boundary", "cross_file", "docs_only", "has_tests", "risky"})
        self.assertEqual(state["criteria_count"], 2)
        self.assertIn("scripts/a.py", state["paths_named"])
        self.assertEqual(state["paths_named"], ["scripts/a.py", "test_a.py"])
        # F1 (review 20261013-175825): the named files are read, not only named; a.py exists at the head, scripts/a.py does not
        self.assertEqual(state["files_read"], 0)
        self.assertEqual([f["exists"] for f in state["files"]], [False, False])
        # DC-001.1: the three voices received one body, identical but for `model`, on /v1/decisions
        last3 = Stub.seen[-3:]
        self.assertEqual(sorted(b["model"] for b in last3), sorted(V))
        self.assertEqual(len({json.dumps({k: v for k, v in b.items() if k != "model"}, sort_keys=True) for b in last3}), 1)
        # F2 (review 20261013-182804): the design file is required
        r = subprocess.run(["node", str(SCRIPT), "recommend", str(self.pfile)], capture_output=True, text=True, cwd=str(HERE))
        self.assertEqual(r.returncode, 2); self.assertIn("Links introduced", r.stderr)
        # round 2: the line is read from the item's own section only, and a missing item or line is refused
        self.design.write_text(DESIGN.replace("**Links introduced:** one field on the packet.\n\n", ""))   # FX-001 loses its line; FX-002 has none
        r, ms = self.run_select("recommend", str(self.pfile), str(self.design), answers={})
        self.assertEqual(r.returncode, 2, r.stderr); self.assertIn("no \"Links introduced\" line in its own section", r.stderr)
        # FX-001 without a line, FX-002 with one: FX-002's line is not FX-001's
        self.design.write_text(DESIGN.replace("**Links introduced:** one field on the packet.\n\n", "") + "\n### FX-002 — Another item\n\n**Links introduced:** the next item's line.\n")
        r, ms = self.run_select("recommend", str(self.pfile), str(self.design), answers={})
        self.assertEqual(r.returncode, 2, r.stderr); self.assertIn("FX-001", r.stderr)
        pk = packet(self.d, self.base, self.head, items=["FX-009"]); self.pfile.write_text(json.dumps(pk))
        self.design.write_text(DESIGN)
        r, ms = self.run_select("recommend", str(self.pfile), str(self.design), answers={})
        self.assertEqual(r.returncode, 2, r.stderr); self.assertIn("declares no item FX-009", r.stderr)
        self.assertEqual(state["links_introduced"], [{"item": "FX-001", "links_introduced": "one field on the packet."}])

    def test_a_goal_plan_item_is_read_by_position(self):
        # F1 (review 20261013-193610): goals/<id>/PLAN.md numbers its items and declares no links
        plan = self.root / "goals" / "g1" / "PLAN.md"; plan.parent.mkdir(parents=True)
        plan.write_text("# Plan\n\n1. First thing\n   - a passes\n2. Second thing\n   - b passes\n")
        pk = packet(self.d, self.base, self.head, items=["g1/2"]); self.pfile.write_text(json.dumps(pk))
        r, ms = self.run_select("recommend", str(self.pfile), str(plan), answers={})
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(ms["inputs"]["links_introduced"], [{"item": "g1/2", "links_introduced": "(plan item, no links declared) Second thing"}])
        pk["items"] = ["g1/3"]; self.pfile.write_text(json.dumps(pk))
        r, ms = self.run_select("recommend", str(self.pfile), str(plan), answers={})
        self.assertEqual(r.returncode, 2, r.stderr); self.assertIn("declares no item g1/3 (2 items)", r.stderr)

    # ---- MR-002: the risk axis and the asymmetric bars, at their boundaries ----

    def test_risky_forces_the_floor_first_and_the_bars_are_asymmetric(self):
        cases = [({"risky": 0.70, "docs_only": 0.95}, "floor", "risky"),
                 ({"risky": 0.69, "docs_only": 0.95}, "light", "docs_only"),
                 ({"trust_boundary": 0.30}, "floor", "trust_boundary"),
                 ({"trust_boundary": 0.29}, "standard", "default"),
                 ({"cross_file": 0.30}, "floor", "cross_file"),
                 ({"docs_only": 0.60, "has_tests": 0.10}, "light", "docs_only"),
                 ({"docs_only": 0.59, "has_tests": 0.10}, "standard", "default"),
                 ({"docs_only": 0.95, "has_tests": 0.50}, "standard", "default"),
                 ({"docs_only": 0.95, "has_tests": 0.49}, "light", "docs_only")]
        for answers, tier, rule in cases:
            r, ms = self.run_select("recommend", str(self.pfile), str(self.design), answers=answers)
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertEqual((ms["tier"], ms["rule"]), (tier, rule), (answers, ms))
            self.assertEqual(ms["thresholds"], {"risky": 0.70, "upgrade": 0.30, "downgrade": 0.60, "has_tests": 0.50})
        self.assertIn("bars: risky 0.7, upgrade 0.3, downgrade 0.6, has_tests 0.5", r.stdout)
        self.assertEqual(state_of(Stub.seen[-1])[1]["risky"]["instructions"][:46], "Does this item change code that touches produc")

    def test_a_trust_boundary_item_is_never_below_floor(self):
        for extra in ({"docs_only": 1}, {"docs_only": 1, "has_tests": 1}, {"cross_file": 1}):
            r, ms = self.run_select("recommend", str(self.pfile), str(self.design), answers={"trust_boundary": 1, **extra})
            self.assertEqual((ms["tier"], ms["rule"]), ("floor", "trust_boundary"), ms)

    # ---- MR-001.3: shadow writes the field; open refuses a packet without it ----

    def test_shadow_writes_the_packet_field_and_open_refuses_a_packet_without_it(self):
        saved = pr.REVIEW_DIR, pr.choose_reviewer
        pr.REVIEW_DIR = self.root / "reviews"
        pr.choose_reviewer = lambda builder, forced=None, require_installed=True: ("codex", False)
        try:
            with self.assertRaises(pr.ReviewError) as cm, contextlib.redirect_stdout(io.StringIO()):
                pr.cmd_open(argparse.Namespace(builder="claude", packet=str(self.pfile), max_rounds=3, timeout=30))
            self.assertEqual(cm.exception.outcome, "model_selection_missing")
            self.assertFalse(list((self.root / "reviews").glob("2*")), "a refused open leaves no review directory")
            r, ms = self.run_select("recommend", str(self.pfile), str(self.design), answers={})
            self.assertEqual(ms["mode"], "shadow")
            with contextlib.redirect_stdout(io.StringIO()):
                st = pr.cmd_open(argparse.Namespace(builder="claude", packet=str(self.pfile), max_rounds=3, timeout=30))
            self.assertEqual(st["model_selection"], {"status": "checked", "mode": "shadow", "tier": "standard", "rule": "default", "override": None})
            # a packet claiming no item (a selftest, a goal test) is not an item review and opens as before
            pk = packet(self.d, self.base, self.head); del pk["items"]; self.pfile.write_text(json.dumps(pk))
            with contextlib.redirect_stdout(io.StringIO()):
                st2 = pr.cmd_open(argparse.Namespace(builder="claude", packet=str(self.pfile), max_rounds=3, timeout=30))
            self.assertIsNone(st2["model_selection"])
        finally:
            pr.REVIEW_DIR, pr.choose_reviewer = saved

    # ---- MR-001.4: record-release appends the outcome from state.json ----

    def test_record_release_appends_a_ledger_line_with_the_outcome(self):
        saved = pr.REVIEW_DIR, pr.github_get
        pr.REVIEW_DIR = self.root / "reviews"
        saved_done = pr.done_lines_missing   # XE-049.4: the fixture repo commits no DESIGN.md; not what this test reads
        pr.done_lines_missing = lambda *a: []
        self.addCleanup(setattr, pr, "done_lines_missing", saved_done)
        try:
            d = pr.REVIEW_DIR / "20260101-000000-abcdef0-fixture"; d.mkdir(parents=True)
            # a council line this recommendation came from (DC-001.7): record-release fills its outcome too
            Stub.answers = {"docs_only": 1}
            r0, ms0 = self.run_select("recommend", str(self.pfile), str(self.design), answers={"docs_only": 1})
            self.assertEqual(r0.returncode, 0, r0.stderr)
            pk = packet(self.d, self.base, self.head, model_selection={"status": "checked", "mode": "shadow", "tier": "light", "rule": "docs_only",
                                                                       "answers": {"docs_only": {"probability": 0.9}}, "declared_tier": None,
                                                                       "quorum": {"line_id": ms0["quorum"]["line_id"]}})
            pr.save(d, "packet.json", pk, "gate_output")
            state = {"review_id": d.name, "outcome": "fixes_verified", "rounds_used": 2, "release_owner": "fixture-human",
                     "model_selection": {"status": "checked", "mode": "shadow", "tier": "light", "rule": "docs_only", "override": None}}
            pr.save(d, "state.json", state, "gate_output")
            pr.save(d, "round-1.json", {"findings": [{"id": "F1", "severity": "blocking"}, {"id": "F2", "severity": "follow_up"}],
                                        "unknowns_raised": ["u1"]}, "gate_output")
            pr.save(d, "round-2.json", {"findings": [], "unknowns_raised": []}, "gate_output")
            pr.save(d, "release.json", {"repos": pk["repos"], "release_owner": "fixture-human", "target": "main",
                                        "requested_at": "2026-01-01T00:00:00Z"}, "gate_output")
            pr.github_get = lambda name, path: ({"merged": True, "merged_at": "2026-01-01T01:00:00Z", "merge_commit_sha": "m" * 40,
                                                 "html_url": "https://github.com/fixture-org/fixture-repo/pull/7",
                                                 "head": {"sha": self.head}, "base": {"ref": "main", "repo": {"full_name": "fixture-org/fixture-repo"}},
                                                 "merged_by": {"login": "fixture-human", "type": "User"}}
                                                if path.startswith("pulls/") else [])
            saved_pr = pr.passing_review
            pr.passing_review = lambda dd: (state, pk)
            try:
                with contextlib.redirect_stdout(io.StringIO()):
                    pr.cmd_record_release(argparse.Namespace(review_id=d.name, repo=str(self.d), pr=7))
            finally:
                pr.passing_review = saved_pr
            lines = [json.loads(l) for l in self.ledger().read_text().splitlines()]
            self.assertEqual(len(lines), 1)
            line = lines[0]
            self.assertEqual(line["review_id"], d.name)
            self.assertEqual(line["recommendation"], {"tier": "light", "rule": "docs_only", "mode": "shadow"})
            self.assertEqual(line["declared_tier"], "floor")      # shadow: the build ran on the floor
            self.assertEqual(line["outcome"], {"rounds_used": 2, "blocking_findings": 1, "unknowns_raised": 1,
                                               "release_outcome": "human_merge_recorded"})
            self.assertIsNone(line["override"])
            self.assertEqual(line["routing"], "advice")     # MR-001.6 as amended: nothing launched this build
            council = [json.loads(l) for f in (self.root / "reviews" / "decisions").glob("*.jsonl") for l in f.read_text().splitlines() if l]
            self.assertEqual(len(council), 1)
            self.assertEqual(council[0]["outcome"], line["outcome"], "the council line did not get the release outcome")
            self.assertEqual(council[0]["answers"]["docs_only"]["majority"], 0.9, "the council line's answers changed")
            rel = json.loads((d / "release-fixture-org-fixture-repo-7.json").read_text())
            self.assertEqual(rel["council_outcome"], {"status": "written", "line_id": ms0["quorum"]["line_id"]})
            self.assertTrue(rel["model_selection_ledger"].endswith("fixture-org-fixture-repo.jsonl"))
            # review 20261018-104726 F3: an outcome write that fails is on the saved record too
            d2 = pr.REVIEW_DIR / "20260101-000000-abcdef0-fixtur2"; d2.mkdir()
            pk2 = dict(pk, model_selection=dict(pk["model_selection"], quorum={"line_id": "nope"}))
            pr.save(d2, "packet.json", pk2, "gate_output")
            pr.save(d2, "state.json", dict(state, review_id=d2.name), "gate_output")
            pr.save(d2, "round-1.json", {"findings": [], "unknowns_raised": []}, "gate_output")
            pr.save(d2, "round-2.json", {"findings": [], "unknowns_raised": []}, "gate_output")
            pr.save(d2, "release.json", {"repos": pk["repos"], "release_owner": "fixture-human", "target": "main", "requested_at": "2026-01-01T00:00:00Z"}, "gate_output")
            pr.passing_review = lambda dd: (dict(state, review_id=d2.name), pk2)
            try:
                with contextlib.redirect_stdout(io.StringIO()):
                    pr.cmd_record_release(argparse.Namespace(review_id=d2.name, repo=str(self.d), pr=7))
            finally:
                pr.passing_review = saved_pr
            rel2 = json.loads((d2 / "release-fixture-org-fixture-repo-7.json").read_text())
            self.assertEqual(rel2["council_outcome"]["status"], "unwritten")
            self.assertIn("no ledger line nope", rel2["council_outcome"]["why"])
        finally:
            pr.REVIEW_DIR, pr.github_get = saved

    # ---- MR-001.5 and .6: score prints zeros; route is refused until the history is there ----

    def test_score_prints_zeros_on_an_empty_ledger(self):
        r, _ = self.run_select("score", "--repo", str(self.d))
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("0 lines, 0 scored (shadow), 0 overridden, 0 routed, 0 open or abandoned reviews skipped", r.stdout)
        for t in ("floor", "standard", "light"):
            self.assertIn(f"{t:<8} 0 items, 0 cleared", r.stdout)
        self.assertIn("agreement 0 over 0 standard/light recommendations", r.stdout)
        self.assertIn("by rule  risky 0 fired 0 cleared, trust_boundary 0 fired 0 cleared, cross_file 0 fired 0 cleared, docs_only 0 fired 0 cleared, default 0 fired 0 cleared", r.stdout)

    def _lines(self, n, ok):
        """n scored lines recommending `standard`, `ok` of them cleared."""
        out = []
        for i in range(n):
            cleared = i < ok
            out.append({"review_id": f"r{i}", "recommendation": {"tier": "standard", "rule": "default", "mode": "shadow"},
                        "declared_tier": "floor", "override": None,
                        "outcome": {"rounds_used": 1 if cleared else 3, "blocking_findings": 0 if cleared else 2,
                                    "unknowns_raised": 0, "release_outcome": "agent_merge_autonomous"}})
        return "\n".join(json.dumps(l) for l in out) + "\n"

    def test_a_named_file_that_exists_is_read_at_its_head(self):
        pk = packet(self.d, self.base, self.head, acceptance_criteria=["`a.py recommend <packet>` returns x + 1.", "`test_a.py` passes.", "`x + 1` is not a path."])
        self.pfile.write_text(json.dumps(pk))
        r, ms = self.run_select("recommend", str(self.pfile), str(self.design), answers={})
        self.assertEqual(r.returncode, 0, r.stderr)
        files = {f["path"]: f for f in ms["inputs"]["files"]}
        self.assertEqual(ms["inputs"]["files_read"], 1)
        self.assertEqual((files["a.py"]["exists"], files["a.py"]["lines"], files["a.py"]["at"]), (True, 3, self.head))
        self.assertIn("return x + 1", files["a.py"]["head"])
        self.assertEqual(files["test_a.py"], {"path": "test_a.py", "exists": False})
        # F1 (review 20261013-182804): read at the packet's head, not the working tree; never outside the repository
        (self.d / "a.py").write_text("WORKING TREE EDIT\n")
        secret = self.root / "secret.env"; secret.write_text("TOKEN=x\n")
        rel_out = os.path.relpath(secret, self.d)
        pk["acceptance_criteria"] = ["`a.py` returns x + 1.", f"`{rel_out}` is read.", "`/etc/hosts` is read."]
        pk["repos"][0]["head"] = self.base
        self.pfile.write_text(json.dumps(pk))
        r, ms = self.run_select("recommend", str(self.pfile), str(self.design), answers={})
        self.assertEqual(r.returncode, 0, r.stderr)
        files = {f["path"]: f for f in ms["inputs"]["files"]}
        self.assertEqual(files["a.py"]["at"], self.base)
        self.assertIn("return x\n", files["a.py"]["head"] + "\n"); self.assertNotIn("WORKING TREE", files["a.py"]["head"])
        self.assertEqual(files[rel_out]["exists"], False)
        self.assertNotIn("/etc/hosts", files)
        self.assertNotIn("TOKEN=x", json.dumps(ms))

    def test_a_one_line_file_is_bounded_by_characters(self):
        # a 243 KB single-line fixture passed the 60-line cap whole and Jev refused the request (HTTP 400)
        sh = lambda *c: subprocess.run(["git", "-C", str(self.d), *c], check=True, capture_output=True, text=True).stdout.strip()
        (self.d / "big.json").write_text("[" + ",".join(["1"] * 60000) + "]"); sh("add", "big.json"); sh("commit", "-qm", "big")
        pk = packet(self.d, self.base, sh("rev-parse", "HEAD"), acceptance_criteria=["`big.json` is valid JSON.", "`a.py` returns x + 1."])
        self.pfile.write_text(json.dumps(pk))
        r, ms = self.run_select("recommend", str(self.pfile), str(self.design), answers={})
        self.assertEqual(r.returncode, 0, r.stderr)
        files = {f["path"]: f for f in ms["inputs"]["files"]}
        self.assertEqual((files["big.json"]["lines"], len(files["big.json"]["head"])), (1, 8000))
        self.assertEqual(files["big.json"]["head_truncated_at_chars"], 8000)
        self.assertNotIn("head_truncated_at_chars", files["a.py"])

    def test_mr007_the_inputs_fit_a_budget_by_shortening_heads_not_criteria(self):
        # MR-007: Jev refused 124 KB of inputs (max_tokens_exceeded); the heads shrink until the sum fits
        sh = lambda *c: subprocess.run(["git", "-C", str(self.d), *c], check=True, capture_output=True, text=True).stdout.strip()
        names = [f"f{i}.txt" for i in range(6)]
        for n in names:
            (self.d / n).write_text("\n".join(["x" * 100] * 59) + "\n")   # 59 lines, ~6 KB each
        sh("add", *names); sh("commit", "-qm", "six files")
        crit = ["`" + n + "` is read whole, with this criterion kept word for word however large the heads are." for n in names]
        pk = packet(self.d, self.base, sh("rev-parse", "HEAD"), acceptance_criteria=crit)
        self.pfile.write_text(json.dumps(pk))
        r, ms = self.run_select("recommend", str(self.pfile), str(self.design), answers={}, GSTACK_MODEL_SELECT_INPUT_BUDGET="12000")
        self.assertEqual(r.returncode, 0, r.stderr)
        inp = ms["inputs"]
        self.assertLessEqual(inp["input_bytes"], 12000)
        self.assertEqual(inp["input_bytes"], len(json.dumps(inp, separators=(",", ":"), ensure_ascii=False)))   # the size as sent, the fields included
        self.assertIn(inp["heads_truncated_to_chars"], (4000, 2000, 1000, 500))
        self.assertEqual(inp["criteria"], crit)
        self.assertNotIn("input_over_budget", inp)
        for f in inp["files"]:
            self.assertEqual((len(f["head"]), f["head_truncated_at_chars"]), (inp["heads_truncated_to_chars"], inp["heads_truncated_to_chars"]))
        # a small packet records the size and no truncation
        self.pfile.write_text(json.dumps(packet(self.d, self.base, self.head)))
        r, ms = self.run_select("recommend", str(self.pfile), str(self.design), answers={})
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertNotIn("heads_truncated_to_chars", ms["inputs"]); self.assertGreater(ms["inputs"]["input_bytes"], 0)
        # an override that is not a positive integer leaves the constant in force: the big packet fits 96000 untouched
        for bad in ("-5", "1e3", "abc", "0"):
            r, ms = self.run_select("recommend", str(self.pfile), str(self.design), answers={}, GSTACK_MODEL_SELECT_INPUT_BUDGET=bad)
            self.assertEqual(r.returncode, 0, r.stderr); self.assertNotIn("heads_truncated_to_chars", ms["inputs"], bad)
        # a budget the floor cannot reach is sent anyway and said so
        self.pfile.write_text(json.dumps(pk))
        r, ms = self.run_select("recommend", str(self.pfile), str(self.design), answers={}, GSTACK_MODEL_SELECT_INPUT_BUDGET="1000")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual((ms["inputs"]["heads_truncated_to_chars"], ms["inputs"]["input_over_budget"]), (500, True))

    def test_a_selector_that_did_not_run_does_not_open(self):
        # F2 (review 20261013-175825): the gate is a checked recommendation, not the field's presence
        pk = packet(self.d, self.base, self.head, model_selection={"status": "unavailable", "mode": "shadow", "why": "no key"})
        self.pfile.write_text(json.dumps(pk))
        saved = pr.REVIEW_DIR, pr.choose_reviewer
        pr.REVIEW_DIR = self.root / "reviews"
        pr.choose_reviewer = lambda builder, forced=None, require_installed=True: ("codex", False)
        try:
            with self.assertRaises(pr.ReviewError) as cm, contextlib.redirect_stdout(io.StringIO()):
                pr.cmd_open(argparse.Namespace(builder="claude", packet=str(self.pfile), max_rounds=3, timeout=30))
            self.assertEqual(cm.exception.outcome, "model_selection_missing")
            self.assertIn("unavailable", str(cm.exception))
        finally:
            pr.REVIEW_DIR, pr.choose_reviewer = saved

    def test_score_counts_open_reviews_it_skipped_and_routed_lines_apart(self):
        # a review directory with a checked packet for this repo and no ledger line is skipped, and said so
        d = self.root / "reviews" / "20260101-000000-abcdef0-open"; d.mkdir(parents=True)
        (d / "packet.json").write_text(json.dumps(packet(self.d, self.base, self.head, model_selection={"status": "checked", "mode": "shadow", "tier": "light"})))
        other = self.root / "reviews" / "20260101-000000-abcdef0-other"; other.mkdir()
        (other / "packet.json").write_text(json.dumps({"repos": [{"path": "/elsewhere"}], "model_selection": {"status": "checked"}}))
        self.ledger().write_text(self._lines(2, 2) + json.dumps({"review_id": "routed", "recommendation": {"tier": "light", "rule": "docs_only", "mode": "route"},
                                                                  "declared_tier": "light", "override": None,
                                                                  "outcome": {"rounds_used": 1, "blocking_findings": 0, "unknowns_raised": 0, "release_outcome": "x"}}) + "\n")
        r, _ = self.run_select("score", "--repo", str(self.d))
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("3 lines, 2 scored (shadow), 0 overridden, 1 routed, 1 open or abandoned reviews skipped", r.stdout)
        # F4 (review 20261013-182804): the routed light item is in light's row; it is not in agreement
        self.assertIn("light    1 items, 1 cleared in at most 2 rounds with no blocking finding, 0 did not, 1 of them routed", r.stdout)
        self.assertIn("standard 2 items, 2 cleared", r.stdout)
        # MR-002.4: the per-rule row counts every non-overridden line under the rule that fired for it
        self.assertIn("docs_only 1 fired 1 cleared, default 2 fired 2 cleared", r.stdout)
        self.assertIn("agreement 1 over 2 standard/light recommendations", r.stdout)

    def test_route_is_refused_with_insufficient_history_until_twenty_lines_at_point_nine(self):
        # F4 (review 20261013-175825): the gate reads shadow lines only and compares agreement unrounded
        self.ledger().write_text(self._lines(20, 18).replace('"shadow"', '"route"'))
        r, ms = self.run_select("recommend", str(self.pfile), str(self.design), answers={}, GSTACK_MODEL_ROUTING="route")
        self.assertEqual((r.returncode, ms["mode"], ms["route_refused"]["lines"]), (5, "shadow", 0), r.stderr)
        self.ledger().write_text(self._lines(1000, 899))        # 0.899, which prints as 0.899 and must not pass 0.90
        r, ms = self.run_select("recommend", str(self.pfile), str(self.design), answers={}, GSTACK_MODEL_ROUTING="route")
        self.assertEqual((r.returncode, ms["route_refused"]["agreement"]), (5, 0.899), r.stderr)
        for n, ok, expect in ((19, 19, False), (20, 17, False), (20, 18, True)):
            self.ledger().write_text(self._lines(n, ok))
            r, ms = self.run_select("recommend", str(self.pfile), str(self.design), answers={}, GSTACK_MODEL_ROUTING="route")
            if expect:
                self.assertEqual((r.returncode, ms["mode"]), (0, "route"), (n, ok, r.stderr))
                self.assertNotIn("route_refused", ms)
            else:
                self.assertEqual((r.returncode, ms["mode"]), (5, "shadow"), (n, ok, r.stderr))
                self.assertEqual(ms["route_refused"]["reason"], "insufficient_history")
                self.assertEqual(ms["route_refused"]["lines"], n)
                self.assertIn("insufficient_history", r.stderr)
                self.assertIn(f"{n} scored lines", r.stderr)
        r, _ = self.run_select("score", "--repo", str(self.d))
        self.assertIn("standard 20 items, 18 cleared", r.stdout)
        self.assertIn("agreement 0.9 over 20", r.stdout)

    def test_route_gate_counts_cheaper_tier_recommendations_not_every_line(self):
        # MR-005: twenty floor lines and one cleared standard line read agreement 1 over 1; that is one case, not twenty
        floor = json.dumps({"review_id": "f", "recommendation": {"tier": "floor", "rule": "cross_file", "mode": "shadow"},
                            "declared_tier": "floor", "override": None,
                            "outcome": {"rounds_used": 1, "blocking_findings": 0, "unknowns_raised": 0, "release_outcome": "agent_merge_autonomous"}}) + "\n"
        self.ledger().write_text(floor * 20 + self._lines(1, 1))
        r, ms = self.run_select("recommend", str(self.pfile), str(self.design), answers={}, GSTACK_MODEL_ROUTING="route")
        self.assertEqual((r.returncode, ms["mode"], ms["route_refused"]["reason"]), (5, "shadow", "insufficient_history"), r.stderr)
        self.assertEqual((ms["route_refused"]["lines"], ms["route_refused"]["cheap_recommended"], ms["route_refused"]["agreement"]), (21, 1, 1), r.stderr)
        self.assertIn("1 of them standard or light", r.stderr)

    def test_history_dir_is_the_one_ledger_and_the_gates_refuse_without_it(self):
        # MR-006.1: the ledger under GSTACK_HISTORY_DIR wins over the review root's
        hist = self.root / "hist"
        f = hist / "model-selection" / "fixture-org-fixture-repo.jsonl"; f.parent.mkdir(parents=True)
        f.write_text(self._lines(20, 18))
        r, ms = self.run_select("recommend", str(self.pfile), str(self.design), answers={}, GSTACK_MODEL_ROUTING="route", GSTACK_HISTORY_DIR=str(hist))
        self.assertEqual((r.returncode, ms["mode"]), (0, "route"), r.stderr)
        # MR-006.3: unset, both gates refuse, even with a full ledger under the review root
        self.ledger().write_text(self._lines(20, 18))
        for mode, key in (("route", "route_refused"), ("quorum", "quorum_refused")):
            r, ms = self.run_select("recommend", str(self.pfile), str(self.design), answers={}, GSTACK_MODEL_ROUTING=mode, GSTACK_HISTORY_DIR="")
            self.assertEqual((r.returncode, ms["mode"], ms[key]["reason"], ms[key]["history"]), (5, "shadow", "insufficient_history", "unset"), (mode, r.stderr))
            self.assertIn("history unset", r.stderr)
        # MR-006.1 (review F1): the selector's own fallback. Unset, `score` reads the review root's ledger;
        # set to an empty history folder, it reads that folder and nothing under the review root
        r, _ = self.run_select("score", "--repo", str(self.d), GSTACK_HISTORY_DIR="")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn(str(self.ledger()), r.stdout + r.stderr)
        self.assertIn("standard 20 items, 18 cleared", r.stdout)
        empty = self.root / "empty-hist"; empty.mkdir()
        r, _ = self.run_select("score", "--repo", str(self.d), GSTACK_HISTORY_DIR=str(empty))
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("standard 0 items", r.stdout)
        # MR-006.1: record-release's resolver, the writer side of the same ledger
        saved = pr.REVIEW_DIR, os.environ.get("GSTACK_HISTORY_DIR")
        pr.REVIEW_DIR = self.root / "reviews"
        try:
            os.environ["GSTACK_HISTORY_DIR"] = str(hist)
            self.assertEqual(pr.history_root(), hist)
            del os.environ["GSTACK_HISTORY_DIR"]
            self.assertEqual(pr.history_root(), self.root / "reviews")
        finally:
            pr.REVIEW_DIR = saved[0]
            os.environ.pop("GSTACK_HISTORY_DIR", None)
            if saved[1] is not None:
                os.environ["GSTACK_HISTORY_DIR"] = saved[1]

    # ---- MR-001.7: an override wins, is recorded, and may not go below light ----

    # ---- DC-001.7: the selector calls the council; shadow reads Jev, quorum reads the majority, a tie is the dearer tier ----

    def council_ledger(self):
        return [json.loads(l) for f in (self.root / "reviews" / "decisions").glob("*.jsonl") for l in f.read_text().splitlines() if l]

    def test_the_selector_calls_the_council_and_records_every_voice(self):
        Stub.per_voice = {V[1]: {"docs_only": 1}, V[2]: {"docs_only": 1}}
        r, ms = self.run_select("recommend", str(self.pfile), str(self.design), answers={"trust_boundary": 1})
        self.assertEqual(r.returncode, 0, r.stderr)
        q = ms["quorum"]
        self.assertEqual((ms["mode"], ms["tier"], ms["rule"], ms["answers_from"]), ("shadow", "floor", "trust_boundary", V[0]), ms)
        self.assertEqual((q["status"], q["agreed"], q["tie"], q["majority_tier"]), ("full", False, False, "light"))
        self.assertEqual({v["model"]: v["tier"] for v in q["voices"]}, {V[0]: "floor", V[1]: "light", V[2]: "light"})
        self.assertEqual(ms["jev_tier"], "floor")
        lines = self.council_ledger()
        self.assertEqual((len(lines), lines[0]["id"], lines[0]["caller"], lines[0]["outcome"]), (1, q["line_id"], "model_select", None))
        self.assertIn("council full, answers split: typesafe-ai/jev floor, perplexity/pplx-decider-v1.2 light, openai/gpt-6-luna-decisions light", r.stdout)

    def test_a_voice_down_is_recorded_and_jev_down_is_unusable(self):
        Stub.down = {V[2]}
        r, ms = self.run_select("recommend", str(self.pfile), str(self.design), answers={"docs_only": 1})
        self.assertEqual((r.returncode, ms["status"], ms["tier"]), (0, "checked", "light"), r.stderr)
        down = [v for v in ms["quorum"]["voices"] if v["model"] == V[2]][0]
        self.assertEqual(down["unavailable"], "HTTP 500"); self.assertNotIn("tier", down)
        Stub.down = {V[0]}
        r, ms = self.run_select("recommend", str(self.pfile), str(self.design), answers={"docs_only": 1})
        self.assertEqual((r.returncode, ms["status"]), (4, "unusable"), r.stderr)
        self.assertIn("typesafe-ai/jev was unavailable: HTTP 500", ms["why"])
        self.assertEqual({v["model"]: v.get("tier") for v in ms["quorum"]["voices"]}, {V[0]: None, V[1]: "light", V[2]: "light"})

    def test_quorum_is_refused_without_history_and_reads_the_majority_with_it(self):
        Stub.per_voice = {V[1]: {"docs_only": 1}, V[2]: {"docs_only": 1}}
        r, ms = self.run_select("recommend", str(self.pfile), str(self.design), answers={"trust_boundary": 1}, GSTACK_MODEL_ROUTING="quorum")
        self.assertEqual((r.returncode, ms["mode"], ms["tier"], ms["quorum_refused"]["reason"], ms["quorum_refused"]["lines"]), (5, "shadow", "floor", "insufficient_history", 0), r.stderr)
        self.write_council_history(20)
        r, ms = self.run_select("recommend", str(self.pfile), str(self.design), answers={"trust_boundary": 1}, GSTACK_MODEL_ROUTING="quorum")
        self.assertEqual((r.returncode, ms["mode"], ms["tier"], ms["rule"], ms["majority_rule"], ms["answers_from"]), (0, "quorum", "light", "quorum_majority", "docs_only", "quorum_majority"), r.stderr)
        self.assertNotIn("quorum_refused", ms)
        # the other direction: two dear voices beat one cheap voice
        Stub.per_voice = {V[1]: {"cross_file": 1}, V[2]: {"cross_file": 1}}
        r, ms = self.run_select("recommend", str(self.pfile), str(self.design), answers={"docs_only": 1}, GSTACK_MODEL_ROUTING="quorum")
        self.assertEqual((ms["tier"], ms["rule"], ms["majority_rule"], ms["jev_tier"]), ("floor", "quorum_majority", "cross_file", "light"), ms)
        # a tie (one voice left) falls to the dearer tier any voice gave
        Stub.per_voice = {}; Stub.down = {V[0], V[2]}
        r, ms = self.run_select("recommend", str(self.pfile), str(self.design), answers={"docs_only": 1}, GSTACK_MODEL_ROUTING="quorum")
        self.assertEqual((r.returncode, ms["tier"], ms["rule"], ms["quorum"]["status"], ms["quorum"]["tie"]), (0, "light", "quorum_tie", "degraded", True), r.stderr)
        Stub.per_voice = {V[1]: {"risky": 1}}
        r, ms = self.run_select("recommend", str(self.pfile), str(self.design), answers={"docs_only": 1}, GSTACK_MODEL_ROUTING="quorum")
        self.assertEqual((ms["tier"], ms["rule"]), ("floor", "quorum_tie"), ms)
        # MR-001.7 as amended: the tie records no booleans, and the surviving voice's risky answer still protects the floor
        pk = json.loads(self.pfile.read_text()); pk["model_selection"] = {"override": {"tier": "light", "reason": "cheaper"}}
        self.pfile.write_text(json.dumps(pk))
        r, _ = self.run_select("recommend", str(self.pfile), str(self.design), answers={"docs_only": 1}, GSTACK_MODEL_ROUTING="quorum")
        self.assertEqual(r.returncode, 2, r.stderr); self.assertIn("override_below_floor", r.stderr)

    # ---- DC-008: model selection spends only through the run's council budget ----

    COUNCIL_KEY = "offline-dc008-council-key"

    def council_budget(self, limit="1"):
        """A fixture council key file, a saved pricing file and a budget from `decider_council.py budget init`."""
        d = Path(tempfile.mkdtemp(prefix="dc008-"))
        key = d / "council.env"; key.write_text(f"AI_GATEWAY_API_KEY={self.COUNCIL_KEY}\n")
        other = d / "gateway.env"; other.write_text("AI_GATEWAY_API_KEY=uncapped-dc008-key\n")
        pricing = d / "models.json"
        pricing.write_text(json.dumps({"data": [
            {"id": V[0], "pricing": {"input": "0.000001", "output": "0.000001"}},
            {"id": V[2], "pricing": {"input": "0.000001", "output": "0.000001"}},
            {"id": V[1], "pricing": {"input": "0.000001", "output": "0.000001", "web_search": "0.005"}}]}))
        budget = d / "budget.json"
        r = subprocess.run([sys.executable, str(PLUGIN.parent / "council" / "scripts" / "decider_council.py"), "budget", "init",
                            "--budget", str(budget), "--run", "dc008-test", "--limit-usd", limit, "--key-id", "kid-dc008"],
                           capture_output=True, text=True, env={**os.environ, "GSTACK_COUNCIL_AIGATEWAY_ENV": str(key)})
        self.assertEqual(r.returncode, 0, r.stderr)
        return {"GSTACK_COUNCIL_BUDGET": str(budget), "GSTACK_COUNCIL_RUN": "dc008-test", "GSTACK_COUNCIL_PRICING": str(pricing),
                "GSTACK_COUNCIL_AIGATEWAY_ENV": str(key), "GSTACK_AIGATEWAY_ENV": str(other)}

    def assert_nothing_sent(self, ms, why, r):
        self.assertEqual((r.returncode, ms["status"], ms["why"]), (4, "unusable", why), r.stderr)
        self.assertEqual(Stub.seen, [], "nothing may reach the gateway")
        self.assertEqual(self.council_ledger(), [], "no council process may run")

    def test_dc008_a_required_budget_that_is_not_named_sends_nothing(self):
        r, ms = self.run_select("recommend", str(self.pfile), str(self.design), answers={"docs_only": 1}, GSTACK_COUNCIL_BUDGET_REQUIRED="1")
        self.assert_nothing_sent(ms, "council_budget_required", r)
        # DC-008.2: the check runs before the route gate and before the council script's own check
        r, ms = self.run_select("recommend", str(self.pfile), str(self.design), GSTACK_COUNCIL_BUDGET_REQUIRED="1", GSTACK_MODEL_ROUTING="route")
        self.assert_nothing_sent(ms, "council_budget_required", r)
        r, ms = self.run_select("recommend", str(self.pfile), str(self.design), GSTACK_COUNCIL_BUDGET_REQUIRED="1", GSTACK_DECIDER_SCRIPT="/nonexistent/decider.py")
        self.assert_nothing_sent(ms, "council_budget_required", r)
        # and before the credential: with no key anywhere it still refuses as required, not as unavailable
        r, ms = self.run_select("recommend", str(self.pfile), str(self.design), GSTACK_COUNCIL_BUDGET_REQUIRED="1", AI_GATEWAY_API_KEY="", HOME=str(self.root))
        self.assert_nothing_sent(ms, "council_budget_required", r)

    def test_dc008_half_a_budget_is_incomplete_required_or_not(self):
        b = self.council_budget()
        for env in ({"GSTACK_COUNCIL_BUDGET": b["GSTACK_COUNCIL_BUDGET"]}, {"GSTACK_COUNCIL_RUN": "dc008-test"},
                    {"GSTACK_COUNCIL_BUDGET": b["GSTACK_COUNCIL_BUDGET"], "GSTACK_COUNCIL_BUDGET_REQUIRED": "1"}):
            r, ms = self.run_select("recommend", str(self.pfile), str(self.design), answers={"docs_only": 1}, **env)
            self.assert_nothing_sent(ms, "council_budget_incomplete", r)

    def test_dc008_a_budgeted_call_spends_only_the_council_key_and_records_the_budget(self):
        b = self.council_budget()
        r, ms = self.run_select("recommend", str(self.pfile), str(self.design), answers={"docs_only": 1}, GSTACK_COUNCIL_BUDGET_REQUIRED="1", **b)
        self.assertEqual((r.returncode, ms["status"], ms["tier"], ms["credential_source"]), (0, "checked", "light", "council_budget"), r.stderr)
        # the uncapped key in AI_GATEWAY_API_KEY and in GSTACK_AIGATEWAY_ENV is never used
        self.assertTrue(Stub.auth); self.assertEqual(set(Stub.auth), {f"Bearer {self.COUNCIL_KEY}"})
        # Perplexity's unbounded fee keeps it unsent in a budgeted call (DC-003.4)
        self.assertEqual({s["model"] for s in Stub.seen}, {V[0], V[2]})
        cb = ms["council_budget"]
        self.assertEqual((cb["run"], cb["budget_file"]), ("dc008-test", b["GSTACK_COUNCIL_BUDGET"]))
        self.assertIsInstance(cb["left_usd"], (int, float))
        sent = {v["model"]: v for v in cb["voices"]}
        self.assertEqual(set(sent), {V[0], V[2]}, cb)
        for v in sent.values():
            self.assertEqual(set(v), {"model", "reserved_usd", "settled_usd", "budget_state"}, v)
            self.assertEqual(v["budget_state"], "settled"); self.assertLessEqual(v["settled_usd"], v["reserved_usd"])
        line = self.council_ledger()[0]
        self.assertEqual(cb["left_usd"], line["budget"]["left_usd"], "copied from the council, never computed here")

    def test_dc008_a_council_refusal_is_typed_and_not_retried(self):
        b = self.council_budget(limit="0.01")       # two voices at $0.05 each don't fit
        r, ms = self.run_select("recommend", str(self.pfile), str(self.design), answers={"docs_only": 1}, **b)
        self.assertEqual((r.returncode, ms["status"], ms["why"]), (4, "unusable", "council refused: budget_exhausted"), r.stderr)
        self.assertEqual(ms["council_budget"], {"run": "dc008-test", "refused": "budget_exhausted"})
        self.assertEqual(Stub.seen, [])
        b = self.council_budget()
        Path(b["GSTACK_COUNCIL_AIGATEWAY_ENV"]).write_text("AI_GATEWAY_API_KEY=a-different-key\n")
        r, ms = self.run_select("recommend", str(self.pfile), str(self.design), answers={"docs_only": 1}, **b)
        self.assertEqual((r.returncode, ms["why"], ms["council_budget"]["refused"]), (4, "council refused: budget_key_mismatch", "budget_key_mismatch"), r.stderr)
        self.assertEqual(Stub.seen, [])

    def test_dc008_an_overrun_keeps_the_answers_and_exits_6(self):
        b = self.council_budget()
        Stub.cost = "0.2"                            # above a $0.05 reservation
        r, ms = self.run_select("recommend", str(self.pfile), str(self.design), answers={"docs_only": 1}, **b)
        self.assertEqual(r.returncode, 6, r.stderr); self.assertIn("council budget overrun", r.stderr)
        self.assertEqual((ms["status"], ms["tier"]), ("checked", "light"))
        self.assertIs(ms["council_budget"]["ceiling_exceeded"], True)
        self.assertIn("ceiling_exceeded", {v["budget_state"] for v in ms["council_budget"]["voices"]})

    def test_dc008_an_overrun_is_exit_6_on_every_path_after_the_council(self):
        # review t7720omy F1: Jev down while Luna is charged over its reservation
        b = self.council_budget()
        Stub.cost = "0.2"; Stub.down = {V[0]}
        r, ms = self.run_select("recommend", str(self.pfile), str(self.design), answers={"docs_only": 1}, **b)
        self.assertEqual((r.returncode, ms["status"]), (6, "unusable"), r.stderr)
        self.assertIn("council budget overrun", r.stderr)
        self.assertIs(ms["council_budget"]["ceiling_exceeded"], True)
        # an override refused below the floor still records the budget and exits 6
        Stub.down = set()
        pk = json.loads(self.pfile.read_text()); pk["model_selection"] = {"override": {"tier": "light", "reason": "cheaper"}}
        self.pfile.write_text(json.dumps(pk))
        b = self.council_budget()
        r, ms = self.run_select("recommend", str(self.pfile), str(self.design), answers={"risky": 1}, **b)
        self.assertEqual(r.returncode, 6, r.stderr)
        self.assertIn("override_below_floor", r.stderr); self.assertIn("council budget overrun", r.stderr)
        self.assertIs(ms["council_budget"]["ceiling_exceeded"], True)
        self.assertEqual(ms["override"], {"tier": "light", "reason": "cheaper"})

    def write_council_history(self, n):
        """n scored council lines for model_select where the majority and Jev both said a cheap tier and the item cleared."""
        d = self.root / "reviews" / "decisions"; d.mkdir(parents=True, exist_ok=True)
        qs = ["trust_boundary", "cross_file", "docs_only", "has_tests", "risky"]
        with open(d / "202610.jsonl", "a") as fh:
            for i in range(n):
                answers = {q: {"type": "predicate", "majority": 0.1, "agreed": True, "tie": False, "available": 3,
                               "by_voice": {m: {"probability": 0.1} for m in V}} for q in qs}
                fh.write(json.dumps({"id": f"h{i:03d}", "ts": "2026-10-18T00:00:00+00:00", "caller": "model_select", "ref": f"h{i}",
                                     "questions": [{"name": q, "type": "predicate"} for q in qs],
                                     "voices": [{"model": m, "status": 200, "latency_ms": 1, "cost": "0.00001", "input_tokens": 1} for m in V],
                                     "answers": answers, "quorum": "full", "credential": "env",
                                     "outcome": {"rounds_used": 1, "blocking_findings": 0}}) + "\n")

    def test_an_override_wins_and_is_recorded_and_a_bad_one_is_refused(self):
        pk = packet(self.d, self.base, self.head, model_selection={"override": {"tier": "floor", "reason": "touches the token path"}})
        self.pfile.write_text(json.dumps(pk))
        r, ms = self.run_select("recommend", str(self.pfile), str(self.design), answers={"docs_only": 1})
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual((ms["tier"], ms["applied_tier"], ms["override"]["reason"]), ("light", "floor", "touches the token path"))
        for bad in ({"tier": "haiku", "reason": "cheaper"}, {"tier": "light"}, {"tier": "nano", "reason": "x"}):
            pk["model_selection"] = {"override": bad}; self.pfile.write_text(json.dumps(pk))
            r, ms = self.run_select("recommend", str(self.pfile), str(self.design), answers={})
            self.assertEqual(r.returncode, 2, (bad, r.stderr))
            self.assertIn("override", r.stderr)
        # MR-001.7 as amended: a trust-boundary or risky item can't be overridden below the floor
        for answers in ({"trust_boundary": 1}, {"risky": 1}):
            pk["model_selection"] = {"override": {"tier": "light", "reason": "cheaper"}}; self.pfile.write_text(json.dumps(pk))
            r, _ = self.run_select("recommend", str(self.pfile), str(self.design), answers=answers)
            self.assertEqual(r.returncode, 2, (answers, r.stderr)); self.assertIn("override_below_floor", r.stderr)
            pk["model_selection"] = {"override": {"tier": "floor", "reason": "agreed"}}; self.pfile.write_text(json.dumps(pk))
            r, ms = self.run_select("recommend", str(self.pfile), str(self.design), answers=answers)
            self.assertEqual((r.returncode, ms["applied_tier"]), (0, "floor"), (answers, r.stderr))
        # the overridden item is counted apart from the scored ones
        self.ledger().write_text(json.dumps({"review_id": "o", "recommendation": {"tier": "light", "rule": "docs_only", "mode": "shadow"},
                                             "declared_tier": "floor", "override": {"tier": "floor", "reason": "x"},
                                             "outcome": {"rounds_used": 1, "blocking_findings": 0, "unknowns_raised": 0, "release_outcome": "x"}}) + "\n")
        r, _ = self.run_select("score", "--repo", str(self.d))
        self.assertIn("1 lines, 0 scored (shadow), 1 overridden", r.stdout)


if __name__ == "__main__":
    unittest.main()
