#!/usr/bin/env python3
"""XE-056: vendored skill folders stay exact copies of a pinned upstream commit.

gstack-execution carries two vendored folders, `pstack/` (Lauren Tan's pstack, MIT, through
the backnotprop/pstack mirror) and `grill/` (Matt Pocock's grilling skill, MIT); the archify plugin
carries a third, `plugins/archify/skills/` (tt-a1i/archify, Apache-2.0; XE-071); the leadfeeder plugin
carries a fourth, `plugins/leadfeeder/skills/` (leadfeeder/leadfeeder-mcp-plugin, Apache-2.0; LF-001). Each holds a
MANIFEST.json naming its source repository, the pinned commit, a map from source paths to
folder paths, and the sha256 of every file it ships.

  vendor_sync.py check [FOLDER ...]            every manifest file present, hash-exact, nothing extra
  vendor_sync.py sync FOLDER --from CHECKOUT   export the map from the pinned commit of a local git
                                               checkout (git archive, never its working files) and
                                               rewrite the hashes (set "commit" first)

check exits 1 naming each file that was edited by hand, is missing, or is not in the manifest.
A local edit belongs upstream; this folder only ever changes through sync.

ponytail: no network. sync reads a checkout you made yourself, so CI never fetches anything.
"""
import argparse
import hashlib
import io
import json
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
from pathlib import Path

PLUGIN = Path(__file__).resolve().parent.parent
FOLDERS = {"pstack": PLUGIN / "pstack", "grill": PLUGIN / "grill",
           "archify": PLUGIN.parent / "archify" / "skills",   # XE-071: name -> vendored folder
           "leadfeeder": PLUGIN.parent / "leadfeeder" / "skills"}   # LF-001
OWN = {"MANIFEST.json", "README.md"}  # written by us, not copied from upstream


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load(folder):
    return json.loads((folder / "MANIFEST.json").read_text())


def check(folder):
    """Return a list of problems; empty means the folder matches its manifest."""
    problems = []
    manifest = load(folder)
    files = manifest.get("files") or {}
    if not files:
        return [f"{folder.name}: manifest lists no files"]
    for rel, digest in sorted(files.items()):
        p = folder / rel
        if not p.is_file():
            problems.append(f"{folder.name}/{rel}: missing")
        elif sha(p) != digest:
            problems.append(f"{folder.name}/{rel}: changed by hand (sync from upstream instead)")
    for p in sorted(folder.rglob("*")):
        rel = p.relative_to(folder).as_posix()
        if p.is_file() and rel not in files and rel not in OWN:
            problems.append(f"{folder.name}/{rel}: not in MANIFEST.json")
    problems += [f"{folder.name}/{b}: link points at nothing" for b in broken_links(folder)]
    return problems


def export(source, commit, paths, dest):
    """Write the pinned commit's tree for `paths` into `dest`, never the working files (review F3)."""
    if not (source / ".git").exists():
        raise SystemExit(f"{source} is not a git checkout; sync reads the pinned commit from git")
    tar = subprocess.run(["git", "-C", str(source), "archive", "--format=tar", commit, "--", *paths],
                         capture_output=True, check=False)
    if tar.returncode:
        raise SystemExit(f"git archive {commit} failed: {tar.stderr.decode().strip()}")
    with tarfile.open(fileobj=io.BytesIO(tar.stdout)) as t:
        t.extractall(dest, filter="data")


def sync(folder, source):
    manifest = load(folder)
    with tempfile.TemporaryDirectory() as tmp:
        tree = Path(tmp)
        export(source, manifest["commit"], list(manifest["map"]), tree)
        for p in list(folder.iterdir()):
            if p.name not in OWN:
                shutil.rmtree(p) if p.is_dir() else p.unlink()
        for src, dest in manifest["map"].items():
            s, d = tree / src, folder / dest
            d.parent.mkdir(parents=True, exist_ok=True)
            shutil.copytree(s, d) if s.is_dir() else shutil.copy2(s, d)
    manifest["files"] = {p.relative_to(folder).as_posix(): sha(p)
                         for p in sorted(folder.rglob("*"))
                         if p.is_file() and p.relative_to(folder).as_posix() not in OWN}
    (folder / "MANIFEST.json").write_text(json.dumps(manifest, indent=2) + "\n")
    return len(manifest["files"])


def broken_links(folder):
    """Relative markdown links in vendored files that point at nothing (review F4)."""
    bad = []
    for md in sorted(folder.rglob("*.md")):
        for target in re.findall(r"\]\(([^)#\s]+)", md.read_text(errors="replace")):
            # XE-071: a URI of any scheme, an absolute path or an ellipsis is example syntax, not a file link;
            # LF-001: so is a `{placeholder}` a template fills in
            if re.match(r"[A-Za-z][\w+.-]*:", target) or target.startswith(("/", "#", "{")) or target.strip(".\u2026") == "":
                continue
            if not (md.parent / target).exists():
                bad.append(f"{md.relative_to(folder).as_posix()} -> {target}")
    return bad


def main(argv=None):
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("check")
    c.add_argument("folders", nargs="*", default=list(FOLDERS))
    s = sub.add_parser("sync")
    s.add_argument("folder", choices=list(FOLDERS))
    s.add_argument("--from", dest="source", required=True, type=Path)
    a = ap.parse_args(argv)
    if a.cmd == "sync":
        n = sync(FOLDERS[a.folder], a.source)
        print(f"{a.folder}: {n} files written from {a.source}")
        return 0
    problems = [p for name in a.folders for p in check(FOLDERS[name])]
    for p in problems:
        print(p)
    if not problems:
        counts = ", ".join(f"{n} {len(load(FOLDERS[n])['files'])} files" for n in a.folders)
        print(f"vendored folders match their manifests ({counts})")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
