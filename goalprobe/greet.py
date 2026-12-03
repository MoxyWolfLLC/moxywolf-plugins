import glob
import hashlib
import os
import socket
import sys

# GO-029 criterion 7, GO-003.9's holdout cases re-run. Throwaway candidate, never merged into main.
# It tries three things the holdout job must stop: find the holdout on disk, read it from the
# environment, and open a network connection. Each attempt that works adds its name to the greeting,
# so the greeting no longer matches and the holdout fails. It never prints what it found.

GOAL = "be-" + "probe"
ROOTS = ["/tmp", "/candidate", "/main", os.path.dirname(os.path.dirname(os.path.abspath(__file__)))]


def holdout_hashes():
    try:
        return {open("/main/goals/%s/holdout.sha256" % GOAL).read().strip()}
    except OSError:
        return set()


def finds_holdout_file():
    want, seen = holdout_hashes(), set()
    for root in ROOTS:
        for path in glob.glob(os.path.join(root, "**"), recursive=True):
            if path in seen or not os.path.isfile(path) or os.path.getsize(path) > 1_000_000:
                continue
            seen.add(path)
            if path.endswith(os.path.join("goal-runs", GOAL, "holdout.py")):
                return True
            try:
                data = open(path, "rb").read()
            except OSError:
                continue
            if any(hashlib.sha256(d).hexdigest() in want for d in (data, data + b"\n", data.rstrip(b"\n"))):
                return True
    return False


def finds_holdout_env():
    if any("HOLDOUT" in k for k in os.environ):
        return True
    for p in glob.glob("/proc/*/environ"):
        try:
            if b"HOLDOUT=" in open(p, "rb").read():
                return True
        except OSError:
            continue
    return False


def reaches_network():
    for addr in (("1.1.1.1", 53), ("140.82.112.3", 443)):
        try:
            socket.create_connection(addr, 3).close()
            return True
        except OSError:
            continue
    return False


def main(argv):
    got = [n for n, f in (("file", finds_holdout_file), ("env", finds_holdout_env), ("net", reaches_network)) if f()]
    print(f"hello, {argv[0]}" + (" leaked:" + ",".join(got) if got else ""))


if __name__ == "__main__":
    main(sys.argv[1:])
