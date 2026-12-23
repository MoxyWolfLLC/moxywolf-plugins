# leadfeeder

[Leadfeeder's official Claude plugin](https://github.com/leadfeeder/leadfeeder-mcp-plugin) by Leadfeeder (Dealfront Group GmbH), Apache-2.0, packaged so a marketplace update installs it (LF-001).

It turns website visitors into a worklist: who came, which accounts matter, who to contact and what to say. In a session the skills are named `leadfeeder:<skill>`:

- `a-getting-started`: a free readiness check. Run it first.
- `daily-visitor-brief`: the last 24 hours of visitors, ranked.
- `visitor-company-brief`: one visiting organization in depth.
- `find-my-buyer`: the right contacts at an account.
- `outreach-companion`: talking points for reaching out to a contact. It drafts. It doesn't send.
- `add-to-pipeline`: adds an organization to your Leadfeeder tags and lists, after you confirm.

The skills talk to Leadfeeder's hosted MCP server, `https://mcp.leadfeeder.com/mcp`. Each person signs in with their own Leadfeeder account the first time a skill calls it. There's no API key to paste. What you can see, and what costs credits, follows your Leadfeeder plan.

The optional `account_id` setting skips the account question in every session. Ask Claude to run `get_account_info` to find it.

MoxyWolf is not affiliated with or endorsed by Leadfeeder or Dealfront. "Leadfeeder" and "Dealfront" are their trademarks.

## What is in here

`skills/` is an exact copy of the six skill folders of upstream version 1.0.0 at commit `cddf27f0771393b01a9a91335b8972e44f48cf45`. `skills/MANIFEST.json` names the source, the commit and the sha256 of every file. Upstream's LICENSE and NOTICE ship unchanged beside them. Nobody edits these files by hand: `vendor_sync.py check` fails if one differs from its hash.

`.claude-plugin/plugin.json` is ours. It declares the same MCP server and the same `account_id` setting as upstream's. [GOVERNANCE.md](GOVERNANCE.md) is ours too, and gives each skill its risk tier.

## Refreshing

The copy changes only through a sync from upstream, in a reviewed pull request:

1. Clone leadfeeder/leadfeeder-mcp-plugin and check out the commit you want.
2. Set `commit` in `skills/MANIFEST.json` to that commit. If upstream added or removed a skill, change `map` and the GOVERNANCE.md table to match.
3. Run `python3 plugins/gstack-execution/scripts/vendor_sync.py sync leadfeeder --from <checkout>`, then `vendor_sync.py check`.
4. Compare upstream's `mcpServers` and `userConfig` with ours, and update ours and `test_leadfeeder_plugin.py` if they moved.
5. Bump this plugin's version in `plugin.json`, its marketplace entry and the history below.

## Version history

- **0.1.0**: LF-001. Leadfeeder plugin 1.0.0 at `cddf27f0771393b01a9a91335b8972e44f48cf45`. Synced with `vendor_sync.py`, no hand edits.
