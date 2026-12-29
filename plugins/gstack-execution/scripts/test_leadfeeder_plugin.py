"""LF-001: Leadfeeder's plugin ships as its own vendored plugin, with its MCP server and a tier table of ours."""
import json
import re
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import skill_packaging  # noqa: E402
import vendor_sync  # noqa: E402

GSTACK = HERE.parent
ROOT = GSTACK.parents[1]
PLUGIN = ROOT / "plugins" / "leadfeeder"
COMMIT = "cddf27f0771393b01a9a91335b8972e44f48cf45"
SKILLS = ("a-getting-started", "add-to-pipeline", "daily-visitor-brief", "find-my-buyer",
          "outreach-companion", "visitor-company-brief")
# upstream's plugin.json at COMMIT, written out here so a drift in ours fails (criterion 3)
MCP = {"Leadfeeder": {"type": "http", "url": "https://mcp.leadfeeder.com/mcp"}}
USER_CONFIG = {"account_id": {
    "type": "string",
    "title": "Leadfeeder Account ID",
    "description": "Your Leadfeeder account ID. To find it, ask Claude to run get_account_info \u2014 it will list "
                   "your available accounts and their IDs. Paste the ID here to skip the account selection prompt "
                   "in every session and enable fully automated scheduled tasks.",
    "required": False}}


def version(text):
    return tuple(map(int, text.split(".")))


class LeadfeederPlugin(unittest.TestCase):
    def test_1_plugin_folder_and_pinned_manifest(self):
        plugin = json.loads((PLUGIN / ".claude-plugin" / "plugin.json").read_text())
        self.assertEqual((plugin["name"], plugin["version"], plugin["author"]["name"]),
                         ("leadfeeder", "0.1.0", "MoxyWolf LLC"))
        self.assertTrue((PLUGIN / "README.md").is_file())
        self.assertTrue((PLUGIN / "GOVERNANCE.md").is_file())
        m = json.loads((PLUGIN / "skills" / "MANIFEST.json").read_text())
        self.assertEqual(m["source"], "https://github.com/leadfeeder/leadfeeder-mcp-plugin")
        self.assertEqual(m["license"], "Apache-2.0")
        self.assertEqual(m["commit"], COMMIT)
        want = {f"skills/{s}": s for s in SKILLS}
        want.update({"LICENSE": "LICENSE", "NOTICE": "NOTICE"})
        self.assertEqual(m["map"], want)
        for s in SKILLS:
            self.assertTrue((PLUGIN / "skills" / s / "SKILL.md").is_file(), s)

    def test_2_vendor_table_includes_leadfeeder_and_check_passes(self):
        self.assertEqual(vendor_sync.FOLDERS["leadfeeder"].resolve(), (PLUGIN / "skills").resolve())
        self.assertEqual(vendor_sync.check(vendor_sync.FOLDERS["leadfeeder"]), [])
        self.assertEqual(vendor_sync.main(["check"]), 0)
        self.assertEqual(vendor_sync.main(["check", "leadfeeder"]), 0)

    def test_3_mcp_server_and_account_setting_equal_upstream(self):
        plugin = json.loads((PLUGIN / ".claude-plugin" / "plugin.json").read_text())
        self.assertEqual(plugin["mcpServers"], MCP)
        self.assertEqual(plugin["userConfig"], USER_CONFIG)

    def test_4_governance_has_one_row_per_vendored_skill(self):
        text = (PLUGIN / "GOVERNANCE.md").read_text()
        rows = dict(re.findall(r"^\| skill: `([^`]+)` \| ([a-z-]+) \|", text, re.M))
        folders = sorted(p.name for p in (PLUGIN / "skills").iterdir() if p.is_dir())
        self.assertEqual(sorted(rows), folders)
        self.assertEqual(folders, sorted(SKILLS))
        self.assertEqual(rows.pop("a-getting-started"), "read-only")
        self.assertEqual(set(rows.values()), {"side-effectful-gated"})
        self.assertIn("The named human who answers the confirm owns the write or the spend.", text)
        self.assertIn("No skill here sends a message or writes to a CRM.", text)

    def test_5_readme_credit_and_upstream_licence_unchanged(self):
        readme = (PLUGIN / "README.md").read_text()
        for needle in ("leadfeeder/leadfeeder-mcp-plugin", "Dealfront Group GmbH", "Apache-2.0", COMMIT, "1.0.0",
                       "vendor_sync.py sync leadfeeder", "own Leadfeeder account", "not affiliated with or endorsed by"):
            self.assertIn(needle, readme)
        files = json.loads((PLUGIN / "skills" / "MANIFEST.json").read_text())["files"]
        for f in ("LICENSE", "NOTICE"):
            self.assertIn(f, files)

    def test_6_every_skill_is_readable_by_the_packaging_check(self):
        for s in SKILLS:
            status, detail = skill_packaging.check(PLUGIN / "skills" / s / "SKILL.md")
            self.assertEqual(status, skill_packaging.PASS, f"{s}: {detail}")

    def test_7_versions_and_catalog(self):
        market = json.loads((ROOT / ".claude-plugin" / "marketplace.json").read_text())
        entry = {p["name"]: p for p in market["plugins"]}
        self.assertEqual((entry["leadfeeder"]["version"], entry["leadfeeder"]["category"],
                          entry["leadfeeder"]["source"]), ("0.1.0", "sales", "./plugins/leadfeeder"))
        gstack = json.loads((GSTACK / ".claude-plugin" / "plugin.json").read_text())["version"]
        self.assertEqual(gstack, entry["gstack-execution"]["version"])
        self.assertGreaterEqual(version(gstack), (0, 161, 0))            # later items move it on
        self.assertGreaterEqual(version(market["version"]), (1, 257, 0))
        self.assertRegex((GSTACK / "README.md").read_text(), r"\*\*0\.\d+\.\d+\*\*: LF-001\.")
        readme = (ROOT / "README.md").read_text()
        self.assertIn("│   ├── leadfeeder/", readme)
        self.assertIn(f"catalog ({len(market['plugins'])} plugins)", readme)
        self.assertIn(" it-operations leadfeeder linkedin-gtm ", readme)

    def test_8_link_check_skips_template_placeholders_and_keeps_real_misses(self):
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            (d / "a.md").write_text("[crm]({crm_record.attributes.crm_url}) [ok](b.md) [gone](missing.md)\n")
            (d / "b.md").write_text("b\n")
            self.assertEqual(vendor_sync.broken_links(d), ["a.md -> missing.md"])


if __name__ == "__main__":
    unittest.main()
