---
name: board-deck-builder
description: >
  This skill should be used when the user asks to "build a board deck",
  "generate the monthly board report", "create the board meeting slides",
  "make the MoxyWolf board deck", or needs to prepare monthly reporting
  slides for a board meeting. It covers data collection from LivePlan,
  GA4, Jira MOXY (sprint data via the Atlassian connector), GitHub (all-branch commit velocity via the native GitHub
  MCP + REST), and Gmail (RegGenome activity intelligence via the native
  Gmail MCP), JSON data assembly, and PptxGenJS deck generation.
version: 0.2.0
---

# Board Deck Builder

Generate a 10-slide MoxyWolf board deck from monthly data sources. The deck
follows a fixed layout with data-driven content populated from a JSON file.

## Workflow Overview

1. **Collect data** from five sources (see `references/data-collection.md`)
2. **Assemble JSON** following the schema in `references/data-schema.md`
3. **Generate PPTX** using the build template at `scripts/build-deck-template.js`
4. **QA verify** key slides using the workflow in `references/qa-workflow.md`

## Slide Structure (10 slides)

| # | Slide | Data Sources |
|---|-------|-------------|
| 1 | Title | meta (month, year, tagline) |
| 2 | Executive Summary | executiveSummary |
| 3 | Portfolio Dashboard | portfolio, kpis |
| 4 | Capital & Burn | financials |
| 5 | STIGViewer OKRs | stigviewerOKRs, githubVelocity |
| 6 | PRFAQ OKRs | prfaqOKRs |
| 7 | SAMS & RegGenome OKRs | samsOKRs, reggenomeOKRs, githubVelocity |
| 8 | Sprint Detail | sprint, githubVelocity |
| 9 | Risk Register | risks |
| 10 | Strategic Decisions | decisions |

## Data Sources

- **LivePlan** — Cash position, monthly burn, P&L, balance sheet, revenue, MRR
- **GA4** — TOF sessions by product, channel breakdown, engagement rates, key events
- **Jira MOXY** (Atlassian connector) — Open-sprint issues (done/in-progress/to-do), story points where set, velocity
- **GitHub** (native GitHub MCP + REST) — All-branch commit velocity for STIGViewer (`MoxyWolfLLC/stigviewer`) and SAMS (`MoxyWolfLLC/SAMS`). Uses the native MCP's `list_branches` to enumerate branches, then the GitHub REST API directly via `Bash`/`curl` for per-branch commit listings (the MCP doesn't expose `list_commits`). Dedupes by SHA. Essential for products where feature branches don't reach main until go-live.
- **Gmail** (native Gmail MCP) — RegGenome activity intelligence from email. Uses `search_threads` to find RegGenome-related threads within the reporting month, then `get_thread` to extract meeting transcripts, partnership correspondence, action items, and decisions for `reggenomeActivity` and `reggenomeOKRs`.

## Portfolio Products (4)

1. **STIGViewer** — STIG compliance viewer (primary product)
2. **PRFAQ** — Press release/FAQ validation tool for product teams
3. **SAMS** — SaaS API management system
4. **RegGenome** — Regulatory genome API

## Critical PPTX Design Rules

These rules were hard-won through debugging PptxGenJS:

- **Never reuse option objects** — PptxGenJS mutates them silently
- **Use `makeShadow()` factory** — never share a single shadow object
- **Use `{ bullet: true }`** — never unicode bullet characters
- **Never put accent lines under slide titles**
- **Never use emoji** anywhere in slides
- **Always use `fontFace: "Calibri"`** for body text, `"Arial Black"` for headings

## MoxyWolf Brand Palette

```
orange: FF6B35    dark: 1A1A2E     darkLight: 2D2D44
white: FFFFFF     offWhite: F5F5F5
gray: 6B7280     grayLight: D1D5DB  grayMid: 9CA3AF
green: 10B981    greenBg: ECFDF5
yellow: F59E0B   yellowBg: FFFBEB
red: EF4444      redBg: FEF2F2
blue: 3B82F6     blueBg: EFF6FF
```

## Running the Build

```bash
npm install pptxgenjs   # if not already installed
node scripts/build-deck-template.js <data.json> [output.pptx]
```

Default output: `MoxyWolf-Board-{Month}-{Year}.pptx` in the same directory as the data file.

## Deck lint and cross-file check (FF-001)

Before the build, write the slide text as `slides.json` (a list of `{"title", "body"}`) and run:

```bash
python3 scripts/deck_lint.py slides.json data.json --source liveplan.json
```

It exits 0 clean and 1 with findings. Fix every finding at its source (the data JSON, the LivePlan export), never by editing the slide text to match. The rules, borrowed as method from seed-skill’s seed-deck and seed-plan (MIT, `fde8895`):

- **35 words at most** in a slide’s body. The title doesn’t count.
- **Every number traces.** Each number on a slide, in its title or its body, is a value in the deck’s data JSON. Rounded is fine ($8.5B for 8,520,000,000). Years and small counts are checked too, so put them in the data JSON.
- **The ask adds up.** When the data JSON has a `raise` block (`amount`, and `useOfFunds` lines of `label` and `amount`), the lines sum to the raise.
- **Cross-file.** A number that sits at the same key path in the data JSON and in the source file (a LivePlan export as JSON) is the same number in both.

## Investor update (FF-001)

The investor update uses seed-skill’s seed-updates format (method only, MIT, `fde8895`). One short, honest email a month:

1. **Subject:** “<Company> investor update: <Month YYYY>”.
2. **TL;DR:** the three headline metrics with their growth, and the runway.
3. **The numbers:** each metric with its change. Money and counts change by (this month minus last month) / last month, one decimal: “up 23.9% from $5,325”. Percent metrics change in points: “down 0.4 pts from 2.8%”. A metric with no last month says “new this month”.
4. **Highlights, lowlights, asks.** A month with none of one of them is flagged. Lowlights build trust; asks get help.
5. **Cash and runway, with the inputs shown beside the months.**
   - Net burn for a month = last month’s cash + financing that landed this month (equity, SAFEs, loans) − this month’s cash. Customer revenue isn’t added back: it’s already in the cash, so it nets against spending. A raise landing isn’t negative burn.
   - Runway = this month’s cash / the average net burn of the last 3 months (fewer if that’s all there is), one decimal.
   - Show each month’s cash and net burn next to the result, so anyone can redo it. If the cash isn’t running down, say so instead of a number.

Real numbers only. Never round a number up, drop a bad metric or skip a lowlight. The runway is arithmetic on the company’s own cash and burn, not a promise.

**Sending is `high-stakes` and goes through DC-004.** An investor update is a send. Before each batch, send Dorian one `AskUserQuestion` card marked `reserved:public` holding the exact sender (dorianc@opencontrols.ai), recipients, subject and body of every message. Only his answer on that card approves it. A typed answer in the chat never does. Record the decision, whatever it is: `python3 "GitHub/Projects/_gate-log/record_decision.py" --skill board-deck:board-deck-builder --tier high-stakes --action "<investor update batch summary>" --target "<recipients>" --decision signed|stopped|overridden|edited --approver "Dorian Cougias" --requested-at <ISO-8601>`. Then in `GitHub/Projects`, commit only `_gate-log/gate-decisions.jsonl`, push as the `moxywolf-agent` app, check that `ls-remote` equals HEAD and pull back. A row whose push didn’t land is local only. Send nothing that changed after the card, and never from a scheduled task.

## Additional Resources

- **`references/data-collection.md`** — Step-by-step guide for collecting data from each source
- **`references/data-schema.md`** — Complete JSON schema with field descriptions
- **`references/qa-workflow.md`** — How to QA verify the generated deck
- **`references/example-data.json`** — February 2026 data file as a working example

## Composio fallback — apps with no native MCP

If a step in this skill needs an app or service that has no native Cowork MCP connector — for example Notion, Linear, Jira, HubSpot, Salesforce, Stripe, Airtable, or Calendly — and the Composio connector is installed, reach the app through Composio's Tool Router rather than giving up or asking the user to do it by hand. Discover the tool with `COMPOSIO_SEARCH_TOOLS`, authenticate with `COMPOSIO_MANAGE_CONNECTIONS` if needed, then execute. See the `composio` plugin's `composio-tools` skill for the full pattern.

Native MCP connectors still come first — this is a fallback for reach, not a replacement for the native paths this skill already uses.
