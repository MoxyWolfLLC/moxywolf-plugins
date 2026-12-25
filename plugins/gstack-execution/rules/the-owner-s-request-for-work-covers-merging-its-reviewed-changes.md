---
type: "Rule"
title: "The owner's request for work covers merging its reviewed changes"
x-moxywolf-applies-to: ["merge", "ask-owner"]
x-moxywolf-outcome: "check"
x-moxywolf-unneeded-when: "every merge happens by itself when the review and the checks pass"
x-moxywolf-terms: ["GA-015", "request on record"]
x-moxywolf-source: "paraphrased, because this file is public: the owner decided that asking for a piece of work also covers finishing it, in every project: deletions, workflow files, changes with no coverage report and database migrations, each only after a clean review and passing tests. Erased data, payments, access, an app's production deployment and a protected file's approval stay theirs (2026-12-24); their words are in the private approval log, `_gate-log/gate-decisions.jsonl` in the Projects repository, scope `standing:request-covers-merge`"
x-moxywolf-prose-home: "`plugins/gstack-execution/commands/gstack-build.md` (Step 6, GA-015)"
x-moxywolf-check: "`plugins/gstack-execution/scripts/peer_review.py release` (`goal_guard.request_authority`, GA-015): the request must be on record for the pull request; a merge that skips `release`, or a repository or tool without this plugin, is not covered"
x-moxywolf-status: "enforced"
---
