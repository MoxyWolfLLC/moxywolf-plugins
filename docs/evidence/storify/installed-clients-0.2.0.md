# STORIFY 0.2.0 in installed clients

What each client did with the `storify` plugin, version 0.2.0, taken from the goal branch `goal/storify-plugin` at commit `dd1505dc953eff4d409de1fefa1ebc4858c74888` and not from `main`. This file holds no session text.

Nothing was published or sent by any invocation recorded here, and no 4D command ran in any of them. A 4D command is any command under `plugins/4d-blog-engine/commands/`.

## Claude Code

Claude Code 2.1.358. The marketplace was added from a checkout of the goal branch, in a separate configuration folder (`CLAUDE_CONFIG_DIR=/tmp/storify-cc-config`), so no marketplace or plugin command was run against the machine's own Claude Code setup, which already has a marketplace named `moxywolf-plugins`. That marketplace entry and the list of installed plugins there are unchanged.

One thing did change there, and it was the client's doing: each headless session ran under the machine's own setup, and at the start of a session the client refreshes what it keeps in step by itself. During these runs it replaced six account-synced plugin copies with the account's current ones (the old copies went to its own trash folder) and refreshed the cache of the built-in official marketplace. None of them is `storify`.

| Fact | Result |
|---|---|
| listing | yes. After `claude plugin marketplace add <checkout>`, `claude plugin list --available --json` listed `storify@moxywolf-plugins`, version 0.2.0, source `./plugins/storify` |
| install | yes. `claude plugin install storify@moxywolf-plugins` exited 0, and `claude plugin list` showed it enabled at 0.2.0, user scope |
| command name | `storify:storify`, typed as `/storify:storify` |
| alias | none shown. The session lists the one entry; `claude plugin details` shows two components named `storify`, the command and the skill |
| one invocation, from the installed copy | not exercised: the separate configuration folder is not signed in, so its session stopped before the model was called, and signing it in was outside this item |
| one invocation, plugin loaded for the session | yes. The ten acceptance runs each invoked `/storify:storify` with the plugin loaded for that one session by `claude -p --plugin-dir plugins/storify` from the checkout, under the machine's signed-in configuration. The session showed the plugin as `storify@inline`, 0.2.0. See `acceptance-0.2.0.md` |

So the invocation fact for Claude Code comes from a session-loaded plugin, not from the copy the marketplace installed.

## Cowork

not exercised: the Claude desktop app on this Mac was hosting the build session, and the coordinator did not drive its settings to upload a plugin while the run depended on it; the zip is built and checked (sha256 1aac12984c63248e34704d5d62be0f5e163ea8398c29b98e3eaf66baeb1e5ecf) and was not uploaded

| Fact | Result |
|---|---|
| listing | not applicable, installed by upload |
| install | not exercised: the Claude desktop app on this Mac was hosting the build session, and the coordinator did not drive its settings to upload a plugin while the run depended on it; the zip is built and checked (sha256 1aac12984c63248e34704d5d62be0f5e163ea8398c29b98e3eaf66baeb1e5ecf) and was not uploaded |
| command name and alias | not exercised: the Claude desktop app on this Mac was hosting the build session, and the coordinator did not drive its settings to upload a plugin while the run depended on it; the zip is built and checked (sha256 1aac12984c63248e34704d5d62be0f5e163ea8398c29b98e3eaf66baeb1e5ecf) and was not uploaded |
| one invocation | not exercised: the Claude desktop app on this Mac was hosting the build session, and the coordinator did not drive its settings to upload a plugin while the run depended on it; the zip is built and checked (sha256 1aac12984c63248e34704d5d62be0f5e163ea8398c29b98e3eaf66baeb1e5ecf) and was not uploaded |

The zip is built and waiting: `/tmp/storify-acceptance/storify-0.2.0.plugin`, a zip of the contents of the goal branch's `plugins/storify/` at the commit above. It has 23 entries, lists `.claude-plugin/plugin.json` at its root, and its SHA-256 is `1aac12984c63248e34704d5d62be0f5e163ea8398c29b98e3eaf66baeb1e5ecf`. It is not committed.

## Codex

codex-cli 0.180.0, with the model its configuration on the machine names, `gpt-6-astra`.

| Fact | Result |
|---|---|
| listing | not applicable |
| install | not applicable |
| one run | yes. One `codex exec` run in a checkout of the goal branch, told to follow `plugins/storify/commands/storify.md` on the Quick scenario's input, with no write access, exited 0 and returned one draft in the format that scenario's Required result names: one post. It read the command file, the skill file and the reference files, and ran nothing else. `git status --porcelain` in the checkout was empty afterwards |

The command, from the checkout, with the prompt saved in a file:

```text
codex exec -s read-only --web-search disabled --ephemeral -C <checkout> --json \
  -o /tmp/storify-acceptance/codex.last.txt "$(cat /tmp/storify-acceptance/codex.prompt.txt)" < /dev/null
```

## What was added and removed

| Where | Added | Removed |
|---|---|---|
| Claude Code, separate configuration folder `/tmp/storify-cc-config` | marketplace `moxywolf-plugins`, from the checkout | yes, `claude plugin marketplace remove moxywolf-plugins`, exit 0 |
| Claude Code, separate configuration folder `/tmp/storify-cc-config` | plugin `storify@moxywolf-plugins`, user scope | yes, `claude plugin uninstall storify@moxywolf-plugins`, exit 0 |
| The folder `/tmp/storify-cc-config` itself | created for this check | yes, deleted |
| Claude Code, the machine's own configuration | nothing by this item. The client's own start-of-session sync refreshed six account-synced plugins and one marketplace cache | nothing to remove |
| Claude desktop app (Cowork) | nothing by the builder | not exercised: the Claude desktop app on this Mac was hosting the build session, and the coordinator did not drive its settings to upload a plugin while the run depended on it; the zip is built and checked (sha256 1aac12984c63248e34704d5d62be0f5e163ea8398c29b98e3eaf66baeb1e5ecf) and was not uploaded |
| Codex | nothing | nothing to remove |
