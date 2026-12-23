"""SM-017: Claude and Codex read one shared rules file.

ponytail: text checks. They prove the files and the step are there, not that a session obeys them.
"""
import re
import unittest
from pathlib import Path

PLUGIN = Path(__file__).resolve().parents[1]
REPO = PLUGIN.parents[1]
TEMPLATES = [PLUGIN / "references/repo-agents.md", PLUGIN / "references/workspace-agents.md"]


class SharedRulesFiles(unittest.TestCase):
    def test_this_repository_has_the_pair(self):
        self.assertEqual((REPO / "CLAUDE.md").read_text(encoding="utf-8").strip(), "@AGENTS.md")
        self.assertIn("## Team rules", (REPO / "AGENTS.md").read_text(encoding="utf-8"))

    def test_the_root_file_names_only_paths_that_exist(self):
        own = (REPO / "AGENTS.md").read_text(encoding="utf-8").split("## Team rules\n", 1)[0]
        paths = re.findall(r"(?m)^- `([^`]+)`: ", own.split("## Read first\n", 1)[1].split("\n## ", 1)[0])
        paths += [w for code in re.findall(r"`([^`]+)`", own) for w in code.split() if "/" in w]
        self.assertGreaterEqual(len(paths), 6)
        for rel in paths:
            with self.subTest(path=rel):
                self.assertTrue((REPO / rel).exists())

    def test_every_path_into_this_repository_exists(self):
        examined = 0
        for f in [REPO / "AGENTS.md", *TEMPLATES]:
            for rel in re.findall(r"`(?:\.\./\.\./)?moxywolf-plugins/([^`]+)`", f.read_text(encoding="utf-8")):
                examined += 1
                with self.subTest(file=f.name, path=rel):
                    self.assertTrue((REPO / rel).is_file())
        self.assertGreaterEqual(examined, 3)

    def test_the_repo_template_and_this_repository_share_the_team_rules(self):
        def team(p):
            return p.read_text(encoding="utf-8").split("## Team rules\n", 1)[1]
        self.assertEqual(team(REPO / "AGENTS.md"), team(TEMPLATES[0]))

    def test_the_setup_step_covers_each_case_before_the_stub(self):
        skill = (PLUGIN / "skills/project-init/SKILL.md").read_text(encoding="utf-8")
        step = skill[skill.index("### Step 3.4:"):skill.index("### Step 3.5:")]
        for part in ["references/workspace-agents.md`, word for word", "references/repo-agents.md`, every `[bracketed]` part filled in",
                     "`CLAUDE.md` is the single line `@AGENTS.md`",
                     "Each active repo from section 4, cloned locally or not",
                     "If a repo isn't cloned locally, clone its default branch into a new temporary folder and look and work there.",
                     "If a repo can't be reached or its pull request can't be opened, name it in the output with the reason.",
                     "- **Neither file:** write both.",
                     "- **Only `AGENTS.md`:** leave it as it is and write the one-line `CLAUDE.md`.",
                     "- **Only `CLAUDE.md`, or both without the import:** change nothing. Name the folder in the output and say the two tools don't share one file there yet.",
                     "- **Both, and `CLAUDE.md` imports `AGENTS.md`:** nothing to do.",
                     "Never overwrite either file.",
                     "The workspace pair goes in the same commit as the scaffold, so write it before that commit.",
                     "A repo's pair goes on a branch from the repo's up-to-date default branch and into a pull request"]:
            with self.subTest(part=part):
                self.assertIn(part, step)
        self.assertIn("Step 3.4's workspace pair are written, commit", skill)
        self.assertIn("SM-017", (PLUGIN / "commands/init-project.md").read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
