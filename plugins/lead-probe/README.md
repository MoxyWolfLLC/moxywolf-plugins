# lead-probe

Throwaway plugin for one test: Probe A in the MW Plugins handoff of 2026-11-30. Can a PreToolUse hook tell a lead session's Bash call from a background helper's?

It does nothing unless `/tmp/lead-probe/ON` exists. When it does, each Bash call's hook input is written to `/tmp/lead-probe/<epoch>-<pid>.json` and the call is allowed. It never blocks a call and never prints anything.

To run the probe in a new Cowork session: `mkdir -p /tmp/lead-probe && touch /tmp/lead-probe/ON`, run `echo lead`, start one background helper that runs `echo helper`, compare the two records, then `rm -r /tmp/lead-probe`.

Remove this plugin once the probe has run.
