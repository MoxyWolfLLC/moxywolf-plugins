# lead-probe

Throwaway plugin for one test: Probe A in the MW Plugins handoff of 2026-11-30. Can a PreToolUse hook tell a lead session's Bash call from a background helper's?

It does nothing unless `~/.lead-probe/ON` exists. When it does, each Bash call's hook input is written to `~/.lead-probe/<epoch>-<pid>.json` and the call is allowed. It never blocks a call and never prints anything.

To run the probe in a new Cowork session: `mkdir -p ~/.lead-probe && touch ~/.lead-probe/ON` (your own home folder, so no other account can turn it on or read it), run `echo lead`, start one background helper that runs `echo helper`, compare the two records, then `rm -r ~/.lead-probe`.

Remove this plugin once the probe has run.
