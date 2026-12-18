// MCP streamable HTTP for claude.ai connectors: POST /mcp/<token> (vercel.json rewrites it here).
// JSON responses only, no SSE stream and no session: every tool call is one request.
import { timingSafeEqual } from "node:crypto";
import { handle } from "../index.mjs";
import { supabaseStore } from "../store-supabase.mjs";
import { composio, researchTopic, checkSite, suggestSite } from "../research.mjs";

// Paid runs, made here so index.mjs stays free of network code: each run gets its own Composio session
// and reports what Composio charged.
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

// Vercel's waitUntil, read the way @vercel/functions reads it, so the server keeps no dependency.
// Without it (not on Vercel) a run answers when it is finished.
export function afterAnswer(g = globalThis) {
  const wait = g[Symbol.for("@vercel/request-context")]?.get?.()?.waitUntil;
  return typeof wait === "function" ? (p) => wait(p) : null;
}

export function tokenOk(given, expected) {
  if (!expected || typeof given !== "string") return false;
  const a = Buffer.from(given), b = Buffer.from(expected);
  return a.length === b.length && timingSafeEqual(a, b);
}

export async function mcpResponse(body, store, runner = null, defer = null) {
  const batch = Array.isArray(body);
  const replies = (await Promise.all((batch ? body : [body]).map((m) => handle(m, store, runner, defer)))).filter(Boolean);
  // The commit this deployment was built from, so a caller can bind what answered to a reviewed head.
  for (const r of replies) if (r.result?.serverInfo) r.result.serverInfo.commit = process.env.VERCEL_GIT_COMMIT_SHA || null;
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
  const out = await mcpResponse(body, supabaseStore(req.query.token), composioRunner(), afterAnswer());
  if (out.json === null) return res.status(202).end();
  return res.status(200).json(out.json);
}
