# GO-002.6: the goal sandbox, built by goal_checks.ensure_image() from this file alone (an empty context) and
# named by this file's hash, so any change here is a new image name. A changed line is a change Dorian approves.
# The base: Playwright 1.64.1 on Ubuntu noble (Python 3.12, Node 24, corepack, browsers in /ms-playwright),
# pinned by digest. Added (amended 2026-10-25): PostgreSQL 16 with its contrib extensions (pg_trgm), at one
# pinned package version, on PATH, so a goal test can start its own throwaway database as the sandbox user.
# Added (amended 2026-11-25, Dorian 16:15 PT "ask codex", Codex: "(a). Approve the sandbox repair through the plugin's own PR
# process."): python3-pytest at one pinned package version, so a goal test may run pytest inside the sandbox
# (goal walkthrough-questions--s1b's controls test did and found "No module named pytest"). apt, not pip: the base
# image has no pip and the sandbox has no network, so the package is the only route that stays pinned and offline.
# Added (amended 2026-12-21, Dorian 12:53 PT "Open the narrowly scoped PR in moxywolf-plugins ... Add Deno 2.9.0,
# matching the tested Mac version, using an official artifact pinned by checksum or image digest."): the deno binary
# from the official denoland/deno:bin-2.9.0 image, pinned by its multi-arch index digest, copied to /usr/local/bin, so
# a goal test can run a candidate in Deno (goal ontology-engine-first-slice-2's packed-tarball test needs it). Nothing
# else changes: same base, same packages, and the sandbox flags stay in goal_checks.sandbox_cmd().
# ponytail: each pin fails the build when Ubuntu retires that version; the fix is a one-line version bump.
FROM mcr.microsoft.com/playwright:v1.64.1-noble@sha256:47b510dd9230bf0b9bfc9b20102241e577ea7a99334ab4c3ca19f19770e9b8ea
RUN apt-get update \
 && apt-get install -y --no-install-recommends postgresql-16=16.16-0ubuntu0.24.04.1 python3-pytest=7.4.4-1 \
 && rm -rf /var/lib/apt/lists/*
COPY --from=denoland/deno:bin-2.9.0@sha256:470855c46f1f0670a89b6d1d14c51ddf16eb894341c5a2c806b2a95743278b82 /deno /usr/local/bin/deno
ENV PATH=/usr/lib/postgresql/16/bin:$PATH
