// The hosted store: public.seo_research_files in Supabase, one row per path (references/snapshots.md).
// The table has RLS on and no grants. The server reaches it only through two security-definer functions,
// seo_research_read and seo_research_write (server/supabase/*.sql), with the project's publishable key; each
// checks the same token the connector URL carries against a hash in seo_research_private.config. So no
// service key is held anywhere, and a caller without the token reads nothing even with the publishable key.

export function supabaseStore(token, url = process.env.SUPABASE_URL, key = process.env.SUPABASE_PUBLISHABLE_KEY, f = fetch) {
  if (!url || !key) throw new Error("SUPABASE_URL and SUPABASE_PUBLISHABLE_KEY must be set");
  const rpc = (name) => `${url.replace(/\/$/, "")}/rest/v1/rpc/${name}`;
  const headers = { apikey: key, Authorization: `Bearer ${key}`, "Content-Type": "application/json" };
  // mode "insert": write only if the path is new. mode "cas": write only if the row still holds `expect` (null: absent).
  const write = async (mode, rel, body, expect = null) => {
    const r = await f(rpc("seo_research_write"), { method: "POST", headers, body: JSON.stringify({ p_token: token, p_path: rel, p_body: body, p_mode: mode, p_expect: expect }) });
    if (!r.ok) throw new Error(`store write failed: ${r.status} ${await r.text()}`);
    return (await r.json()) === true;
  };
  return {
    async all() {
      const files = new Map();
      for (let from = 0; ; from += 1000) {
        const r = await f(rpc("seo_research_read"), { method: "POST", headers: { ...headers, Range: `${from}-${from + 999}` }, body: JSON.stringify({ p_token: token }) });
        if (!r.ok) throw new Error(`store read failed: ${r.status} ${await r.text()}`);
        const rows = await r.json();
        for (const row of rows) files.set(row.path, row.body);
        if (rows.length < 1000) return files;
      }
    },
    insert: (rel, body) => write("insert", rel, body),
    cas: (rel, expected, body) => write("cas", rel, body, expected),
  };
}
