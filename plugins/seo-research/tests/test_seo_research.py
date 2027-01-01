import base64
#!/usr/bin/env python3
"""SEO-001 to SEO-004: the seo-research plugin's files, its server (stdio over a folder, and hosted), the runs the hosted
server makes itself, and its dashboard.

Runs with the standard library and Node. Every check names what it examined; none skips silently.
"""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

PLUGIN = Path(__file__).resolve().parents[1]
REPO = PLUGIN.parents[1]
SKILLS = ["topic-research", "rank-watch", "link-watch", "competitor-gap", "site-crawl", "ai-answer-watch", "audience-map"]
SERVER = PLUGIN / "server" / "index.mjs"
DASHBOARD = PLUGIN / "server" / "dashboard.html"
RESEARCH = PLUGIN / "server" / "research.mjs"
TOOLS = ["open_dashboard", "get_snapshots", "get_spend", "log_spend", "save_topic", "save_site", "save_snapshot", "run_topic_research", "run_site_check", "get_job", "suggest_for_site"]
SLUG_RE = re.compile(r"\b(?:DATAFORSEO|SEMRUSH|GETANYAPI|TIK_HUB|LISTENNOTES|JUST_ONE_API|GOOGLE_SEARCH_CONSOLE)_[A-Z0-9_]+\b")
STAND_IN = ("A stand-in for SparkToro built from Reddit, YouTube, podcasts, LinkedIn and Apollo, "
            "not a measured audience overlap. No search engine reveals who typed a query.")
NODE = shutil.which("node")


def skill_text(name):
    return (PLUGIN / "skills" / name / "SKILL.md").read_text()


def prices_tables():
    text = (PLUGIN / "references" / "prices.md").read_text()
    instant = text.split("## Instant-account tools", 1)[1].split("## Tools that need my own sign-in", 1)[0]
    signin = text.split("## Tools that need my own sign-in", 1)[1].split("## Tools outside Composio", 1)[0]
    return set(SLUG_RE.findall(instant)), set(SLUG_RE.findall(signin))


class Server:
    """Run index.mjs over stdio and talk newline-delimited JSON-RPC to it."""

    def __init__(self, data_dir):
        env = {"PATH": os.environ.get("PATH", ""), "HOME": tempfile.mkdtemp(), "SEO_RESEARCH_DATA": str(data_dir)}
        self.p = subprocess.Popen([NODE, str(SERVER)], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, env=env)
        self.n = 0

    def call(self, method, params=None):
        self.n += 1
        self.p.stdin.write(json.dumps({"jsonrpc": "2.0", "id": self.n, "method": method, "params": params or {}}) + "\n")
        self.p.stdin.flush()
        return json.loads(self.p.stdout.readline())

    def tool(self, tool_name, **args):
        return self.call("tools/call", {"name": tool_name, "arguments": args})["result"]

    def close(self):
        self.p.stdin.close()
        self.p.wait(timeout=10)
        self.p.stdout.close()
        self.p.stderr.close()


@unittest.skipIf(NODE is None, "node is not installed")
class ServerTests(unittest.TestCase):
    def setUp(self):
        self.data = Path(tempfile.mkdtemp())
        self.s = Server(self.data)
        self.s.call("initialize", {"protocolVersion": "2025-06-18"})

    def tearDown(self):
        self.s.close()
        shutil.rmtree(self.data, ignore_errors=True)

    def test_initialize_and_eleven_tools(self):
        tools = self.s.call("tools/list")["result"]["tools"]
        self.assertEqual(sorted(t["name"] for t in tools), sorted(TOOLS))
        print(f"examined {len(tools)} tools")

    def test_dashboard_tool_returns_app_and_text(self):
        tools = {t["name"]: t for t in self.s.call("tools/list")["result"]["tools"]}
        self.assertEqual(tools["open_dashboard"]["_meta"]["ui"]["resourceUri"], "ui://seo-research/dashboard")
        res = self.s.tool("open_dashboard")
        self.assertIn("$25", res["content"][0]["text"])
        self.assertIn("topics", res["structuredContent"])
        read = self.s.call("resources/read", {"uri": "ui://seo-research/dashboard"})["result"]["contents"][0]
        self.assertEqual(read["mimeType"], "text/html;profile=mcp-app")
        self.assertEqual(read["text"], DASHBOARD.read_text())

    def test_runs_need_the_hosted_server(self):
        # SEO-004: the local stdio copy has no Composio key, so a run is refused and nothing is written.
        for name, args in [("run_topic_research", {"topic": "ODRL"}), ("run_site_check", {"domain": "stigviewer.com", "check": "rank"})]:
            r = self.s.tool(name, **args)
            self.assertTrue(r.get("isError"), name)
            self.assertIn("hosted SEO Research server", r["content"][0]["text"])
        self.assertEqual(list(self.data.rglob("*.json*")), [])

    def test_bad_messages_do_not_stop_the_server(self):
        for raw in ["null", '{"jsonrpc":"2.0","id":90,"method":"initialize","params":null}',
                    '{"jsonrpc":"2.0","id":91,"method":"resources/read","params":null}']:
            self.s.p.stdin.write(raw + "\n")
        self.s.p.stdin.flush()
        init = json.loads(self.s.p.stdout.readline())
        self.assertEqual(init["result"]["protocolVersion"], "2025-06-18")
        self.assertIn("error", json.loads(self.s.p.stdout.readline()))
        self.assertIn("result", self.s.call("ping"))
        odd = self.s.call("initialize", {"protocolVersion": "1999-01-01"})["result"]["protocolVersion"]
        self.assertEqual(odd, "2025-06-18")

    def test_standalone_audience_never_replaces_the_topic_run(self):
        t = self.data / "topics" / "odrl"
        (t / "audience").mkdir(parents=True)
        (t / "2026-12-01.json").write_text(json.dumps({"topic": "ODRL", "run_at": "2026-12-01T00:00:00Z",
            "metrics": {"monthly_searches": {"value": 2100}}, "audience": {"panels": [{"label": "old"}]}}))
        (t / "audience" / "2026-12-10.json").write_text(json.dumps({"topic": "ODRL", "run_at": "2026-12-10T00:00:00Z",
            "audience": {"panels": [{"label": "new"}]}}))
        (self.data / "topics.json").write_text(json.dumps({"version": 1, "topics": [{"name": "ODRL", "slug": "../.."}, {"name": "x", "slug": 5}]}))
        st = self.s.tool("open_dashboard", topic="ODRL")["structuredContent"]
        row = [r for r in st["topics"] if r["slug"] == "odrl"][0]
        self.assertEqual(row["monthly_searches"], 2100)
        self.assertEqual(st["selected"]["snapshot"]["audience"]["panels"][0]["label"], "new")
        self.assertEqual(st["selected"]["snapshot"]["audience_read_at"], "2026-12-10")
        self.assertTrue(all(".." not in r["slug"] for r in st["topics"]))

    def test_removed_topic_stays_removed(self):
        (self.data / "topics" / "odrl").mkdir(parents=True)
        (self.data / "topics" / "odrl" / "2026-12-01.json").write_text(json.dumps({"topic": "ODRL", "run_at": "2026-12-01T00:00:00Z"}))
        self.s.tool("save_topic", action="add", name="ODRL")
        res = self.s.tool("save_topic", action="remove", name="ODRL")
        self.assertNotIn("odrl", [t["slug"] for t in res["structuredContent"]["topics"]])
        self.assertTrue((self.data / "topics" / "odrl" / "2026-12-01.json").exists())
        res = self.s.tool("save_topic", action="add", name="ODRL")
        self.assertIn("odrl", [t["slug"] for t in res["structuredContent"]["topics"]])
        self.assertNotIn("hidden", json.loads((self.data / "topics.json").read_text()))

    def test_audience_history_is_readable(self):
        a = self.data / "topics" / "odrl" / "audience"
        a.mkdir(parents=True)
        for d in ["2026-12-01", "2026-12-10"]:
            (a / f"{d}.json").write_text(json.dumps({"topic": "ODRL", "run_at": f"{d}T00:00:00Z", "audience": {"panels": []}}))
        snaps = self.s.tool("get_snapshots", kind="audience", name="ODRL", limit=2)["structuredContent"]["snapshots"]
        self.assertEqual([x["file"] for x in snaps], ["2026-12-10.json", "2026-12-01.json"])
        self.assertIn("kind: \"audience\"", skill_text("audience-map"))

    def test_without_a_folder_nothing_is_written(self):
        env = {"PATH": os.environ.get("PATH", ""), "HOME": str(self.data)}
        p = subprocess.run([NODE, str(SERVER)], input=json.dumps({"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": "save_topic", "arguments": {"action": "add", "name": "x"}}}) + "\n",
                           capture_output=True, text=True, env=env, timeout=20)
        self.assertTrue(json.loads(p.stdout)["result"]["isError"])
        self.assertEqual(list(self.data.iterdir()), [])

    def test_audience_only_topic_is_shown(self):
        a = self.data / "topics" / "odrl" / "audience"
        a.mkdir(parents=True)
        (a / "2026-12-10.json").write_text(json.dumps({"topic": "ODRL", "run_at": "2026-12-10T00:00:00Z", "audience": {"panels": [{"label": "only"}]}}))
        snap = self.s.tool("open_dashboard", topic="ODRL")["structuredContent"]["selected"]["snapshot"]
        self.assertTrue(snap["audience_only"])
        self.assertEqual(snap["audience"]["panels"][0]["label"], "only")

    def test_spend_log_totals_against_cap(self):
        self.s.tool("log_spend", skill="topic-research", target="ODRL", estimated_usd=0.57)
        self.s.tool("log_spend", skill="link-watch", target="stigviewer.com", estimated_usd=0.30, actual_usd=0.21)
        s = self.s.tool("get_spend")["structuredContent"]
        self.assertAlmostEqual(s["total_usd"], 0.78, places=4)  # actual where given, else the estimate
        self.assertEqual(s["cap_usd"], 25)
        self.assertAlmostEqual(s["left_usd"], 24.22, places=4)
        self.assertEqual(s["runs"], 2)

    def test_save_topic_and_site_touch_only_their_files(self):
        self.s.tool("save_topic", action="add", name="policy as code", group="Policy as code")
        self.assertEqual(sorted(p.name for p in self.data.iterdir()), ["topics.json"])
        self.s.tool("save_site", action="add", domain="https://www.StigViewer.com/x")
        self.s.tool("save_site", action="add_keyword", domain="stigviewer.com", value="stig viewer")
        self.s.tool("save_site", action="add_competitor", domain="stigviewer.com", value="tenable.com")
        self.assertEqual(sorted(p.name for p in self.data.iterdir()), ["sites.json", "topics.json"])
        sites = json.loads((self.data / "sites.json").read_text())["sites"]
        self.assertEqual(sites[0]["domain"], "stigviewer.com")
        self.assertEqual(sites[0]["keywords"], ["stig viewer"])
        self.assertEqual(sites[0]["competitors"], ["tenable.com"])
        topics = json.loads((self.data / "topics.json").read_text())["topics"]
        self.assertEqual(topics[0]["slug"], "policy-as-code")

    def test_bad_arguments_are_tool_errors(self):
        for tool_name, args in [("save_site", {"action": "add", "domain": "../../etc"}), ("log_spend", {"skill": "x", "target": "y", "estimated_usd": -1}),
                                ("get_snapshots", {"kind": "site", "name": "a.com", "check": "nope"}), ("nope", {})]:
            r = self.s.tool(tool_name, **args)
            self.assertTrue(r.get("isError"), (tool_name, r))
        self.assertIsNone(self.s.p.poll(), "the server stayed up")

    def test_save_snapshot_writes_once_and_checks_the_path(self):
        data = {"schema": "seo-research/topic/1", "topic": "ODRL", "run_at": "2026-12-15T00:00:00Z", "metrics": {"monthly_searches": {"value": 900}}}
        r = self.s.tool("save_snapshot", path="topics/odrl/2026-12-15.json", data=data)
        self.assertFalse(r.get("isError"), r)
        self.assertEqual(json.loads((self.data / "topics" / "odrl" / "2026-12-15.json").read_text())["topic"], "ODRL")
        again = self.s.tool("save_snapshot", path="topics/odrl/2026-12-15.json", data={"topic": "changed"})
        self.assertTrue(again.get("isError"))
        self.assertEqual(json.loads((self.data / "topics" / "odrl" / "2026-12-15.json").read_text())["topic"], "ODRL")
        self.assertFalse(self.s.tool("save_snapshot", path="sites/stigviewer.com/rank/2026-12-15.json", data={"avg_position": 4}).get("isError"))
        self.assertFalse(self.s.tool("save_snapshot", path="topics/odrl/audience/2026-12-15-2.json", data={"audience": {}}).get("isError"))
        bad = ["../x/2026-12-15.json", "topics/ODRL/2026-12-15.json", "topics/odrl/notes.json", "sites/stigviewer.com/seo/2026-12-15.json",
               "sites/../rank/2026-12-15.json", "topics.json", "spend/2026-12/1"]
        for p in bad:
            self.assertTrue(self.s.tool("save_snapshot", path=p, data={"x": 1}).get("isError"), p)
        self.assertTrue(self.s.tool("save_snapshot", path="topics/odrl/2026-12-16.json", data=[1]).get("isError"))
        st = self.s.tool("open_dashboard", topic="ODRL")["structuredContent"]
        self.assertEqual(st["selected"]["snapshot"]["metrics"]["monthly_searches"]["value"], 900)
        print(f"examined {len(bad) + 5} save_snapshot calls")

    def test_snapshots_newest_first_and_summary(self):
        folder = self.data / "topics" / "odrl"
        folder.mkdir(parents=True)
        for name, searches in [("2026-11-14.json", 1800), ("2026-12-14.json", 2000), ("2026-12-14-2.json", 2100)]:
            (folder / name).write_text(json.dumps({"schema": "seo-research/topic/1", "topic": "ODRL", "slug": "odrl", "run_at": "2026-12-14T00:00:00Z",
                                                   "metrics": {"monthly_searches": {"value": searches, "source": "x", "read_at": "2026-12-14"}},
                                                   "awareness": {"score": 2.97, "stage": "Solution aware", "share": 0.72}}))
        snaps = self.s.tool("get_snapshots", kind="topic", name="ODRL", limit=3)["structuredContent"]["snapshots"]
        self.assertEqual([x["file"] for x in snaps], ["2026-12-14-2.json", "2026-12-14.json", "2026-11-14.json"])
        topics = self.s.tool("get_snapshots", kind="topics")["structuredContent"]["topics"]
        self.assertEqual(topics[0]["monthly_searches"], 2100)
        self.assertEqual(topics[0]["awareness"]["stage"], "Solution aware")


HOSTED_JS = r"""
import { handle } from "../server/index.mjs";
// The hosted entry point is the shared host's (STO-002): seo-research's own api/ folder went after the switch.
import handler, { tokenOk, mcpResponse } from "../../../mcp-host/api/mcp.mjs";
import { supabaseStore } from "../server/store-supabase.mjs";
const out = {};
// The hosted path over a memory store: the host's mcpResponse(), which the connector reaches.
const mem = new Map();
const same = (a, b) => JSON.stringify(a ?? null) === JSON.stringify(b ?? null);
const store = { all: async () => new Map(mem), insert: async (p, b) => (mem.has(p) ? false : (mem.set(p, b), true)),
  cas: async (p, e, b) => (same(mem.get(p), e) ? (mem.set(p, b), true) : false) };
const init = await mcpResponse({ jsonrpc: "2.0", id: 1, method: "initialize", params: { protocolVersion: "2025-06-18" } }, store);
out.init = [init.status, init.json.result.serverInfo.name, init.json.result.serverInfo.version, init.json.result.serverInfo.commit];
// seo-research's own answer, which the old entry point passed on: its handle() still gives its own version.
out.own = (await handle({ jsonrpc: "2.0", id: 1, method: "initialize", params: { protocolVersion: "2025-06-18" } }, store)).result.serverInfo;
out.note = (await mcpResponse({ jsonrpc: "2.0", method: "notifications/initialized" }, store)).status;
await mcpResponse({ jsonrpc: "2.0", id: 2, method: "tools/call", params: { name: "log_spend", arguments: { skill: "topic-research", target: "ODRL", estimated_usd: 0.57 } } }, store);
const batch = await mcpResponse([{ jsonrpc: "2.0", id: 3, method: "tools/call", params: { name: "open_dashboard", arguments: {} } }, { jsonrpc: "2.0", id: 4, method: "resources/read", params: { uri: "ui://seo-research/dashboard" } }], store);
out.batch = [batch.status, batch.json.length, batch.json[0].result.content[0].text.split("\n")[0], batch.json[1].result.contents[0].mimeType];
// Two people saving topics at once: both reads happen before either write, and neither edit is lost (F1).
let gate; const held = new Promise((r) => (gate = r)); let reads = 0;
const racing = { ...store, all: async () => { const m = new Map(mem); if (++reads <= 2) { if (reads === 2) gate(); await held; } return m; } };
await Promise.all(["ODRL", "policy as code"].map((name, i) => mcpResponse({ jsonrpc: "2.0", id: 10 + i, method: "tools/call", params: { name: "save_topic", arguments: { action: "add", name } } }, racing)));
out.race = mem.get("topics.json").topics.map((t) => t.slug).sort();
// The token: wrong, missing or unset is 404 before any store is built (no Supabase env is set here, so building one would throw).
const res = () => { const r = { code: 0, status(c) { r.code = c; return r; }, setHeader() { return r; }, end() { return r; }, json(b) { r.body = b; return r; } }; return r; };
process.env.SEO_RESEARCH_TOKEN = "right-token-0123456789";
out.tokens = [];
for (const q of [{ token: "wrong-token-0123456789" }, { token: "right" }, {}]) { const r = res(); await handler({ method: "POST", query: q, body: { jsonrpc: "2.0", id: 1, method: "ping" } }, r); out.tokens.push(r.code); }
const g = res(); await handler({ method: "GET", query: { token: "right-token-0123456789" } }, g); out.get = g.code;
delete process.env.SEO_RESEARCH_TOKEN;
const u = res(); await handler({ method: "POST", query: { token: "" }, body: {} }, u); out.unset = u.code;
out.tokenOk = [tokenOk("a", "a"), tokenOk("a", "b"), tokenOk(undefined, "a"), tokenOk("", "")];
// The Supabase store against a fake PostgREST: the two functions, paging, the token in every call, upsert vs insert.
const calls = []; const rows = Array.from({ length: 1500 }, (_, i) => ({ path: `p${i}`, body: { i } }));
const fake = async (url, opt = {}) => { const b = JSON.parse(opt.body); calls.push([url.split("/rpc/")[1], b.p_token, opt.headers.Range || `${b.p_mode} ${JSON.stringify(b.p_expect)}`]);
  if (url.endsWith("seo_research_read")) { const [a, z] = opt.headers.Range.split("-").map(Number); return { ok: true, status: 206, json: async () => rows.slice(a, z + 1) }; }
  return { ok: true, status: 200, json: async () => b.p_path !== "taken" }; };
const sb = supabaseStore("tok", "https://x.supabase.co", "k", fake);
out.all = (await sb.all()).size;
out.insert = [await sb.insert("taken", {}), await sb.insert("free", {})];
out.cas = [await sb.cas("topics.json", { v: 1 }, { v: 2 }), await sb.cas("taken", null, {})];
out.calls = calls.map((c) => c.join(" "));
// SEO-004: the server runs research itself. A fake runner stands in for Composio.
mem.clear();
mem.set("topics.json", { version: 1, topics: [], hidden: ["drone-fly-zone"] });
mem.set("sites.json", { version: 1, sites: [{ domain: "stigviewer.com", keywords: ["stig viewer"] }] });
const ran = [];
const { composioRunner } = await import("../../../mcp-host/api/mcp.mjs");
const viaRun = await composioRunner(() => ({ via: "composio connect (consumer key)", spent: () => 0.1, calls: () => [], run: async () => ({ tasks: [] }) })).site("x.com", "links", {});
out.via = [viaRun.via, viaRun.snapshot.billed_via];
const runner = {
  topic: async (t) => { ran.push(["topic", t]); return { snapshot: { schema: "seo-research/topic/1", topic: t, run_at: "2026-12-15T00:00:00Z", run_by: "dashboard",
    metrics: { monthly_searches: { value: 700 + ran.length, source: "x", read_at: "2026-12-15" } } }, usd: 0.23, calls: [{ slug: "X", count: 1, usd: 0.23 }] }; },
  site: async (d, check) => { ran.push(["site", d, check]); if (check === "crawl") { const e = new Error("crawl timed out"); e.usd = 0.01; e.calls = []; throw e; }
    return { snapshot: { schema: "seo-research/site/1", domain: d, check, run_at: "2026-12-15T00:00:00Z" }, usd: 0.02, calls: [] }; },
};
const call = async (name, args, st = store) => (await mcpResponse({ jsonrpc: "2.0", id: 60, method: "tools/call", params: { name, arguments: args } }, st, runner)).json.result;
const r1 = await call("run_topic_research", { topic: "drone fly zone" });
const r2 = await call("run_topic_research", { topic: "drone fly zone" });
const keys = [...mem.keys()];
out.run = {
  text: r1.content[0].text.split(".")[0], err: !!r1.isError, selected: r2.structuredContent.selected.snapshot.metrics.monthly_searches.value,
  snaps: keys.filter((k) => k.startsWith("topics/drone-fly-zone/")).map((k) => k.replace(/\d{4}-\d{2}-\d{2}/, "D")).sort(),
  changes: r2.structuredContent.selected.snapshot.changes_since.lines, first: mem.get(keys.find((k) => /drone-fly-zone\/\d{4}-\d{2}-\d{2}\.json$/.test(k))).changes_since.lines,
  topics: mem.get("topics.json"), spend: keys.filter((k) => k.startsWith("spend/")).map((k) => mem.get(k)).map((l) => [l.skill, l.target, l.actual_usd, l.by, !!l.failed]),
};
const s1 = await call("run_site_check", { domain: "stigviewer.com", check: "rank" });
const s2 = await call("run_site_check", { domain: "example.org", check: "rank" });
const s3 = await call("run_site_check", { domain: "stigviewer.com", check: "crawl" });
out.site = { tab: s1.structuredContent.tab, site: s1.structuredContent.site, saved: [...mem.keys()].filter((k) => k.startsWith("sites/")).map((k) => k.replace(/\d{4}-\d{2}-\d{2}/, "D")),
  unsaved: [!!s2.isError, s2.content[0].text], crawl: [!!s3.isError, s3.content[0].text],
  failedLogged: [...mem.keys()].filter((k) => k.startsWith("spend/")).map((k) => mem.get(k)).filter((l) => l.failed).map((l) => [l.skill, l.actual_usd]) };
// Round-1 F3: another run took the next path between the read and the insert: skip it, don't drop the snapshot.
const today = new Date().toISOString().slice(0, 10);
let stolen = false;
const racer = { ...store, insert: async (pth, b) => { if (!stolen && pth === `topics/race/${today}.json`) { stolen = true; mem.set(pth, { other: true }); return false; } return store.insert(pth, b); } };
const rr = await call("run_topic_research", { topic: "race" }, racer);
out.race2 = [!!rr.isError, [...mem.keys()].filter((k) => k.startsWith("topics/race/")).sort(), mem.get(`topics/race/${today}.json`)];
// Round-1 F4: the store fails after the runner was charged: the charge is logged first.
const broken = { ...store, insert: async (pth, b) => { if (pth.startsWith("topics/broken/")) throw new Error("store down"); return store.insert(pth, b); } };
const rb = await call("run_topic_research", { topic: "broken" }, broken);
out.broken = [!!rb.isError, [...mem.keys()].filter((k) => k.startsWith("spend/")).map((k) => mem.get(k)).filter((l) => l.target === "broken").map((l) => l.actual_usd)];
// SEO-005: with a deferral the run answers at once with a job, finishes afterwards, and get_job reads it.
const deferred = [];
let open; const jgate = new Promise((r) => (open = r));
const gated = { topic: async (tp) => { await jgate; return runner.topic(tp); }, site: (...a) => runner.site(...a) };
const callJ = async (name, args, rn = gated) => (await mcpResponse({ jsonrpc: "2.0", id: 70, method: "tools/call", params: { name, arguments: args } }, store, rn, (pr) => deferred.push(pr))).json.result;
const j1 = await callJ("run_topic_research", { topic: "jobs topic" });
const jid = j1.structuredContent.job.id;
const g1 = await callJ("get_job", { job: jid });
const savedEarly = [...mem.keys()].some((k) => k.startsWith("topics/jobs-topic/"));
open(); await Promise.all(deferred);
const g2 = await callJ("get_job", { job: jid });
const j2 = await callJ("run_site_check", { domain: "stigviewer.com", check: "crawl" }); await Promise.all(deferred);
const g3 = await callJ("get_job", { job: j2.structuredContent.job.id });
mem.set("jobs/old", { id: "old", kind: "topic", target: "x", status: "running", started_at: new Date(Date.now() - 400000).toISOString() });
const g4 = await callJ("get_job", { job: "old" });
const g5 = await callJ("get_job", { job: "nope" });
out.jobs = { first: [j1.structuredContent.job.status, !!jid, j1.content[0].text.split(".")[0], deferred.length > 0], running: [g1.structuredContent.job.status, savedEarly],
  done: [g2.structuredContent.job.status, g2.content[0].text.split(".")[0], g2.structuredContent.selected.snapshot.topic, mem.get(`jobs/${jid}`).status],
  failed: [g3.structuredContent.job.status, g3.structuredContent.job.message, g3.structuredContent.tab, g3.structuredContent.site],
  stale: [g4.structuredContent.job.status, g4.structuredContent.job.message, mem.get("jobs/old").status], unknown: [!!g5.isError, g5.content[0].text] };
// SEO-006: past runs of a topic, newest first by run number, and one opened by file.
const H = (d, n, s) => ({ schema: "seo-research/topic/1", topic: "hist", run_at: d + "T14:5" + n + ":00Z", actual_usd: 0.13,
  metrics: { monthly_searches: { value: s, source: "x", read_at: d }, difficulty: { value: 26 } }, awareness: { stage: n === "0" ? "Solution aware" : null }, changes_since: { previous: null, lines: ["line " + n] } });
mem.set("topics/hist/2026-12-14.json", H("2026-12-14", "1", 700)); mem.set("topics/hist/2026-12-15.json", H("2026-12-15", "2", 710));
mem.set("topics/hist/2026-12-15-2.json", H("2026-12-15", "3", 720)); mem.set("topics/hist/2026-12-15-10.json", H("2026-12-15", "0", 730));
const hNew = (await callJ("open_dashboard", { topic: "hist" })).structuredContent;
const hOld = (await callJ("open_dashboard", { topic: "hist", run: "2026-12-14.json" })).structuredContent;
const hBad = await callJ("open_dashboard", { topic: "hist", run: "2026-12-01.json" });
const hNoTopic = await callJ("open_dashboard", { topic: "nope", run: "2026-12-14.json" });
const hNoName = await callJ("open_dashboard", { run: "2026-12-14.json" });
out.hist = { file: hNew.selected.file, latest: hNew.selected.latest, order: hNew.selected.history.map((h) => h.file), first: hNew.selected.history[0],
  old: [hOld.selected.file, hOld.selected.latest, hOld.selected.snapshot.metrics.monthly_searches.value], bad: [!!hBad.isError, hBad.content[0].text],
  lastRunAt: hNew.topics.find((x) => x.slug === "hist").last_run_at, noTopic: [!!hNoTopic.isError, hNoTopic.content[0].text, !!hNoName.isError] };
// SEO-008: suggestions for a saved site, saved and logged; the runner gets what the site tracks and the topics' signals.
let sctx = null;
const sRunner = { ...runner, suggest: async (d, kind, ctx) => { sctx = ctx; return { snapshot: { schema: "seo-research/site-suggest/1", domain: d, kind, run_at: "2026-12-15T16:00:00Z",
  source: "AHREFS_RETRIEVE_ORGANIC_KEYWORDS", note: "n", rows: [{ value: "disa stig", volume: 1800, position: 6, url: "https://www.stigviewer.com/stigs", reason: "ranks #6 now" }] }, usd: 0.06, calls: [], via: "composio connect (consumer key)" }; } };
mem.set("topics/rk/2026-12-15.json", { topic: "rk", run_at: "2026-12-15T10:00:00Z", rankers: { rows: [{ domain: "www.cyber.mil" }, { domain: "tenable.com" }, { domain: "stigviewer.com" }] } });
const sg = (await mcpResponse({ jsonrpc: "2.0", id: 80, method: "tools/call", params: { name: "suggest_for_site", arguments: { domain: "stigviewer.com", kind: "keywords" } } }, store, sRunner)).json.result;
const sgBad = (await mcpResponse({ jsonrpc: "2.0", id: 81, method: "tools/call", params: { name: "suggest_for_site", arguments: { domain: "nope.com", kind: "keywords" } } }, store, sRunner)).json.result;
const sgSite = sg.structuredContent.sites.find((x) => x.domain === "stigviewer.com");
out.suggest = { err: !!sg.isError, text: sg.content[0].text, tab: sg.structuredContent.tab, saved: [...mem.keys()].filter((k) => k.startsWith("sites/stigviewer.com/suggest-keywords/")).map((k) => k.replace(/\d{4}-\d{2}-\d{2}/, "D")),
  rows: sgSite.suggest.keywords.rows.map((r) => r.value), spend: [...mem.keys()].filter((k) => k.startsWith("spend/")).map((k) => mem.get(k)).filter((l) => l.skill === "site-suggest").map((l) => [l.target, l.actual_usd]),
  ctx: { tracked: sctx.tracked, topDomains: sctx.topDomains.map((x) => [x.value, x.overlap]).filter((x) => x[0] !== "stigviewer.com").slice(0, 2), hasTopics: sctx.topics.includes("rk") }, bad: [!!sgBad.isError, sgBad.content[0].text] };
// At the cap a run is refused before the runner is called.
const before = ran.length;
mem.set("spend/" + new Date().toISOString().slice(0, 7) + "/zz", { at: new Date().toISOString(), skill: "x", target: "x", estimated_usd: 0, actual_usd: 24.9 });
const capped = await call("run_topic_research", { topic: "ODRL" });
out.cap = [!!capped.isError, capped.content[0].text.includes("$25"), ran.length - before];
console.log(JSON.stringify(out));
"""


@unittest.skipIf(NODE is None, "node is not installed")
class HostedTests(unittest.TestCase):
    def test_hosted_path_token_and_store(self):
        f = PLUGIN / "tests" / ".hosted-check.mjs"
        f.write_text(HOSTED_JS)
        try:
            r = subprocess.run([NODE, str(f)], capture_output=True, text=True, timeout=30, env={"PATH": os.environ.get("PATH", "")})
        finally:
            f.unlink()
        self.assertEqual(r.returncode, 0, r.stderr)
        o = json.loads(r.stdout)
        self.assertEqual(o["init"], [200, "moxywolf-mcp", "0.1.0", None])
        self.assertEqual(o["own"], {"name": "seo-research", "version": "0.4.0"})
        self.assertEqual(o["note"], 202)
        self.assertEqual(o["batch"][:3], [200, 2, "SEO research: $0.57 of $25 spent in " + o["batch"][2].split(" spent in ")[1]])
        self.assertEqual(o["batch"][3], "text/html;profile=mcp-app")
        self.assertEqual(o["tokens"], [404, 404, 404])
        self.assertEqual(o["get"], 405)
        self.assertEqual(o["unset"], 404)
        self.assertEqual(o["tokenOk"], [True, False, False, False])
        self.assertEqual(o["all"], 1500)
        self.assertEqual(o["insert"], [False, True])
        self.assertEqual(o["calls"], ["seo_research_read tok 0-999", "seo_research_read tok 1000-1999", "seo_research_write tok insert null",
                                      "seo_research_write tok insert null", 'seo_research_write tok cas {"v":1}', "seo_research_write tok cas null"])
        self.assertEqual(o["cas"], [True, False])
        self.assertEqual(o["race"], ["odrl", "policy-as-code"])
        run = o["run"]
        self.assertFalse(run["err"], run)
        self.assertEqual(run["text"], "Researched drone fly zone for $0")
        self.assertEqual(run["snaps"], ["topics/drone-fly-zone/D-2.json", "topics/drone-fly-zone/D.json"])
        self.assertEqual(run["first"], ["First run"])
        self.assertEqual(run["changes"], ["Searches a month up from 701 to 702"])
        self.assertEqual(run["selected"], 702)
        self.assertNotIn("hidden", run["topics"], "a run brings a removed topic back")
        self.assertEqual([x["slug"] for x in run["topics"]["topics"]], ["drone-fly-zone"])
        self.assertEqual(run["spend"], [["topic-research", "drone fly zone", 0.23, "dashboard", False]] * 2)
        site = o["site"]
        self.assertEqual([site["tab"], site["site"]], ["sites", "stigviewer.com"])
        self.assertEqual(site["saved"], ["sites/stigviewer.com/rank/D.json"])
        self.assertEqual(site["unsaved"][0], True); self.assertIn("add it first", site["unsaved"][1])
        self.assertEqual(site["crawl"][0], True); self.assertIn("crawl timed out", site["crawl"][1])
        self.assertEqual(site["failedLogged"], [["site-crawl", 0.01]], "a failed run still logs what Composio charged")
        self.assertEqual(o["cap"], [True, True, 0])
        self.assertEqual(o["via"], ["composio connect (consumer key)"] * 2)
        s = o["suggest"]
        self.assertFalse(s["err"], s); self.assertIn("1 keyword", s["text"]); self.assertEqual(s["tab"], "sites")
        self.assertEqual(s["saved"], ["sites/stigviewer.com/suggest-keywords/D.json"])
        self.assertEqual(s["rows"], ["disa stig"]); self.assertEqual(s["spend"], [["stigviewer.com", 0.06]])
        self.assertEqual(s["ctx"]["tracked"], ["stig viewer"])
        self.assertEqual(s["ctx"]["topDomains"], [["cyber.mil", 1], ["tenable.com", 1]]); self.assertTrue(s["ctx"]["hasTopics"])
        self.assertEqual(s["bad"][0], True); self.assertIn("add it first", s["bad"][1])
        h = o["hist"]
        self.assertEqual([h["file"], h["latest"]], ["2026-12-15-10.json"] * 2)
        self.assertEqual(h["order"], ["2026-12-15-10.json", "2026-12-15-2.json", "2026-12-15.json", "2026-12-14.json"], "run 10 is newer than run 2")
        self.assertEqual(h["first"], {"file": "2026-12-15-10.json", "run_at": "2026-12-15T14:50:00Z", "searches": 730, "difficulty": 26, "awareness": "Solution aware", "changes": ["line 0"], "actual_usd": 0.13})
        self.assertEqual(h["old"], ["2026-12-14.json", "2026-12-15-10.json", 700])
        self.assertEqual(h["bad"][0], True); self.assertIn("no run 2026-12-01.json", h["bad"][1])
        self.assertEqual(h["lastRunAt"], "2026-12-15T14:50:00Z")
        self.assertEqual(h["noTopic"][0], True); self.assertIn("no topic nope", h["noTopic"][1]); self.assertEqual(h["noTopic"][2], True)
        j = o["jobs"]
        self.assertEqual(j["first"], ["running", True, "Started researching jobs topic", True])
        self.assertEqual(j["running"], ["running", False], "the run finishes after the answer")
        self.assertEqual(j["done"], ["done", "Researched jobs topic for $0", "jobs topic", "done"])
        self.assertEqual(j["failed"][0], "failed"); self.assertIn("crawl timed out", j["failed"][1])
        self.assertEqual(j["failed"][2:], ["sites", "stigviewer.com"])
        self.assertEqual(j["stale"], ["failed", "The run stopped without finishing.", "running"], "the 330 s rule reports and writes nothing")
        self.assertEqual(j["unknown"][0], True); self.assertIn("no job", j["unknown"][1])
        self.assertEqual(o["race2"][0], False)
        self.assertEqual([k.split("/")[-1][10:] for k in o["race2"][1]], ["-2.json", ".json"], "the run saved beside the taken path")
        self.assertEqual(o["race2"][2], {"other": True}, "the other run's snapshot is untouched")
        self.assertEqual(o["broken"], [True, [0.23]], "a failed save still logs the charge")
        print(f"examined {len(o)} hosted checks")

    def test_only_the_store_reaches_the_network(self):
        code = (PLUGIN / "server" / "store-supabase.mjs").read_text()
        self.assertEqual(set(re.findall(r"env\.([A-Z_]+)", code)), {"SUPABASE_URL", "SUPABASE_PUBLISHABLE_KEY"})
        api = (REPO / "mcp-host" / "api" / "mcp.mjs").read_text()
        self.assertEqual(set(re.findall(r"env\.([A-Z_]+)", api)), {"SEO_RESEARCH_TOKEN", "VERCEL_GIT_COMMIT_SHA"})
        self.assertNotIn("fetch(", api)
        # SEO-004: the paid calls live in research.mjs alone, with the one Composio key and Composio's tool router.
        res = RESEARCH.read_text()
        self.assertEqual(set(re.findall(r"env\.([A-Z_]+)", res)), {"COMPOSIO_API_KEY"})
        self.assertEqual(set(re.findall(r"https://[\w./-]+", res)), {"https://backend.composio.dev/api/v3.1/tool_router", "https://connect.composio.dev/mcp"})
        self.assertIn('account: "instant_account"', res)


RESEARCH_JS = r"""
import { composio, researchTopic, checkSite, stageOf, awareness, suggestSite, SLIM_PY } from "../server/research.mjs";
const out = {};
// The client: one session, the instant account on every call, charges summed, a DataForSEO error raised.
const sent = [];
const fakeFetch = async (url, opt) => { const b = JSON.parse(opt.body); sent.push([url.split("tool_router")[1], b.account || null, opt.headers["x-api-key"]]);
  if (url.endsWith("/session")) return { ok: true, json: async () => ({ session_id: "s1" }) };
  if (b.tool_slug === "BAD") return { ok: true, json: async () => ({ data: { status_code: 40501, status_message: "Invalid Field" }, instant_charge: { amount: 0.001 } }) };
  return { ok: true, json: async () => ({ data: { status_code: 20000, tasks: [{ result: [{}] }] }, instant_charge: { amount: 0.0125 } }) }; };
const c = composio("key-1", fakeFetch);
await c.run("A", {}); await c.run("A", {});
let bad = null; try { await c.run("BAD", {}); } catch (e) { bad = e.message; }
out.client = { sent, spent: c.spent(), calls: c.calls(), bad };
let nokey = null; try { composio(""); } catch (e) { nokey = e.message; }
out.nokey = nokey;
// A whole topic run over a fake client that answers with the shapes DataForSEO gave for ODRL.
const task0 = (d) => d.tasks[0].id;
const T = (result, id) => ({ status_code: 20000, tasks: [{ id, status_code: 20000, result }] });
const answers = {
  DATAFORSEO_GET_KW_GOOGLE_ADS_KW_FOR_KW_LIVE: T([{ keyword: "odrl", search_volume: 720, monthly_searches: [{ year: 2026, month: 11, search_volume: 900 }, { year: 2026, month: 10, search_volume: 880 }, { year: 2026, month: 9, search_volume: 880 },
    { year: 2026, month: 3, search_volume: 590 }, { year: 2026, month: 2, search_volume: 720 }, { year: 2026, month: 1, search_volume: 720 }] }, { keyword: "odrl examples", search_volume: 40 }]),
  DATAFORSEO_CREATE_SERP_GOOGLE_ORGANIC_TASK_POST: T(null, "serp-1"),
  DATAFORSEO_CREATE_SERP_GOOGLE_AUTOCOMPLETE_TASK: T(null, "ac-1"),
  DATAFORSEO_GET_SERP_GOOGLE_ORGANIC_TASK_ADVANCED_BY_ID: T([{ items: [{ type: "organic", rank_group: 1, domain: "www.w3.org", url: "https://www.w3.org/TR/odrl-model/", title: "ODRL Information Model 2.2", description: "The Open Digital Rights Language (ODRL) is a policy expression language." },
    { type: "people_also_ask", items: [{ title: "What is ODRL used for?" }] }] }]),
  DATAFORSEO_GET_SERP_GOOGLE_AUTOCOMPLETE_TASK_ADVANCED_BY_ID: T([{ items: [{ suggestion: "odrl policy" }, { suggestion: "idrlabs" }] }]),
  DATAFORSEO_GET_AI_OPTIMIZATION_CHAT_GPT_LLM_RESPONSES_LIVE: T([{ items: [{ type: "message", sections: [{ text: "ODRL is...", annotations: [{ url: "https://www.w3.org/TR/odrl-vocab/?utm_source=openai", title: "ODRL Vocabulary & Expression 2.2" }, { url: "https://en.wikipedia.org/wiki/ODRL", title: "ODRL" }] }] }] }]),
  DATAFORSEO_POST_DATAFORSEO_LABS_BULK_KEYWORD_DIFFICULTY_LIVE: T([{ items: [{ keyword: "odrl", keyword_difficulty: 26 }] }]),
};
const args = {};
const fake = { run: async (slug, a) => { args[slug] = a; if (!answers[slug]) throw new Error("unexpected " + slug); return answers[slug]; }, spent: () => 0, calls: () => [] };
const s = await researchTopic("ODRL", fake, { deadlineMs: 5000 });
out.topic = { searches: s.metrics.monthly_searches.value, trend: s.metrics.trend_12m.change_pct, difficulty: s.metrics.difficulty.value,
  related: s.related.rows.map((r) => [r.query, r.kind, r.volume, r.stage]), rankers: s.rankers.rows.map((r) => r.domain),
  cited: s.ai_cited.rows.map((r) => r.domain), mentions: s.ai_cited.llm_mentions, called: Object.keys(args).sort(),
  stages: [s.stages["Solution aware"], s.stages["Problem aware"]], awareness: s.awareness.stage, run_by: s.run_by, schema: s.schema,
  ranker0: s.rankers.rows[0], pages: s.ai_cited.rows.map((r) => r.pages) };
out.stage = [stageOf("odrl examples"), stageOf("what is odrl"), stageOf("odrl vs xacml"), stageOf("odrl pricing"), stageOf("odrl")];
out.aw = [awareness({ "Solution aware": 10, "Product aware": 10 }), awareness({})];
// Round-1 F2: past the deadline no call starts, and a task wait stops at the deadline.
const late = []; const lc = composio("k", async (u) => { late.push(u); return { ok: true, json: async () => ({}) }; }, { deadline: Date.now() - 1 });
let lateErr = null; try { await lc.run("A", {}); } catch (e) { lateErr = e.message; }
out.late = [lateErr, late.length];
const notReady = { ...answers, DATAFORSEO_GET_SERP_GOOGLE_ORGANIC_TASK_ADVANCED_BY_ID: { status_code: 20000, tasks: [{ status_code: 40602, result: null }] },
  DATAFORSEO_GET_SERP_GOOGLE_AUTOCOMPLETE_TASK_ADVANCED_BY_ID: { status_code: 20000, tasks: [{ status_code: 40602, result: null }] } };
const t0 = Date.now();
const slow = await researchTopic("ODRL", { run: async (s) => notReady[s], spent: () => 0, calls: () => [] }, { deadlineMs: 300 });
out.slow = [Date.now() - t0 < 2000, slow.rankers.note, slow.metrics.difficulty.note];
// Round-1 F6: a failed call is named, not saved as an empty section.
const broke = { run: async (s) => { if (s === "DATAFORSEO_CREATE_SERP_GOOGLE_ORGANIC_TASK_POST" || s === "DATAFORSEO_GET_AI_OPTIMIZATION_CHAT_GPT_LLM_RESPONSES_LIVE") throw new Error("boom " + s.slice(10, 20)); return answers[s]; }, spent: () => 0, calls: () => [] };
let partErr = null; try { await researchTopic("ODRL", broke, { deadlineMs: 5000 }); } catch (e) { partErr = e.message; }
out.part = partErr;
// Round-3 F6: a response whose body can't be read fails the call, and so the run.
const badBody = (u, o) => { const b = JSON.parse(o.body);
  if (u.endsWith("/session")) return Promise.resolve({ ok: true, json: async () => ({ session_id: "s" }) });
  if (b.tool_slug === "DATAFORSEO_GET_AI_OPTIMIZATION_CHAT_GPT_LLM_RESPONSES_LIVE") return Promise.resolve({ ok: true, status: 200, json: async () => { throw new Error("body aborted"); } });
  return Promise.resolve({ ok: true, json: async () => ({ data: answers[b.tool_slug] }) }); };
let bodyErr = null; try { await researchTopic("ODRL", composio("k", badBody), { deadlineMs: 5000 }); } catch (e) { bodyErr = e.message; }
out.body = bodyErr;
// Review 2 F1: a failed task inside a good envelope fails the call; a created task (20100) doesn't.
const taskFail = composio("k", async (u, o) => { const b = JSON.parse(o.body);
  if (u.endsWith("/session")) return { ok: true, json: async () => ({ session_id: "s" }) };
  const st = b.tool_slug === "POST" ? 20100 : 40501;
  return { ok: true, json: async () => ({ data: { status_code: 20000, tasks: [{ id: "t", status_code: st, status_message: "Invalid Field", result: null }] } }) }; });
let tf = null; try { await taskFail.run("LIVE", {}); } catch (e) { tf = e.message; }
out.taskFail = [tf, task0((await taskFail.run("POST", {})))];
// Review 3 F1: every task in a batch is checked, not just the first.
const batch = composio("k", async (u) => u.endsWith("/session") ? { ok: true, json: async () => ({ session_id: "s" }) }
  : { ok: true, json: async () => ({ data: { status_code: 20000, tasks: [{ id: "a", status_code: 20100 }, { id: "b", status_code: 40501, status_message: "Invalid Field" }] } }) });
let be = null; try { await batch.run("DATAFORSEO_CREATE_SERP_GOOGLE_ORGANIC_TASK_POST", {}); } catch (e) { be = e.message; }
out.batch = be;
// A consumer key (ck_) goes through Composio Connect's MCP endpoint and bills that wallet.
const cSent = [];
const wrap = (outer) => ({ ok: true, status: 200, text: async () => "event: message\ndata: " + JSON.stringify({ jsonrpc: "2.0", id: 1, result: { content: [{ type: "text", text: JSON.stringify(outer) }], isError: false } }) + "\n\n" });
const cc = composio("ck_test", async (u, o) => { const b = JSON.parse(o.body); cSent.push([u, o.headers["x-consumer-api-key"], b.params.name, b.params.arguments.tools[0].tool_slug]);
  if (b.params.arguments.tools[0].tool_slug === "BAD") return wrap({ successful: true, data: { results: [{ response: { successful: false, error: "Invalid request data provided" } }] }, instant_charge: { amount: "0" } });
  return wrap({ successful: true, data: { results: [{ response: { successful: true, data: { status_code: 20000, tasks: [{ id: "x", status_code: 20100 }] } } }] }, error: null, instant_charge: { amount: "0.000600" } }); });
const cd = await cc.run("DATAFORSEO_CREATE_SERP_GOOGLE_AUTOCOMPLETE_TASK", {});
let cBad = null; try { await cc.run("BAD", {}); } catch (e) { cBad = e.message; }
out.consumer = { sent: cSent, task: cd.tasks[0].id, spent: cc.spent(), bad: cBad, via: [cc.via, composio("ak_test", async () => ({})).via] };
// SEO-008: an answer too large for Connect is kept in Composio's sandbox; it is read back slimmed, never taken as empty.
const bashCmds = [];
const big = (stdout) => composio("ck_test", async (u, o) => { const b = JSON.parse(o.body);
  if (b.params.name === "COMPOSIO_REMOTE_BASH_TOOL") { bashCmds.push(b.params.arguments.command); return wrap({ successful: true, data: { stdout }, instant_charge: { amount: "0" } }); }
  return wrap({ successful: true, data: { results: [{ response: { successful: true, data_preview: { status_code: 20000 } } }], remote_file_info: { file_path: "/mnt/files/x/y.json" } }, instant_charge: { amount: "0.09" } }); });
const okBig = big(JSON.stringify({ successful: true, data: { status_code: 20000, tasks: [{ status_code: 20000, result: [{ keyword: "stig", search_volume: 9 }] }] } }));
const bd = await okBig.run("DATAFORSEO_GET_KW_GOOGLE_ADS_KW_FOR_KW_LIVE", { keywords: ["stig"] });
const offErr = async (stdout) => { const c = big(stdout); try { await c.run("DATAFORSEO_GET_KW_GOOGLE_ADS_KW_FOR_KW_LIVE", { keywords: ["stig"] }); return null; } catch (e) { return [e.message, c.spent()]; } };
out.offload = { kw: bd.tasks[0].result[0].keyword, spent: okBig.spent(), cmd: bashCmds[0].includes("'/mnt/files/x/y.json'"), tooBig: await offErr("x".repeat(39999)), empty: await offErr("") };
out.slimPy = SLIM_PY;
// Review 2 F2: when one task read fails, the run waits for the other before failing, so its charge counts.
let acDone = false;
const split = { run: async (s, a) => {
  if (s === "DATAFORSEO_GET_SERP_GOOGLE_ORGANIC_TASK_ADVANCED_BY_ID") throw new Error("40501 gone");
  if (s === "DATAFORSEO_GET_SERP_GOOGLE_AUTOCOMPLETE_TASK_ADVANCED_BY_ID") { await new Promise((r) => setTimeout(r, 80)); acDone = true; }
  return answers[s]; }, spent: () => 0, calls: () => [] };
let splitErr = null; try { await researchTopic("ODRL", split, { deadlineMs: 5000 }); } catch (e) { splitErr = e.message; }
out.split = [splitErr, acDone];
// Review 2 round 2 F6: a crawl summary still queued is waited on, not a failure.
let polls = 0;
const queued = await checkSite("example.com", "crawl", {}, { run: async (s) => {
  if (s === "DATAFORSEO_CREATE_ON_PAGE_TASK_POST") return T(null, "c9");
  if (++polls === 1) throw new Error("DATAFORSEO_GET_ON_PAGE_SUMMARY_BY_ID: task 40602 Task In Queue");
  return T([{ crawl_progress: "finished", crawl_status: { pages_crawled: 42 }, page_metrics: { checks: {} } }]); } }, { deadlineMs: 20000 });
out.queued = [polls, queued.pages_crawled.value, queued.pages_crawled.note || null];
// Round-2 F2: a request still pending at the run's deadline is cut off there, through the real client.
const hang = (u, o) => { const b = JSON.parse(o.body);
  if (u.endsWith("/session")) return Promise.resolve({ ok: true, json: async () => ({ session_id: "s" }) });
  const a = { ...answers, DATAFORSEO_CREATE_ON_PAGE_TASK_POST: T(null, "crawl-1") }[b.tool_slug];
  if (a && !/BY_ID$/.test(b.tool_slug)) return Promise.resolve({ ok: true, json: async () => ({ data: a }) });
  return new Promise((_, rej) => o.signal.addEventListener("abort", () => rej(o.signal.reason))); };
const keep = setInterval(() => {}, 1000); // AbortSignal.timeout's timer doesn't hold a bare script open; a server process is held by its socket
const h0 = Date.now();
const hungTopic = await researchTopic("ODRL", composio("k", hang), { deadlineMs: 400 });
const hungCrawl = await checkSite("example.com", "crawl", {}, composio("k", hang), { deadlineMs: 400 });
out.hung = [Date.now() - h0 < 3000, hungTopic.rankers.note, hungCrawl.pages_crawled.note, hungCrawl.task_id];
clearInterval(keep);
// Round-1 F5: a rank counts the site or its subdomains, not a domain that merely ends the same way.
const rank = await checkSite("example.com", "rank", { keywords: ["k"] }, { run: async (s) => s.includes("TASK_POST") ? { tasks: [{ id: "t1" }] }
  : T([{ items: [{ type: "organic", domain: "anotherexample.com", rank_group: 1, url: "u1" }, { type: "organic", domain: "blog.example.com", rank_group: 4, url: "u4" }] }]) }, { deadlineMs: 5000 });
out.rank = rank.keywords.map((k) => [k.position, k.url]);
// SEO-008: suggestions. Ahrefs first; with nothing there, Google Ads ideas from the saved topics, or the topics' top-10 domains.
const sugg = (ans) => ({ run: async (slug, a) => { (sugg.calls = sugg.calls || []).push([slug, a]); if (!(slug in ans)) throw new Error("unexpected " + slug); return ans[slug]; } });
const ctx = { tracked: ["stig viewer"], topics: ["STIG", "ODRL"], topDomains: [{ value: "cyber.mil", overlap: 2, reason: "in the top 10 for 2 of your topics" }, { value: "tenable.com", overlap: 1, reason: "in the top 10 for 1 of your topics" }] };
const ak = await suggestSite("stigviewer.com", "keywords", ctx, sugg({ AHREFS_RETRIEVE_ORGANIC_KEYWORDS: { keywords: [{ keyword: "stig", volume: 4700, best_position: 7, best_position_url: "https://www.stigviewer.com/stigs" }, { keyword: "stig viewer", volume: 1000, best_position: 2 }] } }));
const fk = await suggestSite("opencontrols.ai", "keywords", ctx, sugg({ AHREFS_RETRIEVE_ORGANIC_KEYWORDS: { keywords: [] }, DATAFORSEO_GET_KW_GOOGLE_ADS_KW_FOR_KW_LIVE: T([{ keyword: "odrl", search_volume: 720 }, { keyword: "stig viewer", search_volume: 1000 }, { keyword: "disa stig", search_volume: 1800 }]) }));
const nk = await suggestSite("opencontrols.ai", "keywords", { ...ctx, topics: [] }, sugg({ AHREFS_RETRIEVE_ORGANIC_KEYWORDS: { keywords: [] } }));
const ac = await suggestSite("stigviewer.com", "competitors", { ...ctx, tracked: ["tenable.com"] }, sugg({ AHREFS_RETRIEVE_ORGANIC_COMPETITORS: { competitors: [{ competitor_domain: "cyber.mil", keywords_common: 212 }, { competitor_domain: "tenable.com", keywords_common: 172 }] } }));
const fc = await suggestSite("opencontrols.ai", "competitors", ctx, sugg({ AHREFS_RETRIEVE_ORGANIC_COMPETITORS: { competitors: [] } }));
// Review F4: Ahrefs data that is all tracked already is not "no data": no fallback call.
const allK = await suggestSite("stigviewer.com", "keywords", { ...ctx, tracked: ["stig"] }, sugg({ AHREFS_RETRIEVE_ORGANIC_KEYWORDS: { keywords: [{ keyword: "stig", volume: 4700 }] } }));
const allC = await suggestSite("stigviewer.com", "competitors", { ...ctx, tracked: ["cyber.mil"] }, sugg({ AHREFS_RETRIEVE_ORGANIC_COMPETITORS: { competitors: [{ competitor_domain: "cyber.mil", keywords_common: 212 }] } }));
out.allTracked = [[allK.source, allK.rows, allK.note], [allC.source, allC.rows, allC.note]];
out.sugg = { ak: [ak.source, ak.rows], fk: [fk.source, fk.rows.map((r) => [r.value, r.volume]), fk.note], nk: [nk.rows.length, nk.note], ac: [ac.source, ac.rows], fc: [fc.source, fc.rows.map((r) => r.value)], schema: ak.schema };
const links = await checkSite("stigviewer.com", "links", {}, { run: async () => T([{ backlinks: 1200, referring_domains: 80, rank: 310 }]) });
out.links = [links.schema, links.domain, links.backlinks.value, links.referring_domains.value];
console.log(JSON.stringify(out));
"""


@unittest.skipIf(NODE is None, "node is not installed")
class ResearchTests(unittest.TestCase):
    """SEO-004: research.mjs, the server's own run, against DataForSEO's recorded response shapes. No network."""

    @classmethod
    def setUpClass(cls):
        f = PLUGIN / "tests" / ".research-check.mjs"
        f.write_text(RESEARCH_JS)
        try:
            r = subprocess.run([NODE, str(f)], capture_output=True, text=True, timeout=30, env={"PATH": os.environ.get("PATH", "")})
        finally:
            f.unlink()
        assert r.returncode == 0, r.stderr
        cls.o = json.loads(r.stdout)

    def test_client_uses_one_session_and_the_instant_account(self):
        c = self.o["client"]
        self.assertEqual(c["sent"][0], ["/session", None, "key-1"])
        self.assertEqual({tuple(x[:2]) for x in c["sent"][1:]}, {("/session/s1/execute", "instant_account")})
        self.assertEqual(len(c["sent"]), 4, "one session for every call")
        self.assertEqual(c["spent"], 0.026)
        self.assertEqual(c["calls"], [{"slug": "A", "count": 2, "usd": 0.025}, {"slug": "BAD", "count": 1, "usd": 0.001}])
        self.assertIn("Invalid Field", c["bad"])
        self.assertIn("COMPOSIO_API_KEY", self.o["nokey"])

    def test_topic_run_parses_every_section(self):
        t = self.o["topic"]
        self.assertEqual([t["schema"], t["run_by"], t["searches"], t["difficulty"]], ["seo-research/topic/1", "dashboard", 720, 26])
        self.assertEqual(t["trend"], 31)
        self.assertEqual(t["related"], [["odrl examples", "related", 40, "Solution aware"], ["odrl policy", "autocomplete", None, None], ["What is ODRL used for?", "question", None, "Problem aware"]])
        self.assertEqual(t["rankers"], ["www.w3.org"])
        self.assertEqual(t["cited"], ["w3.org", "en.wikipedia.org"], "ChatGPT's citations sit in sections[].annotations")
        # LLM mentions are left to chat: no match type passes both DataForSEO and Composio's schema except partial (2026-12-15).
        self.assertEqual(t["mentions"]["rows"], [])
        self.assertIn("run in chat", t["mentions"]["skipped"])
        self.assertNotIn("DATAFORSEO_GET_AI_OPTIMIZATION_LLM_MENTIONS_TOP_DOMAINS_LIVE", t["called"])
        self.assertEqual(t["stages"], [40, 0])
        self.assertEqual(t["awareness"], "Solution aware")

    def test_stage_rules_and_awareness(self):
        self.assertEqual(self.o["stage"], ["Solution aware", "Problem aware", "Product aware", "Most aware", None])
        self.assertEqual(self.o["aw"][0], {"score": 3.5, "stage": "Product aware", "share": 0.5})
        self.assertEqual(self.o["aw"][1], {"score": None, "stage": None, "share": None})
        self.assertEqual(self.o["links"], ["seo-research/site-links/1", "stigviewer.com", 1200, 80])

    def test_titles_snippets_and_cited_pages(self):
        t = self.o["topic"]
        self.assertEqual(t["ranker0"], {"position": 1, "domain": "www.w3.org", "url": "https://www.w3.org/TR/odrl-model/", "title": "ODRL Information Model 2.2", "snippet": "The Open Digital Rights Language (ODRL) is a policy expression language."})
        self.assertEqual(t["pages"], [[{"url": "https://www.w3.org/TR/odrl-vocab/", "title": "ODRL Vocabulary & Expression 2.2"}], [{"url": "https://en.wikipedia.org/wiki/ODRL", "title": "ODRL"}]])

    def test_suggestions_and_their_fallbacks(self):
        s = self.o["sugg"]
        self.assertEqual(s["schema"], "seo-research/site-suggest/1")
        self.assertEqual(s["ak"][0], "AHREFS_RETRIEVE_ORGANIC_KEYWORDS")
        self.assertEqual(s["ak"][1], [{"value": "stig", "volume": 4700, "position": 7, "url": "https://www.stigviewer.com/stigs", "reason": "ranks #7 now"}], "a tracked keyword is left out")
        self.assertEqual(s["fk"][0], "DATAFORSEO_GET_KW_GOOGLE_ADS_KW_FOR_KW_LIVE")
        self.assertEqual(s["fk"][1], [["disa stig", 1800], ["odrl", 720]])
        self.assertIn("saved topics", s["fk"][2])
        self.assertEqual(s["nk"][0], 0); self.assertIn("research or save a topic first", s["nk"][1])
        self.assertEqual(s["ac"][0], "AHREFS_RETRIEVE_ORGANIC_COMPETITORS")
        self.assertEqual(s["ac"][1], [{"value": "cyber.mil", "overlap": 212, "reason": "shares 212 ranking keywords"}])
        self.assertEqual(s["fc"], ["saved topics' top 10", ["cyber.mil", "tenable.com"]])
        for src, rows, note in self.o["allTracked"]:
            self.assertTrue(src.startswith("AHREFS_"), src); self.assertEqual(rows, []); self.assertIn("already tracked", note)

    def test_round1_deadline_failures_and_site_match(self):
        self.assertEqual(self.o["late"], ["out of time before Vercel's limit", 0])
        slow = self.o["slow"]
        self.assertTrue(slow[0], "a task wait stops at the deadline")
        self.assertIn("didn't finish in time", slow[1])
        self.assertEqual(slow[2], "not read: out of time")
        # Round-2 F6: a failed call fails the run, naming each call (criterion 2); nothing is saved.
        self.assertIn("Some calls failed, so nothing was saved: top 10: boom", self.o["part"])
        self.assertIn("ChatGPT answer: boom", self.o["part"])
        self.assertIn("ChatGPT answer: DATAFORSEO_GET_AI_OPTIMIZATION_CHAT_GPT_LLM_RESPONSES_LIVE: unreadable response (200): body aborted", self.o["body"])
        self.assertEqual(self.o["taskFail"], ["LIVE: task 40501 Invalid Field", "t"])
        self.assertEqual(self.o["batch"], "DATAFORSEO_CREATE_SERP_GOOGLE_ORGANIC_TASK_POST: task 40501 Invalid Field")
        c = self.o["consumer"]
        self.assertEqual(c["sent"][0], ["https://connect.composio.dev/mcp", "ck_test", "COMPOSIO_MULTI_EXECUTE_TOOL", "DATAFORSEO_CREATE_SERP_GOOGLE_AUTOCOMPLETE_TASK"])
        self.assertEqual([c["task"], c["spent"]], ["x", 0.0006])
        self.assertIn("Invalid request data provided", c["bad"])
        self.assertEqual(c["via"], ["composio connect (consumer key)", "composio tool router (project key)"])
        off = self.o["offload"]
        self.assertEqual([off["kw"], off["spent"], off["cmd"]], ["stig", 0.09, True], "the kept answer is read back and its charge counted")
        self.assertIn("too large to read", off["tooBig"][0])
        self.assertIn("unreadable", off["empty"][0])
        self.assertEqual([off["tooBig"][1], off["empty"][1]], [0.09, 0.09], "review F5: a failed read-back keeps the paid call's charge")
        # The slimmer itself: rows sorted by volume, the first 300 kept, monthly searches only for the seed keywords.
        with tempfile.TemporaryDirectory() as d:
            f = os.path.join(d, "r.json")
            rows = [{"keyword": f"k{i}", "search_volume": i, "cpc": 1, "competition": "LOW", "monthly_searches": [{"year": 2026, "month": 1, "search_volume": i}], "keyword_annotations": {"x": 1}} for i in range(400)]
            rows.append({"keyword": "STIG", "search_volume": 5000, "monthly_searches": [{"year": 2026, "month": 1, "search_volume": 5000}]})
            json.dump({"success": True, "results": [{"response": {"successful": True, "data": {"status_code": 20000, "tasks": [{"status_code": 20000, "data": {"big": "x"}, "result": rows}]}}}]}, open(f, "w"))
            seeds = base64.b64encode(json.dumps(["stig"]).encode()).decode()
            got = json.loads(subprocess.run(["python3", "-c", self.o["slimPy"], f, "0", seeds], capture_output=True, text=True, check=True).stdout)
        res = got["data"]["tasks"][0]["result"]
        self.assertEqual([len(res), res[0]["keyword"], res[1]["keyword"]], [300, "STIG", "k399"])
        self.assertIn("monthly_searches", res[0])
        self.assertNotIn("monthly_searches", res[1])
        self.assertNotIn("keyword_annotations", res[1])
        self.assertNotIn("data", got["data"]["tasks"][0])
        # A top-10 read (STIG's was too large for Connect): each item keeps only what a topic run reads.
        with tempfile.TemporaryDirectory() as d:
            f = os.path.join(d, "s.json")
            items = [{"type": "organic", "rank_group": 1, "domain": "a.com", "url": "https://a.com/x", "title": "A", "description": "about A", "breadcrumb": "x" * 500, "links": [{"x": 1}] * 50},
                     {"type": "people_also_ask", "items": [{"title": "What is a STIG?", "expanded_element": [{"x": "y" * 500}]}]},
                     {"type": "images", "items": [{"url": "https://img"}] * 50}]
            json.dump({"success": True, "results": [{"response": {"successful": True, "data": {"status_code": 20000, "tasks": [{"status_code": 20000, "result": [{"keyword": "stig", "items": items, "item_types": ["organic"]}]}]}}}]}, open(f, "w"))
            got = json.loads(subprocess.run(["python3", "-c", self.o["slimPy"], f, "0", base64.b64encode(b"[]").decode()], capture_output=True, text=True, check=True).stdout)
        its = got["data"]["tasks"][0]["result"][0]["items"]
        self.assertEqual(its[0], {"type": "organic", "rank_group": 1, "domain": "a.com", "url": "https://a.com/x", "title": "A", "description": "about A"})
        self.assertEqual(its[1], {"type": "people_also_ask", "items": [{"title": "What is a STIG?"}]})
        self.assertEqual(its[2], {"type": "images"})
        # Review F6: a difficulty read keeps its keyword and difficulty.
        with tempfile.TemporaryDirectory() as d:
            f = os.path.join(d, "k.json")
            json.dump({"success": True, "results": [{"response": {"successful": True, "data": {"status_code": 20000, "tasks": [{"status_code": 20000, "result": [{"items": [{"keyword": "stig", "keyword_difficulty": 41, "se_type": "google"}]}]}]}}}]}, open(f, "w"))
            got = json.loads(subprocess.run(["python3", "-c", self.o["slimPy"], f, "0", base64.b64encode(b"[]").decode()], capture_output=True, text=True, check=True).stdout)
        self.assertEqual(got["data"]["tasks"][0]["result"][0]["items"], [{"keyword": "stig", "keyword_difficulty": 41}])
        self.assertIn("top 10: 40501 gone", self.o["split"][0])
        self.assertTrue(self.o["split"][1], "the other task read finished before the run failed")
        self.assertEqual(self.o["queued"], [2, 42, None], "a queued crawl summary is waited on")
        # Round-2 F2: polls hanging at the deadline are cut off; the topic and the crawl still return.
        fast, topic_note, crawl_note, crawl_id = self.o["hung"]
        self.assertTrue(fast)
        self.assertIn("didn't finish in time", topic_note)
        self.assertEqual(crawl_note, "the crawl was still running when this was saved")
        self.assertEqual(crawl_id, "crawl-1")
        self.assertEqual(self.o["rank"], [[4, "u4"]])


class StaticTests(unittest.TestCase):
    def test_catalog_passes_seven_skills(self):
        for s in SKILLS:
            self.assertTrue((PLUGIN / "skills" / s / "SKILL.md").is_file(), s)
        r = subprocess.run([sys.executable, str(REPO / "plugins/gstack-execution/scripts/skill_packaging.py"), "--root", str(PLUGIN)], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("examined 7", r.stdout + r.stderr)

    def test_manifest_and_files(self):
        m = json.loads((PLUGIN / ".claude-plugin" / "plugin.json").read_text())
        self.assertEqual(m["name"], "seo-research")
        self.assertRegex(m["version"], r"^\d+\.\d+\.\d+$")
        for rel in ["README.md", "references/prices.md", "references/sources.md", "references/snapshots.md", "server/package.json", "server/package-lock.json",
                    "server/index.mjs", "server/app.mjs", "server/store-supabase.mjs"]:
            self.assertTrue((PLUGIN / rel).is_file(), rel)
        # STO-002 criterion 6: after the switch the shared host is the hosted entry point, and the old one is gone.
        for rel in ["server/api", "server/vercel.json"]:
            self.assertFalse((PLUGIN / rel).exists(), rel)
        self.assertTrue((REPO / "mcp-host" / "api" / "mcp.mjs").is_file())
        self.assertFalse((PLUGIN / ".mcp.json").exists(), "SEO-002: the plugin starts no server of its own")
        vj = json.loads((REPO / "mcp-host" / "vercel.json").read_text())
        self.assertEqual(vj["rewrites"], [{"source": "/mcp/:token", "destination": "/api/mcp?token=:token"}])
        self.assertEqual(json.loads((PLUGIN / "server" / "package.json").read_text())["dependencies"], {})

    def test_slugs_are_instant_account_tools(self):
        instant, signin = prices_tables()
        self.assertGreater(len(instant), 20)
        seen = 0
        for s in SKILLS:
            for slug in set(SLUG_RE.findall(skill_text(s))):
                seen += 1
                if slug in signin:
                    self.assertEqual(s, "rank-watch", f"{slug} needs a sign-in and only rank-watch may name it")
                else:
                    self.assertIn(slug, instant, f"{s} names {slug}, which isn't in prices.md's instant-account table")
        self.assertGreater(seen, 20)
        print(f"examined {seen} slug mentions across {len(SKILLS)} skills")

    def test_no_signup_or_key(self):
        for s in SKILLS:
            t = skill_text(s)
            low = t.lower()
            for bad in ["composio_manage_connections", "api key", "sign up", "signup", "create an account"]:
                for line in low.splitlines():
                    if bad in line:
                        self.assertRegex(line, r"\b(no|never|not|without)\b", f"{s}: {line.strip()}")

    def test_paid_skills_state_cost_and_cap(self):
        for s in SKILLS:
            t = skill_text(s)
            self.assertIn("## Cost first", t, s)
            cost = t.split("## Cost first", 1)[1].split("\n## ", 1)[0]
            for needle in ["$1", "$25", "references/prices.md", "log_spend"]:
                self.assertIn(needle, cost, f"{s}: Cost first lacks {needle}")
            self.assertTrue("get_spend" in cost or "spend/" in cost, s)

    def test_topic_research_report_and_snapshot(self):
        t = skill_text("topic-research")
        for needle in ["monthly", "trend", "difficulty", "question", "searchfit-seo:keyword-clustering", "audience-map", "topics/<topic-slug>/<YYYY-MM-DD>.json", "changes_since", "read_at"]:
            self.assertIn(needle, t, needle)

    def test_stages_reuse_market_awareness_rules(self):
        t = skill_text("topic-research")
        self.assertIn("market-awareness-analyzer", t)
        self.assertIn("keyword-patterns.md", t)
        for stage in ["Unaware", "Problem aware", "Solution aware", "Product aware", "Most aware"]:
            self.assertIn(stage, t)
        self.assertIn("Overall awareness", (PLUGIN / "references" / "snapshots.md").read_text())

    def test_audience_map_labels_stand_in(self):
        t = skill_text("audience-map")
        self.assertIn(STAND_IN, t)
        for needle in ["Gender", "Age", "affinity", "scrape_linkedin_search_sales_nav_people", "skipped", "GETANYAPI_LINKEDIN_SEARCH_POSTS_FULL"]:
            self.assertIn(needle, t, needle)
        self.assertRegex(t, r"(?i)two .*per run|at most two")

    def test_rank_watch_search_console_only_when_connected(self):
        t = skill_text("rank-watch")
        self.assertIn("GOOGLE_SEARCH_CONSOLE_SEARCH_ANALYTICS_QUERY", t)
        self.assertIn("Search Console isn't connected", t)

    def test_commitment_calendar_has_no_ahrefs_tools(self):
        db = REPO / "plugins" / "daily-briefings"
        for rel in ["commands/commitment-calendar.md", "references/work-surfaces.md"]:
            self.assertNotIn("mcp__Ahrefs__", (db / rel).read_text(), rel)
        surf = (db / "references" / "work-surfaces.md").read_text()
        self.assertIn("seo-research", surf)
        self.assertIn("no snapshot yet", surf)

    def test_skills_save_through_the_server(self):
        for s in SKILLS:
            text = skill_text(s)
            self.assertIn("save_snapshot", text, s)
            for bad in ["commit the files", "Push,", "seo-research-data", "Finding the folder", ".jsonl", "pull back"]:
                self.assertNotIn(bad, text, (s, bad))
        snaps = (PLUGIN / "references" / "snapshots.md").read_text()
        self.assertIn("public.seo_research_files", snaps)
        self.assertIn("archive", snaps)
        cal = (REPO / "plugins" / "daily-briefings" / "commands" / "commitment-calendar.md").read_text()
        self.assertIn("mcp__SEO_Research__get_snapshots", cal)
        self.assertNotIn("mcp__plugin_seo-research_seo-research__", cal)
        surf = (REPO / "plugins" / "daily-briefings" / "references" / "work-surfaces.md").read_text()
        self.assertNotIn("seo-research-data", surf)
        print(f"examined {len(SKILLS)} skills, snapshots.md and two daily-briefings files")

    def test_whole_plugin_names_the_drive_folder_only_as_the_archive(self):
        seen = 0
        for p in PLUGIN.rglob("*"):
            if not p.is_file() or "__pycache__" in p.parts or ".pytest_cache" in p.parts:
                continue
            seen += 1
            for n, line in enumerate(p.read_text(errors="ignore").splitlines(), 1):
                if "seo-research-data" in line:
                    # a test may name it as the string it checks for; anything else names it as the archive
                    checks_for_it = p.parent.name == "tests" and '"seo-research-data"' in line
                    self.assertTrue(checks_for_it or any(w in line.lower() for w in ["archive", "pre-seo-002", "pre-0.2.0", "before 0.2.0"]), f"{p.relative_to(REPO)}:{n}")
        print(f"examined {seen} files in plugins/seo-research")

    def test_server_makes_no_network_calls(self):
        code = SERVER.read_text()
        imports = re.findall(r"""^\s*import\s+[^;]*?from\s+["']([^"']+)["']""", code, re.M)
        self.assertEqual(sorted(set(imports)), ["node:fs", "node:path", "node:url"])
        for bad in ["fetch(", "require(", "import(", "XMLHttpRequest", "WebSocket", "child_process", "node:http", "node:net"]:
            self.assertNotIn(bad, code, bad)
        envs = set(re.findall(r"env\.([A-Z_]+)", code))
        self.assertEqual(envs, {"SEO_RESEARCH_DATA"})  # SEO-002: no fallback to the archived Drive folder
        self.assertNotIn("seo-research-data", code)

    def test_no_em_dash_in_plugin_prose(self):
        for p in PLUGIN.rglob("*"):
            if p.is_file() and p.suffix in {".md", ".html", ".mjs", ".json"} and ".slop." not in p.name:
                self.assertNotIn("—", p.read_text(), str(p.relative_to(REPO)))

    def test_marketplace_entries(self):
        d = json.loads((REPO / ".claude-plugin" / "marketplace.json").read_text())
        e = {p["name"]: p for p in d["plugins"]}
        manifest = json.loads((REPO / "plugins" / "seo-research" / ".claude-plugin" / "plugin.json").read_text())
        self.assertEqual(e["seo-research"]["version"], manifest["version"])
        self.assertEqual(e["seo-research"]["source"], "./plugins/seo-research")
        self.assertEqual(e["seo-research"]["description"], manifest["description"])
        # claude.ai refuses to publish a plugin whose description is over 500 characters.
        self.assertLessEqual(len(manifest["description"]), 500)
        self.assertEqual(e["daily-briefings"]["version"], "0.3.4")
        self.assertEqual(e["daily-briefings"]["version"], json.loads((REPO / "plugins/daily-briefings/.claude-plugin/plugin.json").read_text())["version"])


DOM_HARNESS = r"""
const fs = require('fs'), vm = require('vm');
const html = fs.readFileSync(process.argv[2], 'utf8');
const script = html.match(/<script>([\s\S]*?)<\/script>/)[1];
const posted = [];
const listeners = { doc: {}, win: {} };
const app = { innerHTML: '' };
let reply = () => null;
const parent = { postMessage: (m) => { posted.push(m); const r = m.id !== undefined && m.method ? reply(m) : null;
  if (r) setImmediate(() => listeners.win.message({ source: parent, data: { jsonrpc: '2.0', id: m.id, result: r } })); } };
const win = { parent, addEventListener: (t, f) => (listeners.win[t] = f) };
const doc = { getElementById: () => app, addEventListener: (t, f) => (listeners.doc[t] = f), querySelector: () => null,
  documentElement: { scrollWidth: 800, scrollHeight: 2000 } };
const timers = [];
vm.runInNewContext(script, { window: win, document: doc, setTimeout: (f, ms) => { timers.push(ms); if (ms <= 5000) setImmediate(f); return 0; }, Date, Math, JSON, Number, String, Set, Map, Promise, console });
const groups = ['Data rights', 'STIG', 'Frameworks'];
const topics = Array.from({ length: 50 }, (_, i) => ({ name: 'topic ' + i, slug: 'topic-' + i, group: groups[i % 3], last_run: '2026-12-1' + (i % 9),
  monthly_searches: 1000 + i, change_pct: i - 25, awareness: { score: 2 + (i % 30) / 10, stage: 'Solution aware', share: 0.5 } }));
const snapshot = { topic: 'topic 49', run_at: '2026-12-14T00:00:00Z', location: 'Worldwide',
  rankers: { rows: [{ position: 1, domain: 'www.w3.org', url: 'https://www.w3.org/TR/odrl-model/', title: 'ODRL Information Model 2.2', snippet: 'The Open Digital Rights Language is a policy expression language.' }, { position: 2, domain: 'old.example.com', url: 'https://old.example.com/odrl' }] },
  ai_cited: { rows: [{ domain: 'w3.org', answers: 1, of: 1, pages: [{ url: 'https://www.w3.org/TR/odrl-vocab/', title: 'ODRL Vocabulary' }] }, { domain: 'en.wikipedia.org', answers: 1, of: 1 }] },
  metrics: { monthly_searches: { value: 1049, source: 'DATAFORSEO_GET_KW_GOOGLE_ADS_KW_FOR_KW_LIVE', read_at: '2026-12-14' } },
  stages: { 'Unaware': null, 'Problem aware': 380, 'Solution aware': 1690, 'Product aware': 250, 'Most aware': 30 },
  awareness: { score: 2.97, stage: 'Solution aware', share: 0.72 },
  related: { source: 'x', read_at: '2026-12-14', rows: [{ query: '<script>alert(1)</script>', volume: 10, stage: 'Problem aware' }] },
  audience: { stand_in: 'A stand-in for SparkToro', panels: [{ label: 'LinkedIn posts and authors', source: 'GETANYAPI_LINKEDIN_SEARCH_POSTS_FULL', rows: [{ name: 'Posts on it', value: '64' }] },
    { label: 'LinkedIn pages, groups and people', source: 'scrape_linkedin_search_sales_nav_people', skipped: 'the day\'s LinkedIn limit was under half' }],
    not_available: ['Gender', 'Age'] } };
topics[49].last_run_at = new Date().toISOString();
topics[48].awareness = null;
topics[44].last_run = null; topics[44].awareness = null;
snapshot.changes_since = { previous: '2026-12-13', lines: ['Searches a month up from 1000 to 1049'] };
const history = [{ file: '2026-12-14.json', run_at: '2026-12-14T15:00:00Z', searches: 1049, difficulty: 30, awareness: 'Solution aware', changes: ['Searches a month up from 1000 to 1049'], actual_usd: 0.13 },
  { file: '2026-12-13.json', run_at: '2026-12-13T15:00:00Z', searches: 1000, difficulty: 30, awareness: 'Solution aware', changes: ['First run'], actual_usd: 0.13 }];
const state = { has_data: true, tab: 'topic', spend: { month: '2026-12', total_usd: 6.4, cap_usd: 25, left_usd: 18.6 }, topics,
  sites: [{ domain: 'stigviewer.com', keywords: ['stig viewer'], competitors: ['tenable.com'], latest: {},
    suggest: { keywords: { date: '2026-12-15', run_at: '2026-12-15T16:00:00Z', source: 'AHREFS_RETRIEVE_ORGANIC_KEYWORDS', note: 'Keywords this site ranks for in the United States.',
      rows: [{ value: 'disa stig', volume: 1800, position: 6, url: 'https://www.stigviewer.com/stigs', reason: 'ranks #6 now' }, { value: 'stig viewer', volume: 1000, reason: 'ranks #2 now' }, { value: 'disa stigs', volume: 1700, reason: 'ranks #6 now' }] } } },
    { domain: 'opencontrols.ai', keywords: [], competitors: [], latest: {}, suggest: { keywords: { date: '2026-12-15', run_at: '2026-12-15T16:00:00Z', source: 'DATAFORSEO_GET_KW_GOOGLE_ADS_KW_FOR_KW_LIVE', note: 'Google Ads ideas.', rows: [{ value: 'odrl', volume: 90, reason: 'Google Ads idea from your saved topics' }] } } }],
  selected: { slug: 'topic-49', name: 'topic 49', snapshot, runs: 2, file: '2026-12-14.json', latest: '2026-12-14.json', history } };
listeners.win.message({ source: parent, data: { jsonrpc: '2.0', method: 'ui/notifications/tool-result', params: { structuredContent: state } } });
const topicHtml = app.innerHTML;
const clickTarget = (act, v) => ({ dataset: { act, v }, tagName: 'BUTTON', closest: function () { return this; } });
listeners.doc.click({ target: clickTarget('tab', 'sites') });
const sitesHtml = app.innerHTML;
const tick = () => new Promise((r) => setImmediate(r));
const settle = async () => { for (let i = 0; i < 60; i++) await tick(); };
(async () => {
  // A check: one press calls run_site_check; the host says it failed, and the dashboard says so.
  reply = (m) => (m.method === 'tools/call' && m.params.name === 'run_site_check' ? { isError: true, content: [{ type: 'text', text: 'Composio said no' }] } : null);
  const beforeSend = posted.length;
  listeners.doc.click({ target: clickTarget('check', 'rank') });  // one press, no confirm step
  const askHtml = app.innerHTML;
  await tick(); await tick();
  const sent = posted.slice(beforeSend);
  const afterError = app.innerHTML;
  // At the cap a press sends nothing and says why.
  listeners.win.message({ source: parent, data: { jsonrpc: '2.0', method: 'ui/notifications/tool-result', params: { structuredContent: Object.assign({}, state, { tab: 'sites', spend: { month: '2026-12', total_usd: 25, cap_usd: 25, left_usd: 0 } }) } } });
  const beforeCap = posted.length;
  listeners.doc.click({ target: clickTarget('check', 'links') });
  await tick();
  const capHtml = app.innerHTML, capSent = posted.slice(beforeCap);
  // Folding My sites, then Research and Re-run with money left: each press runs at once.
  listeners.doc.click({ target: clickTarget('toggle-sites') });
  const foldedHtml = app.innerHTML;
  listeners.win.message({ source: parent, data: { jsonrpc: '2.0', method: 'ui/notifications/tool-result', params: { structuredContent: Object.assign({}, state, { tab: 'topic' }) } } });
  let release; const hold = new Promise((r) => (release = r));
  const polls = {};
  reply = (m) => {
    if (m.method !== 'tools/call') return null;
    const a = m.params.arguments;
    if (m.params.name === 'run_topic_research') return { content: [{ type: 'text', text: 'Started researching ' + a.topic + '.' }],
      structuredContent: Object.assign({}, state, { job: { id: 'job-' + a.topic, status: 'running' } }) };
    if (m.params.name === 'get_job') { polls[a.job] = (polls[a.job] || 0) + 1;
      if (a.job === 'job-topic 0') return polls[a.job] < 2 ? { isError: true, content: [{ type: 'text', text: 'Request timed out' }] }
        : { content: [{ type: 'text', text: 'Composio said no again' }], structuredContent: Object.assign({}, state, { job: { id: a.job, status: 'failed', message: 'Composio said no again' } }) };
      return polls[a.job] < 2 ? { content: [{ type: 'text', text: 'Still running.' }], structuredContent: { job: { id: a.job, status: 'running' } } }
        : { content: [{ type: 'text', text: 'Researched ' + a.job.slice(4) + ' for $0.23. SEO research: ...' }], structuredContent: Object.assign({}, state, { tab: 'topic', job: { id: a.job, status: 'done' } }) }; }
    return null; };
  const beforeRuns = posted.length, timersBefore = timers.length;
  listeners.doc.submit({ target: { dataset: { act: 'research' }, q: { value: 'policy as code' } }, preventDefault() {} });
  const busyHtml = app.innerHTML, runTimers = timers.slice(timersBefore);
  listeners.doc.submit({ target: { dataset: { act: 'research' }, q: { value: 'second press while busy' } }, preventDefault() {} });
  await settle();
  const doneHtml = app.innerHTML;
  listeners.doc.click({ target: clickTarget('pick', topics[0].name) });
  listeners.doc.click({ target: clickTarget('rerun') });
  await settle();
  const allCalls = posted.slice(beforeRuns).filter((m) => m.method === 'tools/call').map((m) => [m.params.name, m.params.arguments]);
  const runCalls = allCalls.filter((c) => c[0] !== 'get_job'), jobPolls = allCalls.filter((c) => c[0] === 'get_job').map((c) => c[1].job);
  const afterRunsHtml = app.innerHTML;
  // SEO-006: Update research re-runs the topic shown, says what changed; Past runs opens an older run.
  const beforeUpd = posted.length;
  listeners.doc.click({ target: clickTarget('update', 'topic 49') });
  const updBusyHtml = app.innerHTML;
  // Folding a section while the run goes leaves its progress where it was pressed (SEO-007 review F1).
  listeners.doc.click({ target: clickTarget('toggle-topics') });
  const updBusyFoldedHtml = app.innerHTML;
  listeners.doc.click({ target: clickTarget('toggle-topics') });
  // On another tab the update's progress shows at the top instead of under a hidden report.
  listeners.doc.click({ target: clickTarget('tab', 'sites') });
  const updOtherTabHtml = app.innerHTML;
  listeners.doc.click({ target: clickTarget('tab', 'topic') });
  await settle();
  const updCalls = posted.slice(beforeUpd).filter((m) => m.method === 'tools/call' && m.params.name !== 'get_job').map((m) => [m.params.name, m.params.arguments]);
  const afterUpdHtml = app.innerHTML;
  listeners.doc.click({ target: clickTarget('toggle-runs') });
  const runsHtml = app.innerHTML;
  const beforeOpen = posted.length;
  listeners.doc.click({ target: clickTarget('open-run', '2026-12-13.json') });
  await tick();
  const openCalls = posted.slice(beforeOpen).filter((m) => m.method === 'tools/call').map((m) => [m.params.name, m.params.arguments]);
  listeners.win.message({ source: parent, data: { jsonrpc: '2.0', method: 'ui/notifications/tool-result', params: { structuredContent: Object.assign({}, state, { selected: Object.assign({}, state.selected, { file: '2026-12-13.json' }) }) } } });
  const olderHtml = app.innerHTML;
  // SEO-008: links open through the host; a row's disclosure shows its page's details.
  const beforeLink = posted.length;
  listeners.doc.click({ target: clickTarget('open-link', 'https://www.w3.org/TR/odrl-model/') });
  const linkPosts = posted.slice(beforeLink).map((m) => [m.method, m.params]);
  listeners.doc.click({ target: clickTarget('toggle-row', 'rank:0') });
  listeners.doc.click({ target: clickTarget('toggle-row', 'rank:1') });
  listeners.doc.click({ target: clickTarget('toggle-row', 'cite:0') });
  const rowsHtml = app.innerHTML;
  // Site panel: checks ticked by default, run together; suggestions ticked and added.
  listeners.win.message({ source: parent, data: { jsonrpc: '2.0', method: 'ui/notifications/tool-result', params: { structuredContent: Object.assign({}, state, { tab: 'sites' }) } } });
  const panelHtml = app.innerHTML;
  const jobDone = (a) => ({ content: [{ type: 'text', text: a.check + ' check for stigviewer.com saved for $0.02.' }], structuredContent: Object.assign({}, state, { tab: 'sites', site: 'stigviewer.com', job: { id: 'chk-' + a.check, status: 'done' } }) });
  reply = (m) => {
    if (m.method !== 'tools/call') return null;
    const a = m.params.arguments;
    if (m.params.name === 'run_site_check') return { content: [{ type: 'text', text: 'Started.' }], structuredContent: Object.assign({}, state, { tab: 'sites', job: { id: 'chk-' + a.check, status: 'running' } }) };
    if (m.params.name === 'get_job' && a.job === 'chk-crawl') {   // the crawl outlasts the rank check (review F1)
      if (++crawlPolls < 3) return { content: [{ type: 'text', text: 'Still running.' }], structuredContent: { job: { id: a.job, status: 'running' } } };
      midChecksHtml = app.innerHTML;
      return { content: [{ type: 'text', text: 'boom' }], structuredContent: Object.assign({}, state, { tab: 'sites', job: { id: a.job, status: 'failed', message: 'crawl blew up' } }) }; }
    if (m.params.name === 'get_job') return jobDone({ check: a.job.slice(4) });
    if (m.params.name === 'suggest_for_site') return { content: [{ type: 'text', text: 'Started.' }], structuredContent: Object.assign({}, state, { tab: 'sites', job: { id: 'sug', status: 'running' } }) };
    if (m.params.name === 'save_site' || m.params.name === 'open_dashboard') return { content: [{ type: 'text', text: 'ok' }], structuredContent: Object.assign({}, state, { tab: 'sites' }) };
    return null; };
  let crawlPolls = 0, midChecksHtml = '';
  listeners.doc.click({ target: clickTarget('tick-check', 'links') });   // untick backlinks
  const tickedHtml = app.innerHTML;
  const beforeChecks = posted.length;
  listeners.doc.click({ target: clickTarget('run-checks') });
  await settle();
  const checkCalls = posted.slice(beforeChecks).filter((m) => m.method === 'tools/call').map((m) => [m.params.name, m.params.arguments]);
  const checksHtml = app.innerHTML;
  const beforeSug = posted.length;
  listeners.doc.click({ target: Object.assign(clickTarget('suggest', 'keywords'), { dataset: { act: 'suggest', f: 'keywords' } }) });
  await settle();
  listeners.doc.click({ target: Object.assign(clickTarget('tick-sugg', 'disa stig'), { dataset: { act: 'tick-sugg', f: 'keywords', v: 'disa stig' } }) });
  listeners.doc.click({ target: Object.assign(clickTarget('add-sugg', ''), { dataset: { act: 'add-sugg', f: 'keywords' } }) });
  await settle();
  const sugCalls = posted.slice(beforeSug).filter((m) => m.method === 'tools/call' && m.params.name !== 'get_job').map((m) => [m.params.name, m.params.arguments]);
  // Review F3: a pick left on one site isn't saved to another.
  listeners.doc.click({ target: Object.assign(clickTarget('tick-sugg', 'disa stigs'), { dataset: { act: 'tick-sugg', f: 'keywords', v: 'disa stigs' } }) });
  listeners.doc.click({ target: clickTarget('pick-site', 'opencontrols.ai') });
  listeners.doc.click({ target: Object.assign(clickTarget('tick-sugg', 'odrl'), { dataset: { act: 'tick-sugg', f: 'keywords', v: 'odrl' } }) });
  const beforeF3 = posted.length;
  listeners.doc.click({ target: Object.assign(clickTarget('add-sugg', ''), { dataset: { act: 'add-sugg', f: 'keywords' } }) });
  await settle();
  const f3Calls = posted.slice(beforeF3).filter((m) => m.method === 'tools/call').map((m) => [m.params.name, m.params.arguments]);
  console.log(JSON.stringify({ midChecksHtml, f3Calls, linkPosts, rowsHtml, panelHtml, tickedHtml, checkCalls, checksHtml, sugCalls, updOtherTabHtml, updBusyHtml, updBusyFoldedHtml, updCalls, afterUpdHtml, runsHtml, openCalls, olderHtml, jobPolls, runTimers: timers.slice(timersBefore), topicHtml, sitesHtml, askHtml, posted, sent, afterError, capHtml, capSent, foldedHtml, busyHtml, doneHtml, runCalls, afterRunsHtml }));
})();
"""


@unittest.skipIf(NODE is None, "node is not installed")
class DashboardTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with tempfile.NamedTemporaryFile("w", suffix=".js", delete=False) as f:
            f.write(DOM_HARNESS)
        r = subprocess.run([NODE, f.name, str(DASHBOARD)], capture_output=True, text=True, timeout=30)
        os.unlink(f.name)
        assert r.returncode == 0, r.stderr
        cls.out = json.loads(r.stdout)

    def test_topic_search_first_and_eight_rows(self):
        h = self.out["topicHtml"]
        self.assertLess(h.index("Research it"), h.index("My topics"))
        self.assertEqual(h.count('data-act="open-topic"'), 8)
        self.assertIn("Show 8 more", h)
        self.assertIn("Showing 8 of 50", h)
        for needle in ["Find a topic", "All groups", "Least aware first", 'aria-expanded="true"', "$6.40", "of $25.00"]:
            self.assertIn(needle, h, needle)

    def test_search_card_is_a_row_and_the_field_is_one_line_tall(self):
        # SEO-001.8 regression, seen in claude.ai on 2026-12-14: .card's column direction overrode .row on the search
        # form, so the field's 320px flex basis became its height and it filled the card.
        css = DASHBOARD.read_text().split("<style>", 1)[1].split("</style>", 1)[0]
        rule = lambda sel: (re.search(re.escape(sel) + r"\s*\{([^}]*)\}", css) or [None, ""])[1]
        self.assertIn("flex-direction: row", rule(".card.row"))
        self.assertNotIn("flex:", rule(".big"))
        self.assertIn('class="card strong row" data-act="research"', DASHBOARD.read_text())
        self.assertNotIn("flex:1 1 320px;display:flex;flex-direction:column", DASHBOARD.read_text())
        self.assertIn("overflow-wrap: anywhere", rule(".src"))
        self.assertIn('class="small muted src">Source:', DASHBOARD.read_text())

    def test_report_awareness_stages_and_audience(self):
        h = self.out["topicHtml"]
        for needle in ["Overall awareness", "Solution aware", "3.0 of 5", "72% of searches", "Not searchable", "Not available without a clickstream panel",
                       "LinkedIn posts and authors", "Source: GETANYAPI_LINKEDIN_SEARCH_POSTS_FULL", "Skipped:"]:
            self.assertIn(needle, h, needle)
        self.assertNotIn("<script>alert(1)</script>", h)
        self.assertIn("&lt;script&gt;", h)

    def test_sites_tab_and_one_press_runs(self):
        h = self.out["sitesHtml"]
        for needle in ["My sites", "stigviewer.com", "Add a site", "Keywords to track", "Competitors to compare", "Check rankings", "Check backlinks", "Crawl site"]:
            self.assertIn(needle, h, needle)
        self.assertNotIn("Send to Claude", self.out["askHtml"], "a run button runs; there is no second button")
        self.assertNotIn("Projects repo", h)
        self.assertIn('data-act="toggle-sites" aria-expanded="true"', h)
        self.assertIn("2 saved", h)
        for name in ["topics.json", "sites.json", "Projects repo"]:
            self.assertNotIn(name, h, name)
            self.assertNotIn(name, self.out["topicHtml"], name)

    def test_my_sites_folds(self):
        f = self.out["foldedHtml"]
        self.assertIn('data-act="toggle-sites" aria-expanded="false"', f)
        self.assertNotIn("Add a site", f)
        self.assertNotIn('data-act="remove-site"', f)

    def test_research_and_rerun_call_the_server_on_one_press(self):
        # SEO-004: a press calls the server's own tool; one run at a time; no chat message, ever.
        self.assertEqual(self.out["runCalls"], [["run_topic_research", {"topic": "policy as code"}], ["run_topic_research", {"topic": "topic 0"}]])
        self.assertIn("Researching “policy as code”", self.out["busyHtml"])
        self.assertIn('class="spin"', self.out["busyHtml"])
        self.assertIn("Researched policy as code for $0.23.", self.out["doneHtml"])
        # SEO-005: a run starts a job and the page polls it every 4 s; no request waits more than 30 s.
        self.assertEqual(self.out["jobPolls"], ["job-policy as code", "job-policy as code", "job-topic 0", "job-topic 0"])
        self.assertIn(4000, self.out["runTimers"])
        # SEO-005 review F1/F3: a poll that errors is retried (the page stays busy), and a failed job shows its error.
        self.assertIn("Composio said no again", self.out["afterRunsHtml"])
        self.assertIn('role="alert"', self.out["afterRunsHtml"])
        self.assertNotIn('class="spin"', self.out["afterRunsHtml"])
        self.assertLessEqual(max(self.out["runTimers"]), 30000)
        self.assertNotIn("Send to Claude", self.out["afterRunsHtml"])

    def test_no_chat_message_anywhere(self):
        self.assertEqual([m for m in self.out["posted"] if m.get("method") == "ui/message"], [])
        self.assertNotIn("ui/message", DASHBOARD.read_text())

    def test_at_the_cap_a_press_sends_nothing_and_says_why(self):
        self.assertIn("would pass this month’s $25 cap", self.out["capHtml"])
        self.assertEqual([m for m in self.out["capSent"] if m.get("method") in ("ui/message", "tools/call")], [])

    def test_check_calls_run_site_check(self):
        calls = [m["params"] for m in self.out["sent"] if m.get("method") == "tools/call"]
        self.assertEqual(calls, [{"name": "run_site_check", "arguments": {"domain": "stigviewer.com", "check": "rank"}}])
        self.assertIn("Check rankings for stigviewer.com", self.out["askHtml"])

    def test_failed_run_says_so(self):
        h = self.out["afterError"]
        self.assertIn("Composio said no", h)
        self.assertIn('role="alert"', h)
        self.assertNotIn('class="spin"', h)

    def test_last_run_time_and_awareness_wording(self):
        # SEO-006 criterion 2: a run made today says so, with its time; a run topic without searches to grade says that.
        h = self.out["topicHtml"]
        self.assertRegex(h, r"Today, \d{1,2}:\d{2}")
        self.assertIn("No searches to grade", h)
        self.assertIn(">Not run<", h)
        self.assertNotIn(">not run<", h)

    def test_update_research_and_what_changed(self):
        self.assertIn('data-act="update" data-v="topic 49"', self.out["topicHtml"])
        self.assertIn("Update research · about $0.30", self.out["topicHtml"])
        self.assertEqual(self.out["updCalls"], [["run_topic_research", {"topic": "topic 49"}]])
        # The status line itself carries what changed (the report's own "Since your … run" box says it differently).
        self.assertIn('role="status">Researched topic 49 for $0.23. SEO research: ... Against the run of 2026-12-13: Searches a month up from 1000 to 1049.</div>', self.out["afterUpdHtml"])

    def test_past_runs_open_an_older_run(self):
        self.assertIn("Past runs", self.out["topicHtml"])
        self.assertIn('data-act="toggle-runs" aria-expanded="false"', self.out["topicHtml"])
        r = self.out["runsHtml"]
        self.assertIn('data-act="open-run" data-v="2026-12-13.json"', r)
        self.assertIn("First run", r)
        self.assertEqual(self.out["openCalls"], [["open_dashboard", {"topic": "topic 49", "run": "2026-12-13.json", "tab": "topic"}]])
        self.assertIn("an older run", self.out["olderHtml"])
        self.assertIn('data-act="open-run" data-v=""', self.out["olderHtml"])

    def test_update_shows_progress_and_result_in_the_report(self):
        # SEO-007: feedback shows where Update research was pressed, not at the top of the page.
        b = self.out["updBusyHtml"]
        head = b.index('<h2 style="font-size:22px">topic 49')
        self.assertGreater(b.index("Updating “topic 49”"), head)
        self.assertNotIn('class="spin"', b[:b.index("My topics")])
        self.assertIn('data-act="update" data-v="topic 49" disabled', b)
        self.assertIn("Updating…", b[head:])
        f = self.out["updBusyFoldedHtml"]
        self.assertGreater(f.index("Updating “topic 49”"), f.index('<h2 style="font-size:22px">topic 49'))
        self.assertIn('data-act="update" data-v="topic 49" disabled', f)
        o = self.out["updOtherTabHtml"]
        self.assertIn("Updating “topic 49”", o)
        self.assertLess(o.index("Updating “topic 49”"), o.index("<div class=\"split\">"), "shown at the top while the report is hidden")
        self.assertEqual(o.count('class="spin"'), 1)
        a = self.out["afterUpdHtml"]
        self.assertGreater(a.index("Against the run of 2026-12-13"), a.index('<h2 style="font-size:22px">topic 49'))
        self.assertNotIn('role="status"', a[:a.index("My topics")])

    def test_site_check_shows_progress_and_error_in_the_site_panel(self):
        b, e = self.out["askHtml"], self.out["afterError"]
        self.assertGreater(b.index('class="spin"'), b.index("Keywords to track"))
        self.assertGreater(e.index("Composio said no"), e.index("Keywords to track"))
        self.assertNotIn("Composio said no", e[:e.index("My sites")])

    def test_links_open_through_the_host_and_rows_disclose_details(self):
        self.assertEqual(self.out["linkPosts"], [["ui/open-link", {"url": "https://www.w3.org/TR/odrl-model/"}]])
        h = self.out["rowsHtml"]
        self.assertIn('data-act="open-link" data-v="https://www.w3.org/TR/odrl-model/"', h)
        self.assertIn('data-act="open-link" data-v="https://en.wikipedia.org"', h, "an older citation links to its domain")
        for needle in ["ODRL Information Model 2.2", "The Open Digital Rights Language is a policy expression language.", "ODRL Vocabulary", 'data-act="toggle-row" data-v="rank:0" aria-expanded="true"']:
            self.assertIn(needle, h, needle)
        self.assertIn("link only", h, "an older run's row says it has no title or snippet")

    def test_checks_are_ticked_and_run_together(self):
        p = self.out["panelHtml"]
        for k in ["rank", "links", "crawl"]:
            self.assertIn(f'data-act="tick-check" data-v="{k}" checked', p)
        self.assertIn("Run checked · about $0.10", p)
        self.assertIn("Run checked · about $0.07", self.out["tickedHtml"])
        calls = self.out["checkCalls"]
        starts = [c for c in calls if c[0] == "run_site_check"]
        self.assertEqual(starts, [["run_site_check", {"domain": "stigviewer.com", "check": "rank"}], ["run_site_check", {"domain": "stigviewer.com", "check": "crawl"}]])
        self.assertLess(max(calls.index(s) for s in starts), min(i for i, c in enumerate(calls) if c[0] == "get_job"), "both start before any is polled")
        h = self.out["checksHtml"]
        self.assertIn("rank check for stigviewer.com saved for $0.02.", h)
        self.assertIn("crawl blew up", h)
        # Review F1: the rank check's result shows while the crawl still runs.
        mid = self.out["midChecksHtml"]
        self.assertIn("rank check for stigviewer.com saved for $0.02.", mid)
        self.assertIn("running…", mid)
        # Review F2: once all have settled the dashboard is read fresh, not taken from whichever check answered last.
        self.assertEqual(calls[-1], ["open_dashboard", {"tab": "sites"}])

    def test_suggestions_are_ticked_and_added(self):
        p = self.out["panelHtml"]
        self.assertIn('data-act="suggest" data-f="keywords"', p); self.assertIn("Suggest · about $0.15", p)
        self.assertIn('data-act="suggest" data-f="competitors"', p); self.assertIn("Suggest · about $0.02", p)
        self.assertIn('data-act="tick-sugg" data-f="keywords" data-v="disa stig"', p)
        self.assertNotIn('data-v="stig viewer" data-act="tick-sugg"', p)
        self.assertNotIn('data-act="tick-sugg" data-f="keywords" data-v="stig viewer"', p, "a tracked keyword isn't offered")
        self.assertIn("ranks #6 now", p)
        self.assertEqual(self.out["sugCalls"][0], ["suggest_for_site", {"domain": "stigviewer.com", "kind": "keywords"}])
        self.assertIn(["save_site", {"action": "add_keyword", "domain": "stigviewer.com", "value": "disa stig"}], self.out["sugCalls"])
        self.assertEqual(self.out["f3Calls"], [["save_site", {"action": "add_keyword", "domain": "opencontrols.ai", "value": "odrl"}], ["open_dashboard", {"tab": "sites"}]], "review F3")

    def test_no_black_blocks(self):
        css = DASHBOARD.read_text().split("<style>", 1)[1].split("</style>", 1)[0]
        for bg in re.findall(r"background(?:-color)?:\s*([^;]+);", css):
            self.assertNotRegex(bg.strip().lower(), r"^(#000|#000000|#111|#1c1c1c|black|var\(--ink\))", bg)


if __name__ == "__main__":
    unittest.main(verbosity=2)
