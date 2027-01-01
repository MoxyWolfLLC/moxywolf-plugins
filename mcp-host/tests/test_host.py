#!/usr/bin/env python3
"""STO-002 criteria 1 to 5, in process: the shared host's app list, its loader, its endpoint and its Vercel settings.

Node runs mcp-host/api/mcp.mjs and mcp-host/apps.mjs as a child process from the repository root. No server is
started and nothing reaches the network: the child gets PATH and nothing else, so no token, key or Supabase
setting exists for the code to read. Every check names what it examined.
"""
import hashlib
import json
import os
import re
import shutil
import subprocess
import unittest
from pathlib import Path

HOST = Path(__file__).resolve().parents[1]
REPO = HOST.parent
SEO_SERVER = REPO / "plugins" / "seo-research" / "server"
NODE = shutil.which("node")
DASHBOARD_URI = "ui://seo-research/dashboard"
CANVAS_URI = "ui://storify/canvas.html"  # the fixed address, a second name for the same page
# The address the tool names carries the first 12 hex characters of the SHA-256 of the page, so it changes with the page.
CANVAS_ADDRESS = "ui://storify/canvas-" + hashlib.sha256((REPO / "plugins" / "storify" / "app" / "canvas.html").read_bytes()).hexdigest()[:12] + ".html"
APP_MIME = "text/html;profile=mcp-app"

# seo-research's tools/list on the base (origin/main where the goal branch opened): each name and input schema,
# in the order the server lists them. Held here as literals so a tool the host drops, renames or reshapes fails.
BASE_TOOLS = json.loads(r"""
{
  "open_dashboard": {
    "type": "object",
    "properties": {
      "topic": {
        "type": "string",
        "description": "Topic to show first"
      },
      "run": {
        "type": "string",
        "description": "One saved run of that topic, by file name (as in selected.history); the newest without it"
      },
      "tab": {
        "type": "string",
        "enum": [
          "topic",
          "sites"
        ]
      }
    },
    "additionalProperties": false
  },
  "get_snapshots": {
    "type": "object",
    "properties": {
      "kind": {
        "type": "string",
        "enum": [
          "topics",
          "topic",
          "audience",
          "sites",
          "site"
        ]
      },
      "name": {
        "type": "string"
      },
      "check": {
        "type": "string",
        "enum": [
          "rank",
          "links",
          "gap",
          "crawl",
          "ai"
        ]
      },
      "limit": {
        "type": "integer",
        "minimum": 1,
        "maximum": 20
      }
    },
    "required": [
      "kind"
    ],
    "additionalProperties": false
  },
  "get_spend": {
    "type": "object",
    "properties": {
      "month": {
        "type": "string",
        "pattern": "^\\d{4}-\\d{2}$"
      }
    },
    "additionalProperties": false
  },
  "log_spend": {
    "type": "object",
    "properties": {
      "skill": {
        "type": "string"
      },
      "target": {
        "type": "string"
      },
      "estimated_usd": {
        "type": "number"
      },
      "actual_usd": {
        "type": "number"
      },
      "calls": {
        "type": "array",
        "items": {
          "type": "object",
          "properties": {
            "slug": {
              "type": "string"
            },
            "count": {
              "type": "integer"
            },
            "usd": {
              "type": "number"
            }
          },
          "required": [
            "slug"
          ]
        }
      }
    },
    "required": [
      "skill",
      "target",
      "estimated_usd"
    ],
    "additionalProperties": false
  },
  "save_topic": {
    "type": "object",
    "properties": {
      "action": {
        "type": "string",
        "enum": [
          "add",
          "remove",
          "group"
        ]
      },
      "name": {
        "type": "string"
      },
      "group": {
        "type": "string"
      }
    },
    "required": [
      "action",
      "name"
    ],
    "additionalProperties": false
  },
  "save_site": {
    "type": "object",
    "properties": {
      "action": {
        "type": "string",
        "enum": [
          "add",
          "remove",
          "add_keyword",
          "remove_keyword",
          "add_competitor",
          "remove_competitor",
          "add_prompt",
          "remove_prompt"
        ]
      },
      "domain": {
        "type": "string"
      },
      "value": {
        "type": "string"
      }
    },
    "required": [
      "action",
      "domain"
    ],
    "additionalProperties": false
  },
  "run_topic_research": {
    "type": "object",
    "properties": {
      "topic": {
        "type": "string"
      }
    },
    "required": [
      "topic"
    ],
    "additionalProperties": false
  },
  "run_site_check": {
    "type": "object",
    "properties": {
      "domain": {
        "type": "string"
      },
      "check": {
        "type": "string",
        "enum": [
          "rank",
          "links",
          "crawl"
        ]
      }
    },
    "required": [
      "domain",
      "check"
    ],
    "additionalProperties": false
  },
  "get_job": {
    "type": "object",
    "properties": {
      "job": {
        "type": "string"
      }
    },
    "required": [
      "job"
    ],
    "additionalProperties": false
  },
  "suggest_for_site": {
    "type": "object",
    "properties": {
      "domain": {
        "type": "string"
      },
      "kind": {
        "type": "string",
        "enum": [
          "keywords",
          "competitors"
        ]
      }
    },
    "required": [
      "domain",
      "kind"
    ],
    "additionalProperties": false
  },
  "save_snapshot": {
    "type": "object",
    "properties": {
      "path": {
        "type": "string"
      },
      "data": {
        "type": "object"
      }
    },
    "required": [
      "path",
      "data"
    ],
    "additionalProperties": false
  }
}
""")

CANVAS = {
    "mode": "workshop",
    "title": "A writer's evidence-honest story",
    "beats": {
        "S": {"text": "A writer needs a usable draft.", "evidence": "current"},
        "T": {"text": "A trial explores a shorter review.", "evidence": "pilot"},
        "O": {"text": "Source collection is planned.", "evidence": "planned"},
        "R": {"text": "A missed caveat could mislead.", "evidence": "hypothetical"},
        "I": {"text": "The proposed benefit lacks proof.", "evidence": "none"},
        "FY": {"text": "The writer retains the caveat.", "evidence": "current"},
    },
}

JS = r"""
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { pathToFileURL } from "node:url";
import handler, { mcpResponse, tokenOk } from "./mcp-host/api/mcp.mjs";
import { apps, loadApps } from "./mcp-host/apps.mjs";
import { call as canvasCall } from "./plugins/storify/app/canvas.mjs";

let input = "";
for await (const chunk of process.stdin) input += chunk;
const CANVAS = JSON.parse(input);
const out = {};
const rpc = async (method, params, store = null, runner = null, defer = null) =>
  mcpResponse({ jsonrpc: "2.0", id: 1, method, params }, store, runner, defer);
const message = async (fn) => { try { await fn(); return null; } catch (e) { return e.message; } };
// A stand-in that throws the moment anything is read from it or it is called.
const boom = (what) => new Proxy(() => {}, {
  get(_, key) { throw new Error(`${what} was used (${String(key)})`); },
  apply() { throw new Error(`${what} was called`); },
});

// apps.mjs and the listed modules.
out.apps = apps;
out.modules = [];
for (const app of apps) {
  const mod = await import(pathToFileURL(path.resolve(app.path)).href);
  out.modules.push({
    name: app.name, tools: Array.isArray(mod.tools) ? mod.tools.map((t) => t.name) : null, call: typeof mod.call,
    resources: Array.isArray(mod.resources) ? mod.resources.map((r) => ({ uri: r.uri, mimeType: r.mimeType, chars: typeof r.text === "string" ? r.text.length : -1 })) : null,
  });
}
const joined = await loadApps();
out.joined = {
  tools: joined.tools.map((t) => t.name), resources: joined.resources.map((r) => r.uri), call: typeof joined.call,
  unknown: await joined.call("no_such_tool", {}, { store: boom("the store"), runner: boom("the runner"), defer: boom("defer") }),
};

// loadApps refuses duplicates, naming both apps. The fixtures are throwaway modules in a temporary folder.
const dir = fs.mkdtempSync(path.join(os.tmpdir(), "mcp-host-test-"));
const fixture = (file, tools, resources, withCall = true) => {
  const p = path.join(dir, file);
  fs.writeFileSync(p, `export const tools = ${JSON.stringify(tools)};\nexport const resources = ${JSON.stringify(resources)};\n` + (withCall ? "export const call = (name) => ({ content: [{ type: 'text', text: name }] });\n" : ""));
  return p;
};
const a = fixture("a.mjs", [{ name: "same_tool" }], [{ uri: "ui://a/page" }]);
const b = fixture("b.mjs", [{ name: "same_tool" }], [{ uri: "ui://b/page" }]);
const c = fixture("c.mjs", [{ name: "other_tool" }], [{ uri: "ui://a/page" }]);
const d = fixture("d.mjs", [{ name: "lonely_tool" }], [], false);
out.dupTool = await message(() => loadApps([{ name: "first-app", path: a }, { name: "second-app", path: b }]));
out.dupResource = await message(() => loadApps([{ name: "first-app", path: a }, { name: "third-app", path: c }]));
out.dupReal = await message(() => loadApps([...apps, { name: "storify-again", path: "plugins/storify/app/canvas.mjs" }]));
out.noCall = await message(() => loadApps([{ name: "fourth-app", path: d }]));
const distinct = await loadApps([{ name: "first-app", path: a }, { name: "fifth-app", path: fixture("e.mjs", [{ name: "e_tool" }], [{ uri: "ui://e/page" }]) }]);
out.distinct = [distinct.tools.map((t) => t.name), (await distinct.call("e_tool", {}, {})).content[0].text];
fs.rmSync(dir, { recursive: true, force: true });

// mcpResponse: the JSON-RPC shapes.
out.list = await rpc("tools/list");
out.init = await rpc("initialize", { protocolVersion: "2025-03-26" });
out.initOther = (await rpc("initialize", { protocolVersion: "1999-01-01" })).json.result.protocolVersion;
out.ping = await rpc("ping");
out.note = await mcpResponse({ jsonrpc: "2.0", method: "notifications/initialized" }, null);
out.resourceList = await rpc("resources/list");
out.templates = await rpc("resources/templates/list");
out.read = {};
// Every address resources/list names is read, besides the three named here.
for (const uri of new Set(["ui://seo-research/dashboard", "ui://storify/canvas.html", "ui://nobody/page", ...out.resourceList.json.result.resources.map((r) => r.uri)])) out.read[uri] = await rpc("resources/read", { uri });
out.method = await rpc("no/such/method");
out.batch = await mcpResponse([{ jsonrpc: "2.0", id: 7, method: "ping" }, { jsonrpc: "2.0", method: "notifications/initialized" }, { jsonrpc: "2.0", id: 8, method: "tools/list" }], null);

// The story canvas through mcpResponse, with a store, a runner and a defer that throw on any use.
out.canvas = await rpc("tools/call", { name: "open_story_canvas", arguments: CANVAS }, boom("the store"), boom("the runner"), boom("defer"));
out.canvasDirect = canvasCall("open_story_canvas", CANVAS);
out.canvasQuick = await rpc("tools/call", { name: "open_story_canvas", arguments: { ...CANVAS, mode: "quick" } }, boom("the store"), boom("the runner"), boom("defer"));
out.unknown = await rpc("tools/call", { name: "no_such_tool", arguments: {} }, boom("the store"), boom("the runner"), boom("defer"));

// seo-research's tools through the host: the store, the runner and defer reach the app that owns the tool.
const mem = new Map();
const same = (x, y) => JSON.stringify(x ?? null) === JSON.stringify(y ?? null);
const store = { all: async () => new Map(mem), insert: async (p, body) => (mem.has(p) ? false : (mem.set(p, body), true)),
  cas: async (p, expect, body) => (same(mem.get(p), expect) ? (mem.set(p, body), true) : false) };
const tool = async (name, args, runner = null, defer = null) => (await rpc("tools/call", { name, arguments: args }, store, runner, defer)).json.result;
await tool("log_spend", { skill: "topic-research", target: "ODRL", estimated_usd: 0.57 });
const dash = await tool("open_dashboard", {});
out.seo = {
  dashboard: [dash.content[0].text.split(" spent in ")[0], dash._meta.ui.resourceUri, !!dash.isError],
  spendRows: [...mem.keys()].filter((k) => k.startsWith("spend/")).length,
  badArgs: await tool("get_snapshots", { kind: "nonsense" }),
  noRunner: await tool("run_topic_research", { topic: "drone fly zone" }),
};
const ran = [];
const runner = { topic: async (t) => { ran.push(t); return { snapshot: { schema: "seo-research/topic/1", topic: t, run_at: "2026-12-15T00:00:00Z", run_by: "dashboard" }, usd: 0.23, calls: [] }; } };
const run = await tool("run_topic_research", { topic: "drone fly zone" }, runner);
out.seo.ran = [[...ran], !!run.isError, [...mem.keys()].filter((k) => k.startsWith("topics/drone-fly-zone/")).length];
const deferred = [];
const started = await tool("run_topic_research", { topic: "second topic" }, runner, (p) => deferred.push(p));
await Promise.all(deferred);
out.seo.deferred = [deferred.length, !!started.isError, typeof started.structuredContent?.job, ran.includes("second topic")];

// The default handler, with stand-in req and res. A body that is read is recorded.
const res = () => { const r = { code: 0, headers: {}, status(code) { r.code = code; return r; }, setHeader(k, v) { r.headers[k] = v; return r; }, end() { r.ended = true; return r; }, json(body) { r.body = body; return r; } }; return r; };
const req = (query, body, method = "POST") => { const q = { method, query, bodyRead: false }; Object.defineProperty(q, "body", { get() { q.bodyRead = true; return body; } }); return q; };
const canvasCallMsg = { jsonrpc: "2.0", id: 1, method: "tools/call", params: { name: "open_story_canvas", arguments: CANVAS } };
const knock = async (query, body, method) => { const q = req(query, body, method), r = res(); await handler(q, r); return { code: r.code, body: r.body ?? null, bodyRead: q.bodyRead, allow: r.headers.Allow ?? null }; };
const RIGHT = "right-token-0123456789";
process.env.SEO_RESEARCH_TOKEN = RIGHT;
out.refused = [];
for (const query of [{ token: "wrong-token-0123456789" }, { token: "right" }, { token: "" }, { token: ["right-token-0123456789"] }, {}, undefined]) {
  for (const body of [canvasCallMsg, { jsonrpc: "2.0", id: 1, method: "tools/list" }, { jsonrpc: "2.0", id: 1, method: "tools/call", params: { name: "open_dashboard", arguments: {} } }]) out.refused.push(await knock(query, body));
}
out.refusedGet = await knock({ token: "wrong-token-0123456789" }, undefined, "GET");
out.get = await knock({ token: RIGHT }, undefined, "GET");
out.badJson = await knock({ token: RIGHT }, "{not json");
out.handlerNote = await knock({ token: RIGHT }, { jsonrpc: "2.0", method: "notifications/initialized" });
out.handlerList = await knock({ token: RIGHT }, JSON.stringify({ jsonrpc: "2.0", id: 1, method: "tools/list" }));
// No Supabase setting exists in this process, so a handler that built a store for the canvas would throw here.
out.handlerCanvas = await knock({ token: RIGHT }, canvasCallMsg);
out.handlerDashboard = await knock({ token: RIGHT }, { jsonrpc: "2.0", id: 1, method: "tools/call", params: { name: "open_dashboard", arguments: {} } });
delete process.env.SEO_RESEARCH_TOKEN;
out.unset = [await knock({ token: RIGHT }, canvasCallMsg), await knock({ token: "" }, canvasCallMsg)];
out.tokenOk = [tokenOk("a", "a"), tokenOk("a", "b"), tokenOk(undefined, "a"), tokenOk("", ""), tokenOk("a", undefined), tokenOk("ab", "a")];
process.stdout.write(JSON.stringify(out));
"""


def text_of(result):
    return [item.get("text") for item in result.get("content", [])]


class HostTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not NODE:
            raise AssertionError("node is not on PATH")
        # PATH only: no token, key or Supabase setting exists for the host to read.
        run = subprocess.run([NODE, "--input-type=module", "-e", JS], cwd=REPO, input=json.dumps(CANVAS), capture_output=True,
                             text=True, timeout=120, env={"PATH": os.environ.get("PATH", "")})
        if run.returncode != 0:
            raise AssertionError(f"the host did not load in Node (exit {run.returncode}):\n{run.stderr}")
        cls.o = json.loads(run.stdout)
        stdio = subprocess.run([NODE, str(SEO_SERVER / "index.mjs")], input=json.dumps({"jsonrpc": "2.0", "id": 1, "method": "tools/list"}) + "\n",
                               capture_output=True, text=True, timeout=60, env={"PATH": os.environ.get("PATH", "")})
        if stdio.returncode != 0:
            raise AssertionError(f"seo-research's own server did not answer (exit {stdio.returncode}):\n{stdio.stderr}")
        cls.seo_alone = json.loads(stdio.stdout)["result"]["tools"]
        print(f"examined {len(cls.o)} host answers and {len(cls.seo_alone)} tools from seo-research's own server")

    # ---- the folder (criterion 1) ----

    def test_host_folder_holds_its_files(self):
        for rel in ["api/mcp.mjs", "apps.mjs", "vercel.json", "package.json", "tests/test_host.py", "tests/check_host_deployed.py"]:
            self.assertTrue((HOST / rel).is_file(), rel)

    def test_package_has_no_dependencies(self):
        pkg = json.loads((HOST / "package.json").read_text())
        self.assertEqual(pkg["dependencies"], {})
        self.assertEqual(pkg["type"], "module")
        for key in ["devDependencies", "optionalDependencies", "peerDependencies", "scripts"]:
            self.assertNotIn(key, pkg)
        self.assertFalse((HOST / "node_modules").exists())
        self.assertFalse((HOST / "package-lock.json").exists())

    def test_vercel_json_keeps_the_rewrite_and_the_duration(self):
        mine = json.loads((HOST / "vercel.json").read_text())
        self.assertEqual(mine["rewrites"], [{"source": "/mcp/:token", "destination": "/api/mcp?token=:token"}])
        self.assertEqual(list(mine["functions"]), ["api/mcp.mjs"])
        self.assertEqual(mine["functions"]["api/mcp.mjs"]["maxDuration"], 300)

    def test_the_function_carries_both_apps(self):
        """The modules by import, the pages by includeFiles: each path in the list is imported by the entry point."""
        entry = (HOST / "api" / "mcp.mjs").read_text()
        for app in self.o["apps"]:
            self.assertIn(f'import "../../{app["path"]}";', entry, app["name"])
        include = json.loads((HOST / "vercel.json").read_text())["functions"]["api/mcp.mjs"]["includeFiles"]
        # Vercel resolves the pattern from the repository root, not from mcp-host/: a path starting ../ brings in no file.
        self.assertEqual(include, "plugins/{seo-research/server/dashboard.html,storify/app/canvas.html}")
        for page in ["plugins/seo-research/server/dashboard.html", "plugins/storify/app/canvas.html"]:
            self.assertTrue((REPO / page).is_file(), page)

    def test_seo_research_old_entry_point_is_gone(self):
        """Criterion 6: after the switch held, the host is the one hosted entry point in the repository."""
        for rel in ["index.mjs", "app.mjs"]:
            self.assertTrue((SEO_SERVER / rel).is_file(), rel)
        for rel in ["vercel.json", "api"]:
            self.assertFalse((SEO_SERVER / rel).exists(), rel)
        tracked = subprocess.run(["git", "-C", str(REPO), "ls-files", "--", "*vercel.json", "*/api/mcp.mjs"], capture_output=True, text=True, check=True)
        self.assertEqual(sorted(tracked.stdout.split()), ["mcp-host/api/mcp.mjs", "mcp-host/vercel.json"])

    # ---- apps.mjs, loadApps() and the listed modules (criterion 3) ----

    def test_apps_lists_two_apps_by_name_and_path(self):
        self.assertEqual(self.o["apps"], [
            {"name": "seo-research", "path": "plugins/seo-research/server/app.mjs"},
            {"name": "storify", "path": "plugins/storify/app/canvas.mjs"},
        ])
        for app in self.o["apps"]:
            self.assertTrue((REPO / app["path"]).is_file(), app["path"])

    def test_each_listed_module_exports_tools_resources_and_call(self):
        modules = {m["name"]: m for m in self.o["modules"]}
        self.assertEqual(list(modules), ["seo-research", "storify"])
        for name, mod in modules.items():
            with self.subTest(app=name):
                self.assertIsInstance(mod["tools"], list)
                self.assertIsInstance(mod["resources"], list)
                self.assertEqual(mod["call"], "function")
                for resource in mod["resources"]:
                    self.assertEqual(resource["mimeType"], APP_MIME)
                    self.assertGreater(resource["chars"], 1000)
        self.assertEqual(modules["seo-research"]["tools"], list(BASE_TOOLS))
        self.assertEqual([r["uri"] for r in modules["seo-research"]["resources"]], [DASHBOARD_URI])
        self.assertEqual(modules["storify"]["tools"], ["open_story_canvas"])
        self.assertEqual([r["uri"] for r in modules["storify"]["resources"]], [CANVAS_ADDRESS, CANVAS_URI])

    def test_seo_research_module_is_thin_and_changes_no_tool(self):
        app = (SEO_SERVER / "app.mjs").read_text()
        self.assertIn('from "./index.mjs"', app)
        self.assertLess(len(app.splitlines()), 40)
        for bad in ["fetch(", "process.env", "inputSchema"]:
            self.assertNotIn(bad, app, bad)
        # What the host lists for seo-research is, whole, what seo-research's own server lists: name, description,
        # schema and _meta.
        self.assertEqual(self.o["list"]["json"]["result"]["tools"][:len(self.seo_alone)], self.seo_alone)

    def test_load_apps_joins_tools_resources_and_one_call(self):
        joined = self.o["joined"]
        self.assertEqual(joined["tools"], [*BASE_TOOLS, "open_story_canvas"])
        self.assertEqual(joined["resources"], [DASHBOARD_URI, CANVAS_ADDRESS, CANVAS_URI])
        self.assertEqual(joined["call"], "function")
        self.assertEqual(self.o["distinct"], [["same_tool", "e_tool"], "e_tool"])

    def test_load_apps_call_names_a_tool_no_app_owns(self):
        unknown = self.o["joined"]["unknown"]
        self.assertIs(unknown["isError"], True)
        self.assertEqual(unknown["content"], [{"type": "text", "text": "unknown tool no_such_tool"}])

    def test_two_tools_with_one_name_refuse_and_name_both_apps(self):
        message = self.o["dupTool"]
        self.assertIsInstance(message, str, "loadApps did not throw")
        for part in ["first-app", "second-app", "same_tool"]:
            self.assertIn(part, message)
        real = self.o["dupReal"]
        self.assertIsInstance(real, str, "loadApps did not throw")
        for part in ['"storify"', '"storify-again"']:
            self.assertIn(part, real)

    def test_two_resources_with_one_uri_refuse_and_name_both_apps(self):
        message = self.o["dupResource"]
        self.assertIsInstance(message, str, "loadApps did not throw")
        for part in ["first-app", "third-app", "ui://a/page"]:
            self.assertIn(part, message)

    def test_a_module_without_the_three_exports_is_refused(self):
        self.assertIsInstance(self.o["noCall"], str, "loadApps did not throw")
        self.assertIn("fourth-app", self.o["noCall"])

    # ---- mcpResponse (criteria 2 to 4) ----

    def test_tools_list_is_the_base_eleven_plus_the_story_canvas(self):
        answer = self.o["list"]
        self.assertEqual(answer["status"], 200)
        self.assertEqual({k: answer["json"][k] for k in ["jsonrpc", "id"]}, {"jsonrpc": "2.0", "id": 1})
        tools = answer["json"]["result"]["tools"]
        self.assertEqual(len(BASE_TOOLS), 11)
        self.assertEqual(len(tools), 12)
        self.assertEqual([t["name"] for t in tools], [*BASE_TOOLS, "open_story_canvas"])
        for tool in tools[:11]:
            with self.subTest(tool=tool["name"]):
                self.assertEqual(tool["inputSchema"], BASE_TOOLS[tool["name"]])
        dashboard = tools[0]
        self.assertEqual(dashboard["name"], "open_dashboard")
        self.assertEqual(dashboard["_meta"]["ui"]["resourceUri"], DASHBOARD_URI)
        self.assertEqual(tools[11]["_meta"]["ui"]["resourceUri"], CANVAS_ADDRESS)

    def test_resources_read_serves_both_pages_as_mcp_apps(self):
        canvas = REPO / "plugins" / "storify" / "app" / "canvas.html"
        # The story canvas is served at the address the tool names and at the fixed address, the same page at both.
        pages = {DASHBOARD_URI: SEO_SERVER / "dashboard.html", CANVAS_ADDRESS: canvas, CANVAS_URI: canvas}
        for uri, page in pages.items():
            with self.subTest(uri=uri):
                answer = self.o["read"][uri]
                self.assertEqual(answer["status"], 200)
                contents = answer["json"]["result"]["contents"]
                self.assertEqual(len(contents), 1)
                self.assertEqual(contents[0]["uri"], uri)
                self.assertEqual(contents[0]["mimeType"], APP_MIME)
                self.assertEqual(contents[0]["text"], page.read_text(encoding="utf-8"))
        # The dashboard's entry is the one seo-research's own server gives, key for key.
        self.assertEqual(sorted(self.o["read"][DASHBOARD_URI]["json"]["result"]["contents"][0]), ["_meta", "mimeType", "text", "uri"])
        self.assertEqual(self.o["read"][DASHBOARD_URI]["json"]["result"]["contents"][0]["_meta"], {"ui": {"prefersBorder": False}})

    def test_resources_read_of_any_other_uri_is_error_32002(self):
        answer = self.o["read"]["ui://nobody/page"]
        self.assertEqual(answer["status"], 200)
        self.assertNotIn("result", answer["json"])
        self.assertEqual(answer["json"]["error"], {"code": -32002, "message": "unknown resource ui://nobody/page"})

    def test_resources_list_names_both_and_templates_are_empty(self):
        listed = self.o["resourceList"]["json"]["result"]["resources"]
        self.assertEqual([(r["uri"], r["mimeType"]) for r in listed], [(DASHBOARD_URI, APP_MIME), (CANVAS_ADDRESS, APP_MIME), (CANVAS_URI, APP_MIME)])
        self.assertEqual(listed[0], {"uri": DASHBOARD_URI, "name": "SEO research dashboard", "mimeType": APP_MIME})
        for entry in listed:
            self.assertTrue(entry["name"])
            self.assertNotIn("text", entry)
        self.assertEqual(self.o["templates"]["json"]["result"], {"resourceTemplates": []})

    def test_initialize_ping_notification_batch_and_unknown_method(self):
        init = self.o["init"]["json"]["result"]
        self.assertEqual(init["protocolVersion"], "2025-03-26")
        self.assertEqual(self.o["initOther"], "2025-06-18")
        self.assertEqual(init["capabilities"], {"tools": {"listChanged": False}, "resources": {"listChanged": False}})
        self.assertEqual(sorted(init["serverInfo"]), ["commit", "name", "version"])
        self.assertIsNone(init["serverInfo"]["commit"])
        self.assertIn("run_topic_research and run_site_check are paid", init["instructions"])
        self.assertEqual(self.o["ping"], {"status": 200, "json": {"jsonrpc": "2.0", "id": 1, "result": {}}})
        self.assertEqual(self.o["note"], {"status": 202, "json": None})
        self.assertEqual(self.o["method"]["json"]["error"], {"code": -32601, "message": "method not found: no/such/method"})
        batch = self.o["batch"]
        self.assertEqual(batch["status"], 200)
        self.assertEqual([m["id"] for m in batch["json"]], [7, 8])
        self.assertEqual(len(batch["json"][1]["result"]["tools"]), 12)

    def test_unknown_tool_gets_the_base_wording(self):
        answer = self.o["unknown"]
        self.assertEqual(answer["status"], 200)
        result = answer["json"]["result"]
        self.assertIs(result["isError"], True)
        self.assertEqual(result["content"], [{"type": "text", "text": "unknown tool no_such_tool"}])

    def test_story_canvas_call_reaches_no_store_and_no_runner(self):
        answer = self.o["canvas"]
        self.assertEqual(answer["status"], 200)
        result = answer["json"]["result"]
        self.assertFalse(result.get("isError", False), result)
        self.assertEqual(result, self.o["canvasDirect"])
        self.assertEqual(result["structuredContent"], CANVAS)
        self.assertEqual(result["_meta"]["ui"]["resourceUri"], CANVAS_ADDRESS)
        self.assertEqual(len(result["content"]), 1)
        self.assertEqual(result["content"][0]["type"], "text")
        self.assertTrue(result["content"][0]["text"].strip())
        # An invalid call is the canvas module's own refusal, again with nothing else touched.
        refused = self.o["canvasQuick"]["json"]["result"]
        self.assertIs(refused["isError"], True)
        self.assertRegex(text_of(refused)[0], r"\bmode\b")
        self.assertNotIn("was used", text_of(refused)[0])

    def test_story_canvas_module_reads_no_environment(self):
        module = (REPO / "plugins" / "storify" / "app" / "canvas.mjs").read_text()
        for bad in ["process.env", "fetch(", "writeFile", "node:http", "node:net", "child_process"]:
            self.assertNotIn(bad, module, bad)

    def test_seo_research_tools_get_the_store_the_runner_and_defer(self):
        seo = self.o["seo"]
        self.assertEqual(seo["dashboard"], ["SEO research: $0.57 of $25", DASHBOARD_URI, False])
        self.assertEqual(seo["spendRows"], 1)
        self.assertIs(seo["badArgs"]["isError"], True)
        self.assertNotIn("server error", text_of(seo["badArgs"])[0])
        self.assertEqual(text_of(seo["noRunner"]), ["Research runs on the hosted SEO Research server, not this local copy."])
        self.assertEqual(seo["ran"], [["drone fly zone"], False, 1])
        # With defer the call answers at once with a job, and the run itself goes to defer.
        self.assertEqual(seo["deferred"], [1, False, "object", True])

    def test_mcp_response_keeps_its_hands_off_the_store(self):
        entry = (HOST / "api" / "mcp.mjs").read_text()
        body = entry.split("async function handle(", 1)[1].split("export default", 1)[0]
        for bad in ["store.", "runner.", "defer(", "process.env.SEO", "process.env.SUPABASE", "process.env.COMPOSIO"]:
            self.assertNotIn(bad, body, bad)
        self.assertEqual(set(re.findall(r"env\.([A-Z_]+)", entry)), {"SEO_RESEARCH_TOKEN", "VERCEL_GIT_COMMIT_SHA"})
        self.assertNotIn("fetch(", entry)
        self.assertNotIn("fetch(", (HOST / "apps.mjs").read_text())
        self.assertNotIn("process.env", (HOST / "apps.mjs").read_text())

    # ---- tokenOk and the handler (criteria 4 and 5) ----

    def test_token_ok_keeps_its_meaning(self):
        self.assertEqual(self.o["tokenOk"], [True, False, False, False, False, False])

    def test_wrong_or_missing_token_is_404_before_the_body_is_read(self):
        refused = self.o["refused"]
        self.assertEqual(len(refused), 18)
        for knock in [*refused, *self.o["unset"], self.o["refusedGet"]]:
            self.assertEqual(knock, {"code": 404, "body": None, "bodyRead": False, "allow": None})

    def test_right_token_is_answered_in_the_same_style(self):
        self.assertEqual(self.o["get"], {"code": 405, "body": None, "bodyRead": False, "allow": "POST"})
        self.assertEqual(self.o["badJson"]["code"], 400)
        self.assertEqual(self.o["badJson"]["body"], {"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": "parse error"}})
        self.assertEqual(self.o["handlerNote"]["code"], 202)
        self.assertIsNone(self.o["handlerNote"]["body"])
        self.assertEqual(self.o["handlerList"]["code"], 200)
        self.assertEqual(len(self.o["handlerList"]["body"]["result"]["tools"]), 12)

    def test_handler_serves_the_story_canvas_with_no_store_setting(self):
        canvas = self.o["handlerCanvas"]
        self.assertEqual(canvas["code"], 200)
        self.assertTrue(canvas["bodyRead"])
        self.assertEqual(canvas["body"]["result"], self.o["canvasDirect"])
        # A seo-research tool on the same handler does reach for its store, and says so when none is set up.
        dashboard = self.o["handlerDashboard"]["body"]["result"]
        self.assertIs(dashboard["isError"], True)
        self.assertIn("SUPABASE_URL", text_of(dashboard)[0])

    # ---- the deployed check exists and is not a suite (criterion 7's script) ----

    def test_deployed_check_reads_the_address_and_prints_no_secret(self):
        script = (HOST / "tests" / "check_host_deployed.py").read_text()
        self.assertIn('os.environ.get("SEO_RESEARCH_URL")', script)
        for part in ["open_story_canvas", DASHBOARD_URI, CANVAS_URI, "/mcp/"]:
            self.assertIn(part, script)
        self.assertNotIn("--selftest", script)
        self.assertFalse(Path(HOST / "tests" / "check_host_deployed.py").name.startswith("test_"))
        # With no address it stops at once, exit 1, naming the step and no address.
        run = subprocess.run(["python3", str(HOST / "tests" / "check_host_deployed.py")], capture_output=True, text=True, timeout=30,
                             env={"PATH": os.environ.get("PATH", "")})
        self.assertEqual(run.returncode, 1)
        self.assertIn("SEO_RESEARCH_URL", run.stderr)
        secret = "https://example.invalid/not-the-form/s3cr3t-token-0123456789"
        run = subprocess.run(["python3", str(HOST / "tests" / "check_host_deployed.py")], capture_output=True, text=True, timeout=30,
                             env={"PATH": os.environ.get("PATH", ""), "SEO_RESEARCH_URL": secret})
        self.assertEqual(run.returncode, 1)
        for leak in [secret, "s3cr3t-token-0123456789", "example.invalid"]:
            self.assertNotIn(leak, run.stdout + run.stderr)

    def test_deployed_check_fails_the_step_and_raises_nothing_on_any_answer(self):
        # The child replaces urlopen, so nothing reaches the network. Each answer is given at each of the four calls.
        stub = r'''
import hashlib, json, runpy, sys, urllib.error, urllib.request
HASHED = "ui://storify/canvas-" + hashlib.sha256(b"<html></html>").hexdigest()[:12] + ".html"
at, body, calls = int(sys.argv[2]), sys.argv[3], []
class Reply:
    status = 200
    def __init__(self, text): self.text = text
    def read(self): return self.text.encode()
    def __enter__(self): return self
    def __exit__(self, *a): return False
def urlopen(req, timeout=None):
    msg = json.loads(req.data.decode())
    calls.append(msg)
    if len(calls) - 1 == at:
        if body == "no route": raise urllib.error.URLError("no route")
        if body == "time-out": raise TimeoutError()
        return Reply(body)
    if msg["method"] == "tools/list":
        return Reply(json.dumps({"result": {"tools": [{"name": "open_story_canvas", "_meta": {"ui": {"resourceUri": HASHED}}}]}}))
    entry = {"uri": msg["params"]["uri"], "mimeType": "text/html;profile=mcp-app", "text": "<html></html>"}
    return Reply(json.dumps({"result": {"contents": [entry]}}))
urllib.request.urlopen = urlopen
runpy.run_path(sys.argv[1], run_name="__main__")
'''
        script = str(HOST / "tests" / "check_host_deployed.py")
        env = {"PATH": os.environ.get("PATH", ""), "SEO_RESEARCH_URL": "https://host.invalid/mcp/s3cr3t-token-0123456789"}

        def check(at, body):
            return subprocess.run(["python3", "-c", stub, script, str(at), body], capture_output=True, text=True, timeout=30, env=env)

        good = check(-1, "")
        self.assertEqual((good.returncode, good.stderr), (0, ""), "the stand-in's own good answers pass every step")
        bodies = ["null", "[]", '"text"', "5", "true", "{}", '{"result":null}', '{"result":[]}', '{"result":"text"}',
                  '{"result":5}', '{"result":{"tools":null,"contents":null}}', '{"result":{"tools":{},"contents":{}}}',
                  '{"result":{"tools":[null,"open_story_canvas",5],"contents":[null]}}', '{"result":{"contents":["<html>"]}}',
                  '{"result":{"contents":[[]]}}', "not json", "", "no route", "time-out"]
        for at, step in enumerate(["tools/list shows open_story_canvas", f"resources/read {DASHBOARD_URI}", f"resources/read {CANVAS_URI}",
                                   "resources/read the address open_story_canvas names"]):
            for body in bodies:
                with self.subTest(step=step, answer=body):
                    run = check(at, body)
                    self.assertEqual(run.returncode, 1)
                    self.assertNotIn("Traceback", run.stdout + run.stderr)
                    lines = run.stderr.strip().splitlines()
                    self.assertEqual(len(lines), 1, run.stderr)
                    self.assertTrue(lines[0].startswith(f"FAIL {step}"), lines[0])
                    for leak in ["s3cr3t-token-0123456789", "host.invalid"]:
                        self.assertNotIn(leak, run.stdout + run.stderr)

    def test_deployed_check_reads_the_address_the_tool_names(self):
        # The page must be readable at the address open_story_canvas names, be the page the fixed address returns,
        # and the address must carry that page's hash. The child replaces urlopen, so nothing reaches the network.
        stub = r'''
import hashlib, json, runpy, sys, urllib.request
PAGE = "<html></html>"
HASHED = "ui://storify/canvas-" + hashlib.sha256(PAGE.encode()).hexdigest()[:12] + ".html"
case = sys.argv[2]
class Reply:
    status = 200
    def __init__(self, text): self.text = text
    def read(self): return self.text.encode()
    def __enter__(self): return self
    def __exit__(self, *a): return False
def urlopen(req, timeout=None):
    msg = json.loads(req.data.decode())
    if msg["method"] == "tools/list":
        tool = {"name": "open_story_canvas"}
        if case == "fixed": tool["_meta"] = {"ui": {"resourceUri": "ui://storify/canvas.html"}}
        elif case != "unnamed": tool["_meta"] = {"ui": {"resourceUri": HASHED}}
        return Reply(json.dumps({"result": {"tools": [tool]}}))
    uri = msg["params"]["uri"]
    if uri == HASHED and case == "unknown":
        return Reply(json.dumps({"error": {"code": -32002, "message": "unknown resource"}}))
    text = "<html>an older page</html>" if uri == HASHED and case == "differs" else PAGE
    return Reply(json.dumps({"result": {"contents": [{"uri": uri, "mimeType": "text/html;profile=mcp-app", "text": text}]}}))
urllib.request.urlopen = urlopen
runpy.run_path(sys.argv[1], run_name="__main__")
'''
        script = str(HOST / "tests" / "check_host_deployed.py")
        env = {"PATH": os.environ.get("PATH", ""), "SEO_RESEARCH_URL": "https://host.invalid/mcp/s3cr3t-token-0123456789"}
        step = "resources/read the address open_story_canvas names"

        def check(case):
            return subprocess.run(["python3", "-c", stub, script, case], capture_output=True, text=True, timeout=30, env=env)

        good = check("good")
        self.assertEqual((good.returncode, good.stderr), (0, ""))
        self.assertIn(f"PASS {step}", good.stdout)
        # unnamed: the tool names no address. fixed: it names the fixed address, which carries no hash.
        # unknown: the host can't read the address. differs: the address returns another page than the fixed one.
        for case in ["unnamed", "fixed", "unknown", "differs"]:
            with self.subTest(case=case):
                run = check(case)
                self.assertEqual(run.returncode, 1)
                self.assertNotIn("Traceback", run.stdout + run.stderr)
                lines = run.stderr.strip().splitlines()
                self.assertEqual(len(lines), 1, run.stderr)
                self.assertTrue(lines[0].startswith(f"FAIL {step}"), lines[0])
                for leak in ["s3cr3t-token-0123456789", "host.invalid"]:
                    self.assertNotIn(leak, run.stdout + run.stderr)

    def test_deployed_check_names_the_address_step_for_a_host_it_cannot_parse(self):
        # The address is checked before any call, so a host that can't be parsed fails the address step, not tools/list.
        script = str(HOST / "tests" / "check_host_deployed.py")
        for address in ["https://[broken/mcp/s3cr3t-token-0123456789", "https://[::1/mcp/s3cr3t-token-0123456789",
                        "https://:443/mcp/s3cr3t-token-0123456789"]:
            with self.subTest(address=address):
                run = subprocess.run(["python3", script], capture_output=True, text=True, timeout=30,
                                     env={"PATH": os.environ.get("PATH", ""), "SEO_RESEARCH_URL": address})
                self.assertEqual(run.returncode, 1)
                self.assertNotIn("Traceback", run.stdout + run.stderr)
                lines = run.stderr.strip().splitlines()
                self.assertEqual(len(lines), 1, run.stderr)
                self.assertTrue(lines[0].startswith("FAIL read the address"), lines[0])
                self.assertNotIn("s3cr3t-token-0123456789", run.stdout + run.stderr)

    def test_deployed_check_wants_every_tool_listed_before_the_switch(self):
        # HOST_TOOLS_BEFORE names the tools the address listed before the switch; one that is gone fails its own step.
        stub = r'''
import hashlib, json, runpy, sys, urllib.request
HASHED = "ui://storify/canvas-" + hashlib.sha256(b"<html></html>").hexdigest()[:12] + ".html"
class Reply:
    status = 200
    def __init__(self, text): self.text = text
    def read(self): return self.text.encode()
    def __enter__(self): return self
    def __exit__(self, *a): return False
def urlopen(req, timeout=None):
    msg = json.loads(req.data.decode())
    if msg["method"] == "tools/list":
        return Reply(json.dumps({"result": {"tools": [{"name": "open_story_canvas", "_meta": {"ui": {"resourceUri": HASHED}}}, {"name": "open_dashboard"}]}}))
    entry = {"uri": msg["params"]["uri"], "mimeType": "text/html;profile=mcp-app", "text": "<html></html>"}
    return Reply(json.dumps({"result": {"contents": [entry]}}))
urllib.request.urlopen = urlopen
runpy.run_path(sys.argv[1], run_name="__main__")
'''
        script = str(HOST / "tests" / "check_host_deployed.py")

        def check(before):
            env = {"PATH": os.environ.get("PATH", ""), "SEO_RESEARCH_URL": "https://host.invalid/mcp/s3cr3t-token-0123456789"}
            if before is not None:
                env["HOST_TOOLS_BEFORE"] = before
            return subprocess.run(["python3", "-c", stub, script], capture_output=True, text=True, timeout=30, env=env)

        for before in [None, "", "open_dashboard", " open_dashboard , open_story_canvas "]:
            with self.subTest(before=before):
                run = check(before)
                self.assertEqual((run.returncode, run.stderr), (0, ""))
        gone = check("open_dashboard,get_spend,save_topic")
        self.assertEqual(gone.returncode, 1)
        self.assertNotIn("Traceback", gone.stdout + gone.stderr)
        lines = gone.stderr.strip().splitlines()
        self.assertEqual(len(lines), 1, gone.stderr)
        self.assertTrue(lines[0].startswith("FAIL tools/list keeps every tool listed before the switch"), lines[0])
        self.assertIn("get_spend", lines[0]); self.assertIn("save_topic", lines[0]); self.assertNotIn("open_dashboard", lines[0])


if __name__ == "__main__":
    unittest.main()
