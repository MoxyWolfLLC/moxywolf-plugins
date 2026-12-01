# small-model

Sends menial text work to small open models on the Vercel AI Gateway instead of Claude: Gemma 4 26B by default, Qwen 3.6 35B as the step up. Scope and costs: `MW Plugins/02 – Product Strategy/Research & Discovery/local-llm-offload-scope-2026-11-27.md` in MoxyWolfLLC/Projects.

**Version:** see `.claude-plugin/plugin.json`.

## Skills

- `small-run`: one prompt and one input, answer back as JSON.
- `small-sort`: puts a batch of items in reading order, likely replies first. It never drops an item: in the 50-item test Gemma mislabelled 5 of 30 real replies with high confidence.

Both use `scripts/small.py` (Python stdlib, no dependencies). Models and prices: `references/models.json`.

## Primebox sorting

Use `sort --primebox --sender-policy policy.json --items items.jsonl --labels reply,stop,bounce,ooo,junk --guide "$P/references/guides/primebox.md" --model gemma --max-usd 1 --dry` to validate the export and estimate the actual requests without sending. Do not set the live interlock for a dry run. This mode requires one JSON line per selected email, with these fields:

```json
{"id":"fixture-1","sender":"sender@example.invalid","target_index":1,"thread_bodies":["Entire first email.","Entire second email."]}
```

The caller fetches each selected thread through the authorized SalesForge thread-detail read, matches the selected inbound item to its message ID in that thread and takes its bare sender address from that message’s envelope. Set `target_index` to the selected inbound message’s zero-based position in `thread_bodies`; the model labels that body only. Do not use the last sender in the thread or a From line quoted in a body. Supply every full plain-text body in thread order, with no snippets, silent truncation, thread summaries or attachment payloads. If the inbound envelope or any body cannot be recovered, stop before the benchmark. The script validates shape, target position and unique IDs; it cannot verify that an export is authentic or that text was not truncated at the source.

Use a separate local JSON policy containing `self`, `team` and `prior_outbound` address lists, and optionally a `keep` list of never-junk addresses that fit none of them. Build the first two lists from the owner's approved addresses and team roster. Build the last from actual sent mail or confirmed outbound receipts, not prospects, enrollments, body text or model guesses. For a rerun, pin the known-sender facts to the original sample cutoff to avoid hindsight. Missing or invalid policy or envelope data stops the sort before dispatch. The script compares whole addresses case-insensitively; it does not assume aliases, domain-wide team membership or plus-address equivalence.

The sender rule runs before the model. A match comes back first as `reply` with `source: "sender_rule"` and is not sent to the model. Unprotected rows use `source: "model"`; only their thread text and target position are sent, not the separate envelope or address lists. No row is dropped. A protected label is a reading-order rule, not an instruction to dismiss an unsubscribe or a human review.

Primebox dry runs report the item, protected and model-request counts, the estimate for the full prepared bodies and whether it fits the requested cap. The estimate is not an enforceable ceiling. A hard-cap run also needs independent, conservative per-request pricing and a verified budget guard before dispatch. A soft provider budget, the dry estimate, or an observed low bill is not a substitute.

Keep all real exports, policy files and key material outside git. Only use an approved sandbox and model route for any live benchmark. Report counts and spend, not body text or addresses. This plugin does not fetch, alter, send or delete anything in SalesForge.

## Recipes

Four approved first passes. Each one only orders, tags or drafts for Claude or the agent that owns the work; Gemma never sends, decides, archives or writes to a system of record. Items, policy files and output stay outside git.

| Use | Who runs it | Command | Input |
|---|---|---|---|
| Support tickets: urgency, then topic | the agent drafting support replies | `sort --labels urgent,normal,low --guide "$P/references/guides/support-urgency.md"` then `sort --labels access,bug,how-to,billing,feature,sales,junk --guide "$P/references/guides/support-topic.md"` | `{"id","text"}` per ticket: subject and the customer's messages |
| LinkedIn DMs: reply, stop, junk | the agent that sweeps DMs | `sort --labels reply,stop,junk --guide "$P/references/guides/reply-stop.md" --sender-policy policy.json` | `{"id","text","sender"}`, sender `li:<member id>` from the conversation, not the text |
| Gmail: people first | the agent reading the inbox | `sort --labels person,notice,newsletter,junk --guide "$P/references/guides/gmail.md" --sender-policy policy.json` | `{"id","text","sender"}`, sender the bare From address of the envelope |
| Meeting action items | any agent with the notes | `run --prompt "$(cat "$P/references/prompts/action-items.md")" --input notes.txt` | the notes as text |

Run each as `python3 "$P/scripts/small.py" ...` with `P="${CLAUDE_PLUGIN_ROOT}"` (or the plugin folder when run by hand), so guide and prompt paths resolve from the plugin, not the working directory. All commands also take `--model gemma --max-usd N` and start with `--dry`. `--guide` adds label rules to the instruction; the shipped guides carry Dorian's rules: a polite "not interested" is stop, meeting notes are never junk. A guide's `Labels:` line must match `--labels` exactly (order aside), or the run stops, so each channel uses its own guide: `reply-stop.md` for LinkedIn DMs, `primebox.md` for Primebox. The topic labels are a starting set for the support team to replace.

`stop` is an outreach disposition (stop contacting this person), not a review-priority score. Dorian's rule: a polite decline from a person stops outreach and still counts as a real reply when ranking what to read or benchmarking a sort. Keep the two apart: score a benchmark on whether a person wrote, and don't feed the one-label output into a live workflow as both.

`--sender-policy` works outside Primebox too: the same `self`, `team`, `prior_outbound` lists, plus an optional `keep` list for never-junk senders that fit none of those (a protected sender, not mapped into another group). Lists may also hold `li:<member id>` entries for LinkedIn. Mailboxes match case-insensitively; LinkedIn ids are kept verbatim and match case-sensitively until LinkedIn's id casing is verified, so copy them exactly from the conversation metadata. A listed sender comes first with the first label and `source: "sender_rule"`, and its text is not sent. Build `prior_outbound` from mail or DMs the owner actually sent. A `protected` field in the items file is ignored; only the policy protects.

Corrections: `--examples corrections.jsonl --recipe gmail` (recipes: `support-urgency`, `support-topic`, `linkedin-dm`, `gmail`, `primebox`; any other name stops the run) adds every saved correction for that recipe to the instruction as a worked example. One JSON line per correction: `{"recipe", "text", "label", "rule"}`, where `text` is a short excerpt (sender, subject, a line or two; 600 characters at most) and `label` is one of that run's `--labels`. The 600-character limit keeps requests small; it is a size guideline, not a confidentiality control. Every example goes to the model in every request, so a file being outside git doesn't make its examples local-only: save only approved, sanitized excerpts, and keep the file in a private store, never in this repo. Examples count toward the cost estimate, which is still an estimate and not a verified hard cap.

Action items come back as `{"items": [{"owner","action","due","quote"}]}`. Claude checks each against its quote in the notes before anyone relies on it.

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
