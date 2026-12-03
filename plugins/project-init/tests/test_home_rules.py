"""SM-014: /session-start reads the Home Repo's rules from their master copy, home/AGENTS.md.

Checks the skill, the session-gatherer agent and the command say what criteria 1 to 8 and 11 ask,
each in the section it belongs to. A positive control runs the same checks on a copy of the skill
with the home/AGENTS.md read removed and expects them to fail.

ponytail: substring checks over three markdown files, scoped by section headings. A renamed
section fails the test by being missing rather than passing by being unread (EV-001).
"""
import re
import unittest
from pathlib import Path

PLUGIN = Path(__file__).resolve().parents[1]
SKILL = PLUGIN / "skills/session-start/SKILL.md"
AGENT = PLUGIN / "agents/session-gatherer.md"
COMMAND = PLUGIN / "commands/session-start.md"
HOME = "home/AGENTS.md"
READERS = ["Desktop Commander", "mounted GitHub root", "`get_file_contents` on `MoxyWolfLLC/home`", "`project_read`"]


def section(text, start, end):
    """The text from the line holding `start` to the line holding `end`; empty when either is gone."""
    i = text.find(start)
    j = text.find(end, i + 1) if i >= 0 else -1
    return text[i:j] if i >= 0 and j > i else ""


def problems(skill, agent, command):
    out = []
    step3b = section(skill, "### Step 3b", "### Step 3c")
    step4f = section(skill, "f. **Team-shared behavioral memory", "g. **Behavioural hook liveness")
    step5 = section(skill, "### Step 5", "### Step 6")
    for name, body in (("Step 3b", step3b), ("Step 4f", step4f), ("Step 5", step5)):
        if not body:
            out.append(f"{name}: section not found")
    # 1: Step 3b fast-forwards GitHub/home; the Clones block has its line.
    if "GitHub/home" not in step3b:
        out.append("1: Step 3b doesn't name GitHub/home")
    home_at = step5.find("- GitHub/home:")
    if home_at < 0:
        out.append("1: Clones block has no GitHub/home line")
    elif "Org-shared projects only" in step5[step5.rfind("\n\n", 0, home_at):home_at]:
        # Step 3b updates Home for every project type, so its line can't sit under an org-shared guard.
        out.append("1: the GitHub/home line is under an org-shared-only guard")
    # 2: 4f reads home/AGENTS.md under the root drive_roots.py returned.
    if HOME not in step4f or "drive_roots.py" not in step4f or "<github>/home/AGENTS.md" not in step4f:
        out.append("2: Step 4f doesn't read <github>/home/AGENTS.md beside drive_roots.py")
    # 3: the four readers in order, then the project's mirror as the last resort.
    home_read = step4f[step4f.find(HOME):] if HOME in step4f else ""
    at = [home_read.find(r) for r in READERS]
    if -1 in at or at != sorted(at):
        out.append(f"3: readers missing or out of order: {dict(zip(READERS, at))}")
    elif "mirror" not in home_read[at[-1]:]:
        out.append("3: the project's mirror isn't named after the four readers")
    # 4: Voice and behavioral rules apply for the run; Home's wording beats the mirror.
    if "## Voice and behavioral rules" not in step4f or "rest of the run" not in step4f:
        out.append("4: Step 4f doesn't apply ## Voice and behavioral rules for the rest of the run")
    if "Home's wording wins" not in step4f:
        out.append("4: Step 4f doesn't say Home's wording wins over the mirror")
    # 5: Other Repos and Shared docs are used, counted, not printed.
    for h in ("## Other Repos", "## Shared docs"):
        if h not in step4f:
            out.append(f"5: Step 4f doesn't name {h}")
    # 6: both Shared services forms in the Step 5 template.
    forms = ("loaded from <source> (voice and behavioral rules; <n> repos; <m> shared docs)",
             "unavailable (<each source tried: reason>); using this project's mirror")
    home_line = next((l for l in step5.splitlines() if l.startswith("- Home rules:")), "")
    if not all(f in home_line for f in forms):
        out.append("6: Step 5 lacks a Home rules form")
    # 7: the gatherer reads home/AGENTS.md as part of 4f.
    lines4f = [l for l in agent.splitlines() if l.lstrip("- ").startswith("`4f")]
    if not any(HOME in l for l in lines4f):
        out.append("7: session-gatherer's 4f return doesn't name home/AGENTS.md")
    # 8: the command's steps 2b and 9 say the same.
    # A step is its numbered line plus its indented continuation lines: test_model_economy.py pins the
    # "9." line byte for byte (ME-001's patch), so SM-014's sentence for step 9 continues below it.
    steps, current = {}, None
    for l in command.splitlines():
        m = re.match(r"(\d+b?)\. ", l)
        if m:
            current = m.group(1)
            steps[current] = l
        elif current and l.startswith("   ") and l.strip():
            steps[current] += " " + l.strip()
        else:
            current = None
    if "GitHub/home" not in steps.get("2b", ""):
        out.append("8: command step 2b doesn't name GitHub/home")
    if "Home rules" not in steps.get("9", ""):
        out.append("8: command step 9 doesn't name the Home rules line")
    # 11: the INDEX wins over a Home rule and the briefing flags it.
    if "the INDEX wins" not in step4f or "flag" not in step4f:
        out.append("11: Step 4f doesn't say the INDEX wins and the briefing flags it")
    return out


class HomeRules(unittest.TestCase):
    def setUp(self):
        self.files = [SKILL, AGENT, COMMAND]
        self.texts = [p.read_text(encoding="utf-8") for p in self.files if p.is_file()]

    def test_files_are_examined(self):
        print(f"examined {len(self.texts)} files")
        self.assertEqual(len(self.texts), len(self.files), "a file moved; update the path rather than skip it")
        self.assertGreater(len(self.texts), 0)

    def test_session_start_reads_home(self):
        self.assertEqual(problems(*self.texts), [])

    def test_positive_control_without_the_home_read(self):
        skill, agent, command = self.texts
        broken = skill.replace(HOME, "").replace("GitHub/home", "")
        found = problems(broken, agent, command)
        self.assertTrue(any(p.startswith("2:") for p in found), found)
        self.assertTrue(any(p.startswith("1:") for p in found), found)

    def test_positive_control_home_line_under_org_shared_guard(self):
        skill, agent, command = self.texts
        guarded = skill.replace("**Clones** (Step 3b", "[Org-shared projects only:]\n**Clones** (Step 3b", 1)
        self.assertNotEqual(guarded, skill)
        self.assertIn("1: the GitHub/home line is under an org-shared-only guard", problems(guarded, agent, command))


if __name__ == "__main__":
    unittest.main()
