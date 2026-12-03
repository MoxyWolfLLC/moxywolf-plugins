"""FF-001.4: the copied seed skills import only the standard library, add no dependency file, and the
docs say the set is never installed from upstream with /plugin marketplace add."""
import ast
import os
import sys
import unittest

FF = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
COPIED = ["seed-terms", "seed-dataroom", "seed-coach", "seed-investors"]
DEP_FILES = {"requirements.txt", "pyproject.toml", "Pipfile", "Pipfile.lock", "poetry.lock",
             "package.json", "package-lock.json", "uv.lock", "setup.py", "setup.cfg"}


def imports(path):
    with open(path, encoding="utf-8") as fh:
        tree = ast.parse(fh.read(), path)
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for a in node.names:
                yield a.name.split(".")[0]
        elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
            yield node.module.split(".")[0]


class Imports(unittest.TestCase):
    def test_copied_skills_import_only_stdlib(self):
        examined, bad = 0, []
        for folder in COPIED:
            for base, dirs, names in os.walk(os.path.join(FF, "skills", folder)):
                dirs[:] = [d for d in dirs if d != "__pycache__"]
                for n in names:
                    if n.endswith(".py"):
                        examined += 1
                        p = os.path.join(base, n)
                        bad += [f"{p}: {m}" for m in imports(p) if m not in sys.stdlib_module_names]
        print(f"import check: examined {examined} .py file(s)", file=sys.stderr)
        self.assertGreater(examined, 0)
        self.assertEqual(bad, [])

    def test_no_dependency_file(self):
        found = [os.path.join(b, n) for b, _, ns in os.walk(FF) for n in ns if n in DEP_FILES]
        self.assertEqual(found, [])

    def test_docs_forbid_the_upstream_install_path(self):
        for name in ("NOTICE", "README.md"):
            with open(os.path.join(FF, name), encoding="utf-8") as fh:
                self.assertIn("/plugin marketplace add", fh.read(), name)


if __name__ == "__main__":
    unittest.main()
