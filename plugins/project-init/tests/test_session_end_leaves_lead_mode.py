"""DC-005.11: /session-end leaves lead mode before any other step, and never switches it back on.

ponytail: a text check over the skill and its command. A file that moves fails by being missing.
"""
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OFF, ON = "`true lead-mode off`", "true lead-mode on"
# Each file, and the text that marks its Step 1.
HOMES = {
    ROOT / "skills/session-end/SKILL.md": "### Step 1:",
    ROOT / "commands/session-end.md": "\n1. ",
}


class LeavesLeadMode(unittest.TestCase):
    def test_off_runs_before_step_1(self):
        for path, step1 in HOMES.items():
            text = path.read_text()
            off, first = text.find(OFF), text.find(step1)
            print(f"{path.name}: {OFF} at {off}, Step 1 at {first}")
            self.assertNotEqual(first, -1, f"{path.name}: Step 1 moved")
            self.assertNotEqual(off, -1, f"{path.name}: lost {OFF}")
            self.assertLess(off, first, f"{path.name}: {OFF} must come before Step 1")

    def test_never_switches_back_on(self):
        for path in HOMES:
            self.assertNotIn(ON, path.read_text(), f"{path.name} must not switch lead mode on")


if __name__ == "__main__":
    unittest.main()
