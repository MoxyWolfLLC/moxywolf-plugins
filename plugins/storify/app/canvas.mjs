// STORIFY story canvas: one MCP Apps tool and its page (STO-001 criteria 7 to 9).
// Plain data and one handler, so a host can mount it. No dependency, no network call, no file written,
// no environment variable read. The one file read is the page beside this module, once, on load.
import { createHash } from "node:crypto";
import { readFileSync } from "node:fs";

const TOOL = "open_story_canvas";
// The page's address carries the first 12 hex characters of the SHA-256 of its bytes, so it changes whenever
// the page does. A host may keep a copy of a page by its address, and an old copy can't answer a new address.
const PAGE = readFileSync(new URL("./canvas.html", import.meta.url));
const URI = `ui://storify/canvas-${createHash("sha256").update(PAGE).digest("hex").slice(0, 12)}.html`;
// The fixed address stays as a second name for the same page, for a chat opened before the address changed.
const FIXED_URI = "ui://storify/canvas.html";
const BEATS = ["S", "T", "O", "R", "I", "FY"];
const EVIDENCE = ["current", "pilot", "planned", "hypothetical", "none"];

const text = (description) => ({ type: "string", description });
// "\\S": text that is empty or only white space counts as missing.
const shown = (description) => ({ type: "string", pattern: "\\S", description });
const perBeat = (schema, description) => ({
  type: "object",
  description,
  properties: Object.fromEntries(BEATS.map((key) => [key, schema])),
  required: BEATS,
});

// The order of `properties` here is the order the fields are checked in, at every level.
const inputSchema = {
  type: "object",
  properties: {
    mode: { type: "string", enum: ["workshop", "audit"], description: "workshop shows the canvas, angles and gaps; audit assesses a draft and leaves it unchanged" },
    title: shown("The story's working title"),
    beats: perBeat({
      type: "object",
      properties: {
        text: shown("The beat, in a sentence or two"),
        note: text("A caveat or a source for the beat"),
        evidence: { type: "string", enum: EVIDENCE, description: "How far the beat's claim is proven; none when nothing backs it" },
      },
      required: ["text", "evidence"],
    }, "The six beats: S Someone, T Tension, O Obstacle, R Risk, I Intervention, FY Future You"),
    angles: {
      type: "array",
      description: "Competing angles the writer chooses from (workshop)",
      items: {
        type: "object",
        properties: { id: text("A short stable id"), title: text("The angle's name"), pitch: text("One or two sentences on the angle") },
        required: ["id", "title", "pitch"],
      },
    },
    gaps: { type: "array", description: "Evidence gaps, one line each", items: { type: "string" } },
    draft: text("The draft, once the writer has chosen an angle. Never in audit mode"),
    status: { type: "string", enum: ["draft", "hold"], description: "draft, or hold when the draft must not go further yet" },
    hold_reason: text("Why the draft is on hold"),
    audit: {
      type: "object",
      description: "Required in audit mode: the source excerpt and one finding per beat",
      properties: {
        excerpt: text("An excerpt of the draft being audited, unchanged"),
        findings: perBeat({ type: "string" }, "One finding per beat"),
      },
      required: ["excerpt", "findings"],
    },
    error: text("A message to show in place of the canvas when it couldn't be built"),
  },
  required: ["mode", "title", "beats"],
};

const isObject = (value) => typeof value === "object" && value !== null && !Array.isArray(value);
const given = (object, key) => Object.hasOwn(object, key) && object[key] !== undefined;

// The first field that doesn't fit `schema`, as { path, why }, or null.
function check(value, schema, path) {
  if (schema.type === "string") {
    if (typeof value !== "string") return { path, why: "must be text" };
    if (schema.enum && !schema.enum.includes(value)) return { path, why: `must be one of ${schema.enum.join(", ")}` };
    if (schema.pattern && !new RegExp(schema.pattern).test(value)) return { path, why: "is empty" };
    return null;
  }
  if (schema.type === "array") {
    if (!Array.isArray(value)) return { path, why: "must be a list" };
    for (let i = 0; i < value.length; i++) {
      const bad = check(value[i], schema.items, `${path}.${i}`);
      if (bad) return bad;
    }
    return null;
  }
  if (!isObject(value)) return { path, why: "must be an object" };
  for (const [key, inner] of Object.entries(schema.properties)) {
    const at = path ? `${path}.${key}` : key;
    if (!given(value, key)) {
      if (schema.required.includes(key)) return { path: at, why: "is missing" };
      continue;
    }
    const bad = check(value[key], inner, at);
    if (bad) return bad;
  }
  return null;
}

// The two rules the schema can't say: an audit needs `audit` and never carries a `draft`.
// Each is named at its own field's place in the order.
function firstInvalid(args) {
  const audit = args.mode === "audit";
  for (const [key, schema] of Object.entries(inputSchema.properties)) {
    if (!given(args, key)) {
      if (inputSchema.required.includes(key)) return { path: key, why: "is missing" };
      if (key === "audit" && audit) return { path: key, why: "is required in audit mode" };
      continue;
    }
    if (key === "draft" && audit) return { path: key, why: "isn't allowed in audit mode, where the draft stays unchanged" };
    const bad = check(args[key], schema, key);
    if (bad) return bad;
  }
  return null;
}

// The value with every field the schema doesn't name removed, and nothing added.
function prune(value, schema) {
  if (schema.type === "array") return value.map((item) => prune(item, schema.items));
  if (schema.type !== "object") return value;
  return Object.fromEntries(
    Object.keys(value)
      .filter((key) => Object.hasOwn(schema.properties, key) && value[key] !== undefined)
      .map((key) => [key, prune(value[key], schema.properties[key])]),
  );
}

const oneLine = (value) => value.replace(/\s+/g, " ").trim();
const refuse = (message) => ({ isError: true, content: [{ type: "text", text: message }] });

function summary(canvas) {
  const parts = [`Story canvas (${canvas.mode === "audit" ? "Audit" : "Workshop"}): ${oneLine(canvas.title)}.`, "Beats: 6."];
  if (canvas.angles) parts.push(`Angles: ${canvas.angles.length}.`);
  if (canvas.gaps) parts.push(`Gaps: ${canvas.gaps.length}.`);
  if (canvas.status) parts.push(`Status: ${canvas.status.toUpperCase()}.`);
  if (canvas.mode === "audit") parts.push("The draft is unchanged.");
  if (canvas.error && canvas.error.trim()) parts.push(`Error: ${oneLine(canvas.error)}`);
  return parts.join(" ");
}

export const tools = [{
  name: TOOL,
  description: "Open the STORIFY story canvas for a Workshop or an Audit: six beats with an evidence label on each, the angles to choose from, the evidence gaps, the draft and its DRAFT or HOLD status. It shows what it is given. It has no model, stores nothing, and never publishes or sends.",
  inputSchema,
  _meta: { ui: { resourceUri: URI } },
}];

const page = { mimeType: "text/html;profile=mcp-app", text: PAGE.toString("utf8") };
export const resources = [{ uri: URI, ...page }, { uri: FIXED_URI, ...page }];

export function call(name, args) {
  if (name !== TOOL) return refuse(`unknown tool ${name}`);
  const input = isObject(args) ? args : {};
  const bad = firstInvalid(input);
  if (bad) return refuse(`${TOOL} refused: ${bad.path} ${bad.why}.`);
  const canvas = prune(input, inputSchema);
  return {
    content: [{ type: "text", text: summary(canvas) }],
    structuredContent: canvas,
    _meta: { ui: { resourceUri: URI } },
  };
}
