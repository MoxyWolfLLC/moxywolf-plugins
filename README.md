# MoxyWolf Plugin Marketplace

Canonical home for every plugin authored by MoxyWolf LLC, plus a bundle of the standalone skills used across the team. Hosted as a Claude Code / Cowork marketplace at `github.com/MoxyWolfLLC/moxywolf-plugins`.

Adding this marketplace on any Mac gives that machine all 59 plugins in one shot, with updates flowing from `main` whenever someone pushes a fix.

## Contents

- [What's inside](#whats-inside)
- [Install on a new computer](#install-on-a-new-computer)
  - [From Cowork (most users)](#from-cowork-most-users)
  - [From Claude Code CLI](#from-claude-code-cli)
  - [Fallback: drag-drop a single plugin](#fallback-drag-drop-a-single-plugin)
- [How we work together — handoff protocol](#how-we-work-together--handoff-protocol)
  - [The short version](#the-short-version)
  - [What syncs through Drive vs. what doesn't](#what-syncs-through-drive-vs-what-doesnt)
  - [Ending a session](#ending-a-session)
  - [Starting a session](#starting-a-session)
  - [Handoff frontmatter — author and baton-pass fields](#handoff-frontmatter--author-and-baton-pass-fields)
  - [Conflict rules](#conflict-rules)
  - [Beyond the marketplace — what else a new teammate needs](#beyond-the-marketplace--what-else-a-new-teammate-needs)
  - [Memory — per-Mac, per-user, and that's the right design](#memory--per-mac-per-user-and-thats-the-right-design)
  - [Failure modes](#failure-modes)
- [Governance & conformance](#governance--conformance)
- [Updating](#updating)
- [Adding a new plugin](#adding-a-new-plugin)
- [Adding a new standalone skill](#adding-a-new-standalone-skill)
- [What is NOT in this marketplace (and why)](#what-is-not-in-this-marketplace-and-why)
- [Reserved-name note](#reserved-name-note)
- [Related](#related)

## What's inside

```
moxywolf-plugins/                       ← repo root (this is the marketplace root)
├── .claude-plugin/
│   └── marketplace.json                ← catalog (59 plugins) — source of truth for versions
├── README.md                            ← this file
├── plugins/                             ← 57 MoxyWolf-owned plugins
│   ├── 4d-blog-engine/             All commands prefixed /blog-* — init, voice, start, pillar, delegate, describe, discern, diligence, pipeline, publish, social, status — base doc → 4-phase pipeline → publication-ready blog with Release Owner Gate. Single front door for every MoxyWolf blog property (targets/ registry), hub-and-spoke: every post picks a target + pillar (new/existing); /blog-pillar manages pillars + linking maps; each pillar carries a why: belief statement (Sinek Golden Circle) that drafts open from and the Release Owner Celery-Tests. /blog-social is channel-aware (discovers your authorable LinkedIn channels via Chrome): on a Company/Showcase Page it produces an Article-led trio (Article → teaser Post w/ image → first comment linking back), personal stays Post + first-comment; plus Twitter (thread), Facebook (single post). /blog-publish can publish to the chosen channel via Chrome and nudge #general on Slack to reshare
│   ├── academic-pipeline/          BibTeX → critiqued, publication-ready academic article
│   ├── analytics/                  Read-only reporting, one command per source — /analytics:google-analytics (GA4 Data API, generic + Lens-Test campaign reports); built to add Clarity/Ahrefs/PostHog
│   ├── archify/                    Archify (tt-a1i/archify, Apache-2.0) vendored at a pinned commit: validated architecture, workflow, sequence and ERD diagrams as standalone HTML, plus visual pull-request walkthroughs (/archify-pr)
│   ├── asd-ste100/                 Rewrites text an agent will build or act from (DESIGN.md items, goal briefs, SKILL.md files, tool descriptions) into ASD-STE100 Simplified Technical English
│   ├── bibtex-builder/             Build + enrich BibTeX with AI-generated abstracts
│   ├── board-deck/                 PPTX board deck from LivePlan/GA4/Taskade/GitHub
│   ├── chief-of-staff/             Routes an ask to the department agents that own it, runs them in parallel, checks what they return, and brings back a result, a proposal or a decision memo
│   ├── composio/                   Composio Tool Router — 1000+ app toolkits for apps with no native MCP
│   ├── corporate-strategy/         Corporate strategy department agent: portfolio strategy, corporate development, strategic alliances, scenario planning
│   ├── council/                    Multi-model deliberation with vault-aware memory; v0.9.0: `jev_route.py --selftest` runs offline against a stubbed gateway on every machine, and the live three-call check moves to `--selftest --live`, where a missing key exits 3 instead of passing
│   ├── customer-experience/        Customer experience department agent: support operations, escalation management, voice of customer, self-service
│   ├── daily-briefings/            Scheduled personal briefings rendered as self-contained HTML on the owner's own machine; the commitment calendar reads seo-research snapshots
│   ├── daily-ops/                  Energy-aware standup/triage/review + fitness coach
│   ├── dev-infrastructure-skills/  React/Next/Supabase/TDD/Playwright best practices
│   ├── diagram-design/             Pointer to diagram-design (cathrynlavery/diagram-design, MIT): an agent skill that draws forty-five diagram types as one self-contained HTML file with inline SVG
│   ├── document-analysis/          Document → Markdown ingestion via MarkItDown (batch, frontmatter, manifest, OCR)
│   ├── editorial-forge/            AI content → author-owned via voice + DOB framing
│   ├── email-lifecycle/            Stage-sharded /email-* commands for the product email lifecycle: activation, nurture, convert, retain, and /email-lifecycle for the whole arc
│   ├── excalidraw-vault/           Generate Excalidraw diagrams directly into the MoxyWolf Vault in zsviczian's native .excalidraw.md format — /excalidraw <description> and /excalidraw-here; diagrams embed in any note via wikilink and version in git. Parallels vault-code-learn and graphify-vault on the diagram axis
│   ├── finance/                    Finance department agent: financial modeling, budgeting and forecasting, unit economics, financial decision support
│   ├── frontier-founder/           Draft markdown → SEO/AEO-structured blog post (JSON-LD, FAQ, canonical) + hero image
│   ├── frontier-founder-smb/       SMB all-in-one (FFSMB) — cash flow, invoicing, CRM, campaigns, hiring on Clarify/Stripe/QuickBooks/DocuSign/Google/claude.ai/design; fork of Anthropic's Small Business
│   ├── github-repo-analyzer/       Repo health, security issue review, PRD reverse-engineering, fix verification; v0.12.0 adds /review-retrieval, which asks a RAG pipeline to prove its reranking, top-k cut, grounding floor and citations did their work, and an opt-in probe that runs the pipeline or says it did not
│   ├── graphify/                   Standalone knowledge-graph runner — /graphify any dir, /graphify-supabase databases, /graphify-vault the Obsidian vault; Obsidian-format exports back into the vault
│   ├── gstack-execution/           Code review, adversarial Codex review, security audit, debug, QA, ship; carries the verification-discipline contract as a hook — claims are checked through the user's own path, /gstack-ship reports Verified/Unverified lines, and the checks load without the skill being invoked. v0.9.0: cloud sessions fire SessionStart before synced plugins register (DR-089), so the checks now also arrive on the first user prompt, once per session; v0.40.0: a review won't open on a criterion about a place the reviewer can't see (the Mac, the vault, a local run) unless the criterion names an in-repo evidence file (XE-025); v0.120.0: one policy table generates CODEOWNERS and decides the release lane, the lane posts as the commit status `gstack/release-lane`, and `/gstack-watch` runs every 20 minutes as a GitHub Actions workflow that fixes or comments on the agent's own pull requests, once per head (GA-013)
│   ├── it-operations/              IT operations department agent: service desk, systems and network administration, virtualization and cloud, telephony, endpoints, assets, identity lifecycle, backup and recovery
│   ├── leadfeeder/                 Leadfeeder's official plugin (Apache-2.0) vendored at a pinned commit: visitor briefs, buyer finding and outreach prep over Leadfeeder's MCP server
│   ├── linkedin-gtm/               Daily LinkedIn GTM via the GTM API MCP server: signals, drafts in Dorian's voice, ONE daily approval batch signed by the Release Owner, then approved items only through preview/confirm; stops on any limit, block or checkpoint
│   ├── mapping/                    Compliance-mapping extraction and crosswalk tooling
│   ├── marcom-audit/               /marcom-best-practices [target] finds and applies best practices for any MARCOM project, channel or campaign by sweeping our installed tools, the tool catalog and the web
│   ├── marketing-department/       Marketing department agent the Chief of Staff routes to: audience, positioning, campaign and content planning, performance analysis; drafts only, publishes nothing without recorded approval
│   ├── mcp-demand-harness/         Finds out what a product's customers will ask its MCP server and REST gateway, then turns that into tests
│   ├── model-router/               Classifies every tool call by code against an ontology, routes only subagent launches that carry a model choice, and writes a per-session ledger; recommends and never rewrites a tool input unless MODEL_ROUTER_REWRITE=1 (MR-003, MR-004)
│   ├── obsidian-skills/            Steph Ango / Obsidian's five official agent skills (markdown, bases, canvas, cli, defuddle) vendored so every teammate gets them with one marketplace install
│   ├── obsidian-update/            Vault-native personal OS + Council integration; v2.8.0 standup harvests team completions from Jira (MOXY); v2.7.0 added DR auto-routing + Operating Norms _INDEX.md master index
│   ├── operations/                 Operations department agent: program management, process design, vendor and supplier management, operational delivery
│   ├── people/                     People department agent: org design, hiring and interviewing, compensation and leveling, workforce planning
│   ├── pmo/                        PMO department agent: portfolio governance, program and project delivery, dependencies and delivery risk, benefits realization, adoption
│   ├── ponytail/                   Horizontal restraint layer for coding work — always-on "lazy senior dev" ruleset injected every turn; v0.2.0 delivers it on the first prompt in cloud sessions, where SessionStart fires before the plugin registers (DR-089)
│   ├── product-orchestrator/       Council-backed product scope/arch/GTM decisions + project charter governance
│   ├── project-init/               /init-project /session-start /session-end; the session-start briefing's Shared services line reports whether the gstack-execution / ponytail hooks actually delivered (v0.28.0 knows the cloud first-prompt case); v0.31.0: /session-end turns the session's mistakes, gathered from reviews, failed runs and user corrections, into checks or rules at the point of action, in a per-project ledger that scripts/mistake_ledger.py validates
│   ├── rea/                        Pointer to REA, Reverse Engineer Anything (morluto/rea, MIT): one MCP server and CLI that inspects shipped artifacts such as native binaries, Electron and JavaScript trees, .NET, Go, APKs and firmware
│   ├── research-pipeline/          Literature discovery, verification, synthesis
│   ├── saas-frontend-designer/     Next/React/Tailwind/shadcn SaaS UI pipeline
│   ├── saas-pricing-engine/        Pricing research, modeling, page copy
│   ├── sales-department/           Sales department agent the Chief of Staff routes to: account qualification, pipeline analysis, sales preparation and draft outreach; drafts only, sends nothing without recorded approval
│   ├── security/                   Security department agent: threat modeling, security architecture review, incident response, vulnerability management, access and identity
│   ├── seo-research/               Topic-first SEO and audience research in place of Ahrefs, Semrush and SparkToro: seven skills (/topic-research, rank-watch, link-watch, competitor-gap, site-crawl, ai-answer-watch, audience-map) on Composio per-call data, every run priced first, $25 monthly cap, dated snapshots in the Projects repo, MCP-app dashboard
│   ├── small-model/                Sends menial text work (first-pass shrinking, extraction, sorting) to small open models on the Vercel AI Gateway instead of Claude
│   ├── storify/                    Standalone storytelling command (/storify:storify) on Chris Hewitt's six-beat STORIFY teaching: Quick, Workshop and Audit modes, a story canvas for Workshop and Audit, drafts only, no 4D Blog Engine pipeline
│   ├── story-publish/              Publishes a finished story to Substack, then imports it to Medium, in the writer's own Chrome (/story-publish:story-publish): a named approval card for each platform, STORIFY or 4D proof required, no stored Substack or Medium credential
│   ├── synergy-engine/             Topic-synergy outreach, 3 centers — author/content discovery (comment-first via Apify + Claude in Chrome) + citation center (bibliography -> OpenAlex/Apollo/Apify -> "we cited you" email + LinkedIn connect, with the send discipline); xlsx tracker + citation registry; human-gated, never auto-sends
│   ├── team-kanban/                Jira (MOXY) team board from Obsidian/GDrive/Cal/Gmail/Slack — subtasks, issue links, slim #general digest
│   ├── understand-anything/        Pointer to Understand-Anything (Egonex-AI, MIT) — multi-agent pipeline that turns a codebase into deep narrative documentation
│   ├── vault-code-learn/           The missing code-learning loop. At session start (or on demand via /code-learn) walks the active repo, captures architecture insights into the MoxyWolf vault's Code Patterns folder, and surfaces them next session
│   ├── vault-skills/               Six vault-* workflow skills vendored from az9713/claude-code-obsidian (capture, save, journal, synthesize, MOC, health). Companion to obsidian-skills
│   └── vtt-to-text/                WebVTT captions → clean text
└── skill-bundles/
    └── moxywolf-skills/            25 standalone skills bundled as one plugin
```

The `moxywolf-skills` bundle contains: `moxywolf`, `voice-injection`, `stigviewer-content-ecosystem`, `sorkin-dob-weekly-blog`, `blog-content-ecosystem`, `market-awareness-analyzer`, `podcast-booking-ladder`, `birds-of-a-feather-outreach`, `linkedin-thought-leadership`, `linkedin-analytics`, `refinement-prompts`, plus the Anthropic reference skills (`artifacts-builder`, `canvas-design`, `brand-guidelines`, `theme-factory`, `code-review-pro`, `database-schema-designer`, `api-documentation-writer`, `technical-writer`, `mcp-builder`, `skill-creator`, `dev-create-orchestrator`, `dev-review-orchestrator`, `screenshot-to-code`, `color-palette-extractor`). The `daily-ops` skill that previously shipped here was moved out in v1.1.0 — install the standalone `daily-ops` plugin instead.

## Install on a new computer

### From Cowork (most users)

1. Open Cowork → **Personal plugins** → **+** → **Add marketplace**.
2. Paste:
   ```
   MoxyWolfLLC/moxywolf-plugins
   ```
3. Click **Sync**. The 59 plugins appear in the marketplace list.
4. Install each one you want (or all of them — the easy path).

### From Claude Code CLI

```bash
claude plugin marketplace add MoxyWolfLLC/moxywolf-plugins

# install everything in one go
for p in 4d-blog-engine academic-pipeline analytics archify asd-ste100 bibtex-builder \
         board-deck chief-of-staff composio corporate-strategy council \
         customer-experience daily-briefings daily-ops dev-infrastructure-skills \
         diagram-design document-analysis editorial-forge email-lifecycle \
         excalidraw-vault finance frontier-founder frontier-founder-smb \
         github-repo-analyzer graphify gstack-execution it-operations leadfeeder linkedin-gtm \
         mapping marcom-audit marketing-department mcp-demand-harness model-router \
         obsidian-skills obsidian-update operations people pmo ponytail \
         product-orchestrator project-init rea research-pipeline \
         saas-frontend-designer saas-pricing-engine sales-department security \
         seo-research small-model storify story-publish synergy-engine team-kanban understand-anything \
         vault-code-learn vault-skills vtt-to-text moxywolf-skills; do
  claude plugin install "$p@moxywolf-plugins"
done
```

### Fallback: drag-drop a single plugin

If you need a one-off install without adding the whole marketplace, build a `.plugin` zip from any plugin folder and drag it into Cowork's **Upload plugin** dialog. No auto-updates this way.

```bash
cd plugins
zip -r ../board-deck.plugin board-deck/
# then drag board-deck.plugin into Cowork → Personal plugins → + → Upload plugin
```

## How we work together — handoff protocol

The marketplace gets the plugins installed. The protocol below is how the MoxyWolf team (Dorian, Michael, Phil, Steven) hands work off across Macs, projects, and humans.

### The short version

1. Every project gets configured with `/init-project` once. That writes a `cowork-project-instructions.md` to the project's Drive folder.
2. At the end of every session, run `/session-end`. That writes a `cowork-session-handoff.md` to the same folder.
3. The next person to work on that project — same Mac, different Mac, different human — runs `/session-start [Project]` and Claude reads the handoff and briefs them.
4. Drive carries the protocol (instructions + handoff + vault knowledge). GitHub carries the code. Slack carries the "I'm picking this up now" ping.

### What syncs through Drive vs. what doesn't

| Thing | Lives in | Synced across the team? |
|---|---|---|
| Project Instructions, session handoff, decision records | Drive — project's `00 – Project Hub/` | Yes |
| Vault notes, kanban, daily journal | Drive — `MoxyWolf Vault/` | Yes |
| Plugin code (this repo) | GitHub | Yes (after marketplace update) |
| Repo working trees (`~/Documents/GitHub/<repo>`) | Local clone | **No — sync via `git push` / `git pull`** |
| Cowork plugin installs, mounted folders, MCP OAuth tokens, memory | Per Mac, per user | **No — each person sets up their own** |

Rule of thumb: if it's about a project's state, it's in Drive. If it's about how *your* Claude has learned to work with *you*, it's on your machine.

### Ending a session

1. **Commit and push** any code in `~/Documents/GitHub/<repo>`. Don't leave a working tree dirty; the next person can't `git pull` over it cleanly.
2. **Run `/session-end`.** Writes the handoff to Drive, refreshes writable repo READMEs against the canonical 16-section structure, optionally chains into `/obsidian-update` for vault knowledge capture.
3. **Ping in Slack** if you're explicitly handing off to a teammate. If you're just stopping for the day, no ping needed.

### Starting a session

1. **Confirm Drive sync is current.** Check the project folder's modification timestamp.
2. **`git pull`** on the repos the project's instructions list as active. Read-only repos: still pull, just don't push.
3. **`/session-start [Project]`.** Claude mounts the three roots, reads the handoff, briefs you.
4. **Read the "Procedural reminders for next-Claude" section.** That's where the previous session captured things like "the sandbox can't run tsx" or "this commit's title is cosmetically garbled, don't fix it." Skip it and you'll re-learn it the hard way.

### Handoff frontmatter — author and baton-pass fields

Every handoff carries `title`, `date`, `session_ended`, `project`, `type`, `status`, plus two team-handoff fields that `/session-end` (project-init ≥ v0.9.0) auto-writes:

- `author: dorian | michael | phil | steven` — who wrote this handoff
- `for: michael` *(optional)* — explicit baton-pass target. Omitted entirely when you're just stopping for the day.

How they get written:

- **Default flow** — `/session-end` asks two questions in a single prompt: *"Who authored this handoff?"* and *"Is this a baton-pass to a teammate, or are you just stopping for the day?"* The second question defaults to *"Just stopping for the day"* — answering it as-is writes no `for` field.
- **Flag overrides** — to skip the prompts, pass them inline:
  - `/session-end <project> --author=<name>` — skips the author question.
  - `/session-end <project> --handoff-to=<name>` — skips the baton-pass question; implies an active handoff.
  - `/session-end <project> --solo` — skips the baton-pass question and writes no `for:` field.
- **When `for` is set**, the wrap-up report ends with a one-line Slack-ping reminder: *"Baton passed to **[name]** — ping them in Slack so they know to pick this up."* Per "Ending a session" above, the Slack ping is required when handing off explicitly.

`/session-start` reads both fields and surfaces them in the briefing as an *Authored by …* line, with an "explicit baton-pass to …" suffix when `for` is present. Older handoffs without these fields fall back to "author unknown, no explicit baton-pass" — the briefing keeps working either way.

### Conflict rules

The handoff file is "last writer wins." With four people that's a real risk:

1. **One project, one active session at a time.** Check the handoff's `session_ended` timestamp and Slack before starting.
2. **Use `--archive`** on long-lived work. `/session-end --archive` keeps a dated copy in `00 – Project Hub/Session Handoffs/`.
3. **If you do overlap, reconcile in Slack — not in the handoff.** Two people editing the handoff in Drive produces a merge conflict nobody wants to resolve.

For genuinely parallel work — Dorian on Nexus, Michael on STIGViewer, Phil on SAMS, Steven on Nexus infrastructure — there's no conflict because the handoffs live in separate project folders.

### Beyond the marketplace — what else a new teammate needs

The marketplace install above is one of five setup steps. The rest:

- **Google Drive desktop client**, signed in as your `@moxywolf.com` account, with "Available offline" set on the projects you'll work on (otherwise reads through Cowork are slow).
- **`~/Documents/GitHub`** with clones of the repos the projects you'll touch need. For Nexus: `nexus-main` (read-only) + `lexicon-workbench` (read/write during Phase 2). For SAMS: ask Michael. Anyone editing plugins: this repo.
- **MCP OAuth** in Cowork → Connectors: Slack, Gmail, Calendar, GitHub, Supabase, Drive — each needs its own auth flow per Mac.
- **Claude in Chrome extension** installed and signed in — used by gstack-execution for browser QA, by `moxywolf-skills` for LinkedIn scraping, and by saas-pricing-engine for JS-rendered pricing pages.
- **AI Gateway API key** for Council, research-pipeline, and product-orchestrator. Stored as a team-shared `.env` file in the vault at `MoxyWolf Vault/_Shared Knowledge/Agents and Plugins/aigateway.env` — one line, `AI_GATEWAY_API_KEY=vck_...`. The Drive ACL on the vault is the security boundary; do not copy this file out of the vault. Plugin scripts auto-discover the file in either the Cowork bash sandbox mount or a native macOS Google Drive mount, so no shell-rc edits are needed. To override per-session, set `AI_GATEWAY_API_KEY` directly or point `AIGATEWAY_KEY_FILE` at a different path. Ask Dorian if the placeholder value is still in the file.

First-session test: run `/session-start Nexus` (or any initialized project). The briefing surfaces the missing piece by name if something isn't right.

### Memory — two layers: per-Mac for personal, Drive-shared for team-wide

There are two memory layers and they exist on purpose.

**Layer 1 — per-Mac, per-user (default).** Each Mac has its own memory directory at `~/Library/Application Support/Claude/.../memory/`. It holds `user_*` (facts about you), `feedback_*` (guidance you gave Claude), `project_*` (your slice of project work), and `reference_*` (where you keep things) memories. This layer **does not sync**. Dorian's "no em-dashes" preference is his, not Phil's. Michael's "verify handoff claims against git" was learned by his Claude through an incident his Claude saw. If this layer synced, every Claude would inherit every preference from every teammate and the model would slowly become a worst-common-denominator of everyone's quirks.

**Layer 2 — team-shared behavioral memory (the Projects repo).** Some rules really should apply to everyone — e.g. "author git commit messages as plain text, not markdown." Those live in:

```
GitHub/Projects/_shared-memory/
├── INDEX.md
└── feedback_<rule>.md            ← one file per rule, frontmatter carries scope: team-shared
```

This directory is in the `MoxyWolfLLC/Projects` repo (moved out of Taskade on 2026-10-24, SM-007), so a session reads it from the `GitHub/Projects` clone on the shared drive and no project needs the Taskade root for it. `/session-start` fast-forwards that clone first. Files carry `scope: team-shared` in their frontmatter. The repo copy is the source of truth; a local mirror in your per-Mac memory is fine but the repo copy wins on conflict. A change reaches teammates only once it's committed and pushed.

**Wiring each Mac to read it.** The vault's `CLAUDE.md` (in `MoxyWolf Vault/CLAUDE.md`) already instructs Claude to read `GitHub/Projects/_shared-memory/INDEX.md` at session start — that covers any session run inside the vault. For sessions run **outside the vault** (plugin dev work in this repo, ad-hoc Claude Code sessions, etc.), each teammate needs to add the same instruction to their **user-level `~/.claude/CLAUDE.md`**:

```markdown
## Team-shared behavioral memory

At the start of every session, read the team-shared memory index at:

`~/Library/CloudStorage/GoogleDrive-<you>@moxywolf.com/Shared drives/GitHub/Projects/_shared-memory/INDEX.md`

Apply any rules listed there. They take precedence over local per-Mac memory when the two conflict. When the user gives behavioral feedback that should apply team-wide, write it to that directory (not just local memory), add a one-line entry to its `INDEX.md`, then commit and push it.
```

Clone `MoxyWolfLLC/Projects` to `~/Library/CloudStorage/GoogleDrive-<you>@moxywolf.com/Shared drives/GitHub/Projects` first if you don't have it.

**Promotion path — local rule → team rule.** When a feedback memory in your local store is something the whole team should follow (not a personal quirk), copy it into `GitHub/Projects/_shared-memory/` with `scope: team-shared` in frontmatter, add a one-line entry to that directory's `INDEX.md`, commit and push it, and leave a pointer in your local memory. Conversely, durable *project* knowledge — decisions, research findings, conventions — still belongs in the vault, not memory; `/obsidian-update` is the right tool for that.

### Failure modes

**"No saved Project Instructions for [Project]"** — that project hasn't been initialized. Run `/init-project` first.

**Handoff is >14 days old** — `/session-start` flags it stale and falls back to kanban-driven priorities. Trust the kanban.

**Handoff says "uncommitted code" but git says you're clean** — the previous session pushed after the handoff was written. Skip the paste step.

**Plugin missing on your Mac** — install from this marketplace, retry the command.

**Drive sync lag** — wait or refresh Finder. "Available offline" makes this near-instant for files already opened locally.

**MCP server disconnected mid-session** — re-authorize in Cowork → Connectors. Don't try shell-call workarounds; the WebFetch / curl / requests fallbacks are deliberately disabled.

**Two people ran `/session-end` close together** — the second overwrote the first. Recover from `00 – Project Hub/Session Handoffs/` if `--archive` was used; otherwise from Drive's version history. Reconcile in Slack so it doesn't repeat.

## Governance & conformance

Every plugin in this marketplace is held to the [MoxyWolf AI Governance Manifesto](PLUGIN-CONFORMANCE-AND-MIGRATION-PLAN.md), which sets one standard for the whole fleet: generation is cheap, judgment is scarce, so a named human stays above the loop and the gate is sized to the stakes.

Each plugin carries a `GOVERNANCE.md` with a per-skill **risk tier** — `read-only`, `generate`, `side-effectful-gated`, or `high-stakes` — and passes the five tests in the conformance plan: gate sized to stakes, a named human signs, provenance on claim-bearing output, anti-rubber-stamp auditing, and human above the loop.

High-stakes actions (money, e-signature, public broadcast, customer-reaching, deletion) route through a **Release Owner gate**: the skill presents the exact action, a named human signs with initials and date, and the decision is recorded to the shared gate log at `GitHub/Projects/_gate-log/` (`record_decision.py` writes it; `override_report.py` rolls it up into override rate and response time, so a rubber-stamp pattern is detectable). The log lives in the `MoxyWolfLLC/Projects` repo, so a row reaches the team only once it's shared: in `GitHub/Projects`, commit only `_gate-log/gate-decisions.jsonl`, push as the `moxywolf-agent` app, check that `git ls-remote origin refs/heads/main` equals `git rev-parse HEAD`, and pull back. A row whose push didn't land is reported as local only. The exemplars other plugins copy from are `4d-blog-engine` (the gate) and `research-pipeline` / `academic-pipeline` (provenance).

When a plugin gains a new side-effectful capability, re-check it against the five tests and update its `GOVERNANCE.md` before shipping.

## Updating

This repo is the **source of truth**. The flow is:

1. Edit a plugin in your local clone: `~/Documents/GitHub/moxywolf-plugins/plugins/<name>/`.
2. Bump the `version` in that plugin's `.claude-plugin/plugin.json`. Without a bump Cowork won't notice the change — the `version` field is what gates updates.
3. Commit and push the change (`git push`; in a Cowork session Claude commits AND pushes directly as the `moxywolf-agent` GitHub App, through `plugins/gstack-execution/scripts/agent_token.py`, never with a person's token).
4. On every consumer machine, run `claude plugin marketplace update moxywolf-plugins`. Cowork has a **Refresh** button that does the same thing.

**Watch out for**: don't set `version` in both `plugin.json` and `marketplace.json`. The `plugin.json` value silently wins, so a stale manifest version will mask the bump you made in the catalog.

**Watch out for (hooks)**: don't declare `"hooks": "./hooks/hooks.json"` in `plugin.json` — the loader auto-loads that file and logs the manifest entry as a `hook-load-failed` duplicate on every start; the key is only for *additional* hook files under other names. And a plugin `SessionStart` hook never runs in a cloud (Cowork) session: the runtime fires SessionStart before the synced plugins have registered their hooks (measured 7.8 s apart, 2026-09-02). Anything that must be in every session's context needs a `UserPromptSubmit` path that delivers on the first prompt, once per `session_id` — gstack-execution 0.9.0 and ponytail 0.2.0 are the reference. Check `/tmp/claude-preload.out` (`Registered N hooks from M plugins`) before reinstalling anything. See DR-089 in the vault.

## Adding a new plugin

1. Drop the plugin folder into `plugins/<new-name>/`. It needs `.claude-plugin/plugin.json` at its root.
2. Add a matching entry to `.claude-plugin/marketplace.json` → `plugins[]`:
   ```json
   {
     "name": "new-name",
     "source": "./plugins/new-name",
     "description": "What it does",
     "version": "0.1.0",
     "author": { "name": "MoxyWolf LLC" },
     "category": "...",
     "keywords": ["..."]
   }
   ```
3. Clean noise: `find plugins/new-name -name .DS_Store -delete`.
4. Validate: `claude plugin validate .` (or `/plugin validate .` inside Claude Code).
5. Commit, push, done. Consumer machines pick it up on the next marketplace update.

## Adding a new standalone skill

1. Drop the skill folder into `skill-bundles/moxywolf-skills/skills/<new-skill>/` with a `SKILL.md` at root.
2. Bump `version` in `skill-bundles/moxywolf-skills/.claude-plugin/plugin.json`.
3. Commit, push. No marketplace.json edit needed — the bundle is already listed there.

## What is NOT in this marketplace (and why)

These plugins live on Dorian's source machine but are maintained by other authors and update on their own cadence. To install them, add their upstream marketplaces too:

| Plugin                      | Upstream                                              | Command                                                                |
| --------------------------- | ----------------------------------------------------- | ---------------------------------------------------------------------- |
| `productivity`              | `knowledge-work-plugins` (Anthropic)                  | `claude plugin marketplace add anthropics/knowledge-work-plugins`      |
| `slack-by-salesforce`       | `knowledge-work-plugins`                              | (same)                                                                 |
| `cowork-plugin-management`  | `knowledge-work-plugins`                              | (same)                                                                 |
| `growth-engineer-skills`    | user upload (`local-desktop-app-uploads`)             | Drag the `.plugin` zip into Cowork → Upload plugin                     |
| `linkedin-growth`           | user upload                                           | (same)                                                                 |
| `ui-ux-pro-max`             | third-party                                           | Find upstream Git URL and `marketplace add` it                         |

If you want to vendor any of them here too, drop them into `plugins/` and add the matching entry to `marketplace.json`.

## Reserved-name note

`knowledge-work-plugins` is a reserved marketplace name (Anthropic uses it). Our marketplace name is `moxywolf-plugins`, which is what users see in install paths like `board-deck@moxywolf-plugins`.

## Related

- [Anthropic docs: plugin marketplaces](https://code.claude.com/docs/en/plugin-marketplaces)
- DR-004 (in the MoxyWolf Vault) — original decision on the `.plugin` zip vs. directory format
