#!/usr/bin/env node
// seo-research dashboard server: a small MCP server over stdio.
//
// It serves the dashboard as an MCP app (ui://seo-research/dashboard) and reads and writes the
// plugin's data folder (references/snapshots.md). It opens no network connection, holds no key and
// reads only two environment variables: SEO_RESEARCH_DATA (a folder path) and HOME. Paid data is
// never fetched here: a Research or Run press in the dashboard sends a chat message, and Claude runs
// the skill, which asks about cost first.
//
// No dependencies: the MCP wire is newline-delimited JSON-RPC 2.0 on stdin and stdout, which this
// file speaks directly, so the plugin needs no install step before it starts.

import fs from "node:fs";
import path from "node:path";
import os from "node:os";
import { fileURLToPath } from "node:url";

const SERVER = { name: "seo-research", version: "0.1.0" };
const PROTOCOL = "2025-06-18";
const SUPPORTED = ["2025-06-18", "2025-03-26", "2024-11-05"];
const UI_URI = "ui://seo-research/dashboard";
const UI_MIME = "text/html;profile=mcp-app";
const CAP_USD = 25;
const ASK_USD = 1;
const HERE = path.dirname(fileURLToPath(import.meta.url));
const DATA_TAIL = path.join("Projects", "MW Plugins", "seo-research-data");

// ---------- the data folder ----------

export function dataDir(env = process.env) {
  if (env.SEO_RESEARCH_DATA) return path.resolve(env.SEO_RESEARCH_DATA);
  const home = env.HOME || os.homedir();
  const candidates = [];
  const cloud = path.join(home, "Library", "CloudStorage");
  try {
    for (const d of fs.readdirSync(cloud)) {
      if (!d.startsWith("GoogleDrive")) continue;
      candidates.push(path.join(cloud, d, "Shared drives", "GitHub", DATA_TAIL));
      candidates.push(path.join(cloud, d, "My Drive", "GitHub", DATA_TAIL));
    }
  } catch { /* not a Mac with Google Drive */ }
  candidates.push(path.join(home, "GitHub", DATA_TAIL));
  for (const c of candidates) if (isDir(c)) return c;
  for (const c of candidates) if (isDir(path.dirname(c))) return c; // MW Plugins exists: create on first write
  return null;
}

function isDir(p) { try { return fs.statSync(p).isDirectory(); } catch { return false; } }
function readJson(p, fallback) { try { return JSON.parse(fs.readFileSync(p, "utf8")); } catch { return fallback; } }
function writeJson(p, obj) {
  fs.mkdirSync(path.dirname(p), { recursive: true });
  const tmp = `${p}.tmp-${process.pid}`;
  fs.writeFileSync(tmp, JSON.stringify(obj, null, 2) + "\n");
  fs.renameSync(tmp, p);
}

export function slugify(name) {
  return String(name).toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-+|-+$/g, "");
}

export function normDomain(d) {
  const s = String(d).trim().toLowerCase().replace(/^https?:\/\//, "").replace(/\/.*$/, "").replace(/^www\./, "");
  return /^[a-z0-9]([a-z0-9-]*[a-z0-9])?(\.[a-z0-9]([a-z0-9-]*[a-z0-9])?)+$/.test(s) ? s : null;
}

const SNAP_RE = /^\d{4}-\d{2}-\d{2}(-\d+)?\.json$/;
const snapKey = (f) => { const m = f.match(/^(\d{4}-\d{2}-\d{2})(?:-(\d+))?\.json$/); return `${m[1]}-${String(m[2] || 1).padStart(4, "0")}`; };

export function listSnapshots(folder) {
  let files = [];
  try { files = fs.readdirSync(folder).filter((f) => SNAP_RE.test(f)); } catch { return []; }
  return files.sort((a, b) => (snapKey(a) < snapKey(b) ? 1 : -1)).map((f) => path.join(folder, f));
}

function needData(dir) {
  if (!dir) throw new ToolError("No seo-research data folder found. Set SEO_RESEARCH_DATA to the folder, or create Projects/MW Plugins/seo-research-data in the GitHub folder on Google Drive (references/snapshots.md).");
  return dir;
}

class ToolError extends Error {}

// ---------- topics, sites, spend ----------

const topicsFile = (dir) => path.join(dir, "topics.json");
const sitesFile = (dir) => path.join(dir, "sites.json");
const loadTopics = (dir) => { const t = readJson(topicsFile(dir), null); return t && Array.isArray(t.topics) ? t : { version: 1, topics: [] }; };
const loadSites = (dir) => { const s = readJson(sitesFile(dir), null); return s && Array.isArray(s.sites) ? s : { version: 1, sites: [] }; };

function val(x) { return x && typeof x === "object" && "value" in x ? x.value : x; }

export function topicSummary(snap) {
  if (!snap) return null;
  const m = snap.metrics || {};
  return {
    last_run: String(snap.run_at || "").slice(0, 10) || null,
    monthly_searches: val(m.monthly_searches) ?? null,
    change_pct: m.trend_12m && typeof m.trend_12m.change_pct === "number" ? m.trend_12m.change_pct : null,
    awareness: snap.awareness || null,
  };
}

function listTopics(dir) {
  const file = dir ? loadTopics(dir) : { topics: [], hidden: [] };
  const saved = file.topics;
  const hidden = new Set((Array.isArray(file.hidden) ? file.hidden : []).map((h) => slugify(h)));
  const bySlug = new Map();
  for (const t of saved) {
    const slug = slugify(t.slug || t.name || "");
    if (slug) bySlug.set(slug, { ...t, slug });
  }
  const root = dir ? path.join(dir, "topics") : null;
  if (root) {
    let folders = [];
    try { folders = fs.readdirSync(root).filter((f) => isDir(path.join(root, f))); } catch { /* none yet */ }
    for (const slug of folders) if (!bySlug.has(slug) && !hidden.has(slug)) bySlug.set(slug, { name: slug, slug, group: "Unsorted", saved_at: null });
  }
  return [...bySlug.values()].map((t) => {
    const latest = root ? listSnapshots(path.join(root, t.slug))[0] : null;
    const snap = latest ? readJson(latest, null) : null;
    return { ...t, name: snap?.topic || t.name, ...(topicSummary(snap) || { last_run: null, monthly_searches: null, change_pct: null, awareness: null }) };
  });
}

const CHECKS = ["rank", "links", "gap", "crawl", "ai"];

function listSites(dir) {
  const sites = dir ? loadSites(dir).sites : [];
  return sites.filter((s) => s && normDomain(s.domain || "")).map((s0) => {
    const s = { ...s0, domain: normDomain(s0.domain) };
    const latest = {};
    for (const c of CHECKS) {
      const f = listSnapshots(path.join(dir, "sites", s.domain, c))[0];
      latest[c] = f ? { date: path.basename(f, ".json"), ...pickSiteSummary(c, readJson(f, {})) } : null;
    }
    return { ...s, latest };
  });
}

function pickSiteSummary(check, snap) {
  if (check === "rank") return { avg_position: val(snap.avg_position) ?? null };
  if (check === "links") return { backlinks: val(snap.backlinks) ?? null, referring_domains: val(snap.referring_domains) ?? null };
  if (check === "crawl") return { pages_crawled: val(snap.pages_crawled) ?? null, broken_pages: val(snap.broken_pages) ?? null };
  return {};
}

export function monthOf(date = new Date()) { return date.toISOString().slice(0, 7); }

export function spend(dir, month = monthOf()) {
  const lines = [];
  if (dir) {
    try {
      for (const raw of fs.readFileSync(path.join(dir, "spend", `${month}.jsonl`), "utf8").split("\n")) {
        if (!raw.trim()) continue;
        try { lines.push(JSON.parse(raw)); } catch { /* a broken line is skipped, not counted */ }
      }
    } catch { /* no spend this month */ }
  }
  const cost = (l) => (typeof l.actual_usd === "number" ? l.actual_usd : typeof l.estimated_usd === "number" ? l.estimated_usd : 0);
  const total = Math.round(lines.reduce((a, l) => a + cost(l), 0) * 1e4) / 1e4;
  return { month, total_usd: total, cap_usd: CAP_USD, ask_over_usd: ASK_USD, left_usd: Math.max(0, Math.round((CAP_USD - total) * 1e4) / 1e4), runs: lines.length };
}

function num(x, name, { optional = false } = {}) {
  if (x === undefined || x === null) { if (optional) return null; throw new ToolError(`${name} is required`); }
  if (typeof x !== "number" || !Number.isFinite(x) || x < 0 || x > 1000) throw new ToolError(`${name} must be a number from 0 to 1000`);
  return x;
}

function str(x, name, max = 200) {
  if (typeof x !== "string" || !x.trim()) throw new ToolError(`${name} is required`);
  if (x.length > max) throw new ToolError(`${name} is longer than ${max} characters`);
  return x.trim();
}

// ---------- tools ----------

const UI_META = { ui: { resourceUri: UI_URI }, "ui/resourceUri": UI_URI };

export const TOOLS = [
  {
    name: "open_dashboard",
    title: "Open the SEO research dashboard",
    description: "Opens the seo-research dashboard: topic search first, saved topics, my sites, and spend against the $25 monthly cap. Reads files only; never spends. Also returns the same numbers as text.",
    inputSchema: { type: "object", properties: { topic: { type: "string", description: "Topic to show first" }, tab: { type: "string", enum: ["topic", "sites"] } }, additionalProperties: false },
    annotations: { readOnlyHint: true, openWorldHint: false },
    _meta: UI_META,
  },
  {
    name: "get_snapshots",
    title: "Read saved snapshots",
    description: "Reads the seo-research data folder. kind=topics lists saved topics with their latest numbers; kind=topic returns a topic's newest snapshots (name required); kind=sites lists my sites; kind=site returns a site's newest snapshots for one check (name and check required). Reads files only.",
    inputSchema: { type: "object", properties: { kind: { type: "string", enum: ["topics", "topic", "sites", "site"] }, name: { type: "string" }, check: { type: "string", enum: CHECKS }, limit: { type: "integer", minimum: 1, maximum: 20 } }, required: ["kind"], additionalProperties: false },
    annotations: { readOnlyHint: true, openWorldHint: false },
  },
  {
    name: "get_spend",
    title: "Read this month's spend",
    description: "Totals this month's seo-research spend from the spend log against the $25 cap. Every paid skill calls this before it runs.",
    inputSchema: { type: "object", properties: { month: { type: "string", pattern: "^\\d{4}-\\d{2}$" } }, additionalProperties: false },
    annotations: { readOnlyHint: true, openWorldHint: false },
  },
  {
    name: "log_spend",
    title: "Log a paid run",
    description: "Appends one line to this month's spend log after a paid run: the skill, the target, the estimate, the actual cost if Composio stated one, and the calls.",
    inputSchema: { type: "object", properties: { skill: { type: "string" }, target: { type: "string" }, estimated_usd: { type: "number" }, actual_usd: { type: "number" }, calls: { type: "array", items: { type: "object", properties: { slug: { type: "string" }, count: { type: "integer" }, usd: { type: "number" } }, required: ["slug"] } } }, required: ["skill", "target", "estimated_usd"], additionalProperties: false },
    annotations: { readOnlyHint: false, openWorldHint: false },
  },
  {
    name: "save_topic",
    title: "Save, group or remove a topic",
    description: "Edits topics.json only: add a topic, move it to a group, or remove it. Free; runs nothing.",
    inputSchema: { type: "object", properties: { action: { type: "string", enum: ["add", "remove", "group"] }, name: { type: "string" }, group: { type: "string" } }, required: ["action", "name"], additionalProperties: false },
    annotations: { readOnlyHint: false, openWorldHint: false },
  },
  {
    name: "save_site",
    title: "Edit my sites",
    description: "Edits sites.json only: add or remove a site, or add or remove a site's keyword, competitor or AI prompt. Free; runs nothing.",
    inputSchema: { type: "object", properties: { action: { type: "string", enum: ["add", "remove", "add_keyword", "remove_keyword", "add_competitor", "remove_competitor", "add_prompt", "remove_prompt"] }, domain: { type: "string" }, value: { type: "string" } }, required: ["action", "domain"], additionalProperties: false },
    annotations: { readOnlyHint: false, openWorldHint: false },
  },
];

function dashboardState(dir, args = {}) {
  const topics = listTopics(dir);
  const sites = dir ? listSites(dir) : [];
  const wanted = args.topic ? slugify(args.topic) : null;
  const pick = (wanted && topics.find((t) => t.slug === wanted)) || [...topics].filter((t) => t.last_run).sort((a, b) => (a.last_run < b.last_run ? 1 : -1))[0] || null;
  let selected = null;
  if (pick) {
    const files = listSnapshots(path.join(dir, "topics", pick.slug));
    let snapshot = files[0] ? readJson(files[0], null) : null;
    const aud = listSnapshots(path.join(dir, "topics", pick.slug, "audience"))[0];
    const audSnap = aud ? readJson(aud, null) : null;
    if (audSnap && audSnap.audience && snapshot && String(audSnap.run_at || "") > String(snapshot.run_at || "")) {
      snapshot = { ...snapshot, audience: audSnap.audience, audience_read_at: String(audSnap.run_at).slice(0, 10) };
    } else if (audSnap && audSnap.audience && !snapshot) {
      snapshot = { topic: audSnap.topic || pick.name, run_at: audSnap.run_at, audience_only: true, audience: audSnap.audience, audience_read_at: String(audSnap.run_at || "").slice(0, 10), changes_since: audSnap.changes_since };
    }
    selected = { slug: pick.slug, name: pick.name, snapshot, runs: files.length };
  }
  return { data_dir: dir, tab: args.tab === "sites" ? "sites" : "topic", spend: spend(dir), topics, sites, selected };
}

export function dashboardText(state) {
  const s = state.spend;
  const out = [`SEO research: $${s.total_usd.toFixed(2)} of $${s.cap_usd} spent in ${s.month}, $${s.left_usd.toFixed(2)} left.`];
  if (!state.data_dir) out.push("No data folder yet; the first topic-research run creates it.");
  out.push(`${state.topics.length} saved topic(s), ${state.sites.length} site(s).`);
  const snap = state.selected?.snapshot;
  if (snap) {
    const sum = topicSummary(snap);
    const aw = snap.awareness?.stage ? `, ${snap.awareness.stage} (${snap.awareness.score} of 5)` : "";
    out.push(`${snap.topic}: ${sum.monthly_searches ?? "no figure"} searches a month${sum.change_pct != null ? `, ${sum.change_pct >= 0 ? "up" : "down"} ${Math.abs(sum.change_pct)}% over 12 months` : ""}${aw}, run ${sum.last_run}.`);
    for (const l of snap.changes_since?.lines || []) out.push(`- ${l}`);
  } else if (state.selected) {
    out.push(`${state.selected.name} has no snapshot yet.`);
  }
  for (const t of state.topics.slice(0, 8)) out.push(`- ${t.name} (${t.group || "Unsorted"}): ${t.monthly_searches ?? "not run"}${t.awareness?.stage ? `, ${t.awareness.stage}` : ""}`);
  if (state.topics.length > 8) out.push(`… and ${state.topics.length - 8} more in the dashboard.`);
  out.push("To research a topic, say “Research <topic>”. Runs ask about cost first.");
  return out.join("\n");
}

export function callTool(name, args = {}, env = process.env) {
  const dir = dataDir(env);
  switch (name) {
    case "open_dashboard": {
      const state = dashboardState(dir, args);
      return { content: [{ type: "text", text: dashboardText(state) }], structuredContent: state, _meta: UI_META };
    }
    case "get_snapshots": {
      const limit = Math.min(20, Math.max(1, args.limit || 1));
      let result;
      if (args.kind === "topics") result = { topics: listTopics(dir) };
      else if (args.kind === "sites") result = { sites: dir ? listSites(dir) : [] };
      else if (args.kind === "topic") {
        const slug = slugify(str(args.name, "name"));
        result = { slug, snapshots: dir ? listSnapshots(path.join(dir, "topics", slug)).slice(0, limit).map((f) => ({ file: path.basename(f), data: readJson(f, null) })) : [] };
      } else if (args.kind === "site") {
        const domain = normDomain(str(args.name, "name"));
        if (!domain) throw new ToolError("name must be a domain like example.com");
        if (!CHECKS.includes(args.check)) throw new ToolError(`check must be one of ${CHECKS.join(", ")}`);
        result = { domain, check: args.check, snapshots: dir ? listSnapshots(path.join(dir, "sites", domain, args.check)).slice(0, limit).map((f) => ({ file: path.basename(f), data: readJson(f, null) })) : [] };
      } else throw new ToolError("kind must be topics, topic, sites or site");
      return { content: [{ type: "text", text: JSON.stringify(result) }], structuredContent: result };
    }
    case "get_spend": {
      if (args.month !== undefined && !/^\d{4}-\d{2}$/.test(args.month)) throw new ToolError("month must look like 2026-12");
      const s = spend(dir, args.month || monthOf());
      return { content: [{ type: "text", text: `$${s.total_usd.toFixed(2)} of $${s.cap_usd} spent in ${s.month} across ${s.runs} run(s); $${s.left_usd.toFixed(2)} left. Ask before any run over $${s.ask_over_usd}.` }], structuredContent: s };
    }
    case "log_spend": {
      const d = needData(dir);
      const line = {
        at: new Date().toISOString(),
        skill: str(args.skill, "skill", 60),
        target: str(args.target, "target"),
        estimated_usd: num(args.estimated_usd, "estimated_usd"),
        actual_usd: num(args.actual_usd, "actual_usd", { optional: true }),
        calls: Array.isArray(args.calls) ? args.calls.slice(0, 100).map((c) => ({ slug: str(c.slug, "slug", 120), count: Number.isInteger(c.count) ? c.count : 1, usd: num(c.usd, "usd", { optional: true }) })) : [],
      };
      const month = line.at.slice(0, 7);
      fs.mkdirSync(path.join(d, "spend"), { recursive: true });
      fs.appendFileSync(path.join(d, "spend", `${month}.jsonl`), JSON.stringify(line) + "\n");
      const s = spend(d, month);
      return { content: [{ type: "text", text: `Logged. $${s.total_usd.toFixed(2)} of $${s.cap_usd} spent in ${month}; $${s.left_usd.toFixed(2)} left.` }], structuredContent: s };
    }
    case "save_topic": {
      const d = needData(dir);
      const name = str(args.name, "name", 120);
      const slug = slugify(name);
      if (!slug) throw new ToolError("name needs at least one letter or digit");
      const t = loadTopics(d);
      const i = t.topics.findIndex((x) => (x.slug || slugify(x.name)) === slug);
      t.hidden = (Array.isArray(t.hidden) ? t.hidden : []).filter((h) => slugify(h) !== slug);
      if (args.action === "add") {
        if (i < 0) t.topics.push({ name, slug, group: args.group ? str(args.group, "group", 60) : "Unsorted", saved_at: new Date().toISOString().slice(0, 10) });
      } else if (args.action === "group") {
        if (i < 0) throw new ToolError(`${name} isn't saved`);
        t.topics[i].group = str(args.group, "group", 60);
      } else if (args.action === "remove") {
        if (i >= 0) t.topics.splice(i, 1);
        t.hidden.push(slug); // its snapshots stay on disk; it just leaves My topics
      } else throw new ToolError("action must be add, group or remove");
      if (!t.hidden.length) delete t.hidden;
      writeJson(topicsFile(d), t);
      return { content: [{ type: "text", text: `topics.json now holds ${t.topics.length} topic(s). Nothing was run.` }], structuredContent: { topics: listTopics(d) } };
    }
    case "save_site": {
      const d = needData(dir);
      const domain = normDomain(str(args.domain, "domain"));
      if (!domain) throw new ToolError("domain must look like example.com");
      const s = loadSites(d);
      let site = s.sites.find((x) => x.domain === domain);
      const field = { add_keyword: "keywords", remove_keyword: "keywords", add_competitor: "competitors", remove_competitor: "competitors", add_prompt: "prompts", remove_prompt: "prompts" }[args.action];
      if (args.action === "add") {
        if (!site) s.sites.push({ domain, keywords: [], competitors: [], prompts: [], added_at: new Date().toISOString().slice(0, 10) });
      } else if (args.action === "remove") {
        s.sites = s.sites.filter((x) => x.domain !== domain);
      } else if (field) {
        if (!site) throw new ToolError(`${domain} isn't one of my sites; add it first`);
        let v = str(args.value, "value", 300);
        if (field === "competitors") { v = normDomain(v); if (!v) throw new ToolError("a competitor must look like example.com"); }
        site[field] = Array.isArray(site[field]) ? site[field] : [];
        if (args.action.startsWith("add_")) { if (!site[field].includes(v)) site[field].push(v); }
        else site[field] = site[field].filter((x) => x !== v);
      } else throw new ToolError("unknown action");
      writeJson(sitesFile(d), s);
      return { content: [{ type: "text", text: `sites.json now holds ${s.sites.length} site(s). Nothing was run.` }], structuredContent: { sites: listSites(d) } };
    }
    default:
      throw new ToolError(`unknown tool ${name}`);
  }
}

// ---------- the MCP wire ----------

export function handle(msg, env = process.env) {
  if (!msg || typeof msg !== "object") return null;
  const { id, method } = msg;
  const params = msg.params && typeof msg.params === "object" ? msg.params : {};
  const ok = (result) => ({ jsonrpc: "2.0", id, result });
  const fail = (code, message) => ({ jsonrpc: "2.0", id, error: { code, message } });
  if (method === undefined) return null; // a response to us; we send no requests
  if (id === undefined || id === null) return null; // notifications need no answer
  switch (method) {
    case "initialize":
      return ok({ protocolVersion: SUPPORTED.includes(params.protocolVersion) ? params.protocolVersion : PROTOCOL, capabilities: { tools: { listChanged: false }, resources: { listChanged: false } }, serverInfo: SERVER, instructions: "seo-research reads and edits its own data files. Paid research runs through the plugin's skills, which ask about cost first; this server never spends." });
    case "ping":
      return ok({});
    case "tools/list":
      return ok({ tools: TOOLS });
    case "tools/call":
      try {
        return ok(callTool(params.name, params.arguments || {}, env));
      } catch (e) {
        return ok({ content: [{ type: "text", text: e instanceof ToolError ? e.message : `seo-research server error: ${e.message}` }], isError: true });
      }
    case "resources/list":
      return ok({ resources: [{ uri: UI_URI, name: "SEO research dashboard", mimeType: UI_MIME }] });
    case "resources/templates/list":
      return ok({ resourceTemplates: [] });
    case "resources/read":
      if (params.uri !== UI_URI) return fail(-32002, `unknown resource ${params.uri}`);
      return ok({ contents: [{ uri: UI_URI, mimeType: UI_MIME, text: fs.readFileSync(path.join(HERE, "dashboard.html"), "utf8"), _meta: { ui: { prefersBorder: false } } }] });
    default:
      return fail(-32601, `method not found: ${method}`);
  }
}

function serve() {
  let buf = "";
  process.stdin.setEncoding("utf8");
  process.stdin.on("data", (chunk) => {
    buf += chunk;
    let nl;
    while ((nl = buf.indexOf("\n")) >= 0) {
      const line = buf.slice(0, nl).trim();
      buf = buf.slice(nl + 1);
      if (!line) continue;
      let msg;
      try { msg = JSON.parse(line); } catch { process.stdout.write(JSON.stringify({ jsonrpc: "2.0", id: null, error: { code: -32700, message: "parse error" } }) + "\n"); continue; }
      let reply;
      try { reply = handle(msg); } catch (e) {
        reply = msg && typeof msg === "object" && msg.id != null ? { jsonrpc: "2.0", id: msg.id, error: { code: -32603, message: `internal error: ${e.message}` } } : null;
      }
      if (reply) process.stdout.write(JSON.stringify(reply) + "\n");
    }
  });
  process.stdin.on("end", () => process.exit(0));
}

if (process.argv[1] && path.resolve(process.argv[1]) === fileURLToPath(import.meta.url)) serve();
