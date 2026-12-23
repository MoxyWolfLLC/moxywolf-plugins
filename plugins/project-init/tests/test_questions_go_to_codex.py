"""SM-016: questions go to Codex, not Dorian, in every project init and session start.

ponytail: text checks. They prove the instructions say it, not that a session obeys.
"""
import unittest
from pathlib import Path

PLUGIN = Path(__file__).resolve().parents[1]
RULE = "references/questions-go-to-codex.md"
HEADING = "## Questions go to Codex, not Dorian — MANDATORY"


def read(rel):
    return (PLUGIN / rel).read_text(encoding="utf-8")


def between(text, start, end):
    i = text.index(start)
    return text[i:text.index(end, i)]


class QuestionsGoToCodex(unittest.TestCase):
    def test_the_rule_has_its_heading_and_keeps_the_reserved_items_and_fallback(self):
        rule = read(RULE)
        self.assertTrue(rule.startswith(HEADING))
        for part in ("/gstack-coordinator", "Only these go to Dorian", "feedback_questions_go_to_council.md",
                     "The council's hooks still apply."):
            self.assertIn(part, rule)

    def test_every_command_reads_the_one_home(self):
        for rel in ("commands/session-start.md", "commands/init-project.md", "commands/refresh-project-instructions.md"):
            with self.subTest(rel=rel):
                self.assertIn(RULE, read(rel))

    def test_session_start_reads_it_before_it_resolves_or_asks(self):
        step0 = between(read("skills/session-start/SKILL.md"), "## Steps\n", "### Step 1: Resolve which project")
        self.assertIn(RULE, step0)

    def test_session_start_says_what_governs_when_the_rule_did_not_load(self):
        step0 = between(read("skills/session-start/SKILL.md"), "## Steps\n", "### Step 1: Resolve which project")
        self.assertIn("carry on under the team rule and the project's own instructions", step0)

    def test_refresh_adds_it_only_where_the_heading_is_missing(self):
        text = read("commands/refresh-project-instructions.md")
        self.assertIn(f"if the file has no `{HEADING}` heading", text)
        self.assertIn("If the heading is there with different text, leave it and report the difference.", text)

    def test_the_briefing_reports_loaded_or_not_loaded(self):
        briefing = between(read("skills/session-start/SKILL.md"), "### Step 5: Display the briefing", "### Step 6:")
        self.assertIn("- Questions go to Codex: [loaded | not loaded", briefing)

    def test_init_puts_it_in_the_saved_file_and_the_stub(self):
        skill = read("skills/project-init/SKILL.md")
        self.assertIn(RULE, between(skill, "### Step 3: Save the filled instructions", "### Step 3.5:"))
        self.assertIn(RULE, between(skill, "### Step 3.5: Compose the loader stub", "### Step 4:"))


if __name__ == "__main__":
    unittest.main()
