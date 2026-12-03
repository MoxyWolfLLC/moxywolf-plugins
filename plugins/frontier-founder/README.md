# frontier-founder

Tooling for **The Frontier Founder** site. The `/blog-post` command, and the seed skills for raising a round.

## `/blog-post` — convert a draft into a blog post

The Frontier Founder blog is file-based: every post is a markdown file in the FrontierFounder repo's `content/blog/`, with a hero image in `public/blog-hero/` and inline media in `public/blog-media/`. Each post carries a specific YAML frontmatter block, and the build fails if a published post references a file that was never uploaded.

`/blog-post` takes all of that off the writer's plate. Hand it a rough markdown draft — pasted, uploaded, or a file path — and it:

- Derives the post's identity: title, a kebab-case **slug**, a 150–160-char meta-description **excerpt**, category, date, author.
- Writes the frontmatter block to the blog's spec.
- Structures the post for **SEO/AEO** — direct-answer opener, At a Glance, Key Takeaways, question-style headings, and an FAQ — following the canonical AEO checklist in `4d-blog-engine`, built only from the draft's own evidence (never fabricated).
- Formats the body — headings from `##`, typographer's quotes, en-dashes not em-dashes — without rewriting the author's words.
- Embeds one **JSON-LD** `@graph` block (BlogPosting + Person + Organization + FAQPage) on the `thefrontierfounder.com` canonical; the site extracts and renders it as structured data.
- Builds the `media` array from inline references and flags any media files still to be uploaded.
- Generates a **brand-aligned abstract** hero image, 16:9, in the Frontier Founder palette.
- Saves the post to `content/blog/<slug>.md` and the hero to `public/blog-hero/<slug>.png` — post file, hero file, and the `heroImage` path all share one slug.

The draft author does not need to be working in the Frontier Founder Cowork project, or know anything about the blog's conventions. The command locates the FrontierFounder repo, supplies every convention, and leaves the post as `status: draft` for review.

## How to use

In a Cowork session with the **GitHub** root mounted, type `/blog-post` and hand it the draft:

```
/blog-post ~/Desktop/agents-and-the-org-chart.md
```

or paste the markdown after the command. Review the result, flip `status` to `published`, then commit and push — the post goes live on the next deploy.

## Requirements

- The **GitHub** root mounted in Cowork → Folders, with the FrontierFounder repo inside it.
- An image-generation tool or skill available in the session for the hero image. Without one, the command still saves the formatted post and tells you the hero is pending.

## Raising a round: the seed skills

Four skills help with the parts of a raise that don’t touch anyone outside the company. They’re copied from [Jakeschincariol/seed-skill](https://github.com/Jakeschincariol/seed-skill) (MIT) at `fde8895`. `NOTICE` says exactly what was copied, borrowed and skipped.

- `seed-terms`: reads a SAFE or a term sheet, does the dilution math and flags clauses to ask a lawyer about. Not legal advice.
- `seed-dataroom`: builds the data room index and checks it’s complete.
- `seed-coach`: rehearses the investor call.
- `seed-investors`: finds and ranks investors from public sources, SEC EDGAR among them. Its `outreach.md` is the investor outreach workflow, and every send goes through DC-004 (see below).

**Install only from this repository.** Never install the set with `/plugin marketplace add` against upstream. That follows upstream’s default branch, and upstream’s `.claude-plugin/plugin.json` declares `"skills": "./"`, so it would load every folder upstream adds later.

**The SEC identity.** `seed-investors formd` needs a User-Agent with a real name and email. It comes from `SEC_USER_AGENT` or a local `seed/config.json`. Never commit either: `seed/config.json` is gitignored here.

**Skills the copies mention that aren’t installed.** The copied skills are kept byte for byte, so they still name upstream skills. Here’s where each one’s method lives instead:

| Upstream name | Installed? | Where its method is |
|---|---|---|
| `/seed-closer` | no | `seed-investors/outreach.md` in this plugin |
| `/seed-deck` | no | `board-deck:board-deck-builder` (deck lint) |
| `/seed-plan` | no | `board-deck:board-deck-builder` (cross-file check) |
| `/seed-updates` | no | `board-deck:board-deck-builder` (investor update) |
| `/seed-market` | no | `corporate-strategy:market-entry` |
| `/seed-model` | no | skipped |
| `/seed-scout` | no | skipped |

**Sends.** An investor email, update or Calendar invite goes out only after Dorian approves the exact batch on an `AskUserQuestion` card marked `reserved:public`, and the decision is recorded with `record_decision.py --tier high-stakes`. The sender is dorianc@opencontrols.ai. A typed answer in the chat never approves a send.

**Tests.** `tests/test_seed_upstream_suites.py` runs the copied upstream suites (two of them run nothing on their own), `tests/test_raise_imports.py` keeps the copies on the standard library, and `tests/test_raise_send_guard.py` checks every send file names the gate. `scripts/compare_upstream.py <checkout>` compares each copy with upstream at the pinned commit.

## Version history

- **0.3.0** (FF-001): the seed skills. Copies seed-terms, seed-dataroom, seed-coach and seed-investors from seed-skill at `fde8895` (MIT), adds the investor outreach workflow as `seed-investors/outreach.md` behind DC-004’s `reserved:public` card, and adds `NOTICE`, the send guard, the import test and the upstream suite runner.

- **0.2.0** — SEO/AEO pass. `/blog-post` now structures every post for answer engines (At a Glance, Key Takeaways, question-style H2s, FAQ), embeds a single `@graph` JSON-LD block (BlogPosting + Person + Organization + FAQPage) on the `thefrontierfounder.com` canonical, and treats the excerpt as a 150–160-char meta description. Thresholds defer to the canonical aeo-checklist in `4d-blog-engine`.
- **0.1.0** — Initial release. `/blog-post` draft-to-post converter with brand-aligned hero generation and slug-tied file naming.
