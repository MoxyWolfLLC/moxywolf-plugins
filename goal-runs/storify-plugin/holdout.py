"""Black-box holdouts for the STORIFY plan.

Existing SEO protocol smoke checks passed. The complete revised holdout module
has not been executed.
"""

import copy
import json
import os
import re
import subprocess
import sys
import tempfile
import unittest


BEATS = ("S", "T", "O", "R", "I", "FY")
CANVAS_URI = "ui://storify/canvas.html"
SEO_URI = "ui://seo-research/dashboard"
MIME = "text/html;profile=mcp-app"

CONTRACT_CHECKS = {
    "test_manifest",
    "test_command_and_skill",
    "test_sources",
    "test_ninth_reel_and_reframe",
    "test_tenth_reel_movement",
    "test_wider_archive_sources",
    "test_operational_technique_pack",
    "test_new_behavioral_fixtures",
    "test_no_external_runtime_dependencies",
    "test_scenarios_and_canvas",
}

# Frozen from the base server's public tools/list response.
SEO_SCHEMAS = json.loads(r"""
{
  "open_dashboard": {
    "type": "object",
    "properties": {
      "topic": {"type": "string", "description": "Topic to show first"},
      "run": {
        "type": "string",
        "description": "One saved run of that topic, by file name (as in selected.history); the newest without it"
      },
      "tab": {"type": "string", "enum": ["topic", "sites"]}
    },
    "additionalProperties": false
  },
  "get_snapshots": {
    "type": "object",
    "properties": {
      "kind": {"type": "string", "enum": ["topics", "topic", "audience", "sites", "site"]},
      "name": {"type": "string"},
      "check": {"type": "string", "enum": ["rank", "links", "gap", "crawl", "ai"]},
      "limit": {"type": "integer", "minimum": 1, "maximum": 20}
    },
    "required": ["kind"],
    "additionalProperties": false
  },
  "get_spend": {
    "type": "object",
    "properties": {"month": {"type": "string", "pattern": "^\\d{4}-\\d{2}$"}},
    "additionalProperties": false
  },
  "log_spend": {
    "type": "object",
    "properties": {
      "skill": {"type": "string"},
      "target": {"type": "string"},
      "estimated_usd": {"type": "number"},
      "actual_usd": {"type": "number"},
      "calls": {
        "type": "array",
        "items": {
          "type": "object",
          "properties": {
            "slug": {"type": "string"},
            "count": {"type": "integer"},
            "usd": {"type": "number"}
          },
          "required": ["slug"]
        }
      }
    },
    "required": ["skill", "target", "estimated_usd"],
    "additionalProperties": false
  },
  "save_topic": {
    "type": "object",
    "properties": {
      "action": {"type": "string", "enum": ["add", "remove", "group"]},
      "name": {"type": "string"},
      "group": {"type": "string"}
    },
    "required": ["action", "name"],
    "additionalProperties": false
  },
  "save_site": {
    "type": "object",
    "properties": {
      "action": {
        "type": "string",
        "enum": [
          "add", "remove", "add_keyword", "remove_keyword",
          "add_competitor", "remove_competitor", "add_prompt", "remove_prompt"
        ]
      },
      "domain": {"type": "string"},
      "value": {"type": "string"}
    },
    "required": ["action", "domain"],
    "additionalProperties": false
  },
  "run_topic_research": {
    "type": "object",
    "properties": {"topic": {"type": "string"}},
    "required": ["topic"],
    "additionalProperties": false
  },
  "run_site_check": {
    "type": "object",
    "properties": {
      "domain": {"type": "string"},
      "check": {"type": "string", "enum": ["rank", "links", "crawl"]}
    },
    "required": ["domain", "check"],
    "additionalProperties": false
  },
  "get_job": {
    "type": "object",
    "properties": {"job": {"type": "string"}},
    "required": ["job"],
    "additionalProperties": false
  },
  "suggest_for_site": {
    "type": "object",
    "properties": {
      "domain": {"type": "string"},
      "kind": {"type": "string", "enum": ["keywords", "competitors"]}
    },
    "required": ["domain", "kind"],
    "additionalProperties": false
  },
  "save_snapshot": {
    "type": "object",
    "properties": {
      "path": {"type": "string"},
      "data": {"type": "object"}
    },
    "required": ["path", "data"],
    "additionalProperties": false
  }
}
""")

CALL_CANVAS = r"""
let source = "";
for await (const chunk of process.stdin) source += chunk;
const input = JSON.parse(source);
const module = await import(input.route === "direct"
    ? "./plugins/storify/app/canvas.mjs"
    : "./mcp-host/api/mcp.mjs");

const output = [];
for (let i = 0; i < input.calls.length; i++) {
    const access = [];
    const fail = operation => {
        access.push(operation);
        throw new Error("unexpected dependency access: " + operation);
    };
    const traps = label => ({
        get: (_target, key) => fail(label + ".get:" + String(key)),
        set: (_target, key) => fail(label + ".set:" + String(key)),
        has: (_target, key) => fail(label + ".has:" + String(key)),
        ownKeys: () => fail(label + ".ownKeys"),
        getOwnPropertyDescriptor: (_target, key) =>
            fail(label + ".descriptor:" + String(key)),
        apply: () => fail(label + ".call"),
        construct: () => fail(label + ".construct")
    });
    const store = new Proxy(function () {}, traps("store"));
    const runner = new Proxy(function () {}, traps("runner"));
    const request = input.calls[i];
    const originalEnv = process.env;
    let result;
    let thrown;
    try {
        if (input.route === "direct") {
            process.env = new Proxy({}, traps("environment"));
            result = await module.call(request.name, request.args,
                                       {store, runner, defer: null});
        } else {
            result = await module.mcpResponse({
                jsonrpc: "2.0", id: i + 1, method: "tools/call",
                params: {name: request.name, arguments: request.args}
            }, store, runner);
        }
    } catch (error) {
        thrown = String(error);
    } finally {
        process.env = originalEnv;
    }
    output.push({result, thrown, access});
}
process.stdout.write(JSON.stringify(output) + "\n");
"""

INSPECT_API = r"""
let source = "";
for await (const chunk of process.stdin) source += chunk;
const input = JSON.parse(source);
const api = await import(input.module);
const {folderStore} = await import("./plugins/seo-research/server/index.mjs");

// The real existing store supports null: it returns an empty map and writes nothing.
const store = folderStore(null);
const messages = [
    {jsonrpc: "2.0", id: 1, method: "tools/list"},
    {jsonrpc: "2.0", method: "notifications/initialized"},
    [],
    {jsonrpc: "2.0", id: 2, method: "ping"},
    {jsonrpc: "2.0", id: 3, method: "tools/call",
     params: {name: "holdout_missing_tool", arguments: {}}},
    {jsonrpc: "2.0", id: 4, method: "resources/read",
     params: {uri: "ui://holdout/missing"}},
    {jsonrpc: "2.0", id: 5, method: "resources/read",
     params: {uri: "ui://seo-research/dashboard"}},
    {jsonrpc: "2.0", id: 6, method: "tools/call",
     params: {name: "open_dashboard", arguments: {}}}
];
const replies = [];
for (const message of messages) {
    replies.push(await api.mcpResponse(message, store));
}

const expected = "holdout-local-token";
const tokenChecks = [
    api.tokenOk(expected, expected),
    api.tokenOk(undefined, expected),
    api.tokenOk(null, expected),
    api.tokenOk("", expected),
    api.tokenOk([], expected),
    api.tokenOk(expected + "x", expected),
    api.tokenOk("x" + expected.slice(1), expected),
    api.tokenOk(expected, ""),
    api.tokenOk(expected, undefined)
];

const previous = process.env.SEO_RESEARCH_TOKEN;
process.env.SEO_RESEARCH_TOKEN = expected;
const denied = [];
async function invoke(query, method, body, forbidBody) {
    let bodyReads = 0;
    const req = {
        method,
        query,
        get body() {
            bodyReads++;
            if (forbidBody) throw new Error("body was read before authentication");
            return body;
        }
    };
    const observed = {headers: {}};
    const res = {
        status(code) { observed.status = code; return this; },
        setHeader(name, value) {
            observed.headers[name.toLowerCase()] = value;
            return this;
        },
        end() { observed.ended = true; return this; },
        json(value) { observed.json = value; return this; }
    };
    try {
        await api.default(req, res);
    } catch (error) {
        observed.thrown = String(error);
    }
    return {...observed, bodyReads};
}
let wrongMethod;
let malformed;
try {
    for (const method of ["POST", "GET", "PUT", "DELETE", "OPTIONS", "HEAD"]) {
        for (const token of [undefined, null, "", false, 0, [], {},
                             expected + "x", "x" + expected.slice(1)]) {
            denied.push(await invoke({token}, method, null, true));
        }
        denied.push(await invoke(undefined, method, null, true));
    }
    wrongMethod = await invoke({token: expected}, "GET", null, true);
    malformed = await invoke({token: expected}, "POST", "{", false);
} finally {
    if (previous === undefined) delete process.env.SEO_RESEARCH_TOKEN;
    else process.env.SEO_RESEARCH_TOKEN = previous;
}
process.stdout.write(JSON.stringify({
    replies, tokenChecks, denied, wrongMethod, malformed
}) + "\n");
"""

HOST_EXPORTS = r"""
import {apps, loadApps} from "./mcp-host/apps.mjs";
import {mcpResponse} from "./mcp-host/api/mcp.mjs";

let source = "";
for await (const chunk of process.stdin) source += chunk;
const args = JSON.parse(source);
const loaded = await loadApps();
const accesses = [];
const fail = key => {
    accesses.push(String(key));
    throw new Error("unexpected context access: " + String(key));
};
const forbidden = new Proxy(function () {}, {
    get: (_target, key) => fail(key),
    has: (_target, key) => fail(key),
    ownKeys: () => fail("ownKeys"),
    apply: () => fail("call")
});
const ctx = {store: forbidden, runner: forbidden, defer: null};
const canvas = await loaded.call("open_story_canvas", args, ctx);
const unknown = await loaded.call("holdout_missing_tool", {}, ctx);
const resource = await mcpResponse({
    jsonrpc: "2.0", id: 20, method: "resources/read",
    params: {uri: "ui://storify/canvas.html"}
}, forbidden, forbidden);
process.stdout.write(JSON.stringify({
    apps, tools: loaded.tools, resources: loaded.resources,
    canvas, unknown, resource, accesses
}) + "\n");
"""

MISSING = object()


def canvas():
    labels = ("current", "pilot", "planned", "hypothetical", "none", "current")
    return {
        "mode": "workshop",
        "title": "Proof before promises — café",
        "beats": {
            beat: {"text": f"Source-backed beat {beat}.", "evidence": evidence}
            for beat, evidence in zip(BEATS, labels)
        },
    }


def full_canvas():
    value = canvas()
    for beat in BEATS:
        value["beats"][beat]["note"] = f"Preserve the caveat for {beat}."
    value.update({
        "angles": [
            {"id": "a-1", "title": "Start with the constraint",
             "pitch": "Show the constraint before the intervention."},
            {"id": "a-2", "title": "A different perspective",
             "pitch": "Keep the pilot explicitly a pilot."},
        ],
        "gaps": ["No measured outcome.", "No customer anecdote supplied."],
        "draft": "A draft with a caveat.\nThe pilot is still a pilot.",
        "status": "hold",
        "hold_reason": "An outcome has not been measured.",
        "audit": {
            "excerpt": "Original source.\nDo not rewrite this passage.",
            "findings": {beat: f"Finding for {beat}." for beat in BEATS},
        },
        "error": "The author still needs a source.",
    })
    return value


def altered(value, path, replacement=MISSING):
    result = copy.deepcopy(value)
    keys = path.split(".")
    target = result
    for key in keys[:-1]:
        target = target[key]
    if replacement is MISSING:
        target.pop(keys[-1], None)
    else:
        target[keys[-1]] = replacement
    return result


class Holdout(unittest.TestCase):
    def _run(self, argv, stdin="", overrides=None):
        with tempfile.TemporaryDirectory(prefix="storify-holdout-") as scratch:
            env = os.environ.copy()
            env.pop("SEO_RESEARCH_URL", None)
            env.update({
                "TMPDIR": scratch,
                "TMP": scratch,
                "TEMP": scratch,
                "SEO_RESEARCH_DATA": scratch,
                "PYTHONDONTWRITEBYTECODE": "1",
            })
            if overrides:
                env.update(overrides)
            try:
                return subprocess.run(
                    argv,
                    cwd=os.environ["GOAL_CANDIDATE"],
                    env=env,
                    input=stdin,
                    capture_output=True,
                    text=True,
                    encoding="utf-8",
                    timeout=120,
                )
            except (OSError, subprocess.TimeoutExpired) as exc:
                self.fail(f"Candidate process did not complete: {exc}")

    def _node(self, script, payload):
        process = self._run(
            ["node", "--input-type=module", "-e", script],
            json.dumps(payload),
        )
        self.assertEqual(
            process.returncode, 0,
            f"stdout:\n{process.stdout}\nstderr:\n{process.stderr}",
        )
        try:
            return json.loads(process.stdout)
        except json.JSONDecodeError:
            self.fail(
                f"Expected JSON on stdout:\n{process.stdout}\n"
                f"stderr:\n{process.stderr}"
            )

    def _rpc(self, response, request_id):
        self.assertEqual(response.get("status"), 200, response)
        message = response.get("json")
        self.assertIsInstance(message, dict)
        self.assertEqual(message.get("jsonrpc"), "2.0")
        self.assertEqual(message.get("id"), request_id)
        return message

    def _result(self, response, request_id):
        message = self._rpc(response, request_id)
        self.assertNotIn("error", message, message)
        self.assertIn("result", message)
        return message["result"]

    def _text(self, result):
        self.assertIsInstance(result, dict)
        content = result.get("content")
        self.assertIsInstance(content, list)
        self.assertEqual(len(content), 1, result)
        self.assertEqual(content[0].get("type"), "text", result)
        self.assertIsInstance(content[0].get("text"), str)
        return content[0]["text"]

    def _valid(self, result, expected):
        self.assertFalse(result.get("isError", False), result)
        self.assertEqual(result.get("structuredContent"), expected)
        self.assertEqual(
            result.get("_meta", {}).get("ui", {}).get("resourceUri"),
            CANVAS_URI,
        )
        summary = self._text(result)
        self.assertTrue(summary.strip(), result)
        self.assertEqual(len(summary.splitlines()), 1, result)

    def _invalid(self, result, field, exact_path=True):
        self.assertIs(result.get("isError"), True, result)
        self.assertNotIn("structuredContent", result)
        text = self._text(result)
        boundary = r"(?![\w.])" if exact_path else r"\b"
        self.assertRegex(
            text, r"(?<![\w.])" + re.escape(field) + boundary,
        )
        return text

    def _calls(self, route, requests):
        rows = self._node(CALL_CANVAS, {"route": route, "calls": requests})
        self.assertEqual(len(rows), len(requests))
        results = []
        for index, row in enumerate(rows):
            self.assertFalse(row.get("thrown"), row)
            self.assertEqual(row.get("access"), [], row)
            result = row.get("result")
            self.assertIsInstance(result, dict, row)
            if route == "host":
                result = self._result(result, index + 1)
            results.append(result)
        return results

    def _schemas(self, tools, shared):
        self.assertIsInstance(tools, list)
        expected = list(SEO_SCHEMAS)
        if shared:
            expected.append("open_story_canvas")
        self.assertCountEqual([tool.get("name") for tool in tools], expected)
        by_name = {tool["name"]: tool for tool in tools}
        for name, schema in SEO_SCHEMAS.items():
            self.assertEqual(by_name[name].get("inputSchema"), schema, name)
        self.assertEqual(
            by_name["open_dashboard"].get("_meta", {}).get("ui", {}).get(
                "resourceUri"
            ),
            SEO_URI,
        )

    def _resource(self, result, uri):
        contents = result.get("contents")
        self.assertIsInstance(contents, list)
        self.assertEqual(len(contents), 1, result)
        resource = contents[0]
        self.assertEqual(resource.get("uri"), uri)
        self.assertEqual(resource.get("mimeType"), MIME)
        self.assertIsInstance(resource.get("text"), str)
        self.assertTrue(resource["text"].strip())
        return resource["text"]

    def _inspect_api(self, module, shared):
        data = self._node(INSPECT_API, {"module": module})
        replies = data["replies"]
        self.assertEqual(len(replies), 8)
        self._schemas(self._result(replies[0], 1)["tools"], shared)
        self.assertEqual(replies[1], {"status": 202, "json": None})
        self.assertEqual(replies[2], {"status": 202, "json": None})
        self.assertEqual(self._result(replies[3], 2), {})

        unknown = self._result(replies[4], 3)
        self.assertIs(unknown.get("isError"), True)
        self.assertEqual(
            self._text(unknown), "unknown tool holdout_missing_tool"
        )

        missing = self._rpc(replies[5], 4)
        self.assertNotIn("result", missing)
        self.assertEqual(missing.get("error", {}).get("code"), -32002)
        self._resource(self._result(replies[6], 5), SEO_URI)

        dashboard = self._result(replies[7], 6)
        self.assertFalse(dashboard.get("isError", False), dashboard)
        self.assertEqual(dashboard["structuredContent"]["topics"], [])
        self.assertEqual(dashboard["structuredContent"]["sites"], [])
        self.assertEqual(
            dashboard["_meta"]["ui"]["resourceUri"], SEO_URI
        )

        self.assertEqual(
            data["tokenChecks"],
            [True, False, False, False, False, False, False, False, False],
        )
        self.assertEqual(len(data["denied"]), 60)
        for denied in data["denied"]:
            self.assertNotIn("thrown", denied, denied)
            self.assertEqual(denied.get("status"), 404, denied)
            self.assertEqual(denied.get("bodyReads"), 0, denied)

        wrong_method = data["wrongMethod"]
        self.assertNotIn("thrown", wrong_method, wrong_method)
        self.assertEqual(wrong_method.get("status"), 405)
        self.assertEqual(wrong_method.get("bodyReads"), 0)
        self.assertEqual(wrong_method["headers"].get("allow"), "POST")

        malformed = data["malformed"]
        self.assertNotIn("thrown", malformed, malformed)
        self.assertEqual(malformed.get("status"), 400)
        self.assertEqual(
            malformed.get("json", {}).get("error", {}).get("code"), -32700
        )

    def _legacy(self):
        self._inspect_api("./plugins/seo-research/server/api/mcp.mjs", False)

    def test_canvas_round_trips_optional_fields_without_dependencies(self):
        minimal = canvas()
        complete = full_canvas()
        audit = full_canvas()
        audit["mode"] = "audit"
        del audit["draft"]

        empty_collections = canvas()
        empty_collections.update({"angles": [], "gaps": []})
        hold = canvas()
        hold["status"] = "hold"

        cases = [
            (minimal, minimal),
            (complete, complete),
            (audit, audit),
            (empty_collections, empty_collections),
            (hold, hold),
        ]
        for clean in (complete, audit):
            extra = copy.deepcopy(clean)
            extra["unlisted_holdout_field"] = {"must": "disappear"}
            for beat in BEATS:
                extra["beats"][beat]["unlisted_holdout_field"] = 19
            for angle in extra["angles"]:
                angle["unlisted_holdout_field"] = ["discard"]
            extra["audit"]["unlisted_holdout_field"] = True
            cases.append((extra, clean))

        requests = [
            {"name": "open_story_canvas", "args": supplied}
            for supplied, _ in cases
        ]
        for route in ("direct", "host"):
            results = self._calls(route, requests)
            for index, (result, (_, expected)) in enumerate(zip(results, cases)):
                with self.subTest(route=route, case=index):
                    self._valid(result, expected)

    def test_canvas_errors_name_the_first_invalid_field(self):
        base = canvas()
        cases = []

        def add(args, field, exact=True):
            cases.append((args, field, exact))

        add(altered(base, "mode"), "mode")
        for bad in ("quick", "Workshop", "other", None, 7):
            add(altered(base, "mode", bad), "mode")
        add(altered(base, "title"), "title")
        for bad in (None, 7, False, [], {}):
            add(altered(base, "title", bad), "title")

        for beat in BEATS:
            add(altered(base, f"beats.{beat}"), f"beats.{beat}")
            add(altered(base, f"beats.{beat}.text"), f"beats.{beat}.text")
            add(altered(base, f"beats.{beat}.text", 7), f"beats.{beat}.text")
            add(altered(base, f"beats.{beat}.evidence"),
                f"beats.{beat}.evidence")
            for bad in ("verified", "CURRENT", None):
                add(altered(base, f"beats.{beat}.evidence", bad),
                    f"beats.{beat}.evidence")
            add(altered(base, f"beats.{beat}.note", []), f"beats.{beat}.note")

        for field, bad in (
            ("angles", {}),
            ("gaps", {}),
            ("draft", []),
            ("status", "published"),
            ("hold_reason", False),
            ("audit", []),
            ("error", {}),
        ):
            add(altered(base, field, bad), field)

        for field in ("id", "title", "pitch"):
            angles = [{"id": "a", "title": "An angle", "pitch": "Its pitch"}]
            angles[0][field] = 9
            add(altered(base, "angles", angles), "angles", False)
        add(altered(base, "gaps", ["A real gap", 9]), "gaps", False)

        audited = full_canvas()
        audited["mode"] = "audit"
        del audited["draft"]
        add(altered(audited, "audit"), "audit")
        add(altered(audited, "draft", "An unauthorized rewrite."), "draft")
        add(altered(audited, "audit.excerpt", 9), "audit", False)
        add(altered(audited, "audit.findings.S", []), "audit", False)

        # Repair one field at a time to expose the required validation order.
        valid = full_canvas()
        ordered_bad = [
            ("mode", "quick"),
            ("title", False),
            *[(f"beats.{beat}.evidence", "invented") for beat in BEATS],
            ("angles", {}),
            ("gaps", {}),
            ("draft", []),
            ("status", "published"),
            ("hold_reason", False),
            ("audit", []),
            ("error", {}),
        ]
        broken = copy.deepcopy(valid)
        for path, bad in ordered_bad:
            broken = altered(broken, path, bad)
        order_start = len(cases)
        for path, _ in ordered_bad:
            add(copy.deepcopy(broken), path)
            original = valid
            for key in path.split("."):
                original = original[key]
            broken = altered(broken, path, copy.deepcopy(original))

        requests = [
            {"name": "open_story_canvas", "args": args}
            for args, _, _ in cases
        ]
        requests.append({"name": "holdout_unknown_canvas_tool", "args": base})

        for route in ("direct", "host"):
            results = self._calls(route, requests)
            for index, ((_, field, exact), result) in enumerate(
                zip(cases, results[:-1])
            ):
                with self.subTest(route=route, case=index, field=field):
                    message = self._invalid(result, field, exact)
                    if index >= order_start:
                        remaining = ordered_bad[index - order_start:]
                        pattern = "|".join(
                            r"(?<![\w.])" + re.escape(path) + r"(?![\w.])"
                            for path, _ in remaining
                        )
                        first = re.search(pattern, message)
                        self.assertIsNotNone(first, message)
                        self.assertEqual(first.group(), field, message)
            self._invalid(results[-1], "holdout_unknown_canvas_tool")

    def test_shared_host_preserves_legacy_routes_and_serves_the_canvas(self):
        self._legacy()
        self._inspect_api("./mcp-host/api/mcp.mjs", True)

        expected = canvas()
        data = self._node(HOST_EXPORTS, expected)
        self.assertEqual(data.get("accesses"), [], data.get("accesses"))
        self.assertCountEqual(
            [(app.get("name"), app.get("path")) for app in data["apps"]],
            [
                ("seo-research", "plugins/seo-research/server/app.mjs"),
                ("storify", "plugins/storify/app/canvas.mjs"),
            ],
        )
        self._schemas(data["tools"], True)
        self._valid(data["canvas"], expected)
        self._invalid(data["unknown"], "holdout_missing_tool")

        resources = data["resources"]
        self.assertCountEqual(
            [resource.get("uri") for resource in resources],
            [SEO_URI, CANVAS_URI],
        )
        for resource in resources:
            self.assertEqual(resource.get("mimeType"), MIME)
            self.assertIsInstance(resource.get("text"), str)
            self.assertTrue(resource["text"].strip())

        page = self._resource(self._result(data["resource"], 20), CANVAS_URI)
        exported_page = next(
            resource["text"] for resource in resources
            if resource["uri"] == CANVAS_URI
        )
        self.assertEqual(page, exported_page)
        lowered = page.lower()
        self.assertNotIn("quick", lowered)
        self.assertNotIn("ui/message", page)
        self.assertNotIn("tools/call", page)
        self.assertIn("chris hewitt", lowered)
        self.assertIn("publishes", lowered)
        self.assertIn("sends", lowered)
        for method in (
            "ui/initialize",
            "ui/notifications/initialized",
            "ui/notifications/tool-input",
            "ui/notifications/tool-result",
            "ui/update-model-context",
        ):
            self.assertIn(method, page)
        self.assertIn("prefers-reduced-motion", lowered)
        self.assertNotRegex(lowered, r"transition\s*:\s*all\b")
        self.assertNotRegex(
            lowered,
            r"background(?:-color)?\s*:[^;}]*var\(\s*--ink\s*\)",
        )

    def test_contract_commands_and_deployed_checker_failure_streams(self):
        for verbose in (False, True):
            command = [
                sys.executable, "-B", "plugins/storify/tests/test_contract.py"
            ]
            if verbose:
                command.append("-v")
            process = self._run(command)
            self.assertEqual(
                process.returncode, 0,
                f"stdout:\n{process.stdout}\nstderr:\n{process.stderr}",
            )
            self.assertRegex(
                process.stderr,
                r"(?m)^Ran 10 tests in [^\r\n]+\r?\n\s*OK\s*\Z",
            )
            if verbose:
                named = set(re.findall(r"\btest_\w+\b", process.stderr))
                self.assertEqual(len(named), 10, process.stderr)
                self.assertEqual(named, CONTRACT_CHECKS, process.stderr)

        for script in (
            "plugins/storify/tests/test_storify_plugin.py",
            "plugins/storify/tests/test_canvas_app.py",
            "mcp-host/tests/test_host.py",
        ):
            with self.subTest(script=script):
                process = self._run([sys.executable, "-B", script])
                self.assertEqual(
                    process.returncode, 0,
                    f"stdout:\n{process.stdout}\nstderr:\n{process.stderr}",
                )

        checker = [
            sys.executable, "-B", "mcp-host/tests/check_host_deployed.py"
        ]
        absent = self._run(checker)
        self.assertEqual(absent.returncode, 1, absent.stdout + absent.stderr)
        self.assertTrue(absent.stderr.strip(), "Failed step must be on stderr")

        token = "holdout-private-token-3791"
        invalid_url = "not-a-valid-https-address/mcp/" + token
        invalid = self._run(checker, overrides={"SEO_RESEARCH_URL": invalid_url})
        self.assertEqual(invalid.returncode, 1, invalid.stdout + invalid.stderr)
        self.assertTrue(invalid.stderr.strip(), "Failed step must be on stderr")
        for stream in (invalid.stdout, invalid.stderr):
            self.assertNotIn(invalid_url, stream)
            self.assertNotIn(token, stream)

    def test_works_today(self):
        """Replay every existing-product step through the same baseline helper."""
        self._legacy()


if __name__ == "__main__":
    unittest.main()
