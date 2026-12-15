"""XE-073: /gstack-goal-new links a drawing of the goal's proposed architecture beside the approval."""
import json
import unittest
from pathlib import Path

PLUGIN = Path(__file__).resolve().parents[1]
ROOT = PLUGIN.parents[1]
CMD = (PLUGIN / "commands" / "gstack-goal-new.md").read_text()
README = (PLUGIN / "README.md").read_text()


def version(v):
    return tuple(int(x) for x in v.split("."))


def bullet():
    start = CMD.index("**Architecture diagram (XE-073).**")
    return CMD[start:CMD.index("\n", start)]


class GoalArchitectureDiagram(unittest.TestCase):
    def test_1_when_it_runs_and_what_it_draws(self):
        step7 = CMD[CMD.index("7. **Pull request.**"):CMD.index("8. **After he approves:**")]
        self.assertLess(step7.index("**Architecture diagram (XE-073).**"), step7.index("**The body.**"))
        b = bullet()
        for needle in ("adds or rewires components", "a new script, command, store or service",
                       "a new link between existing ones", "a write to another repository", "a new approval gate",
                       "`archify` or `archify:archify`", "session's skill list",
                       "native Architecture diagram", "`GOAL.md` and `PLAN.md` only",
                       "`added`, `modified` or `unchanged`", "every component and relationship",
                       "only when a plan item adds, changes or reads it", "`tag`", "`explanation`",
                       "how to read it", "not a code diff", "non-goals", "pre-mortem risks"):
            self.assertIn(needle, b)

    def test_2_published_privately_and_linked_never_committed(self):
        b = bullet()
        self.assertIn("private artifact page", b)
        self.assertIn("`Architecture diagram: <link>`", b)
        self.assertIn("not written into `goals/<id>/` or committed anywhere", b)
        body = CMD[CMD.index("**The body.**"):CMD.index("**What to tell Dorian")]
        tell = CMD[CMD.index("**What to tell Dorian"):CMD.index("8. **After he approves:**")]
        self.assertIn("`Architecture diagram:` line", body)
        self.assertIn("`Architecture diagram:` line", tell)

    def test_3_never_evidence_never_blocks_and_the_not_drawn_lines(self):
        b = bullet()
        for needle in ("not evidence", "not part of the approval record", "not a goal test or reviewer input",
                       "never blocks or changes the pull request",
                       "`Architecture diagram: not drawn (no new or rewired components)`",
                       "`Architecture diagram: not drawn (archify not installed)`",
                       "`Architecture diagram: not drawn (archify failed)`"):
            self.assertIn(needle, b)
        self.assertLess(b.index("(no new or rewired components)"), b.index("(archify not installed)"))
        self.assertIn("These three are the only reasons", b)
        self.assertIn("no other reason or placeholder is written", b)

    def test_4_readme_row_and_history(self):
        row = next(l for l in README.splitlines() if l.startswith("| `/gstack-goal-new` |"))
        self.assertIn("architecture diagram", row)
        self.assertIn(": XE-073.", README[README.index("## Version history"):])

    def test_5_versions_at_least(self):
        self.assertGreaterEqual(version(json.loads((PLUGIN / ".claude-plugin" / "plugin.json").read_text())["version"]), (0, 146, 0))
        market = json.loads((ROOT / ".claude-plugin" / "marketplace.json").read_text())
        entry = [p for p in market["plugins"] if p["name"] == "gstack-execution"][0]
        self.assertGreaterEqual(version(entry["version"]), (0, 146, 0))
        self.assertEqual(entry["version"], json.loads((PLUGIN / ".claude-plugin" / "plugin.json").read_text())["version"])
        self.assertGreaterEqual(version(market["version"]), (1, 237, 0))


if __name__ == "__main__":
    unittest.main()
