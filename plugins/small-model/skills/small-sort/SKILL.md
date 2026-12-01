---
name: small-sort
description: >
  Put a batch of short items (inbox replies, Primebox threads, alerts) in reading
  order with a small open model on the Vercel AI Gateway: likely replies first,
  everything else after. Use when a watcher or routine wakes with many items and
  Claude should read the likely replies first. It only reorders. Every item still
  comes back and still gets read.
---

# small-sort

Run `${CLAUDE_PLUGIN_ROOT}/scripts/small.py sort` from this plugin.

1. For generic items, write one `{"id": "...", "text": "..."}` per line to a JSONL file outside git. For Primebox, use the full-thread export and sender policy in the plugin README, not list snippets. Both files may hold customer data. Never commit them.
2. Estimate: `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/small.py" sort --labels reply,stop,bounce,ooo,junk --items items.jsonl --max-usd 0.10 --dry`
3. For Primebox add `--primebox --sender-policy /path/outside/git/policy.json` to both commands and keep `reply` as the first label. Otherwise use the generic command unchanged. A dry-run estimate is not a verified hard ceiling. If live calls are authorized and all runner safeguards hold, drop `--dry`. Every item comes back as `{"id", "label", "confidence", "first"}` on stdout, in reading order. Any sort run with `--sender-policy` (Primebox, Gmail, LinkedIn DMs) adds a `source` of `sender_rule` or `model` to every row; the protected senders come first and their text is not sent. The spend goes to stderr.
4. Read every item, starting from the top. The label is a hint, not a decision.

Rules:
- The first label in `--labels` is the one to put first. Items with that label, and items whose answer couldn't be read, come first. The rest follow in their original order.
- Never drop, archive, skip or hide an item because of its label or confidence. In the 50-item test, Gemma called 5 of 30 real replies junk or stop at 85 to 100% confidence.
- `--max-usd` is required. The script stops before any request that could pass it.
- Zero data retention on every request. No item text in logs or errors.
- Sorting decides only what gets read first. It never sends, replies or deletes anything.

Recipes for support tickets, LinkedIn DMs and Gmail, with label guides and the sender rule: plugin README, Recipes.
