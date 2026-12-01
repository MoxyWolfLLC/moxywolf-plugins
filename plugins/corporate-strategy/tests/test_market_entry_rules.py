"""FF-001.7: market-entry states seed-market's two sizing rules (borrowed as method from
Jakeschincariol/seed-skill, MIT): every market-size input carries a source, and a sizing where SOM
exceeds SAM or SAM exceeds TAM is refused, not reported."""
import os
import re
import unittest

SKILL = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                     "skills", "market-entry", "SKILL.md")


class MarketEntryRules(unittest.TestCase):
    def setUp(self):
        with open(SKILL, encoding="utf-8") as fh:
            self.text = fh.read()

    def test_every_input_carries_a_source(self):
        self.assertRegex(self.text, re.compile(r"every market-size input carries (a|its) source", re.I))

    def test_inverted_funnel_is_refused(self):
        self.assertRegex(self.text, re.compile(r"SOM exceeds SAM,? or SAM exceeds TAM", re.I))
        self.assertRegex(self.text, re.compile(r"refuse[sd]? (it|the sizing)[^.]*(not|n['’]t) report", re.I))


if __name__ == "__main__":
    unittest.main()
