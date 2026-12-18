---
description: Analyze a GitHub repo for health, quality, and stack conformance
argument-hint: <github-url> [--quick]
---

Analyze the GitHub repository at $1 and produce a structured health report.

## Steps

1. Parse the repo URL from `$ARGUMENTS`. Extract the owner and repo name. If `--quick` is present, set analysis depth to `quick`; otherwise use `deep`.

2. Read the skill file at `${CLAUDE_PLUGIN_ROOT}/skills/github-repo-analyzer/SKILL.md` to load the full analysis workflow and report structure.

3. Gather the repo data directly. Pick one of two paths:

   **Path A — Local clone (preferred for `deep` analysis):**

   ```bash
   WORK=$(mktemp -d)
   cd "$WORK"
   gh repo clone "${OWNER}/${REPO}"
   cd "${REPO}"
   ```

   Then walk the working tree with `Glob` and `Read` against the cloned path to inspect package manifests, configs, code samples, and docs.

   **Path B — REST API (good for `quick` analysis or when cloning isn't possible):**

   - Native GitHub MCP `list_branches` for branch inventory.
   - `gh api "/repos/${OWNER}/${REPO}"` for repo metadata.
   - `gh api "/repos/${OWNER}/${REPO}/git/trees/${DEFAULT_BRANCH}?recursive=1"` for the full file tree.
   - `gh api "/repos/${OWNER}/${REPO}/contents/${PATH}"` for individual file content (returns base64; decode with `jq -r .content | base64 -d`).
   - `gh api "/repos/${OWNER}/${REPO}/contributors"` for contributor patterns.

   Use `quick` mode when `--quick` is set: only inspect root-level files (package.json, README, top-level configs) and skip recursive tree walks.

3b. **graphify enrichment (run-first, Step 0).** Before the tree walk, generate the graph per the skill's "Structural enrichment — graphify knowledge graph (run-first)" protocol: install the `graphifyy` CLI if needed, then extract to `<clone>/graphify-out` — keyed path (`graphify extract <clone> --backend <auto>` + `graphify label`) when an LLM key is available, else the keyless code-only path (`graphify extract <code-scope> --no-cluster` + `graphify cluster-only <code-scope> --no-label`). Then parse `graph.json` and use its god nodes, communities, import cycles, and isolated nodes to ground the Architecture and Technical Debt sections. Skip only on `--skip-graphify`, `--quick`, or when a usable graph already exists (or a `--graphify-graph <path>` argument is supplied). If graphify can't be produced, fall back to the tree walk and note it — never block. Weight the graph by repo type: strong signal for code-heavy repos, weak hint for markdown/config-heavy ones.

4. Read the approved tech stack from `${CLAUDE_PLUGIN_ROOT}/skills/github-repo-analyzer/references/tech-stack.md`.

5. Compare detected technologies against the approved stack. For each layer (Frontend, Backend, Database, Hosting, etc.), mark technologies as:
   - **Match** — technology is on the approved list
   - **Deviation** — technology serves a similar purpose but differs from the approved choice
   - **Missing** — expected technology from the stack is absent
   - **Addition** — technology not in the approved stack (flag for review)

5b. **Claude Code automation (optional).** Skip this step in `--quick` mode: the report carries the line `Claude Code automation: not checked (quick mode)`. Skip it in path B (no local clone): the line is `Claude Code automation: not checked (no local clone)`. If both apply, use the quick-mode line. Otherwise, if the skill `claude-code-setup:claude-automation-recommender` is in the session's skill list, run it read-only on the clone. Then remove everything the repository already has: its `.claude/` folder, `CLAUDE.md`, hooks, plugins and MCP configuration. Keep only the recommended hooks, skills, subagents, plugins and MCP servers that are not there yet. If the skill is not in the list, the line is `Claude Code automation: not checked (claude-code-setup plugin not installed)`. If the skill fails, the line is `Claude Code automation: not checked (recommender failed)`. None of these blocks the analysis. Do not copy that plugin's text into the report.

5c. **Architecture diagram (optional).** Skip this step in `--quick` mode: the report's Architecture section carries the line `Architecture diagram: not drawn (quick mode)`. Skip it in path B (no local clone): the line is `Architecture diagram: not drawn (no local clone)`. If both apply, use the quick-mode line. Otherwise, if the `archify` skill (tt-a1i/archify; listed as `archify` or `archify:archify`) is in the session's skill list, run it on the clone and ask for one native architecture diagram traced from the code, not its Code Analysis mode. Save the HTML it delivers as `{repo-name}-architecture.html` beside the health report, and the Architecture section carries `Architecture diagram: {repo-name}-architecture.html`. If the skill is not in the list, the line is `Architecture diagram: not drawn (archify not installed)`. If it runs and no HTML file results, the line is `Architecture diagram: not drawn (archify failed)`. None of these blocks the analysis. Do not copy Archify's text into the report.

6. Compile the full health report as Markdown covering all sections defined in the skill (Repository Overview, Architecture, Tech Stack Inventory, Stack Conformance, Code Quality, Dependency Health, Contributor Health, Documentation, Security Posture, Tech Debt, Claude Code Automation, Recommendations).

7. Save the report as a `.md` file named `{repo-name}-health-report.md` and provide it to the user, with `{repo-name}-architecture.html` when step 5c drew one.
