// Paid research the dashboard runs itself (SEO-004): its buttons call these through MCP tools/call, the
// server calls DataForSEO through Composio's instant account, and the result is saved like a skill's run.
// No model is involved: stages are tagged by rules (market-awareness-analyzer's keyword patterns, as code).

const BASE = "https://backend.composio.dev/api/v3.1/tool_router";
// A consumer key (ck_) bills the owner's Composio wallet and works only through Composio Connect's MCP endpoint.
const CONNECT = "https://connect.composio.dev/mcp";
const US = 2840;
export const ESTIMATE = { topic: 0.3, rank: 0.02, links: 0.03, crawl: 0.05 };

// ---------- Composio ----------

// deadline: no call starts after it, and a call in flight is cut off at it, so a run returns inside Vercel's 300 s.
export function composio(key = process.env.COMPOSIO_API_KEY, f = fetch, { deadline = Infinity } = {}) {
  if (!key) throw new Error("COMPOSIO_API_KEY is not set on the server");
  const consumer = key.startsWith("ck_");
  const headers = consumer ? { "x-consumer-api-key": key, "Content-Type": "application/json", Accept: "application/json, text/event-stream" } : { "x-api-key": key, "Content-Type": "application/json" };
  let session = null;
  let spent = 0;
  const calls = new Map();
  // until: a call's own deadline (the run's task deadline); the client's deadline caps every call.
  function signal(until = Infinity) {
    const left = Math.min(deadline, until) - Date.now();
    if (left <= 0) throw new Error("out of time before Vercel's limit");
    return Number.isFinite(left) ? AbortSignal.timeout(left) : undefined;
  }
  async function open() {
    if (session) return session;
    const r = await f(`${BASE}/session`, { method: "POST", headers, signal: signal(), body: JSON.stringify({ user_id: "seo-research-server", toolkits: { enable: ["dataforseo"] }, instant: { return_instant_charge: true } }) });
    if (!r.ok) throw new Error(`Composio session failed: ${r.status} ${(await r.text()).slice(0, 200)}`);
    session = (await r.json()).session_id;
    return session;
  }
  async function mcp(name, args, until) {
    const r = await f(CONNECT, { method: "POST", headers, signal: signal(until), body: JSON.stringify({ jsonrpc: "2.0", id: 1, method: "tools/call", params: { name, arguments: args } }) });
    const text = await r.text();
    const json = /^\s*(event|data):/m.test(text) ? text.split("\n").filter((l) => l.startsWith("data:")).map((l) => l.slice(5).trim()).pop() : text;
    const rpc = JSON.parse(json);
    return { r, rpc, outer: rpc.error ? null : JSON.parse(rpc.result?.content?.[0]?.text || "{}") };
  }
  // Through Connect: one MCP tools/call of COMPOSIO_MULTI_EXECUTE_TOOL, unwrapped to the REST shape {data, error, instant_charge}.
  async function viaConnect(slug, args, until) {
    const { r, rpc, outer } = await mcp("COMPOSIO_MULTI_EXECUTE_TOOL", { tools: [{ tool_slug: slug, arguments: args }], sync_response_to_workbench: false, thought: "seo-research dashboard run" }, until);
    if (rpc.error) return { ok: false, status: r.status, body: { error: rpc.error } };
    let one = outer.data?.results?.[0]?.response || {};
    // A large answer comes back as a preview, with the whole of it in a file in Composio's sandbox: read the file back, slimmed.
    const file = outer.data?.remote_file_info?.file_path;
    if (one.data === undefined && one.data_preview !== undefined) {
      // A read-back that fails is a failed call that keeps the charge the paid call reported.
      try {
        if (!/^[\w./-]+$/.test(file || "")) throw new Error("the answer was kept in Composio's sandbox with no file to read");
        const b = await mcp("COMPOSIO_REMOTE_BASH_TOOL", { command: `python3 -c "$(echo ${b64(SLIM_PY)} | base64 -d)" '${file}' 0 ${b64(JSON.stringify(args.keywords || []))}` }, until);
        const stdout = b.outer?.data?.stdout || "";
        // ponytail: Connect's bash returns at most about 40,000 characters; a slimmed answer longer than that fails, never truncates.
        if (stdout.length >= 39000) throw new Error(`too large to read back from Composio's sandbox (${stdout.length} characters)`);
        one = JSON.parse(stdout);
      } catch (e) { return { ok: r.ok, status: r.status, body: { error: `unreadable response: ${e.message}`, instant_charge: outer.instant_charge } }; }
    }
    const error = outer.error || rpc.result?.isError && (outer.data || outer) || (one.successful === false ? one.error || "the call failed" : null);
    return { ok: r.ok, status: r.status, body: { data: one.data, error, instant_charge: outer.instant_charge } };
  }
  async function run(slug, args, { until } = {}) {
    let r, body;
    if (consumer) {
      // A body that can't be read (cut off at the deadline, or not JSON) is a failed call, never an empty result.
      ({ ok: r, body } = await viaConnect(slug, args, until).catch((e) => { throw new Error(`${slug}: unreadable response: ${e.message}`); }));
      r = { ok: r, status: 200 };
    } else {
      const id = await open();
      r = await f(`${BASE}/session/${id}/execute`, { method: "POST", headers, signal: signal(until), body: JSON.stringify({ tool_slug: slug, account: "instant_account", arguments: args }) });
      body = await r.json().catch((e) => { throw new Error(`${slug}: unreadable response (${r.status}): ${e.message}`); });
    }
    const usd = Number(body?.instant_charge?.amount || 0);
    spent += usd;
    const c = calls.get(slug) || { slug, count: 0, usd: 0 };
    c.count += 1; c.usd = Math.round((c.usd + usd) * 1e6) / 1e6; calls.set(slug, c);
    if (!r.ok || body.error) throw new Error(`${slug} failed: ${r.status} ${JSON.stringify(body.error || body).slice(0, 200)}`);
    const d = body.data || {};
    if (d.status_code && d.status_code !== 20000) throw new Error(`${slug}: ${d.status_message}`);
    for (const t0 of d.tasks || []) if (t0 && t0.status_code && t0.status_code !== 20000 && t0.status_code !== 20100) throw new Error(`${slug}: task ${t0.status_code} ${t0.status_message || ""}`.trim());
    return d;
  }
  // via: which Composio route billed the calls, saved with the run so a reader can tell whose wallet paid.
  return { run, via: consumer ? "composio connect (consumer key)" : "composio tool router (project key)", spent: () => Math.round(spent * 1e4) / 1e4, calls: () => [...calls.values()] };
}

const b64 = (s) => Buffer.from(s).toString("base64");
// Run in Composio's sandbox on a kept answer (file, result index, base64 JSON of the seed keywords): prints {successful, data} with
// keyword rows cut to what the dashboard reads (sorted by volume, the first 300, monthly searches for the seeds only), and
// result items (the top 10, autocomplete, AI answers) cut to the fields a topic run reads.
export const SLIM_PY = `import json,sys,base64
r=json.load(open(sys.argv[1]))["results"][int(sys.argv[2])]["response"]
seeds=set(k.lower() for k in json.loads(base64.b64decode(sys.argv[3])))
d=r.get("data") or {}
KEEP=("type","rank_group","domain","url","title","description","suggestion","annotations","keyword","keyword_difficulty")
def slim(i):
    if not isinstance(i,dict): return i
    o={k:i[k] for k in KEEP if k in i}
    if isinstance(i.get("sections"),list): o["sections"]=[{"annotations":s.get("annotations")} for s in i["sections"] if isinstance(s,dict)]
    if isinstance(i.get("items"),list) and i.get("type")=="people_also_ask": o["items"]=[{"title":q.get("title")} for q in i["items"] if isinstance(q,dict)]
    return o
for t in d.get("tasks") or []:
    t.pop("data",None)
    rows=t.get("result")
    if isinstance(rows,list) and rows and isinstance(rows[0],dict) and "keyword" in rows[0] and "search_volume" in rows[0]:
        rows=sorted(rows,key=lambda x:-(x.get("search_volume") or 0))[:300]
        t["result"]=[dict({k:x.get(k) for k in ("keyword","search_volume","competition","cpc")},**({"monthly_searches":x.get("monthly_searches")} if str(x.get("keyword","")).lower() in seeds else {})) for x in rows]
    for x in rows if isinstance(rows,list) else []:
        if isinstance(x,dict) and isinstance(x.get("items"),list):
            x["items"]=[slim(i) for i in x["items"]]
print(json.dumps({"successful":r.get("successful"),"data":d,"error":r.get("error")},separators=(",",":")))`;
const task = (d) => (d.tasks || [])[0] || {};
const result = (d) => (task(d).result || [])[0] || {};
// DataForSEO's "accepted, still queued" statuses: wait, don't fail.
const PENDING = /40601|40602|in queue|not ready/i;
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

// Post-then-read DataForSEO tasks: read each id until it is ready (status 20000) or time runs out.
async function waitFor(c, getSlug, ids, until) {
  const out = new Map();
  while (out.size < ids.length && Date.now() < until) {
    for (const id of ids) {
      if (out.has(id)) continue;
      if (Date.now() >= until) break;
      try {
        const d = await c.run(getSlug, { id }, { until });
        if (task(d).status_code === 20000) out.set(id, result(d));
      } catch (e) { if (Date.now() >= until) break; if (!PENDING.test(e.message)) throw e; }
    }
    if (out.size < ids.length) await sleep(Math.max(0, Math.min(4000, until - Date.now())));
  }
  return out;
}

// ---------- stages: market-awareness-analyzer's keyword patterns as rules ----------

const STAGE_RULES = [
  ["Most aware", /\b(buy|pricing|price|cost|discount|coupon|free trial|sign ?up|download|login|log in|demo|quote)\b/i],
  ["Product aware", /\b(vs\.?|versus|review|reviews|alternatives?|compare|comparison|is \w+ worth)\b/i],
  ["Solution aware", /\b(best|top|tools?|software|platform|apps?|services?|solutions?|generator|examples?|templates?|automat\w*|frameworks?|editor|validator|library|api|implementation|how to (use|build|create|implement|write|automate|set up))\b/i],
  ["Problem aware", /\b(why|what is|what are|what does|what causes|meaning|definition|explained|how to fix|problems?|errors?|issues?|not working|help with|taking forever)\b|\?$/i],
];
export function stageOf(q) {
  for (const [stage, re] of STAGE_RULES) if (re.test(q)) return stage;
  return null;
}

export function awareness(stages) {
  const w = { "Problem aware": 2, "Solution aware": 3, "Product aware": 4, "Most aware": 5 };
  const total = Object.keys(w).reduce((a, k) => a + (stages[k] || 0), 0);
  if (!total) return { score: null, stage: null, share: null };
  const score = Math.round((Object.keys(w).reduce((a, k) => a + w[k] * (stages[k] || 0), 0) / total) * 100) / 100;
  // nearest stage number; a tie (x.5) rounds up, as snapshots.md says
  const stage = Object.keys(w).find((k) => w[k] === Math.min(5, Math.max(2, Math.floor(score + 0.5))));
  return { score, stage, share: Math.round(((stages[stage] || 0) / total) * 100) / 100 };
}

const QUESTION = /^(what|how|why|is|can|does|do|are|which|when|where|who|should)\b|\bvs\b/i;
const today = () => new Date().toISOString().slice(0, 10);
export const onSite = (h, domain) => { const d = String(h || "").toLowerCase().replace(/^www\./, ""); return d === domain || d.endsWith(`.${domain}`); };
const host = (u) => { try { return new URL(u).hostname.replace(/^www\./, ""); } catch { return null; } };

// ---------- one topic ----------

export async function researchTopic(topic, c, { deadlineMs = 200000 } = {}) {
  const until = Date.now() + deadlineMs;
  const read_at = today();
  const kwSlug = "DATAFORSEO_GET_KW_GOOGLE_ADS_KW_FOR_KW_LIVE";
  // The live reads and the task posts go out together.
  const [kw, serpPost, acPost, gpt] = await Promise.allSettled([
    c.run(kwSlug, { keywords: [topic.toLowerCase()], language_code: "en", sort_by: "search_volume" }, { until }),
    c.run("DATAFORSEO_CREATE_SERP_GOOGLE_ORGANIC_TASK_POST", { tasks: [{ keyword: topic, depth: 10, language_code: "en", location_code: US }] }, { until }),
    c.run("DATAFORSEO_CREATE_SERP_GOOGLE_AUTOCOMPLETE_TASK", { tasks: [{ keyword: topic, language_code: "en", location_code: US }] }, { until }),
    c.run("DATAFORSEO_GET_AI_OPTIMIZATION_CHAT_GPT_LLM_RESPONSES_LIVE", { user_prompt: `What is ${topic}?`, model_name: "gpt-4.1-mini", web_search: true, force_web_search: true, max_output_tokens: 400 }, { until }),
  ]);
  if (kw.status === "rejected") throw kw.reason; // without volumes there is no report
  const errors = [];
  const failed = (name, s) => { if (s.status === "rejected") errors.push(`${name}: ${s.reason?.message || s.reason}`); };
  failed("top 10", serpPost); failed("autocomplete", acPost); failed("ChatGPT answer", gpt);

  const items = (task(kw.value).result || []).filter((x) => x && x.keyword);
  const self = items.find((x) => x.keyword === topic.toLowerCase());
  const series = (self?.monthly_searches || []).slice().sort((a, b) => (a.year - b.year) || (a.month - b.month)).slice(-12);
  const avg = (xs) => xs.reduce((a, x) => a + (x.search_volume || 0), 0) / (xs.length || 1);
  const change_pct = series.length >= 6 && avg(series.slice(0, 3)) > 0 ? Math.round(((avg(series.slice(-3)) - avg(series.slice(0, 3))) / avg(series.slice(0, 3))) * 100) : null;

  // Autocomplete and the top 10 come back as tasks.
  const ids = { serp: serpPost.status === "fulfilled" ? task(serpPost.value).id : null, ac: acPost.status === "fulfilled" ? task(acPost.value).id : null };
  const [serpRead, acRead] = await Promise.allSettled([
    ids.serp ? waitFor(c, "DATAFORSEO_GET_SERP_GOOGLE_ORGANIC_TASK_ADVANCED_BY_ID", [ids.serp], until) : new Map(),
    ids.ac ? waitFor(c, "DATAFORSEO_GET_SERP_GOOGLE_AUTOCOMPLETE_TASK_ADVANCED_BY_ID", [ids.ac], until) : new Map(),
  ]);
  failed("top 10", serpRead); failed("autocomplete", acRead);
  const serpRes = serpRead.value || new Map(), acRes = acRead.value || new Map();
  const serp = serpRes.get(ids.serp);
  const words = topic.toLowerCase().split(/\s+/).filter((w) => w.length > 2);
  const relevant = (q) => words.length === 0 || words.some((w) => q.toLowerCase().includes(w));
  const suggestions = ((acRes.get(ids.ac) || {}).items || []).map((i) => i.suggestion).filter((s) => s && !/^https?:/.test(s) && relevant(s));
  const paa = ((serp || {}).items || []).filter((i) => i.type === "people_also_ask").flatMap((i) => (i.items || []).map((q) => q.title)).filter(Boolean);

  const rows = [];
  const seen = new Set();
  const add = (query, kind, volume) => { const k = query.toLowerCase(); if (seen.has(k) || k === topic.toLowerCase()) return; seen.add(k); rows.push({ query, kind, volume }); };
  for (const x of items.filter((x) => relevant(x.keyword)).sort((a, b) => (b.search_volume || 0) - (a.search_volume || 0)).slice(0, 100)) add(x.keyword, QUESTION.test(x.keyword) ? "question" : "related", x.search_volume ?? null);
  for (const s of suggestions) add(s, QUESTION.test(s) ? "question" : "autocomplete", items.find((x) => x.keyword === s.toLowerCase())?.search_volume ?? null);
  for (const q of paa) add(q, "question", null);
  for (const r of rows) { if (r.volume == null) r.note = "Google Ads gave no volume for this one"; r.stage = stageOf(r.query); if (!r.stage) r.stage_note = "no stage pattern matched"; }

  // Difficulty for the topic and the related searches, in one call.
  let difficulty = null; let diffNote = "United States";
  if (Date.now() >= until) { diffNote = "not read: out of time"; for (const r of rows) r.difficulty = null; } else try {
    const qs = [topic.toLowerCase(), ...rows.map((r) => r.query.toLowerCase())].filter((q) => q.length >= 3).slice(0, 1000);
    const d = await c.run("DATAFORSEO_POST_DATAFORSEO_LABS_BULK_KEYWORD_DIFFICULTY_LIVE", { keywords: qs, language_code: "en", location_code: US }, { until });
    const by = new Map(((result(d).items) || []).map((i) => [i.keyword, i.keyword_difficulty]));
    difficulty = by.get(topic.toLowerCase()) ?? null;
    for (const r of rows) r.difficulty = by.get(r.query.toLowerCase()) ?? null;
  } catch (e) { for (const r of rows) r.difficulty = null; diffNote = `not read: ${e.message}`; errors.push(`difficulty: ${e.message}`); }

  if (errors.length) throw new Error(`Some calls failed, so nothing was saved: ${errors.join("; ")}`);

  const stages = { rules: "moxywolf-skills:market-awareness-analyzer (its keyword patterns, as server rules)", Unaware: null, "Problem aware": 0, "Solution aware": 0, "Product aware": 0, "Most aware": 0 };
  for (const r of rows) if (r.stage && r.volume) stages[r.stage] += r.volume;
  const selfStage = stageOf(topic);
  if (selfStage && self?.search_volume) stages[selfStage] += self.search_volume;

  const rankers = ((serp || {}).items || []).filter((i) => i.type === "organic").slice(0, 10).map((i) => ({ position: i.rank_group, domain: i.domain, url: i.url, title: i.title || null, snippet: i.description || null }));
  // ponytail: exact match only; partial match pulls unrelated pages for short terms (ODRL matched Laughlin hotels).
  const gptItems = gpt.status === "fulfilled" ? (result(gpt.value).items || []) : [];
  const cited = new Map();
  // Each cited domain keeps its cited pages (address without tracking parameters, and title).
  for (const it of gptItems) for (const s of (it.sections || [it])) for (const a of (s.annotations || [])) {
    const d = host(a.url || ""); if (!d) continue;
    let url = a.url; try { const u = new URL(a.url); u.searchParams.delete("utm_source"); url = u.toString(); } catch {}
    const pages = cited.get(d) || []; if (!pages.some((p) => p.url === url) && pages.length < 5) pages.push({ url, title: a.title || null }); cited.set(d, pages);
  }

  const snapshot = {
    schema: "seo-research/topic/1", topic, run_at: new Date().toISOString(), location: "Worldwide", language: "en",
    location_note: "Search volumes are worldwide; difficulty, the top 10, autocomplete and the AI reads are for the United States.",
    run_by: "dashboard",
    ...(errors.length ? { errors } : {}),
    metrics: {
      monthly_searches: { value: self?.search_volume ?? null, source: kwSlug, read_at, ...(self ? {} : { note: "Google Ads returned no volume for the topic itself" }) },
      trend_12m: { change_pct, series: series.map((m) => ({ month: `${m.year}-${String(m.month).padStart(2, "0")}`, value: m.search_volume })), interval: "monthly", note: "Google Ads monthly searches; the last three months against the first three", source: kwSlug, read_at },
      difficulty: { value: difficulty, note: diffNote, source: "DATAFORSEO_POST_DATAFORSEO_LABS_BULK_KEYWORD_DIFFICULTY_LIVE", read_at },
      top_countries: { values: null, note: "Not read in a dashboard run (it needs Google Trends' task queue).", source: null, read_at },
    },
    related: { source: kwSlug, read_at, difficulty_source: "DATAFORSEO_POST_DATAFORSEO_LABS_BULK_KEYWORD_DIFFICULTY_LIVE", rows },
    stages, awareness: awareness(stages),
    clusters: { skipped: "Clustering runs in chat (searchfit-seo:keyword-clustering); a dashboard run doesn't cluster." },
    rankers: serp ? { source: "DATAFORSEO_GET_SERP_GOOGLE_ORGANIC_TASK_ADVANCED_BY_ID", read_at, note: "United States", rows: rankers } : { rows: [], note: serpPost.status === "rejected" ? `The top-10 call failed: ${serpPost.reason?.message}` : "The top-10 task didn't finish in time; run again for it." },
    ai_cited: {
      source: "DATAFORSEO_GET_AI_OPTIMIZATION_CHAT_GPT_LLM_RESPONSES_LIVE", read_at, prompts: [`What is ${topic}?`], ...(gpt.status === "rejected" ? { note: `The ChatGPT call failed: ${gpt.reason?.message}` } : {}),
      rows: [...cited.entries()].map(([domain, pages]) => ({ domain, answers: 1, of: 1, pages })),
      llm_mentions: { skipped: "LLM mentions run in chat (ai-answer-watch). DataForSEO accepts word_match or partial_match and Composio's schema exact_match or partial_match, so a dashboard run can't ask for a word match, and partial match returns unrelated pages for short terms.", rows: [] },
    },
    audience: { stand_in: "The audience map runs in chat (audience-map skill); a dashboard run doesn't include it.", panels: [], not_available: ["Gender", "Age", "Affinity", "Tool use", "LinkedIn overlap"] },
  };
  return snapshot;
}

// ---------- suggestions for one of my sites ----------

// ctx: { tracked: what the site already tracks, topics: saved topic names, topDomains: [{value, overlap, reason}] from the
// saved topics' newest top 10 }. Ahrefs first; a site Ahrefs has nothing for gets the labeled fallbacks.
export async function suggestSite(domain, kind, ctx, c) {
  const run_at = new Date().toISOString();
  const date = new Date(Date.now() - 864e5).toISOString().slice(0, 10);
  const tracked = new Set((ctx.tracked || []).map((v) => String(v).toLowerCase()));
  const fresh = (v) => v && !tracked.has(String(v).toLowerCase());
  const snap = (source, note, rows) => ({ schema: "seo-research/site-suggest/1", domain, kind, run_at, source, note, rows });
  if (kind === "keywords") {
    const d = await c.run("AHREFS_RETRIEVE_ORGANIC_KEYWORDS", { target: domain, country: "us", date, select: "keyword,volume,best_position,best_position_url", order_by: "volume:desc", limit: 40 });
    if ((d.keywords || []).length && !(d.keywords || []).some((k) => fresh(k.keyword))) return snap("AHREFS_RETRIEVE_ORGANIC_KEYWORDS", "Every keyword Ahrefs has for this site is already tracked.", []);
    const rows = (d.keywords || []).filter((k) => fresh(k.keyword)).slice(0, 25)
      .map((k) => ({ value: k.keyword, volume: k.volume ?? null, position: k.best_position ?? null, url: k.best_position_url ?? null, reason: k.best_position ? `ranks #${k.best_position} now` : "ranks for it now" }));
    if (rows.length) return snap("AHREFS_RETRIEVE_ORGANIC_KEYWORDS", "Keywords this site ranks for in the United States, most searched first (Ahrefs).", rows);
    const seeds = (ctx.topics || []).map((t) => String(t).toLowerCase()).slice(0, 20);
    if (!seeds.length) return snap(null, "Ahrefs has no keywords for this site yet, and there are no saved topics to seed ideas: research or save a topic first.", []);
    const g = await c.run("DATAFORSEO_GET_KW_GOOGLE_ADS_KW_FOR_KW_LIVE", { keywords: seeds, language_code: "en", sort_by: "search_volume" });
    const ideas = (task(g).result || []).filter((x) => x && fresh(x.keyword)).sort((a, b) => (b.search_volume || 0) - (a.search_volume || 0)).slice(0, 25)
      .map((x) => ({ value: x.keyword, volume: x.search_volume ?? null, reason: "Google Ads idea from your saved topics" }));
    return snap("DATAFORSEO_GET_KW_GOOGLE_ADS_KW_FOR_KW_LIVE", "Ahrefs has no keywords for this site yet (it doesn't rank for anything). These are Google Ads ideas seeded with your saved topics.", ideas);
  }
  const d = await c.run("AHREFS_RETRIEVE_ORGANIC_COMPETITORS", { target: domain, country: "us", date, select: "competitor_domain,keywords_common,domain_rating", order_by: "keywords_common:desc", limit: 25 });
  const theirs = (d.competitors || []).filter((x) => x.competitor_domain !== domain);
  if (theirs.length && !theirs.some((x) => fresh(x.competitor_domain))) return snap("AHREFS_RETRIEVE_ORGANIC_COMPETITORS", "Every competitor Ahrefs has for this site is already tracked.", []);
  const rows = theirs.filter((x) => fresh(x.competitor_domain)).slice(0, 15)
    .map((x) => ({ value: x.competitor_domain, overlap: x.keywords_common ?? null, reason: `shares ${x.keywords_common} ranking keywords` }));
  if (rows.length) return snap("AHREFS_RETRIEVE_ORGANIC_COMPETITORS", "Sites that rank for the most of the same keywords in the United States (Ahrefs).", rows);
  const ideas = (ctx.topDomains || []).filter((x) => x.value !== domain && fresh(x.value)).slice(0, 15);
  return snap("saved topics' top 10", ideas.length ? "Ahrefs has no competitors for this site yet. These are the domains most often in Google's top 10 for your saved topics." : "Ahrefs has no competitors for this site yet, and your saved topics have no top 10 saved: research a topic first.", ideas);
}

// ---------- one site check ----------

export async function checkSite(domain, check, site, c, { deadlineMs = 200000 } = {}) {
  const until = Date.now() + deadlineMs;
  const read_at = today();
  if (check === "links") {
    const d = await c.run("DATAFORSEO_GET_BACKLINKS_SUMMARY_LIVE", { target: domain, include_subdomains: true }, { until });
    const r = result(d);
    return { schema: "seo-research/site-links/1", domain, run_at: new Date().toISOString(), run_by: "dashboard",
      backlinks: { value: r.backlinks ?? null, source: "DATAFORSEO_GET_BACKLINKS_SUMMARY_LIVE", read_at },
      referring_domains: { value: r.referring_domains ?? null, source: "DATAFORSEO_GET_BACKLINKS_SUMMARY_LIVE", read_at },
      rank: r.rank ?? null, referring_domain_list: null, new_domains: null, lost_domains: null, spam_flags: [] };
  }
  if (check === "rank") {
    const kws = (site.keywords || []).slice(0, 25);
    if (!kws.length) throw new Error(`Add keywords to track for ${domain} first`);
    const post = await c.run("DATAFORSEO_CREATE_SERP_GOOGLE_ORGANIC_TASK_POST", { tasks: kws.map((k) => ({ keyword: k, depth: 10, language_code: "en", location_code: US })) }, { until });
    const ids = (post.tasks || []).map((t) => t.id);
    const got = await waitFor(c, "DATAFORSEO_GET_SERP_GOOGLE_ORGANIC_TASK_ADVANCED_BY_ID", ids, until);
    const keywords = ids.map((id, i) => {
      const hit = ((got.get(id) || {}).items || []).find((x) => x.type === "organic" && onSite(x.domain, domain));
      return { keyword: kws[i], position: hit ? hit.rank_group : null, url: hit ? hit.url : null, ...(got.has(id) ? {} : { note: "not back in time" }) };
    });
    const ranked = keywords.filter((k) => k.position);
    return { schema: "seo-research/site-rank/1", domain, run_at: new Date().toISOString(), run_by: "dashboard", source: "DATAFORSEO_GET_SERP_GOOGLE_ORGANIC_TASK_ADVANCED_BY_ID", read_at,
      keywords, search_console: { connected: false, rows: [] },
      avg_position: { value: ranked.length ? Math.round((ranked.reduce((a, k) => a + k.position, 0) / ranked.length) * 10) / 10 : null, note: `${ranked.length} of ${keywords.length} keywords in the top 10, United States`, source: "DATAFORSEO_GET_SERP_GOOGLE_ORGANIC_TASK_ADVANCED_BY_ID", read_at } };
  }
  if (check === "crawl") {
    const post = await c.run("DATAFORSEO_CREATE_ON_PAGE_TASK_POST", { target: domain, max_crawl_pages: 500 }, { until });
    const id = task(post).id;
    let r = {};
    while (Date.now() < until) {
      let d;
      try { d = await c.run("DATAFORSEO_GET_ON_PAGE_SUMMARY_BY_ID", { id }, { until }); }
      catch (e) { if (Date.now() >= until) break; if (!PENDING.test(e.message)) throw e; await sleep(Math.max(0, Math.min(6000, until - Date.now()))); continue; }
      r = result(d);
      if (r.crawl_progress === "finished") break;
      await sleep(Math.max(0, Math.min(6000, until - Date.now())));
    }
    const p = r.page_metrics || {}; const chk = p.checks || {};
    const done = r.crawl_progress === "finished";
    return { schema: "seo-research/site-crawl/1", domain, run_at: new Date().toISOString(), run_by: "dashboard", task_id: id,
      pages_crawled: { value: r.crawl_status?.pages_crawled ?? null, source: "DATAFORSEO_GET_ON_PAGE_SUMMARY_BY_ID", read_at, ...(done ? {} : { note: "the crawl was still running when this was saved" }) },
      broken_pages: { value: (chk.is_4xx_code || 0) + (chk.is_5xx_code || 0), source: "DATAFORSEO_GET_ON_PAGE_SUMMARY_BY_ID", read_at },
      duplicate_titles: chk.duplicate_title ?? null, non_indexable: p.non_indexable ?? null, onpage_score: p.onpage_score ?? null };
  }
  throw new Error("check must be rank, links or crawl");
}
