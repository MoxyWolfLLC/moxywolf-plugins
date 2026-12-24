#!/usr/bin/env python3
"""ME-004, XE-090: council's calls go to the AI Gateway, whose Anthropic jobs ask for caching, and record what it did.

Stdlib, offline: urlopen is replaced, so the payload checked is the one call_gateway builds.
"""
import io
import json
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import gateway_dispatch as od  # noqa: E402


def call(job, usage):
    sent = {}

    class Resp(io.BytesIO):
        def __enter__(self): return self
        def __exit__(self, *a): return False

    def fake(req, timeout=None):
        sent.update(json.loads(req.data), _url=req.full_url)
        return Resp(json.dumps({"choices": [], "usage": usage}).encode())
    real, od.urllib.request.urlopen = od.urllib.request.urlopen, fake
    try:
        return sent, od.call_gateway(job, "k", 5)
    finally:
        od.urllib.request.urlopen = real


MSG = [{"role": "user", "content": "q"}]
HIT = {"prompt_tokens": 2000, "prompt_tokens_details": {"cached_tokens": 1500}, "cache_creation_input_tokens": 0}


def test_an_anthropic_job_asks_for_caching_and_records_the_numbers():
    sent, r = call({"id": "a", "model": "anthropic/claude-sonnet-5", "messages": MSG}, HIT)
    assert sent["providerOptions"] == {"gateway": {"caching": "auto"}}, sent
    assert r["ok"] and r["cache"] == {"read": 1500, "write": 0, "requested": True}, r["cache"]


def test_other_providers_and_an_opt_out_send_no_cache_control():
    for job in ({"id": "b", "model": "deepseek/deepseek-chat", "messages": MSG},
                {"id": "c", "model": "anthropic/claude-sonnet-5", "messages": MSG, "cache": False}):
        sent, r = call(job, HIT)
        assert "providerOptions" not in sent, sent
        assert r["cache"]["requested"] is False and r["cache"]["read"] == 1500, "not requested is recorded, numbers kept as returned"
        assert "cache" not in sent, "the job's own flag never reaches the gateway"


def test_every_job_goes_to_the_gateway_and_saved_old_names_still_resolve():
    for asked, want in (("x-ai/grok-4.3", "spacexai/grok-4.3"), ("openai/gpt-4o", "openai/gpt-4o"),
                        ("meta-llama/llama-3.3-70b-instruct", "meta/llama-3.3-70b")):
        sent, _ = call({"id": "h", "model": asked, "messages": MSG}, HIT)
        assert sent["model"] == want and sent["_url"] == "https://ai-gateway.vercel.sh/v1/chat/completions", sent


def test_the_key_is_the_gateways_and_never_the_councils_budgeted_one():
    with tempfile.TemporaryDirectory() as d:
        f, budgeted = Path(d, "a.env"), Path(d, "b.env")
        f.write_text('export AI_GATEWAY_API_KEY="vck_shared"\n')
        budgeted.write_text("AI_GATEWAY_API_KEY=vck_budgeted\n")
        base = {"HOME": d, "OPENROUTER_API_KEY": "sk-or-v1-old", "GSTACK_COUNCIL_AIGATEWAY_ENV": str(budgeted)}
        for var in ("AIGATEWAY_KEY_FILE", "GSTACK_AIGATEWAY_ENV"):
            r = run_key({**base, var: str(f)})
            assert (r.returncode, r.stdout.strip()) == (0, "vck_shared"), r
        r = run_key(base)
        assert r.returncode == 2 and not r.stdout and "AI_GATEWAY_API_KEY not found" in r.stderr, r


def run_key(env):
    return subprocess.run([sys.executable, str(Path(__file__).with_name("gateway_key.py")), "--print"],
                          env=env, capture_output=True, text=True)


def test_missing_fields_are_null_with_a_reason_never_zero():
    _, r = call({"id": "d", "model": "anthropic/claude-sonnet-5", "messages": MSG}, {"prompt_tokens": 10})
    assert r["cache"]["read"] is None and r["cache"]["write"] is None and r["cache"]["reason"], r["cache"]
    _, r = call({"id": "e", "model": "anthropic/claude-sonnet-5", "messages": MSG},
                {"prompt_tokens_details": {"cached_tokens": 7}})
    assert r["cache"]["read"] == 7 and r["cache"]["write"] is None, r["cache"]
    assert r["cache"]["reason"] == "usage lacked cache_creation_input_tokens", r["cache"]
    _, r = call({"id": "f", "model": "anthropic/claude-sonnet-5", "messages": MSG},
                {"cache_creation_input_tokens": 9, "prompt_tokens_details": {}})
    assert (r["cache"]["read"], r["cache"]["write"]) == (None, 9), r["cache"]
    assert r["cache"]["reason"] == "usage lacked prompt_tokens_details.cached_tokens", r["cache"]
    _, r = call({"id": "g", "model": "anthropic/claude-sonnet-5", "messages": MSG}, {"prompt_tokens_details": {}})
    assert r["cache"]["reason"] == "usage lacked prompt_tokens_details.cached_tokens and cache_creation_input_tokens", r["cache"]


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    for fn in tests:
        fn(); print(f"ok  {fn.__name__}")
    print(f"\n{len(tests)} passed")
