"""SM-015: account_handoff.py against a fake `gh` and real `git` on a local repository, and the skill text that calls it.

The fake keeps every call it gets, so a refusal is proved by a count of zero writes, not by its message.
"""
import base64
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

PLUGIN = Path(__file__).resolve().parents[1]
SCRIPT = PLUGIN / "scripts" / "account_handoff.py"
SHA = "a" * 40
BODY = "## Goal\nG\n\n## Done so far\nD\n\n## Next step\nN\n\n## Access\nA\n\n## Watch out for\nW\n"
# Stands in for the validator on the agents branch: it checks the id against the file name, as that one does.
VALIDATOR = """import re, sys, pathlib
p = pathlib.Path(sys.argv[1]); t = p.read_text()
ok = f"id: {p.stem}\\n" in t and "REJECT" not in t
print("ok" if ok else "FAIL"); sys.exit(0 if ok else 1)
"""
FAKE = """#!{py}
import base64, json, os, subprocess, sys
s = json.load(open(os.environ["FAKE_GH"]))
a = sys.argv[1:]
method, path = a[2], a[3]
data = json.load(sys.stdin) if "--input" in a else None
open(os.environ["FAKE_GH"] + ".log", "a").write(json.dumps([method, path, data]) + "\\n")
if any(method == f[0] and f[1] in path for f in s.get("fail", [])):
    sys.exit("HTTP 403")
if "/git/matching-refs/heads/" in path:
    ref = "refs/heads/" + path.split("/git/matching-refs/heads/")[1]
    out = subprocess.run(["git", "-C", s["origin"], "for-each-ref", "--format=%(refname)", ref], capture_output=True, text=True).stdout
    print(json.dumps([{{"ref": x}} for x in out.split()])); sys.exit()
if "&head=MoxyWolfLLC:claude/" in path:
    print(json.dumps(s.get("made", []))); sys.exit()
if method == "GET" and path not in s["get"]:
    sys.exit("HTTP 404 " + path)
print(json.dumps(s["get"][path] if method == "GET" else {{"html_url": "https://github.com/x/pull/9"}}))
"""
R = "repos/MoxyWolfLLC/Projects"


def blob(text):
    return {"content": base64.b64encode(text.encode()).decode()}


class Send(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.d = Path(self.tmp.name)
        (self.d / "bin").mkdir()
        g = self.d / "bin" / "gh"
        g.write_text(FAKE.format(py=sys.executable))
        g.chmod(0o755)
        self.state = {"get": {
            f"{R}/contents/_agent2agent/cards?ref=agents": [{"name": n} for n in ("rook.md", "cowork-moxywolf.md", "cowork-opencontrols.md")],
            f"{R}/contents/_agent2agent/cards/cowork-moxywolf.md?ref=agents": blob("---\nname: cowork-moxywolf\ngithub: owner\n---\n"),
            f"{R}/contents/_agent2agent/validate_message.py?ref=agents": blob(VALIDATOR),
            f"{R}/contents?ref=main": [{"name": "MW Plugins", "type": "dir"}, {"name": "README.md", "type": "file"}],
            f"{R}/pulls?state=all&base=agent2agent&per_page=100": [],
            f"repos/o/r/commits/{SHA}": {"sha": SHA},
            "user": {"login": "owner", "id": 7}}}
        self.origin = self.d / "origin.git"
        self.state["origin"] = str(self.origin)
        (self.d / ".gitconfig").write_text(
            f'[url "file://{self.origin}"]\n\tinsteadOf = https://github.com/MoxyWolfLLC/Projects.git\n'
            "[user]\n\tname = seed\n\temail = seed@example.com\n")
        self.env = {**{k: v for k, v in os.environ.items() if not k.startswith("GIT_")}, "HOME": str(self.d),
                    "PATH": f"{self.d / 'bin'}:{os.environ['PATH']}", "FAKE_GH": str(self.d / "s.json")}
        seed = self.d / "seed"
        self.git("init", "-q", "--bare", str(self.origin))
        self.git("-C", str(self.origin), "config", "uploadpack.allowFilter", "true")
        self.git("init", "-q", "-b", "agent2agent", str(seed))
        (seed / "_agent2agent/log").mkdir(parents=True)
        (seed / "_agent2agent/log/old.md").write_text("old\n")
        (seed / "other.txt").write_text("other\n")
        self.git("-C", str(seed), "add", "-A")
        self.git("-C", str(seed), "commit", "-qm", "seed")
        self.git("-C", str(seed), "push", "-q", str(self.origin), "agent2agent")

    def git(self, *a):
        r = subprocess.run(["git", *a], capture_output=True, text=True, env=self.env)
        self.assertEqual(r.returncode, 0, r.stderr)
        return r.stdout.strip()

    def refs(self):
        return dict(reversed(x.split()) for x in self.git("-C", str(self.origin), "show-ref").splitlines())

    def tearDown(self):
        self.tmp.cleanup()

    def run_(self, *extra, body=BODY, **over):
        (self.d / "s.json").write_text(json.dumps(self.state))
        (self.d / "s.json.log").write_text("")
        (self.d / "body.md").write_text(body)
        before = self.refs()
        args = {"to": "opencontrols", "project": "MW Plugins", "task": "fix-it", "body": str(self.d / "body.md"),
                "ref": f"o/r:main:{SHA}", **over}
        r = subprocess.run([sys.executable, str(SCRIPT), "send", *[x for k, v in args.items() for x in (f"--{k}", v)], *extra],
                           capture_output=True, text=True, env=self.env)
        calls = [json.loads(x) for x in (self.d / "s.json.log").read_text().splitlines()]
        self.pushed = {k: v for k, v in self.refs().items() if before.get(k) != v}
        self.writes = [c for c in calls if c[0] != "GET"] + sorted(self.pushed)
        return r

    def refused(self, why, *extra, **kw):
        r = self.run_(*extra, **kw)
        self.assertEqual((r.returncode, self.writes), (2, []), r.stderr)
        self.assertIn(why, r.stderr)
        return r

    # 1, 2, 4
    def test_one_branch_one_file_one_pull_request(self):
        r = self.run_()
        self.assertEqual(r.returncode, 0, r.stderr)
        (m, p, pr), branch = self.writes
        self.assertEqual((m, p), ("POST", f"{R}/pulls"))
        self.assertTrue(branch.startswith("refs/heads/claude/handoff-fix-it-"))
        self.assertEqual((pr["title"], pr["base"], "refs/heads/" + pr["head"]), ("handoff to opencontrols: fix-it", "agent2agent", branch))
        o = ("-C", str(self.origin))
        status, path = self.git(*o, "diff", "--name-status", "agent2agent", branch).split("\t")
        name = re.fullmatch(r"_agent2agent/log/(\d{8}T\d{6}Z--cowork-moxywolf--handoff--fix-it--[0-9a-f]{6})\.md", path)
        self.assertEqual(status, "A")
        self.assertTrue(name, path)
        self.assertEqual(self.git(*o, "log", "--format=%an %ae %cn %ce", f"agent2agent..{branch}"),
                         "owner 7+owner@users.noreply.github.com owner 7+owner@users.noreply.github.com")
        text = self.git(*o, "show", f"{branch}:{path}") + "\n"
        for line in (f"id: {name[1]}", f"task: {name[1]}", "from: cowork-moxywolf", "to: cowork-opencontrols", "type: handoff",
                     "state: submitted", "project: MW Plugins", "  - repo: o/r", "    branch: main", f"    commit: {SHA}"):
            self.assertIn(line + "\n", text)
        self.assertTrue(text.endswith(BODY))
        self.assertIn("https://github.com/x/pull/9", r.stdout)

    def test_a_third_account_needs_from(self):
        self.state["get"][f"{R}/contents/_agent2agent/cards?ref=agents"].append({"name": "cowork-third.md"})
        self.refused("--from")
        self.assertEqual(self.run_("--from", "moxywolf").returncode, 0)
        self.refused("nobody", "--from", "nobody")
        self.refused("opencontrols", "--from", "opencontrols")

    # 3
    def test_refusals_write_nothing(self):
        self.refused("no card for the account dorian", to="dorian")
        self.refused("top-level folder", project="README.md")
        for slug in ("Fix", "a--b", "-a", "a b", "a/b"):
            self.refused("--task", f"--task={slug}")
        self.refused("--ref must be", ref=f"o/r:main:{SHA[:7]}")
        self.refused("doesn't resolve", ref=f"o/r:main:{'c' * 40}")
        self.refused("validator refused", body=BODY.replace("\nN\n", "\nREJECT\n"))

    def test_the_body_needs_every_section_filled(self):
        for bad in ("", BODY.replace("## Access\nA\n\n", ""), BODY.replace("\nN\n", "\n\n"), "intro\n" + BODY, BODY + "## More\nx\n"):
            self.refused("needs these sections", body=bad)

    def test_another_login_is_refused(self):
        self.state["get"]["user"]["login"] = "someone"
        self.refused("signed in as someone")

    def test_a_secret_is_refused_and_not_shown(self):
        s = "ghp_" + "x" * 36
        r = self.refused("secret", body=BODY.replace("\nA\n", f"\n{s}\n"))
        self.assertNotIn(s, r.stdout + r.stderr)

    def test_a_handoff_already_sent_is_refused_even_once_merged(self):
        self.state["get"][f"{R}/pulls?state=all&base=agent2agent&per_page=100"] = [
            {"title": "handoff to opencontrols: fix-it", "state": "closed", "html_url": "https://github.com/x/pull/3"}]
        self.refused("pull/3")

    # 4
    def test_a_failed_pull_request_names_the_branch(self):
        self.state["fail"] = [["POST", "/pulls"]]
        r = self.run_()
        self.assertEqual((r.returncode, len(self.pushed)), (4, 1))
        self.assertRegex(r.stderr, r"created: the branch claude/handoff-fix-it-\w{6}, with the message on it\n")

    def test_a_refused_push_opens_no_pull_request(self):
        hook = self.origin / "hooks/pre-receive"
        hook.parent.mkdir(exist_ok=True)
        hook.write_text("#!/bin/sh\nexit 1\n")
        hook.chmod(0o755)
        r = self.run_()
        self.assertEqual((r.returncode, self.writes), (4, []))
        self.assertIn("created: nothing", r.stderr)

    def test_a_push_that_landed_but_lost_its_answer_names_the_branch(self):
        real = shutil.which("git")
        w = self.d / "bin/git"
        w.write_text(f'#!/bin/sh\n{real} "$@"; rc=$?\ncase "$*" in *" push "*) exit 1;; esac\nexit $rc\n')
        w.chmod(0o755)
        r = self.run_()
        self.assertEqual((r.returncode, len(self.pushed)), (4, 1))
        self.assertRegex(r.stderr, r"created: the branch claude/handoff-fix-it-\w{6}, with the message on it\n")

    def test_a_pull_request_that_landed_but_lost_its_answer_is_named(self):
        self.state.update(fail=[["POST", "/pulls"]], made=[{"html_url": "https://github.com/x/pull/9"}])
        r = self.run_()
        self.assertEqual(r.returncode, 4)
        self.assertIn("and its pull request https://github.com/x/pull/9", r.stderr)

    def test_when_the_lookup_fails_too_it_says_unknown(self):
        self.state["fail"] = [["POST", "/pulls"], ["GET", "/git/matching-refs/"]]
        r = self.run_()
        self.assertEqual(r.returncode, 4)
        self.assertRegex(r.stderr, r"created: unknown, .* the branch claude/handoff-fix-it-\w{6} ")

    def test_a_failed_read_writes_nothing(self):
        self.state["fail"] = [["GET", "/cards"]]
        self.assertEqual((self.run_().returncode, self.writes), (4, []))

    # 5
    def test_dry_run_writes_nothing_and_still_checks(self):
        r = self.run_("--dry-run")
        self.assertEqual((r.returncode, self.writes), (0, []))
        self.assertIn("handoff to opencontrols: fix-it", r.stdout)
        self.assertIn(f"commit: {SHA}", r.stdout)
        self.refused("no card", "--dry-run", to="nobody")

    def test_accounts_lists_the_cowork_cards(self):
        self.run_()
        r = subprocess.run([sys.executable, str(SCRIPT), "accounts"], capture_output=True, text=True, env=self.env)
        self.assertEqual(r.stdout.split(), ["moxywolf", "opencontrols"])

    # 6
    def test_no_other_credential_is_used(self):
        text = SCRIPT.read_text()
        for word in ("agent_token", "github-app.env", "github-pat", "GH_TOKEN"):
            self.assertNotIn(word, text)


class TheShortSentence(unittest.TestCase):    # 7, 8
    SKILL = PLUGIN / "skills/account-handoff/SKILL.md"

    def test_the_sentence_is_a_trigger_and_nothing_more_is_asked(self):
        t = self.SKILL.read_text()
        front = t.split("---")[1]
        for say in ("hand this to opencontrols", "hand this to moxywolf", "send this to my other account"):
            self.assertIn(say, front)
        self.assertIn("The person's sentence is the whole request.", t)
        self.assertIn("scripts/account_handoff.py send", t)

    def test_session_end_uses_the_same_skill_after_the_handoff_is_pushed(self):
        t = (PLUGIN / "skills/session-end/SKILL.md").read_text()
        at = [t.index(h) for h in ("### Step 5: Write the handoff file", "### Step 5a: Send it to the other account", "### Step 5b:")]
        self.assertEqual(at, sorted(at))
        self.assertIn("`account-handoff` skill", t[at[1]:at[2]])
        self.assertIn("account_handoff.py accounts", t)

    def test_no_rule_still_limits_handoff_to_to_the_four_names(self):
        t = (PLUGIN / "skills/session-end/SKILL.md").read_text()
        rules = [x for x in t.splitlines() if "four" in x and "names" in x and "--handoff-to" in x]
        print(f"examined {len(rules)} rules")
        self.assertEqual(len(rules), 2)
        for x in rules:
            self.assertIn("account_handoff.py accounts", x)

    def test_the_command_and_the_readme_say_so(self):
        self.assertIn("--handoff-to=opencontrols", (PLUGIN / "commands/session-end.md").read_text())
        self.assertIn("hand this to opencontrols", (PLUGIN / "README.md").read_text().lower())


if __name__ == "__main__":
    unittest.main()
