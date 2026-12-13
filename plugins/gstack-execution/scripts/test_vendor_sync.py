"""XE-056: vendored pstack and grill stay exact copies, and every skill the trigger table names is vendored."""
import json
import re
import shutil
import subprocess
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
        for name, path in vendor_sync.FOLDERS.items():
            self.assertEqual(vendor_sync.check(path), [], name)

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
        for name in ("pstack", "grill"):   # archify is Apache-2.0; test_archify_plugin checks its licences
            text = (vendor_sync.FOLDERS[name] / "LICENSE").read_text()
            self.assertIn("MIT License", text, name)

    def test_sync_takes_the_pinned_commit_not_working_edits(self):
        with tempfile.TemporaryDirectory() as t:
            src, folder = Path(t, "src"), Path(t, "grill")
            g = lambda *a: subprocess.run(["git", "-C", str(src), *a], check=True, capture_output=True, text=True)
            (src / "skills/productivity/grilling").mkdir(parents=True)
            (src / "skills/productivity/grilling/SKILL.md").write_text("grill\n")
            (src / "LICENSE").write_text("MIT License\n")
            g("init", "-q"); g("config", "user.email", "t@example.com"); g("config", "user.name", "t")
            g("add", "-A"); g("commit", "-qm", "pin")
            commit = g("rev-parse", "HEAD").stdout.strip()
            (src / "LICENSE").write_text("MIT License\nlocal edit\n")
            folder.mkdir()
            (folder / "MANIFEST.json").write_text(json.dumps({"commit": commit, "map": {
                "skills/productivity/grilling": "skills/grilling", "LICENSE": "LICENSE"}}))
            (folder / "old.md").write_text("gone after sync\n")
            self.assertEqual(vendor_sync.sync(folder, src), 2)
            self.assertEqual(vendor_sync.check(folder), [])
            self.assertEqual((folder / "LICENSE").read_text(), "MIT License\n")
            self.assertFalse((folder / "old.md").exists())

    def test_a_relative_link_to_nothing_is_named(self):
        with tempfile.TemporaryDirectory() as t:
            copy = Path(t, "pstack")
            shutil.copytree(PLUGIN / "pstack", copy)
            shutil.rmtree(copy / "skills/poteto-mode")
            self.assertIn("skills/no-prose/SKILL.md -> ../poteto-mode/playbooks/eval.md",
                          "\n".join(vendor_sync.broken_links(copy)))

    def test_every_path_the_trigger_table_names_is_vendored(self):
        section = SKILL.read_text().split("## pstack and grill", 1)[1].split("\n## ", 1)[0]
        named = set(re.findall(r"`((?:pstack|grill)/skills/[^`]+)`", section))
        self.assertGreater(len(named), 8, "trigger table names too few vendored paths")
        for rel in sorted(named):
            self.assertTrue(list(PLUGIN.glob(rel.rstrip("/"))), rel)

if __name__ == "__main__":
    unittest.main()
