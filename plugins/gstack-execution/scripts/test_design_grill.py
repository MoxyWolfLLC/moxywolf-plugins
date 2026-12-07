"""XE-057: /gstack-design grills the brief with the vendored grilling skill, and the trigger table says so."""
import re
import sys
import unittest
from pathlib import Path

PLUGIN = Path(__file__).resolve().parent.parent
COMMAND = PLUGIN / "commands" / "gstack-design.md"
SKILL = PLUGIN / "skills" / "gstack-execution" / "SKILL.md"
GRILL = "grill/skills/grilling/SKILL.md"


def front_matter(text):
    return text.split("---")[1]


class DesignGrill(unittest.TestCase):
    def test_command_has_the_grill_step_before_phase_1(self):
        text = COMMAND.read_text()
        self.assertIn("Grill first (XE-057)", text)
        self.assertLess(text.index("Grill first (XE-057)"), text.index("## Phase 1"))

    def test_command_names_an_existing_grill_skill(self):
        text = COMMAND.read_text()
        self.assertIn("${CLAUDE_PLUGIN_ROOT}/" + GRILL, text)
        self.assertTrue((PLUGIN / GRILL).is_file())

    def test_command_can_ask_dorian_and_the_council(self):
        text = COMMAND.read_text()
        tools = re.search(r"allowed-tools:\s*(.*)", front_matter(text)).group(1)
        self.assertIn("AskUserQuestion", tools)
        self.assertIn("design_clarify", text)

    def test_command_writes_the_settled_decisions_block(self):
        text = COMMAND.read_text()
        self.assertIn("Settled decisions", text)
        self.assertIn("none, grill skipped:", text)

    def test_trigger_table_has_a_gstack_design_row(self):
        rows = [r for r in SKILL.read_text().splitlines()
                if r.startswith("|") and "`/gstack-design`" in r and GRILL.rsplit("/", 1)[0] in r]
        self.assertTrue(rows, "no /gstack-design row naming the grill skill in the pstack and grill table")


if __name__ == "__main__":
    unittest.main()
