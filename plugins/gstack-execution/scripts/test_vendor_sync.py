"""XE-056: vendored pstack and grill stay exact copies, and every skill the trigger table names is vendored."""
import re
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import vendor_sync  # noqa: E402

PLUGIN = Path(__file__).resolve().parent.parent
SKILL = PLUGIN / "skills" / "gstack-execution" / "SKILL.md"


class VendoredFolders(unittest.TestCase):
    def test_both_folders_match_their_manifests(self):
        for name in vendor_sync.FOLDERS:
            self.assertEqual(vendor_sync.check(PLUGIN / name), [], name)

    def test_hand_edit_missing_and_extra_files_are_named(self):
        with tempfile.TemporaryDirectory() as t:
            copy = Path(t, "pstack")
            shutil.copytree(PLUGIN / "pstack", copy)
            (copy / "skills/tdd/SKILL.md").write_text("edited\n")
            (copy / "skills/why/SKILL.md").unlink()
            (copy / "skills/stray.md").write_text("x\n")
            problems = "\n".join(vendor_sync.check(copy))
            self.assertIn("skills/tdd/SKILL.md: changed by hand", problems)
            self.assertIn("skills/why/SKILL.md: missing", problems)
            self.assertIn("skills/stray.md: not in MANIFEST.json", problems)

    def test_licences_ship(self):
        for name in vendor_sync.FOLDERS:
            text = (PLUGIN / name / "LICENSE").read_text()
            self.assertIn("MIT License", text, name)

    def test_sync_rebuilds_the_folder_from_a_source_tree(self):
        with tempfile.TemporaryDirectory() as t:
            src, folder = Path(t, "src"), Path(t, "grill")
            (src / "skills/productivity/grilling").mkdir(parents=True)
            (src / "skills/productivity/grilling/SKILL.md").write_text("grill\n")
            (src / "LICENSE").write_text("MIT License\n")
            folder.mkdir()
            (folder / "MANIFEST.json").write_text(
                '{"commit": "abc", "map": {"skills/productivity/grilling": "skills/grilling", "LICENSE": "LICENSE"}}')
            (folder / "old.md").write_text("gone after sync\n")
            self.assertEqual(vendor_sync.sync(folder, src), 2)
            self.assertEqual(vendor_sync.check(folder), [])
            self.assertFalse((folder / "old.md").exists())

    def test_every_skill_the_trigger_table_names_is_vendored(self):
        section = SKILL.read_text().split("## pstack and grill", 1)[1].split("\n## ", 1)[0]
        named = set(re.findall(r"`(pstack|grill)/skills/([a-z-]+)/", section))
        self.assertGreater(len(named), 8, "trigger table names too few vendored skills")
        for folder, skill in sorted(named):
            self.assertTrue((PLUGIN / folder / "skills" / skill / "SKILL.md").is_file(), f"{folder}/{skill}")


if __name__ == "__main__":
    unittest.main()
