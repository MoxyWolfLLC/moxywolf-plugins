"""FF-001.2: compare each copied seed-skill file's git blob hash with upstream's at the pinned commit.

  python3 compare_upstream.py <upstream checkout at the pinned commit>

Upstream's paths and blob ids come from the pinned commit's tree (`git ls-tree`), not from the checkout's
working files. Prints one line per file (same, MISMATCH, MISSING here, ADDED here), a unified diff of each
mismatch against upstream's blob, then a summary. Exits 0 only when
seed-terms/SKILL.md is the one mismatch, nothing upstream is missing here, and the one added file is
seed-investors/outreach.md (FF-001's third clarification). Run it through check_ledger.py.
"""
import difflib
import hashlib
import os
import subprocess
import sys

PIN = "fde88957238bd3bc28e80e1fe0b252a64507b108"
FF = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FOLDERS = ["seed-terms", "seed-dataroom", "seed-coach", "seed-investors"]
TESTS = ["_load.py", "test_terms.py", "test_dataroom.py", "test_coach.py", "test_investors.py"]
EXPECTED_MISMATCH = {"skills/seed-terms/SKILL.md"}
EXPECTED_ADDED = {"skills/seed-investors/outreach.md"}


def blob(path):
    with open(path, "rb") as fh:
        data = fh.read()
    return hashlib.sha1(b"blob %d\0" % len(data) + data).hexdigest()


def walk(root):
    for base, dirs, names in os.walk(root):
        dirs[:] = [d for d in dirs if d != "__pycache__"]
        for n in names:
            if not n.endswith(".pyc"):
                yield os.path.relpath(os.path.join(base, n), root)


def git(*args):
    return subprocess.run(["git", "-C", UP, *args], capture_output=True, check=True).stdout


def pinned_tree():
    """{upstream path: blob id} for every file at the pinned commit."""
    out = {}
    for line in git("ls-tree", "-r", "-z", PIN).decode().split("\0"):
        if line:
            meta, path = line.split("\t", 1)
            out[path] = meta.split()[2]
    return out


def pairs(tree):
    """{path here (relative to the plugin): path upstream (relative to its root)}"""
    m = {"LICENSE.seed-skill": "LICENSE"}
    m.update({f"skills/tests/{t}": f"tests/{t}" for t in TESTS})
    for f in FOLDERS:
        for up, here in ((f, f"skills/{f}"), (f"tests/fixtures/{f}", f"skills/tests/fixtures/{f}")):
            for path in tree:
                if path.startswith(up + "/"):
                    m[f"{here}/{path[len(up) + 1:]}"] = path
    return m


def main():
    tree = pinned_tree()
    m = pairs(tree)
    mismatch, missing = set(), set()
    for here, up in sorted(m.items()):
        p = os.path.join(FF, here)
        if not os.path.exists(p):
            missing.add(here)
            print(f"MISSING here  {here}")
            continue
        same = blob(p) == tree[up]
        print(f"{'same' if same else 'MISMATCH':<13} {here}  {blob(p)[:12]}")
        if not same:
            mismatch.add(here)
            theirs = git("cat-file", "blob", tree[up]).decode("utf-8", "replace").splitlines(keepends=True)
            with open(p, encoding="utf-8", errors="replace") as fh:
                ours = fh.readlines()
            sys.stdout.writelines(difflib.unified_diff(theirs, ours, f"upstream/{up}@{PIN[:7]}", f"here/{here}"))
    copied = {f"skills/{f}/{rel}" for f in FOLDERS for rel in walk(os.path.join(FF, "skills", f))}
    added = copied - set(m)
    for a in sorted(added):
        print(f"ADDED here    {a}  (not upstream)")
    print(f"compared {len(m)} upstream file(s) at {PIN}: {len(m) - len(mismatch) - len(missing)} same, "
          f"{len(mismatch)} mismatch {sorted(mismatch)}, {len(missing)} missing, {len(added)} added {sorted(added)}")
    ok = mismatch == EXPECTED_MISMATCH and not missing and added == EXPECTED_ADDED
    print("PASS: seed-terms/SKILL.md is the only mismatch" if ok else "FAIL")
    return 0 if ok else 1


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    UP = os.path.abspath(sys.argv[1])
    sys.exit(main())
