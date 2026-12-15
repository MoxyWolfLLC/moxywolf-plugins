#!/usr/bin/env python3
"""SEO-001 and SEO-002: the seo-research plugin's files, its server (stdio over a folder, and hosted), and its dashboard.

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

    def test_initialize_and_seven_tools(self):
        tools = self.s.call("tools/list")["result"]["tools"]
        self.assertEqual(sorted(t["name"] for t in tools), sorted(["open_dashboard", "get_snapshots", "get_spend", "log_spend", "save_topic", "save_site", "save_snapshot"]))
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
import handler, { tokenOk, mcpResponse } from "../server/api/mcp.mjs";
import { supabaseStore } from "../server/store-supabase.mjs";
const out = {};
// The hosted path over a memory store: the same handle() the connector reaches.
const mem = new Map();
const same = (a, b) => JSON.stringify(a ?? null) === JSON.stringify(b ?? null);
const store = { all: async () => new Map(mem), insert: async (p, b) => (mem.has(p) ? false : (mem.set(p, b), true)),
  cas: async (p, e, b) => (same(mem.get(p), e) ? (mem.set(p, b), true) : false) };
const init = await mcpResponse({ jsonrpc: "2.0", id: 1, method: "initialize", params: { protocolVersion: "2025-06-18" } }, store);
out.init = [init.status, init.json.result.serverInfo.version, init.json.result.serverInfo.commit];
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
        self.assertEqual(o["init"], [200, "0.2.0", None])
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
        print(f"examined {len(o)} hosted checks")

    def test_only_the_store_reaches_the_network(self):
        code = (PLUGIN / "server" / "store-supabase.mjs").read_text()
        self.assertEqual(set(re.findall(r"env\.([A-Z_]+)", code)), {"SUPABASE_URL", "SUPABASE_PUBLISHABLE_KEY"})
        api = (PLUGIN / "server" / "api" / "mcp.mjs").read_text()
        self.assertEqual(set(re.findall(r"env\.([A-Z_]+)", api)), {"SEO_RESEARCH_TOKEN", "VERCEL_GIT_COMMIT_SHA"})
        self.assertNotIn("fetch(", api)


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
                    "server/api/mcp.mjs", "server/store-supabase.mjs", "server/vercel.json"]:
            self.assertTrue((PLUGIN / rel).is_file(), rel)
        self.assertFalse((PLUGIN / ".mcp.json").exists(), "SEO-002: the plugin starts no server of its own")
        vj = json.loads((PLUGIN / "server" / "vercel.json").read_text())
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
const parent = { postMessage: (m) => posted.push(m) };
const win = { parent, addEventListener: (t, f) => (listeners.win[t] = f) };
const doc = { getElementById: () => app, addEventListener: (t, f) => (listeners.doc[t] = f), querySelector: () => null,
  documentElement: { scrollWidth: 800, scrollHeight: 2000 } };
vm.runInNewContext(script, { window: win, document: doc, setTimeout: () => 0, Date, Math, JSON, Number, String, Set, Map, Promise, console });
const groups = ['Data rights', 'STIG', 'Frameworks'];
const topics = Array.from({ length: 50 }, (_, i) => ({ name: 'topic ' + i, slug: 'topic-' + i, group: groups[i % 3], last_run: '2026-12-1' + (i % 9),
  monthly_searches: 1000 + i, change_pct: i - 25, awareness: { score: 2 + (i % 30) / 10, stage: 'Solution aware', share: 0.5 } }));
const snapshot = { topic: 'topic 49', run_at: '2026-12-14T00:00:00Z', location: 'Worldwide',
  metrics: { monthly_searches: { value: 1049, source: 'DATAFORSEO_GET_KW_GOOGLE_ADS_KW_FOR_KW_LIVE', read_at: '2026-12-14' } },
  stages: { 'Unaware': null, 'Problem aware': 380, 'Solution aware': 1690, 'Product aware': 250, 'Most aware': 30 },
  awareness: { score: 2.97, stage: 'Solution aware', share: 0.72 },
  related: { source: 'x', read_at: '2026-12-14', rows: [{ query: '<script>alert(1)</script>', volume: 10, stage: 'Problem aware' }] },
  audience: { stand_in: 'A stand-in for SparkToro', panels: [{ label: 'LinkedIn posts and authors', source: 'GETANYAPI_LINKEDIN_SEARCH_POSTS_FULL', rows: [{ name: 'Posts on it', value: '64' }] },
    { label: 'LinkedIn pages, groups and people', source: 'scrape_linkedin_search_sales_nav_people', skipped: 'the day\'s LinkedIn limit was under half' }],
    not_available: ['Gender', 'Age'] } };
const state = { has_data: true, tab: 'topic', spend: { month: '2026-12', total_usd: 6.4, cap_usd: 25, left_usd: 18.6 }, topics,
  sites: [{ domain: 'stigviewer.com', keywords: ['stig viewer'], competitors: ['tenable.com'], latest: {} }],
  selected: { slug: 'topic-49', name: 'topic 49', snapshot, runs: 1 } };
listeners.win.message({ source: parent, data: { jsonrpc: '2.0', method: 'ui/notifications/tool-result', params: { structuredContent: state } } });
const topicHtml = app.innerHTML;
const clickTarget = (act, v) => ({ dataset: { act, v }, tagName: 'BUTTON', closest: function () { return this; } });
listeners.doc.click({ target: clickTarget('tab', 'sites') });
const sitesHtml = app.innerHTML;
const beforeSend = posted.length;
listeners.doc.click({ target: clickTarget('check', 'rank') });  // one press, no confirm step
const askHtml = app.innerHTML;
setImmediate(() => {
  const sent = posted.slice(beforeSend);
  const msg = sent.find((m) => m.method === 'ui/message');
  if (msg) listeners.win.message({ source: parent, data: { jsonrpc: '2.0', id: msg.id, result: { isError: true } } });
  setImmediate(() => {
    const afterError = app.innerHTML;
    // At the cap a press sends nothing and says why.
    listeners.win.message({ source: parent, data: { jsonrpc: '2.0', method: 'ui/notifications/tool-result', params: { structuredContent: Object.assign({}, state, { tab: 'sites', spend: { month: '2026-12', total_usd: 25, cap_usd: 25, left_usd: 0 } }) } } });
    const beforeCap = posted.length;
    listeners.doc.click({ target: clickTarget('check', 'links') });
    setImmediate(() => {
      const capHtml = app.innerHTML, capSent = posted.slice(beforeCap);
      // Folding My sites, then Research and Re-run with money left: each press sends at once.
      listeners.doc.click({ target: clickTarget('toggle-sites') });
      const foldedHtml = app.innerHTML;
      listeners.win.message({ source: parent, data: { jsonrpc: '2.0', method: 'ui/notifications/tool-result', params: { structuredContent: Object.assign({}, state, { tab: 'topic' }) } } });
      const beforeRuns = posted.length;
      listeners.doc.submit({ target: { dataset: { act: 'research' }, q: { value: 'policy as code' } }, preventDefault() {} });
      listeners.doc.click({ target: clickTarget('pick', topics[0].name) });
      listeners.doc.click({ target: clickTarget('rerun') });
      setImmediate(() => {
        const runSent = posted.slice(beforeRuns).filter((m) => m.method === 'ui/message').map((m) => JSON.stringify(m.params));
        console.log(JSON.stringify({ topicHtml, sitesHtml, askHtml, posted, sent, afterError, capHtml, capSent, foldedHtml, runSent, afterRunsHtml: app.innerHTML }));
      });
    });
  });
});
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
        self.assertIn("1 saved", h)
        for name in ["topics.json", "sites.json", "Projects repo"]:
            self.assertNotIn(name, h, name)
            self.assertNotIn(name, self.out["topicHtml"], name)

    def test_my_sites_folds(self):
        f = self.out["foldedHtml"]
        self.assertIn('data-act="toggle-sites" aria-expanded="false"', f)
        self.assertNotIn("Add a site", f)
        self.assertNotIn('data-act="remove-site"', f)

    def test_research_and_rerun_send_on_one_press(self):
        runs = self.out["runSent"]
        self.assertEqual(len(runs), 2, runs)
        self.assertIn("topic-research for", runs[0]); self.assertIn("policy as code", runs[0])
        self.assertIn("again for", runs[1])
        self.assertNotIn("Send to Claude", self.out["afterRunsHtml"])

    def test_at_the_cap_a_press_sends_nothing_and_says_why(self):
        self.assertIn("would pass this month’s $25 cap", self.out["capHtml"])
        self.assertEqual([m for m in self.out["capSent"] if m.get("method") == "ui/message"], [])

    def test_send_names_skill_target_and_cost(self):
        msgs = [m for m in self.out["sent"] if m.get("method") == "ui/message"]
        self.assertEqual(len(msgs), 1, self.out["sent"])
        text = json.dumps(msgs[0]["params"])
        for needle in ["rank-watch", "stigviewer.com", "$0.02"]:
            self.assertIn(needle, text, needle)
        self.assertEqual([m for m in self.out["sent"] if m.get("method") == "tools/call"], [])

    def test_rejected_message_offers_copy_instead_of_success(self):
        h = self.out["afterError"]
        self.assertIn("Copy this into the chat", h)
        self.assertNotIn("Sent to Claude:", h)

    def test_no_black_blocks(self):
        css = DASHBOARD.read_text().split("<style>", 1)[1].split("</style>", 1)[0]
        for bg in re.findall(r"background(?:-color)?:\s*([^;]+);", css):
            self.assertNotRegex(bg.strip().lower(), r"^(#000|#000000|#111|#1c1c1c|black|var\(--ink\))", bg)


if __name__ == "__main__":
    unittest.main(verbosity=2)
