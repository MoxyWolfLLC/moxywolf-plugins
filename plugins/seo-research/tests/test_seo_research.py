#!/usr/bin/env python3
"""SEO-001: the seo-research plugin's files, its server and its dashboard.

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

    def test_initialize_and_six_tools(self):
        tools = self.s.call("tools/list")["result"]["tools"]
        self.assertEqual(sorted(t["name"] for t in tools), sorted(["open_dashboard", "get_snapshots", "get_spend", "log_spend", "save_topic", "save_site"]))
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
        for rel in ["README.md", "references/prices.md", "references/sources.md", "references/snapshots.md", ".mcp.json", "server/package.json", "server/package-lock.json"]:
            self.assertTrue((PLUGIN / rel).is_file(), rel)
        mcp = json.loads((PLUGIN / ".mcp.json").read_text())["mcpServers"]["seo-research"]
        self.assertEqual(mcp["command"], "node")
        self.assertTrue(mcp["args"][0].endswith("server/index.mjs"))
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

    def test_server_makes_no_network_calls(self):
        code = SERVER.read_text()
        imports = re.findall(r"""^\s*import\s+[^;]*?from\s+["']([^"']+)["']""", code, re.M)
        self.assertEqual(sorted(set(imports)), ["node:fs", "node:os", "node:path", "node:url"])
        for bad in ["fetch(", "require(", "import(", "XMLHttpRequest", "WebSocket", "child_process", "node:http", "node:net"]:
            self.assertNotIn(bad, code, bad)
        envs = set(re.findall(r"env\.([A-Z_]+)", code))
        self.assertEqual(envs, {"SEO_RESEARCH_DATA", "HOME"})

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
        self.assertEqual(e["daily-briefings"]["version"], "0.3.3")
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
const state = { data_dir: '/tmp/x', tab: 'topic', spend: { month: '2026-12', total_usd: 6.4, cap_usd: 25, left_usd: 18.6 }, topics,
  sites: [{ domain: 'stigviewer.com', keywords: ['stig viewer'], competitors: ['tenable.com'], latest: {} }],
  selected: { slug: 'topic-49', name: 'topic 49', snapshot, runs: 1 } };
listeners.win.message({ source: parent, data: { jsonrpc: '2.0', method: 'ui/notifications/tool-result', params: { structuredContent: state } } });
const topicHtml = app.innerHTML;
const clickTarget = (act, v) => ({ dataset: { act, v }, tagName: 'BUTTON', closest: function () { return this; } });
listeners.doc.click({ target: clickTarget('tab', 'sites') });
const sitesHtml = app.innerHTML;
listeners.doc.click({ target: clickTarget('check', 'rank') });
const askHtml = app.innerHTML;
const beforeSend = posted.length;
listeners.doc.click({ target: clickTarget('confirm') });
setImmediate(() => {
  const sent = posted.slice(beforeSend);
  const msg = sent.find((m) => m.method === 'ui/message');
  if (msg) listeners.win.message({ source: parent, data: { jsonrpc: '2.0', id: msg.id, result: { isError: true } } });
  setImmediate(() => {
    const afterError = app.innerHTML;
    console.log(JSON.stringify({ topicHtml, sitesHtml, askHtml, posted, sent, afterError }));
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

    def test_report_awareness_stages_and_audience(self):
        h = self.out["topicHtml"]
        for needle in ["Overall awareness", "Solution aware", "3.0 of 5", "72% of searches", "Not searchable", "Not available without a clickstream panel",
                       "LinkedIn posts and authors", "Source: GETANYAPI_LINKEDIN_SEARCH_POSTS_FULL", "Skipped:"]:
            self.assertIn(needle, h, needle)
        self.assertNotIn("<script>alert(1)</script>", h)
        self.assertIn("&lt;script&gt;", h)

    def test_sites_tab_and_run_asks_first(self):
        h = self.out["sitesHtml"]
        for needle in ["My sites", "stigviewer.com", "Add a site", "Keywords to track", "Competitors to compare", "Check rankings", "Check backlinks", "Crawl site"]:
            self.assertIn(needle, h, needle)
        a = self.out["askHtml"]
        self.assertIn("Check rankings for stigviewer.com for about $0.02?", a)
        self.assertIn("Send to Claude", a)
        sent_tools = [m for m in self.out["posted"] if m.get("method") == "tools/call"]
        self.assertEqual(sent_tools, [], "a Run press calls no tool before the yes")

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
