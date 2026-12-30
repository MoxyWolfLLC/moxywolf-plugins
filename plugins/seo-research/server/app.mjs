// seo-research as a mounted app (STO-002 criterion 3): the three exports the shared host loads.
// Thin on purpose. The tools, the dashboard page and every behaviour live in index.mjs and are not changed here.
import { TOOLS, DASHBOARD_HTML, ToolError, callTool } from "./index.mjs";

export const tools = TOOLS;

// The same entry index.mjs answers resources/list and resources/read with.
export const resources = [{
  uri: "ui://seo-research/dashboard",
  name: "SEO research dashboard",
  mimeType: "text/html;profile=mcp-app",
  text: DASHBOARD_HTML,
  _meta: { ui: { prefersBorder: false } },
}];

// A failed call is a tool result with isError, worded as index.mjs's handle() words it.
export async function call(name, args = {}, ctx = {}) {
  try {
    return await callTool(name, args, ctx.store, ctx.runner ?? null, ctx.defer ?? null);
  } catch (e) {
    return { content: [{ type: "text", text: e instanceof ToolError ? e.message : `seo-research server error: ${e.message}` }], isError: true };
  }
}
