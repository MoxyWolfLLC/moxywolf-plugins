#!/usr/bin/env python3
"""XE-079: a review whose first reviewer is out of credits goes to OpenRouter, or never opens.

The case is 2026-12-22's: a Claude-built packet allowing only claude and codex, no OpenRouter key in the
environment, and Codex answering "Your workspace is out of credits" partway through the review. Real
`open` and `round` processes, a codex on PATH that fails that way, and a local server for OpenRouter.
"""
import json
import os
import pickle
import re
import subprocess
import sys
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import peer_review as pr  # noqa: E402

CLEAN = json.dumps({"verdict": "no_blocking_findings", "acceptance": [{"criterion": "c", "met": True, "evidence": "e"}],
                    "findings": [], "blocker_resolutions": [], "regressions_from_fixes": [], "unknowns": [], "notes": "n"})
LAST_NIGHT = ["claude", "codex"]
FULL = list(pr.FALLBACK_CHAIN)


class Fallback(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory(); self.addCleanup(t.cleanup)
        self.tmp = Path(t.name)
        self.asked, self.refused = [], set()
        case = self

        class Handler(BaseHTTPRequestHandler):
            def do_POST(self):
                model = json.loads(self.rfile.read(int(self.headers["Content-Length"])))["model"]
                case.asked.append(model)
                down = model.split("/")[0] in case.refused
                body = json.dumps({"error": "down"} if down else {"model": model, "usage": {}, "choices": [
                    {"finish_reason": "stop", "message": {"content": CLEAN}}]}).encode()
                self.send_response(503 if down else 200)
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def log_message(self, *a):
                pass

        server = HTTPServer(("127.0.0.1", 0), Handler)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close); self.addCleanup(server.shutdown)
        bin_ = self.tmp / "bin"; bin_.mkdir()
        codex = bin_ / "codex"
        codex.write_text("#!/bin/sh\necho 'ERROR: Your workspace is out of credits. Add credits to continue.' >&2\nexit 1\n")
        codex.chmod(0o755)
        key = self.tmp / "openrouter.env"; key.write_text("OPENROUTER_API_KEY=test\n")
        self.env = {k: v for k, v in os.environ.items() if not k.startswith(("GSTACK_", "OPENROUTER"))}
        self.env.update(PATH=f"{bin_}:{os.environ['PATH']}", GSTACK_PEER_REVIEW_DIR=str(self.tmp / "reviews"),
                        GSTACK_OPENROUTER_ENV=str(key), NO_PROXY="127.0.0.1", no_proxy="127.0.0.1",
                        GSTACK_OPENROUTER_URL=f"http://127.0.0.1:{server.server_port}/")
        self.repo = self.tmp / "repo"; self.repo.mkdir()
        self.git("init", "-q"); self.git("config", "user.email", "t@t"); self.git("config", "user.name", "t")
        self.base, self.head = self.commit("one"), self.commit("two")

    def git(self, *a):
        return subprocess.run(["git", *a], cwd=self.repo, check=True, capture_output=True, text=True).stdout.strip()

    def commit(self, text):
        for n in "ab":
            (self.repo / f"{n}.txt").write_text(text + "\n")
        self.git("add", "-A"); self.git("commit", "-qm", text)
        return self.git("rev-parse", "HEAD")

    def cli(self, *a):
        return subprocess.run([sys.executable, str(HERE / "peer_review.py"), *a], env=self.env, capture_output=True, text=True)

    def open(self, tools, risky=False, lanes=None, **data_use):
        p = {"outcome": "o", "acceptance_criteria": ["c"], "changed_behavior": "b", "exclusions": [], "release_owner": "o",
             "tests": {"commands": [], "results": "r", "environment": "e"}, "prior_findings": [],
             "coverage": {"status": "checked", "criteria": [{"item": "f", "criterion_no": 1, "declared": "f", "probability": 1.0}]},
             "repos": [{"path": str(self.repo), "base": self.base, "head": self.head}],
             "model_selection": {"booleans": {"risky": risky}},
             "data_use": {"owner": "o", "classification": "internal", "allow_repository": True, "allow_history": True,
                          "allowed_tools": tools, "allowed_commands": [], "output_roots": [str(self.tmp)], **data_use}}
        if lanes:
            p["review_lanes"] = lanes
        f = self.tmp / "packet.json"; f.write_text(json.dumps(p))
        return self.cli("open", "--builder", "claude", "--packet", str(f))

    def round(self, *a, **k):
        r = self.open(*a, **k)
        self.assertEqual(r.returncode, 0, r.stderr)
        rid = json.loads(r.stdout[r.stdout.index("{"):])["review_id"]
        r = self.cli("round", rid)
        path = self.tmp / "reviews" / rid / "round-1.json"
        self.assertTrue(path.exists(), r.stderr[-1500:])
        return json.loads(path.read_text())

    def refused_at_open(self, r, *words):
        self.assertEqual(r.returncode, 2, r.stdout[-300:] + r.stderr[-300:])
        for w in words:
            self.assertIn(w, r.stderr)
        self.assertEqual(list((self.tmp / "reviews").glob("*/state.json")), [])

    def test_last_nights_packet_never_opens(self):
        self.refused_at_open(self.open(LAST_NIGHT), "openrouter-gpt", "openrouter-gemini", "allowed_tools")

    def test_half_a_fallback_never_opens(self):
        self.refused_at_open(self.open(["codex", "openrouter-gpt"]), "openrouter-gemini")

    def test_a_missing_key_never_opens(self):
        del self.env["GSTACK_OPENROUTER_ENV"]
        self.refused_at_open(self.open(FULL), "GSTACK_OPENROUTER_ENV")

    def test_codex_out_of_credits_is_reviewed_by_openrouter_and_a_second_company(self):
        r = self.round(FULL, risky=True)
        self.assertEqual(r["outcome"], "no_blocking_findings", r.get("error"))
        self.assertEqual([x["tool"] for x in r["reviewers"]], ["openrouter-gpt", "openrouter-gemini"])
        self.assertIn("out of credits", r["fallbacks"][0]["why"])
        self.assertEqual([m.split("/")[0] for m in self.asked], ["openai", "google"])

    def test_a_reviewer_already_down_is_not_picked_as_second(self):
        self.refused = {"openai"}
        r = self.round(FULL, risky=True)
        self.assertEqual(r["outcome"], "no_blocking_findings", r.get("error"))
        self.assertEqual([x["tool"] for x in r["reviewers"]], ["openrouter-gemini"])
        self.assertEqual(r["shortfall"]["reasons"], ["risky"])

    def test_a_second_reviewer_that_cannot_run_leaves_the_first_review_and_a_shortfall(self):
        self.refused = {"google"}
        r = self.round(FULL, risky=True)
        self.assertEqual(r["outcome"], "no_blocking_findings", r.get("error"))
        self.assertEqual([x["tool"] for x in r["reviewers"]], ["openrouter-gpt"])
        self.assertEqual([x["tool"] for x in r["shortfall"]["unavailable"]], ["openrouter-gemini"])
        self.assertEqual(r["second_fallbacks"], r["shortfall"]["unavailable"])

    def test_a_lane_review_falls_back_too(self):
        r = self.round(FULL, lanes=2)
        self.assertEqual((r["outcome"], r["reviewer"]), ("no_blocking_findings", "openrouter-gpt"), r.get("error"))
        self.assertEqual(len(r["lanes"]), 2)

    def test_a_declared_no_fallback_opens_and_its_failure_says_what_was_skipped(self):
        r = self.round(LAST_NIGHT, no_fallback="client code, Codex only")
        self.assertEqual(r["outcome"], "review_unavailable")
        self.assertIn("fallback not tried: openrouter-gpt", r["error"])

    def test_a_skipped_reviewer_is_still_named_after_a_later_one_was_tried(self):
        self.refused = {"google"}
        r = self.round(["codex", "openrouter-gemini"], no_fallback="no GPT for this code")
        self.assertEqual((r["outcome"], r["fallbacks"][0]["to"]), ("review_unavailable", "openrouter-gemini"))
        self.assertIn("fallback not tried: openrouter-gpt", r["error"])
        self.assertIn("Don't wait", r["error"])

    def test_a_blank_no_fallback_is_no_reason_and_a_real_one_is_kept(self):
        self.refused_at_open(self.open(LAST_NIGHT, no_fallback="  "), "openrouter-gpt")
        r = self.open(LAST_NIGHT, no_fallback="client code, Codex only")
        self.assertEqual(r.returncode, 0, r.stderr)
        kept = json.loads(next((self.tmp / "reviews").glob("*/packet.json")).read_text())
        self.assertEqual(kept["data_use"]["no_fallback"], "client code, Codex only")

    def test_a_forced_reviewer_the_grant_leaves_out_is_refused(self):
        self.env["GSTACK_REVIEWER"] = "openrouter-gpt"
        self.refused_at_open(self.open(["codex"]), "tool destination denied: openrouter-gpt")
        self.assertEqual(self.asked, [])

    def test_a_forced_reviewer_waives_only_the_refusal(self):
        self.env["GSTACK_REVIEWER"] = "openrouter-gpt"
        r = self.round(["openrouter-gpt"], risky=True)
        self.assertEqual((r["outcome"], r["reviewer"]), ("no_blocking_findings", "openrouter-gpt"), r.get("error"))
        self.assertEqual(r["shortfall"]["reasons"], ["risky"])
        self.env["GSTACK_REVIEWER"] = "claude"
        r = self.open(["claude"])
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("reviewer_not_independent", r.stdout + r.stderr)

    def test_the_error_survives_a_process_boundary(self):
        e = pickle.loads(pickle.dumps(pr.ReviewError("review_unavailable", "x")))
        self.assertEqual((e.outcome, e.detail), ("review_unavailable", "x"))

    def test_the_documented_claude_packets_carry_the_whole_chain(self):
        root = HERE.parent
        for f in ("commands/gstack-peer-review.md", "skills/gstack-execution/references/peer-review-contract.md"):
            grants = [json.loads(g) for g in re.findall(r'"allowed_tools": (\[[^\]]*\])', (root / f).read_text())]
            self.assertIn(FULL, grants, f)
            for g in grants:   # a grant without claude is for Claude-built code; one that could be is complete
                self.assertTrue(set(FULL) <= set(g) or g == ["claude"], f"{f}: {g}")


if __name__ == "__main__":
    unittest.main()
