# story-publish

Publishes a finished story to Substack, then to Medium. It works in your own Chrome, where you're already signed in, and it publishes only when you approve on a card.

Substack gets the original. Medium gets the same story, typed into Medium's editor, with its canonical link set to the Substack post. That tells search engines which one to prefer. It's a signal, not a guarantee.

## Why the browser

Two facts, both read 2026-12-31:

- **Medium:** its help center says it issues no new integration tokens and allows no new integrations. Its API documentation says the API is no longer supported.
- **Substack:** its official APIs read profiles, posts and statistics. Nothing official writes a post.

The libraries that do write to Substack use your session cookie against internal endpoints. This plugin stores no Substack or Medium credential.

It doesn't use Medium's import tool either. In a rehearsal on 2026-12-31 the import dropped a real post's subtitle, headings and several lists.

## What you need

- Claude in Chrome, connected. Setup: https://claude.ai/chrome
- To be signed in to Substack and Medium in that Chrome.
- A finished story in a Markdown file, with a title.
- The story's proof. See the next section.

## The proof it needs

A story with no proof is refused. Proof is one of two things.

**A 4D Blog Engine piece.** Give the piece's folder. The piece passed its Release Owner Gate, and the plugin publishes the draft 4D staged at the sign-off.

**A STORIFY story.** Give a folder that holds three files: the draft, its evidence ledger, and a STORIFY Audit report. The Audit report must hold the full text of the draft it audited, so the plugin can tell the Audit is of this draft. STORIFY's Audit doesn't add that by itself. Ask for it like this:

```
/storify:storify --mode audit <your draft file>
Save the audit report as a file, with the full audited draft under its own heading, and save the evidence ledger as a file beside it.
```

A story or image built from a session transcript is refused. That material has its own publish gate.

## Running it

```
/story-publish:story-publish <story file> <proof folder> --approver "Your Full Name"
```

To run the Medium part alone for a post that's already live on your Substack:

```
/story-publish:story-publish <story file> <proof folder> --approver "Your Full Name" --substack-url <address>
```

## The two approval cards

1. **Substack.** The plugin makes a draft, reads it back against your story, and asks you to add any local images by hand. It asks whether subscribers get an email, with no default. Then it shows an approval card with the publication, the audience, the email setting, any format differences and the proof. Your answer on that card is the only thing that publishes. A typed "yes" in the chat doesn't.
2. **Medium.** After the Substack post is live, the plugin types the story into a new Medium draft, reads it back, sets the canonical link to your Substack post, asks for up to five tags, and shows a second approval card with the saved canonical link and Medium's own email setting. Approving Substack doesn't approve Medium.

After you approve, the plugin reads the draft again. If a word changed, it stops. If a setting or an image changed, it shows a new card.

It ends with four lines: `Substack:`, `Medium:`, `canonical:` and `gate log:`, then anything you still have to do by hand.

## When something isn't right

- **Signed out:** the plugin stops and asks you to sign in. It never types a password or a code, and it leaves a human check alone.
- **Same title already there:** it stops and asks.
- **Medium needs a post everyone can read.** For a post only paid subscribers can read, it skips Medium and says why.
- **The gate log can't be reached:** the card tells you before you answer. The publish still follows your answer, and the final report prints the row for you to add by hand.
- **It can't confirm a publish:** it reports `unconfirmed` and never clicks publish twice.

## What it never does

It doesn't schedule. It doesn't edit, delete or unpublish a published post. It doesn't post Substack Notes, publish to a Medium publication, or publish anywhere else. It doesn't change your story's words, verify its claims, or start STORIFY or the 4D Blog Engine.

## Rehearsal

`--rehearsal` tries the steps and publishes nothing. It needs no proof. The card has only stop answers, and the report starts with `rehearsal: nothing published`.

## Version history

- **0.1.0** (2026-12-31, PUB-001): first release. One command and one skill, a `GOVERNANCE.md` in the house form, this user guide and `tests/test_story_publish_plugin.py`.
