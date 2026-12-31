"""PUB-001: the files, the tools, the statements, the governance table, the rehearsal record.

Every text match ignores letter case. A statement is matched by keywords: a file passes when it
holds every keyword listed for that statement.
"""
import json
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REPO = ROOT.parents[1]
COMMAND = ROOT / 'commands/story-publish.md'
SKILL = ROOT / 'skills/story-publish/SKILL.md'
RECORD = REPO / 'docs/evidence/story-publish/rehearsal-0.1.0.md'

# Criterion 12. Statement -> the keywords both SKILL.md and the command must hold.
STATEMENTS = {
    'no stored platform secret': ['cookie, token or password', 'never read or printed'],
    'no sign-in, no human check': ['sign in', 'human check'],
    'no schedule': ['schedule'],
    'no edit of a published post': ['edit, delete or unpublish', 'published post'],
    'no notes': ['substack notes'],
    'two platforms only': ['other than substack and medium'],
    'no medium publication': ['medium publication'],
    'words unchanged': ["story's words"],
    'proof or rehearsal': ['without its proof', 'rehearsal'],
    'starts nothing else': ['storify', '4d blog engine'],
}
# Criterion 15. The three rehearsal rules SKILL.md states.
REHEARSAL_RULES = ['stop and stop with a note', 'no publish control', 'rehearsal: nothing published']
# Criterion 11. The final report's lines.
REPORT_LINES = ['`substack:`', '`medium:`', '`canonical:`', '`gate log:`']


def text(path):
    return path.read_text(encoding='utf-8').lower()


def governance_rows():
    lines = [l.strip() for l in text(ROOT / 'GOVERNANCE.md').splitlines() if l.strip().startswith('|')]
    return [[c.strip() for c in l.strip('|').split('|')] for l in lines[2:]]   # header, separator, rows


def allowed_tools():
    m = re.search(r'^allowed-tools:\s*\[(.*?)\]\s*$', SKILL.read_text(encoding='utf-8'), re.M)
    assert m, 'SKILL.md has no allowed-tools line'
    return [t.strip() for t in m.group(1).split(',') if t.strip()]


class StoryPublishPlugin(unittest.TestCase):
    def test_files(self):                                             # criterion 1
        for rel in ('.claude-plugin/plugin.json', 'commands/story-publish.md', 'skills/story-publish/SKILL.md',
                    'GOVERNANCE.md', 'README.md', 'tests/test_story_publish_plugin.py'):
            self.assertTrue((ROOT / rel).is_file(), rel)
        manifest = json.loads((ROOT / '.claude-plugin/plugin.json').read_text(encoding='utf-8'))
        self.assertEqual(manifest['name'], 'story-publish')
        self.assertEqual(manifest['version'], '0.1.0')
        self.assertEqual(manifest['author']['name'], 'MoxyWolf LLC')
        names = [p.name for p in ROOT.rglob('*') if p.is_file() and '__pycache__' not in p.parts]
        self.assertEqual([n for n in names if n.endswith('.py')], ['test_story_publish_plugin.py'])
        for banned in ('package.json', 'requirements.txt', 'pyproject.toml', '.mcp.json'):
            self.assertNotIn(banned, names)
        self.assertEqual([n for n in names if n.endswith(('.sh', '.mjs', '.js', '.ts'))], [])

    def test_allowed_tools(self):                                     # criterion 3
        tools = allowed_tools()
        for plain in ('Read', 'AskUserQuestion', 'Bash'):
            self.assertIn(plain, tools)
        chrome = [t for t in tools if t not in ('Read', 'AskUserQuestion', 'Bash')]
        self.assertTrue(chrome, 'no Claude in Chrome tool listed')
        for t in chrome:
            self.assertTrue(t.lower().replace('-', '_').startswith('mcp__claude_in_chrome__'), t)
        skill = text(SKILL)
        for k in ('sha-256', 'record_decision.py', 'gate-decisions.jsonl', 'nothing else'):
            self.assertIn(k, skill)

    def test_statements(self):                                        # criterion 12
        for path in (SKILL, COMMAND):
            t = text(path)
            for name, keys in STATEMENTS.items():
                for k in keys:
                    self.assertIn(k, t, f'{path.name}: {name}: {k}')

    def test_rehearsal_rules(self):                                   # criterion 15
        skill = text(SKILL)
        for k in REHEARSAL_RULES:
            self.assertIn(k, skill)

    def test_report_lines(self):                                      # criterion 11
        skill = text(SKILL)
        for k in REPORT_LINES:
            self.assertIn(k, skill)

    def test_governance(self):                                        # criterion 13
        rows = governance_rows()
        self.assertEqual(len(rows), 2, rows)
        for label, path in (('`story-publish` command', COMMAND), ('`story-publish` skill', SKILL)):
            found = [r for r in rows if label in r[0]]
            self.assertEqual(len(found), 1, rows)
            self.assertEqual(found[0][1], 'high-stakes')
            self.assertTrue(path.is_file())

    def test_readme(self):                                            # criterion 14
        t = text(ROOT / 'README.md')
        for k in ('version history', '0.1.0', 'approval card', 'signed out', 'audit', 'gate log', 'read 2026-12-31'):
            self.assertIn(k, t)

    def test_marketplace(self):                                       # criterion 16
        market = json.loads((REPO / '.claude-plugin/marketplace.json').read_text(encoding='utf-8'))
        entry = [p for p in market['plugins'] if p['name'] == 'story-publish']
        self.assertEqual(len(entry), 1)
        self.assertEqual(entry[0]['version'], '0.1.0')
        self.assertEqual(entry[0]['category'], 'content')
        self.assertEqual(entry[0]['source'], './plugins/story-publish')

    def test_rehearsal_record(self):                                  # criterion 15
        self.assertTrue(RECORD.is_file(), 'no rehearsal record yet')
        t = text(RECORD)
        for run in ('run one', 'run two'):
            self.assertRegex(t, rf'(?m)^{run}:\s*reached\b', f'{run} is not listed as reached')


if __name__ == '__main__':
    unittest.main()
