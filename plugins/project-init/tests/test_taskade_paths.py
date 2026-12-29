"""SM-008: no plugin home sends team rules, gate decisions or design mirrors to Taskade.

The team rules left `Taskade/_Shared Files/_shared-memory/` (SM-007) and the gate log left
`Taskade/_Shared Files/_gate-log/` (SM-008), both for `GitHub/Projects/`. Design mirrors go to the
project's workspace from its instructions, never to a hardcoded `Taskade/<project>/06`.

Every tracked file whose bytes decode as text is examined, whatever its extension. Exempt are the
records of what was, scoped as narrowly as criterion 2 allows: in DESIGN.md only the SM-007 and
SM-008 sections and the Amendments log; in plugin.json and marketplace.json only the changelog
clauses inside a `description`, each of which starts at a version tag (`v0.41.0: ...`), while the
description's untagged lead, its current text, is scanned; the conformance plan and docs/evidence as whole dated records;
and this test and SM-007's, which name the strings on purpose. Zero examined fails (EV-001).

ponytail: `git ls-files` plus a substring scan. No AST, no config.
"""
import json
import re
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
OLD_PATHS = ["Taskade/_Shared Files/_shared-memory", "Taskade/_Shared Files/_gate-log"]
MIRROR = "Taskade/<project>/06"
GSTACK = "plugins/gstack-execution/"
SELF = {"plugins/project-init/tests/test_taskade_paths.py", "plugins/project-init/tests/test_shared_memory_home.py"}
WHOLE_RECORDS = {"PLUGIN-CONFORMANCE-AND-MIGRATION-PLAN.md"}
RECORD_PREFIXES = ("docs/evidence/",)
DESIGN_HISTORY = ("### SM-007", "### SM-008")


def text_of(path):
    data = path.read_bytes()
    if b"\0" in data[:8192]:
        return None
    try:
        return data.decode("utf-8")
    except UnicodeDecodeError:
        return None


VERSION_TAG = re.compile(r"(?=\bv\d+\.\d+\.\d+\b)")


def current_text(description):
    """A description minus its changelog clauses: every segment that starts at a version tag."""
    return "".join(seg for seg in VERSION_TAG.split(description) if not re.match(r"v\d+\.\d+\.\d+\b", seg))


def without_changelogs(node):
    if isinstance(node, dict):
        return {k: current_text(v) if k == "description" and isinstance(v, str) else without_changelogs(v)
                for k, v in node.items()}
    if isinstance(node, list):
        return [without_changelogs(v) for v in node]
    return node


def scannable_lines(rel, text):
    """(line number, line) pairs subject to the check, after the history exemptions."""
    if rel.endswith("plugin.json") or rel.endswith("marketplace.json"):
        stripped = json.dumps(without_changelogs(json.loads(text)), indent=1, ensure_ascii=False)
        return list(enumerate(stripped.splitlines(), 1))
    if rel == "DESIGN.md":
        out, exempt = [], False
        for n, line in enumerate(text.splitlines(), 1):
            if line.startswith("## "):
                exempt = line.startswith("## Amendments log")
            elif line.startswith("### "):
                exempt = line.startswith(DESIGN_HISTORY)
            if not exempt:
                out.append((n, line))
        return out
    return list(enumerate(text.splitlines(), 1))


def hits_in(rel, line):
    found = [s for s in OLD_PATHS if s in line]
    if rel.startswith(GSTACK) and MIRROR in line:
        found.append(MIRROR)
    return found


def scan(root):
    # -z: without it git quotes any path with a non-ASCII byte ("06 – Engineering"), and the quoted
    # name matches no file on disk, so the file would be skipped silently.
    out = subprocess.run(["git", "ls-files", "-z"], cwd=root, capture_output=True, check=True).stdout
    examined, hits = 0, []
    for rel in (r.decode("utf-8") for r in out.split(b"\0") if r):
        if rel in SELF or rel in WHOLE_RECORDS or rel.startswith(RECORD_PREFIXES):
            continue
        p = root / rel
        if not p.is_file():
            continue
        text = text_of(p)
        if text is None:
            continue
        examined += 1
        for n, line in scannable_lines(rel, text):
            hits += [f"{rel}:{n}: {s}" for s in hits_in(rel, line)]
    return examined, hits


class TaskadePaths(unittest.TestCase):
    def test_no_home_names_an_old_taskade_path(self):
        examined, hits = scan(ROOT)
        print(f"examined {examined} files, {len(hits)} old Taskade path references")
        self.assertGreater(examined, 0, "examined nothing")
        self.assertEqual(hits, [])

    def test_the_check_catches_each_string(self):
        for s in OLD_PATHS:
            self.assertEqual(hits_in("README.md", f"run `python3 \"{s}/x.py\"`"), [s])
        self.assertEqual(hits_in(GSTACK + "README.md", f"mirror at `{MIRROR} – Engineering/`"), [MIRROR])
        self.assertEqual(hits_in("plugins/project-init/README.md", f"`{MIRROR}`"), [])

    def test_discovery_reaches_any_text_file_and_only_history_is_exempt(self):
        old = OLD_PATHS[1]
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            files = {
                "Makefile": f"log: {old}\n",                                   # no extension
                "notes.rst": f"see {old}\n",                                   # unlisted extension
                "06 – Engineering/spec.md": f"see {old}\n",                     # name git would quote
                "plugins/x/.claude-plugin/plugin.json": json.dumps({"description": f"Current text. v1.2.0: was {old}.", "homepage": "h"}),
                "plugins/y/.claude-plugin/plugin.json": json.dumps({"description": f"Reads {old}. v1.2.0: earlier."}),
                "DESIGN.md": f"## Items\n### SM-008 x\n{old}\n### XX-001 y\n{old}\n## Amendments log\n- {old}\n",
                "docs/evidence/e.md": old,
                "blob.bin": "\0" + old,
            }
            for rel, body in files.items():
                (root / rel).parent.mkdir(parents=True, exist_ok=True)
                (root / rel).write_text(body)
            subprocess.run(["git", "init", "-q"], cwd=root, check=True)
            subprocess.run(["git", "add", "-A"], cwd=root, check=True)
            examined, hits = scan(root)
        self.assertEqual(examined, 6)
        self.assertEqual(sorted(h.split(":")[0] for h in hits),
                         ["06 – Engineering/spec.md", "DESIGN.md", "Makefile", "notes.rst",
                          "plugins/y/.claude-plugin/plugin.json"])
        self.assertIn("DESIGN.md:5:", " ".join(hits))


# SM-013: no file under plugins/ names Taskade, or an absolute Drive path, outside the records of what was.
PLUGIN_SELF = SELF | {"plugins/project-init/tests/test_drive_roots.py", "plugins/project-init/tests/test_github_root.py"}
ABS_DRIVE = re.compile(r"/Users/[^/`\s]+/Library/CloudStorage/GoogleDrive-")


def current_lines(rel, text):
    """Lines subject to SM-013: plugin.json minus its changelog clauses, a README minus its Version History,
    a standing rule minus its source, the correction it came from, kept word for word (XE-082.7)."""
    if rel.endswith("plugin.json"):
        return scannable_lines(rel, text)
    if rel.endswith("README.md"):
        out, history = [], False
        for n, line in enumerate(text.splitlines(), 1):
            if line.startswith("## "):
                history = line.lower().startswith("## version history")
            if not history:
                out.append((n, line))
        return out
    if rel.startswith("plugins/gstack-execution/rules/"):
        return [(n, x) for n, x in enumerate(text.splitlines(), 1) if not x.startswith("x-moxywolf-source: ")]
    return list(enumerate(text.splitlines(), 1))


def sm013_hits(rel, line):
    found = []
    if "taskade" in line.lower():
        found.append("Taskade")
    if ABS_DRIVE.search(line):
        found.append("absolute Drive path")
    return found


def scan_plugins(root):
    out = subprocess.run(["git", "ls-files", "-z", "plugins"], cwd=root, capture_output=True, check=True).stdout
    examined, hits = 0, []
    for rel in (r.decode("utf-8") for r in out.split(b"\0") if r):
        if rel in PLUGIN_SELF:
            continue
        p = root / rel
        if not p.is_file():
            continue
        text = text_of(p)
        if text is None:
            continue
        examined += 1
        for n, line in current_lines(rel, text):
            hits += [f"{rel}:{n}: {h}" for h in sm013_hits(rel, line)]
    return examined, hits


class NoTaskadeInPlugins(unittest.TestCase):
    def test_no_plugin_names_taskade_or_an_absolute_drive_path(self):
        examined, hits = scan_plugins(ROOT)
        print(f"examined {examined} plugin files, {len(hits)} Taskade or absolute Drive path references")
        self.assertGreater(examined, 0, "examined nothing")
        self.assertEqual(hits, [])

    def test_the_check_catches_each_string_and_spares_history(self):
        self.assertEqual(sm013_hits("x.md", "sprint data (Taskade)"), ["Taskade"])
        self.assertEqual(sm013_hits("x.md", "`/Users/someone/Library/CloudStorage/GoogleDrive-a@b.com/Shared drives/GitHub`"),
                         ["absolute Drive path"])
        self.assertEqual(sm013_hits("x.md", "`Shared drives/GitHub`"), [])
        readme = "# x\n## Usage\nuse Taskade\n## Version history\n- 0.1.0: Taskade era\n## Notes\nok\n"
        self.assertEqual([n for n, l in current_lines("plugins/x/README.md", readme) if sm013_hits("", l)], [3])
        rule = 'title: "Taskade"\nx-moxywolf-source: "Taskade, in 2026"\nx-moxywolf-check: "Taskade"\n'
        self.assertEqual([n for n, _ in current_lines("plugins/gstack-execution/rules/x.md", rule)], [1, 3])


if __name__ == "__main__":
    unittest.main()
