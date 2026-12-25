
import { composio, researchTopic, checkSite, stageOf, awareness, suggestSite, SLIM_PY } from "../server/research.mjs";
const out = {};
// The client: one session, the instant account on every call, charges summed, a DataForSEO error raised.
const sent = [];
const fakeFetch = async (url, opt) => { const b = JSON.parse(opt.body); sent.push([url.split("tool_router")[1], b.account || null, opt.headers["x-api-key"]]);
  if (url.endsWith("/session")) return { ok: true, json: async () => ({ session_id: "s1" }) };
  if (b.tool_slug === "BAD") return { ok: true, json: async () => ({ data: { status_code: 40501, status_message: "Invalid Field" }, instant_charge: { amount: 0.001 } }) };
  return { ok: true, json: async () => ({ data: { status_code: 20000, tasks: [{ result: [{}] }] }, instant_charge: { amount: 0.0125 } }) }; };
const c = composio("key-1", fakeFetch);
await c.run("A", {}); await c.run("A", {});
let bad = null; try { await c.run("BAD", {}); } catch (e) { bad = e.message; }
out.client = { sent, spent: c.spent(), calls: c.calls(), bad };
let nokey = null; try { composio(""); } catch (e) { nokey = e.message; }
out.nokey = nokey;
// A whole topic run over a fake client that answers with the shapes DataForSEO gave for ODRL.
const task0 = (d) => d.tasks[0].id;
const T = (result, id) => ({ status_code: 20000, tasks: [{ id, status_code: 20000, result }] });
const answers = {
  DATAFORSEO_GET_KW_GOOGLE_ADS_KW_FOR_KW_LIVE: T([{ keyword: "odrl", search_volume: 720, monthly_searches: [{ year: 2026, month: 11, search_volume: 900 }, { year: 2026, month: 10, search_volume: 880 }, { year: 2026, month: 9, search_volume: 880 },
    { year: 2026, month: 3, search_volume: 590 }, { year: 2026, month: 2, search_volume: 720 }, { year: 2026, month: 1, search_volume: 720 }] }, { keyword: "odrl examples", search_volume: 40 }]),
  DATAFORSEO_CREATE_SERP_GOOGLE_ORGANIC_TASK_POST: T(null, "serp-1"),
  DATAFORSEO_CREATE_SERP_GOOGLE_AUTOCOMPLETE_TASK: T(null, "ac-1"),
  DATAFORSEO_GET_SERP_GOOGLE_ORGANIC_TASK_ADVANCED_BY_ID: T([{ items: [{ type: "organic", rank_group: 1, domain: "www.w3.org", url: "https://www.w3.org/TR/odrl-model/", title: "ODRL Information Model 2.2", description: "The Open Digital Rights Language (ODRL) is a policy expression language." },
    { type: "people_also_ask", items: [{ title: "What is ODRL used for?" }] }] }]),
  DATAFORSEO_GET_SERP_GOOGLE_AUTOCOMPLETE_TASK_ADVANCED_BY_ID: T([{ items: [{ suggestion: "odrl policy" }, { suggestion: "idrlabs" }] }]),
  DATAFORSEO_GET_AI_OPTIMIZATION_CHAT_GPT_LLM_RESPONSES_LIVE: T([{ items: [{ type: "message", sections: [{ text: "ODRL is...", annotations: [{ url: "https://www.w3.org/TR/odrl-vocab/?utm_source=openai", title: "ODRL Vocabulary & Expression 2.2" }, { url: "https://en.wikipedia.org/wiki/ODRL", title: "ODRL" }] }] }] }]),
  DATAFORSEO_POST_DATAFORSEO_LABS_BULK_KEYWORD_DIFFICULTY_LIVE: T([{ items: [{ keyword: "odrl", keyword_difficulty: 26 }] }]),
};
const args = {};
const fake = { run: async (slug, a) => { args[slug] = a; if (!answers[slug]) throw new Error("unexpected " + slug); return answers[slug]; }, spent: () => 0, calls: () => [] };
const s = await researchTopic("ODRL", fake, { deadlineMs: 5000 });
out.topic = { searches: s.metrics.monthly_searches.value, trend: s.metrics.trend_12m.change_pct, difficulty: s.metrics.difficulty.value,
  related: s.related.rows.map((r) => [r.query, r.kind, r.volume, r.stage]), rankers: s.rankers.rows.map((r) => r.domain),
  cited: s.ai_cited.rows.map((r) => r.domain), mentions: s.ai_cited.llm_mentions, called: Object.keys(args).sort(),
  stages: [s.stages["Solution aware"], s.stages["Problem aware"]], awareness: s.awareness.stage, run_by: s.run_by, schema: s.schema,
  ranker0: s.rankers.rows[0], pages: s.ai_cited.rows.map((r) => r.pages) };
out.stage = [stageOf("odrl examples"), stageOf("what is odrl"), stageOf("odrl vs xacml"), stageOf("odrl pricing"), stageOf("odrl")];
out.aw = [awareness({ "Solution aware": 10, "Product aware": 10 }), awareness({})];
// Round-1 F2: past the deadline no call starts, and a task wait stops at the deadline.
const late = []; const lc = composio("k", async (u) => { late.push(u); return { ok: true, json: async () => ({}) }; }, { deadline: Date.now() - 1 });
let lateErr = null; try { await lc.run("A", {}); } catch (e) { lateErr = e.message; }
out.late = [lateErr, late.length];
const notReady = { ...answers, DATAFORSEO_GET_SERP_GOOGLE_ORGANIC_TASK_ADVANCED_BY_ID: { status_code: 20000, tasks: [{ status_code: 40602, result: null }] },
  DATAFORSEO_GET_SERP_GOOGLE_AUTOCOMPLETE_TASK_ADVANCED_BY_ID: { status_code: 20000, tasks: [{ status_code: 40602, result: null }] } };
const t0 = Date.now();
const slow = await researchTopic("ODRL", { run: async (s) => notReady[s], spent: () => 0, calls: () => [] }, { deadlineMs: 300 });
out.slow = [Date.now() - t0 < 2000, slow.rankers.note, slow.metrics.difficulty.note];
// Round-1 F6: a failed call is named, not saved as an empty section.
const broke = { run: async (s) => { if (s === "DATAFORSEO_CREATE_SERP_GOOGLE_ORGANIC_TASK_POST" || s === "DATAFORSEO_GET_AI_OPTIMIZATION_CHAT_GPT_LLM_RESPONSES_LIVE") throw new Error("boom " + s.slice(10, 20)); return answers[s]; }, spent: () => 0, calls: () => [] };
let partErr = null; try { await researchTopic("ODRL", broke, { deadlineMs: 5000 }); } catch (e) { partErr = e.message; }
out.part = partErr;
// Round-3 F6: a response whose body can't be read fails the call, and so the run.
const badBody = (u, o) => { const b = JSON.parse(o.body);
  if (u.endsWith("/session")) return Promise.resolve({ ok: true, json: async () => ({ session_id: "s" }) });
  if (b.tool_slug === "DATAFORSEO_GET_AI_OPTIMIZATION_CHAT_GPT_LLM_RESPONSES_LIVE") return Promise.resolve({ ok: true, status: 200, json: async () => { throw new Error("body aborted"); } });
  return Promise.resolve({ ok: true, json: async () => ({ data: answers[b.tool_slug] }) }); };
let bodyErr = null; try { await researchTopic("ODRL", composio("k", badBody), { deadlineMs: 5000 }); } catch (e) { bodyErr = e.message; }
out.body = bodyErr;
// Review 2 F1: a failed task inside a good envelope fails the call; a created task (20100) doesn't.
const taskFail = composio("k", async (u, o) => { const b = JSON.parse(o.body);
  if (u.endsWith("/session")) return { ok: true, json: async () => ({ session_id: "s" }) };
  const st = b.tool_slug === "POST" ? 20100 : 40501;
  return { ok: true, json: async () => ({ data: { status_code: 20000, tasks: [{ id: "t", status_code: st, status_message: "Invalid Field", result: null }] } }) }; });
let tf = null; try { await taskFail.run("LIVE", {}); } catch (e) { tf = e.message; }
out.taskFail = [tf, task0((await taskFail.run("POST", {})))];
// Review 3 F1: every task in a batch is checked, not just the first.
const batch = composio("k", async (u) => u.endsWith("/session") ? { ok: true, json: async () => ({ session_id: "s" }) }
  : { ok: true, json: async () => ({ data: { status_code: 20000, tasks: [{ id: "a", status_code: 20100 }, { id: "b", status_code: 40501, status_message: "Invalid Field" }] } }) });
let be = null; try { await batch.run("DATAFORSEO_CREATE_SERP_GOOGLE_ORGANIC_TASK_POST", {}); } catch (e) { be = e.message; }
out.batch = be;
// A consumer key (ck_) goes through Composio Connect's MCP endpoint and bills that wallet.
const cSent = [];
const wrap = (outer) => ({ ok: true, status: 200, text: async () => "event: message\ndata: " + JSON.stringify({ jsonrpc: "2.0", id: 1, result: { content: [{ type: "text", text: JSON.stringify(outer) }], isError: false } }) + "\n\n" });
const cc = composio("ck_test", async (u, o) => { const b = JSON.parse(o.body); cSent.push([u, o.headers["x-consumer-api-key"], b.params.name, b.params.arguments.tools[0].tool_slug]);
  if (b.params.arguments.tools[0].tool_slug === "BAD") return wrap({ successful: true, data: { results: [{ response: { successful: false, error: "Invalid request data provided" } }] }, instant_charge: { amount: "0" } });
  return wrap({ successful: true, data: { results: [{ response: { successful: true, data: { status_code: 20000, tasks: [{ id: "x", status_code: 20100 }] } } }] }, error: null, instant_charge: { amount: "0.000600" } }); });
const cd = await cc.run("DATAFORSEO_CREATE_SERP_GOOGLE_AUTOCOMPLETE_TASK", {});
let cBad = null; try { await cc.run("BAD", {}); } catch (e) { cBad = e.message; }
out.consumer = { sent: cSent, task: cd.tasks[0].id, spent: cc.spent(), bad: cBad, via: [cc.via, composio("ak_test", async () => ({})).via] };
// SEO-008: an answer too large for Connect is kept in Composio's sandbox; it is read back slimmed, never taken as empty.
const bashCmds = [];
const big = (stdout) => composio("ck_test", async (u, o) => { const b = JSON.parse(o.body);
  if (b.params.name === "COMPOSIO_REMOTE_BASH_TOOL") { bashCmds.push(b.params.arguments.command); return wrap({ successful: true, data: { stdout }, instant_charge: { amount: "0" } }); }
  return wrap({ successful: true, data: { results: [{ response: { successful: true, data_preview: { status_code: 20000 } } }], remote_file_info: { file_path: "/mnt/files/x/y.json" } }, instant_charge: { amount: "0.09" } }); });
const okBig = big(JSON.stringify({ successful: true, data: { status_code: 20000, tasks: [{ status_code: 20000, result: [{ keyword: "stig", search_volume: 9 }] }] } }));
const bd = await okBig.run("DATAFORSEO_GET_KW_GOOGLE_ADS_KW_FOR_KW_LIVE", { keywords: ["stig"] });
const offErr = async (stdout) => { const c = big(stdout); try { await c.run("DATAFORSEO_GET_KW_GOOGLE_ADS_KW_FOR_KW_LIVE", { keywords: ["stig"] }); return null; } catch (e) { return [e.message, c.spent()]; } };
out.offload = { kw: bd.tasks[0].result[0].keyword, spent: okBig.spent(), cmd: bashCmds[0].includes("'/mnt/files/x/y.json'"), tooBig: await offErr("x".repeat(39999)), empty: await offErr("") };
out.slimPy = SLIM_PY;
// Review 2 F2: when one task read fails, the run waits for the other before failing, so its charge counts.
let acDone = false;
const split = { run: async (s, a) => {
  if (s === "DATAFORSEO_GET_SERP_GOOGLE_ORGANIC_TASK_ADVANCED_BY_ID") throw new Error("40501 gone");
  if (s === "DATAFORSEO_GET_SERP_GOOGLE_AUTOCOMPLETE_TASK_ADVANCED_BY_ID") { await new Promise((r) => setTimeout(r, 80)); acDone = true; }
  return answers[s]; }, spent: () => 0, calls: () => [] };
let splitErr = null; try { await researchTopic("ODRL", split, { deadlineMs: 5000 }); } catch (e) { splitErr = e.message; }
out.split = [splitErr, acDone];
// Review 2 round 2 F6: a crawl summary still queued is waited on, not a failure.
let polls = 0;
const queued = await checkSite("example.com", "crawl", {}, { run: async (s) => {
  if (s === "DATAFORSEO_CREATE_ON_PAGE_TASK_POST") return T(null, "c9");
  if (++polls === 1) throw new Error("DATAFORSEO_GET_ON_PAGE_SUMMARY_BY_ID: task 40602 Task In Queue");
  return T([{ crawl_progress: "finished", crawl_status: { pages_crawled: 42 }, page_metrics: { checks: {} } }]); } }, { deadlineMs: 20000 });
out.queued = [polls, queued.pages_crawled.value, queued.pages_crawled.note || null];
// Round-2 F2: a request still pending at the run's deadline is cut off there, through the real client.
const hang = (u, o) => { const b = JSON.parse(o.body);
  if (u.endsWith("/session")) return Promise.resolve({ ok: true, json: async () => ({ session_id: "s" }) });
  const a = { ...answers, DATAFORSEO_CREATE_ON_PAGE_TASK_POST: T(null, "crawl-1") }[b.tool_slug];
  if (a && !/BY_ID$/.test(b.tool_slug)) return Promise.resolve({ ok: true, json: async () => ({ data: a }) });
  return new Promise((_, rej) => o.signal.addEventListener("abort", () => rej(o.signal.reason))); };
const keep = setInterval(() => {}, 1000); // AbortSignal.timeout's timer doesn't hold a bare script open; a server process is held by its socket
const h0 = Date.now();
const hungTopic = await researchTopic("ODRL", composio("k", hang), { deadlineMs: 400 });
const hungCrawl = await checkSite("example.com", "crawl", {}, composio("k", hang), { deadlineMs: 400 });
out.hung = [Date.now() - h0 < 3000, hungTopic.rankers.note, hungCrawl.pages_crawled.note, hungCrawl.task_id];
clearInterval(keep);
// Round-1 F5: a rank counts the site or its subdomains, not a domain that merely ends the same way.
const rank = await checkSite("example.com", "rank", { keywords: ["k"] }, { run: async (s) => s.includes("TASK_POST") ? { tasks: [{ id: "t1" }] }
  : T([{ items: [{ type: "organic", domain: "anotherexample.com", rank_group: 1, url: "u1" }, { type: "organic", domain: "blog.example.com", rank_group: 4, url: "u4" }] }]) }, { deadlineMs: 5000 });
out.rank = rank.keywords.map((k) => [k.position, k.url]);
// SEO-008: suggestions. Ahrefs first; with nothing there, Google Ads ideas from the saved topics, or the topics' top-10 domains.
const sugg = (ans) => ({ run: async (slug, a) => { (sugg.calls = sugg.calls || []).push([slug, a]); if (!(slug in ans)) throw new Error("unexpected " + slug); return ans[slug]; } });
const ctx = { tracked: ["stig viewer"], topics: ["STIG", "ODRL"], topDomains: [{ value: "cyber.mil", overlap: 2, reason: "in the top 10 for 2 of your topics" }, { value: "tenable.com", overlap: 1, reason: "in the top 10 for 1 of your topics" }] };
const ak = await suggestSite("stigviewer.com", "keywords", ctx, sugg({ AHREFS_RETRIEVE_ORGANIC_KEYWORDS: { keywords: [{ keyword: "stig", volume: 4700, best_position: 7, best_position_url: "https://www.stigviewer.com/stigs" }, { keyword: "stig viewer", volume: 1000, best_position: 2 }] } }));
const fk = await suggestSite("opencontrols.ai", "keywords", ctx, sugg({ AHREFS_RETRIEVE_ORGANIC_KEYWORDS: { keywords: [] }, DATAFORSEO_GET_KW_GOOGLE_ADS_KW_FOR_KW_LIVE: T([{ keyword: "odrl", search_volume: 720 }, { keyword: "stig viewer", search_volume: 1000 }, { keyword: "disa stig", search_volume: 1800 }]) }));
const nk = await suggestSite("opencontrols.ai", "keywords", { ...ctx, topics: [] }, sugg({ AHREFS_RETRIEVE_ORGANIC_KEYWORDS: { keywords: [] } }));
const ac = await suggestSite("stigviewer.com", "competitors", { ...ctx, tracked: ["tenable.com"] }, sugg({ AHREFS_RETRIEVE_ORGANIC_COMPETITORS: { competitors: [{ competitor_domain: "cyber.mil", keywords_common: 212 }, { competitor_domain: "tenable.com", keywords_common: 172 }] } }));
const fc = await suggestSite("opencontrols.ai", "competitors", ctx, sugg({ AHREFS_RETRIEVE_ORGANIC_COMPETITORS: { competitors: [] } }));
// Review F4: Ahrefs data that is all tracked already is not "no data": no fallback call.
const allK = await suggestSite("stigviewer.com", "keywords", { ...ctx, tracked: ["stig"] }, sugg({ AHREFS_RETRIEVE_ORGANIC_KEYWORDS: { keywords: [{ keyword: "stig", volume: 4700 }] } }));
const allC = await suggestSite("stigviewer.com", "competitors", { ...ctx, tracked: ["cyber.mil"] }, sugg({ AHREFS_RETRIEVE_ORGANIC_COMPETITORS: { competitors: [{ competitor_domain: "cyber.mil", keywords_common: 212 }] } }));
out.allTracked = [[allK.source, allK.rows, allK.note], [allC.source, allC.rows, allC.note]];
out.sugg = { ak: [ak.source, ak.rows], fk: [fk.source, fk.rows.map((r) => [r.value, r.volume]), fk.note], nk: [nk.rows.length, nk.note], ac: [ac.source, ac.rows], fc: [fc.source, fc.rows.map((r) => r.value)], schema: ak.schema };
const links = await checkSite("stigviewer.com", "links", {}, { run: async () => T([{ backlinks: 1200, referring_domains: 80, rank: 310 }]) });
out.links = [links.schema, links.domain, links.backlinks.value, links.referring_domains.value];
console.log(JSON.stringify(out));
