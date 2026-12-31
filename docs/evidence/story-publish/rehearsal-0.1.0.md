# story-publish 0.1.0: rehearsal record

PUB-001 criterion 15. Written by hand on 2026-12-31. It holds no story text and no draft address.

Both runs were made in Dorian's Chrome through Claude in Chrome on 2026-12-31. For each run a Claude session was given `commands/story-publish.md` from this branch with the command's arguments, `--rehearsal` among them, and followed `skills/story-publish/SKILL.md` from its first step to its final report. That is what the command does when it is invoked. The plugin was not installed through the marketplace, which serves `main`, so the slash command itself was not typed. Dorian answered each question and each card himself.

An earlier pair of runs the same day followed the skill by hand and skipped steps. They are not the runs recorded here. They found that Substack drops text typed after a separate press of the Enter key, that Medium's import tool changes a post, and that Medium fills the canonical link field with the draft's own address. The skill was changed for each before these runs.

Run one: reached
Run two: reached

## Run one, Substack

Arguments: the test story file, `--rehearsal`, the approver's name.

- Story file: a test file titled "story-publish rehearsal, delete me", with a subtitle, one heading, one paragraph that holds an em dash and one link, a list of two items and one block quote. No image. Its SHA-256 was taken before the draft and before the card, and was equal.
- Preflight: Chrome answered. Substack was signed in.
- Publications: the account can post to two. The run asked which. Dorian chose Dorian Cougias.
- Duplicate check: one earlier rehearsal draft with the title, no published post. The run stopped and asked. Dorian chose a new draft.
- Draft: typed in one pass.
- Read-back, first: 1 word difference, the link. Substack kept the typed Markdown link as plain characters. No other difference.
- One correction: the link's words were selected and linked through the editor's link box.
- Read-back, second: 0 word differences, 0 format differences. The link's address was equal.
- Email question: asked with no default. Dorian answered web only. The run set it on the draft and read it back on a second opening of the settings, with no load of the page between.
- Audience: Substack showed paid subscribers only, the publication's own default. The run did not change it and the card showed it.
- Recorder: checked before the card.
- Card: two answers, stop and stop with a note. Dorian answered Stop. Recorded as stopped and shared.
- Publish controls clicked: none. The settings screen was opened with Continue and closed with Cancel.
- Final report: five lines, the first `rehearsal: nothing published`.

## Run two, Medium

Arguments: the same test story file, `--rehearsal`, the approver's name, and the address of his public post "Designing Your System—Not Just Your Day" as the canonical link.

- The post: in the publication he chose in run one. Substack's list of published posts, filtered by the audience Everyone, holds it. The live page showed no paywall notice to the signed-in owner.
- Preflight: Medium was signed in.
- Duplicate check: one earlier rehearsal draft with the title. The run stopped and asked. Dorian chose a new draft.
- Draft: typed in one pass. The subtitle, the heading and the quote were made with Medium's own keys. The link was made through the bar over the selection, after Cmd+K did nothing.
- Read-back: 0 word differences, 0 format differences. The em dash was kept. The link's address, read from inside Medium's redirect wrapper, was equal.
- Canonical link: the box was ticked, the field cleared, the address typed and saved. Read back after a reload of the settings: equal on the first save. No correction.
- Tags: asked. Dorian chose one, Writing. Set under Reader Interests and read back after a reload.
- Medium's email setting: not read. It is behind Medium's Publish button, which a rehearsal does not click. The card said so.
- Card: two answers. It showed the canonical link as saved and the tag. Dorian answered Stop. Recorded as stopped and shared.
- Publish controls clicked: none.
- Final report: five lines, the first `rehearsal: nothing published`.

## A check after the runs

Review round two asked what the skill does with a paid default. On run one's draft, after its card, the audience was set to Everyone on the settings screen and the screen closed with Cancel. After the page loaded again the audience was still Everyone, and Substack had ticked the email box again. So the audience stays on a draft and the email choice does not. `SKILL.md` now sets Everyone on a new draft before the card, and sets the email choice again just before the publish. No card was shown for this check and nothing was published. Run one's draft is left with the audience Everyone.

## What the runs changed in the skill

Each line is a thing the runs found and `SKILL.md` now says: how a story file marks its title and subtitle; how to make a link in each editor; where Substack keeps the email and audience settings, and that a publication's default audience can be paid; that every question to the writer carries the `reserved:public` mark, not only the card; how to read a published post's audience without opening its editor; that Medium wraps a link's address; where Medium keeps tags; that Medium's email setting is not read in a rehearsal.

## Not exercised

An image. A story of full length. A publish on either platform, and so the live address, the confirmation, the second read after an approval, Medium's email setting and the published page's canonical link. The edit first answer. A signed-out platform. A proof, since a rehearsal takes its place.

## Left behind

Five unpublished drafts are left for Dorian to delete: two Substack rehearsal drafts, two Medium rehearsal drafts, and the Medium draft the import attempt made.

## Gate log

Four rows, all `stopped`, in `MoxyWolfLLC/Projects` at `_gate-log/gate-decisions.jsonl`, pushed on 2026-12-31. Two are from the earlier by-hand runs, with an approximate card time. Two are from the runs recorded here, with the time each card was shown.
