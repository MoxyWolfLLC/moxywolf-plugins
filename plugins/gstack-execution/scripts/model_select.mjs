#!/usr/bin/env node
// MR-001: Jev recommends the builder's model for an item, and routes only after its
// recommendations have been scored against outcomes.
//
//   model_select.mjs recommend <packet.json> [DESIGN.md]   write `model_selection` into the packet
//   model_select.mjs score --repo <path>                   read the ledger, print agreement
//
// Why a separate script: the recommendation needs a model and a network, and the dispatcher is
// stdlib Python that runs offline on purpose. `peer_review.py open` reads the field this writes and
// `record-release` appends the outcome beside it (MR-001.4); this script never touches the review.
//
// The model answers five typed questions. A rule table HERE maps the answers to a tier. The model
// never names a model: a router whose output is free text cannot be scored row by row.
//
// DC-001: the questions go to the decider council (plugins/council/scripts/decider_council.py), three
// decision models from three vendors on the gateway's /v1/decisions wire. In `shadow` and `route` the
// rule table reads Jev's answers, as before, and every voice is recorded beside it. In `quorum` mode,
// allowed only once the council's gate says the majority is at least as right as Jev alone for this
// caller, the table reads the majority; a tie (one voice left) falls to the dearer tier.
//
// ponytail: one request per item, five booleans, three voices. A recommendation costs a few cents at most.
import fs from 'node:fs';
import path from 'node:path';
import { execFileSync } from 'node:child_process';
import { pathToFileURL, fileURLToPath } from 'node:url';
import { resolveCredential } from './packet_coverage.mjs';

const HERE = path.dirname(fileURLToPath(import.meta.url));
const MODEL = process.env.GSTACK_COVERAGE_MODEL ?? 'typesafe-ai/jev';   // the voice the shadow/route table reads
// DC-001.7: the council script, called by path (the precedent is ship.py naming agent_token.py by path)
export const DECIDER = process.env.GSTACK_DECIDER_SCRIPT ?? path.resolve(HERE, '..', '..', 'council', 'scripts', 'decider_council.py');
export const CALLER = 'model_select';
export const TIERS = ['floor', 'standard', 'light'];   // most capable first; nothing selects below `light`
export const ROUTE_MIN_LINES = 20;
export const ROUTE_MIN_AGREEMENT = 0.90;
// MR-002.2 and .3: one bar per answer. Spending more needs less certainty than spending less, because
// a wrong cheap pick costs a failed build and a wrong dear pick costs a few cents.
export const RISKY_BAR = 0.70;      // at or above: `floor`, before any other row
export const UPGRADE_BAR = 0.30;    // trust_boundary and cross_file select `floor` at this
export const DOWNGRADE_BAR = 0.60;  // docs_only selects `light` at this, with has_tests below HAS_TESTS_BAR
export const HAS_TESTS_BAR = 0.50;
export const THRESHOLDS = { risky: RISKY_BAR, upgrade: UPGRADE_BAR, downgrade: DOWNGRADE_BAR, has_tests: HAS_TESTS_BAR };
const BARS = { risky: RISKY_BAR, trust_boundary: UPGRADE_BAR, cross_file: UPGRADE_BAR, docs_only: DOWNGRADE_BAR, has_tests: HAS_TESTS_BAR };

// MR-001.1: the questions, listed here and in the contract, asked verbatim.
export const QUESTIONS = {
  trust_boundary: {
    type: 'boolean',
    instructions: 'Does this item change code on a trust boundary: authentication, authorization, payment, credentials or secrets, the agent\'s GitHub token or app, a repository ruleset, a CI workflow, or anything that decides what an agent may do?',
    criteria: { true: 'At least one criterion, named path or introduced link changes such code.',
                false: 'Nothing in the item touches such code.' },
  },
  cross_file: {
    type: 'boolean',
    instructions: 'Does building this item need reasoning across more than one source file at once: a change in one file that only makes sense together with a change in another, a protocol between a writer and a reader, or a contract several files must agree on?',
    criteria: { true: 'The criteria require coordinated changes in two or more files, or a shape two or more files must agree on.',
                false: 'Each criterion can be met inside one file, or the item is not code.' },
  },
  docs_only: {
    type: 'boolean',
    instructions: 'Is this item documentation, configuration, a status line, or a version move only, with no change to executable code or tests?',
    criteria: { true: 'Every criterion is satisfied by editing prose, configuration or version strings.',
                false: 'At least one criterion changes executable code or a test.' },
  },
  has_tests: {
    type: 'boolean',
    instructions: 'Do the criteria name executable tests the build must add or make pass (a test file, a suite, a CI job that reports counts)?',
    criteria: { true: 'A criterion names a test file, suite or CI check by name.',
                false: 'No criterion names an executable test.' },
  },
  // MR-002.1: the risk axis, from the Jev Model Router intake.
  risky: {
    type: 'boolean',
    instructions: 'Does this item change code that touches production data, money, credentials or secrets, or an irreversible action: a migration, a deletion of tracked files, a send, a payment, a merge to a protected branch?',
    criteria: { true: 'At least one criterion, named path or introduced link changes such code or performs such an action.',
                false: 'Nothing in the item touches production data, money, credentials, secrets or an irreversible action.' },
  },
};

// MR-001.2: deterministic, in this order. The first row whose condition holds fires.
export const RULES = [
  { rule: 'risky',          tier: 'floor',    when: (a) => a.risky },            // MR-002.2: first
  { rule: 'trust_boundary', tier: 'floor',    when: (a) => a.trust_boundary },
  { rule: 'cross_file',     tier: 'floor',    when: (a) => a.cross_file },
  { rule: 'docs_only',      tier: 'light',    when: (a) => a.docs_only && !a.has_tests },
  { rule: 'default',        tier: 'standard', when: () => true },
];

export function decide(answers) {
  // each answer is read against its own bar (MR-002.3), so `booleans` says which bars were cleared
  const a = Object.fromEntries(Object.keys(QUESTIONS).map(k => [k, (answers[k]?.probability ?? 0) >= BARS[k]]));
  const row = RULES.find(r => r.when(a));
  return { tier: row.tier, rule: row.rule, booleans: a, thresholds: THRESHOLDS };
}

// DC-001.7: the five questions on the council's wire. A predicate's instructions carry the criteria
// text the old boolean form kept beside it, so a voice reads the same question Jev always has.
export function councilQuestions() {
  return Object.entries(QUESTIONS).map(([name, q]) => ({
    type: 'predicate', name,
    instructions: `${q.instructions} Answer yes when: ${q.criteria.true} Answer no when: ${q.criteria.false}`,
  }));
}

export const DEAREST = (tiers) => TIERS.find(t => tiers.includes(t)) ?? null;   // floor over standard over light

// Ask the council. Returns the parsed output of `decider_council.py ask`, or {error}.
// DC-008: with a budget ({file, run, pricing}) the council reserves before it sends (DC-003); its exit 5
// (a charge above its reservation) comes back as `exit5` on the answers it printed.
export function askCouncil(inputs, env = process.env, ref = 'packet', budget = null) {
  const args = [DECIDER, 'ask', '--caller', CALLER, '--ref', ref, '--input', '-', '--questions', JSON.stringify(councilQuestions()), '--compact'];
  if (budget) {
    args.push('--budget', budget.file, '--run', budget.run);
    if (budget.pricing) args.push('--pricing', budget.pricing);
  }
  let out;
  try {
    out = execFileSync('python3', args, { input: JSON.stringify(inputs), encoding: 'utf8', env, maxBuffer: 16 << 20, stdio: ['pipe', 'pipe', 'pipe'] });
  } catch (e) {
    // exit 1 is the council's own "every voice unavailable"; its stdout is still the record. So is exit 5's,
    // and a refusal's {"refused": reason}.
    if (e.stdout) { try { const o = JSON.parse(e.stdout); if (e.status === 5) o.exit5 = true; return o; } catch { /* fall through */ } }
    return { error: `${e.code ?? ''} ${(e.stderr || e.message || '').toString().trim()}`.trim() };
  }
  try { return JSON.parse(out); } catch (e) { return { error: `council output was not JSON: ${e.message}` }; }
}

// Per voice and for the majority: {probability} answers in the shape decide() reads, or null when a
// voice missed any of the five.
export function voiceAnswers(council, who) {
  const a = {};
  for (const k of Object.keys(QUESTIONS)) {
    const q = council.answers?.[k];
    const v = who === 'majority' ? q?.majority : q?.by_voice?.[who]?.probability;
    if (typeof v !== 'number') return null;
    a[k] = { probability: v };
  }
  return a;
}

export function councilGate(env = process.env) {
  try {
    const out = execFileSync('python3', [DECIDER, 'gate', '--caller', CALLER], { encoding: 'utf8', env, stdio: ['ignore', 'pipe', 'pipe'] });
    return JSON.parse(out);
  } catch (e) {
    if (e.stdout) { try { return JSON.parse(e.stdout); } catch { /* fall through */ } }
    return { ok: false, reason: 'gate_unavailable', why: (e.stderr || e.message || '').toString().trim() };
  }
}

export const FILE_HEAD_LINES = 60;   // F1 (review 20261013-175825): the model reads the named files, not only their names
// ponytail: a line cap alone doesn't bound a one-line file (a 243 KB JSON fixture made Jev answer HTTP 400); chars bound it too
export const FILE_HEAD_CHARS = 8000;

// F1 (review 20261013-182804): a named file is read from the packet's head commit through git, never
// from the working tree, and only as a path inside the repository. `git show <head>:<rel>` refuses
// `..`, absolute paths and anything the commit does not track, and follows no symlink out of the tree.
// MR-007: the per-file caps don't bound the sum; the budget does. Jev took 106 KB of inputs and refused 124 KB.
export const INPUT_BUDGET_BYTES = 96000;
export const FILE_HEAD_FLOOR_CHARS = 500;

export function readAtHead(repoPath, head, rel, headChars = FILE_HEAD_CHARS) {
  if (!repoPath || !head || !/^[A-Za-z0-9_.-][A-Za-z0-9_./-]*$/.test(rel) || rel.split('/').includes('..')) return { path: rel, exists: false };
  let text;
  try {
    text = execFileSync('git', ['-C', repoPath, 'show', `${head}:${rel}`], { encoding: 'utf8', stdio: ['ignore', 'pipe', 'ignore'], maxBuffer: 16 << 20 });
  } catch { return { path: rel, exists: false }; }
  const lines = text.split('\n');
  const top = lines.slice(0, FILE_HEAD_LINES).join('\n');
  const out = { path: rel, exists: true, at: head, lines: lines.length, head: top.slice(0, headChars) };
  if (top.length > headChars) out.head_truncated_at_chars = headChars;
  return out;
}

// F2 (review 20261013-182804, round 2): an item's "Links introduced" is read from that item's own
// section only, bounded by the next heading of any level, and an item the design file does not
// declare, or declares without the line, is refused: a recommendation over inputs the contract
// names but the script did not read is not a recommendation.
export function linksIntroduced(items, designText, isPlan = false) {
  const out = [];
  if (isPlan) {
    // F1 (review 20261013-193610): a goal item is `<goal>/<n>`, the n-th top-level numbered entry of
    // goals/<id>/PLAN.md (as goal_run.py counts them, by position), and a plan declares no links;
    // the entry's own title stands in, labelled as such, so the model reads what the plan says.
    const entries = [...designText.matchAll(/^(\d+)\.\s+(\S.*)$/gm)].map(m => m[2].trim());
    for (const item of items) {
      const n = Number((item.match(/^[a-z0-9][a-z0-9-]*\/(\d+)$/) ?? [])[1]);
      if (!n || n > entries.length) throw new Error(`the plan declares no item ${item} (${entries.length} items)`);
      out.push({ item, links_introduced: `(plan item, no links declared) ${entries[n - 1]}` });
    }
    return out;
  }
  for (const item of items) {
    const esc = item.replace(/[.*+?^${}()|[\]\\\/]/g, '\\$&');
    const head = designText.match(new RegExp(`^### ${esc} [^\\n]*$`, 'm'));
    if (!head) throw new Error(`the design file declares no item ${item}`);
    const body = designText.slice(head.index + head[0].length).split(/^#{2,3} /m)[0];
    const m = body.match(/^\*\*Links introduced:\*\* ([^\n]+)/m);
    if (!m) throw new Error(`item ${item} has no "Links introduced" line in its own section`);
    out.push({ item, links_introduced: m[1].trim() });
  }
  return out;
}

// What the model reads: the criteria, the files they name (their head, at the packet's head commit,
// when that commit tracks them), and the item's "Links introduced".
export function inputsFrom(packet, designText, repoPath = packet.repos?.[0]?.path, head = packet.repos?.[0]?.head, isPlan = false) {
  const crits = (packet.acceptance_criteria ?? []).map(c => String(c).replace(/\s+/g, ' ').trim());
  // a path is the first token inside backticks when it has a slash or an extension: `scripts/x.mjs recommend <packet>` names scripts/x.mjs
  const paths = [...new Set(crits.flatMap(c => [...c.matchAll(/`([^`]+)`/g)].map(m => m[1].trim().split(/\s+/)[0])
                                              .filter(t => /^[A-Za-z0-9_.-][A-Za-z0-9_./-]*$/.test(t) && (t.includes('/') || /\.[a-z0-9]{1,5}$/.test(t)))))];
  const links = linksIntroduced(packet.items ?? [], designText, isPlan);
  // the override is a positive integer of bytes and nothing else; any other value leaves the constant in force (review 20261208-014420 F3)
  const override = process.env.GSTACK_MODEL_SELECT_INPUT_BUDGET ?? '';
  const budget = /^[1-9][0-9]*$/.test(override) ? Number(override) : INPUT_BUDGET_BYTES;
  // MR-007: shrink the file heads, never the criteria, until the serialized inputs fit Jev's context
  // input_bytes is the size of the inputs as sent, itself and the other recorded fields included: a fixed
  // point, since the number's own digits are part of what is measured (review 20261208-014420 F1)
  const measure = (o) => { o.input_bytes = 0; let n = JSON.stringify(o).length;
    for (let k = 0; k < 4; k++) { o.input_bytes = n; const m = JSON.stringify(o).length; if (m === n) break; n = m; }
    return o.input_bytes; };
  let cap = FILE_HEAD_CHARS, inputs;
  for (;;) {
    const files = paths.map((rel) => readAtHead(repoPath, head, rel, cap));
    inputs = { items: packet.items ?? [], criteria_count: crits.length, criteria: crits, paths_named: paths,
               files_read: files.filter(f => f.exists).length, files, links_introduced: links };
    if (cap !== FILE_HEAD_CHARS) inputs.heads_truncated_to_chars = cap;
    if (measure(inputs) <= budget) break;
    if (cap <= FILE_HEAD_FLOOR_CHARS) { inputs.input_over_budget = true; measure(inputs); break; }
    cap = Math.max(FILE_HEAD_FLOOR_CHARS, Math.floor(cap / 2));
  }
  return inputs;
}

export function repoId(repoPath) {
  const url = execFileSync('git', ['-C', repoPath, 'remote', 'get-url', 'origin'], { encoding: 'utf8' }).trim();
  const m = url.match(/github\.com[:/]([^/]+)\/([^/]+?)(?:\.git)?$/);
  if (!m) throw new Error(`${repoPath}: origin is not a github.com repository`);
  return `${m[1]}-${m[2]}`;
}

export function reviewRoot(env = process.env) {
  if (!env.GSTACK_PEER_REVIEW_DIR) throw new Error('GSTACK_PEER_REVIEW_DIR is not set; the ledger lives under the review root and nowhere else');
  return env.GSTACK_PEER_REVIEW_DIR;
}

// MR-006: the cumulative ledgers live under GSTACK_HISTORY_DIR when it is set, so they accumulate across items.
export function historyRoot(env = process.env) {
  return env.GSTACK_HISTORY_DIR || reviewRoot(env);
}

export function ledgerPath(repoPath, env = process.env) {
  return path.join(historyRoot(env), 'model-selection', repoId(repoPath) + '.jsonl');
}

export function readLedger(file) {
  if (!fs.existsSync(file)) return [];
  return fs.readFileSync(file, 'utf8').split('\n').filter(Boolean).map(l => JSON.parse(l));
}

// MR-001.5: cleared means at most two rounds and no blocking finding. Counted, never characterised.
// Every released line is counted per tier (F4, review 20261013-182804). Only shadow lines feed the
// route gate and `agreement` (MR-001.6 asks for shadow history): a line written in route mode ran on
// the recommended tier, so its outcome says nothing about whether the recommendation was safe.
export function scoreLines(lines) {
  const per = Object.fromEntries(TIERS.map(t => [t, { items: 0, cleared: 0, not_cleared: 0, routed: 0 }]));
  const perRule = Object.fromEntries(RULES.map(r => [r.rule, { items: 0, cleared: 0 }]));   // MR-002.4
  let overridden = 0, routed = 0, cheapOk = 0, cheap = 0, shadow = 0;
  for (const l of lines) {
    if (l.override) { overridden += 1; continue; }
    const t = l.recommendation?.tier;
    if (!per[t]) continue;
    const ok = (l.outcome?.rounds_used ?? 99) <= 2 && (l.outcome?.blocking_findings ?? 99) === 0;
    per[t].items += 1; per[t][ok ? 'cleared' : 'not_cleared'] += 1;
    const rule = l.recommendation?.rule;
    if (perRule[rule]) { perRule[rule].items += 1; if (ok) perRule[rule].cleared += 1; }
    if (l.recommendation?.mode !== 'shadow') { routed += 1; per[t].routed += 1; continue; }
    shadow += 1;
    if (t !== 'floor') { cheap += 1; if (ok) cheapOk += 1; }
  }
  const scored = shadow;
  // agreement is compared unrounded (F4: 0.8996 printed as 0.9 must not pass 0.90); printed to 3 places
  return { lines: lines.length, scored, overridden, routed, per_tier: per, per_rule: perRule,
           agreement: cheap ? cheapOk / cheap : 0, cheap_recommended: cheap };
}

export function routeAllowed(summary) {
  // MR-005: the 20 counts the lines agreement is read over (standard and light), not every shadow line,
  // so one cleared cheaper line among twenty floor lines can't open route mode at agreement 1 over 1.
  const ok = summary.cheap_recommended >= ROUTE_MIN_LINES && summary.agreement >= ROUTE_MIN_AGREEMENT;
  return { ok, lines: summary.scored, cheap_recommended: summary.cheap_recommended, agreement: Number(summary.agreement.toFixed(3)), needs_lines: ROUTE_MIN_LINES, needs_agreement: ROUTE_MIN_AGREEMENT };
}

// MR-001.4: a review that never reached record-release has no line. The score names how many such
// reviews of this repository exist under the review root, so a thin ledger is not read as a full one.
export function openReviews(repoPath, ledgerLines, env = process.env) {
  const root = reviewRoot(env);
  const seen = new Set(ledgerLines.map(l => l.review_id));
  let skipped = 0;
  let dirs = [];
  try { dirs = fs.readdirSync(root); } catch { return 0; }
  for (const d of dirs) {
    const pf = path.join(root, d, 'packet.json');
    if (!fs.existsSync(pf) || seen.has(d)) continue;
    let pk;
    try { pk = JSON.parse(fs.readFileSync(pf, 'utf8')); } catch { continue; }
    if (pk.model_selection?.status === 'checked' && (pk.repos ?? []).some(r => path.resolve(r.path) === path.resolve(repoPath))) skipped += 1;
  }
  return skipped;
}

function printScore(s, file, skipped) {
  console.log(`ledger ${file}: ${s.lines} lines, ${s.scored} scored (shadow), ${s.overridden} overridden, ${s.routed} routed, ${skipped} open or abandoned reviews skipped`);
  for (const t of TIERS) {
    const p = s.per_tier[t];
    console.log(`  ${t.padEnd(8)} ${p.items} items, ${p.cleared} cleared in at most 2 rounds with no blocking finding, ${p.not_cleared} did not, ${p.routed} of them routed`);
  }
  console.log(`  by rule  ${RULES.map(r => `${r.rule} ${s.per_rule[r.rule].items} fired ${s.per_rule[r.rule].cleared} cleared`).join(', ')}`);
  console.log(`agreement ${Number(s.agreement.toFixed(3))} over ${s.cheap_recommended} standard/light recommendations`);
}

async function recommend(packetPath, designPath) {
  // DC-008: the run's council budget, read here and checked before any credential, gate or council call
  const budgetFile = process.env.GSTACK_COUNCIL_BUDGET || '';
  const budgetRun = process.env.GSTACK_COUNCIL_RUN || '';
  const budgetRequired = process.env.GSTACK_COUNCIL_BUDGET_REQUIRED === '1';
  const budgetPricing = process.env.GSTACK_COUNCIL_PRICING || '';
  // F2 (review 20261013-182804): without the design file the item's "Links introduced" is never read,
  // and a recommendation over fewer inputs than the contract names is not a recommendation.
  if (!designPath || !fs.existsSync(designPath)) {
    console.error('usage: model_select.mjs recommend <packet.json> <DESIGN.md | goals/<id>/PLAN.md>  (the design file is required: it carries the item\'s Links introduced)');
    process.exit(2);
  }
  const packet = JSON.parse(fs.readFileSync(packetPath, 'utf8'));
  const prior = packet.model_selection ?? {};
  const override = prior.override;
  if (override !== undefined) {
    // MR-001.7: a person's override wins, is recorded, and may not go below `light`.
    if (!override || !TIERS.includes(override.tier) || !String(override.reason ?? '').trim()) {
      console.error(`model_selection.override must be {tier: one of ${TIERS.join('|')}, reason}; got ${JSON.stringify(override)}`);
      process.exit(2);
    }
  }
  const designText = fs.readFileSync(designPath, 'utf8');
  let inputs;
  const isPlan = /(?:^|\/)goals\/[a-z0-9][a-z0-9-]*\/PLAN\.md$/.test(designPath.replace(/\\/g, '/'));
  try { inputs = inputsFrom(packet, designText, packet.repos?.[0]?.path, packet.repos?.[0]?.head, isPlan); } catch (e) { console.error(`model selection refused: ${e.message}`); process.exit(2); }
  const requested = process.env.GSTACK_MODEL_ROUTING;
  const wanted = requested === 'route' ? 'route' : requested === 'quorum' ? 'quorum' : 'shadow';
  const write = (fields) => {
    packet.model_selection = { model: MODEL, checked_at: new Date().toISOString(), inputs, ...fields,
                               ...(override !== undefined ? { override } : {}),
                               declared_tier: prior.declared_tier ?? null,
                               // MR-001.6 as amended: who applied the tier. An interactive session takes it as advice;
                               // a runner that starts the builder on it writes `launched`. Nothing launches today.
                               routing: prior.routing === 'launched' ? 'launched' : 'advice' };
    fs.writeFileSync(packetPath, JSON.stringify(packet, null, 2) + '\n');
  };

  // DC-008.3 and .4: half a budget is never a budget, and a required one that isn't named sends nothing
  const refuseBudget = (why) => {
    write({ status: 'unusable', mode: wanted === 'route' ? 'shadow' : wanted, why });
    console.error(`model selection unusable: ${why}`);
    process.exit(4);
  };
  if (!budgetFile !== !budgetRun) refuseBudget('council_budget_incomplete');
  if (budgetRequired && !budgetFile) refuseBudget('council_budget_required');
  const budget = budgetFile ? { file: budgetFile, run: budgetRun, pricing: budgetPricing || null } : null;

  let cred, env;
  if (budget) {
    // DC-008.5: the council's own key rule (DC-003.2) decides the key; no uncapped key reaches the child
    cred = { source: 'council_budget' };
    env = { ...process.env };
    delete env.AI_GATEWAY_API_KEY;
    delete env.GSTACK_AIGATEWAY_ENV;
  } else {
    cred = resolveCredential();
    if (!cred.key) {
      write({ status: cred.status, mode: wanted === 'route' ? 'shadow' : wanted, why: cred.why, consulted: cred.consulted });
      console.error(`model selection ${cred.status}: ${cred.why}`);
      process.exit(cred.status === 'unavailable' ? 0 : 4);
    }
    env = { ...process.env, AI_GATEWAY_API_KEY: cred.key };
  }

  // MR-001.6: route only on a scored history. Checked before the model is asked, so a refusal costs nothing.
  // DC-001.6: quorum only once the council's gate passes for this caller; otherwise the table reads Jev.
  let mode = wanted, route_refused = null, quorum_refused = null;
  if ((wanted === 'route' || wanted === 'quorum') && !env.GSTACK_HISTORY_DIR) {
    // MR-006.3: a gate that can't name the one ledger it should read has not examined its history
    mode = 'shadow';
    const refusal = { reason: 'insufficient_history', history: 'unset', why: 'GSTACK_HISTORY_DIR is not set; the gate reads only the ledger under it' };
    if (wanted === 'route') route_refused = refusal; else quorum_refused = refusal;
    console.error(`${wanted} refused: insufficient_history (history unset: GSTACK_HISTORY_DIR is not set). Running in shadow mode.`);
  } else if (wanted === 'route') {
    const file = ledgerPath(packet.repos[0].path);
    const gate = routeAllowed(scoreLines(readLedger(file)));
    if (!gate.ok) {
      mode = 'shadow';
      route_refused = { reason: 'insufficient_history', ...gate, ledger: file };
      console.error(`route refused: insufficient_history (${gate.lines} scored lines, ${gate.cheap_recommended} of them standard or light, agreement ${gate.agreement}; needs ${gate.needs_lines} standard or light at ${gate.needs_agreement}). Running in shadow mode.`);
    }
  } else if (wanted === 'quorum') {
    const gate = councilGate(env);
    if (!gate.ok) {
      mode = 'shadow';
      quorum_refused = gate;
      console.error(`quorum refused: ${gate.reason} (${gate.lines ?? 0} scored council lines, majority ${gate.majority_rate ?? 0} against jev ${gate.jev_rate ?? 0}; needs ${gate.needs_lines ?? 20} with the majority at or above jev). Running in shadow mode.`);
    }
  }

  if (!fs.existsSync(DECIDER)) {
    write({ status: 'broken', mode, why: `the decider council script is missing at ${DECIDER}` });
    console.error(`model selection broken: ${DECIDER} is missing (the council plugin ships it)`);
    process.exit(3);
  }
  const council = askCouncil(inputs, env, (packet.items ?? []).join(',') + '@' + (packet.repos?.[0]?.head ?? '').slice(0, 7), budget);
  if (council.refused) {
    // DC-008.6: a refusal is typed and never retried
    write({ status: 'unusable', mode, why: `council refused: ${council.refused}`, credential_source: cred.source,
            council_budget: { run: budget?.run ?? null, refused: council.refused } });
    console.error(`model selection unusable: council refused: ${council.refused}`);
    process.exit(4);
  }
  // DC-008.8: copied from the council's output, never computed here
  const council_budget = budget ? {
    run: budget.run, budget_file: budget.file, left_usd: council.budget?.left_usd ?? null,
    voices: (council.voices ?? []).filter(v => v.budget_state)
      .map(v => ({ model: v.model, reserved_usd: v.reserved_usd, settled_usd: v.settled_usd, budget_state: v.budget_state })),
    ...(council.exit5 ? { ceiling_exceeded: true } : {}) } : null;
  const withBudget = council_budget ? { council_budget } : {};
  // DC-008.7 (review t7720omy F1): every exit after the council answered keeps an overrun's diagnostic and exit 6
  const leave = (code) => {
    if (council_budget?.ceiling_exceeded) { console.error('council budget overrun'); process.exit(6); }
    process.exit(code);
  };
  if (council.error) {
    write({ status: 'unusable', mode, why: `the decider council failed: ${council.error}`, credential_source: cred.source });
    console.error(`model selection unusable: ${council.error}`);
    process.exit(4);
  }
  // every voice is recorded, with the tier the table would have given it (DC-001.3)
  const voices = (council.voices ?? []).map(v => {
    const a = voiceAnswers(council, v.model);
    return { model: v.model, status: v.status, latency_ms: v.latency_ms, cost: v.cost ?? null,
             ...(v.unavailable ? { unavailable: v.unavailable } : {}),
             answers: a, ...(a ? { tier: decide(a).tier, rule: decide(a).rule } : {}) };
  });
  const majorityAnswers = voiceAnswers(council, 'majority');
  const agreed = Object.keys(QUESTIONS).every(k => council.answers?.[k]?.agreed === true);
  const tie = Object.keys(QUESTIONS).some(k => council.answers?.[k]?.tie === true);
  const quorum = { line_id: council.id, ledger: council.ledger, status: council.quorum, agreed, tie, voices,
                   majority_answers: majorityAnswers, ...(majorityAnswers ? { majority_tier: decide(majorityAnswers).tier, majority_rule: decide(majorityAnswers).rule } : {}) };

  const jevAnswers = voiceAnswers(council, MODEL);
  if (!jevAnswers && mode !== 'quorum') {
    // DC-001.3: Jev unavailable is `unusable` as before; the other voices are still on the record
    const why = council.answers ? (Object.values(council.answers).map(q => q.by_voice?.[MODEL]?.unavailable).find(Boolean) ?? 'no answer') : 'no answers';
    write({ status: 'unusable', mode, why: `${MODEL} was unavailable: ${why}`, credential_source: cred.source, quorum, ...withBudget,
            ...(route_refused ? { route_refused } : {}), ...(quorum_refused ? { quorum_refused } : {}) });
    console.error(`model selection unusable: ${MODEL} ${why}`);
    leave(4);
  }

  let d, source;
  if (mode === 'quorum') {
    const tiers = voices.filter(v => v.tier).map(v => v.tier);
    if (tie || !majorityAnswers) {
      // DC-001.7: a tie is not a decision; it falls to the dearer tier any voice gave (Dorian's one exception to majority)
      if (!tiers.length) {
        write({ status: 'unusable', mode, why: 'no voice answered', credential_source: cred.source, quorum, quorum_refused, ...withBudget });
        console.error('model selection unusable: no voice answered'); leave(4);
      }
      d = { tier: DEAREST(tiers), rule: 'quorum_tie', booleans: null, thresholds: THRESHOLDS };
      source = 'quorum_tie';
    } else {
      const m = decide(majorityAnswers);
      d = { ...m, rule: 'quorum_majority', majority_rule: m.rule };
      source = 'quorum_majority';
    }
  } else {
    d = decide(jevAnswers);
    source = MODEL;
  }
  // MR-001.7 as amended: a person's override can't take a trust-boundary or risky item below the floor.
  // A quorum tie records no booleans, so there any answering voice whose own answers clear either bar protects the floor.
  const floorBars = (b) => (b.trust_boundary ? 'trust-boundary' : b.risky ? 'risky' : null);
  const protectedBy = d.booleans ? floorBars(d.booleans)
    : voices.map(v => voiceAnswers(council, v.model)).filter(Boolean).map(a => floorBars(decide(a).booleans)).find(Boolean) ?? null;
  if (override && override.tier !== 'floor' && protectedBy) {
    const why = `override_below_floor: this item's ${protectedBy} answer clears its bar, so it runs on the floor; an override to ${override.tier} is refused (MR-001.7)`;
    // a budgeted call was paid for: its record is kept (without a budget the packet is left as before)
    if (council_budget) write({ status: 'unusable', mode, why, credential_source: cred.source, quorum, ...withBudget });
    console.error(why);
    leave(2);
  }
  const applied = override ? override.tier : d.tier;
  write({ status: 'checked', mode, answers: mode === 'quorum' ? (majorityAnswers ?? jevAnswers) : jevAnswers, answers_from: source,
          booleans: d.booleans, rule: d.rule, ...(d.majority_rule ? { majority_rule: d.majority_rule } : {}), tier: d.tier, thresholds: d.thresholds,
          applied_tier: applied, credential_source: cred.source,
          input_tokens: (council.voices ?? []).reduce((n, v) => n + (v.input_tokens ?? 0), 0),
          quorum, jev_tier: jevAnswers ? decide(jevAnswers).tier : null, ...withBudget,
          ...(route_refused ? { route_refused } : {}), ...(quorum_refused ? { quorum_refused } : {}) });
  console.log(`model selection (${mode}): tier ${d.tier} by rule ${d.rule}` +
              (override ? `; override to ${override.tier}: ${override.reason}` : '') +
              `\n  council ${council.quorum}, ${agreed ? 'answers agreed' : 'answers split'}: ` + voices.map(v => `${v.model} ${v.tier ?? 'unavailable'}`).join(', ') +
              (d.booleans ? `\n  ${Object.entries(d.booleans).map(([k, v]) => `${k}=${v}`).join('  ')}` : '') +
              `\n  bars: risky ${RISKY_BAR}, upgrade ${UPGRADE_BAR}, downgrade ${DOWNGRADE_BAR}, has_tests ${HAS_TESTS_BAR}`);
  leave(route_refused || quorum_refused ? 5 : 0);   // DC-008.7: on an overrun the answers stand and the exit is 6
}

async function main() {
  const [cmd, ...rest] = process.argv.slice(2);
  if (cmd === 'recommend' && rest[0]) return recommend(rest[0], rest[1]);
  if (cmd === 'score') {
    const i = rest.indexOf('--repo');
    if (i < 0 || !rest[i + 1]) { console.error('usage: model_select.mjs score --repo <path>'); process.exit(2); }
    const file = ledgerPath(rest[i + 1]);
    const lines = readLedger(file);
    printScore(scoreLines(lines), file, openReviews(rest[i + 1], lines));
    return;
  }
  console.error('usage: model_select.mjs recommend <packet.json> [DESIGN.md] | score --repo <path>');
  process.exit(2);
}

if (process.argv[1] && import.meta.url === pathToFileURL(fs.realpathSync(process.argv[1])).href) await main();
