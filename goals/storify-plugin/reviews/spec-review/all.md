# Spec review: PLAN.md all

_2026-12-29T23:08:49+00:00 · claude-sonnet-5-5 with claude-fable-5-2 advisor (1 calls)_

The advisor's reply was cut off at its token limit, so I only saw that it also found no contradictions. It kept my A1 and A2 before the cut. I couldn't see its view on A3 and A4, so I kept those on my own reading. I found no contradictions and four ambiguities.

- **A1:** item 5 (the command's `--mode quick|workshop|audit` argument) and item 1 (statements (a) to (g), the smallest-edit rule on the carried `commands/storify.md`). Item 1 never says the command accepts `--mode`, but item 5 picks every mode with it.
- **A2:** item 2 (invalid-call bullet: "the beats from `S` to `FY`", "a beat with no `text`", "a missing or unknown evidence label"). The check order inside one beat isn't given. The dotted path for a missing `text` isn't listed either.
- **A3:** item 2 (page-state bullet: "else audit when `mode` is `audit`; else hold when `status` is `hold`") and item 2 (call arguments: optional `status` and `hold_reason`). An audit call with `status: hold` is valid, but the page shows only the audit state, so the hold is hidden.
- **A4:** item 3 (`apps.mjs` exports `apps` and `loadApps()`) and item 3 (duplicate tool name or resource URI makes `loadApps()` throw). The plan doesn't say whether `loadApps()` reads the exported `apps` array when it is called. Without that, a test can't make a duplicate in-process.

```json
{"contradictions": [],
 "ambiguities": [
  {"id": "A1", "requirements": ["5. The acceptance records (command's --mode quick|workshop|audit argument)", "1. The plugin folder (statements (a) to (g) of SKILL.md and commands/storify.md)"], "question": "Must commands/storify.md define and accept a `--mode quick|workshop|audit` argument? Item 5 chooses every mode with it, but item 1 doesn't list it among the seven statements. Item 1 also limits edits to the carried command file to what a line requires."},
  {"id": "A2", "requirements": ["2. The story canvas module and page (invalid-call bullet: order of checks, beat with no text, missing or unknown evidence label)"], "question": "Within one beat, is `text` checked before `evidence` or the reverse? When both are missing, which dotted path is named (`beats.S.text` or `beats.S.evidence`)? What path is named for a beat with no `text`, which the plan doesn't list?"},
  {"id": "A3", "requirements": ["2. The story canvas module and page (page-state bullet: audit before hold)", "2. The story canvas module and page (call arguments: optional status and hold_reason)"], "question": "An audit-mode call may carry `status: hold` and a `hold_reason`, and the validator accepts it. The page shows only the audit state in that case. Must the hold and its reason still be visible, or must the call be rejected?"},
  {"id": "A4", "requirements": ["3. The host (apps.mjs exports apps and loadApps())", "3. The host (duplicate tool name or resource URI makes loadApps() throw)"], "question": "Does loadApps() read the exported `apps` array at call time, so a test can add a duplicate entry? Or is the list fixed inside the module, which would leave the duplicate-throw line untestable in-process?"}
 ]}
```
