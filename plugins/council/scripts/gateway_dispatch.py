#!/usr/bin/env python3
"""
Parallel Vercel AI Gateway dispatcher for Council deliberation.

Calls N AI Gateway chat completions concurrently and writes each response as a
JSON file to an output directory, so the calling skill can read them back.

Usage:
    python3 gateway_dispatch.py \\
        --jobs jobs.json \\
        --out /path/to/output-dir \\
        [--timeout 180]

`jobs.json` shape:
    [
        {
            "id": "round1-deepseek",
            "model": "deepseek/deepseek-v3.2",
            "messages": [{"role": "user", "content": "..."}],
            "temperature": 0.7,
            "max_tokens": 4096
        },
        ...
    ]

Output: one file per job at `{out}/{id}.json`, each containing either:
    {"id": "...", "ok": true,  "response": <gateway response>}
or
    {"id": "...", "ok": false, "error": "<message>"}

Resolves the AI Gateway key via `gateway_key.load_key()`:
    1. AI_GATEWAY_API_KEY env var, or
    2. The team-shared file at
       `MoxyWolf Vault/_Shared Knowledge/Agents and Plugins/aigateway.env`
       (auto-discovered under the Cowork bash sandbox mount or a native macOS
       Google Drive mount).
See `gateway_key.py` for the full lookup order.

Designed to be called from inside Cowork via `mcp__workspace__bash`. Pure-stdlib
to avoid pip install steps in the sandbox; uses urllib for HTTPS.
"""
from __future__ import annotations

import argparse
import concurrent.futures as cf
import json
import os
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

# Sibling module — same scripts/ directory
sys.path.insert(0, str(Path(__file__).resolve().parent))
from gateway_key import load_key, KeyNotFoundError  # noqa: E402


GATEWAY_URL = "https://ai-gateway.vercel.sh/v1/chat/completions"


# XE-090: names saved before the move (a council config, a learned router rule) still resolve.
RENAMED = {"x-ai/": "spacexai/", "meta-llama/llama-3.3-70b-instruct": "meta/llama-3.3-70b",
           "meta-llama/llama-4-scout": "meta/llama-4-scout"}


def gateway_model(slug: str) -> str:
    for old, new in RENAMED.items():
        if slug.startswith(old):
            return new + slug[len(old):]
    return slug


def cache_usage(data) -> dict:
    """ME-004.2: {read, write} from the gateway's usage, or null with the reason.
    Never zero for a field the response didn't carry."""
    u = (data.get("usage") or {}) if isinstance(data, dict) else {}
    read = (u.get("prompt_tokens_details") or {}).get("cached_tokens")
    write = u.get("cache_creation_input_tokens")   # beside prompt_tokens_details, not in it: seen live 2026-12-24
    missing = [k for k, v in (("prompt_tokens_details.cached_tokens", read), ("cache_creation_input_tokens", write))
               if not isinstance(v, int)]
    if missing:   # review F1: the reason names exactly the absent field(s)
        return {"read": read if isinstance(read, int) else None, "write": write if isinstance(write, int) else None,
                "reason": "usage lacked " + " and ".join(missing)}
    return {"read": read, "write": write}


def call_gateway(job: dict, api_key: str, timeout: int) -> dict:
    """Single gateway call. Returns a result dict; never raises."""
    payload = {
        "model": gateway_model(job["model"]),
        "messages": job["messages"],
    }
    for k in ("temperature", "max_tokens", "top_p", "frequency_penalty", "presence_penalty"):
        if k in job:
            payload[k] = job[k]
    # ME-004.1: Anthropic jobs ask for automatic caching unless the job opts out with "cache": false
    if job["model"].startswith("anthropic/") and job.get("cache", True) is not False:
        payload["providerOptions"] = {"gateway": {"caching": "auto"}}

    req = urllib.request.Request(
        GATEWAY_URL,
        data=json.dumps(payload).encode("utf-8"),
        method="POST",
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
            "HTTP-Referer": "https://github.com/MoxyWolfLLC/moxywolf-plugins",
            "X-Title": "MoxyWolf Council",
        },
    )

    started = time.time()
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            body = resp.read().decode("utf-8")
            data = json.loads(body)
        return {
            "id": job["id"],
            "ok": True,
            "model": job["model"],
            "elapsed_sec": round(time.time() - started, 2),
            "cache": {**cache_usage(data), "requested": "providerOptions" in payload},   # ME-004.2
            "response": data,
        }
    except urllib.error.HTTPError as e:
        try:
            err_body = e.read().decode("utf-8")
        except Exception:
            err_body = str(e)
        return {
            "id": job["id"],
            "ok": False,
            "model": job["model"],
            "elapsed_sec": round(time.time() - started, 2),
            "error": f"HTTP {e.code}: {err_body[:500]}",
        }
    except Exception as e:
        return {
            "id": job["id"],
            "ok": False,
            "model": job["model"],
            "elapsed_sec": round(time.time() - started, 2),
            "error": f"{type(e).__name__}: {e}",
        }


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--jobs", required=True, help="Path to jobs.json")
    p.add_argument("--out", required=True, help="Output directory")
    p.add_argument("--timeout", type=int, default=180, help="Per-call timeout in seconds (default: 180)")
    p.add_argument("--max-workers", type=int, default=6, help="Max parallel calls (default: 6)")
    args = p.parse_args()

    try:
        api_key, source = load_key(return_source=True)
    except KeyNotFoundError as e:
        print(f"ERROR: {e}", file=sys.stderr)
        return 2
    print(f"[gateway_dispatch] key source: {source}", file=sys.stderr)

    jobs_path = Path(args.jobs)
    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)

    jobs = json.loads(jobs_path.read_text())
    if not isinstance(jobs, list) or not jobs:
        print(f"ERROR: {jobs_path} must contain a non-empty JSON array.", file=sys.stderr)
        return 2

    started = time.time()
    results: list[dict] = []
    with cf.ThreadPoolExecutor(max_workers=args.max_workers) as ex:
        futs = {ex.submit(call_gateway, j, api_key, args.timeout): j for j in jobs}
        for fut in cf.as_completed(futs):
            r = fut.result()
            results.append(r)
            (out_dir / f"{r['id']}.json").write_text(json.dumps(r, indent=2))

    summary = {
        "total": len(jobs),
        "ok": sum(1 for r in results if r["ok"]),
        "failed": sum(1 for r in results if not r["ok"]),
        "wall_sec": round(time.time() - started, 2),
        "per_job": [
            {"id": r["id"], "model": r["model"], "ok": r["ok"], "elapsed_sec": r["elapsed_sec"], "cache": r.get("cache")}
            for r in results
        ],
    }
    (out_dir / "_summary.json").write_text(json.dumps(summary, indent=2))
    print(json.dumps(summary, indent=2))
    return 0 if summary["failed"] == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
