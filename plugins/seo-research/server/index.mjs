#!/usr/bin/env node
// seo-research dashboard server.
//
// It serves the dashboard as an MCP app (ui://seo-research/dashboard) and reads and writes the
// plugin's data: topics, sites, the spend log and dated snapshots (references/snapshots.md). The data
// is a map of relative paths to JSON bodies, held by a store. Hosted, the store is Supabase
// (store-supabase.mjs, used by mcp-host/api/mcp.mjs on Vercel). Run directly over stdio, the store is a folder
// (SEO_RESEARCH_DATA and only that; it never looks for the old Drive folder), which is how the tests run it. Paid data is never fetched here: a Research or
// Run press in the dashboard sends a chat message, and Claude runs the skill, which asks about cost first.
//
// No dependencies, and this file opens no network connection; the MCP wire is JSON-RPC 2.0.

import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const SERVER = { name: "seo-research", version: "0.4.0" };
const PROTOCOL = "2025-06-18";
const SUPPORTED = ["2025-06-18", "2025-03-26", "2024-11-05"];
const UI_URI = "ui://seo-research/dashboard";
const UI_MIME = "text/html;profile=mcp-app";
const CAP_USD = 25;
export const RUN_COST = { topic: 0.3, rank: 0.02, links: 0.03, crawl: 0.05, keywords: 0.15, competitors: 0.02 }; // estimates; the real charge is logged
const ASK_USD = 1;
const HERE = path.dirname(fileURLToPath(import.meta.url));
export const DASHBOARD_HTML = fs.readFileSync(path.join(HERE, "dashboard.html"), "utf8");

// ---------- the folder store (stdio and tests) ----------

// The folder the stdio harness uses: SEO_RESEARCH_DATA or nothing. It never falls back to the pre-SEO-002
// Drive folder, which is an archive now (references/snapshots.md).
export function dataDir(env = process.env) {
  return env.SEO_RESEARCH_DATA ? path.resolve(env.SEO_RESEARCH_DATA) : null;
}

function readJson(p, fallback) { try { return JSON.parse(fs.readFileSync(p, "utf8")); } catch { return fallback; } }
function writeJson(p, obj) {
  fs.mkdirSync(path.dirname(p), { recursive: true });
  const tmp = `${p}.tmp-${process.pid}`;
  fs.writeFileSync(tmp, JSON.stringify(obj, null, 2) + "\n");
  fs.renameSync(tmp, p);
}

const SPEND_FILE = /^spend\/(\d{4}-\d{2})\.jsonl$/;
const SPEND_KEY = /^spend\/(\d{4}-\d{2})\/[^/]+$/;

// A folder as a store: spend/<month>.jsonl lines appear as spend/<month>/<n> keys, every other .json file as its path.
export function folderStore(dir) {
  return {
    async all() {
      const files = new Map();
      if (!dir) return files;
      const walk = (rel) => {
        let entries = [];
        try { entries = fs.readdirSync(path.join(dir, rel), { withFileTypes: true }); } catch { return; }
        for (const e of entries) {
          const r = rel ? `${rel}/${e.name}` : e.name;
          if (e.isDirectory()) walk(r);
          else if (SPEND_FILE.test(r)) {
            const month = r.match(SPEND_FILE)[1];
            fs.readFileSync(path.join(dir, r), "utf8").split("\n").forEach((raw, i) => {
              if (!raw.trim()) return;
              try { files.set(`spend/${month}/${String(i).padStart(6, "0")}`, JSON.parse(raw)); } catch { /* a broken line is skipped, not counted */ }
            });
          } else if (r.endsWith(".json")) {
            const body = readJson(path.join(dir, r), undefined);
            if (body !== undefined) files.set(r, body);
          }
        }
      };
      walk("");
      return files;
    },
    // Write body only if the stored value is still `expected` (null: absent). One process, so no lock is needed.
    async cas(rel, expected, body) {
      needData(dir);
      if (JSON.stringify(readJson(path.join(dir, rel), null)) !== JSON.stringify(expected)) return false;
      writeJson(path.join(dir, rel), body);
      return true;
    },
    async insert(rel, body) {
      needData(dir);
      const m = rel.match(SPEND_KEY);
      if (m) {
        fs.mkdirSync(path.join(dir, "spend"), { recursive: true });
        fs.appendFileSync(path.join(dir, "spend", `${m[1]}.jsonl`), JSON.stringify(body) + "\n");
        return true;
      }
      const p = path.join(dir, rel);
      if (fs.existsSync(p)) return false;
      writeJson(p, body);
      return true;
    },
  };
}

function needData(dir) {
  if (!dir) throw new ToolError("No seo-research data folder found. Set SEO_RESEARCH_DATA to the folder (references/snapshots.md).");
  return dir;
}

export class ToolError extends Error {}

// ---------- reading the map ----------

export function slugify(name) {
  return String(name).toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-+|-+$/g, "");
}

export function normDomain(d) {
  const s = String(d).trim().toLowerCase().replace(/^https?:\/\//, "").replace(/\/.*$/, "").replace(/^www\./, "");
  return /^[a-z0-9]([a-z0-9-]*[a-z0-9])?(\.[a-z0-9]([a-z0-9-]*[a-z0-9])?)+$/.test(s) ? s : null;
}

const SNAP_RE = /^\d{4}-\d{2}-\d{2}(-\d+)?\.json$/;
const snapKey = (f) => { const m = f.match(/^(\d{4}-\d{2}-\d{2})(?:-(\d+))?\.json$/); return `${m[1]}-${String(m[2] || 1).padStart(4, "0")}`; };
const base = (p) => p.slice(p.lastIndexOf("/") + 1);

// Snapshot keys directly inside folder, newest first.
export function listSnapshots(F, folder) {
  const keys = [];
  for (const k of F.keys()) if (k.startsWith(folder + "/") && !k.slice(folder.length + 1).includes("/") && SNAP_RE.test(base(k))) keys.push(k);
  return keys.sort((a, b) => (snapKey(base(a)) < snapKey(base(b)) ? 1 : -1));
}

const loadTopics = (F) => { const t = F.get("topics.json"); return t && Array.isArray(t.topics) ? structuredClone(t) : { version: 1, topics: [] }; };
const loadSites = (F) => { const s = F.get("sites.json"); return s && Array.isArray(s.sites) ? structuredClone(s) : { version: 1, sites: [] }; };

function val(x) { return x && typeof x === "object" && "value" in x ? x.value : x; }

export function topicSummary(snap) {
  if (!snap) return null;
  const m = snap.metrics || {};
  return {
    last_run: String(snap.run_at || "").slice(0, 10) || null,
    last_run_at: snap.run_at || null,
    monthly_searches: val(m.monthly_searches) ?? null,
    change_pct: m.trend_12m && typeof m.trend_12m.change_pct === "number" ? m.trend_12m.change_pct : null,
    awareness: snap.awareness || null,
  };
}

function listTopics(F) {
  const file = loadTopics(F);
  const hidden = new Set((Array.isArray(file.hidden) ? file.hidden : []).map((h) => slugify(h)));
  const bySlug = new Map();
  for (const t of file.topics) {
    const slug = slugify(t.slug || t.name || "");
    if (slug) bySlug.set(slug, { ...t, slug });
  }
  for (const k of F.keys()) {
    const m = k.match(/^topics\/([^/]+)\//);
    if (m && m[1] === slugify(m[1]) && !bySlug.has(m[1]) && !hidden.has(m[1])) bySlug.set(m[1], { name: m[1], slug: m[1], group: "Unsorted", saved_at: null });
  }
  return [...bySlug.values()].map((t) => {
    const latest = listSnapshots(F, `topics/${t.slug}`)[0];
    const snap = latest ? F.get(latest) : null;
    return { ...t, name: snap?.topic || t.name, ...(topicSummary(snap) || { last_run: null, last_run_at: null, monthly_searches: null, change_pct: null, awareness: null }) };
  });
}

const CHECKS = ["rank", "links", "gap", "crawl", "ai"];

function listSites(F) {
  return loadSites(F).sites.filter((s) => s && normDomain(s.domain || "")).map((s0) => {
    const s = { ...s0, domain: normDomain(s0.domain) };
    const latest = {};
    for (const c of CHECKS) {
      const k = listSnapshots(F, `sites/${s.domain}/${c}`)[0];
      latest[c] = k ? { date: base(k).replace(/\.json$/, ""), ...pickSiteSummary(c, F.get(k) || {}) } : null;
    }
    // The newest suggestions of each kind, kept like any run.
    const suggest = {};
    for (const kind of ["keywords", "competitors"]) {
      const k = listSnapshots(F, `sites/${s.domain}/suggest-${kind}`)[0];
      const v = k ? F.get(k) || {} : null;
      suggest[kind] = v ? { date: base(k).replace(/\.json$/, ""), run_at: v.run_at || null, source: v.source || null, note: v.note || null, rows: v.rows || [] } : null;
    }
    return { ...s, latest, suggest };
  });
}

// Domains most often in the top 10 of the saved topics' newest runs: a free signal for competitor ideas.
function topDomains(F) {
  const count = new Map();
  for (const t of listTopics(F)) {
    const k = listSnapshots(F, `topics/${t.slug}`)[0];
    const seen = new Set(((k && F.get(k)?.rankers?.rows) || []).map((r) => String(r.domain || "").toLowerCase().replace(/^www\./, "")).filter(Boolean));
    for (const d of seen) count.set(d, (count.get(d) || 0) + 1);
  }
  return [...count.entries()].sort((a, b) => b[1] - a[1] || (a[0] < b[0] ? -1 : 1)).slice(0, 30)
    .map(([value, n]) => ({ value, overlap: n, reason: `in the top 10 for ${n} of your topics` }));
}

function pickSiteSummary(check, snap) {
  if (check === "rank") return { avg_position: val(snap.avg_position) ?? null };
  if (check === "links") return { backlinks: val(snap.backlinks) ?? null, referring_domains: val(snap.referring_domains) ?? null };
  if (check === "crawl") return { pages_crawled: val(snap.pages_crawled) ?? null, broken_pages: val(snap.broken_pages) ?? null };
  return {};
}

export function monthOf(date = new Date()) { return date.toISOString().slice(0, 7); }

export function spend(F, month = monthOf()) {
  const lines = [];
  for (const [k, v] of F) if (k.startsWith(`spend/${month}/`) && v && typeof v === "object") lines.push(v);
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

// Where a snapshot may be saved: a topic run, a topic's standalone audience, or one site check.
export function snapshotPath(p) {
  const s = str(p, "path", 300);
  let m = s.match(/^topics\/([a-z0-9-]+)\/(audience\/)?(\d{4}-\d{2}-\d{2}(?:-\d+)?\.json)$/);
  if (m && m[1] === slugify(m[1])) return s;
  m = s.match(/^sites\/([^/]+)\/([a-z]+)\/(\d{4}-\d{2}-\d{2}(?:-\d+)?\.json)$/);
  if (m && normDomain(m[1]) === m[1] && CHECKS.includes(m[2])) return s;
  throw new ToolError("path must be topics/<slug>/<YYYY-MM-DD>.json, topics/<slug>/audience/<YYYY-MM-DD>.json or sites/<domain>/<check>/<YYYY-MM-DD>.json, with -2, -3 for a later run that day");
}

// ---------- tools ----------

const UI_META = { ui: { resourceUri: UI_URI }, "ui/resourceUri": UI_URI };

export const TOOLS = [
  {
    name: "open_dashboard",
    title: "Open the SEO research dashboard",
    description: "Opens the seo-research dashboard: topic search first, saved topics, my sites, and spend against the $25 monthly cap. Reads only; never spends. Also returns the same numbers as text.",
    inputSchema: { type: "object", properties: { topic: { type: "string", description: "Topic to show first" }, run: { type: "string", description: "One saved run of that topic, by file name (as in selected.history); the newest without it" }, tab: { type: "string", enum: ["topic", "sites"] } }, additionalProperties: false },
    annotations: { readOnlyHint: true, openWorldHint: false },
    _meta: UI_META,
  },
  {
    name: "get_snapshots",
    title: "Read saved snapshots",
    description: "Reads the seo-research data. kind=topics lists saved topics with their latest numbers; kind=topic returns a topic's newest snapshots (name required); kind=audience returns a topic's newest standalone audience-map snapshots (name required); kind=sites lists my sites; kind=site returns a site's newest snapshots for one check (name and check required). Reads only.",
    inputSchema: { type: "object", properties: { kind: { type: "string", enum: ["topics", "topic", "audience", "sites", "site"] }, name: { type: "string" }, check: { type: "string", enum: CHECKS }, limit: { type: "integer", minimum: 1, maximum: 20 } }, required: ["kind"], additionalProperties: false },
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
  {
    name: "run_topic_research",
    title: "Research a topic",
    description: "Researches one topic on the hosted server and saves it: monthly searches and their 12-month trend, difficulty, the searches and questions around it with volumes, each tagged with an awareness stage, the overall awareness level, who ranks in Google's top 10, and what ChatGPT answers cite. Spends about $0.30 from the Composio wallet and refuses a run that would pass the $25 monthly cap. Takes a minute or two. The dashboard's Research it button calls this.",
    inputSchema: { type: "object", properties: { topic: { type: "string" } }, required: ["topic"], additionalProperties: false },
    annotations: { readOnlyHint: false, openWorldHint: true, destructiveHint: false },
    _meta: UI_META,
  },
  {
    name: "run_site_check",
    title: "Check one of my sites",
    description: "Runs one check on one of my sites on the hosted server and saves it: rank (top-10 positions for the site's tracked keywords, about $0.02), links (backlinks and referring domains, about $0.03) or crawl (up to 500 pages, about $0.05). Refuses a run that would pass the $25 monthly cap. The dashboard's check buttons call this.",
    inputSchema: { type: "object", properties: { domain: { type: "string" }, check: { type: "string", enum: ["rank", "links", "crawl"] } }, required: ["domain", "check"], additionalProperties: false },
    annotations: { readOnlyHint: false, openWorldHint: true, destructiveHint: false },
    _meta: UI_META,
  },
  {
    name: "get_job",
    title: "How a run stands",
    description: "Reads one run the dashboard started: running, done or failed, with the run's text or error; a done run comes with the dashboard for its topic or site. Free.",
    inputSchema: { type: "object", properties: { job: { type: "string" } }, required: ["job"], additionalProperties: false },
    annotations: { readOnlyHint: true, openWorldHint: false },
    _meta: UI_META,
  },
  {
    name: "suggest_for_site",
    title: "Suggest keywords or competitors for one of my sites",
    description: "Suggests keywords a site should track (what it ranks for, from Ahrefs; for a site that doesn't rank yet, Google Ads ideas from the saved topics) or competitors to compare (sites sharing its ranking keywords, from Ahrefs; otherwise the domains most often in the saved topics' top 10). Leaves out what the site already tracks, saves the suggestions and adds nothing until save_site is called. About $0.15 for keywords and $0.02 for competitors, within the $25 monthly cap.",
    inputSchema: { type: "object", properties: { domain: { type: "string" }, kind: { type: "string", enum: ["keywords", "competitors"] } }, required: ["domain", "kind"], additionalProperties: false },
    annotations: { readOnlyHint: false, openWorldHint: true, destructiveHint: false },
    _meta: UI_META,
  },
  {
    name: "save_snapshot",
    title: "Save a run's snapshot",
    description: "Saves one dated snapshot after a skill's run, at the path references/snapshots.md gives: topics/<slug>/<YYYY-MM-DD>.json, topics/<slug>/audience/<YYYY-MM-DD>.json or sites/<domain>/<check>/<YYYY-MM-DD>.json (-2, -3 for a later run that day). Snapshots are never edited: an existing path is refused. Free; runs nothing.",
    inputSchema: { type: "object", properties: { path: { type: "string" }, data: { type: "object" } }, required: ["path", "data"], additionalProperties: false },
    annotations: { readOnlyHint: false, openWorldHint: false },
  },
];

function dashboardState(F, args = {}, hasData = true) {
  const topics = listTopics(F);
  const sites = listSites(F);
  const wanted = args.topic ? slugify(args.topic) : null;
  const pick = (wanted && topics.find((t) => t.slug === wanted)) || [...topics].filter((t) => t.last_run).sort((a, b) => (a.last_run < b.last_run ? 1 : -1))[0] || null;
  // A run belongs to one named topic: never fall back to another topic's run of the same file name.
  if (args.run && (!wanted || !pick || pick.slug !== wanted)) throw new ToolError(`a run needs a saved topic; ${args.topic ? `no topic ${args.topic}` : "give the topic too"}`);
  let selected = null;
  if (pick) {
    const files = listSnapshots(F, `topics/${pick.slug}`);
    // run: one saved run of this topic by file name; without it, the newest.
    const shown = args.run ? files.find((f) => base(f) === args.run) : files[0];
    if (args.run && !shown) throw new ToolError(`${pick.name} has no run ${args.run}`);
    let snapshot = shown ? F.get(shown) : null;
    const aud = listSnapshots(F, `topics/${pick.slug}/audience`)[0];
    const audSnap = aud ? F.get(aud) : null;
    if (!args.run && audSnap && audSnap.audience && snapshot && String(audSnap.run_at || "") > String(snapshot.run_at || "")) {
      snapshot = { ...snapshot, audience: audSnap.audience, audience_read_at: String(audSnap.run_at).slice(0, 10) };
    } else if (audSnap && audSnap.audience && !snapshot) {
      snapshot = { topic: audSnap.topic || pick.name, run_at: audSnap.run_at, audience_only: true, audience: audSnap.audience, audience_read_at: String(audSnap.run_at || "").slice(0, 10), changes_since: audSnap.changes_since };
    }
    const history = files.slice(0, 50).map((f) => { const s = F.get(f) || {}; const m = s.metrics || {};
      return { file: base(f), run_at: s.run_at || null, searches: val(m.monthly_searches) ?? null, difficulty: val(m.difficulty) ?? null, awareness: s.awareness?.stage || null, changes: s.changes_since?.lines || [], actual_usd: s.actual_usd ?? null }; });
    selected = { slug: pick.slug, name: pick.name, snapshot, runs: files.length, file: shown ? base(shown) : null, latest: files[0] ? base(files[0]) : null, history };
  }
  return { has_data: hasData, tab: args.tab === "sites" ? "sites" : "topic", spend: spend(F), topics, sites, selected };
}

export function dashboardText(state) {
  const s = state.spend;
  const out = [`SEO research: $${s.total_usd.toFixed(2)} of $${s.cap_usd} spent in ${s.month}, $${s.left_usd.toFixed(2)} left.`];
  if (!state.has_data) out.push("No data yet; the first topic-research run creates it.");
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

const snapList = (F, folder, limit) => listSnapshots(F, folder).slice(0, limit).map((k) => ({ file: base(k), data: F.get(k) ?? null }));

// Read-modify-write of a shared list (topics.json, sites.json) without losing a concurrent edit: change(F)
// builds the new body from F, and the store writes it only if the row still holds what F held; otherwise
// F is re-read and change runs again. ponytail: 5 tries, then the caller is told to retry.
async function update(store, F, rel, change) {
  for (let i = 0; i < 5; i++) {
    const body = change();
    if (await store.cas(rel, F.has(rel) ? F.get(rel) : null, body)) { F.set(rel, body); return body; }
    const fresh = await store.all();
    F.clear();
    for (const [k, v] of fresh) F.set(k, v);
  }
  throw new ToolError(`${rel} kept changing under other edits; try again`);
}

// The next free dated path in a folder: <date>.json, then <date>-2.json and so on.
function nextPath(F, folder, taken = new Set()) {
  const d = new Date().toISOString().slice(0, 10);
  for (let n = 1; ; n++) { const p = `${folder}/${d}${n > 1 ? `-${n}` : ""}.json`; if (!F.has(p) && !taken.has(p)) return p; }
}

// Insert at the next free path; a path another run took meanwhile is skipped, never overwritten.
async function saveNew(store, F, folder, body) {
  const taken = new Set();
  for (let i = 0; i < 20; i++) {
    const p = nextPath(F, folder, taken);
    if (await store.insert(p, body)) { F.set(p, body); return p; }
    taken.add(p);
  }
  throw new ToolError(`couldn't find a free snapshot path in ${folder}`);
}

function capCheck(F, cost) {
  const s = spend(F);
  if (s.total_usd + cost > CAP_USD) throw new ToolError(`That run needs about $${cost.toFixed(2)}, and only $${s.left_usd.toFixed(2)} of this month's $${CAP_USD} is left.`);
}

function topicChanges(prev, snap) {
  if (!prev) return { previous: null, lines: ["First run"] };
  const lines = [];
  const a = val(prev.metrics?.monthly_searches), b = val(snap.metrics?.monthly_searches);
  if (a != null && b != null && a !== b) lines.push(`Searches a month ${b > a ? "up" : "down"} from ${a} to ${b}`);
  const da = val(prev.metrics?.difficulty), db = val(snap.metrics?.difficulty);
  if (da != null && db != null && da !== db) lines.push(`Difficulty ${da} to ${db}`);
  if (prev.awareness?.stage && snap.awareness?.stage && prev.awareness.stage !== snap.awareness.stage) lines.push(`Awareness moved from ${prev.awareness.stage} to ${snap.awareness.stage}`);
  const before = new Set((prev.rankers?.rows || []).map((r) => r.domain));
  const fresh = (snap.rankers?.rows || []).map((r) => r.domain).filter((d) => d && !before.has(d));
  if (fresh.length) lines.push(`New in the top 10: ${fresh.join(", ")}`);
  return { previous: String(prev.run_at || "").slice(0, 10) || null, lines: lines.length ? lines : ["No change since the last run"] };
}

async function logRun(store, F, skill, target, estimate, r) {
  const line = { at: new Date().toISOString(), skill, target, estimated_usd: estimate, actual_usd: r.usd, calls: r.calls, by: "dashboard", ...(r.via ? { billed_via: r.via } : {}), ...(r.failed ? { failed: true } : {}) };
  const key = `spend/${line.at.slice(0, 7)}/${line.at}-${Math.random().toString(36).slice(2, 8)}`;
  await store.insert(key, line);
  F.set(key, line);
}

// A run that fails part way has still been charged for the calls it made: log that, then say what failed.
async function failed(store, F, skill, target, estimate, e) {
  if (e && e.usd) await logRun(store, F, skill, target, estimate, { usd: e.usd, calls: e.calls || [], via: e.via, failed: true });
  throw new ToolError(`The run failed: ${e && e.message ? e.message : e}`);
}

async function runTopic(store, F, runner, topic, slug) {
  const r = await runner.topic(topic).catch((e) => failed(store, F, "topic-research", topic, RUN_COST.topic, e));
  const prevKey = listSnapshots(F, `topics/${slug}`)[0];
  const snap = { ...r.snapshot, slug, estimated_usd: RUN_COST.topic, actual_usd: r.usd, changes_since: topicChanges(prevKey ? F.get(prevKey) : null, r.snapshot) };
  await logRun(store, F, "topic-research", topic, RUN_COST.topic, r); // the charge first: it is spent whatever happens next
  await saveNew(store, F, `topics/${slug}`, snap);
  await update(store, F, "topics.json", () => {
    const t = loadTopics(F);
    t.hidden = (Array.isArray(t.hidden) ? t.hidden : []).filter((h) => slugify(h) !== slug);
    if (!t.hidden.length) delete t.hidden;
    if (!t.topics.some((x) => (x.slug || slugify(x.name)) === slug)) t.topics.push({ name: topic, slug, group: "Unsorted", saved_at: new Date().toISOString().slice(0, 10) });
    return t;
  });
  return `Researched ${topic} for $${r.usd.toFixed(2)}.`;
}

async function runSite(store, F, runner, domain, check, site) {
  const skill = { rank: "rank-watch", links: "link-watch", crawl: "site-crawl" }[check];
  const r = await runner.site(domain, check, site).catch((e) => failed(store, F, skill, domain, RUN_COST[check], e));
  await logRun(store, F, skill, domain, RUN_COST[check], r);
  await saveNew(store, F, `sites/${domain}/${check}`, r.snapshot);
  return `${check} check for ${domain} saved for $${r.usd.toFixed(2)}.`;
}

async function runSuggest(store, F, runner, domain, kind, site) {
  const ctx = { tracked: kind === "keywords" ? site.keywords || [] : [...(site.competitors || []), domain], topics: listTopics(F).map((t) => t.name), topDomains: topDomains(F) };
  const r = await runner.suggest(domain, kind, ctx).catch((e) => failed(store, F, "site-suggest", domain, RUN_COST[kind], e));
  await logRun(store, F, "site-suggest", domain, RUN_COST[kind], r);
  await saveNew(store, F, `sites/${domain}/suggest-${kind}`, r.snapshot);
  const n = r.snapshot.rows.length;
  return `Suggested ${n} ${n === 1 ? kind.slice(0, -1) : kind} for ${domain} for $${r.usd.toFixed(2)}.`;
}

const STALE_MS = 330000; // Vercel stops a function at 300 s
function jobState(F, job) {
  const state = job.kind === "site" ? dashboardState(F, { tab: "sites" }, true) : dashboardState(F, { topic: job.target }, true);
  if (job.kind === "site") state.site = job.target;
  return state;
}

// With a deferral (Vercel's waitUntil), answer at once with a job and finish the run afterwards.
async function startJob(store, kind, target, extra, work, defer) {
  const now = new Date().toISOString();
  const id = `${now.replace(/[:.]/g, "-")}-${Math.random().toString(36).slice(2, 8)}`;
  const job = { id, kind, target, ...extra, status: "running", started_at: now };
  if (!(await store.insert(`jobs/${id}`, job))) throw new ToolError("couldn't start the run; try again");
  defer((async () => {
    let end;
    try { end = { ...job, status: "done", message: await work(), ended_at: new Date().toISOString() }; }
    catch (e) { end = { ...job, status: "failed", message: e.message || String(e), ended_at: new Date().toISOString() }; }
    await store.cas(`jobs/${id}`, job, end);
  })());
  return job;
}

// ponytail: every call reads the whole store once (store.all()); fine to a few thousand snapshots, then read by prefix.
export async function callTool(name, args = {}, store, runner = null, defer = null) {
  const F = await store.all();
  switch (name) {
    case "run_topic_research": {
      if (!runner) throw new ToolError("Research runs on the hosted SEO Research server, not this local copy.");
      const topic = str(args.topic, "topic", 120);
      const slug = slugify(topic);
      if (!slug) throw new ToolError("topic needs at least one letter or digit");
      capCheck(F, RUN_COST.topic);
      if (defer) {
        const job = await startJob(store, "topic", topic, {}, () => runTopic(store, F, runner, topic, slug), defer);
        return { content: [{ type: "text", text: `Started researching ${topic}. It takes a minute or two; the dashboard shows it when it's done.` }], structuredContent: { ...dashboardState(F, { topic }, true), job }, _meta: UI_META };
      }
      const text = await runTopic(store, F, runner, topic, slug);
      const state = dashboardState(F, { topic }, true);
      return { content: [{ type: "text", text: `${text} ${dashboardText(state)}` }], structuredContent: state, _meta: UI_META };
    }
    case "run_site_check": {
      if (!runner) throw new ToolError("Checks run on the hosted SEO Research server, not this local copy.");
      const domain = normDomain(str(args.domain, "domain"));
      if (!domain) throw new ToolError("domain must look like example.com");
      if (!["rank", "links", "crawl"].includes(args.check)) throw new ToolError("check must be rank, links or crawl");
      const site = loadSites(F).sites.find((s) => s.domain === domain);
      if (!site) throw new ToolError(`${domain} isn't one of my sites; add it first`);
      capCheck(F, RUN_COST[args.check]);
      if (defer) {
        const job = await startJob(store, "site", domain, { check: args.check }, () => runSite(store, F, runner, domain, args.check, site), defer);
        return { content: [{ type: "text", text: `Started the ${args.check} check for ${domain}.` }], structuredContent: { ...jobState(F, job), job }, _meta: UI_META };
      }
      const text = await runSite(store, F, runner, domain, args.check, site);
      const state = jobState(F, { kind: "site", target: domain });
      return { content: [{ type: "text", text }], structuredContent: state, _meta: UI_META };
    }
    case "suggest_for_site": {
      if (!runner) throw new ToolError("Suggestions run on the hosted SEO Research server, not this local copy.");
      const domain = normDomain(str(args.domain, "domain"));
      if (!domain) throw new ToolError("domain must look like example.com");
      if (!["keywords", "competitors"].includes(args.kind)) throw new ToolError("kind must be keywords or competitors");
      const site = loadSites(F).sites.find((s) => s.domain === domain);
      if (!site) throw new ToolError(`${domain} isn't one of my sites; add it first`);
      capCheck(F, RUN_COST[args.kind]);
      if (defer) {
        const job = await startJob(store, "site", domain, { suggest: args.kind }, () => runSuggest(store, F, runner, domain, args.kind, site), defer);
        return { content: [{ type: "text", text: `Started suggesting ${args.kind} for ${domain}.` }], structuredContent: { ...jobState(F, job), job }, _meta: UI_META };
      }
      const text = await runSuggest(store, F, runner, domain, args.kind, site);
      return { content: [{ type: "text", text }], structuredContent: jobState(F, { kind: "site", target: domain }), _meta: UI_META };
    }
    case "get_job": {
      const id = str(args.job, "job", 80);
      let job = F.get(`jobs/${id}`);
      if (!job) throw new ToolError(`no job ${id}`);
      // ponytail: reports a stale run failed and writes nothing, so the run's own late write still lands.
      if (job.status === "running" && Date.now() - Date.parse(job.started_at) > STALE_MS) job = { ...job, status: "failed", message: "The run stopped without finishing." };
      if (job.status === "running") return { content: [{ type: "text", text: "Still running." }], structuredContent: { job }, _meta: UI_META };
      return { content: [{ type: "text", text: job.message || job.status }], structuredContent: { ...jobState(F, job), job }, _meta: UI_META };
    }
    case "open_dashboard": {
      const state = dashboardState(F, args, F.size > 0);
      return { content: [{ type: "text", text: dashboardText(state) }], structuredContent: state, _meta: UI_META };
    }
    case "get_snapshots": {
      const limit = Math.min(20, Math.max(1, args.limit || 1));
      let result;
      if (args.kind === "topics") result = { topics: listTopics(F) };
      else if (args.kind === "sites") result = { sites: listSites(F) };
      else if (args.kind === "topic") {
        const slug = slugify(str(args.name, "name"));
        result = { slug, snapshots: snapList(F, `topics/${slug}`, limit) };
      } else if (args.kind === "audience") {
        const slug = slugify(str(args.name, "name"));
        result = { slug, snapshots: snapList(F, `topics/${slug}/audience`, limit) };
      } else if (args.kind === "site") {
        const domain = normDomain(str(args.name, "name"));
        if (!domain) throw new ToolError("name must be a domain like example.com");
        if (!CHECKS.includes(args.check)) throw new ToolError(`check must be one of ${CHECKS.join(", ")}`);
        result = { domain, check: args.check, snapshots: snapList(F, `sites/${domain}/${args.check}`, limit) };
      } else throw new ToolError("kind must be topics, topic, audience, sites or site");
      return { content: [{ type: "text", text: JSON.stringify(result) }], structuredContent: result };
    }
    case "get_spend": {
      if (args.month !== undefined && !/^\d{4}-\d{2}$/.test(args.month)) throw new ToolError("month must look like 2026-12");
      const s = spend(F, args.month || monthOf());
      return { content: [{ type: "text", text: `$${s.total_usd.toFixed(2)} of $${s.cap_usd} spent in ${s.month} across ${s.runs} run(s); $${s.left_usd.toFixed(2)} left. Ask before any run over $${s.ask_over_usd}.` }], structuredContent: s };
    }
    case "log_spend": {
      const line = {
        at: new Date().toISOString(),
        skill: str(args.skill, "skill", 60),
        target: str(args.target, "target"),
        estimated_usd: num(args.estimated_usd, "estimated_usd"),
        actual_usd: num(args.actual_usd, "actual_usd", { optional: true }),
        calls: Array.isArray(args.calls) ? args.calls.slice(0, 100).map((c) => ({ slug: str(c.slug, "slug", 120), count: Number.isInteger(c.count) ? c.count : 1, usd: num(c.usd, "usd", { optional: true }) })) : [],
      };
      const month = line.at.slice(0, 7);
      const key = `spend/${month}/${line.at}-${Math.random().toString(36).slice(2, 8)}`;
      if (!(await store.insert(key, line))) throw new ToolError("the spend line collided with another; log it again");
      F.set(key, line);
      const s = spend(F, month);
      return { content: [{ type: "text", text: `Logged. $${s.total_usd.toFixed(2)} of $${s.cap_usd} spent in ${month}; $${s.left_usd.toFixed(2)} left.` }], structuredContent: s };
    }
    case "save_topic": {
      const name = str(args.name, "name", 120);
      const slug = slugify(name);
      if (!slug) throw new ToolError("name needs at least one letter or digit");
      const t = await update(store, F, "topics.json", () => {
      const t = loadTopics(F);
      const i = t.topics.findIndex((x) => (x.slug || slugify(x.name)) === slug);
      t.hidden = (Array.isArray(t.hidden) ? t.hidden : []).filter((h) => slugify(h) !== slug);
      if (args.action === "add") {
        if (i < 0) t.topics.push({ name, slug, group: args.group ? str(args.group, "group", 60) : "Unsorted", saved_at: new Date().toISOString().slice(0, 10) });
      } else if (args.action === "group") {
        if (i < 0) throw new ToolError(`${name} isn't saved`);
        t.topics[i].group = str(args.group, "group", 60);
      } else if (args.action === "remove") {
        if (i >= 0) t.topics.splice(i, 1);
        t.hidden.push(slug); // its snapshots stay; it just leaves My topics
      } else throw new ToolError("action must be add, group or remove");
      if (!t.hidden.length) delete t.hidden;
      return t;
      });
      return { content: [{ type: "text", text: `topics.json now holds ${t.topics.length} topic(s). Nothing was run.` }], structuredContent: { topics: listTopics(F) } };
    }
    case "save_site": {
      const domain = normDomain(str(args.domain, "domain"));
      if (!domain) throw new ToolError("domain must look like example.com");
      const s = await update(store, F, "sites.json", () => {
      const s = loadSites(F);
      const site = s.sites.find((x) => x.domain === domain);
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
      return s;
      });
      return { content: [{ type: "text", text: `sites.json now holds ${s.sites.length} site(s). Nothing was run.` }], structuredContent: { sites: listSites(F) } };
    }
    case "save_snapshot": {
      const p = snapshotPath(args.path);
      if (!args.data || typeof args.data !== "object" || Array.isArray(args.data)) throw new ToolError("data must be the snapshot object");
      if (JSON.stringify(args.data).length > 1_000_000) throw new ToolError("data is larger than 1 MB");
      if (!(await store.insert(p, args.data))) throw new ToolError(`${p} already exists; snapshots are never edited. Save the run as the next -N file for that day.`);
      return { content: [{ type: "text", text: `Saved ${p}. Nothing was run.` }], structuredContent: { path: p } };
    }
    default:
      throw new ToolError(`unknown tool ${name}`);
  }
}

// ---------- the MCP wire ----------

export async function handle(msg, store, runner = null, defer = null) {
  if (!msg || typeof msg !== "object") return null;
  const { id, method } = msg;
  const params = msg.params && typeof msg.params === "object" ? msg.params : {};
  const ok = (result) => ({ jsonrpc: "2.0", id, result });
  const fail = (code, message) => ({ jsonrpc: "2.0", id, error: { code, message } });
  if (method === undefined) return null; // a response to us; we send no requests
  if (id === undefined || id === null) return null; // notifications need no answer
  switch (method) {
    case "initialize":
      return ok({ protocolVersion: SUPPORTED.includes(params.protocolVersion) ? params.protocolVersion : PROTOCOL, capabilities: { tools: { listChanged: false }, resources: { listChanged: false } }, serverInfo: SERVER, instructions: "seo-research reads and edits its own data. run_topic_research and run_site_check are paid: the server runs them through Composio within the org's $25 month cap, for the dashboard's buttons. In chat, paid research runs through the plugin's skills, which ask about cost first." });
    case "ping":
      return ok({});
    case "tools/list":
      return ok({ tools: TOOLS });
    case "tools/call":
      try {
        return ok(await callTool(params.name, params.arguments || {}, store, runner, defer));
      } catch (e) {
        return ok({ content: [{ type: "text", text: e instanceof ToolError ? e.message : `seo-research server error: ${e.message}` }], isError: true });
      }
    case "resources/list":
      return ok({ resources: [{ uri: UI_URI, name: "SEO research dashboard", mimeType: UI_MIME }] });
    case "resources/templates/list":
      return ok({ resourceTemplates: [] });
    case "resources/read":
      if (params.uri !== UI_URI) return fail(-32002, `unknown resource ${params.uri}`);
      return ok({ contents: [{ uri: UI_URI, mimeType: UI_MIME, text: DASHBOARD_HTML, _meta: { ui: { prefersBorder: false } } }] });
    default:
      return fail(-32601, `method not found: ${method}`);
  }
}

// Stdio over a data folder: the local and test harness. The plugin no longer starts it; the org uses the hosted server.
function serve() {
  const store = folderStore(dataDir());
  let buf = "";
  let chain = Promise.resolve(); // answer in arrival order
  const reply = async (line) => {
    let msg;
    try { msg = JSON.parse(line); } catch { process.stdout.write(JSON.stringify({ jsonrpc: "2.0", id: null, error: { code: -32700, message: "parse error" } }) + "\n"); return; }
    let out;
    try { out = await handle(msg, store); } catch (e) {
      out = msg && typeof msg === "object" && msg.id != null ? { jsonrpc: "2.0", id: msg.id, error: { code: -32603, message: `internal error: ${e.message}` } } : null;
    }
    if (out) process.stdout.write(JSON.stringify(out) + "\n");
  };
  process.stdin.setEncoding("utf8");
  process.stdin.on("data", (chunk) => {
    buf += chunk;
    let nl;
    while ((nl = buf.indexOf("\n")) >= 0) {
      const line = buf.slice(0, nl).trim();
      buf = buf.slice(nl + 1);
      if (line) chain = chain.then(() => reply(line));
    }
  });
  process.stdin.on("end", () => chain.then(() => process.exit(0)));
}

if (process.argv[1] && path.resolve(process.argv[1]) === fileURLToPath(import.meta.url)) serve();
