# leadfeeder — Governance

This plugin conforms to the MoxyWolf AI Governance Manifesto; see [../../PLUGIN-CONFORMANCE-AND-MIGRATION-PLAN.md](../../PLUGIN-CONFORMANCE-AND-MIGRATION-PLAN.md) and its five tests.

The skills are Leadfeeder's own, copied unchanged (see [README.md](README.md)), so the gates below are the ones upstream wrote into each skill. Two things can change something outside the conversation. `add-to-pipeline` writes tags and list memberships in Leadfeeder, and only after it shows the exact writes and gets a yes. Four skills can spend Leadfeeder credits, on a read Leadfeeder marks credit-consuming or, in `find-my-buyer`, a contact-data job. Each one says so first and goes on only after a yes. The named human who answers the confirm owns the write or the spend. No skill here sends a message or writes to a CRM.

| Skill/Command | risk_tier | note |
|---|---|---|
| skill: `a-getting-started` | read-only | Free readiness check; starts no enrichment job |
| skill: `add-to-pipeline` | side-effectful-gated | Writes tags and lists in Leadfeeder only, after showing the exact writes and getting a yes |
| skill: `daily-visitor-brief` | side-effectful-gated | Reads recent visits; its credit-consuming reads run only after one go-ahead; starts no enrichment job |
| skill: `find-my-buyer` | side-effectful-gated | The contact shortlist is free; a contact-data job runs only after the Cost Guard estimate and a yes |
| skill: `outreach-companion` | side-effectful-gated | Writes talking points and never sends; its credit-consuming reads run only after a yes; starts no enrichment job |
| skill: `visitor-company-brief` | side-effectful-gated | Reads one organization's visits; its credit-consuming reads run only after a yes |
