#!/usr/bin/env python3
"""Offline tests for small.py: no network, no key. python3 scripts/test_small.py"""
import io, json, os, re, shlex, subprocess, sys, tempfile, unittest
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

    def test_primebox_protects_senders_before_model_and_uses_all_bodies(self):
        policy = {"self": ["owner@example.invalid"], "team": ["team@example.invalid"],
                  "prior_outbound": ["prior@example.invalid"]}
        items = [
            {"id": "x", "sender": "other@example.invalid", "target_index": 1,
             "thread_bodies": ["Old unsubscribe.", "Could we talk?", "Later message."]},
            {"id": "o", "sender": "OWNER@EXAMPLE.INVALID", "target_index": 0, "thread_bodies": ["Looks like junk."]},
            {"id": "t", "sender": " team@example.invalid ", "target_index": 0, "thread_bodies": ["Unsubscribe."]},
            {"id": "p", "sender": "prior@example.invalid", "target_index": 0, "thread_bodies": ["One emoji."]},
        ]
        prepared = small.prepare_primebox(items, policy)
        system = small.sort_system(LABELS, primebox=True)
        body = '{"target_index":1,"thread_bodies":["Old unsubscribe.","Could we talk?","Later message."]}'
        self.assertIn("Classify only thread_bodies[target_index]", system)
        post, calls = fake({body: "junk"})
        out = []
        small.sort(prepared, LABELS, "gemma", 1, "k", post, out.append, primebox=True)
        self.assertEqual(len(calls), 1)
        self.assertEqual(calls[0], small.body("gemma", system, body))
        self.assertEqual(small.sort_estimate(prepared, system, "gemma", protect=True),
                         small.estimate("gemma", system, body))
        rows = [json.loads(x) for x in out]
        self.assertEqual([r["id"] for r in rows], ["o", "t", "p", "x"])
        self.assertEqual([r["label"] for r in rows], ["reply", "reply", "reply", "junk"])
        self.assertEqual([r["source"] for r in rows], ["sender_rule", "sender_rule", "sender_rule", "model"])

    def test_primebox_address_lookalikes_and_quoted_from_cannot_trigger_protection(self):
        policy = {"self": ["owner@example.invalid"], "team": ["team@example.invalid"],
                  "prior_outbound": ["prior@example.invalid"]}
        raw = [
            {"id": "quote", "sender": "stranger@example.invalid", "target_index": 2,
             "thread_bodies": ["From: team@example.invalid", "From: prior@example.invalid", "Forwarded text"]},
            {"id": "prefix", "sender": "notprior@example.invalid", "target_index": 0, "thread_bodies": ["Another item."]},
            {"id": "domain", "sender": "other@example.invalid", "target_index": 0, "thread_bodies": ["Same domain."]},
        ]
        items = small.prepare_primebox(raw, policy)
        post, calls = fake()
        out = []
        small.sort(items, LABELS, "gemma", 1, "k", post, out.append, primebox=True)
        self.assertEqual(len(calls), len(raw))
        self.assertEqual([(r["id"], r["source"]) for r in map(json.loads, out)],
                         [(it["id"], "model") for it in raw])

    def test_primebox_rejects_snippets_incomplete_records_and_duplicate_ids(self):
        policy = {"self": ["owner@example.invalid"], "team": [], "prior_outbound": []}
        good = {"id": "x", "sender": "other@example.invalid", "target_index": 0, "thread_bodies": ["full"]}
        for bad in ({"id": "x", "sender": "other@example.invalid", "text": MARKER},
                    {**good, "thread_bodies": []}, {**good, "thread_bodies": ["", " "]},
                    {**good, "sender": MARKER}, {**good, "thread_bodies": ["ok", None]}):
            with self.subTest(item=bad), self.assertRaises(small.Stop) as err:
                small.prepare_primebox([bad], policy)
            self.assertNotIn(MARKER, str(err.exception))
        with self.assertRaisesRegex(small.Stop, "duplicate id"):
            small.prepare_primebox([good, good], policy)

    def test_primebox_rejects_invalid_target_even_for_known_sender(self):
        policy = {"self": ["owner@example.invalid"], "team": [], "prior_outbound": []}
        item = {"id": "x", "sender": "owner@example.invalid", "thread_bodies": ["Context.", "Reply."]}
        for target in (None, True, False, -1, 2, 0.0, "0"):
            with self.subTest(target=target), self.assertRaisesRegex(small.Stop, "valid target_index"):
                small.prepare_primebox([{**item, "target_index": target}], policy)
        self.assertTrue(small.prepare_primebox([{**item, "target_index": 0}], policy)[0]["protected"])

    def test_primebox_rejects_blank_bodies_even_outside_target(self):
        policy = {"self": ["owner@example.invalid"], "team": [], "prior_outbound": []}
        for sender in ("owner@example.invalid", "other@example.invalid"):
            for target in (0, 1):
                with self.subTest(sender=sender, target=target), self.assertRaisesRegex(small.Stop, "full thread bodies"):
                    small.prepare_primebox([{"id": "x", "sender": sender, "target_index": target,
                                             "thread_bodies": [" \t ", "Reply."]}], policy)

    def test_primebox_dry_excludes_protected_and_requires_policy_and_reply_first(self):
        batch = items_file([json.dumps({"id": "o", "sender": "owner@example.invalid", "target_index": 0,
                                       "thread_bodies": ["Not sent to the model."]})])
        policy = items_file([json.dumps({"self": ["owner@example.invalid"], "team": [], "prior_outbound": []})])
        args = ["sort", "--primebox", "--items", batch, "--max-usd", "1", "--dry"]
        r = cli(args + ["--labels", "reply,junk"])
        self.assertEqual(r.returncode, 1)
        self.assertIn("--sender-policy", r.stderr)
        r = cli(args + ["--sender-policy", policy, "--labels", "junk,reply"])
        self.assertEqual(r.returncode, 1)
        r = cli(args + ["--sender-policy", policy, "--labels", "reply,junk"])
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(json.loads(r.stdout), {"model": "gemma", "items": 1, "model_requests": 0,
                                                 "protected": 1, "estimate_usd": 0.0, "fits_estimated_cap": True})

    def test_primebox_policy_fail_closed_no_sensitive_values_in_errors(self):
        batch = items_file([json.dumps({"id": "o", "sender": "owner@example.invalid", "target_index": 0,
                                       "thread_bodies": [MARKER]})])
        args = ["sort", "--primebox", "--items", batch, "--max-usd", "1", "--dry",
                "--labels", "reply,junk", "--sender-policy"]
        for value in ({}, {"self": [], "team": [], "prior_outbound": []},
                      {"self": ["owner@example.invalid"], "team": [MARKER], "prior_outbound": []}):
            r = cli(args + [items_file([json.dumps(value)])])
            self.assertEqual(r.returncode, 1)
            self.assertNotIn(MARKER, r.stdout + r.stderr)

    def test_generic_sort_extra_protected_field_does_not_bypass_batch_cap(self):
        items = [{**i, "protected": True} for i in self.items]
        post, calls = fake()
        system = small.sort_system(LABELS)
        cap = small.estimate("gemma", system, items[0]["text"]) * 1.1
        with self.assertRaisesRegex(small.Stop, "nothing sent"):
            small.sort(items, LABELS, "gemma", cap, "k", post)
        self.assertEqual(calls, [])

    def test_primebox_full_body_preflight_refuses_over_cap_without_output(self):
        raw = [{"id": "x", "sender": "other@example.invalid", "target_index": 1,
                "thread_bodies": ["a" * 3000, "b" * 3000]}]
        policy = {"self": ["owner@example.invalid"], "team": [], "prior_outbound": []}
        items = small.prepare_primebox(raw, policy)
        post, calls = fake()
        out = []
        with self.assertRaisesRegex(small.Stop, "nothing sent"):
            small.sort(items, LABELS, "gemma", .0001, "k", post, out.append, primebox=True)
        self.assertEqual((calls, out), ([], []))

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


class Recipes(unittest.TestCase):
    def test_guide_reaches_every_request(self):
        post, calls = fake()
        small.sort([{"id": "a", "text": "hi"}], LABELS, "gemma", 1, "k", post, lambda _: None,
                   guide="A polite no is stop.")
        self.assertIn("Label rules:\nA polite no is stop.", calls[0]["messages"][0]["content"])
        self.assertNotIn("Label rules", small.sort_system(LABELS))

    def test_sender_policy_protects_known_senders_in_generic_sort(self):
        policy = {"self": ["owner@example.invalid"], "team": [], "prior_outbound": ["li:ABC123"]}
        raw = [{"id": "a", "text": "newsletter", "sender": "list@example.invalid"},
               {"id": "b", "text": f"{MARKER} from the owner", "sender": "Owner@Example.invalid"},
               {"id": "c", "text": f"{MARKER} a DM", "sender": "li:ABC123", "protected": False}]
        items = small.prepare_senders(raw, policy)
        post, calls = fake({"newsletter": "junk"})
        out = []
        small.sort(items, ["person", "notice", "junk"], "gemma", 1, "k", post, out.append, senders=True)
        rows = [json.loads(o) for o in out]
        self.assertEqual(len(calls), 1)
        self.assertNotIn(MARKER, json.dumps(calls))
        self.assertEqual([(r["id"], r["label"], r["source"]) for r in rows],
                         [("b", "person", "sender_rule"), ("c", "person", "sender_rule"), ("a", "junk", "model")])

    def test_generic_sender_policy_fails_closed(self):
        pol = items_file([json.dumps({"self": ["owner@example.invalid"], "team": [], "prior_outbound": []})])
        for line in ('{"id":"x","text":"t"}', '{"id":"x","text":"t","sender":"Owner <owner@example.invalid>"}'):
            r = cli(["sort", "--labels", "a,b", "--items", items_file([line]), "--sender-policy", pol,
                     "--max-usd", "1", "--dry"])
            self.assertEqual(r.returncode, 1)
            self.assertIn("needs a sender", r.stderr)
        r = cli(["sort", "--labels", "a,b", "--items", items_file(['{"id":"x","text":"t","sender":"owner@example.invalid"}']),
                 "--sender-policy", pol, "--max-usd", "1", "--dry"])
        self.assertEqual(json.loads(r.stdout)["protected"], 1)

    def test_corrections_become_examples_for_their_recipe_only(self):
        ex = items_file([json.dumps({"recipe": "gmail", "text": "Weekly meeting notes", "label": "person",
                                     "rule": "meeting notes are never junk"}),
                         json.dumps({"recipe": "linkedin-dm", "text": "no thanks", "label": "stop", "rule": ""})])
        examples = small.read_examples(ex, "gmail", ["person", "notice", "newsletter", "junk"])
        self.assertEqual([e["text"] for e in examples], ["Weekly meeting notes"])
        post, calls = fake()
        small.sort([{"id": "a", "text": "hi"}], ["person", "junk"], "gemma", 1, "k", post, lambda _: None,
                   examples=examples)
        system = calls[0]["messages"][0]["content"]
        self.assertIn("Weekly meeting notes", system)
        self.assertNotIn("no thanks", system)

    def test_corrections_fail_closed(self):
        items = items_file(['{"id":"x","text":"t"}'])
        for line, err in (({"recipe": "gmail", "text": "t", "label": "maybe"}, "not one of --labels"),
                          ({"recipe": "gmail", "text": "x" * 601, "label": "a"}, "short excerpt"),
                          ({"recipe": "gmail", "label": "a"}, "needs recipe, text and label")):
            r = cli(["sort", "--labels", "a,b", "--items", items, "--examples", items_file([json.dumps(line)]),
                     "--recipe", "gmail", "--max-usd", "1", "--dry"])
            self.assertEqual(r.returncode, 1)
            self.assertIn(err, r.stderr)
        r = cli(["sort", "--labels", "a,b", "--items", items, "--recipe", "gmail", "--max-usd", "1", "--dry"])
        self.assertIn("supplied together", r.stderr)
        r = cli(["sort", "--labels", "a,b", "--items", items, "--examples", items_file(['{}']),
                 "--recipe", "gmial", "--max-usd", "1", "--dry"])
        self.assertIn("--recipe must be one of", r.stderr)

    def test_shipped_guides_and_prompt_load(self):
        ref = Path(SCRIPT).resolve().parent.parent / "references"
        for g in sorted((ref / "guides").glob("*.md")):
            m = small.GUIDE_LABELS.search(g.read_text())
            self.assertIsNotNone(m, g.name)
            r = cli(["sort", "--labels", m.group(1).replace(" ", ""), "--items", items_file(['{"id":"x","text":"t"}']),
                     "--guide", str(g), "--max-usd", "1", "--dry"])
            self.assertEqual(r.returncode, 0, g.name)
        self.assertTrue((ref / "prompts" / "action-items.md").read_text().strip())

    def test_documented_sort_invocations_run_as_written(self):
        """Every `sort ... --guide ...` command in the README runs, exactly as written, as a dry run."""
        root = Path(SCRIPT).resolve().parent.parent
        readme = (root / "README.md").read_text()
        cmds = [c for c in re.findall(r"`(sort [^`]*--guide [^`]*)`", readme)]
        self.assertGreaterEqual(len(cmds), 5)
        d = Path(tempfile.mkdtemp())
        pol = d / "policy.json"
        pol.write_text(json.dumps({"self": ["owner@example.invalid"], "team": [], "prior_outbound": []}))
        for cmd in cmds:
            args = shlex.split(cmd)
            primebox = "--primebox" in args
            if primebox:
                line = {"id": "x", "sender": "a@example.invalid", "thread_bodies": ["t"], "target_index": 0}
            else:
                line = {"id": "x", "text": "t", "sender": "li:Abc" if "reply-stop" in cmd else "a@example.invalid"}
            items = items_file([json.dumps(line)])
            fixed = []
            for i, a in enumerate(args):
                prev = args[i - 1] if i else ""
                if prev == "--guide":
                    a = str(root / a.removeprefix("$P/"))  # README runs with P set to the plugin root
                elif prev == "--sender-policy":
                    a = str(pol)
                elif prev == "--items":
                    a = items
                fixed.append(a)
            if "--items" not in fixed:
                fixed += ["--items", items]
            if "--max-usd" not in fixed:
                fixed += ["--max-usd", "1"]
            if "--dry" not in fixed:
                fixed.append("--dry")
            r = cli(fixed)
            self.assertEqual(r.returncode, 0, cmd + " :: " + r.stderr)

    def test_guide_labels_must_match_run_labels(self):
        guide = Path(SCRIPT).resolve().parent.parent / "references" / "guides" / "primebox.md"
        r = cli(["sort", "--labels", "reply,stop,junk", "--items", items_file(['{"id":"x","text":"t"}']),
                 "--guide", str(guide), "--max-usd", "1", "--dry"])
        self.assertEqual(r.returncode, 1)
        self.assertIn("different labels", r.stderr)
        small.check_guide_labels("No label line here.", ["a", "b"])  # a guide without a Labels: line is free-form
        small.check_guide_labels("Labels: b, a.", ["a", "b"])
        with self.assertRaises(small.Stop):
            small.check_guide_labels("Labels: a,b,c.", ["a", "b"])

    def test_keep_list_protects_without_another_category_generic_and_primebox(self):
        policy = {"self": ["owner@example.invalid"], "team": [], "prior_outbound": [],
                  "keep": ["notes@example.invalid", "li:KeepMe"]}
        raw = [{"id": "a", "text": f"{MARKER} meeting notes", "sender": "Notes@example.invalid"},
               {"id": "b", "text": f"{MARKER} dm", "sender": "li:KeepMe"},
               {"id": "c", "text": "promo", "sender": "list@example.invalid"}]
        post, calls = fake({"promo": "junk"})
        out = []
        small.sort(small.prepare_senders(raw, policy), ["person", "notice", "junk"], "gemma", 1, "k", post,
                   out.append, senders=True)
        rows = [json.loads(o) for o in out]
        self.assertEqual(len(calls), 1)
        self.assertNotIn(MARKER, json.dumps(calls))
        self.assertEqual([(r["id"], r["source"]) for r in rows], [("a", "sender_rule"), ("b", "sender_rule"), ("c", "model")])
        pb = [{"id": "p1", "sender": "notes@example.invalid", "thread_bodies": [f"{MARKER} notes"], "target_index": 0},
              {"id": "p2", "sender": "x@example.invalid", "thread_bodies": ["hello"], "target_index": 0}]
        post, calls = fake()
        out = []
        pb_policy = dict(policy, keep=["notes@example.invalid"])  # Primebox policies hold mailboxes only
        small.sort(small.prepare_primebox(pb, pb_policy), ["reply", "stop", "junk"], "gemma", 1, "k", post,
                   out.append, primebox=True)
        rows = [json.loads(o) for o in out]
        self.assertEqual(len(calls), 1)
        self.assertNotIn(MARKER, json.dumps(calls))
        self.assertEqual(rows[0]["id"], "p1")
        self.assertEqual(rows[0]["source"], "sender_rule")
        # older policies without keep still load; unknown keys and bad keep entries fail closed
        small.known_senders({"self": ["o@example.invalid"], "team": [], "prior_outbound": []})
        for bad in ({"self": ["o@example.invalid"], "team": [], "prior_outbound": [], "vip": []},
                    {"self": ["o@example.invalid"], "team": [], "prior_outbound": [], "keep": "x@example.invalid"},
                    {"self": ["o@example.invalid"], "team": [], "prior_outbound": [], "keep": ["Name <x@example.invalid>"]}):
            with self.assertRaises(small.Stop):
                small.known_senders(bad, linkedin=True)

    def test_linkedin_ids_match_verbatim_case(self):
        policy = {"self": ["owner@example.invalid"], "team": [], "prior_outbound": ["li:DemoABC"]}
        items = small.prepare_senders([{"id": "a", "text": "t", "sender": "li:demoabc"},
                                       {"id": "b", "text": "t", "sender": "li:DemoABC"},
                                       {"id": "c", "text": "t", "sender": "OWNER@example.invalid"}], policy)
        self.assertEqual([it["protected"] for it in items], [False, True, True])

    def test_examples_and_guide_count_toward_the_estimate(self):
        items = [{"id": "a", "text": "hi", "protected": False}]
        base = small.sort_estimate(items, small.sort_system(LABELS), "gemma")
        ex = [{"text": "x" * 600, "label": "stop", "rule": "a polite no is stop"}]
        with_both = small.sort_estimate(items, small.sort_system(LABELS, guide="g" * 300, examples=ex), "gemma")
        pin = small.CONFIG["models"]["gemma"]["price"][0]
        # at least the added bytes, priced at one token per byte (an estimate, not a verified hard cap)
        self.assertGreaterEqual(with_both - base, (600 + 300) * pin / 1e6)


if __name__ == "__main__":
    unittest.main(verbosity=1)
