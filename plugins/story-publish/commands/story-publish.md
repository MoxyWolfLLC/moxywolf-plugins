---
description: Publish a finished story to Substack, then import it to Medium, through your own Chrome. Each publish waits for your approval on a card.
argument-hint: "<story file> <proof folder> [--approver \"Full Name\"] [--substack-url <address of the live post>] [--rehearsal]"
---

# story-publish

Read `skills/story-publish/SKILL.md` and follow it. Interpret $ARGUMENTS as the story file, the proof folder, the approver's name, an optional address of a live Substack post, and the optional `--rehearsal`. Ask for the story file, the proof folder or the approver's name when one is missing.

The proof is one of two things: the folder of a 4D Blog Engine piece that passed its Release Owner Gate, or a folder that holds a STORIFY draft, its evidence ledger and a STORIFY Audit report with the audited draft in it.

The rules this command keeps:

- It stores no Substack or Medium cookie, token or password. The app token for the gate log push is made by the existing script and is never read or printed.
- It will not sign in for you and it leaves a human check alone. If a platform is signed out, it stops and asks you to sign in.
- It will not schedule a post.
- It will not edit, delete or unpublish a published post. Correcting its own draft once, before you approve, is not such an edit.
- It posts no Substack Notes.
- It publishes to no platform other than Substack and Medium.
- It does not publish to a Medium publication. Your story goes on your own Medium profile.
- It leaves the story's words as they are.
- It publishes no story without its proof. A rehearsal needs no proof and publishes nothing.
- It does not start STORIFY or the 4D Blog Engine.

Only your answer on the approval card publishes. A typed "yes" in the chat does not.
