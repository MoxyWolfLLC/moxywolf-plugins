---
description: Design system consultation and UI generation
allowed-tools: Read, Grep, Glob, Bash, Edit, Write, Agent, AskUserQuestion
argument-hint: [design-brief-or-component-name]
---

Design system consultation: audit existing design, generate components, establish visual consistency. Adapted from gstack's `/design-consultation` methodology.

Read the gstack-execution skill for context.

## The Brief

$ARGUMENTS

If no arguments provided, ask the user what they need: new design system, component design, UI audit, or design iteration. Then run the grill below on the answer.

## Grill first (XE-057)

Before Phase 1, one look-up pass over the brief: find the facts yourself (the codebase, the tokens, the component library), then see whether a decision is still open. When the brief is a new design system, a component design or a design iteration and one is, read `${CLAUDE_PLUGIN_ROOT}/grill/skills/grilling/SKILL.md` and run its rounds over the brief: the decisions as a tree, each round asking the whole frontier of questions whose prerequisites are settled, each numbered with a recommended answer. Facts are looked up, never asked.

Each question goes through the ask gate as `/gstack-build` Step 2 sends it: reserved under DC-004 (`plugins/council/scripts/ask_gate.py`, the one list) goes to Dorian with AskUserQuestion; anything else goes to the decider council as caller `design_clarify` (`decider_council.py ask --caller design_clarify`, Jev's answer until `gate --caller design_clarify` passes, the majority after). A tie or an unavailable council goes to Dorian with the votes. Inside an approved goal, a reserved question is the lead's call under DC-004.10.

Write the settled answers as a `Settled decisions` block at the top of the design report, one line per answer. Phases 1 to 4 build on it. No new file, no glossary, no `CONTEXT.md`. A brief that is only a UI audit, or has no open decision once the facts are found, skips the rounds: write the block as one line, `none, grill skipped: <reason>`, and say so. A brief that mixes an audit with a design iteration is grilled when the iteration leaves a decision open.

## Phase 1: Design Audit

If an existing codebase is mounted:
1. Detect UI framework (React, Vue, Svelte, vanilla HTML/CSS)
2. Detect CSS approach (Tailwind, CSS modules, styled-components, vanilla CSS)
3. Scan for existing design tokens (colors, spacing, typography)
4. Identify component library in use (shadcn/ui, MUI, Chakra, custom)
5. Map current visual patterns: how many different font sizes, color values, spacing values are in use?

Report the design state:
```
DESIGN AUDIT
════════════
Framework: {React + Next.js}
Styling: {Tailwind CSS}
Component lib: {shadcn/ui}
Design tokens: {found | missing | partial}

Consistency issues:
- {N} unique font sizes (recommend {M})
- {N} unique colors (recommend {M})
- {N} unique spacing values (recommend {M})
```

## Phase 2: Design System Definition

Based on the audit (or from scratch if no codebase):

1. **Color tokens** — primary, secondary, accent, semantic (success, warning, error, info), neutrals (background, surface, text levels)
2. **Typography scale** — font families, size scale (xs through 4xl), weight scale, line heights
3. **Spacing scale** — base unit, scale multipliers (4px base recommended)
4. **Border radius** — small, medium, large, full
5. **Shadow scale** — subtle, medium, elevated
6. **Breakpoints** — mobile-first responsive breakpoints

Output as Tailwind config extension or CSS custom properties, depending on the stack.

## Phase 3: Component Generation

For requested components:
1. Build with the design system tokens (no magic numbers)
2. Include all states (default, hover, focus, active, disabled, loading, error)
3. Responsive by default (mobile → tablet → desktop)
4. Accessible (proper ARIA labels, keyboard navigation, focus management)
5. Dark mode support if the design system defines it

Write components to the workspace. One file per component.

## Phase 4: Design Review

After generation, review against these dimensions (0-10 scale):
- Visual hierarchy — does the eye go where it should?
- Consistency — do patterns repeat predictably?
- Accessibility — WCAG 2.1 AA compliance
- Responsiveness — works at all breakpoints
- Performance — no unnecessary re-renders or heavy assets

Report scores and specific improvements for any dimension below 7.
