# DC-005 criterion 10: lead mode in a live Cowork session

Recorded 2026-11-30, in a cloud Cowork session on the MW Plugins project (session 01JPBmVVMCvPsVwLC9EnX3XE), with council 0.20.0 synced into the session, at moxywolf-plugins main `43fbe0a`. Times are Pacific, with UTC beside them. The calendar date in PT is November 30; in UTC it's December 1.

## 1. Switch on

About 9:20 PM PT (2026-12-01T05:20Z). The lead ran `true lead-mode on`. The hook wrote the marker and answered with:

```
PreToolUse:Bash hook error: lead mode on: /root/.claude/lead-mode/fea577d4-c0ba-58dd-84a1-f175e7c5f240. Read plugins/council/commands/lead.md for the brief and report rules.
```

## 2. A lead Bash call is denied

About 9:20 PM PT (2026-12-01T05:20Z). The lead ran `echo lead-bash-probe`. The hook refused it with:

```
PreToolUse:Bash hook error: DC-005 lead mode is on for this session: the lead reads, starts and messages helpers, and talks to Dorian. It doesn't make changes itself.
```

followed by:

```
Start a background helper with the Agent tool (run_in_background: true) using the brief in /lead, and wait for its report. To leave lead mode, run: true lead-mode off
```

## 3. A lead Read call is allowed

After step 2; the exact time wasn't recorded, so it falls between about 9:20 PM PT (2026-12-01T05:20Z) and step 5. The lead's Read call passed the hook. It came back with the tool's own "File does not exist" for `/mnt/user-data/uploads/cowork-folders/moxywolf-vault-f17a1a18da65/CLAUDE.md`, not a hook refusal.

To be plain about it: the hook allowed the call, but no file content was read. This shows the gate lets Read through. It doesn't show a successful read.

## 4. A helper's Bash call is allowed in the same session

9:20:40 PM PT (2026-12-01T05:20:40Z). A background helper, started by the lead in the same session, ran `echo helper-bash-probe $(date -u +%FT%TZ)` and printed:

```
helper-bash-probe 2026-12-01T05:20:40Z
```

No hook refusal. Source: the helper's own report to the lead. The exit code wasn't displayed.

## 5. Switch off

Before 9:28:19 PM PT (2026-12-01T05:28:19Z); the exact time wasn't recorded. The lead ran `true lead-mode off`. It ran: no output, no refusal. `true` prints nothing, so the absence of a refusal is the only evidence here. Step 6 shows the gate allowed a lead Bash call after the switch-off, which is what a deleted marker produces; the marker file itself wasn't inspected, so this doesn't prove it was deleted.

## 6. A lead Bash call is allowed after switch off

9:28:19 PM PT (2026-12-01T05:28:19Z). The lead ran `echo lead-bash-after-off $(date -u +%FT%TZ); echo rc=$?` and it printed:

```
lead-bash-after-off 2026-12-01T05:28:19Z
rc=0
```

## 7. Switched back on

Right after step 6, about 9:28 PM PT (2026-12-01T05:28Z), the lead switched lead mode back on with `true lead-mode on`. The refusal text was the same as in step 1.

## Separately: DC-004 in the same session

The lead's own account is that DC-004's ask gate refused an unmarked AskUserQuestion card in this session. The refusal text wasn't kept, so it isn't quoted here and this file isn't criterion 8 evidence for DC-004; that evidence is `docs/evidence/DC-004-criterion-8-live-2026-11-30.md`, from another session.

The decider council then failed on its ledger under `GitHub/Projects/MW Plugins/06 – Engineering/peer-reviews` on the Drive mount, in both `ask` and `gate`, with:

```
OSError: [Errno 35] Resource deadlock avoided
```

Whatever the gate did, the council behind it couldn't write or read its ledger on the mount in this run.

## Not verified here

- Lead mode in a desktop Cowork session on the Mac. This run was a cloud session only.
- A helper running past about 15 minutes. The helper in step 4 finished in seconds. Probe B in DESIGN.md covers a 15-minute helper from an earlier session, not this one.
