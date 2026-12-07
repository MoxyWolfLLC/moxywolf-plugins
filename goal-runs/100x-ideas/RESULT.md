# Goal run: 100x-ideas

- Outcome: running
- Approved in PR #475 by review 6225325045 at b97f3fea9119, tree ca4f12c27a1c
- Goal tests drafted by gpt, read by gemini
- Builder: claude/sonnet-5-5
- Goal branch: goal/100x-ideas from 8ac4c8376570
- Spend: $0 across {}; 0 counted calls

## Items

1. Planted-bug check (new script `plugins/gstack-execution/scripts/mutate_check.py`, Python 3 standard library only) - merged
2. Stale proof in the check ledger (existing script `plugins/gstack-execution/scripts/check_ledger.py`) - merged
3. Screen-size check for QA (new script `plugins/gstack-execution/scripts/viewport_matrix.py`, Python 3 standard library only, and the file `plugins/gstack-execution/commands/gstack-qa.md`) - merged
4. Time budget with wrap-up for goal runs (new script `plugins/gstack-execution/scripts/goal_clock.py`, and `plugins/gstack-execution/scripts/goal_run.py`) - merged
5. Six properties in design items (new script `plugins/gstack-execution/scripts/property_check.py`, and the file `plugins/gstack-execution/skills/gstack-execution/references/design-doc-template.md`) - merged
6. Blind skill bakeoff (new script `plugins/gstack-execution/scripts/skill_bakeoff.py`, Python 3 standard library only; it calls no model itself) - merged
7. Wiring and credit - merged

## Goal tests at the last merged head

- `tests/test_100x_ideas.py::Ideas.test_surviving_edit_fails_the_check` (outcome): passed
- `tests/test_100x_ideas.py::Ideas.test_stale_status_after_covered_change` (outcome): passed
- `tests/test_100x_ideas.py::Ideas.test_viewport_defects_named` (outcome): passed
- `tests/test_100x_ideas.py::Ideas.test_no_new_item_after_wrap_up` (outcome): passed
- `tests/test_100x_ideas.py::Ideas.test_missing_property_named` (outcome): passed
- `tests/test_100x_ideas.py::Ideas.test_bakeoff_counts_only_agreeing_pairs` (outcome): passed
- `tests/test_100x_ideas.py::Ideas.test_mutation_never_touches_working_tree` (invariant): passed

## Brief checks

- item 1: 15 entries
  - B1 unknown_tool: “goal_run.py may/merged”: settled, Builder never calls goal_run.py; the coordinator runs may and merged. Removed from the tools list.
  - B2 unknown_tool: “python3 plugins/gstack-execution/scripts/check_ledger.py run --repo . -- <that command>”: settled, check_ledger.py run --repo . -- <cmd> records the run to the branch ledger and returns the wrapped command's exit code; run from the repo root.
  - B3 ambiguous: “(or the path form the file's header gives)”: settled, Test command: GOAL_CANDIDATE=$PWD python3 -m unittest discover -s goals/100x-ideas/tests -p test_100x_ideas.py (the given unittest path form cannot import a folder named 100x-ideas).
  - B4 ambiguous: “kebab/snake names as stated”: settled, Only the names this item states; snake_case for functions and variables.
  - B5 ambiguous: “`and` to `or` and `or` to `and` are both made, one edit per operator”: settled, One edit per textual and/or operator in a chain: 'a and b and c' gives two and-or edits, one per operator, each changing only that operator.
  - B6 ambiguous: “each operand of an `and`/`or` chain removed in turn, leaving the other operands”: settled, drop-operand: one edit per operand of each and/or chain, each removing exactly one operand and keeping the rest joined by the original operators; a nested chain is its own chain; a parenthesised chain keeps its parentheses.
  - B7 ambiguous: “each `raise` statement replaced by `return`”: settled, The whole raise statement (exception expression and any from clause included, bare raise too) is replaced by a bare return, keeping indentation.
  - B8 ambiguous: “each integer literal in code (not in strings or comments) changed to the value plus one and to the value minus one”: settled, Integer literals found by the ast (not bool, not inside f-string expressions), written back as decimal value+1 and value-1; hex, octal, binary and underscore forms become the decimal result; 0 minus one is -1.
  - B9 ambiguous: “edits are listed in file order, then in the order the kinds are named above”: settled, Edits sort by (line, column, kind order int the plan), line and column being where the edit starts.
  - B10 ambiguous: “`SURVIVED <file>:<line> <kind> <original text> -> <new text>`”: settled, <line> is the line where the edited token starts (for raise, the statement's first line); original and new text are the full stripped source line of that line before and after; <file> is the path as given in --file.
  - B11 ambiguous: “the time limit is that time times three plus five, applied to every run”: settled, The baseline run has no limit unless --timeout is given, in which case it applies to it as well; a baseline that times out counts as baseline failed (exit 2). --timeout replaces the three-times-plus-five formula for every run.
  - B12 ambiguous: “an edit counts only when it lies wholly inside the range”: settled, Range test uses the span of the replaced source text: the operator token for compare/and-or/or-and, the literal for int edits, the whole chain for drop-operand, the whole statement for raise-return; first and last line must lie in the range.
  - B13 ambiguous: “it copies the files git lists (tracked, and untracked but not ignored)”: settled, Copy the files git lists that exist in the working tree, with their working-tree contents and modes (shutil.copy2); skip deleted ones, submodules and .git; symlinks are recreated as symlinks.
  - B14 ambiguous: “even when the run is interrupted”: settled, SIGINT and SIGTERM both handled: kill the check's process group, remove the temporary folders, exit 2 with 'interrupted' on stderr.
  - B15 ambiguous: “an edit that leaves a file Python cannot compile is `invalid`”: settled, Each edited file is compiled with compile() before the check runs; a SyntaxError (a return outside a function included) makes the edit invalid and the check is not run for it.
- item 2: 12 entries
  - B1 unknown_tool: “goal_run.py may/merged”: settled, The coordinator runs goal_run.py may and merged; the builder never does. Removed from the builder's tools.
  - B2 ambiguous: “python3 -m unittest goals/100x-ideas/tests/test_100x_ideas.py (or the path form the file's header gives)”: settled, Test command for this item: GOAL_CANDIDATE=$PWD python3 -m unittest goals/100x-ideas/tests/test_100x_ideas.py -k stale_status, run through check_ledger.py run --repo . -- env GOAL_CANDIDATE=$PWD <that command>; no --covers is needed for that run.
  - B3 ambiguous: “Do not touch goals/100x-ideas/, .github/, CODEOWNERS or the holdout.”: settled, The holdout is goals/100x-ideas/holdout.sha256 and the file ~/.goal-holdouts/100x-ideas.py; neither is touched. Also untouched: goals/100x-ideas/tests, .github, CODEOWNERS.
  - B4 ambiguous: “Python 3 standard library only, kebab/snake names as stated”: settled, Only plugins/gstack-execution/scripts/check_ledger.py changes (run gains --covers, a new status subcommand); no new files or modules.
  - B5 ambiguous: “`<state>  <cwd>: <argv>  (run <id>)`”: settled, argv is rendered shell-quoted with shlex.join; the state is followed by exactly two spaces, then <cwd>: <argv>, then two spaces and (run <id>).
  - B6 ambiguous: “paths are normalized for the hashed line (a leading `./` and a trailing `/` removed, `..` refused with exit 2) while `covers` keeps them as typed”: settled, A covered path is normalized by removing any leading ./ and trailing /; an absolute path or any .. component exits 2 before the run; . or an empty result means the whole repo as a folder.
  - B7 ambiguous: “`covers` (the sorted list of the paths as given)”: settled, Paths that normalize to the same path count once in the hash; a file listed both on its own and inside a given folder is hashed once; covers keeps every spelling as typed, sorted byte-wise.
  - B8 ambiguous: “a path that does not exist makes the command exit 2 before it runs the check”: settled, Exist means present on disk (os.path.lexists) at run time; a tracked file already deleted counts as missing and exits 2; a folder with no listed files hashes as the empty text.
  - B9 ambiguous: “a folder means the files `git ls-files --cached --others --exclude-standard` lists under it”: settled, A listed file missing from disk (tracked but deleted) hashes as empty bytes; a symlink is read through to its target (a dangling one is empty); a submodule or any other non-file is empty bytes.
  - B10 ambiguous: “reads the current branch's ledger”: settled, The ledger is the one check_ledger.py already writes: ledger_path(repo, branch, review_root()), the branch coming from the repo's checked-out branch; on a detached head status exits 2 with a message.
  - B11 ambiguous: “the fields this item reads are the ones that script already writes for the working directory, the argv, the run id, the head commit and the exit status”: settled, Passing means exit_code == 0 in the existing line fields (identity.cwd, identity.argv, id, head, exit_code); lines with kind retire are skipped; a non-retire line missing one of those fields is unreadable and exits 2.
  - B12 ambiguous: “a check whose latest passing run has no `covers_sha256` is `current` only when that run's head equals the repository's HEAD”: settled, Uncommitted changes outside the covered paths are ignored; for a run without covers_sha256, current needs the run's head to equal the repo's HEAD, as the item says.
- item 3: 16 entries
  - B1 unknown_tool: “goal_run.py may/merged”: settled, The coordinator runs goal_run.py may and merged; the builder never does.
  - B2 ambiguous: “(or the path form the file's header gives)”: settled, Test command: GOAL_CANDIDATE=$PWD python3 -m unittest goals/100x-ideas/tests/test_100x_ideas.py -k viewport (the path form imports fine).
  - B3 ambiguous: “Do not touch goals/100x-ideas/, .github/, CODEOWNERS or the holdout.”: settled, The holdout is goals/100x-ideas/holdout.sha256 and ~/.goal-holdouts/100x-ideas.py; neither is touched, nor goals/100x-ideas/tests, .github or CODEOWNERS.
  - B4 unknown_tool: “with the browser's javascript tool running a script in the page”: settled, Claude in Chrome javascript tool is mcp__claude-in-chrome__javascript_tool with action 'javascript_exec', text (the script) and tabId; the value of the last expression comes back, so end the script with JSON.stringify(counts).
  - B5 unknown_tool: “and with its console-messages tool”: settled, mcp__claude-in-chrome__read_console_messages takes tabId, onlyErrors, pattern, clear and limit; the console is not reset by a resize, so Phase 3b calls it with onlyErrors true, a pattern of '.' and clear true right after each resize to start the viewport's count at zero.
  - B6 unknown_tool: “`resize_window` takes `width` and `height` in CSS pixels and the tab id of the page under test”: settled, The parameter is tabId; Phase 3b uses the tab id Phase 1 of gstack-qa.md already obtained from tabs_context_mcp.
  - B7 ambiguous: “overflow is the count of elements whose right edge is past the viewport width”: settled, Viewport width is window.innerWidth; overflow counts rendered elements whose getBoundingClientRect().right is strictly greater than it.
  - B8 ambiguous: “and `elements` is how many elements were examined in that viewport and state”: settled, The examined set is every rendered element under document.body (width and height above 0, display not none, visibility not hidden); elements is its size and all four counts use the same set.
  - B9 ambiguous: “small text is text rendered below 12 CSS pixels”: settled, Small text counts elements of that set that have a direct non-empty text node child and a computed font-size below 12px.
  - B10 ambiguous: “or an element with a click handler”: settled, Clickable means a, button, select, textarea, input not of type hidden, [role=button], [onclick] or computed cursor pointer; disabled elements are left out; listeners added by addEventListener cannot be seen from the page and are not counted.
  - B11 ambiguous: “the console count is since the browser was last resized, so one count is kept for the viewport and a later state includes the earlier states' errors”: settled, console_errors is cumulative per viewport since the last resize; check reads the numbers as they are, so a later state of that viewport can report the same errors again.
  - B12 ambiguous: “it reuses those states and adds none”: settled, Viewport-major: set a viewport and clear the console, then for each state Phase 3 tested, in that order, load the page again and replay that state's steps before counting.
  - B13 ambiguous: “or a count is not a non-negative whole number”: settled, Counts (elements included) must be JSON integers of 0 or more; booleans, floats and strings are bad shape; state must be a text; viewport and state keys must be present.
  - B14 ambiguous: “a text of two whole numbers above 0”: settled, Viewport must match ^[0-9]+x[0-9]+$ with ASCII digits and both numbers above 0 (leading zeros allowed); it is printed exactly as written in the file.
  - B15 ambiguous: “it prints one line per defect to stdout”: settled, The whole file is validated before any line is printed; within a state the order is elements 0, then overflow, console_errors, small_targets, small_text.
  - B16 ambiguous: “with no subcommand, an unknown subcommand or a missing argument it prints a usage line to stderr and exits 2”: settled, Usage line: usage: viewport_matrix.py matrix <name> | check <results.json>, printed to stderr with exit 2 for no subcommand, an unknown subcommand, a missing or extra argument; an unknown matrix name prints unknown matrix <name> instead.
- item 4: 10 entries
  - B1 unknown_tool: “goal_run.py may/merged”: settled, The coordinator runs goal_run.py may and merged; the builder never does.
  - B2 unknown_tool: “python3 plugins/gstack-execution/scripts/check_ledger.py run --repo . -- <that command>”: settled, The ledger records the wrapped command's exit code; the goal test is run through check_ledger.py run.
  - B3 ambiguous: “run it with: python3 -m unittest goals/100x-ideas/tests/test_100x_ideas.py (or the path form the file's header gives)”: settled, Test command: GOAL_CANDIDATE=$PWD python3 -m unittest goals/100x-ideas/tests/test_100x_ideas.py -k no_new_item (the path form imports fine).
  - B4 ambiguous: “`<m>` is every item in the goal's PLAN.md and `<n>` is the items whose status is done”: settled, m is len(state['items']) in the run folder's state.json, which equals the PLAN.md items; the run-folder state is the source of truth.
  - B5 ambiguous: “`n` and `m` are counted from the status the plan items already carry in the run folder's state that `goal_run.py` keeps”: settled, n is the count of state['done'] numbers; the wrap_up text is 'wrap-up: <n> of <m> items done, <m-n> left'.
  - B6 ambiguous: “`goal_clock.py set <goal-id> --until <ISO 8601 time>`”: settled, goal_clock.py set accepts YYYY-MM-DDTHH:MM:SS with an optional Z or numeric offset; a time with no zone is read as UTC; anything else exits 2. It is stored as %Y-%m-%dT%H:%M:%SZ.
  - B7 ambiguous: “a `clock.json` that exists and cannot be parsed or lacks `started` or `until` is treated as absent”: settled, A clock.json that is unreadable, lacks started or until, holds a bad time, or has until at or before started is treated as absent (running); set refuses a past --until with exit 2.
  - B8 ambiguous: “`running` below 80 percent of the span from `started` to `until`”: settled, The real clock (datetime.now(timezone.utc)) is used; the tests write started and until into clock.json to place the run in running, wrap-up or over.
  - B9 ambiguous: “returns the existing finish decision with no item to start, adds the key `wrap_up`”: settled, next returns a fresh dict in wrap-up or over: the existing finish decision plus wrap_up, with no item or items key; state.json is not written.
  - B10 ambiguous: “kebab/snake names as stated”: settled, Only plugins/gstack-execution/scripts/goal_clock.py (new) and goal_run.py (next_step) change; wrap-up starts at 80% of the span from started to until.
- item 5: 12 entries
  - B1 unknown_tool: “goal_run.py may/merged”: settled, The coordinator runs goal_run.py may and merged; the builder never does.
  - B2 unknown_tool: “python3 plugins/gstack-execution/scripts/check_ledger.py run --repo . -- <that command>”: settled, The ledger records the wrapped command's exit code; the goal test is run through check_ledger.py run.
  - B3 ambiguous: “(or the path form the file's header gives)”: settled, Test command: GOAL_CANDIDATE=$PWD python3 -m unittest goals/100x-ideas/tests/test_100x_ideas.py -k missing_property (the path form imports fine).
  - B4 ambiguous: “a property line that is not in its place in that order is reported as MISSING, and the other lines are still judged”: settled, Placement is by position: the Nth line directly after the Properties: line must start with the Nth label (State:, Transitions:, Preconditions:, Postconditions:, Invariants:, Liveness:); a line that doesn't is MISSING for that label, and each line that is in its place is still judged.
  - B5 ambiguous: “a value is the rest of the line”: settled, A value is the rest of the line after the label's colon with leading and trailing whitespace stripped; no space is needed after the colon; an all-space value is empty; the label must be followed directly by the colon, so StateX: is not State:.
  - B6 ambiguous: “`Properties: not applicable, <non-empty reason of at least 3 words>`”: settled, not applicable is matched case-sensitively on the text after Properties: (stripped); Properties: followed by anything else is the six-line form and is judged as such; not applicable with six lines after it is the not-applicable form and those lines are ignored.
  - B7 ambiguous: “prints `MISSING <id> <Property>` for each of the six that is absent and `VAGUE <id> <Property>` for each refused value, to stdout, in the order State, Transitions, Preconditions, Postconditions, Invariants, Liveness”: settled, All MISSING lines for an item are printed first, in property order, then its VAGUE lines in property order; items in the order named. This is the rule that wins.
  - B8 ambiguous: “an id is any run of characters other than spaces; the heading separator is an en dash with one space each side, or a hyphen with one space each side”: settled, An item's id is the first run of non-space characters after ### and one space; the title after the separator may be empty; the separator ( – or - with a space each side) must follow the id, and a heading with no separator is not an item heading.
  - B9 ambiguous: “`property_check.py check <DESIGN.md> --items <id>[,<id>...]` takes one or more ids”: settled, An id named twice is checked and printed twice; with two headings of one id the first heading wins.
  - B10 ambiguous: “the file `plugins/gstack-execution/skills/gstack-execution/references/design-doc-template.md`”: settled, design-doc-template.md exists: add a short paragraph and the two Properties: forms to its item layout section, telling the author to add the line for a workflow, a permission rule, a state machine or a parser; no other wording is required.
  - B11 ambiguous: “Python 3 standard library only, kebab/snake names as stated”: settled, Only property_check.py is new; snake_case file names as stated; no other naming requirement.
  - B12 ambiguous: “or a missing file”: settled, A missing, unreadable or undecodable file prints a one-line message on stderr naming the path and exits 2; only the exit code is tested, the text is free.
- item 6: 11 entries
  - B1 unknown_tool: “goal_run.py may/merged”: settled, The coordinator runs goal_run.py may and merged; the builder never does.
  - B2 unknown_tool: “python3 plugins/gstack-execution/scripts/check_ledger.py run --repo . -- <that command>”: settled, The ledger records the wrapped command's exit code; the goal test is run through check_ledger.py run.
  - B3 ambiguous: “(or the path form the file's header gives)”: settled, Test command: GOAL_CANDIDATE=$PWD python3 -m unittest goals/100x-ideas/tests/test_100x_ideas.py -k bakeoff (the path form imports fine); the path form wins over the header.
  - B4 ambiguous: “Do not touch goals/100x-ideas/, .github/, CODEOWNERS or the holdout.”: settled, The holdout is goals/100x-ideas/holdout.sha256 and ~/.goal-holdouts/100x-ideas.py; neither is touched, nor goals/100x-ideas/tests, .github or CODEOWNERS.
  - B5 ambiguous: “then, once `runs/` holds both files for a brief, a `judge/<id>-1/` and a `judge/<id>-2/` folder”: settled, In score, a brief with neither judge folder is skipped: not counted, not a tie, nothing printed. A brief with folders but a missing or malformed verdict in either order is a tie and prints incomplete <id> once.
  - B6 ambiguous: “when `key.json` exists it is kept unchanged and `key.sha256` is left as it is”: settled, init with key.json missing makes a new key and writes both files (any old key.sha256 is overwritten); a re-run with key.json present keeps it whatever --seed says; a brief id absent from the existing key exits 2.
  - B7 ambiguous: “a pair with only one order judged, counts as a tie for that pair and prints `incomplete <id>` to stderr”: settled, incomplete <id> uses the brief id, once per pair, only on a scoring run that completes; a refused run prints nothing to stdout. A valid tie in one order and an arm in the other is a tie and not incomplete.
  - B8 ambiguous: “it refuses with exit 2 when the hash of `key.json` differs from `key.sha256`”: settled, A hash mismatch prints 'key.json does not match key.sha256' to stderr, exit 2, nothing to stdout.
  - B9 ambiguous: “the folder names and file text never contain `on`, `off`, `arm` or `skill` as a word”: settled, init refuses with exit 2 a brief id that doesn't match ^[A-Za-z0-9][A-Za-z0-9_-]*$, is duplicated, or whose folder name <id>-1 contains on, off, arm or skill as a whole word; the message names the id.
  - B10 ambiguous: “`key.json` is a JSON object with the keys `seed` and `first`”: settled, The serialisation is free: json.dumps(key, indent=2) plus a newline, keys seed then first; the seal is over those exact bytes.
  - B11 ambiguous: “brief ids not in the existing key are refused with exit 2”: settled, Briefs are validated before any file or folder is made: a missing or unreadable file, invalid JSON, or anything other than a list of objects with text id and task prints a one-line message on stderr and exits 2.
- item 7: 6 entries
  - B1 unknown_tool: “goal_run.py may/merged”: settled, The coordinator runs goal_run.py may and merged; they are two subcommands and the builder never runs either.
  - B2 ambiguous: “`property_check.py check` and `skill_bakeoff.py init/score`”: settled, One row each: command cells are `mutate_check.py run`, `check_ledger.py status`, `viewport_matrix.py`, `goal_clock.py`, `property_check.py check` and `skill_bakeoff.py init/score`; init/score is one row.
  - B3 ambiguous: “python3 -m unittest goals/100x-ideas/tests/test_100x_ideas.py (or the path form the file's header gives)”: settled, Test command: GOAL_CANDIDATE=$PWD python3 -m unittest goals/100x-ideas/tests/test_100x_ideas.py (the path form imports fine); the path form wins over the header.
  - B4 ambiguous: “Do not touch goals/100x-ideas/, .github/, CODEOWNERS or the holdout.”: settled, The holdout is goals/100x-ideas/holdout.sha256 and ~/.goal-holdouts/100x-ideas.py; neither is touched, nor goals/100x-ideas/tests, .github or CODEOWNERS.
  - B5 ambiguous: “added at the end of the file”: settled, NOTICE ends with a newline already; the new line goes directly after the last text line, no blank line, and the file ends with a newline.
  - B6 ambiguous: “each row follows the columns of the existing rows”: settled, The table in SKILL.md section 'pstack and grill' has columns Skill, What fires it, What it does there; the third cell is a short plain description of what the script does. The README gets a new newest entry at the top of its Version history, since its prose line deliberately holds no version.

## Digests and escalations

1. 2026-12-07T17:50:56+00:00 digest
   Item 1 merged
   Close calls: none
   Least sure of: interrupt handling: SIGTERM kills the check's process group; tested with the goal test only; f-string edits are skipped whole
   Against the brief: 1 of 7 items merged; 2 of 7 goal tests passing (tests/test_100x_ideas.py::Ideas.test_bakeoff_counts_only_agreeing_pairs, tests/test_100x_ideas.py::Ideas.test_missing_property_named, tests/test_100x_ideas.py::Ideas.test_no_new_item_after_wrap_up, tests/test_100x_ideas.py::Ideas.test_stale_status_after_covered_change, tests/test_100x_ideas.py::Ideas.test_viewport_defects_named still failing); spend $0, 0 counted calls
2. 2026-12-07T17:57:30+00:00 digest
   Item 2 merged
   Close calls: none
   Least sure of: paths that normalize to the repo root (--covers .) hash every listed file; symlink and submodule handling is my own reading
   Against the brief: 2 of 7 items merged; 3 of 7 goal tests passing (tests/test_100x_ideas.py::Ideas.test_bakeoff_counts_only_agreeing_pairs, tests/test_100x_ideas.py::Ideas.test_missing_property_named, tests/test_100x_ideas.py::Ideas.test_no_new_item_after_wrap_up, tests/test_100x_ideas.py::Ideas.test_viewport_defects_named still failing); spend $0, 0 counted calls
3. 2026-12-07T17:59:55+00:00 digest
   Item 3 merged
   Close calls: none
   Least sure of: Phase 3b's page script was written but not run in a real browser; the clickable test misses listeners added in code
   Against the brief: 3 of 7 items merged; 4 of 7 goal tests passing (tests/test_100x_ideas.py::Ideas.test_bakeoff_counts_only_agreeing_pairs, tests/test_100x_ideas.py::Ideas.test_missing_property_named, tests/test_100x_ideas.py::Ideas.test_no_new_item_after_wrap_up still failing); spend $0, 0 counted calls
4. 2026-12-07T18:05:58+00:00 digest
   Item 4 merged
   Close calls: none
   Least sure of: goal_clock imports goal_run lazily to avoid a cycle; the wrap-up finish also fires when tests are not yet all passing, which the item text asks for but I did not exercise end to end.
   Against the brief: 4 of 7 items merged; 5 of 7 goal tests passing (tests/test_100x_ideas.py::Ideas.test_bakeoff_counts_only_agreeing_pairs, tests/test_100x_ideas.py::Ideas.test_missing_property_named still failing); spend $0, 0 counted calls
5. 2026-12-07T18:07:43+00:00 digest
   Item 5 merged
   Close calls: none
   Least sure of: Placement rule is positional: the six lines must be the next six lines after Properties:, so a missing early line marks later ones MISSING too; the spec's wording allowed a looser reading.
   Against the brief: 5 of 7 items merged; 6 of 7 goal tests passing (tests/test_100x_ideas.py::Ideas.test_bakeoff_counts_only_agreeing_pairs still failing); spend $0, 0 counted calls
6. 2026-12-07T18:09:32+00:00 digest
   Item 6 merged
   Close calls: none
   Least sure of: Brief ids are validated strictly (ASCII id, no banned word in the folder name), which the spec didn't spell out; only the goal test exercised score and init.
   Against the brief: 6 of 7 items merged; 7 of 7 goal tests passing; spend $0, 0 counted calls
7. 2026-12-07T18:22:12+00:00 digest
   Item 7 merged
   Close calls: none
   Least sure of: The README has no version line in prose, so I added a new top entry to its Version history; the spec's 'version line' could mean something else. Full plugin suite: one failure in test_openrouter_transport, which also fails without my changes.
   Against the brief: 7 of 7 items merged; 7 of 7 goal tests passing; spend $0, 0 counted calls

## Delivery

- final (PR #None into main)
  - merge: not merged
  - release record: not recorded
