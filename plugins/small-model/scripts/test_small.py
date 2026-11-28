#!/usr/bin/env python3
"""Offline tests for small.py: no network, no key. python3 scripts/test_small.py"""
import io, json, os, subprocess, sys, tempfile, unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import small  # noqa: E402

SCRIPT = str(Path(__file__).resolve().parent / "small.py")
MARKER = "SECRET-PROSPECT-MARKER"
LABELS = ["reply", "stop", "junk"]


def fake(answers=None, usage=None, status=200):
    calls = []
    def post(url, payload, key):
        calls.append(payload)
        text = payload["messages"][-1]["content"]
        label = (answers or {}).get(text, "reply")
        u = {"prompt_tokens": 100, "completion_tokens": 10} if usage is None else usage
        return status, {"choices": [{"message": {"content": f'{{"label":"{label}","confidence":0.9}}'}}], "usage": u}
    return post, calls


def items_file(lines):
    p = Path(tempfile.mkdtemp()) / "items.jsonl"
    p.write_text("\n".join(lines), encoding="utf-8")
    return str(p)


def cli(args, env_extra=None):
    env = {k: v for k, v in os.environ.items() if k not in ("SMALL_MODEL_LIVE", "AI_GATEWAY_API_KEY", "GSTACK_AIGATEWAY_ENV")}
    env.update(env_extra or {})
    return subprocess.run([sys.executable, SCRIPT, *args], capture_output=True, text=True, env=env)


class T(unittest.TestCase):
    items = [{"id": "a", "text": "Can we talk Tuesday?"}, {"id": "b", "text": "Unsubscribe me."}]

    def test_every_request_sets_zero_data_retention(self):
        post, calls = fake({"Unsubscribe me.": "stop"})
        out = []
        small.sort(self.items, LABELS, "gemma", 1, "k", post, out.append)
        self.assertEqual(len(calls), 2)
        self.assertTrue(all(c["providerOptions"]["gateway"]["zeroDataRetention"] is True for c in calls))
        rows = [json.loads(o) for o in out]
        self.assertEqual([r["label"] for r in rows], ["reply", "stop"])
        self.assertEqual([r["first"] for r in rows], [True, False])
        self.assertTrue(all(set(r) == {"id", "label", "confidence", "first"} for r in rows))  # no item text

    def test_sort_never_drops_an_item(self):
        items = [{"id": str(i), "text": f"t{i}"} for i in range(9)]
        answers = {f"t{i}": ["junk", "stop", "reply"][i % 3] for i in range(9)}
        answers["t4"] = "???"  # unreadable answer
        post, calls = fake(answers)
        out = []
        small.sort(items, LABELS, "gemma", 1, "k", post, out.append)
        rows = [json.loads(o) for o in out]
        self.assertEqual(len(calls), 9)
        self.assertEqual(sorted(r["id"] for r in rows), sorted(i["id"] for i in items))  # every item comes back
        self.assertEqual([r["id"] for r in rows], ["2", "4", "5", "8", "0", "1", "3", "6", "7"])

    def test_unparsed_answers(self):
        self.assertEqual(small.parse_label('{"label":"maybe","confidence":1}', LABELS), ("unparsed", 0.0))
        self.assertEqual(small.parse_label("reply", LABELS), ("unparsed", 0.0))
        self.assertEqual(small.parse_label('ok {"label":"STOP","confidence":0.4}', LABELS), ("stop", 0.4))
        post, _ = fake()
        post_low = lambda u, p, k: (200, {"choices": [{"message": {"content": '{"label":"reply","confidence":0.5}'}}],
                                          "usage": {"prompt_tokens": 1, "completion_tokens": 1}})
        out = []
        small.sort(self.items[:1], LABELS, "gemma", 1, "k", post_low, out.append)
        self.assertEqual(json.loads(out[0])["confidence"], 0.5)

    def test_bad_confidence_counts_as_zero(self):
        for c in ("true", "1.1", "-0.2", '"0.9"', "null"):
            self.assertEqual(small.parse_label('{"label":"stop","confidence":%s}' % c, LABELS), ("stop", 0.0))

    def test_cli_unreadable_file_is_a_clean_stop(self):
        bad = Path(tempfile.mkdtemp()) / f"{MARKER}.jsonl"
        bad.write_bytes(b"\xff\xfe")
        for args in (["sort", "--labels", "reply,stop", "--items"], ["run", "--prompt", "p", "--input"]):
            for f in (str(bad), str(bad) + ".missing"):
                r = cli(args + [f, "--max-usd", "1", "--dry"])
                self.assertEqual(r.returncode, 1)
                self.assertTrue(r.stderr.startswith("stopped:"), r.stderr)
                self.assertNotIn(MARKER, r.stderr)

    def test_cli_duplicate_labels_count_once(self):
        r = cli(["sort", "--labels", "reply,Reply", "--items", items_file([json.dumps(self.items[0])]),
                 "--max-usd", "1", "--dry"])
        self.assertEqual(r.returncode, 1)
        self.assertIn("two different labels", r.stderr)

    def test_refuses_before_sending_when_over_cap(self):
        post, calls = fake()
        with self.assertRaisesRegex(small.Stop, "nothing sent"):
            small.sort(self.items, LABELS, "gemma", 1e-9, "k", post, print)
        self.assertEqual(calls, [])

    def test_stops_before_a_request_that_could_pass_the_cap(self):
        post, calls = fake(usage={"prompt_tokens": 10**6, "completion_tokens": 0})  # bills $0.15
        with self.assertRaisesRegex(small.Stop, "could pass"):
            small.sort(self.items, LABELS, "gemma", 0.1, "k", post, lambda _: None)
        self.assertEqual(len(calls), 1)

    def test_invalid_usage_is_charged_at_the_estimate(self):
        system = small.CLASSIFY_SYSTEM.format(labels=", ".join(LABELS))
        for usage in ({}, {"prompt_tokens": -1, "completion_tokens": 1}, {"prompt_tokens": "9", "completion_tokens": 1},
                      {"prompt_tokens": True, "completion_tokens": 1}):
            post, _ = fake(usage=usage)
            _, usd = small.call("gemma", system, "x", "k", post)
            self.assertEqual(usd, small.estimate("gemma", system, "x"))

    def test_cap_must_be_finite_positive(self):
        for bad in (0, -1, float("nan"), float("inf")):
            with self.assertRaises(small.Stop):
                small.check_cap(bad)

    def test_upstream_text_never_reaches_an_error(self):
        def boom(url, payload, key):
            raise RuntimeError(f"socket closed {MARKER}")
        with self.assertRaises(small.Stop) as cm:
            small.call("gemma", None, "x", "k", boom)
        self.assertNotIn(MARKER, str(cm.exception))
        post, _ = fake(status=500)
        with self.assertRaisesRegex(small.Stop, "HTTP 500"):
            small.call("gemma", None, "x", "k", post)

    def test_cli_names_bad_lines_never_content(self):
        for bad in (f"not json {MARKER}", json.dumps({"id": 5, "text": MARKER})):
            r = cli(["sort", "--labels", "reply,stop", "--items", items_file([json.dumps(self.items[0]), bad]),
                     "--max-usd", "1", "--dry"])
            self.assertEqual(r.returncode, 1)
            self.assertIn("line 2", r.stderr)
            self.assertNotIn(MARKER, r.stdout + r.stderr)

    def test_cli_dry_estimates_and_live_is_held(self):
        f = items_file([json.dumps(i) for i in self.items])
        r = cli(["sort", "--labels", "reply,stop", "--items", f, "--max-usd", "1", "--dry"])
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(json.loads(r.stdout)["items"], 2)
        r = cli(["sort", "--labels", "reply,stop", "--items", f, "--max-usd", "1"], {"AI_GATEWAY_API_KEY": "fake"})
        self.assertEqual(r.returncode, 1)
        self.assertIn("live calls are held", r.stderr)
        r = cli(["run", "--prompt", "Summarize", "--max-usd", "abc"])
        self.assertNotEqual(r.returncode, 0)

    def test_unknown_model_refused(self):
        r = cli(["run", "--prompt", "p", "--model", "gpt", "--max-usd", "1", "--dry"])
        self.assertEqual(r.returncode, 1)
        self.assertIn("unknown model", r.stderr)


if __name__ == "__main__":
    unittest.main(verbosity=1)
