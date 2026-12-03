---
name: small-run
description: >
  Send one cheap, menial text job (shrink a long input, extract fields, reformat)
  to a small open model on the Vercel AI Gateway instead of Claude, and get the
  answer back as JSON. Use when a routine or session needs a first pass over a
  pile of text and the result will be checked or used by Claude, not shipped as is.
  Not for anything that goes out in Dorian's name, and not for decisions.
---

# small-run

Run `${CLAUDE_PLUGIN_ROOT}/scripts/small.py run` from this plugin.

1. Estimate first, always:
   `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/small.py" run --prompt "<instruction>" --input <file> --max-usd 0.05 --dry`
2. If the estimate is under the cap and live calls are enabled (see the plugin README), drop `--dry`. The answer comes back as one JSON line: `model`, `output`, `usd`.
3. Treat `output` as a draft from a small model. Check what you rely on. Never send it to anyone as is.

Rules:
- `--max-usd` is required. The script refuses before sending if the estimate passes it. Estimates are not a verified ceiling.
- Every request sets zero data retention. Don't strip it.
- `--model gemma` (default) or `--model qwen` (step up when gemma misses). Nothing else.
- On `stopped: ...`, report the line and do the job yourself or stop; there is no automatic fallback.

Meeting action items: use `references/prompts/action-items.md` as the prompt (plugin README, Recipes).
