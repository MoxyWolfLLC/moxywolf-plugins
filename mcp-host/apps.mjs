// The one list of MoxyWolf MCP apps the shared host serves (STO-002). A third app is one more line here,
// and one more import line in api/mcp.mjs so the deployment carries it.
// Each module exports `tools`, `resources` and `call(name, args, ctx)`.
import path from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";

// The repository root, found from this file and not from the working directory.
const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");

export const apps = [
  { name: "seo-research", path: "plugins/seo-research/server/app.mjs" },
  { name: "storify", path: "plugins/storify/app/canvas.mjs" },
];

// Loads every app and joins them. Two tools with one name, or two resources with one URI, stop the host
// here, with both apps named, before it answers anything.
export async function loadApps(list = apps) {
  const tools = [], resources = [];
  const toolOwner = new Map(), resourceOwner = new Map();
  const claim = (owners, kind, key, app) => {
    const other = owners.get(key);
    if (other) throw new Error(`mcp-host: apps "${other.name}" and "${app.name}" both have the ${kind} ${key}`);
    owners.set(key, app);
  };
  for (const entry of list) {
    const mod = await import(pathToFileURL(path.resolve(ROOT, entry.path)).href);
    if (!Array.isArray(mod.tools) || !Array.isArray(mod.resources) || typeof mod.call !== "function") {
      throw new Error(`mcp-host: app "${entry.name}" (${entry.path}) must export tools, resources and call`);
    }
    const app = { name: entry.name, call: mod.call };
    for (const tool of mod.tools) { claim(toolOwner, "tool", tool.name, app); tools.push(tool); }
    for (const resource of mod.resources) { claim(resourceOwner, "resource", resource.uri, app); resources.push(resource); }
  }
  const call = (name, args, ctx) => {
    const app = toolOwner.get(name);
    if (!app) return { isError: true, content: [{ type: "text", text: `unknown tool ${name}` }] };
    return app.call(name, args, ctx);
  };
  return { tools, resources, call };
}
