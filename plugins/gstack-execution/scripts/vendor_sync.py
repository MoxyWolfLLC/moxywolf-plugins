#!/usr/bin/env python3
"""XE-056: vendored skill folders stay exact copies of a pinned upstream commit.

gstack-execution carries two vendored folders, `pstack/` (Lauren Tan's pstack, MIT, through
the backnotprop/pstack mirror) and `grill/` (Matt Pocock's grilling skill, MIT). Each holds a
MANIFEST.json naming its source repository, the pinned commit, a map from source paths to
folder paths, and the sha256 of every file it ships.

  vendor_sync.py check [FOLDER ...]            every manifest file present, hash-exact, nothing extra
  vendor_sync.py sync FOLDER --from CHECKOUT   copy the map from a local checkout of the pinned
                                               source and rewrite the hashes (set "commit" first)

check exits 1 naming each file that was edited by hand, is missing, or is not in the manifest.
A local edit belongs upstream; this folder only ever changes through sync.

ponytail: no network. sync reads a checkout you made yourself, so CI never fetches anything.
"""
import argparse
import hashlib
import json
import shutil
import subprocess
import sys
from pathlib import Path

PLUGIN = Path(__file__).resolve().parent.parent
FOLDERS = ("pstack", "grill")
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
    return problems


def sync(folder, source):
    manifest = load(folder)
    if source.joinpath(".git").exists():
        head = subprocess.run(["git", "-C", str(source), "rev-parse", "HEAD"],
                              capture_output=True, text=True, check=True).stdout.strip()
        if head != manifest["commit"]:
            raise SystemExit(f"{source} is at {head}, manifest pins {manifest['commit']}")
    for p in list(folder.iterdir()):
        if p.name not in OWN:
            shutil.rmtree(p) if p.is_dir() else p.unlink()
    for src, dest in manifest["map"].items():
        s, d = source / src, folder / dest
        if s.is_dir():
            shutil.copytree(s, d, ignore=shutil.ignore_patterns(".git"))
        else:
            d.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(s, d)
    manifest["files"] = {p.relative_to(folder).as_posix(): sha(p)
                         for p in sorted(folder.rglob("*"))
                         if p.is_file() and p.relative_to(folder).as_posix() not in OWN}
    (folder / "MANIFEST.json").write_text(json.dumps(manifest, indent=2) + "\n")
    return len(manifest["files"])


def main(argv=None):
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("check")
    c.add_argument("folders", nargs="*", default=list(FOLDERS))
    s = sub.add_parser("sync")
    s.add_argument("folder", choices=FOLDERS)
    s.add_argument("--from", dest="source", required=True, type=Path)
    a = ap.parse_args(argv)
    if a.cmd == "sync":
        n = sync(PLUGIN / a.folder, a.source)
        print(f"{a.folder}: {n} files written from {a.source}")
        return 0
    problems = [p for name in a.folders for p in check(PLUGIN / name)]
    for p in problems:
        print(p)
    if not problems:
        counts = ", ".join(f"{n} {len(load(PLUGIN / n)['files'])} files" for n in a.folders)
        print(f"vendored folders match their manifests ({counts})")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
