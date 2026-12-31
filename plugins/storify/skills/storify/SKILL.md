---
name: storify
description: Use when the writer explicitly asks for STORIFY, to storify an idea, or to revise a story using the six-beat customer-centered framework. Applies to brand narratives, pitches, posts, articles, emails, presentations, scripts, and thought leadership.
---

# STORIFY: the standalone narrative command

Inspiration: Chris Hewitt's public STORIFY teaching. This is MoxyWolf's independently written workflow, not an official Hewitt product. Read [the source register](../../references/sources.md) and [wider public teaching audit](../../references/public-teaching-audit.md) for attribution.

This is a narrative design and editing command. There is no 4D dependency, no blog initialization, no mandatory discourse sweep, no council round, no 100-point release score, no site changes, no publication or external contact. Use available source material and the user's existing voice guidance if explicitly applicable. Never require a voice interview when adequate guidance already exists.

## 1. Locate the job

Identify the source(s), intended reader, purpose, desired format and length, voice, and whether the piece is new or a rewrite. Use the requested or inferred format; ask at most one focused question when missing information changes the intended audience, claim, or action. If the writer wants a quick draft, make a reasonable labeled assumption and proceed. If information is essential to a factual assertion, remove it, state uncertainty, or ask.

- **Quick (default):** construct the canvas silently, draft, audit briefly, then return the clean copy. Include a short note outside it only for an important assumption or missing substantiation.
- **Workshop:** show the canvas and two or three different narrative angles; get the writer's selection, then draft. Only ask for genuinely unresolved judgments.
- **Audit:** preserve the input as-is, show the six beats found/missing with exact short excerpts from the writer's own draft, list evidence gaps and concrete edits. Do not rewrite unless requested.

The user can choose a mode by ordinary language. An existing draft is not permission to change its thesis or commitments.

### What holds in every mode

- **The canvas.** In Workshop and Audit, when the session lists the `open_story_canvas` tool, call it to open the story canvas. When the session doesn't list it, show the same canvas as text in the chat. Quick never opens it.
- **Quick.** Quick is the default mode and asks at most one question, only when the answer is essential.
- **Workshop.** Show the canvas, the competing angles and the evidence gaps before you draft, and draft once the writer has chosen.
- **A chosen angle.** On the open canvas the writer chooses an angle with a click. The choice reaches you as a message that names the chosen angle, and the model context can hold it as the chosen angle. When either is there, write the draft and show it by calling `open_story_canvas` again with the same story plus `draft` and `status`, so the draft appears in the canvas. Keep the chat reply to a line or two and don't repeat the draft as text. When the canvas was shown as text, the writer names the angle in the chat and the draft comes back in the chat.
- **Audit.** Assess the draft and leave it unchanged. Don't rewrite unless the writer separately asks for a rewrite.
- **From one mode to the other.** The open canvas has one control each way. When a message asks to audit the draft the canvas shows, call `open_story_canvas` in audit mode with that draft, unchanged, as the audit's source excerpt and one finding per beat, and don't rewrite it. When a message asks for a rewrite that uses the audit's findings, that click is the writer separately asking: write the new draft and show it with a workshop call that carries `draft` and `status`. Keep the chat reply to a line or two either way.
- **Nothing invented.** Never invent a customer, an anecdote, a result or a capability.
- **Evidence labels.** Keep current, pilot, planned and hypothetical outcomes apart, each labeled as what it is.
- **Drafts only.** Don't publish, don't send, don't make a paid call and don't start the 4D Blog Engine.

## 2. Build the six-beat canvas

Complete [story-canvas.md](../../references/story-canvas.md) as private working structure; it is a planning tool, not mandatory visible headings.

| Beat | Question to answer | Required discipline |
|---|---|---|
| **S / Someone** | Who experiences the story, wants something, and can make a choice? | One real or explicitly hypothetical person/role. State their mission as a concrete objective and the intended audience; the reader or beneficiary is the protagonist in a customer story. |
| **T / Tension** | What unresolved need or conflicting desire is felt before help arrives? | Ground the feeling in an observed behavior or circumstance, not invented inner thoughts. |
| **O / Obstacle** | What force actually prevents that person from getting what they need? | Name the mechanism, not simply a symptom. A villain can be friction, uncertainty, an outdated process, or a constraint. Quantify only where evidence supports it. |
| **R / Risk** | What can be lost or what stays broken if nothing changes? | Distinguish actual loss, exposure, estimate, and hypothetical scenario. Show inputs, time window and units for arithmetic; no made-up urgency or threat. |
| **I / Intervention** | What deliberate action changes the situation, and why is the guide credible? | Brand-as-guide for commercial stories. Translate a relevant mechanism into its effect; substantiate proof and limits. Where the mechanism spans a process, describe the actual journey: actor, action, evidence or state change at each meaningful step. Three steps are a useful shape, not a forced count. For editorial stories, the intervention can be an insight, practice, or decision without any product. |
| **FY / Future You** | What looks or feels different for the same person after the action? | Close with an observable transformed situation and, where it fits, one natural next step. When relevant, name the higher purpose beyond this individual result. A hoped-for outcome is conditional, not evidence. An unsuccessful outcome can be an honest lesson. |

Use S → T → O → R → I → FY as the causal logic. For marketing, let the reader recognize the problem before a sales proposition enters. A brand name in required metadata, a factual title, a direct technical answer, or the subject of a true origin story is not the same thing as making the brand the hero. If a format needs the answer first, give the answer first and keep the narrative arc behind it.

### Select tools from the field guide
Use [techniques.md](../../references/techniques.md) for conditional refinements, not a second mandatory workflow. For a simple draft, choose only the one or two that improve it and keep the canvas internal. For a workshop or audit, expose the relevant worksheet and evidence. The six STORIFY beats are unchanged; the Hollywood lens makes mission, journey and higher purpose explicit within them.

| Observable brief | Tool to use |
|---|---|
| Missing human story or firsthand buyer language | Human-source discovery; draft a labeled scenario if needed |
| Founder, customer case, pivot, vision, honest failure, human-interest story | Seven plot options and reading order; select one that fits real facts |
| Presentation, demo narrative, investment pitch | Journey, outcome-first option, spoken-versus-slide structure |
| Technical idea or an abstract description | Metaphor and literal-boundary test; answer technical questions directly |
| Company promise or claim of delivery | Sound-off proof |
| Positioning, homepage, tagline, category distinction | Buyer-language and competitor-swap tests; optional tagline workshop |
| Profile, founder communication, professional voice | Personal-story route |
| Movement or multi-channel narrative | North Star alignment, Fight/Believe/Join |
| Campaign or experiment | Outcome measurement; no launch |

### Find the obstacle
Ask: What is the person trying not to lose? What is in the way? What observable detail makes that obstacle specific? Prefer a real artifact or behavior (unassigned rows, unresolved tickets, duplicated evidence). Never round out a vivid story with a made-up count, name, quote, clock time, diagnosis or loss. Do not villainize individuals, competitors, or people as a shortcut.

### Make it concrete
Pick one pivotal scene the intended reader could recognize. Use sensory or operational details only from evidence or in a clearly labeled hypothetical. Abstract explanation is allowed where clarity needs it. Use a pattern interrupt only if it is true, relevant and immediately paid off by the piece. Do not exaggerate loss. An aspiration, reassurance, or discovery can create tension without fear.

### Reframe before redesign

If a commercial brief says sales are weak, the offer sounds generic, or the writer asks to storify a product, first test the story around the same product. Do not assume that a product change is needed or that better messaging alone fixes demand. Identify the existing capability and its limits, then connect it to a customer's specific job, obstacle, credible intervention and changed moment. Compare a feature-led formulation with a customer-led version using identical verified facts. In Quick mode do this privately and return the stronger version; in Workshop or Audit show the contrasting versions when helpful. If the evidence points to a real product, pricing, trust, availability or delivery gap, flag it separately; do not conceal the defect or promise a sales lift. This is our operational adaptation of Hewitt's ninth reel headline and caption, not a verbatim transcript or measured conversion claim.

### Choose the plot
For a customer problem story, keep the customer central and the product late. For an origin story, the founder can be the subject when the reader's relevance is established and the facts are sourced. For an investor pitch, show the practitioner as product-story hero, then make the investment decision and relevant proof explicit. For a technical explanation, keep the answer, limits and accurate terminology foremost. For a movement, define the shared problem, positive belief, and voluntary concrete way to participate. For a story spine test, reconstruct routine → disruption → causal actions → result → changed normal. Do not confuse narrative order with proof of causation.

## 3. Draft and check

Write in the target writer's voice, not Hewitt's imitation. Favor a clear opener, strong nouns and verbs, one idea per paragraph, and natural cadence; honor the user's punctuation, spelling, jargon and source preferences. An imitative voice is not required to use a framework. Use the story spine only where it improves readability; no visible S/T/O labels in copy unless requested.

- Keep an evidence ledger for factual claims, evidence pointers, scope and freshness. Use primary sources when available. Mark unsupported claims as unresolved in the editor's note or omit them from clean copy. Do not infer customer emotions, quotes, case histories or commercial outcomes.
- Separate actual results from modeling, illustrative scenario, target, aspiration, roadmap or uncertain inference. If a calculation is used, independently check period and units. A hypothetical may illustrate a mechanism only if the reader can tell it is hypothetical at the point of use.
- In a rewrite, compare with the original. Preserve the author's central argument, qualifications, exact facts and approved wording unless asked to change them. Do not remove key evidence to hit a word count. Do not alter quotes. Use tracked or side-by-side changes if requested.
- Avoid repetitive mechanical patterns: no rigid pronoun ratio, forced number, repeated villain line, contrived scene in every paragraph, mandatory fear hook, or binary call to action when inappropriate. Drafts should read like the writer, not a form.
- Read the draft aloud mentally. If a generic introductory sentence delays the point, test the version without it. For audience-facing brand prose, check the opener, proof and competitor-swap diagnostic as relevant. Never force a marketing device into a direct technical answer. Tighten vague adjectives and filler. Check the six beats for coherence and ensure that the mechanism actually addresses the obstacle. Use only an action appropriate to the medium (think differently, check one thing, decide, inquire, participate). No false scarcity or implied guarantees.
- Never auto-send, post, publish, purchase, deploy, modify external systems, install plugins, or sign a human review. Explicit later authorization is separate from this command.

## 4. Deliver

Return the requested artifact first. A short note can report **DRAFT** (ready for writer review) or **HOLD** (a material factual or ethical blocker prevents faithful completion); never call it release-approved. For HOLD, still provide a safe partial draft if possible, and list the one or two decisive missing facts.

If workshop/audit mode or the user asks, return the canvas, evidence ledger and diagnostic checklist separately. If files are requested, create only in the designated project or scratch output location; never overwrite a source draft silently. A human may take this draft into 4D Blog Engine later, but do not start that workflow on their behalf.

See [worked example](../../references/worked-example.md) and [acceptance scenarios](../../tests/acceptance-scenarios.md).
