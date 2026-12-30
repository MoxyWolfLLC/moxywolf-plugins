"""STO-001 criteria 3, 5 and 6: the governance table, the credit, and the seven statements.

Every text match ignores letter case. A statement is matched by keywords (the council's answer):
a file passes when it holds every keyword listed for that statement.
"""
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
COMMAND = ROOT / 'commands/storify.md'
SKILL = ROOT / 'skills/storify/SKILL.md'

# Statement -> the keywords both SKILL.md and commands/storify.md must hold.
STATEMENTS = {
    'a': ['open_story_canvas', 'session lists', 'as text'],
    'b': ['default', 'at most one question'],
    'c': ['workshop', 'angles', 'gaps', 'before'],
    'd': ['audit', 'rewrite unless', 'separately'],
    'e': ['invent', 'customer', 'anecdote', 'result', 'capability'],
    'f': ['current, pilot, planned and hypothetical', 'apart'],
    'g': ['publish', 'send', 'paid call', 'start the 4d blog engine'],
}


def text(path):
    return path.read_text(encoding='utf-8').lower()


def governance_rows():
    """The data rows of GOVERNANCE.md's table, each a list of lower-case cells."""
    lines = [l.strip() for l in text(ROOT / 'GOVERNANCE.md').splitlines() if l.strip().startswith('|')]
    return [[c.strip() for c in l.strip('|').split('|')] for l in lines[2:]]   # header, separator, rows


class StorifyPlugin(unittest.TestCase):
    def row(self, label, tier):
        rows = governance_rows()
        self.assertEqual(len(rows), 3, rows)
        found = [r for r in rows if label in r[0]]
        self.assertEqual(len(found), 1, rows)
        self.assertEqual(found[0][1], tier)

    def test_governance_command_row(self):
        self.row('`storify` command', 'generate')
        self.assertTrue(COMMAND.is_file())

    def test_governance_skill_row(self):
        self.row('`storify` skill', 'generate')
        self.assertTrue(SKILL.is_file())

    def test_governance_tool_row(self):
        self.row('`open_story_canvas` tool', 'read-only')
        self.assertIn('open_story_canvas', text(COMMAND))
        self.assertIn('open_story_canvas', text(SKILL))

    def credit(self, path):
        t = text(path)
        self.assertIn('chris hewitt', t)
        self.assertRegex(t, r'\bindependent')

    def test_credit_skill(self):
        self.credit(SKILL)

    def test_credit_readme(self):
        self.credit(ROOT / 'README.md')

    def test_credit_sources(self):
        self.credit(ROOT / 'references/sources.md')

    def statement(self, key):
        for path in (SKILL, COMMAND):
            for keyword in STATEMENTS[key]:
                self.assertIn(keyword, text(path), f'{path.name}: statement ({key})')

    def test_statement_a_canvas_tool_or_text(self):
        self.statement('a')

    def test_statement_b_quick_default_one_question(self):
        self.statement('b')

    def test_statement_c_workshop_shows_before_drafting(self):
        self.statement('c')

    def test_statement_d_audit_does_not_rewrite(self):
        self.statement('d')

    def test_statement_e_nothing_invented(self):
        self.statement('e')

    def test_statement_f_evidence_kinds_apart(self):
        self.statement('f')

    def test_statement_g_no_publish_send_paid_or_4d(self):
        self.statement('g')

    def test_no_4d_version_number(self):
        # STO-001 criterion 4. ponytail: a version on a line that names 4D; a version of 4D
        # stated on a line that doesn't name it would get past this.
        for path in sorted(ROOT.rglob('*')):
            if path.is_file() and path.suffix in ('.md', '.json'):
                for line in text(path).splitlines():
                    if re.search(r'\b4d\b', line):
                        self.assertNotRegex(line, r'\d+\.\d+\.\d+', path.name)


if __name__ == '__main__':
    unittest.main()
