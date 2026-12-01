# Lead-mode probes, 2026-11-30 (DC-005.1)

Both probes ran in one Cowork cloud session on 2026-11-30 (Pacific), 2026-12-01 (UTC). The probe hook was the throwaway `lead-probe` plugin (#432, removed in #433): a PreToolUse hook on `Bash` that wrote each call's hook input to `~/.lead-probe/<epoch>-<pid>.json` while `~/.lead-probe/ON` existed, and allowed every call.

## Probe A: can a hook tell the lead from a helper?

Passed.

The lead's record (`1796087397-386.json`), a Bash call made by the main session:

```json
{"session_id":"319dbf51-67a6-5287-aa76-a1f5430b652a","transcript_path":"","cwd":"/home/claude","prompt_id":"daf6ed77-5a11-49da-bca6-cdf81d92320e","permission_mode":"auto","effort":{"level":"medium"},"hook_event_name":"PreToolUse","tool_name":"Bash","tool_input":{"command":"ls -la ~/.lead-probe/","description":"List probe records"},"tool_use_id":"toolu_014tPSkfBqtrup1Ao91zeGtC"}
```

The helper's record (`1796087401-434.json`), a Bash call made by one background helper started with the Agent tool:

```json
{"session_id":"319dbf51-67a6-5287-aa76-a1f5430b652a","transcript_path":"","cwd":"/home/claude","prompt_id":"daf6ed77-5a11-49da-bca6-cdf81d92320e","permission_mode":"auto","agent_id":"ad79409e3aae2d17a","agent_type":"general-purpose","effort":{"level":"medium"},"hook_event_name":"PreToolUse","tool_name":"Bash","tool_input":{"command":"echo helper","description":"Print the word helper"},"tool_use_id":"toolu_0173vtiLuh8ADripoj5CyHUT"}
```

Fields that differ:

- `agent_id`: present on the helper's record (`ad79409e3aae2d17a`), absent on the lead's.
- `agent_type`: present on the helper's record (`general-purpose`), absent on the lead's.
- `tool_input` and `tool_use_id`: different, as they are for any two calls.

Fields that match: `session_id`, `prompt_id`, `transcript_path`, `cwd`, `permission_mode`, `effort`, `hook_event_name`, `tool_name`.

The lead's planned `echo lead` call ran in the same Bash call that created `~/.lead-probe/ON`, which the hook checked before the call ran, so that call wasn't recorded. The `ls` above is the lead's next Bash call and stands in for it. A third record, the lead's own `cat` of the records under a later `prompt_id`, also had no `agent_id`.

## Probe B: does a background helper outlive the lead's reply?

Passed.

| Event | Time (UTC) | Source |
|---|---|---|
| Lead start | 2026-12-01T01:10:20Z | `/tmp/lead-probe/lead-start.txt`, written by the lead |
| Helper start | 2026-12-01T01:10:22Z | `/tmp/lead-probe/helper-start.txt`, written by the helper |
| Helper done | 2026-12-01T01:25:28Z | `/tmp/lead-probe/helper-done.txt`, written by the helper |

The lead started one background helper and ended its reply right away. The helper ran two foreground `sleep 450` calls (a single foreground command is capped at ten minutes) and wrote `helper-done.txt` 15 minutes 6 seconds after it started. The lead read the three files itself after the helper reported, and again at a `send_later` check-in at 01:31 UTC, then deleted the folder.

Not probed: a desktop Cowork session on the Mac, and a helper running past the session's own idle shutdown.
