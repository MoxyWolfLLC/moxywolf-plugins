# DC-004 probe: a plugin hook sees `AskUserQuestion` in a Cowork cloud session

Date: 2026-11-30. Session: Cowork cloud session `session_01JPBmVTPdTNSLjNDRnuAzyC` (project MW Plugins), Dorian present.

## 1. The hook sees the card tool (DC-004.1)

The model-router plugin registers a PreToolUse hook with no matcher (`plugins/model-router/hooks/hooks.json`, `route.py pre-tool-use`). It logs every tool call it sees to `~/.gstack/model-routing/<date>-<session>.jsonl` in the session's container. The session sent one question card, Dorian's approval of DC-004, marked `metadata.source: "reserved:design"`. The ledger then held these two lines, read with `grep -h '"AskUserQuestion"' ~/.gstack/model-routing/*.jsonl`:

```
{"class": "unclassified", "routed": false, "tool": "AskUserQuestion", "tool_use_id": "toolu_01HoG9MoymC1Uf5NPjTBrKMp", "ts": "2026-11-30T16:00:11Z"}
{"class": "unclassified", "routed": false, "tool": "AskUserQuestion", "tool_use_id": "toolu_01HoG9MoymC1Uf5NPjTBrKMp", "ts": "2026-11-30T16:04:31Z"}
```

Both lines carry the same `tool_use_id`, 4 min 20 s apart; the answer came back after the second. model-router registers only SessionStart, PreToolUse and SessionEnd hooks (read from its `hooks.json` the same day), so both are PreToolUse: the hook ran twice for one card, once when the card was sent and again before its result returned. The gate's answer depends only on the card's input, so a second run gives the same allow or deny. A plugin PreToolUse hook therefore runs on `AskUserQuestion` in a Cowork cloud session, under the tool name the matcher in `plugins/council/hooks/hooks.json` uses.

Not shown by this probe: that a `deny` from that hook stops the card in Cowork. That's DC-004.8's release evidence, in a live session after the update.

## 2. The gateway answers from every shell

`curl -s -o /dev/null -w '%{http_code}' https://ai-gateway.vercel.sh/v1/models` returned `200` from the Cowork cloud container and `200` from the Cowork device VM. The 2026-10-18 note that the device VM's proxy refuses it is stale.

## 3. Where the key is

The cloud container has no gateway key (`env` holds no `AI_GATEWAY_API_KEY` or `GSTACK_AIGATEWAY_ENV`). The vault's `aigateway.env` is readable from the device under `MoxyWolf Vault/_Shared Knowledge/Agents and Plugins/`. So in a cloud session `decider_council.py ask` runs through the device shell, as DC-004.3 says.
