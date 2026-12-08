"""The property check says on standard error when it skips an item (XE-066)."""
import subprocess
import sys
import tempfile
from pathlib import Path

CHECK = str(Path(__file__).with_name("property_check.py"))
SKIPPED = """# Design
### A1 – No properties here

Plain item text.
"""
CHECKED = """# Design
### A1 – Retry state machine
Properties: not applicable, nothing here holds state
"""


def run(text):
    with tempfile.TemporaryDirectory() as t:
        f = Path(t) / "DESIGN.md"
        f.write_text(text, encoding="utf-8")
        r = subprocess.run([sys.executable, CHECK, "check", str(f), "--items", "A1"], capture_output=True, text=True)
        return r.returncode, r.stdout, r.stderr


def test_an_item_with_no_properties_line_is_reported_as_skipped():
    rc, out, err = run(SKIPPED)
    assert rc == 0 and out == "" and err.strip() == "skipped A1: no Properties line", (rc, out, err)


def test_an_item_with_a_properties_line_is_checked_as_before():
    rc, out, err = run(CHECKED)
    assert rc == 0 and out == "" and err == "", (rc, out, err)


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    for fn in tests:
        fn(); print(f"ok  {fn.__name__}")
    print(f"\n{len(tests)} passed")
