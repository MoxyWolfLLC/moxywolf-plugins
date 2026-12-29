# Spec review: PLAN.md all

_2026-12-29T22:27:55+00:00 · claude-sonnet-5-5 with claude-fable-5-2 advisor (1 calls)_

I found one likely contradiction and four ambiguities. The advisor's reply was cut off after its second ambiguity. The rest of this list is my own check against the plan text.

**Contradiction**
- **C1: item 5, `docs/evidence/storify/acceptance-0.2.0.md` bullet vs the last bullet of item 5.** The summary may hold no organization's or product's name other than STORIFY and the client and model names. The last bullet makes the full record and both files under `docs/evidence/storify/` state that no 4D command ran. Stating that needs the product name "4D", and a plain reading of the summary rule bars it. The fix is to allow the "4D" name in that one statement, or to word the statement without a product name.

**Ambiguities**
- **A1: item 1, `test_contract.py` bullet vs the `plugin.json` and `GOVERNANCE.md` bullets.**
  - `test_contract.py` must keep the candidate's ten checks, changed only where a line requires it, and must exit 0.
  - The plan doesn't say what those ten checks assert.
  - `GOVERNANCE.md` is replaced, `plugin.json` is rewritten and the methodology file is dropped, so some of those checks may fail.
  - Whether the file passes can't be decided from the plan.
- **A2: item 2, color-token bullet.**
  - The page may declare only color tokens that exist in `dashboard.html`, and the tint and ink tokens for teal, blue, gold, sand and orange must come from there.
  - The plan doesn't say that the dashboard has all of those tokens.
  - It also doesn't say what to do if a needed token is missing, or if `--ink` is the only dark token.
- **A3: item 2, `call` input bullet.**
  - The `evidence` label on a beat is listed without "optional", yet only an unknown label is named as an error.
  - It can't be decided whether a beat with no `evidence` is valid.
  - If it is valid, the page's label for that beat isn't defined.
- **A4: item 5, `installed-clients-0.2.0.md` bullet.** The Mac's installed marketplace and plugins must be as they were before the item started. Only the Cowork upload is said to be removed again. Adding the marketplace and installing in Claude Code would change them. It isn't said whether that run is isolated or cleaned up.

```json
{"contradictions": [{"id": "C1", "requirements": ["Item 5, bullet on docs/evidence/storify/acceptance-0.2.0.md (summary holds no organization's or product's name other than STORIFY and the client and model names)", "Item 5, last bullet (the full record and both files under docs/evidence/storify/ each state that no 4D command ran)"], "scope": "item", "scenario": "The summary file must state that no 4D command ran. That needs the product name 4D, which the summary's name restriction bars. Nothing in the plan exempts it.", "smallest_change": "Add 4D to the permitted names for the no-4D statement in the summary, or word that statement so it names no product."}], "ambiguities": [{"id": "A1", "requirements": ["Item 1, test_contract.py bullet (the candidate's ten checks and no others, exits 0)", "Item 1, GOVERNANCE.md and plugin.json bullets (replaced file, rewritten manifest, methodology file not carried)"], "question": "Do the candidate's ten checks still pass once GOVERNANCE.md is replaced, plugin.json is rewritten and the methodology file is dropped? If any would fail, which ones may be changed?"}, {"id": "A2", "requirements": ["Item 2, color-token bullet (only tokens that exist in dashboard.html; tint and ink tokens for teal, blue, gold, sand and orange; --ink only for text; no background with RGB all below 64)"], "question": "Does dashboard.html declare a tint and ink token for every evidence label and status, DRAFT and HOLD included? What does the page do if one is missing?"}, {"id": "A3", "requirements": ["Item 2, call input bullet (each beat has an evidence label)", "Item 2, error bullet (only an unknown evidence label is an error)"], "question": "Is evidence required on each beat? If a beat has none, is the call valid, and what label does the page show?"}, {"id": "A4", "requirements": ["Item 5, installed-clients bullet (Claude Code marketplace added and plugin installed; Mac's installed marketplace and plugins unchanged afterwards)"], "question": "How is the Claude Code run isolated or cleaned up so the Mac's own installed marketplace and plugins are as they were before the item started?"}]}
```
