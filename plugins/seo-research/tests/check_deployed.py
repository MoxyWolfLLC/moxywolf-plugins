#!/usr/bin/env python3
"""SEO-002 criteria 3 and 6 against the deployed server, the way claude.ai calls a connector.

Reads SEO_RESEARCH_URL (https://<host>/mcp/<token>) from the environment and never prints it or the token.
Checks the deployment was built from this checkout's HEAD (serverInfo.commit), and, with SEO_RESEARCH_ARCHIVE set to
the pre-SEO-002 Drive folder and SEO_RESEARCH_TOKEN, SUPABASE_URL and SUPABASE_PUBLISHABLE_KEY as the deployment
has them, that every archive file and spend line equals its row in the store, body for body.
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
    # Criterion 3: every archive file and spend line equals its row, body for body. The store is read with the
    # token the deployed server uses (store-supabase.mjs through node), and the archive through the folder store
    # the migration used, so both sides key spend lines the same way.
    here = os.path.dirname(os.path.abspath(__file__))
    js = """
import { folderStore } from "../server/index.mjs";
import { supabaseStore } from "../server/store-supabase.mjs";
const a = await folderStore(process.env.SEO_RESEARCH_ARCHIVE).all();
const live = await supabaseStore(process.env.SEO_RESEARCH_TOKEN).all();
// jsonb keeps its own key order, so compare with keys sorted at every level.
const canon = (x) => Array.isArray(x) ? x.map(canon) : x && typeof x === "object" ? Object.fromEntries(Object.keys(x).sort().map((k) => [k, canon(x[k])])) : x;
const eq = (x, y) => JSON.stringify(canon(x)) === JSON.stringify(canon(y));
console.log(JSON.stringify([...a].map(([k, v]) => [k, live.has(k) && eq(live.get(k), v)])));
"""
    p = subprocess.run(["node", "--input-type=module", "-e", js], cwd=here, capture_output=True, text=True, timeout=60)
    check("archive read back", p.returncode == 0, p.stderr.strip()[-300:])
    rows = json.loads(p.stdout)
    for k, same in rows:
        check(f"archive row {k} equals the store", same)
    check("archive has rows", len(rows) > 0, str(len(rows)))
    print(f"examined {len(rows)} archive rows against the deployed store")
print("all deployed checks passed")
