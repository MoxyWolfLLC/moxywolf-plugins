# grill (vendored)

Matt Pocock's `grilling` skill (MIT, `mattpocock/skills`, `skills/productivity/grilling`).
`MANIFEST.json` names the commit and the hash of every file; `LICENSE` is the upstream licence.

It is not registered as a slash command. `/gstack-build` Step 2 and `/gstack-goal-new` read it by
path when a design item or goal brief has open decisions. When and when not is in
`skills/gstack-execution/SKILL.md`, section "pstack and grill".

Do not edit files here. `scripts/vendor_sync.py check` fails on a hand edit; move the pin with
`python3 scripts/vendor_sync.py sync grill --from <checkout>`.
