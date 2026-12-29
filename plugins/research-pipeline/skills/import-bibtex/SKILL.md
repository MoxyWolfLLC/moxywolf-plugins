---
name: import-bibtex
description: >
  Full BibTeX import and abstract enrichment pipeline running entirely in Cowork. Parses
  BibTeX files, creates research libraries, enriches missing abstracts via AI Gateway/Gemini,
  deduplicates, and inserts structured citations into Supabase.
  Use this skill whenever the user says "import my BibTeX," "upload my bibliography,"
  "import this into my research library," "process this BibTeX," "add these papers,"
  "start a new research project" with an attached file, "load my references," or any request
  to import academic references from a BibTeX file into the research pipeline. Also trigger
  when a .bib file is uploaded or when the user mentions BibTeX in the context of getting
  started with the research pipeline.
version: 0.2.0
---

# Import BibTeX

Parse, enrich, deduplicate, and load a BibTeX file into the research pipeline — entirely
within Cowork.

## Prerequisites

- **Supabase MCP** — for creating libraries and inserting citations
- **Google Drive MCP** — for uploading the annotated bibliography
- **AI Gateway API key** — for calling AI Gateway (abstract enrichment via Gemini). Shares Council's `scripts/gateway_dispatch.py`, which resolves the key via `scripts/gateway_key.py` — first the `AI_GATEWAY_API_KEY` env var, then the team-shared file at `MoxyWolf Vault/_Shared Knowledge/Agents and Plugins/aigateway.env`. Requires Council v0.27.0+ installed.

## Step 1: Receive the File

The user will either:
- Upload a `.bib` file directly in the conversation
- Paste BibTeX content as text
- Reference a file path

If the file is uploaded, read it from the uploads path. If pasted, capture the full text.

## Step 2: Create or Select Library

Ask the user what to name this research project, or let them pick an existing library.

**New library:**
```sql
INSERT INTO research_libraries (name, description, metadata)
VALUES ('{name}', '{description}', '{"created_by": "dorian"}'::jsonb)
RETURNING id, name
```

**Existing library:**
```sql
SELECT id, name FROM research_libraries ORDER BY created_at DESC
```

Store the `library_id` for all subsequent operations.

## Step 3: Run the Import Script

One script parses the file, removes duplicates, fills in missing abstracts and writes the SQL and the
annotated bibliography. Don't do any of that by hand.

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/import_bibtex.py" /path/to/refs.bib \
    --library-id {library_id} --library-name "{library_name}" \
    --out "${WORKSPACE_OUTPUTS}/bibtex-{library_id}" \
    --dispatcher "${COUNCIL_PLUGIN}/scripts/gateway_dispatch.py"
```

Without a gateway key or Council, leave out `--dispatcher`: abstracts then come only from CrossRef,
OpenAlex and arXiv.

Behind a proxy (a cloud session usually is) the script looks nothing up and opens no links, and
says so in `notes`. The proxy picks the address there, so the script can't check it. Add
`--trust-proxy` when you know that proxy refuses private network addresses, or run the script on a
computer without a proxy.

An abstract is published text, or a summary of a page the script read, which starts with
`[AI-generated]`. When neither can be found it stays empty. Never write one from the title alone.

## Step 4: Insert into Supabase

Confirm with the user, then run each `insert-NNN.sql` in the output folder, in order and unchanged,
through the Supabase connector's `execute_sql`. Each returns the citation keys it wrote. Running one
again updates the same rows. It never erases an abstract, or replaces a published one with a summary.

## Step 5: Upload to Google Drive

Upload `bibliography.md` from the output folder to the user's preferred folder. Keep the link.

## Step 6: Summary Report

Present the counts in `summary.json`:

```
BibTeX Import Complete
══════════════════════

Library: {name} (ID: {library_id})
Citations inserted:      {inserted}
Repeated keys merged:    {dupes}
Entries skipped:         {skipped}
  ├─ With original abstracts:        {original}
  ├─ From CrossRef, OpenAlex, arXiv: {crossref + openalex + arxiv}
  ├─ AI summaries of a page:         {generated}
  └─ No abstract available:          {none}

Annotated Bibliography: {google_drive_link}

Next steps:
  → "Verify my citations" — run 4-layer reference validation
  → "Find more papers" — discover related literature
  → "Synthesize my research" — build thematic maps + perspective
```

## When Something Fails

- `skipped_entries` in `summary.json` lists entries with no readable citation key. Show them to the user.
- `notes` says, per citation, why an abstract is missing. A DOI "titled" something else points at another
  paper: tell the user, because the DOI is probably wrong.
- If an insert fails, report the file and the error, and go on with the rest.
