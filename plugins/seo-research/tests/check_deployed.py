#!/usr/bin/env python3
"""SEO-002 criteria 3 and 6 against the deployed server, the way claude.ai calls a connector.

Reads SEO_RESEARCH_URL (https://<host>/mcp/<token>) from the environment and never prints it or the token.
Checks the deployment was built from this checkout's HEAD (serverInfo.commit), and, with SEO_RESEARCH_ARCHIVE set to
the pre-SEO-002 Drive folder, that every migrated row equals its archive file.
Writes nothing: initialize, tools/list, tools/call, resources/read, then a wrong token and a bare path.
Exits non-zero on the first check that fails.
"""
import json
import os
import subprocess
import sys
import urllib.error
import urllib.request

URL = os.environ["SEO_RESEARCH_URL"]
BASE = URL.rsplit("/mcp/", 1)[0]


def post(url, msg):
    req = urllib.request.Request(url, json.dumps(msg).encode(), {"Content-Type": "application/json", "Accept": "application/json, text/event-stream"})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            body = r.read().decode()
            return r.status, json.loads(body) if body else None
    except urllib.error.HTTPError as e:
        return e.code, None


def check(name, ok, detail=""):
    print(f"{'PASS' if ok else 'FAIL'} {name}{': ' + detail if detail else ''}")
    if not ok:
        sys.exit(1)


s, r = post(URL, {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": {"name": "check_deployed", "version": "1"}}})
check("initialize 200", s == 200 and r["result"]["serverInfo"]["version"] == "0.2.0", f"{s} {r and r['result']['serverInfo']}")
head = subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True, text=True, check=True).stdout.strip()
check("built from this checkout's HEAD", r["result"]["serverInfo"].get("commit") == head, f"deployed {r['result']['serverInfo'].get('commit')}, HEAD {head}")
s, r = post(URL, {"jsonrpc": "2.0", "method": "notifications/initialized"})
check("notification 202", s == 202, str(s))
s, r = post(URL, {"jsonrpc": "2.0", "id": 2, "method": "tools/list"})
check("seven tools", s == 200 and len(r["result"]["tools"]) == 7, str(sorted(t["name"] for t in r["result"]["tools"])))
s, r = post(URL, {"jsonrpc": "2.0", "id": 3, "method": "tools/call", "params": {"name": "open_dashboard", "arguments": {}}})
text = r["result"]["content"][0]["text"] if s == 200 else ""
check("open_dashboard 200, not an error", s == 200 and not r["result"].get("isError"), text.splitlines()[0] if text else str(s))
check("criterion 3: migrated spend", "$0.57 of $25 spent" in text)
check("criterion 3: migrated topic", "drone fly zone: 4400 searches a month" in text)
s, r = post(URL, {"jsonrpc": "2.0", "id": 4, "method": "resources/read", "params": {"uri": "ui://seo-research/dashboard"}})
c = r["result"]["contents"][0] if s == 200 else {}
check("dashboard HTML", s == 200 and c.get("mimeType") == "text/html;profile=mcp-app" and "<script>" in c.get("text", ""), f"{c.get('mimeType')} {len(c.get('text', ''))} characters")
s, _ = post(f"{BASE}/mcp/wrong-token-0000000000000000000000000000000", {"jsonrpc": "2.0", "id": 5, "method": "ping"})
check("wrong token 404", s == 404, str(s))
s, _ = post(f"{BASE}/api/mcp", {"jsonrpc": "2.0", "id": 6, "method": "ping"})
check("no token 404", s == 404, str(s))
ARCHIVE = os.environ.get("SEO_RESEARCH_ARCHIVE")
if ARCHIVE:
    def tool(tool_name, **args):
        s, r = post(URL, {"jsonrpc": "2.0", "id": 9, "method": "tools/call", "params": {"name": tool_name, "arguments": args}})
        assert s == 200 and not r["result"].get("isError"), (tool_name, s)
        return r["result"]["structuredContent"]
    checked = 0
    topics = json.load(open(os.path.join(ARCHIVE, "topics.json")))["topics"]
    live = {t["slug"]: t for t in tool("get_snapshots", kind="topics")["topics"]}
    for t in topics:
        check(f"topics.json row {t['slug']}", all(live.get(t["slug"], {}).get(k) == v for k, v in t.items()), str(t)); checked += 1
    for root, _, files in os.walk(os.path.join(ARCHIVE, "topics")):
        for f in files:
            rel = os.path.relpath(os.path.join(root, f), ARCHIVE).split(os.sep)
            if rel[-2] == "audience":
                snaps = tool("get_snapshots", kind="audience", name=rel[1], limit=20)["snapshots"]
            else:
                snaps = tool("get_snapshots", kind="topic", name=rel[1], limit=20)["snapshots"]
            want = json.load(open(os.path.join(root, f)))
            check(f"snapshot {'/'.join(rel)}", any(x["file"] == f and x["data"] == want for x in snaps)); checked += 1
    for f in os.listdir(os.path.join(ARCHIVE, "spend")):
        month = f[:7]
        lines = [json.loads(x) for x in open(os.path.join(ARCHIVE, "spend", f)) if x.strip()]
        want = round(sum(x["actual_usd"] if isinstance(x.get("actual_usd"), (int, float)) else x["estimated_usd"] for x in lines), 4)
        sp = tool("get_spend", month=month)
        check(f"spend {month}", sp["runs"] >= len(lines) and sp["total_usd"] >= want, f"archive {len(lines)} run(s) ${want}, live {sp['runs']} run(s) ${sp['total_usd']}"); checked += 1
    print(f"examined {checked} archive rows against the deployed store")
print("all deployed checks passed")
