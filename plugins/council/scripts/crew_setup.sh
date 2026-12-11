#!/usr/bin/env bash
# DC-007: install what a CAO crew needs on this Mac. Idempotent: a second run changes nothing.
# macOS only; writes nothing inside a repository (CAO keeps its state under ~/.aws/cli-agent-orchestrator).
set -euo pipefail

if [ "$(uname -s)" != "Darwin" ]; then
  echo "crew_setup.sh: crews run on a Mac only (DC-007); this shell is $(uname -s)" >&2
  exit 2
fi

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
CREW="$HERE/../crew"
WANT="$(tr -d '[:space:]' < "$CREW/CAO_VERSION")"
export PATH="/opt/homebrew/bin:/usr/local/bin:$HOME/.local/bin:$PATH"

if ! command -v tmux >/dev/null; then
  command -v brew >/dev/null || { echo "crew_setup.sh: tmux is missing and Homebrew isn't installed" >&2; exit 1; }
  brew install tmux
fi

have="$(cao --version 2>/dev/null | awk '{print $NF}' || true)"
if [ "$have" != "$WANT" ]; then
  command -v uv >/dev/null || { echo "crew_setup.sh: uv is missing (https://docs.astral.sh/uv/)" >&2; exit 1; }
  uv tool install --force "cli-agent-orchestrator==$WANT"
fi

for p in mw-supervisor mw-developer; do
  dest="$HOME/.aws/cli-agent-orchestrator/agent-store/$p.md"
  if [ -f "$dest" ] && cmp -s "$CREW/$p.md" "$dest"; then continue; fi
  cao install "$CREW/$p.md" --provider claude_code >/dev/null
done
echo "crew ready: tmux $(tmux -V | awk '{print $2}'), CAO $WANT, profiles mw-supervisor and mw-developer"
