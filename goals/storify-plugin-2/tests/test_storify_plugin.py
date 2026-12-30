# drafted-by: gpt/gpt-6-astra
"""Black-box goal tests; candidate code runs only in child processes."""

import copy
import json
import os
import re
import subprocess
import sys
import tempfile
import unittest


# Frozen from the existing SEO server's tools/list response.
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
    "properties": {
      "month": {"type": "string", "pattern": "^\\d{4}-\\d{2}$"}
    },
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
    "properties": {
      "topic": {"type": "string"}
    },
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
    "properties": {
      "job": {"type": "string"}
    },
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

CANVAS_CALL = """
import { call } from "./plugins/storify/app/canvas.mjs";
let input = "";
for await (const chunk of process.stdin) input += chunk;
const result = await call("open_story_canvas", JSON.parse(input));
process.stdout.write(JSON.stringify(result) + "\\n");
"""

HOST_LIST = """
import { mcpResponse } from "./mcp-host/api/mcp.mjs";
const result = await mcpResponse(
    {jsonrpc: "2.0", id: 1, method: "tools/list"}, null
);
process.stdout.write(JSON.stringify(result) + "\\n");
"""


def run_candidate(argv, stdin=""):
    with tempfile.TemporaryDirectory(prefix="storify-goal-") as scratch:
        env = os.environ.copy()
        env.update({
            "TMPDIR": scratch,
            "TMP": scratch,
            "TEMP": scratch,
            "SEO_RESEARCH_DATA": scratch,
            "PYTHONDONTWRITEBYTECODE": "1",
        })
        try:
            result = subprocess.run(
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
            raise AssertionError(
                f"Candidate process could not complete: {exc}"
            ) from exc
    if result.returncode != 0:
        raise AssertionError(
            f"Candidate exited {result.returncode}\n"
            f"stdout:\n{result.stdout}\nstderr:\n{result.stderr}"
        )
    return result


def read_json(result):
    try:
        return json.loads(result.stdout)
    except json.JSONDecodeError as exc:
        raise AssertionError(
            f"Expected JSON on stdout:\n{result.stdout}\nstderr:\n{result.stderr}"
        ) from exc


def canvas():
    return {
        "mode": "workshop",
        "title": "A writer's evidence-honest story",
        "beats": {
            "S": {
                "text": "A writer needs a usable draft.",
                "evidence": "current",
            },
            "T": {
                "text": "A trial explores a shorter review.",
                "evidence": "pilot",
            },
            "O": {
                "text": "Source collection is planned.",
                "evidence": "planned",
            },
            "R": {
                "text": "A missed caveat could mislead.",
                "evidence": "hypothetical",
            },
            "I": {
                "text": "The proposed benefit lacks proof.",
                "evidence": "none",
            },
            "FY": {
                "text": "The writer retains the caveat.",
                "evidence": "current",
            },
        },
    }


class Storify(unittest.TestCase):
    def test_ten_contract_checks_pass(self):
        """Scenario: Given the plugin folder, then its ten structural checks run and all ten pass"""
        for flags in ([], ["-v"]):
            with self.subTest(flags=flags):
                result = run_candidate([
                    sys.executable, "-B",
                    "plugins/storify/tests/test_contract.py", *flags,
                ])
                self.assertRegex(
                    result.stderr,
                    r"(?m)^Ran 10 tests in [^\r\n]+\r?\n\s*OK\s*\Z",
                )
                if flags:
                    passed = re.findall(
                        r"^(test_\w+) \(__main__\.Contract(?:\.\1)?\)"
                        r" \.\.\. ok\r?$",
                        result.stderr,
                        re.MULTILINE,
                    )
                    self.assertEqual(len(passed), 10, result.stderr)
                    self.assertEqual(set(passed), CONTRACT_CHECKS, result.stderr)

    def test_canvas_tool_returns_the_canvas(self):
        """Scenario: Given a workshop canvas with six beats and valid evidence labels, then the canvas tool returns that canvas and names the story canvas page"""
        minimal = canvas()
        with_draft = canvas()
        with_draft.update({
            "title": "A second story: proof before promises",
            "draft": "A draft with its original caveat.",
            "status": "draft",
            "angles": [
                {
                    "id": "proof-first",
                    "title": "Proof before promises",
                    "pitch": "Keep the caveat beside the claim.",
                },
                {
                    "id": "writer-control",
                    "title": "The writer decides",
                    "pitch": "Show the evidence before choosing an angle.",
                },
            ],
            "gaps": ["The proposed benefit needs a measured result."],
        })
        with_draft["beats"]["I"]["note"] = "No measured outcome is claimed."
        with_extras = copy.deepcopy(with_draft)
        with_extras["unlisted_goal_field"] = "discard this"
        for beat in with_extras["beats"].values():
            beat["unlisted_goal_field"] = "discard this too"
        for angle in with_extras["angles"]:
            angle["unlisted_goal_field"] = "discard this as well"

        for label, args, expected in (
            ("minimal", minimal, minimal),
            ("draft and note", with_draft, with_draft),
            ("unknown fields removed", with_extras, with_draft),
        ):
            with self.subTest(case=label):
                result = read_json(run_candidate(
                    ["node", "--input-type=module", "-e", CANVAS_CALL],
                    json.dumps(args),
                ))
                self.assertIsInstance(result, dict)
                self.assertFalse(result.get("isError", False), result)
                self.assertEqual(result.get("structuredContent"), expected)
                self.assertEqual(
                    result.get("_meta", {}).get("ui", {}).get("resourceUri"),
                    "ui://storify/canvas.html",
                )
                content = result.get("content")
                self.assertIsInstance(content, list)
                self.assertEqual(len(content), 1)
                self.assertEqual(content[0].get("type"), "text")
                summary = content[0].get("text")
                self.assertIsInstance(summary, str)
                self.assertTrue(summary.strip())
                self.assertEqual(len(summary.splitlines()), 1)

    def test_canvas_tool_refuses_quick_mode(self):
        """Scenario: Given a canvas whose mode is quick, then the canvas tool refuses it and names the field"""
        args = canvas()
        args["mode"] = "quick"
        result = read_json(run_candidate(
            ["node", "--input-type=module", "-e", CANVAS_CALL],
            json.dumps(args),
        ))
        self.assertIsInstance(result, dict)
        self.assertIs(result.get("isError"), True, result)
        self.assertNotIn("structuredContent", result)
        content = result.get("content")
        self.assertIsInstance(content, list)
        self.assertEqual(len(content), 1)
        self.assertEqual(content[0].get("type"), "text")
        self.assertIsInstance(content[0].get("text"), str)
        self.assertRegex(content[0]["text"], r"\bmode\b")

    def test_host_lists_both_apps(self):
        """Scenario: Given the host's entry point, then its tool list holds the story canvas tool and every SEO research tool"""
        response = read_json(run_candidate(
            ["node", "--input-type=module", "-e", HOST_LIST],
        ))
        self.assertEqual(response.get("status"), 200, response)
        message = response.get("json")
        self.assertIsInstance(message, dict)
        self.assertEqual(message.get("jsonrpc"), "2.0")
        self.assertEqual(message.get("id"), 1)
        self.assertNotIn("error", message)
        tools = message.get("result", {}).get("tools")
        self.assertIsInstance(tools, list)
        names = [tool.get("name") for tool in tools]
        self.assertCountEqual(names, [*SEO_SCHEMAS, "open_story_canvas"])
        by_name = {tool["name"]: tool for tool in tools}
        for name, schema in SEO_SCHEMAS.items():
            with self.subTest(tool=name):
                self.assertEqual(by_name[name].get("inputSchema"), schema)

    def test_seo_server_still_lists_its_dashboard(self):
        """Scenario: Given the SEO research server on its own, then it still lists its dashboard tool"""
        request = {"jsonrpc": "2.0", "id": 1, "method": "tools/list"}
        message = read_json(run_candidate(
            ["node", "plugins/seo-research/server/index.mjs"],
            json.dumps(request) + "\n",
        ))
        self.assertEqual(message.get("jsonrpc"), "2.0")
        self.assertEqual(message.get("id"), 1)
        self.assertNotIn("error", message)
        tools = message.get("result", {}).get("tools")
        self.assertIsInstance(tools, list)
        dashboards = [
            tool for tool in tools if tool.get("name") == "open_dashboard"
        ]
        self.assertEqual(len(dashboards), 1, tools)
        self.assertEqual(
            dashboards[0].get("inputSchema"),
            SEO_SCHEMAS["open_dashboard"],
        )
        self.assertEqual(
            dashboards[0].get("_meta", {}).get("ui", {}).get("resourceUri"),
            "ui://seo-research/dashboard",
        )


if __name__ == "__main__":
    unittest.main()
