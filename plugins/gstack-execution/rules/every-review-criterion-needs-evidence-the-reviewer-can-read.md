---
type: "Rule"
title: "Every review criterion needs evidence the reviewer can read"
x-moxywolf-applies-to: ["open-review"]
x-moxywolf-outcome: "check"
x-moxywolf-unneeded-when: "reviewers can read the places a criterion names"
x-moxywolf-source: "\"before opening a gstack review, check each criterion against what's in the review surface; a criterion about a PR, merge, deploy or file outside the repo gets an in-repo artifact plus a test, or goes into `exclusions` as builder-verified wi\" (2026-09-25)"
x-moxywolf-prose-home: "`_shared-memory/feedback_review_packet_evidence_in_surface.md`"
x-moxywolf-check: "`plugins/gstack-execution/scripts/peer_review.py` (a criterion about a place outside the repository needs evidence in the packet), held by `test_off_repo_criterion.py`"
x-moxywolf-status: "enforced"
---
