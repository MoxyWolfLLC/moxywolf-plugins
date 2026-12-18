"""XE-070: the review commands' optional Archify walkthrough step, read as text.

The step is an instruction an agent runs, so this checks the instruction says what the
criteria require: where it sits, what range it draws, where the file goes, that it never
reaches the reviewer or GitHub, the not-built lines, the NOTICE credit and the version sites.
"""
import json
import unittest
from pathlib import Path

PLUGIN = Path(__file__).resolve().parents[1]
ROOT = PLUGIN.parents[1]
REVIEW = (PLUGIN / "commands" / "gstack-review.md").read_text()
PEER = (PLUGIN / "commands" / "gstack-peer-review.md").read_text()
NOT_INSTALLED = "`Walkthrough: not built (archify-pr not installed)`"
FAILED = "`Walkthrough: not built (archify-pr failed)`"


def section(text, start, end):
    return text[text.index(start):text.index(end)]


class ReviewWalkthrough(unittest.TestCase):
    def setUp(self):
        self.r = section(REVIEW, "### Step 6b: Walkthrough for the Release Owner (optional)", "### Step 7: Summary")
        self.p = section(PEER, "## Step 4b: Walkthrough for the Release Owner (optional)", "## Step 5: Report")

    def test_1_gstack_review_step_before_the_summary(self):
        self.assertLess(REVIEW.index("### Step 6: Produce Findings"), REVIEW.index("### Step 6b:"))
        self.assertIn("`archify-pr` skill", self.r)
        self.assertIn("session's skill list", self.r)
        self.assertIn("the range Step 3 reviewed (`$(git merge-base HEAD origin/main)..HEAD`", self.r)
        self.assertIn("`~/.gstack/walkthroughs/<repo>-<branch>-<short-head>.html`, outside the repository's working tree", self.r)
        self.assertIn("each `/` in the branch name becomes `-`", self.r)
        self.assertIn("a detached HEAD writes `detached`", self.r)
        summary = REVIEW[REVIEW.index("### Step 7: Summary"):]
        self.assertIn("Walkthrough: {path | not built (<reason>)}", summary)

    def test_2_peer_review_step_after_the_final_round_one_file_per_repo(self):
        self.assertIn("after the final round of the review, whatever its outcome", self.p)
        self.assertIn("only when at least one round completed", self.p)
        self.assertIn("base..head from the last completed round", self.p)
        self.assertIn("`$GSTACK_PEER_REVIEW_DIR/<review-id>/walkthrough-<index>-<repo>.html`", self.p)
        self.assertIn("zero-based position in the packet's `repos`", self.p)
        report = PEER[PEER.index("## Step 5: Report"):]
        self.assertIn("Walkthrough: {path | not built (<reason>)}  (one line per repo)", report)

    def test_3_for_the_release_owner_only(self):
        for s in (self.r, self.p):
            self.assertIn("for the Release Owner only", s)
            self.assertIn("not put in a packet, the reviewer's surface or prompt, a disposition or a release handoff", s)
            self.assertIn("not evidence for any acceptance criterion", s)
            self.assertIn("Do not run Archify's `pr attach`", s)
            self.assertIn("posts to no pull request, issue or comment and commits or pushes nothing", s)
            self.assertIn("never changes an outcome or blocks a step", s)

    def test_4_not_built_lines(self):
        for s in (self.r, self.p):
            self.assertIn(NOT_INSTALLED, s)
            self.assertIn(FAILED, s)
            self.assertIn("does not complete without error with a non-empty HTML file", s)
            self.assertIn("delete any partial file", s)
        self.assertIn("each line stands on its own", self.p)

    def test_5_notice_credits_archify_with_nothing_copied(self):
        notice = (PLUGIN / "NOTICE").read_text()
        self.assertIn("(XE-070)", notice)
        self.assertIn("github.com/tt-a1i/archify", notice)
        self.assertIn("No text or code of it is copied here.", notice)

    def test_6_version_sites_agree_and_xe_070_is_in_the_history(self):
        # XE-071: the sites must agree with each other; pinning 0.144.0 broke on the next bump
        version = json.loads((PLUGIN / ".claude-plugin" / "plugin.json").read_text())["version"]
        self.assertGreaterEqual(tuple(map(int, version.split("."))), (0, 144, 0))
        market = json.loads((ROOT / ".claude-plugin" / "marketplace.json").read_text())
        self.assertEqual([p for p in market["plugins"] if p["name"] == "gstack-execution"][0]["version"], version)
        self.assertGreaterEqual(tuple(map(int, market["version"].split("."))), (1, 230, 0))
        self.assertIn("- **0.144.0**: XE-070.", (PLUGIN / "README.md").read_text())


if __name__ == "__main__":
    unittest.main()
