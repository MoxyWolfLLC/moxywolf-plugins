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
COMMIT = "50e924bcff4a9c89feb831b3ba94539e9cd84f72"


class ArchifyPlugin(unittest.TestCase):
    def test_1_plugin_folder_and_pinned_manifest(self):
        plugin = json.loads((ARCHIFY / ".claude-plugin" / "plugin.json").read_text())
        self.assertEqual((plugin["name"], plugin["version"]), ("archify", "0.2.0"))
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
        self.assertEqual(set(vendor_sync.FOLDERS), {"pstack", "grill", "archify", "leadfeeder"})   # LF-001 added leadfeeder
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
        for needle in ("tt-a1i/archify", "Apache-2.0", COMMIT, "3.4.0", "vendor_sync.py sync archify"):
            self.assertIn(needle, readme)
        files = json.loads((ARCHIFY / "skills" / "MANIFEST.json").read_text())["files"]
        for f in ("archify/LICENSE", "archify/LICENSE-MIT", "archify/NOTICE", "archify/THIRD_PARTY_NOTICES.md"):
            self.assertIn(f, files)

    def test_6_versions(self):
        market = json.loads((ROOT / ".claude-plugin" / "marketplace.json").read_text())
        ver = {p["name"]: p["version"] for p in market["plugins"]}
        self.assertEqual(ver.get("archify"), "0.2.0")
        self.assertEqual(ver["github-repo-analyzer"], "0.16.0")
        self.assertGreaterEqual(tuple(map(int, ver["gstack-execution"].split("."))), (0, 145, 0))
        self.assertGreaterEqual(tuple(map(int, market["version"].split("."))), (1, 231, 0))  # later items move it on
        for plugin, v in (("github-repo-analyzer", "0.16.0"), ("gstack-execution", "0.145.0")):
            pj = json.loads((ROOT / "plugins" / plugin / ".claude-plugin" / "plugin.json").read_text())
            self.assertEqual(pj["version"], ver[plugin], plugin)
            self.assertGreaterEqual(tuple(map(int, pj["version"].split("."))), tuple(map(int, v.split("."))), plugin)
            self.assertIn(f"**{v}**: XE-071.", (ROOT / "plugins" / plugin / "README.md").read_text(), plugin)


class AmendedChecks(unittest.TestCase):
    """XE-071 criteria 7 and 8, added on Dorian's amendment of 2026-12-12."""

    def test_7_nested_frontmatter_map_reads_as_yaml_does(self):
        import skill_packaging
        fm = skill_packaging.frontmatter('---\nname: x\ndescription: "d"\nmetadata:\n  version: "3.3"\n  author: someone\n---\n')
        self.assertEqual(fm["metadata"], {"version": "3.3", "author": "someone"})
        self.assertEqual(fm["description"], "d")
        for bad in ('---\nmetadata:\n  a:\n    b: c\n---\n',          # deeper indent inside the map
                    '---\n  version: "1"\n---\n',                       # indented line with no key above it
                    '---\ndescription: a: b\n---\n',                    # unquoted ': ' in a plain value
                    '---\nmetadata:\n  a: "b\n---\n',                   # unclosed quote inside the map
                    '---\nname: a\nname: b\n---\n'):                   # duplicate key
            with self.assertRaises(skill_packaging.Unreadable, msg=bad):
                skill_packaging.frontmatter(bad)
        failed = [r for r in skill_packaging.run(ROOT) if r["status"] == skill_packaging.FAIL]
        self.assertEqual(failed, [])

    def test_7_agrees_with_pyyaml_where_installed(self):
        try:
            import yaml
        except ImportError:
            self.skipTest("PyYAML not installed here; the nested-map case above still ran")
        import skill_packaging
        checked = 0
        for md in sorted(ROOT.rglob("SKILL.md")):
            if "node_modules" in md.parts or ".git" in md.parts:
                continue
            text = md.read_text(errors="replace")
            try:
                ours = skill_packaging.frontmatter(text)
            except skill_packaging.Unreadable:
                continue
            theirs = yaml.safe_load(text.split("\n---", 1)[0][3:]) or {}
            self.assertEqual(set(ours), set(theirs), str(md))
            if "description" in theirs:
                self.assertEqual(str(ours["description"]).strip(), str(theirs["description"]).strip(), str(md))
            checked += 1
        self.assertGreater(checked, 100)
        archify = ROOT / "plugins" / "archify" / "skills"
        for name in ("archify", "archify-pr"):
            self.assertIsInstance(skill_packaging.frontmatter((archify / name / "SKILL.md").read_text())["metadata"], dict)

    def test_8_suite_runner_skips_vendored_folders_and_says_how_many(self):
        import io
        import contextlib
        import run_all_tests
        suites, selftests = run_all_tests.discover(ROOT)
        for p in suites + selftests:
            for folder in vendor_sync.FOLDERS.values():
                self.assertFalse(p.resolve().is_relative_to(folder.resolve()), str(p))
        self.assertTrue(any(p.name == "test_archify_plugin.py" for p in suites))
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            run_all_tests.main(["--root", str(ROOT), "--list"])
        self.assertRegex(out.getvalue(), r"skipped \d+ files? inside vendored folders")


if __name__ == "__main__":
    unittest.main()
