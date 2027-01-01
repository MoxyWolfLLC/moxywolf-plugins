#!/usr/bin/env python3
"""STO-002 criterion 7, against the deployed host, the way claude.ai calls a connector.

Reads SEO_RESEARCH_URL (https://<host>/mcp/<token>) from the environment, as
plugins/seo-research/tests/check_deployed.py does, and never prints it, the host or the token.
Writes nothing: tools/list, then resources/read for the dashboard and for the story canvas, and then for the
address open_story_canvas names, which must return the same page and carry that page's hash.
With HOST_TOOLS_BEFORE set to comma-separated tool names, tools/list must hold each of them too.
Exits 0 when every step holds, and 1 on the first that doesn't, with that step on stderr.
Run it by hand after the switch. It is not one of the repository's suites.
"""
import hashlib
import json
import os
import re
import sys
import urllib.error
import urllib.parse
import urllib.request

APP_MIME = "text/html;profile=mcp-app"
CANVAS = "ui://storify/canvas.html"
RESOURCES = ["ui://seo-research/dashboard", CANVAS]


def fail(step, detail=""):
    print(f"FAIL {step}{': ' + detail if detail else ''}", file=sys.stderr)
    sys.exit(1)


def passed(step, detail=""):
    print(f"PASS {step}{': ' + detail if detail else ''}")


URL = os.environ.get("SEO_RESEARCH_URL")
if not URL:
    fail("read the address", "SEO_RESEARCH_URL is not set")
if not re.fullmatch(r"https://[^/\s]+/mcp/[^/\s]+", URL):
    fail("read the address", "SEO_RESEARCH_URL is not of the form https://<host>/mcp/<token>")
try:  # the form above lets a host through that can't be parsed, such as an unclosed bracket
    HOST_OK = bool(urllib.parse.urlsplit(URL).hostname)
except ValueError:
    HOST_OK = False
if not HOST_OK:
    fail("read the address", "SEO_RESEARCH_URL is not of the form https://<host>/mcp/<token>")


def post(step, msg):
    """One JSON-RPC call. A failure names the step and the kind of error, never the address."""
    try:
        req = urllib.request.Request(URL, json.dumps(msg).encode(), {"Content-Type": "application/json", "Accept": "application/json, text/event-stream"})
        with urllib.request.urlopen(req, timeout=30) as r:
            return r.status, json.loads(r.read().decode() or "null")
    except urllib.error.HTTPError as e:
        return e.code, None
    except Exception as e:  # no route, a time-out, an answer that isn't JSON
        fail(step, f"no usable answer ({type(e).__name__})")


def part(answer, *keys):
    """answer[k1][k2]..., or None as soon as a level is not an object: any JSON shape is safe to ask."""
    for key in keys:
        answer = answer.get(key) if isinstance(answer, dict) else None
    return answer


step = "tools/list shows open_story_canvas"
status, answer = post(step, {"jsonrpc": "2.0", "id": 1, "method": "tools/list"})
tools = part(answer, "result", "tools")
if status != 200 or not isinstance(tools, list):
    fail(step, f"status {status}, no tool list")
names = sorted(str(t.get("name")) for t in tools if isinstance(t, dict))
if "open_story_canvas" not in names:
    fail(step, f"{len(names)} tools, open_story_canvas is not one of them: {names}")
passed(step, f"{len(names)} tools")

before = [n.strip() for n in os.environ.get("HOST_TOOLS_BEFORE", "").split(",") if n.strip()]
if before:
    step = "tools/list keeps every tool listed before the switch"
    gone = sorted(set(before) - set(names))
    if gone:
        fail(step, f"missing: {gone}")
    passed(step, f"{len(before)} names")


def read(step, n, uri):
    """resources/read of one address: its text, once the answer is one MCP Apps page under that address."""
    status, answer = post(step, {"jsonrpc": "2.0", "id": n, "method": "resources/read", "params": {"uri": uri}})
    contents = part(answer, "result", "contents")
    if status != 200 or not isinstance(contents, list) or len(contents) != 1 or not isinstance(contents[0], dict):
        fail(step, f"status {status}, not one entry in contents")
    entry = contents[0]
    text = entry.get("text") if isinstance(entry.get("text"), str) else ""
    if entry.get("uri") != uri or entry.get("mimeType") != APP_MIME or "<html" not in text.lower():
        fail(step, f"mimeType {entry.get('mimeType')!r}, {len(text)} characters")
    return text


pages = {}
for n, uri in enumerate(RESOURCES, start=2):
    step = f"resources/read {uri}"
    pages[uri] = read(step, n, uri)
    passed(step, f"{APP_MIME}, {len(pages[uri])} characters")

# The address the tool names changes with the page, so a client can't draw it from a copy it kept of an older page.
step = "resources/read the address open_story_canvas names"
named = next((part(t, "_meta", "ui", "resourceUri") for t in tools if isinstance(t, dict) and t.get("name") == "open_story_canvas"), None)
if not isinstance(named, str):
    fail(step, "tools/list names no address for open_story_canvas")
page = read(step, len(RESOURCES) + 2, named)
if page != pages[CANVAS]:
    fail(step, f"{named} returns another page than {CANVAS}")
if named != f"ui://storify/canvas-{hashlib.sha256(page.encode('utf-8', 'surrogatepass')).hexdigest()[:12]}.html":
    fail(step, f"{named} does not carry the hash of the page it returns")
passed(step, f"{named}, the same {len(page)} characters as {CANVAS}")

print("all deployed host checks passed")
