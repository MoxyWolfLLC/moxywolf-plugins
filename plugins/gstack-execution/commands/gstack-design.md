---
description: Design an interface from a contract, one component kit and screenshots
allowed-tools: Read, Grep, Glob, Bash, Edit, Write, Agent, Skill
argument-hint: [design-brief-or-screen-name]
---

Design an interface people can tell apart from a template (XE-081). The command writes down what the product already decides, sets a direction, builds from one component kit, and proves the result with screenshots. It never grades its own work.

Read the gstack-execution skill for context.

## The Brief

$ARGUMENTS

If no arguments provided, ask the user what they need: a new screen, a redesign of an existing one, or an audit.

## Phase 1: Contract

Before anything is generated, fill these eight areas from the product's code. Look the facts up; don't ask for them. Beside each fact, name the file it came from.

1. **Source authority.** Where the tokens live, and which wins when a design file and the code disagree. The exact component, file, route and viewport the brief touches.
2. **Visual tokens.** Color, spacing, radius, type, shadow and motion tokens, by their names in the code (Tailwind theme or CSS variables). Values used in the code that no token covers.
3. **Component contracts.** The components the product already has, with their props, variants and sizes. What must be reused before anything new is made.
4. **Complete states.** The states each screen in the brief has. Look for at least default, loading, empty, error and disabled; a screen has only the ones its code shows (what it fetches, lists, submits and disables), and default is always one of them. For a screen that doesn't exist yet, the states are the ones the brief or the build item's criteria call for.
5. **Responsive behavior.** What the layout does at narrow and wide widths: wrapping, truncation, overflow and touch targets.
6. **Accessibility.** Keyboard order, visible focus, labels, roles, error association, announcements, contrast.
7. **Identity.** Three visual rules that make this product recognizable, such as a type pairing, a way of using its accent color, or a shape language.
8. **Acceptance evidence.** The screens and states Phase 4 will capture.

An area the code doesn't answer is written `missing`. Phase 2 settles it. Print the contract before going on:

```
DESIGN CONTRACT
═══════════════
Source authority:    {fact} ({file})
Visual tokens:       {fact} ({file}) | missing
Component contracts: …
Complete states:     {screen}: default, loading, empty, error
Responsive behavior: …
Accessibility:       …
Identity:            1. … 2. … 3. …
Acceptance evidence: {screens × states × 390 and 1440}
```

## Phase 2: Direction

**Load the design skills.** With the Skill tool, load `saas-frontend-designer:design-taste` first, then `saas-frontend-designer:frontend-design` and `saas-frontend-designer:baseline-ui`, and follow them for direction, structure and polish. When one isn't installed, write `design skills: not loaded (<names>)` in the report and go on with the contract and the house rules.

**House rules.** They govern what this command builds or changes and how a `missing` area is settled. They don't rewrite tokens a product already has: where a product's own tokens go against them, the product's tokens stand and the report says so.

- No black or near-black background blocks or bands. Use light brand tints in their place.
- Motion names the properties it animates (never `transition: all`), takes its duration and easing from shared tokens, and has a `prefers-reduced-motion` guard.

**Settle what is `missing`.** Settle each `missing` area from the loaded skills and the house rules, and write the decision and what it rests on into the report. When neither answers it, the area stays `missing`, the report names it as open, and the styles Phase 3 writes itself use only values the product already has; a kit's components keep their own.

**Name the kit.** Read `${CLAUDE_PLUGIN_ROOT}/skills/gstack-execution/references/ui-kits.md`. A kit is one component library, with the chart library that file pairs it with. shadcn/ui and a product's own components are its base, not a kit.

- Every kit the product's code already imports stays, whatever its stack and whether or not the file lists it. List them and introduce no other.
- Otherwise the first rule that holds decides, each on its whole condition:
  1. No Tailwind in the repository: affectUI.
  2. The product is on shadcn: beUI, with EvilCharts for charts.
  3. The screens don't exist yet, the repository has Tailwind, and their main content is agent activity (runs, tool calls, approvals): BoardUI.
  4. Anything else: no kit. Write `Kit: none` and build from the base.
- A kit or accent this command would introduce, whose license line in the file doesn't say MIT with a date, is not introduced. For a kit, skip that rule and test each later rule on its own condition, down to `Kit: none`. Say why in the report.
- A kit this command introduces contributes only its free, MIT-licensed items. More components of a kit the product already imports may come from that kit's free tier. An item from a paid tier is never added: name it in the report as a spend decision, which goes where DC-004 sends it.
- Apart from the kit, a screen takes at most one accent from libraries.dev or Bencho.

Write one `Kit: <name>, because <fact with its file>` line for each kit.

## Phase 3: Build

Add the kit components the brief needs to the product's repository with the kit's install command from the reference file, and build the screens.

1. Reuse what Phase 1 found before making anything new.
2. Use the product's tokens. No value that a token covers is typed by hand.
3. Build every state Phase 1 found for each screen.
4. A kit's components keep their own styling. The house rules decide which of their variants and backgrounds to use.
5. Keep the three identity rules visible on every screen.

Commit the work before Phase 4.

## Phase 4: Evidence

Screenshots, not a score. For each screen the brief changes, capture one screenshot at 390 pixels wide and one at 1440 for every state Phase 1 found for it. Capture through `/gstack-browse`, or through the repository's own Playwright suite when it has one.

Write the screenshots and a manifest to `docs/evidence/design/<name>/` in the product's repository. `<name>` is the build item's id, or a short name for the brief when this command runs on its own. The manifest is `README.md`:

```
# Design evidence: <name>

Captured at commit <sha>, <date>.

| Screen | State | 390 | 1440 |
|---|---|---|---|
| <screen> | default | <file>.png | <file>.png |
| <screen> | error | not captured: <reason> | not captured: <reason> |
```

A state that couldn't be reached is listed `not captured: <reason>`; it is never left out. End the report with the contract, the settled decisions, the `Kit:` lines and the manifest's path. Print no numeric rating of the design.
