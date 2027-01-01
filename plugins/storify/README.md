# STORIFY | MoxyWolf storytelling command (0.4.1)

**Story, not a production pipeline.**

A standalone narrative tool inspired by Chris Hewitt's public STORIFY framework and informed by MoxyWolf's 4D evidence and author-voice discipline. It does not invoke or require the 4D Blog Engine. Use it for a conversation, story, sales email, partner pitch, presentation, website section, script, article, or post when you want the story without the publication machinery.

Credit: the six-beat teaching is Chris Hewitt's. The workflow, the checks and the story canvas here are MoxyWolf's own independent adaptation. This isn't his product.

## Usage

The STORIFY plugin is named `storify`, with `commands/storify.md`. The normal MoxyWolf plugin namespace would present `/storify:storify`; the short human-facing command name is STORIFY. Command exposure and aliases vary by client, and must be tested in the actual installed client before claiming a particular slash command works. The skill itself can also be used by asking "Storify this" in a session where it has been loaded.

Examples:
- `/storify:storify Turn this product description into a 90-second partner pitch.`
- `/storify:storify --mode workshop Help me find the story for this product.`
- `/storify:storify --mode audit Does this draft have a story? Do not rewrite.`
- `/storify:storify Rewrite this email in my voice; preserve the facts and keep it short.`

Default quick mode: the assistant silently casts the story, drafts, checks the evidence and hands over the clean draft. No scorecard or author interview unless useful. Workshop and audit modes expose the story map when the writer wants it.

## Contents

- `commands/storify.md`: command entry point (instructions).
- `skills/storify/SKILL.md`: self-contained standalone methodology.
- `references/story-canvas.md`: six-beat worksheet and claim ledger.
- `references/sources.md`: original ten reel links and supplemental public author sources.
- `references/public-teaching-audit.md`: 55 distinct reel captions, LinkedIn transcripts, public authored articles, channel coverage and source-to-change mapping.
- `references/techniques.md`: targeted modules, including Hollywood journey, outcome-first pitch, metaphor, plot picker, North Star, audience differentiation and story-doing proof.
- `references/worked-example.md`: CiceroSays synthetic scenario.
- `tests/acceptance-scenarios.md`: behavioral test cases.
- `tests/test_contract.py`: local no-dependency package contract check.

## Scope and governance

No background task, automatic publication, posting, git operation, account change, external messaging or paid-model call. All results are drafts for the writer. The framework belongs to Hewitt; MoxyWolf’s workflow is an attributed adaptation. Before adding to the shared marketplace or installing, review name/manifest, validate the command on the target client, and run the behavioral scenarios. Do not replace or edit the 4D rubric.

Run local checks with `python -m unittest discover -s tests -v` from this directory.

Status: the STORIFY plugin, version 0.4.1, is in the MoxyWolf marketplace. It isn't announced yet.

## User guide

### The three modes

- **Quick** is the default. STORIFY builds the six-beat canvas privately and hands back clean copy. It asks at most one question, and only when the answer changes the reader, the claim or the action.
- **Workshop** shows the canvas, two or three competing angles and the evidence gaps first. You pick an angle, then it drafts.
- **Audit** reads a draft you already have and reports which beats it found, which are missing and where the evidence is thin. Your draft stays unchanged. It doesn't rewrite unless you separately ask.

In Workshop and Audit the canvas opens inside Claude through the `open_story_canvas` tool when your session lists that tool. When it doesn't, you get the same canvas as text in the chat. Quick has no canvas screen. On the canvas, choosing an angle starts the draft: the click tells Claude which angle you chose, and the draft shows up in the canvas without you typing anything. From a draft, `Audit this draft` asks Claude for the audit, and from an audit, `Rewrite with these findings` asks for a new draft, each in the same canvas.

### What the command accepts

- An idea, a source document, a link, a product description or an existing draft. Paste it, name a file or give a URL.
- `--format article|post|email|pitch|website|script|other` to name the kind of writing you want back.
- `--mode quick|workshop|audit` to pick a mode. Plain words work too: "workshop this" or "audit this, don't rewrite".
- Nothing at all, in which case it uses what's already in the conversation or asks what to storify.

It uses the voice guidance you already have and keeps your facts, sources, approved wording, uncertainty and argument.

### Example prompts

- `/storify:storify Turn this product description into a 90-second partner pitch.`
- `/storify:storify --mode workshop Help me find the story for this product.`
- `/storify:storify --mode audit Does this draft have a story? Do not rewrite.`
- `/storify:storify --format email Rewrite this in my voice, keep every fact and the caveat, keep it short.`

### What it never does

- It never invents a customer, an anecdote, a result or a capability. A claim with no evidence is left out or flagged.
- It never blends current, pilot, planned and hypothetical outcomes. Each stays apart and labeled.
- It never publishes, sends, makes a paid call or starts the 4D Blog Engine.
- It never calls a draft approved. A draft comes back as DRAFT or HOLD, and the next step is yours.

### Taking a draft into 4D later

STORIFY stops at the draft. If you want that draft to go through the blog pipeline, you run the 4D Blog Engine's own command, `/blog-start`, and give it the draft. Every 4D gate then applies as it would to any other draft. STORIFY never starts 4D for you.

## One connector

You don't add a connector for STORIFY. The story canvas and the SEO research dashboard come from one connector, the SEO Research connector your organization already has. Since the switch of 2026-12-31 the shared host of STO-002 serves both from the Vercel project `moxywolf-mcp`, at the address the project had before, `seo-research-mcp-cyan.vercel.app`, which still answers. The record is `docs/evidence/storify/host-rename.md`. A client opening the story canvas is not recorded there yet. Where the canvas doesn't open, it is shown as text in the chat, and the command works the same either way.

## Version history

- **0.4.1** (2026-12-31, STO-001 criterion 7 as amended): the story canvas page's address now carries a hash of the page, `ui://storify/canvas-<h>.html`, so it changes whenever the page does and a client can't draw an older copy it kept. The fixed address `ui://storify/canvas.html` still returns the same page. No change to the page, the command, the skill or the references.
- **0.4.0** (2026-12-31, STO-001 criteria 8 and 9 as amended): the story canvas has one control each way between Workshop and Audit. `Audit this draft` shows under a draft and `Rewrite with these findings` shows on an audit. Each click sends one chat message that asks Claude for the other mode, which opens in the same canvas, and when the host refuses the message the canvas tells you to ask Claude to go on. The skill and the command say what each message asks for. An audit still never rewrites: the rewrite click is you separately asking.
- **0.3.0** (2026-12-31, STO-001 criterion 9 as amended): choosing an angle on the story canvas starts the draft. The click passes the angle to Claude and sends one chat message that asks for the draft, the card says the choice was sent, and when the host refuses the message the card tells you to ask Claude to go on. The skill and the command have Claude show the draft in the canvas and keep the chat reply to a line or two. Before this the card turned to Chosen and nothing followed.
- **0.2.1** (2026-12-31, STO-002): the One connector note names the Vercel project as it is now, `moxywolf-mcp`, after the host switch. No change to the command, the skill, the references or the canvas.
- **0.2.0** (2026-12-29, STO-001): first release in this marketplace. The candidate's command, skill, five reference files, acceptance scenarios and ten-check contract test, brought to this repository's conventions, with a `GOVERNANCE.md` in the house form, this user guide and `tests/test_storify_plugin.py`.
