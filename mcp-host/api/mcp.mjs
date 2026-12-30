// The shared host (STO-002): POST /mcp/<token> (vercel.json rewrites it here) answers for every app in ../apps.mjs.
// MCP streamable HTTP for claude.ai connectors. JSON responses only, no SSE stream and no session.
// It becomes the serving entry point at the switch; until then plugins/seo-research/server/api/mcp.mjs serves.
import { timingSafeEqual } from "node:crypto";
import { loadApps } from "../apps.mjs";
// apps.mjs loads each app by a path it works out at run time, which Vercel's file tracing can't follow.
// These two imports are what put the apps' modules in the function; a test holds them equal to the list.
import "../../plugins/seo-research/server/app.mjs";
import "../../plugins/storify/app/canvas.mjs";
import { supabaseStore } from "../../plugins/seo-research/server/store-supabase.mjs";
import { composio, researchTopic, checkSite, suggestSite } from "../../plugins/seo-research/server/research.mjs";

const SERVER = { name: "moxywolf-mcp", version: "0.1.0" };
const PROTOCOL = "2025-06-18";
const SUPPORTED = ["2025-06-18", "2025-03-26", "2024-11-05"];
// seo-research's own sentences, unchanged, then one for the story canvas.
const INSTRUCTIONS = "seo-research reads and edits its own data. run_topic_research and run_site_check are paid: the server runs them through Composio within the org's $25 month cap, for the dashboard's buttons. In chat, paid research runs through the plugin's skills, which ask about cost first. open_story_canvas shows a STORIFY story canvas from what it is given: it has no model, stores nothing and costs nothing.";

// seo-research's context, as its own entry point builds it. composioRunner and afterAnswer are copies of the two in
// plugins/seo-research/server/api/mcp.mjs, which is removed after the switch (STO-002 criterion 6).
// What Composio charged rides on the result, or on the error when a run fails part way.
async function charged(c, run) {
  try { return { snapshot: { ...(await run(c)), billed_via: c.via }, usd: c.spent(), calls: c.calls(), via: c.via }; }
  catch (e) { e.usd = c.spent(); e.calls = c.calls(); e.via = c.via; throw e; }
}
// 250 s for the Composio calls leaves room inside Vercel's 300 s for the store writes.
export const composioRunner = (make = () => composio(undefined, undefined, { deadline: Date.now() + 250000 })) => ({
  topic: (topic) => charged(make(), (c) => researchTopic(topic, c)),
  site: (domain, check, site) => charged(make(), (c) => checkSite(domain, check, site, c)),
  suggest: (domain, kind, ctx) => charged(make(), (c) => suggestSite(domain, kind, ctx, c)),
});

// Vercel's waitUntil, read the way @vercel/functions reads it, so the host keeps no dependency.
export function afterAnswer(g = globalThis) {
  const wait = g[Symbol.for("@vercel/request-context")]?.get?.()?.waitUntil;
  return typeof wait === "function" ? (p) => wait(p) : null;
}

// The store is built on its first use, so a request no store serves (the story canvas, a tool list)
// reads no Supabase setting.
function lazyStore(make) {
  let store;
  const get = () => (store ??= make());
  return { all: () => get().all(), insert: (...a) => get().insert(...a), cas: (...a) => get().cas(...a) };
}

export function tokenOk(given, expected) {
  if (!expected || typeof given !== "string") return false;
  const a = Buffer.from(given), b = Buffer.from(expected);
  return a.length === b.length && timingSafeEqual(a, b);
}

// One load for the life of the function. A duplicate tool or resource rejects here, so nothing is answered.
let loaded;
const mounted = () => (loaded ??= loadApps());

// The same JSON-RPC shapes seo-research's handle() answers with. `ctx` is never read here: it goes to the app
// that owns the tool, and to no other.
async function handle(msg, host, ctx) {
  if (!msg || typeof msg !== "object") return null;
  const { id, method } = msg;
  const params = msg.params && typeof msg.params === "object" ? msg.params : {};
  const ok = (result) => ({ jsonrpc: "2.0", id, result });
  const fail = (code, message) => ({ jsonrpc: "2.0", id, error: { code, message } });
  if (method === undefined) return null; // a response to us; we send no requests
  if (id === undefined || id === null) return null; // notifications need no answer
  switch (method) {
    case "initialize":
      return ok({
        protocolVersion: SUPPORTED.includes(params.protocolVersion) ? params.protocolVersion : PROTOCOL,
        capabilities: { tools: { listChanged: false }, resources: { listChanged: false } },
        // The commit this deployment was built from, so a caller can bind what answered to a reviewed head.
        serverInfo: { ...SERVER, commit: process.env.VERCEL_GIT_COMMIT_SHA || null },
        instructions: INSTRUCTIONS,
      });
    case "ping":
      return ok({});
    case "tools/list":
      return ok({ tools: host.tools });
    case "tools/call":
      try {
        return ok(await host.call(params.name, params.arguments || {}, ctx));
      } catch (e) {
        return ok({ content: [{ type: "text", text: `server error: ${e.message}` }], isError: true });
      }
    case "resources/list":
      return ok({ resources: host.resources.map((r) => ({ uri: r.uri, name: r.name ?? r.uri, mimeType: r.mimeType })) });
    case "resources/templates/list":
      return ok({ resourceTemplates: [] });
    case "resources/read": {
      const found = host.resources.find((r) => r.uri === params.uri);
      if (!found) return fail(-32002, `unknown resource ${params.uri}`);
      const { name, ...content } = found;
      return ok({ contents: [content] });
    }
    default:
      return fail(-32601, `method not found: ${method}`);
  }
}

export async function mcpResponse(body, store, runner = null, defer = null) {
  const host = await mounted();
  const ctx = { store, runner, defer };
  const batch = Array.isArray(body);
  const replies = (await Promise.all((batch ? body : [body]).map((m) => handle(m, host, ctx)))).filter(Boolean);
  if (!replies.length) return { status: 202, json: null };
  return { status: 200, json: batch ? replies : replies[0] };
}

export default async function handler(req, res) {
  if (!tokenOk(req.query?.token, process.env.SEO_RESEARCH_TOKEN)) return res.status(404).end();
  if (req.method !== "POST") return res.status(405).setHeader("Allow", "POST").end();
  let body = req.body;
  if (typeof body === "string") {
    try { body = JSON.parse(body); } catch { return res.status(400).json({ jsonrpc: "2.0", id: null, error: { code: -32700, message: "parse error" } }); }
  }
  const out = await mcpResponse(body, lazyStore(() => supabaseStore(req.query.token)), composioRunner(), afterAnswer());
  if (out.json === null) return res.status(202).end();
  return res.status(200).json(out.json);
}
