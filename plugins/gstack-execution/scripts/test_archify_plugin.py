"""XE-071: Archify ships as its own vendored plugin, and the commands accept its skill names."""
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import vendor_sync  # noqa: E402

GSTACK = HERE.parent
ROOT = GSTACK.parents[1]
ARCHIFY = ROOT / "plugins" / "archify"
COMMIT = "e49d268e89f10970039b2e14975a2da39720fa73"


class ArchifyPlugin(unittest.TestCase):
    def test_1_plugin_folder_and_pinned_manifest(self):
        plugin = json.loads((ARCHIFY / ".claude-plugin" / "plugin.json").read_text())
        self.assertEqual((plugin["name"], plugin["version"]), ("archify", "0.1.0"))
        m = json.loads((ARCHIFY / "skills" / "MANIFEST.json").read_text())
        self.assertEqual(m["source"], "https://github.com/tt-a1i/archify")
        self.assertEqual(m["license"], "Apache-2.0")
        self.assertEqual(m["commit"], COMMIT)
        self.assertEqual(m["map"], {"archify": "archify", "archify-pr": "archify-pr"})
        self.assertTrue((ARCHIFY / "skills" / "archify" / "SKILL.md").is_file())
        self.assertTrue((ARCHIFY / "skills" / "archify-pr" / "SKILL.md").is_file())
        self.assertTrue((ARCHIFY / "skills" / "archify-pr" / "bin" / "archify-pr.mjs").is_file())
        self.assertTrue((ARCHIFY / "skills" / "archify" / "bin" / "archify.mjs").is_file())

    def test_2_vendor_table_includes_archify_and_check_passes(self):
        self.assertIsInstance(vendor_sync.FOLDERS, dict)
        self.assertEqual(set(vendor_sync.FOLDERS), {"pstack", "grill", "archify"})
        self.assertEqual(vendor_sync.FOLDERS["archify"].resolve(), (ARCHIFY / "skills").resolve())
        for name, path in vendor_sync.FOLDERS.items():
            self.assertEqual(vendor_sync.check(path), [], name)
        self.assertEqual(vendor_sync.main(["check"]), 0)

    def test_3_link_check_skips_example_syntax_and_keeps_real_misses(self):
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            (d / "a.md").write_text("[x](source:rfc8446) [y](/abs/path/r.html) [z](...) [w](…) "
                                    "[u](https://e.com) [ok](b.md) [gone](missing.md)\n")
            (d / "b.md").write_text("b\n")
            self.assertEqual(vendor_sync.broken_links(d), ["a.md -> missing.md"])

    def test_4_commands_accept_plugin_skill_names(self):
        analyzer = (ROOT / "plugins" / "github-repo-analyzer" / "commands" / "analyze-repo.md").read_text()
        step = analyzer[analyzer.index("5c. "):analyzer.index("\n6. ")]
        self.assertIn("`archify` or `archify:archify`", step)
        self.assertIn("`Architecture diagram: not drawn (archify not installed)`", step)
        for cmd, start, end in (("gstack-review.md", "### Step 6b:", "### Step 7:"),
                                ("gstack-peer-review.md", "## Step 4b:", "## Step 5:")):
            text = (GSTACK / "commands" / cmd).read_text()
            s = text[text.index(start):text.index(end)]
            self.assertIn("`archify-pr` or `archify:archify-pr`", s, cmd)
            self.assertIn("`Walkthrough: not built (archify-pr not installed)`", s, cmd)

    def test_5_readme_credit_and_upstream_licences_unchanged(self):
        readme = (ARCHIFY / "README.md").read_text()
        for needle in ("tt-a1i/archify", "Apache-2.0", COMMIT, "3.3.5", "vendor_sync.py sync archify"):
            self.assertIn(needle, readme)
        files = json.loads((ARCHIFY / "skills" / "MANIFEST.json").read_text())["files"]
        for f in ("archify/LICENSE", "archify/LICENSE-MIT", "archify/NOTICE", "archify/THIRD_PARTY_NOTICES.md"):
            self.assertIn(f, files)

    def test_6_versions(self):
        market = json.loads((ROOT / ".claude-plugin" / "marketplace.json").read_text())
        ver = {p["name"]: p["version"] for p in market["plugins"]}
        self.assertEqual(ver.get("archify"), "0.1.0")
        self.assertEqual(ver["github-repo-analyzer"], "0.16.0")
        self.assertEqual(ver["gstack-execution"], "0.145.0")
        self.assertEqual(market["version"], "1.231.0")
        for plugin, v in (("github-repo-analyzer", "0.16.0"), ("gstack-execution", "0.145.0")):
            pj = json.loads((ROOT / "plugins" / plugin / ".claude-plugin" / "plugin.json").read_text())
            self.assertEqual(pj["version"], v, plugin)
            self.assertIn(f"**{v}**: XE-071.", (ROOT / "plugins" / plugin / "README.md").read_text(), plugin)


if __name__ == "__main__":
    unittest.main()
