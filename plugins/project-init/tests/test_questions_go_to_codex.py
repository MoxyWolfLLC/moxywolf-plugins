"""SM-016: questions go to Codex, not Dorian, in every project init and session start.

ponytail: text checks. They prove the instructions say it, in the right step, not that a session obeys.
"""
import unittest
from pathlib import Path

PLUGIN = Path(__file__).resolve().parents[1]
RULE = "references/questions-go-to-codex.md"
HEADING = "## Questions go to Codex, not Dorian — MANDATORY"
REPLACE = "replace that whole section with the file's text"


def read(rel):
    return (PLUGIN / rel).read_text(encoding="utf-8")


def between(text, start, end):
    i = text.index(start)
    return text[i:text.index(end, i)]


class QuestionsGoToCodex(unittest.TestCase):
    def has(self, text, *parts):
        for part in parts:
            with self.subTest(part=part):
                self.assertIn(part, text)

    def test_the_rule_routes_to_codex_reserves_three_things_and_falls_back(self):
        rule = read(RULE)
        self.assertTrue(rule.startswith(HEADING))
        self.has(rule, "**Ask Codex** with `/gstack-coordinator`",
                 "**Only these go to Dorian:** approvals Dorian has explicitly reserved, spending past an approved "
                 "limit, and changes to Dorian's own decisions.",
                 "**When Codex can't be reached or can't settle it,**", "feedback_questions_go_to_council.md",
                 "the decider council answers next", "The council's hooks still apply.")

    def test_session_start_command_reads_it_before_asking(self):
        self.has(read("commands/session-start.md"), RULE, "before asking anything", "for every project")

    def test_session_start_step_0_reads_it_first_and_says_what_happens_if_it_cannot(self):
        step0 = between(read("skills/session-start/SKILL.md"), "## Steps\n", "### Step 1: Resolve which project")
        self.has(step0, RULE, "before this skill asks anything", "for every project",
                 "focus question still goes through the ask gate (DC-004)",
                 "carry on under the team rule and the project's own instructions")

    def test_the_briefing_reports_loaded_or_not_loaded(self):
        briefing = between(read("skills/session-start/SKILL.md"), "### Step 5: Display the briefing", "### Step 6:")
        self.has(briefing, "- Questions go to Codex: [loaded | not loaded: [reason]]")

    def test_init_copies_it_word_for_word_into_the_saved_file_and_the_stub(self):
        self.has(read("commands/init-project.md"), RULE, "into both, word for word")
        skill = read("skills/project-init/SKILL.md")
        for start, end in (("### Step 3: Save the filled instructions", "### Step 3.5:"),
                           ("### Step 3.5: Compose the loader stub", "### Step 4:")):
            with self.subTest(step=start):
                self.has(between(skill, start, end), RULE, "word for word", HEADING, REPLACE)

    def test_refresh_adds_it_to_the_saved_file_only_where_the_heading_is_missing(self):
        step3 = between(read("commands/refresh-project-instructions.md"), "## STEP 3 ", "## STEP 4 ")
        self.has(step3, RULE, "word for word", f"if the file has no `{HEADING}` heading",
                 "If the heading is there with different text, leave it and report the difference.")

    def test_refresh_puts_it_in_the_stub(self):
        step4 = between(read("commands/refresh-project-instructions.md"), "## STEP 4 ", "## STEP 4b ")
        self.has(step4, RULE, "word for word", HEADING, REPLACE)


if __name__ == "__main__":
    unittest.main()
