"""FF-001.10: every file in the raise set that drafts an investor email, update or invite names the
DC-004 send gate (`reserved:public`) and the gate log (`record_decision.py`), and no file approves a
send by matching the text of a reply.

The set is the skill and command files of frontier-founder and board-deck, the two plugins whose
skills draft investor mail (seed-investors' outreach method and board-deck-builder's investor-update
section). A send file is a markdown file that talks about drafting or sending one of those.

ponytail: a regex over markdown, not a parser. It checks the gate is written into each send file, not
that a session obeys it; DC-004's hook is what stops an unmarked card.
"""
import os
import re
import sys
import tempfile
import unittest

PLUGINS = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
ROOTS = [os.path.join(PLUGINS, p, d) for p in ("frontier-founder", "board-deck")
         for d in ("skills", "commands")]
SEND = re.compile(r"investor (email|update|outreach)|calendar invite", re.I)
REPLY_YES = re.compile(r"parse_batch_yes|reply\s+[\"'“‘]?yes", re.I)
TEXT = (".md", ".py", ".json", ".txt", ".csv")


def files(roots):
    for root in roots:
        for base, dirs, names in os.walk(root):
            dirs[:] = [d for d in dirs if d != "__pycache__"]
            for n in names:
                if n.endswith(TEXT):
                    yield os.path.join(base, n)


def scan(roots):
    """(send files examined, problems)."""
    sends, problems = [], []
    for path in files(roots):
        with open(path, encoding="utf-8", errors="replace") as fh:
            text = fh.read()
        if REPLY_YES.search(text):
            problems.append(f"{path}: approves a send by matching a reply")
        if path.endswith(".md") and SEND.search(text):
            sends.append(path)
            for need in ("reserved:public", "record_decision.py"):
                if need not in text:
                    problems.append(f"{path}: drafts investor mail but doesn't name {need}")
    return sends, problems


class SendGuard(unittest.TestCase):
    def test_every_send_file_names_the_gate(self):
        sends, problems = scan(ROOTS)
        print(f"send guard: examined {len(sends)} send file(s)", file=sys.stderr)
        for p in sends:
            print(f"  - {os.path.relpath(p, PLUGINS)}", file=sys.stderr)
        self.assertGreater(len(sends), 0, "found no send files; a guard that examines nothing fails")
        names = {os.path.relpath(p, PLUGINS) for p in sends}
        self.assertIn(os.path.join("frontier-founder", "skills", "seed-investors", "outreach.md"), names)
        self.assertIn(os.path.join("board-deck", "skills", "board-deck-builder", "SKILL.md"), names)
        self.assertEqual(problems, [])

    def test_a_send_file_without_the_gate_fails(self):
        with tempfile.TemporaryDirectory() as d:
            with open(os.path.join(d, "SKILL.md"), "w", encoding="utf-8") as fh:
                fh.write("Draft the investor update and send it from Gmail.\n")
            sends, problems = scan([d])
            self.assertEqual(len(sends), 1)
            self.assertEqual(len(problems), 2)

    def test_a_reply_match_fails(self):
        with tempfile.TemporaryDirectory() as d:
            with open(os.path.join(d, "notes.md"), "w", encoding="utf-8") as fh:
                fh.write("Ask: Send these? Reply yes or no.\n")
            self.assertEqual(len(scan([d])[1]), 1)


if __name__ == "__main__":
    unittest.main()
