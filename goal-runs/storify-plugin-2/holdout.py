"""Black-box holdouts for PLAN.md.

Checked against the plan and existing SEO server source.
The revised module has not been executed.
"""

import copy
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
import unittest


BEATS = ("S", "T", "O", "R", "I", "FY")
CANVAS_URI = "ui://storify/canvas.html"
DASHBOARD_URI = "ui://seo-research/dashboard"
MIME = "text/html;profile=mcp-app"

SEO_NAMES = {
    "open_dashboard", "get_snapshots", "get_spend", "log_spend",
    "save_topic", "save_site", "run_topic_research", "run_site_check",
    "get_job", "suggest_for_site", "save_snapshot",
}

# Frozen from the existing server's public tools/list and resources/read output.
SEO_SCHEMA_SHA = "4f309fb3c7eebc8b3980419aab51ca27a8c2b42ff585176f7239b33fec7ca16c"
DASHBOARD_SHA = "645af840e96c5c6ccc54ce22cb1398ea3f114b224356032769b2310aaa88a78c"

COLORS = {
    "--paper": "#FAF8F5",
    "--card": "#FFFFFF",
    "--ink": "#1C1C1C",
    "--muted": "#5D5D5D",
    "--line": "#E4DED4",
    "--orange": "#F77028",
    "--orange-ink": "#A8410C",
    "--orange-tint": "#FEF0E7",
    "--blue": "#0075C9",
    "--blue-ink": "#005A9C",
    "--blue-tint": "#E6F1FA",
    "--teal-ink": "#00655F",
    "--teal-tint": "#E0F8F6",
    "--sand": "#F1ECE4",
    "--gold-ink": "#6B4A00",
    "--gold-tint": "#FDF3DA",
}

CANVAS_DRIVER = r"""
import * as canvas from "./plugins/storify/app/canvas.mjs";
import {mcpResponse} from "./mcp-host/api/mcp.mjs";
import {loadApps} from "./mcp-host/apps.mjs";

let raw = "";
for await (const chunk of process.stdin) raw += chunk;
const requests = JSON.parse(raw);
const joined = await loadApps();
const accesses = [];

function forbidden(label, target = {}) {
    function fail(operation) {
        accesses.push(`${label}:${operation}`);
        throw new Error(`forbidden dependency ${label}:${operation}`);
    }
    return new Proxy(target, {
        get: (_, key) => fail(`get ${String(key)}`),
        set: (_, key) => fail(`set ${String(key)}`),
        has: (_, key) => fail(`has ${String(key)}`),
        ownKeys: () => fail("ownKeys"),
        getOwnPropertyDescriptor: (_, key) => fail(`descriptor ${String(key)}`),
        defineProperty: (_, key) => fail(`define ${String(key)}`),
        deleteProperty: (_, key) => fail(`delete ${String(key)}`),
        getPrototypeOf: () => fail("getPrototypeOf"),
        setPrototypeOf: () => fail("setPrototypeOf"),
        apply: () => fail("call"),
        construct: () => fail("construct"),
    });
}

const store = forbidden("store");
const runner = forbidden("runner", function () {});
const defer = null;
const context = {store, runner, defer};
const savedEnvironment = process.env;
const rows = [];

for (let i = 0; i < requests.length; i++) {
    const request = requests[i];
    let direct;
    try {
        process.env = forbidden("environment");
        direct = await canvas.call(
            request.name, structuredClone(request.args), forbidden("context")
        );
    } finally {
        process.env = savedEnvironment;
    }
    const hosted = await mcpResponse({
        jsonrpc: "2.0", id: i + 1000, method: "tools/call",
        params: {
            name: request.name,
            arguments: structuredClone(request.args)
        }
    }, store, runner, defer);
    const registry = await joined.call(
        request.name, structuredClone(request.args), context
    );
    rows.push({direct, hosted, registry});
}

process.stdout.write(JSON.stringify({rows, accesses}) + "\n");
"""

HOST_DRIVER = r"""
import handler, {mcpResponse, tokenOk} from "./mcp-host/api/mcp.mjs";
import {apps, loadApps} from "./mcp-host/apps.mjs";

let raw = "";
for await (const chunk of process.stdin) raw += chunk;
const requests = JSON.parse(raw);
const replies = [];
for (const request of requests) {
    replies.push(await mcpResponse(request, null));
}

const joined = await loadApps();
const expected = "holdout-connector-token";
const tokenCases = [
    [expected, expected],
    ["wrong", expected],
    ["", expected],
    [null, expected],
    [undefined, expected],
    [[expected], expected],
    [17, expected],
    [expected, ""],
    ["", ""],
    [expected, undefined],
];
const tokens = tokenCases.map(([given, wanted]) => tokenOk(given, wanted));

const originalToken = process.env.SEO_RESEARCH_TOKEN;
const denied = [];
try {
    process.env.SEO_RESEARCH_TOKEN = expected;
    for (const method of ["POST", "GET", "OPTIONS"]) {
        for (const query of [
            undefined, {}, {token: "wrong"}, {token: ""},
            {token: null}, {token: [expected]}, {token: 17}
        ]) {
            let bodyReads = 0;
            const req = {
                method,
                query,
                get body() {
                    bodyReads++;
                    throw new Error("unauthorized request body was read");
                }
            };
            const res = {
                statusCode: null,
                status(code) { this.statusCode = code; return this; },
                setHeader() { return this; },
                end() { return this; },
                json() { return this; },
                send() { return this; },
            };
            await handler(req, res);
            denied.push({status: res.statusCode, bodyReads});
        }
    }
} finally {
    if (originalToken === undefined) delete process.env.SEO_RESEARCH_TOKEN;
    else process.env.SEO_RESEARCH_TOKEN = originalToken;
}

process.stdout.write(JSON.stringify({
    replies,
    apps: apps.map(({name, path}) => ({name, path})),
    tools: joined.tools,
    resources: joined.resources,
    tokens,
    denied
}) + "\n");
"""


def rpc(ident, method, **params):
    value = {"jsonrpc": "2.0", "method": method}
    if ident is not None:
        value["id"] = ident
    if params:
        value["params"] = params
    return value


def requests():
    return [
        rpc(1, "tools/list"),
        rpc(None, "notifications/initialized"),
        rpc(2, "resources/read", uri=DASHBOARD_URI),
        rpc(3, "resources/read", uri="ui://holdout/missing"),
        rpc(4, "tools/call", name="holdout_missing_tool", arguments={}),
    ]


def canvas():
    labels = ("current", "pilot", "planned", "hypothetical", "none", "current")
    return {
        "mode": "workshop",
        "title": "  Evidence before promises — a writer's canvas  ",
        "beats": {
            beat: {
                "text": "  Source-backed statement for " + beat + ".  ",
                "evidence": label,
            }
            for beat, label in zip(BEATS, labels)
        },
    }


def audit():
    value = canvas()
    value["mode"] = "audit"
    value["audit"] = {
        "excerpt": "The original draft retains this caveat.\nNo result is promised.",
        "findings": {
            beat: "Finding for " + beat + ": retain the qualification."
            for beat in BEATS
        },
    }
    return value


def replace_field(value, dotted, replacement=None, remove=False):
    result = copy.deepcopy(value)
    parts = dotted.split(".")
    parent = result
    for part in parts[:-1]:
        parent = parent[int(part)] if isinstance(parent, list) else parent[part]
    key = int(parts[-1]) if isinstance(parent, list) else parts[-1]
    if remove:
        del parent[key]
    else:
        parent[key] = replacement
    return result


class Holdout(unittest.TestCase):
    def _run(self, argv, stdin="", overrides=None):
        with tempfile.TemporaryDirectory(prefix="storify-holdout-") as scratch:
            env = os.environ.copy()
            env.update({
                "TMPDIR": scratch,
                "TMP": scratch,
                "TEMP": scratch,
                "SEO_RESEARCH_DATA": scratch,
                "PYTHONDONTWRITEBYTECODE": "1",
            })
            for key, value in (overrides or {}).items():
                if value is None:
                    env.pop(key, None)
                else:
                    env[key] = value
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

    def _node(self, source, payload):
        result = self._run(
            ["node", "--input-type=module", "-e", source],
            json.dumps(payload),
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        try:
            return json.loads(result.stdout)
        except json.JSONDecodeError:
            self.fail(
                "Expected one JSON value on stdout.\n"
                f"stdout:\n{result.stdout}\nstderr:\n{result.stderr}"
            )

    def _legacy(self):
        p = self._run(
            ["node", "plugins/seo-research/server/index.mjs"],
            "".join(json.dumps(r) + "\n" for r in requests()),
        )
        self.assertEqual(p.returncode, 0, p.stderr)
        rows = [json.loads(line) for line in p.stdout.splitlines()]
        self.assertEqual([r.get("id") for r in rows], [1, 2, 3, 4])
        for r in rows:
            self.assertEqual(r.get("jsonrpc"), "2.0")
        tools = rows[0]["result"]["tools"]
        self.assertEqual(len(tools), 11)
        self.assertEqual({t["name"] for t in tools}, SEO_NAMES)
        schemas = {t["name"]: t["inputSchema"] for t in tools}
        encoded = json.dumps(
            schemas, sort_keys=True, separators=(",", ":"), ensure_ascii=False
        ).encode("utf-8")
        self.assertEqual(hashlib.sha256(encoded).hexdigest(), SEO_SCHEMA_SHA)
        dashboard = next(t for t in tools if t["name"] == "open_dashboard")
        self.assertEqual(dashboard["_meta"]["ui"]["resourceUri"], DASHBOARD_URI)
        contents = rows[1]["result"]["contents"]
        self.assertEqual(len(contents), 1)
        page = contents[0]
        self.assertEqual(page["uri"], DASHBOARD_URI)
        self.assertEqual(page["mimeType"], "text/html;profile=mcp-app")
        self.assertEqual(
            hashlib.sha256(page["text"].encode("utf-8")).hexdigest(),
            DASHBOARD_SHA,
        )
        self.assertEqual(rows[2]["error"]["code"], -32002)
        self.assertIs(rows[3]["result"].get("isError"), True)
        self.assertEqual(rows[3]["result"]["content"], [{
            "type": "text",
            "text": "unknown tool holdout_missing_tool",
        }])
        return schemas, page["text"]

    def _calls(self, cases):
        output = self._node(CANVAS_DRIVER, [
            {"name": name, "args": arguments}
            for name, arguments in cases
        ])
        self.assertEqual(output["accesses"], [], output["accesses"])
        self.assertEqual(len(output["rows"]), len(cases))
        results = []
        for index, row in enumerate(output["rows"]):
            hosted = row["hosted"]
            self.assertEqual(hosted["status"], 200, hosted)
            message = hosted["json"]
            self.assertEqual(message.get("jsonrpc"), "2.0")
            self.assertEqual(message.get("id"), index + 1000)
            self.assertNotIn("error", message)
            results.append({
                "direct": row["direct"],
                "host": message["result"],
                "registry": row["registry"],
            })
        return results

    def _text(self, result):
        content = result.get("content")
        self.assertIsInstance(content, list, result)
        self.assertEqual(len(content), 1, result)
        self.assertEqual(content[0].get("type"), "text", result)
        text = content[0].get("text")
        self.assertIsInstance(text, str, result)
        return text

    def _field_error(self, result, field, later=()):
        self.assertIs(result.get("isError"), True, result)
        self.assertNotIn("structuredContent", result)
        text = self._text(result)

        def position(path):
            return re.search(
                r"(?<![\w.])" + re.escape(path) + r"(?![\w.])", text
            )

        match = position(field)
        self.assertIsNotNone(match, (field, text))
        for other in later:
            other_match = position(other)
            if other_match:
                self.assertLess(match.start(), other_match.start(), text)

    def test_optional_fields_and_audit_survive_all_three_call_routes(self):
        minimal = canvas()
        full = canvas()
        full.update({
            "angles": [
                {"id": "a", "title": "Proof first", "pitch": "Keep the caveat."},
                {"id": "b", "title": "Writer control", "pitch": "Choose later."},
            ],
            "gaps": ["No measured result.", "No customer story is supplied."],
            "draft": "A draft, with its caveat intact.\nStill a draft.",
            "status": "hold",
            "hold_reason": "The writer must resolve the evidence gap.",
        })
        full["beats"]["I"]["note"] = "Do not turn a possibility into a result."

        audited = audit()
        audited.update({
            "angles": copy.deepcopy(full["angles"]),
            "gaps": ["The excerpt supplies no measured outcome."],
            "status": "hold",
            "hold_reason": "Leave the original draft unchanged.",
        })

        cases = [
            ("minimal", minimal, minimal),
            ("all workshop fields", full, full),
            ("audit", audited, audited),
        ]
        for label, clean in (("workshop", full), ("audit", audited)):
            dirty = copy.deepcopy(clean)
            dirty["unlisted_top"] = {"retain": False}
            for beat in dirty["beats"].values():
                beat["unlisted_beat"] = "discard"
            for angle in dirty["angles"]:
                angle["unlisted_angle"] = {"discard": True}
            if "audit" in dirty:
                dirty["audit"]["unlisted_audit"] = ["discard"]
            cases.append((label + " strips extras", dirty, clean))

        error_canvas = canvas()
        error_canvas["error"] = "A supplied source could not be interpreted."
        cases.append(("error payload", error_canvas, error_canvas))

        outputs = self._calls([
            ("open_story_canvas", arguments)
            for _, arguments, _ in cases
        ])
        for (label, _, expected), routes in zip(cases, outputs):
            for route, result in routes.items():
                with self.subTest(case=label, route=route):
                    self.assertFalse(result.get("isError", False), result)
                    self.assertEqual(result.get("structuredContent"), expected)
                    self.assertEqual(
                        result.get("_meta", {}).get("ui", {}).get("resourceUri"),
                        CANVAS_URI,
                    )
                    text = self._text(result)
                    self.assertTrue(text.strip())
                    self.assertEqual(len(text.splitlines()), 1)

    def test_invalid_fields_use_dotted_paths_and_plan_order(self):
        cases = []

        def bad(base, field, value=None, remove=False):
            cases.append((
                field + (" missing" if remove else " = " + repr(value)),
                replace_field(base, field, value, remove),
                field,
                (),
            ))

        base = canvas()
        bad(base, "mode", remove=True)
        for value in ("quick", "WORKSHOP", "unknown", None, 7, [], {}):
            bad(base, "mode", value)
        bad(base, "title", remove=True)
        for value in ("", " \t\n ", None, 7, [], {}):
            bad(base, "title", value)

        for beat in BEATS:
            prefix = "beats." + beat
            bad(base, prefix, remove=True)
            bad(base, prefix + ".text", remove=True)
            for value in ("", "\t \n", None, 7, [], {}):
                bad(base, prefix + ".text", value)
            bad(base, prefix + ".evidence", remove=True)
            for value in ("verified", "CURRENT", "", None, 7):
                bad(base, prefix + ".evidence", value)
            for value in (None, 7, [], {}):
                bad(base, prefix + ".note", value)

        for field in ("angles", "gaps"):
            for value in (None, 7, "not an array", {}):
                bad(base, field, value)

        angle_base = canvas()
        angle_base["angles"] = [
            {"id": "first", "title": "First", "pitch": "First pitch"},
            {"id": "second", "title": "Second", "pitch": "Second pitch"},
        ]
        for index in (0, 1):
            for name in ("id", "title", "pitch"):
                field = f"angles.{index}.{name}"
                bad(angle_base, field, remove=True)
                for value in (None, 7, [], {}):
                    bad(angle_base, field, value)

        gap_base = canvas()
        gap_base["gaps"] = ["Known gap", "Another gap"]
        for value in (None, 7, [], {}):
            bad(gap_base, "gaps.1", value)

        for field in ("draft", "hold_reason", "error"):
            for value in (None, 7, False, [], {}):
                bad(base, field, value)
        for value in ("published", "HOLD", "", None, 7, [], {}):
            bad(base, "status", value)

        audited = audit()
        bad(audited, "audit", remove=True)
        for value in (None, "not an object", 7, []):
            bad(audited, "audit", value)
        bad(audited, "audit.excerpt", remove=True)
        for value in (None, 7, [], {}):
            bad(audited, "audit.excerpt", value)
        bad(audited, "audit.findings", remove=True)
        for beat in BEATS:
            field = "audit.findings." + beat
            bad(audited, field, remove=True)
            bad(audited, field, 7)
        bad(audited, "draft", "An unsolicited rewrite.")

        ordered = canvas()
        ordered.update({
            "angles": 7,
            "gaps": 7,
            "draft": 7,
            "status": "published",
            "hold_reason": 7,
            "audit": 7,
            "error": 7,
        })
        order = ("angles", "gaps", "draft", "status", "hold_reason", "audit", "error")
        for index, field in enumerate(order):
            cases.append((
                "optional precedence " + field,
                copy.deepcopy(ordered),
                field,
                order[index + 1:],
            ))
            del ordered[field]

        ordered = canvas()
        ordered["mode"] = "quick"
        ordered["title"] = None
        del ordered["beats"]["S"]
        cases.append(("mode first", copy.deepcopy(ordered), "mode", ("title",)))
        ordered["mode"] = "workshop"
        cases.append(("title before beats", ordered, "title", ("beats.S",)))

        for index, beat in enumerate(BEATS[:-1]):
            ordered = canvas()
            ordered["beats"][beat]["evidence"] = "unsupported"
            del ordered["beats"][BEATS[index + 1]]
            cases.append((
                "beat order " + beat,
                ordered,
                "beats." + beat + ".evidence",
                ("beats." + BEATS[index + 1],),
            ))

        outputs = self._calls(
            [("open_story_canvas", arguments) for _, arguments, _, _ in cases]
            + [("holdout_unowned_tool", canvas())]
        )
        for (label, _, field, later), routes in zip(cases, outputs[:-1]):
            for route, result in routes.items():
                with self.subTest(case=label, route=route):
                    self._field_error(result, field, later)
        for route, result in outputs[-1].items():
            with self.subTest(case="unknown tool", route=route):
                self._field_error(result, "holdout_unowned_tool")

    def test_host_preserves_legacy_contract_and_checks_auth_before_body(self):
        schemas, dashboard_html = self._legacy()
        host_requests = requests() + [
            rpc(5, "resources/read", uri=CANVAS_URI),
        ]
        output = self._node(HOST_DRIVER, host_requests)
        replies = output["replies"]
        self.assertEqual(len(replies), len(host_requests))
        for request, response in zip(host_requests, replies):
            if "id" not in request:
                self.assertEqual(response, {"status": 202, "json": None})
            else:
                self.assertEqual(response["status"], 200, response)
                self.assertEqual(response["json"].get("jsonrpc"), "2.0")
                self.assertEqual(response["json"].get("id"), request["id"])

        tools = replies[0]["json"]["result"]["tools"]
        self.assertEqual(len(tools), 12)
        self.assertEqual(
            {tool["name"] for tool in tools},
            SEO_NAMES | {"open_story_canvas"},
        )
        by_name = {tool["name"]: tool for tool in tools}
        for name, schema in schemas.items():
            self.assertEqual(by_name[name]["inputSchema"], schema, name)
        self.assertEqual(
            by_name["open_dashboard"]["_meta"]["ui"]["resourceUri"],
            DASHBOARD_URI,
        )

        contents = replies[2]["json"]["result"]["contents"]
        self.assertEqual(len(contents), 1)
        self.assertEqual(contents[0]["uri"], DASHBOARD_URI)
        self.assertEqual(contents[0]["mimeType"], MIME)
        self.assertEqual(contents[0]["text"], dashboard_html)
        self.assertEqual(replies[3]["json"]["error"]["code"], -32002)
        self._field_error(
            replies[4]["json"]["result"], "holdout_missing_tool"
        )

        self.assertCountEqual(output["apps"], [
            {"name": "seo-research", "path": "plugins/seo-research/server/app.mjs"},
            {"name": "storify", "path": "plugins/storify/app/canvas.mjs"},
        ])
        self.assertEqual(len(output["tools"]), 12)
        self.assertEqual(
            {tool["name"]: tool["inputSchema"] for tool in output["tools"]},
            {tool["name"]: tool["inputSchema"] for tool in tools},
        )
        resources = output["resources"]
        self.assertEqual(len(resources), 2)
        self.assertEqual(
            {resource["uri"] for resource in resources},
            {DASHBOARD_URI, CANVAS_URI},
        )
        for resource in resources:
            self.assertEqual(resource["mimeType"], MIME)
            self.assertIsInstance(resource["text"], str)
            self.assertTrue(resource["text"].strip())

        self.assertEqual(output["tokens"], [True] + [False] * 9)
        self.assertEqual(len(output["denied"]), 21)
        for denial in output["denied"]:
            self.assertEqual(denial, {"status": 404, "bodyReads": 0})

        contents = replies[5]["json"]["result"]["contents"]
        self.assertEqual(len(contents), 1)
        page = contents[0]
        self.assertEqual(page["uri"], CANVAS_URI)
        self.assertEqual(page["mimeType"], MIME)
        html = page["text"]
        registry_page = next(r for r in resources if r["uri"] == CANVAS_URI)
        self.assertEqual(registry_page["text"], html)
        self.assertNotIn("quick", html.lower())
        self.assertNotIn("ui/message", html)
        self.assertNotIn("tools/call", html)
        for wording in ("Chris Hewitt", "publishes", "sends"):
            self.assertIn(wording.lower(), html.lower())

        self.assertNotRegex(html, r"(?is)<script\b[^>]*\bsrc\s*=")
        self.assertNotRegex(
            html,
            r"(?is)<link\b(?=[^>]*\brel\s*=\s*"
            r"""(?:"stylesheet"|'stylesheet'|stylesheet\b))[^>]*>""",
        )
        styles = "\n".join(re.findall(
            r"(?is)<style\b[^>]*>(.*?)</style\s*>", html
        ))
        self.assertNotRegex(styles, r"(?i)@import\b")
        self.assertNotRegex(styles, r"(?i)\btransition\s*:\s*all\b")
        self.assertNotRegex(
            styles,
            r"(?i)\bbackground(?:-color)?\s*:\s*var\(\s*--ink\s*\)",
        )
        for name, value in re.findall(
            r"(--[\w-]+)\s*:\s*(#[0-9a-fA-F]{3,8})\s*(?=[;}])",
            styles,
        ):
            self.assertIn(name, COLORS, name)
            self.assertEqual(value.upper(), COLORS[name], name)

    def test_deployed_checker_reports_address_failures_on_stderr(self):
        token = "holdout-do-not-disclose-token"
        addresses = (
            None,
            "",
            "not-an-address/" + token,
            "http://127.0.0.1/mcp/" + token,
            "https://127.0.0.1/" + token,
            "https://127.0.0.1/mcp/",
            "https:///mcp/" + token,
        )
        for address in addresses:
            with self.subTest(address=address):
                result = self._run(
                    [
                        sys.executable, "-B",
                        "mcp-host/tests/check_host_deployed.py",
                    ],
                    overrides={"SEO_RESEARCH_URL": address},
                )
                self.assertEqual(
                    result.returncode, 1,
                    f"stdout:\n{result.stdout}\nstderr:\n{result.stderr}",
                )
                self.assertRegex(
                    result.stderr,
                    r"(?i)(address|\burl\b|SEO_RESEARCH_URL)",
                )
                combined = result.stdout + result.stderr
                self.assertNotIn("Traceback (most recent call last)", combined)
                self.assertNotIn(token, combined)
                if address:
                    self.assertNotIn(address, combined)

    def test_works_today(self):
        self._legacy()


if __name__ == "__main__":
    unittest.main()
