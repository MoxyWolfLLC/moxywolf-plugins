"""XE-081: /gstack-design works from a contract, one kit and screenshots, and /gstack-build sends UI items through it.

Each rule the item requires is a needle in REQUIRED, looked for in the part of the text it belongs to.
test_removing_any_rule_fails takes each needle out in turn and shows the check for it then fails, so a
needle that nothing reads can't sit in the list."""
import re
import unittest
from pathlib import Path

PLUGIN = Path(__file__).resolve().parent.parent
DESIGN = PLUGIN / "commands" / "gstack-design.md"
BUILD = PLUGIN / "commands" / "gstack-build.md"
KITS = PLUGIN / "skills" / "gstack-execution" / "references" / "ui-kits.md"
PHASES = ["## Phase 1: Contract", "## Phase 2: Direction", "## Phase 3: Build", "## Phase 4: Evidence"]
ADDED = ["affectUI", "beUI", "EvilCharts", "BoardUI", "libraries.dev", "Bencho"]
COMMAND = re.compile(r"`(npx|npm|cp) [^`]*<[a-z]+>[^`]*`")   # a command with a placeholder for the item
RULES = ["No Tailwind in the repository: affectUI.", "The product is on shadcn: beUI, with EvilCharts for charts.",
         "The screens don't exist yet, the repository has Tailwind, and their main content is agent activity (runs, tool calls, approvals): BoardUI.",
         "Anything else: no kit. Write `Kit: none`"]

# (criterion, where, needle). "where" is a phase of the design command, or "build" for the XE-081 paragraph.
REQUIRED = [
    (1, 0, "source authority"), (1, 0, "visual tokens"), (1, 0, "component contracts"), (1, 0, "complete states"),
    (1, 0, "responsive behavior"), (1, 0, "accessibility"), (1, 0, "identity"), (1, 0, "acceptance evidence"),
    (1, 0, "name the file it came from"), (1, 0, "is written `missing`"), (1, 0, "three visual rules"),
    (1, 0, "default, loading, empty, error and disabled"), (1, 0, "a screen has only the ones its code shows"),
    (1, 0, "the states are the ones the brief or the build item's criteria call for"),
    (1, 1, "write the decision and what it rests on into the report"),
    (1, 1, "the area stays `missing`, the report names it as open"),
    (2, 1, "saas-frontend-designer:design-taste"), (2, 1, "saas-frontend-designer:baseline-ui"),
    (2, 1, "saas-frontend-designer:frontend-design"), (2, 1, "design skills: not loaded (<names>)"),
    (3, 1, "references/ui-kits.md"), (3, 1, "A kit is one component library, with the chart library that file pairs it with"),
    (3, 1, "are its base, not a kit"), (3, 1, "Every kit the product's code already imports stays"),
    (3, 1, "introduce no other"), (3, 1, "the first rule that holds decides, each on its whole condition"),
    *[(3, 1, r) for r in RULES],
    (3, 1, "Kit: <name>, because <fact with its file>"), (3, 1, "at most one accent from libraries.dev or Bencho"),
    (3, 1, "contributes only its free, MIT-licensed items"), (3, 1, "An item from a paid tier is never added"),
    (3, 1, "spend decision"), (3, 2, "with the kit's install command from the reference file"),
    (3, 2, "Build every state Phase 1 found"),
    (4, 1, "whose license line in the file doesn't say MIT with a date, is not introduced"),
    (4, 1, "skip that rule and test each later rule on its own condition"),
    (5, 1, "No black or near-black background blocks or bands"), (5, 1, "light brand tints"),
    (5, 1, "names the properties it animates"), (5, 1, "duration and easing from shared tokens"),
    (5, 1, "prefers-reduced-motion"), (5, 1, "the product's tokens stand and the report says so"),
    (6, 2, "Commit the work before Phase 4"), (6, 3, "one screenshot at 390 pixels wide and one at 1440"),
    (6, 3, "for every state Phase 1 found for it"), (6, 3, "/gstack-browse"), (6, 3, "Playwright suite"),
    (6, 3, "docs/evidence/design/<name>/"), (6, 3, "Captured at commit <sha>"),
    (6, 3, "not captured: <reason>"), (6, 3, "Print no numeric rating"),
    (7, "build", "`.tsx`, `.jsx`, `.vue`, `.svelte`, `.css`, `.html`, outside tests"),
    (7, "build", "runs Phases 1, 2 and 4 of `/gstack-design`"), (7, "build", "the build itself is Phase 3"),
    (7, "build", "a decision DC-004 reserves goes where DC-004 sends it"),
    (7, "build", "changed interface files only after it was built runs Phases 1 and 2 then"),
    (7, "build", "runs Phase 4 before review"), (7, "build", "Capture after the last interface change"),
    (7, "build", "docs/evidence/design/<item-id>/"), (7, "build", "in a commit that changes nothing else"),
    (7, "build", "design evidence: <manifest path> at <commit>"),
    (7, "build", "the commit is the one the manifest names"),
    (7, "build", "no interface file changed between that commit and the reviewed head"),
    (7, "build", "A change with no review still commits them"),
    (7, "build", "Docs-only and test-only items are exempt, and so is a repository with no interface"),
]


def read(path):
    return path.read_text() if path.is_file() else ""


def phase(design, n):
    """The text under one phase heading, up to the next phase or the end."""
    if PHASES[n] not in design:
        return ""
    return re.split(r"\n## ", design.split(PHASES[n], 1)[1], maxsplit=1)[0]


def build_paragraph(build):
    step3 = build.split("## Step 3", 1)[-1].split("## Step 4", 1)[0] if "## Step 3" in build else ""
    return next((p for p in step3.split("\n\n") if "(XE-081)" in p), "")


def missing(design, build, criterion=None):
    """The REQUIRED needles that their own part of the text doesn't hold."""
    out = []
    for c, where, needle in REQUIRED:
        if criterion in (None, c):
            text = build_paragraph(build) if where == "build" else phase(design, where)
            if needle.lower() not in text.lower():
                out.append((c, where, needle))
    return out


def kit_rows(kits):
    return {r.split("|")[1].strip(): [c.strip() for c in r.split("|")[1:-1]] for r in kits.splitlines() if r.startswith("| ")}


def kit_faults(kits):
    """What criterion 4 asks of the reference file and a row doesn't give."""
    rows, out = kit_rows(kits), []
    for name in ADDED:
        row = rows.get(name)
        if not row:
            out.append(f"{name}: no row")
            continue
        if not row[1].startswith("https://"):
            out.append(f"{name}: no source URL")
        if not re.fullmatch(r"MIT \(\d{4}-\d{2}-\d{2}\)", row[2]):
            out.append(f"{name}: license isn't MIT with a date")
        if not COMMAND.search(row[3]):
            out.append(f"{name}: no install command with an item placeholder")
        if not row[4]:
            out.append(f"{name}: doesn't say what it is for")
    if "ideas only, none of its text copied" not in " ".join(rows.get("HorizonX AI UI Context Contract", [])):
        out.append("HorizonX: not listed as ideas only")
    if "license not read" not in " ".join(rows.get("Transitions.dev", [])):
        out.append("Transitions.dev: not marked license not read")
    return out


class DesignContract(unittest.TestCase):
    def setUp(self):
        self.design, self.build, self.kits = read(DESIGN), read(BUILD), read(KITS)

    def test_1_contract_comes_first_with_its_eight_areas(self):
        at = [self.design.find(h) for h in PHASES]
        self.assertTrue(all(i >= 0 for i in at), f"missing phase heading: {at}")
        self.assertEqual(at, sorted(at))
        self.assertEqual(missing(self.design, self.build, 1), [])

    def test_2_loads_the_frontend_skills_and_drops_its_own_recipe(self):
        tools = re.search(r"allowed-tools:\s*(.*)", self.design).group(1)
        self.assertIn("Skill", [t.strip() for t in tools.split(",")])
        self.assertEqual(missing(self.design, self.build, 2), [])
        for gone in ("Typography scale", "Shadow scale", "Spacing scale"):
            self.assertNotIn(gone, self.design)

    def test_3_one_kit_by_stack_existing_kits_first_and_one_accent(self):
        self.assertEqual(missing(self.design, self.build, 3), [])
        direction = phase(self.design, 1)
        order = [direction.find(x) for x in ["Every kit the product's code already imports stays", *RULES]]
        self.assertTrue(all(i >= 0 for i in order), order)
        self.assertEqual(order, sorted(order), "an imported kit comes first, then the rules in their order")

    def test_4_reference_file_and_the_unread_license_rule(self):
        self.assertEqual(kit_faults(self.kits), [])
        self.assertEqual(missing(self.design, self.build, 4), [])
        for tool in ("transitions-agent", "transitions-dev"):
            self.assertNotIn(tool, self.design)

    def test_5_house_rules(self):
        self.assertEqual(missing(self.design, self.build, 5), [])

    def test_6_evidence_replaces_the_score(self):
        self.assertEqual(missing(self.design, self.build, 6), [])
        self.assertNotRegex(self.design, r"0-10|out of 10|Report scores")

    def test_7_build_sends_interface_items_through_the_design_steps(self):
        self.assertTrue(build_paragraph(self.build), "no XE-081 paragraph in /gstack-build Step 3")
        self.assertEqual(missing(self.design, self.build, 7), [])

    def test_removing_any_rule_fails(self):
        for c, where, needle in REQUIRED:
            source = self.build if where == "build" else self.design
            cut = re.sub(re.escape(needle), "", source, flags=re.I)
            self.assertNotEqual(cut, source, needle)
            design, build = (self.design, cut) if where == "build" else (cut, self.build)
            self.assertIn((c, where, needle), missing(design, build, c), needle)

    def test_a_reversed_rule_order_fails(self):
        direction = phase(self.design, 1)
        swapped = direction.replace(RULES[0], "\0").replace(RULES[1], RULES[0]).replace("\0", RULES[1])
        order = [swapped.find(x) for x in RULES]
        self.assertNotEqual(order, sorted(order))

    def test_boardui_without_its_new_screen_condition_fails(self):
        cut = self.design.replace("The screens don't exist yet, the repository has Tailwind", "The repository has Tailwind")
        self.assertNotEqual(cut, self.design)
        self.assertIn((3, 1, RULES[2]), missing(cut, self.build, 3))

    def test_a_weakened_reference_row_fails(self):
        row = next(r for r in self.kits.splitlines() if r.startswith("| EvilCharts "))
        for worse in (re.sub(r"`npx[^`]*`", "shadcn registry; read the item's page", row),
                      row.replace("MIT (", "MIT, read ("), row.replace("https://", "")):
            self.assertNotEqual(worse, row)
            self.assertTrue([f for f in kit_faults(self.kits.replace(row, worse)) if f.startswith("EvilCharts")], worse)


if __name__ == "__main__":
    unittest.main()
