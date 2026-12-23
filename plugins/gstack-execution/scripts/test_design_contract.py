"""XE-081: /gstack-design works from a contract, one kit and screenshots, and /gstack-build sends UI items through it."""
import re
import unittest
from pathlib import Path

PLUGIN = Path(__file__).resolve().parent.parent
DESIGN = PLUGIN / "commands" / "gstack-design.md"
BUILD = PLUGIN / "commands" / "gstack-build.md"
KITS = PLUGIN / "skills" / "gstack-execution" / "references" / "ui-kits.md"
PHASES = ["## Phase 1: Contract", "## Phase 2: Direction", "## Phase 3: Build", "## Phase 4: Evidence"]
AREAS = ["source authority", "visual tokens", "component contracts", "complete states",
         "responsive behavior", "accessibility", "identity", "acceptance evidence"]
SKILLS = ["saas-frontend-designer:design-taste", "saas-frontend-designer:baseline-ui",
          "saas-frontend-designer:frontend-design"]
ADDED = ["affectUI", "beUI", "EvilCharts", "BoardUI", "libraries.dev", "Bencho"]


def read(path):
    return path.read_text() if path.is_file() else ""


def section(text, heading):
    """The text under one phase heading, up to the next phase or the end."""
    if heading not in text:
        return ""
    rest = text.split(heading, 1)[1]
    return re.split(r"\n## ", rest, maxsplit=1)[0]


class DesignContract(unittest.TestCase):
    def setUp(self):
        self.design, self.build, self.kits = read(DESIGN), read(BUILD), read(KITS)

    def test_1_four_phases_in_order_and_eight_contract_areas(self):
        at = [self.design.find(h) for h in PHASES]
        self.assertTrue(all(i >= 0 for i in at), f"missing phase heading: {at}")
        self.assertEqual(at, sorted(at))
        contract = section(self.design, PHASES[0]).lower()
        for area in AREAS:
            self.assertIn(area, contract)
        self.assertIn("`missing`", contract)

    def test_2_loads_the_frontend_skills_and_drops_its_own_recipe(self):
        tools = re.search(r"allowed-tools:\s*(.*)", self.design).group(1)
        self.assertIn("Skill", [t.strip() for t in tools.split(",")])
        direction = section(self.design, PHASES[1])
        for skill in SKILLS:
            self.assertIn(skill, direction)
        self.assertIn("design skills: not loaded (", direction)
        for gone in ("Typography scale", "Shadow scale", "Spacing scale"):
            self.assertNotIn(gone, self.design)

    def test_3_one_kit_by_stack_and_one_accent(self):
        direction = section(self.design, PHASES[1])
        self.assertIn("references/ui-kits.md", direction)
        for name in ("affectUI", "beUI", "EvilCharts", "BoardUI"):
            self.assertIn(name, direction)
        self.assertIn("Kit: <name>, because <fact with its file>", direction)
        self.assertIn("Kit: none", direction)
        self.assertIn("at most one accent", direction)
        self.assertIn("paid tier", direction)

    def test_4_reference_file_lists_each_source_with_a_dated_mit_license(self):
        rows = {r.split("|")[1].strip(): r for r in self.kits.splitlines() if r.startswith("| ")}
        for name in ADDED:
            self.assertIn(name, rows, f"no row for {name}")
            self.assertRegex(rows[name], r"MIT \(\d{4}-\d{2}-\d{2}\)")
            self.assertIn("https://", rows[name])
        self.assertRegex(rows.get("HorizonX AI UI Context Contract", ""), "ideas only")
        self.assertRegex(rows.get("Transitions.dev", ""), "license not read")
        for tool in ("transitions-agent", "transitions-dev"):
            self.assertNotIn(tool, self.design)

    def test_5_house_rules(self):
        direction = section(self.design, PHASES[1])
        self.assertIn("near-black", direction)
        self.assertIn("light brand tints", direction)
        self.assertIn("prefers-reduced-motion", direction)

    def test_6_evidence_replaces_the_score(self):
        evidence = section(self.design, PHASES[3])
        for needle in ("390", "1440", "not captured: <reason>", "docs/evidence/design/<name>/", "manifest"):
            self.assertIn(needle, evidence)
        self.assertNotRegex(self.design, r"0-10|out of 10|Report scores")

    def test_7_build_sends_interface_items_through_the_design_steps(self):
        para = next((p for p in self.build.split("\n\n") if "(XE-081)" in p), "")
        self.assertTrue(para, "no XE-081 paragraph in /gstack-build")
        for needle in ("`.tsx`", "`.css`", "Phases 1, 2 and 4", "docs/evidence/design/<item-id>/",
                       "design evidence: <manifest path> at <commit>", "Docs-only and test-only"):
            self.assertIn(needle, para)
        self.assertLess(self.build.index("(XE-081)"), self.build.index("## Step 4"))
        self.assertGreater(self.build.index("(XE-081)"), self.build.index("## Step 3"))


if __name__ == "__main__":
    unittest.main()
