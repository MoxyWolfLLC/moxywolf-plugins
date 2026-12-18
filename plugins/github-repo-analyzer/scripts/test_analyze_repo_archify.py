"""XE-069: /analyze-repo's optional Archify architecture diagram step, read as text.

The step is an instruction an agent runs, so this checks the instruction says what the
criteria require: when it runs, the four not-drawn lines, the file it saves, the report
structure, the NOTICE credit and the version sites.
"""
import json
import unittest
from pathlib import Path

PLUGIN = Path(__file__).resolve().parents[1]
ROOT = PLUGIN.parents[1]
CMD = (PLUGIN / "commands" / "analyze-repo.md").read_text()
SKILL = (PLUGIN / "skills" / "github-repo-analyzer" / "SKILL.md").read_text()
LINES = ["Architecture diagram: not drawn (quick mode)",
         "Architecture diagram: not drawn (no local clone)",
         "Architecture diagram: not drawn (archify not installed)",
         "Architecture diagram: not drawn (archify failed)"]


def step(text, label):
    start = text.index(label)
    nxt = text.find("\n\n", start)
    return text[start:nxt if nxt != -1 else len(text)]


class ArchifyStep(unittest.TestCase):
    def test_1_step_after_5b_runs_archify_and_saves_beside_the_report(self):
        s = step(CMD, "5c. **Architecture diagram (optional).**")
        self.assertLess(CMD.index("5b. "), CMD.index("5c. "))
        self.assertLess(CMD.index("5c. "), CMD.index("\n6. "))
        self.assertIn("`archify` skill", s)
        self.assertIn("session's skill list", s)
        self.assertIn("native architecture diagram", s)
        self.assertIn("not its Code Analysis mode", s)
        self.assertIn("`{repo-name}-architecture.html` beside the health report", s)
        self.assertIn("`{repo-name}-architecture.html` when step 5c drew one", step(CMD, "7. Save the report"))

    def test_2_and_3_every_not_drawn_line_and_none_blocks(self):
        s = step(CMD, "5c. **Architecture diagram (optional).**")
        for line in LINES:
            self.assertIn(f"`{line}`", s)
        self.assertIn("If both apply, use the quick-mode line.", s)
        self.assertIn("None of these blocks the analysis.", s)

    def test_4_report_structure_names_the_diagram_line(self):
        arch = step(SKILL, "- **Architecture & Structure**").split("\n- **Tech Stack Inventory**")[0]
        self.assertIn("`Architecture diagram: {repo-name}-architecture.html`", arch)
        for reason in ("quick mode", "no local clone", "archify not installed", "archify failed"):
            self.assertIn(reason, arch)

    def test_5_notice_credits_archify_with_nothing_copied(self):
        notice = (PLUGIN / "NOTICE").read_text()
        self.assertIn("github.com/tt-a1i/archify", notice)
        self.assertIn("Apache License 2.0", notice)
        self.assertIn("No text or code of it is copied here.", notice)

    def test_6_version_sites_agree_and_xe_069_is_in_the_changelog(self):
        # XE-071: the sites must agree with each other; pinning 0.15.0 broke on the next bump
        version = json.loads((PLUGIN / ".claude-plugin" / "plugin.json").read_text())["version"]
        self.assertGreaterEqual(tuple(map(int, version.split("."))), (0, 15, 0))
        market = json.loads((ROOT / ".claude-plugin" / "marketplace.json").read_text())
        entry = [p for p in market["plugins"] if p["name"] == "github-repo-analyzer"][0]
        self.assertEqual(entry["version"], version)
        self.assertIn("- **0.15.0**: XE-069.", (PLUGIN / "README.md").read_text())


if __name__ == "__main__":
    unittest.main()
