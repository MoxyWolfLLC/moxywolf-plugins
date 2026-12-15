#!/usr/bin/env python3
"""SEO-002 criteria 3 and 6 against the deployed server, the way claude.ai calls a connector.

Reads SEO_RESEARCH_URL (https://<host>/mcp/<token>) from the environment and never prints it or the token.
Writes nothing: initialize, tools/call open_dashboard, resources/read, then a wrong token and a bare path.
Exits non-zero on the first check that fails.
"""
import json
import os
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
print("all deployed checks passed")
