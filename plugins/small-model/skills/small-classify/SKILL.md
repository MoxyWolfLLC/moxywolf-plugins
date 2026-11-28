---
name: small-classify
description: >
  Sort a batch of short items (inbox replies, Primebox threads, alerts) into a
  fixed label set with a small open model on the Vercel AI Gateway, one line per
  item with a label, a confidence and a to_claude flag. Use when a watcher or
  routine wakes with many items and only some need Claude's attention. Items the
  model is unsure of are flagged for Claude, never dropped.
---

# small-classify

Run `${CLAUDE_PLUGIN_ROOT}/scripts/small.py classify` from this plugin.

1. Write the items to a JSONL file outside any repo: one `{"id": "...", "text": "..."}` per line. Items may hold customer data; never commit them.
2. Estimate: `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/small.py" classify --labels reply,stop,bounce,ooo,junk --items items.jsonl --max-usd 0.10 --dry`
3. If live calls are enabled (plugin README), drop `--dry`. Each item comes back as `{"id", "label", "confidence", "to_claude"}` on stdout; the spend goes to stderr.
4. Look at every item with `to_claude: true` yourself (confidence under 0.8, or a label outside the set). Act on the rest as sorted.

Rules:
- Labels are lower-case, at least two. The model must answer with one of them or the item goes to Claude.
- `--max-usd` is required; the script stops before any request that could pass it.
- Zero data retention on every request. No item text in logs or errors.
- Sorting decides what Claude reads first. It never sends, replies or deletes anything.
