# small-model

Sends menial text work to small open models on the Vercel AI Gateway instead of Claude: Gemma 4 26B by default, Qwen 3.6 35B as the step up. Scope and costs: `MW Plugins/02 – Product Strategy/Research & Discovery/local-llm-offload-scope-2026-11-27.md` in MoxyWolfLLC/Projects.

**Version:** see `.claude-plugin/plugin.json`.

## Skills

- `small-run`: one prompt and one input, answer back as JSON.
- `small-sort`: puts a batch of items in reading order, likely replies first. It never drops an item: in the 50-item test Gemma mislabelled 5 of 30 real replies with high confidence.

Both use `scripts/small.py` (Python stdlib, no dependencies). Models and prices: `references/models.json`.

## Rules the script enforces

- Zero data retention on every request (`providerOptions.gateway.zeroDataRetention: true`).
- `--max-usd` is required. The script refuses before sending if the estimate passes it, and before each request if spend plus that request's estimate could. Missing or invalid usage is charged at the estimate. Estimates use the UTF-8 bytes of the messages plus an assumed 256-token envelope and the full 1,024-token output budget, at catalog prices. They are estimates, not a verified ceiling.
- Failures print one `stopped: ...` line naming only the model, the HTTP status or the input line. Item text and upstream text never reach a message. Nothing falls back to Claude.
- Credential: `AI_GATEWAY_API_KEY`, or the file `GSTACK_AIGATEWAY_ENV` names, the same convention as model-router.

## Going live

Live calls are held. The script refuses anything but `--dry` unless `SMALL_MODEL_LIVE=approved` is set. That's Dorian's call, after:

1. The 50-item model test (MoxyWolfLLC/Projects, `MW Plugins/06 – Engineering/model-offload-test/`) has picked the default model.
2. He has named the Gateway key, ideally a dedicated one with its own budget.

## Test

`python3 scripts/test_small.py` (offline, no network, no key).
