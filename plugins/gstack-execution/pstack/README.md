# pstack (vendored)

A pinned subset of Lauren Tan's pstack (MIT, `cursor/plugins/pstack` v0.15.51), taken from the
harness-neutral mirror `backnotprop/pstack` kept by Michael Ramos. `MANIFEST.json` names the
commit and the hash of every file; `LICENSE` is the upstream licence.

These skills are not registered as slash commands and are not meant to be called by hand. gstack
steps and hooks read them by path when they are needed. The trigger table lives in one place:
`skills/gstack-execution/SKILL.md`, section "pstack and grill".

Do not edit files here. `scripts/vendor_sync.py check` fails on a hand edit. To move the pin, set
`commit` in `MANIFEST.json`, check out that commit of the mirror, and run
`python3 scripts/vendor_sync.py sync pstack --from <checkout>`.

Not vendored: `poteto-mode` (its autonomy section conflicts with our reserved list), `setup-pstack`
(it writes a model file into the user's home folder), `correct` (gstack has its own, XE-051), and
the Cursor-only automations.
