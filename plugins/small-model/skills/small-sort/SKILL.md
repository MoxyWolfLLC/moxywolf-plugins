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

1. Write the items to a JSONL file outside any repo: one `{"id": "...", "text": "..."}` per line. Items may hold customer data. Never commit them.
2. Estimate: `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/small.py" sort --labels reply,stop,bounce,ooo,junk --items items.jsonl --max-usd 0.10 --dry`
3. If live calls are enabled (plugin README), drop `--dry`. Every item comes back as `{"id", "label", "confidence", "first"}` on stdout, in reading order. The spend goes to stderr.
4. Read every item, starting from the top. The label is a hint, not a decision.

Rules:
- The first label in `--labels` is the one to put first. Items with that label, and items whose answer couldn't be read, come first. The rest follow in their original order.
- Never drop, archive, skip or hide an item because of its label or confidence. In the 50-item test, Gemma called 5 of 30 real replies junk or stop at 85 to 100% confidence.
- `--max-usd` is required. The script stops before any request that could pass it.
- Zero data retention on every request. No item text in logs or errors.
- Sorting decides only what gets read first. It never sends, replies or deletes anything.
