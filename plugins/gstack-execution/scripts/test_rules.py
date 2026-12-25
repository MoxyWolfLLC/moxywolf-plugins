#!/usr/bin/env python3
"""XE-082: the rule files are sound, docs/corrections.md is generated from them, and every pattern fires."""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
import warnings
import zipfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest import mock

PLUGIN = Path(__file__).resolve().parent.parent
ROOT = PLUGIN.parent.parent
sys.path.insert(0, str(PLUGIN / "scripts"))
import rules as R  # noqa: E402

TOOLS = {"command": ("Bash", *R.SHELLS), "file": ("Write", "Edit"), "message": R.MESSAGES,
         "ticket": ("mcp__Atlassian__createJiraIssue", "mcp__claude_ai_Atlassian_Rovo__editJiraIssue")}


def event(tool, kind, text, path):
    body = {"command": {"command": text}, "file": {"file_path": path, "content": text, "new_string": text},
            "message": {"text": text, "message": text},
            "ticket": {"summary": "Fix the export", **({"fields": {"description": text}} if tool.endswith("editJiraIssue") else {"description": text})}}[kind]
    return {"tool_name": tool, "tool_input": body}


def fire(event_):
    """Run the hooks.json commands whose matcher names the tool, as Claude Code does. 'deny' reasons, joined."""
    out = []
    for group in json.loads((PLUGIN / "hooks/hooks.json").read_text())["hooks"]["PreToolUse"]:
        if re.fullmatch(group["matcher"], event_["tool_name"]):
            for h in group["hooks"]:
                r = subprocess.run(h["command"], shell=True, input=json.dumps(event_), capture_output=True, text=True,
                                   env={**os.environ, "CLAUDE_PLUGIN_ROOT": str(PLUGIN)})
                if r.stdout.strip():
                    out.append(json.loads(r.stdout)["hookSpecificOutput"]["permissionDecisionReason"])
    return " ".join(out)


class Bundle(unittest.TestCase):
    def test_no_rule_or_link_is_broken(self):
        self.assertEqual(R.check(R.load()), [])

    def test_the_hook_works_on_an_installed_copy(self):
        """XE-088. Claude's installer rewrites the lists in some rule files, and one such file stopped every rule."""
        event_ = json.dumps({"tool_name": "Bash", "tool_input": {"command": '. "$HOME/MoxyWolf Vault/apollo.env"'}})
        with tempfile.TemporaryDirectory() as d:
            copy = Path(d) / "gstack-execution"
            for part in ("scripts", "rules"):
                shutil.copytree(PLUGIN / part, copy / part)
            run = lambda: subprocess.run([sys.executable, str(copy / "scripts/rules.py"), "hook"], input=event_, capture_output=True, text=True).stdout
            for p in (copy / "rules").glob("*.md"):   # every file, not only the one it rewrote
                p.write_text(re.sub(r'^([\w-]+): (\[.+\])$', lambda m: m[1] + ":" + "".join(f"\n- {json.dumps(v, ensure_ascii=False)}" for v in json.loads(m[2])),
                                    p.read_text(encoding="utf-8"), flags=re.M), encoding="utf-8")
            self.assertIn('\nx-moxywolf-terms:\n- "allowed_tools"\n', (copy / "rules/a-review-that-can-t-use-codex-uses-vercel-s-ai-gateway.md").read_text(encoding="utf-8"))
            self.assertIn("parse-vault-env-files-never-source-them.md", run())
            self.assertEqual(R.load(copy / "rules"), R.load())
            (copy / "rules/broken.md").write_text("---\ntype: >\n  Rule\n---\n")
            out = json.loads(run())
            self.assertEqual(out["hookSpecificOutput"]["permissionDecision"], "deny")   # one bad file costs one rule
            self.assertIn("broken.md", out["systemMessage"])
            with self.assertRaisesRegex(ValueError, "broken.md"):
                R.load(copy / "rules")

    def test_the_table_is_generated_from_the_rule_files(self):
        self.assertEqual((ROOT / "docs/corrections.md").read_text(encoding="utf-8"), R.table(R.load()),
                         "edit the rule files, or `rules.py absorb docs/corrections.md`, then `rules.py table > docs/corrections.md`")

    def test_check_refuses_each_kind_of_broken_rule(self):
        X = R.X
        ok = {"type": "Rule", "title": "t", X + "applies-to": ["merge"], X + "outcome": "judgment", X + "status": "prose-only"}
        good = {"a": ok, "b": ok}
        self.assertEqual(R.check(good), [])
        for change, why in (({X + "applies-to": ["fly"]}, "known actions"), ({X + "outcome": ""}, "outcome"),
                            ({X + "exception-to": ["./gone.md"]}, "names no other rule"),
                            ({X + "conflicts-with": ["./b.md"]}, "does not name the conflict back"),
                            ({X + "outcome": "merged"}, "merged-into"), ({X + "status": "enforced"}, "go together")):
            with self.subTest(why=why):
                self.assertIn(why, "\n".join(R.check({**good, "a": {**ok, **change}})))


class Retired(unittest.TestCase):
    """XE-083: a rule the owner retired keeps its file and their words, and no lookup lists it."""
    OLD = {"type": "Rule", "title": "Old", R.X + "applies-to": ["merge"], R.X + "outcome": "retired",
           R.X + "status": "prose-only", R.X + "check": 'retired: "Retire it" (2026-12-23)'}

    def test_a_lookup_leaves_it_out_and_the_table_keeps_it_with_the_words(self):
        rules = {"old": self.OLD, "new": {**self.OLD, "title": "New", R.X + "outcome": "judgment", R.X + "check": ""}}
        self.assertEqual(R.check(rules), [])
        self.assertEqual(R.lookup(rules, "merge"), ["New [judgment] (new.md)"])
        self.assertIn('| retired: "Retire it" (2026-12-23) |', R.table(rules))

    def test_check_refuses_a_retirement_without_the_owner_s_words(self):
        for change in ({R.X + "check": ""}, {R.X + "check": "retired: no longer true"}, {R.X + "status": "planned"},
                       {R.X + "outcome": "judgment"}):
            with self.subTest(change=change):
                self.assertIn("retired", "\n".join(R.check({"old": {**self.OLD, **change}})))

    def test_correcting_it_again_puts_it_back_in_force(self):
        with tempfile.TemporaryDirectory() as t:
            shutil.copy2(R.BUNDLE / "index.md", t)
            (Path(t) / "old.md").write_text(R.render(self.OLD), encoding="utf-8")
            R.absorb(R.table(R.load(t), t).replace("| prose-only |", "| planned |"), t)
            rules = R.load(t)
            self.assertEqual((rules["old"][R.X + "outcome"], rules["old"][R.X + "check"]), ("check-to-build", ""))
            self.assertEqual((R.check(rules), len(R.lookup(rules, "merge"))), ([], 1))


class Absorb(unittest.TestCase):
    def test_an_edited_table_goes_back_and_a_new_row_waits_for_an_outcome(self):
        with tempfile.TemporaryDirectory() as t:
            for p in R.BUNDLE.glob("*.md"):
                (Path(t) / p.name).write_text(p.read_text(encoding="utf-8"), encoding="utf-8")
            text = R.table(R.load(t), t)
            R.absorb(text, t)
            self.assertEqual((R.load(t), R.table(R.load(t), t)), (R.load(), text), "a round trip changes nothing")
            R.absorb(text + '| Knock first | "Knock" (2026-12-23) | home.md |  | prose-only |\n', t)
            self.assertIn("knock-first: outcome", "\n".join(R.check(R.load(t))))

    def test_a_new_title_never_takes_another_rule_s_file(self):
        long = next(r["title"] for r in R.load().values() if len(re.sub(r"[^a-z0-9]+", "-", r["title"].lower())) > 71)
        row = '| {} | "x" (2026-12-23) | home.md |  | prose-only |\n'
        with tempfile.TemporaryDirectory() as t:
            shutil.copytree(R.BUNDLE, t, dirs_exist_ok=True)
            before = {p.name: p.read_bytes() for p in Path(t).iterdir()}
            for new in ([long + " and then some"], ["Index"], ["Knock " * 15 + "once", "Knock " * 15 + "twice"]):
                with self.subTest(new=new), self.assertRaisesRegex(R.co.Refused, "same file name"):
                    R.absorb(R.table(R.load(t), t) + "".join(row.format(x) for x in new), t)
                self.assertEqual({p.name: p.read_bytes() for p in Path(t).iterdir()}, before)


class Correct(unittest.TestCase):
    """/correct reads and writes the rule files; the table only ever comes out."""
    NEW = {"rule": "Knock before entering", "quote": "Knock first", "at": "2026-12-23", "applies-to": ["post"],
           "missed-at": "Took an open door for an invitation.", "outcome": "judgment"}

    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.t = Path(t.name)
        shutil.copytree(R.BUNDLE, self.t / "rules")
        (self.t / "shared").mkdir()
        (self.t / "shared/INDEX.md").write_text("# Index\n")

    def files(self):
        return {str(p): p.read_bytes() for p in self.t.rglob("*.md")}

    def go(self, *items):
        (self.t / "items.json").write_text(json.dumps(items))
        lines = R.propose(self.t / "shared/INDEX.md", self.t / "items.json")
        (self.t / "p.txt").write_text("\n".join(lines) + "\n")
        R.apply(self.t / "shared", self.t / "p.txt", self.t / "items.json", self.t / "rules", self.t / "table.md")
        return lines, R.load(self.t / "rules")

    def test_a_new_rule_is_written_to_its_file_and_the_table_follows(self):
        lines, rules = self.go(self.NEW)
        self.assertTrue(lines[0].startswith("promote | Knock before entering"))
        self.assertEqual(rules["knock-before-entering"][R.X + "missed-at"], self.NEW["missed-at"])
        self.assertEqual((self.t / "table.md").read_text(), R.table(rules, self.t / "rules"))
        self.assertIn("Knock before entering", (self.t / "table.md").read_text())

    def test_a_conflict_is_recorded_on_both_rules(self):
        other = next(n for n, r in R.load().items() if r[R.X + "outcome"] == "judgment")
        _, rules = self.go({**self.NEW, "conflicts-with": [other]})
        self.assertEqual(rules[other][R.X + "conflicts-with"], ["./knock-before-entering.md"])

    def test_a_repeat_reopens_the_rule_and_records_the_moment(self):
        n, r = next((n, r) for n, r in R.load().items() if R.X + "forbids" in r)
        lines, rules = self.go({**self.NEW, "rule": r["title"], "applies-to": r[R.X + "applies-to"], "outcome": "check"})
        self.assertTrue(lines[0].startswith("build | "))
        self.assertEqual((rules[n][R.X + "status"], rules[n][R.X + "missed-at"]), ("planned", self.NEW["missed-at"]))
        self.assertEqual(rules[n][R.X + "outcome"], "check-to-build")
        self.assertIn("again 2026-12-23", rules[n][R.X + "source"])

    def test_a_repeat_of_a_retired_rule_puts_it_back_in_force(self):
        n, r = next((n, r) for n, r in R.load().items() if r[R.X + "outcome"] == "retired")
        item = {k: v for k, v in self.NEW.items() if k != "outcome"}
        lines, rules = self.go({**item, "rule": r["title"], "applies-to": r[R.X + "applies-to"]})
        self.assertTrue(lines[0].startswith("build | "))
        self.assertEqual([rules[n][R.X + k] for k in ("status", "outcome", "check")], ["planned", "check-to-build", ""])
        self.assertIn(f"({n}.md)", "\n".join(R.lookup(rules, r[R.X + "applies-to"][0])))

    def test_a_rule_that_fails_its_check_leaves_nothing_written(self):
        for bad in ({"outcome": "someday"}, {"exception-to": ["no-such-rule"]}, {"applies-to": ["fly"]}):
            with self.subTest(bad=bad):
                before = self.files()
                with self.assertRaises(R.co.Refused):
                    self.go({**self.NEW, **bad})
                self.assertEqual(self.files(), before)

    def test_an_inbox_line_is_listed_until_a_rule_or_a_dismissal_names_it(self):
        box, lines = self.t / "inbox.jsonl", [{"session": "s", "text": x} for x in ("Knock first", "Thanks", "Later")]
        box.write_text("".join(json.dumps(x) + "\n" for x in [*lines, lines[0]]))
        keys = [R.inbox_key(x) for x in lines]
        self.assertEqual([x[:12] for x in R.inbox([box], self.t / "rules")], keys, "once each")
        self.go({**self.NEW, "inbox": keys[:1]})
        R.dismiss(keys[1], "a thank-you", self.t / "rules")
        self.assertEqual([x[:12] for x in R.inbox([box], self.t / "rules")], keys[2:])
        self.assertNotIn("Knock first", (self.t / "rules/index.md").read_text())
        self.assertEqual(R.table(R.load(self.t / "rules"), self.t / "rules").count("# Corrections"), 1)

    def test_an_item_must_say_where_judgment_went_wrong(self):
        with self.assertRaisesRegex(R.co.Refused, "missed-at"):
            self.go({k: v for k, v in self.NEW.items() if k != "missed-at"})


class Hook(unittest.TestCase):
    def test_every_pattern_refuses_its_miss_and_allows_its_near_call(self):
        cases = [(n, f, tool, f[k], k) for n, r in R.load().items() if (f := r.get(R.X + "forbids"))
                 for tool in TOOLS[f["in"]] for k in ("miss", "ok")]
        self.assertGreater(len(cases), 20)
        with ThreadPoolExecutor(4) as pool:
            got = list(pool.map(lambda c: fire(event(c[2], c[1]["in"], c[3], c[1].get("at", "/r/x.txt"))), cases))
        for (n, _, tool, _, k), reason in zip(cases, got):
            with self.subTest(rule=n, tool=tool, example=k):
                (self.assertIn if k == "miss" else self.assertNotIn)(f"rules/{n}.md", reason)

    def test_a_broken_event_never_stops_a_session(self):
        r = subprocess.run([sys.executable, str(PLUGIN / "scripts/rules.py"), "hook"], input="not json", capture_output=True, text=True)
        self.assertEqual((r.returncode, r.stdout), (0, ""))
        self.assertIn("rules hook", r.stderr)


class Repeated(unittest.TestCase):
    """XE-092. Corrections made more than once, each replayed on the call that made it."""
    ZERO = "rules/state-what-an-automated-result-covered-and-what-it-didn-t-before-calli.md"
    LOCK = "rules/npm-install-under-node-env-production-mangles-the-lockfile.md"
    BLACK = "rules/no-black-or-near-black-background-blocks-or-bands-in-designs.md"

    def test_a_zero_with_no_coverage_is_refused(self):
        post = lambda t: fire(event("mcp__hearthbot__post_message", "message", t, ""))  # noqa: E731
        for bad in ("The mapping is done. It found zero STIGs about password management.", "No matching findings were found.",
                    "Nothing was found for that term.", "The scan didn't find any."):
            self.assertIn(self.ZERO, post(bad), bad)
        for ok in ("I searched all 14 sections and found no STIGs about passwords.", "There is no need to wait.",
                   "GPT reviewed it and found nothing to fix.", "I found the cause: no key was set."):
            self.assertNotIn(self.ZERO, post(ok), ok)

    def test_a_damaged_spreadsheet_is_not_handed_over(self):
        with tempfile.TemporaryDirectory() as t:
            def sheet(name, sheet_xml, types=True):
                with zipfile.ZipFile(Path(t, name), "w") as z:
                    if types:
                        z.writestr("[Content_Types].xml", "<Types/>")
                    z.writestr("xl/worksheets/sheet1.xml", sheet_xml)
                return Path(t, name)
            whole = sheet("whole.xlsx", "<worksheet><c>1</c></worksheet>")
            cut = Path(t, "cut.xlsx")
            cut.write_bytes(whole.read_bytes()[:-40])
            flipped = Path(t, "flipped.xlsx")
            flipped.write_bytes(whole.read_bytes().replace(b"<c>1</c>", b"<c>2</c>"))
            twice = sheet("twice.xlsx", "<worksheet><c>")
            with warnings.catch_warnings(), zipfile.ZipFile(twice, "a") as z:
                warnings.simplefilter("ignore")   # Python warns about the second part of the same name
                z.writestr("xl/worksheets/sheet1.xml", "<worksheet/>")
            bad = [cut, flipped, twice, sheet("control.xlsx", "<worksheet><c>\x01</c></worksheet>"), sheet("typeless.xlsx", "<worksheet/>", False),
                   sheet("coded.xlsx", '<?xml version="1.0" encoding="not-a-real-encoding"?><worksheet/>')]
            for f, refuse in [(b, True) for b in bad] + [(whole, False), (Path(t, "gone.xlsx"), False)]:
                got = fire({"tool_name": "mcp__hearthbot__post_message", "tool_input": {
                    "text": "Here is the sheet.", "attached_outputs": [{"kind": "file", "ref": str(f)}]}})
                (self.assertIn if refuse else self.assertNotIn)("rules/goal-mode-lessons-rules-1-to-30.md", got, f.name)

    def test_an_install_is_read_with_the_environment_it_runs_in(self):
        call = lambda c: fire(event("Bash", "command", c, ""))  # noqa: E731
        patch = mock.patch.dict(os.environ)   # the shell this test runs in may export NODE_ENV=production itself
        patch.start()
        self.addCleanup(patch.stop)
        os.environ.pop("NODE_ENV", None)
        for bad in ("NODE_ENV=production npm i zod", "export NODE_ENV=production; npm install", "NODE_ENV=production \\\n  npm install zod",
                    "export CI=1 NODE_ENV=production; npm install", "NODE_ENV=production npm --prefix app install zod",
                    "NODE_ENV=production npm install --global=false", "NODE_ENV=production npm install --global=\"false\"",
                    "NODE_ENV=production npm i --no-package-lock='false'", "NODE_ENV=production npm i --no-package-lock=false",
                    "NODE_ENV=production npm i zod  # not --global", "NODE_ENV=production npm i --global-style zod",
                    "NODE_ENV=production NOTE='a b' npm install",
                    "export NODE_ENV=production; printf '%s' 'NODE_\\\nENV=development'; npm install zod",
                    "true;# '\nNODE_ENV=production \\\nnpm install zod # '", "# it's the app's\nNODE_ENV=production \\\n  npm install zod", "echo \"it's\"; NODE_ENV=production \\\n  npm install  # that's it"):
            self.assertIn(self.LOCK, call(bad), bad)
        for ok in ("npm install zod", "NODE_ENV=production npm run build", "NODE_ENV=production npm run build && npm install",
                   "export NODE_ENV=production; npm ci", "export NODE_ENV=production; npm install -g vercel",
                   "export NODE_ENV=production; npm install --include=dev", "NODE_ENV=production npm i --global=true vercel",
                   "NODE_ENV=production npm i --package-lock=false zod", "NODE_ENV=production npm i --include=\"dev\"",
                   "NODE_ENV=production npm i --location=global vercel", "NODE_ENV=development \\\n  npm install zod",
                   "export NODE_ENV=production; npm -g install vercel", "NODE_ENV=production npm --prefix app run install"):
            self.assertNotIn(self.LOCK, call(ok), ok)
        with mock.patch.dict(os.environ, NODE_ENV="production"):
            self.assertIn(self.LOCK, call("npm install zod"))
            self.assertNotIn(self.LOCK, call("NODE_ENV=development npm install zod"))
        self.assertIn(self.LOCK, call("NODE_ENV=development NODE_ENV=production npm install zod"))   # the last one is used
        self.assertNotIn(self.LOCK, call("NODE_ENV=production NODE_ENV=development npm install zod"))

    def test_a_dark_block_is_refused_and_dark_text_or_a_scrim_is_not(self):
        write = lambda name, t: fire(event("Write", "file", t, f"/r/{name}"))  # noqa: E731
        for name, bad in (("a.css", "header{background-color:#000}"), ("a.html", '<div style="background: rgb(10, 10, 12)">'),
                          ("a.tsx", '<section className="py-8 bg-gray-950 text-white">'), ("a.tsx", '<div className="md:bg-black">'),
                          ("a.tsx", '<div className="dark:text-white md:hover:bg-gray-950">'), ("a.jsx", 'style={{ backgroundColor: "#111827" }}'),
                          ("a.css", ".band { background: rgb(0%, 0%, 0%); }"), ("a.css", ".band { background: none #000; }"), ("a.css", ".band { background: none -10px 0 #000; }"),
                          ("a.css", ".band{background:url(a.png) +.5em calc(100% - 4px)/50% auto #111}"), ("a.css", ".band{background:url(a.png) center / cover\n no-repeat, black}"),
                          ("a.css", ".band{background: linear-gradient(rgb(1 2 3 / 5%), #fff) 0 50% #111}"), ("a.css", ".band{background:rgb(4.5 .5 10%)}"), ("a.css", ".band{background:rgb(18%, 17.99%, 18.00%)}"),
                          ("a.tsx", '<div className="!bg-black">'), ("a.tsx", '<div className="[&>p]:bg-black">'),
                          ("a.tsx", '<div className="not-dark:bg-black">')):
            self.assertIn(self.BLACK, write(name, bad), bad)
        for name, ok in (("a.css", "p{color:#000} .dark{--background: #0a0a0a}"), ("a.css", ".veil{background:#00000080}"),
                         ("a.tsx", '<div className="dark:bg-black bg-black/50 bg-sky-50">'),
                         ("a.tsx", '<div className="md:dark:bg-black dark:hover:bg-gray-950 md:bg-black/50">'), ("a.css", ".hero{background:#0075C9}"),
                         ("a.tsx", '<div className="dark:!bg-black !dark:bg-black dark:bg-black! dark:[&>p]:bg-black">'),
                         ("a.css", ".x{background: url(black.png) no-repeat #fff; color: black}"), ("a.html", "<p>Background: we tried a black one.</p>"),
                         ("a.css", ".x{background: none #00000080}"), ("a.css", ".x{background:rgb(18.9%, 18.9%, 18.9%)}"), ("a.css", ".x{background:rgb(0%, 18.1%, 0%)}"),
                         ("a.css", ".x{background:rgb(40%, 40%, 40%)} .y{background:rgb(0 0 0 / 50%)}"),
                         ("notes.md", "background: #000")):
            self.assertNotIn(self.BLACK, write(name, ok), ok)

    def test_an_edit_is_read_in_the_file_it_changes(self):
        with tempfile.TemporaryDirectory() as t:
            css = Path(t, "a.css")
            css.write_text(".band { background: #ffffff; color: #ffffff; }\n.old { background: #000; }\n")
            edit = lambda old, new, **k: fire({"tool_name": "Edit", "tool_input": {  # noqa: E731
                "file_path": str(css), "old_string": old, "new_string": new, **k}})
            self.assertIn(self.BLACK, edit("#ffffff; c", "#000000; c"))
            self.assertIn(self.BLACK, edit("#ffffff", "#000000", replace_all=True))
            self.assertNotIn(self.BLACK, edit("#ffffff; }", "#000000; }"))   # dark text, and .old was there before
            self.assertNotIn(self.BLACK, edit("#000", "#eaf4fb"))
            css.write_text(".band { background: none -10px 0 #fff; }\n")
            self.assertIn(self.BLACK, edit("#fff", "#000"))
            css.write_text(".band { background: #fff; }\n")
            self.assertNotIn(self.BLACK, edit("not in the file", "#000"))


class Ticket(unittest.TestCase):
    """XE-093. A step is a Subtask and a dependency is a link, never a line in the description."""
    RULE = "rules/jira-issue-authoring-atlassian-connector-write-limits.md"

    def test_a_checklist_or_a_named_dependency_is_refused_and_a_plain_description_is_not(self):
        for tool in TOOLS["ticket"]:
            made = lambda said: fire(event(tool, "ticket", said, ""))  # noqa: E731, B023
            text = lambda *said: {"type": "doc", "content": [{"type": "paragraph", "content": [  # noqa: E731
                s if isinstance(s, dict) else {"type": "text", "text": s} for s in said]}]}
            card = {"type": "inlineCard", "attrs": {"url": "https://x.test/browse/MOXY-12"}}
            link = lambda url, words="the blocker": {"type": "text", "text": words, "marks": [{"type": "strong"}, {"type": "link", "attrs": {"href": url}}]}  # noqa: E731
            for bad in ("## Steps\r\n- [ ]\r\nContext", "_Depends on_ MOXY-12", "Depends on [the blocker](<https://x.test/(old)/browse/MOXY-12>)",
                        text("Depends on ", link("https://x.test/a)b/browse/MOXY-12")), text("Blocked by ", {**card, "attrs": {"url": "https://x.test/a)b/browse/MOXY-12"}}),
                        text("Depends on ", link("https://x.test/guide", "MOXY"), link("https://x.test/guide", "-"), link("https://x.test/guide", "12")),
                        "Depends on [ MOXY-12 ]", "Depends on [" + "[a]" * 200 + "](https://x.test/browse/MOXY-12)", "It depends\non MOXY-12",
                        {"type": "doc", "content": [text("Depends on"), {**card, "type": "blockCard"}, text("Context")]},
                        text("Depends on", card, "and more"), "Depends on [the [upstream] blocker](https://x.test/browse/MOXY-12)", "Blocked by [the upstream | blocker](/browse/MOXY-12)",
                        text("Depends on ", link("https://x.test/browse/MOXY-12", "the [upstream] | blocker](x")), "Depends on **[`MOXY-12`]**", "Blocked by: _MOXY-12_",
                        "Depends on [MOXY-12 guide](https://x.test/guide)", "Depends on [x.test/browse/MOXY-12](https://x.test/guide)", "Depends on [the\nblocker](https://x.test/browse/MOXY-12)",
                        "Depends on [the blocker](https://x.test/browse/MOXY-12)", "Blocked by [the blocker|https://x.test/browse/MOXY-12]",
                        "Blocked by https://x.test/jira/boards/1?selectedIssue=MOXY-12", text("Blocked by ", link("https://x.test/browse/MOXY-12")),
                        {"type": "doc", "content": [text("Depends on:"), {**card, "type": "blockCard"}]}, "- [ ]", "depends on: **MOXY-12**", "Blocked by:\n- MOXY-12", "DEPENDS ON https://x.test/browse/MOXY-12",
                        text("It depends on ", {"type": "text", "text": "MOXY-12", "marks": [{"type": "strong"}]}), text("Blocked by ", card),
                        text("Steps", {"type": "hardBreak"}, "[ ] Write it"), json.dumps(text("Blocked by MOXY-12")), "- [x] Write it", "1. [ ] Write it", "[] Write it", "This depends on MOXY-12.", "Blocked by: [MOXY-12](https://x.test)",
                        {"type": "doc", "content": [{"type": "taskList", "content": [{"type": "taskItem", "attrs": {"state": "TODO"}}]}]}):
                said = made(bad)
                self.assertIn(self.RULE, said, (tool, bad))
                self.assertIn("a real Subtask of the ticket, and each dependency a Blocks link", said)
            for ok in ("- [The plan](https://x.test)\n- Write it", "It depends on the weather.", "It depends on UTF-8 and SHA-256.", "- [x](https://x.test) is the plan", text("See ", card), text("See ", link("https://x.test/browse/MOXY-12")),
                       text("It depends on ", link("https://x.test/plan")), "It depends on [the plan](https://x.test/plan) and [it](https://x.test/browse/MOXY-12).",
                       text("It depends on ", {"type": "mention", "attrs": {"text": "@Lee"}}, " to close MOXY-12"), "It depends on [the plan](MOXY-12)",
                       "It depends on [the plan][1] and [it](https://x.test/browse/MOXY-12).",
                       "It depends on [the plan](https://x.test/plan),[it](https://x.test/browse/MOXY-12).",
                       "It depends on [the plan](https://x.test/plan). See [it](https://x.test/browse/MOXY-12).", "Set `items[0]` first.", "", None,
                       {"type": "doc", "content": [{"type": "paragraph", "content": [{"type": "text", "text": "Write it"}]}]}):
                self.assertNotIn(self.RULE, made(ok), (tool, ok))

    def test_an_edit_that_leaves_the_description_alone_is_let_through(self):
        for fields in ({"priority": {"name": "High"}}, None, "summary"):
            self.assertEqual(fire({"tool_name": TOOLS["ticket"][1], "tool_input": {"issueIdOrKey": "MOXY-1", "fields": fields}}), "")
        self.assertEqual(fire({"tool_name": "mcp__Atlassian__addCommentToJiraIssue", "tool_input": {"description": "- [ ] x"}}), "")


class AskedInAPost(unittest.TestCase):
    """XE-084. The three posts that asked the owner about a merge and offered to leave work unfinished, with
    names, links and amounts replaced and the wording kept."""
    QUESTION = """**Still working**
- [Build the import](#t1): stage 6 of 10. The screens are written and are being tested.

**Needs you, no rush**
- [Stop goals asking me to merge](#t2): can I spend up to $20 in total to finish [PR 12](https://example.com/12), which saves a failed build as a version and starts over?
  - **If yes:** one design check, one last review, then the merge if the review is clean. $8 is spent, and I expect about $15 in all.
  - **If no:** it stays unmerged, and nothing breaks.

I recommend yes, because both earlier reviews found real problems and those are fixed. Please answer here in words."""
    PARKED = """You did correct it, and the merge never needed you. I should have left it out of the question. Once PR 12's review is clean, I merge it myself.

You don't have to answer. PR 12 stays parked at $8, nothing breaks without it, and the import carries on. If you do want it finished, just tell me I can spend up to $20 on it."""
    TYPED = """Please reply "yes, up to $20" if you want [pull request 12](https://example.com/12) finished: one design check, one last review, and the merge if it's clean.

$8 is spent; I expect about $15. I recommend yes, though nothing breaks if it waits. Please type it, because I can't pass on a tap."""
    MERGE = "rules/the-agent-merges-the-reviewed-head.md"
    PARK = "rules/finish-work-dorian-asked-for-never-offer-to-park-it.md"
    COUNCIL = "rules/questions-that-aren-t-dorian-s-go-to-the-council-not-to-him.md"

    def post(self, text):
        return fire(event("mcp__hearthbot__post_message", "message", text, ""))

    def test_the_post_that_asked_for_money_and_named_the_merge_is_refused(self):
        self.assertIn("rules/", self.post(self.QUESTION))
        self.assertIn(self.MERGE, self.post(self.QUESTION.replace("starts over?", "starts over? (reserved: spend)")))
        self.assertIn(self.MERGE, self.post(self.TYPED))
        for other in ("It changes no code and is ready for you to review and merge.",
                      "Two things still wait on you:\n- Review and merge PR 12.\n- Pick a date."):
            self.assertIn(self.MERGE, self.post(other), other)

    def test_the_post_that_offered_to_leave_it_parked_is_refused(self):
        self.assertIn(self.PARK, self.post(self.PARKED))

    def test_a_question_about_another_review_round_is_refused(self):  # XE-085: the card of 2026-12-23
        rounds = "rules/run-the-next-review-round-never-ask-dorian-for-it.md"
        for bad in ("""Allow one more code review round for the sign-in part? (reserved: waiver)

- Yes, one more round: about $3, inside your $50. I add the two missing pieces of evidence.
- Accept it as it stands: no more review of that part.
- Stop that part: the site stays offline.

All 3 rounds in your plan are used. The one real fault is fixed.""",
                    "Can I run another review? (reserved: spend)", "Please approve two more review rounds.",
                    "I need your go-ahead for a fourth round."):
            self.assertIn(rounds, self.post(bad), bad)
        for ok in ("The last round found one gap. I fixed it, and another review round is running.",
                   "Can I spend $5 past your limit? (reserved: spend)", "Tell me more about the review you want.",
                   "After nine rounds one finding is still open. Merge it as it stands? (reserved: release)"):
            self.assertNotIn(rounds, self.post(ok), ok)
        for r in self.card("Allow one more code review round for the sign-in part? (reserved: waiver)", ("Yes, one more round", "About $3.")):
            self.assertIn(rounds, r)

    def test_a_question_about_a_work_limit_inside_the_months_is_refused(self):  # GA-015: the card of 2026-12-24
        spend = "rules/spend-within-the-monthly-limits-without-asking-and-ask-past-them.md"
        for bad in ("Raise the import's spending limit from $40 to $60? (reserved: spend)",
                    "The reviews have cost $40.78 of $40. Can I raise the budget to $60? (reserved: spend)",
                    "Please approve a higher limit for the import."):
            self.assertIn(spend, self.post(bad), bad)
        for r in self.card("Raise the import's limit to $60? (reserved: spend)", ("Raise it to $60", "I finish the review."), ("Stop", "It ends.")):
            self.assertIn(spend, r)
        for ok in ("I raised the import's limit from $40 to $60; $40.78 is spent and the review is running.",
                   "This would pass the $900 monthly limit for Vercel. Raise the monthly limit to $1,000? (reserved: spend)",
                   "There's no budget for this service. Set one at $50? (reserved: spend)",
                   "Which page should show the upload limit? (reserved: design)"):
            self.assertNotIn(spend, self.post(ok), ok)

    # XE-086: the same words reach the owner through other tools. No hook matched them, so nothing read them.
    CARDS = ("mcp__hearthbot__request_decision", "mcp__hearthbot__ask_decision")

    def card(self, question, *options, **more):
        return [fire({"tool_name": t, "tool_input": {"question": question, "recommended": 0, "update_type": "needs_you", **more, "options": [
            {"label": a, "consequence": b} for a, b in options or (("Go on", "I run it now."), ("Stop", "It ends here."))]}}) for t in self.CARDS]

    def test_a_card_that_asks_about_the_merge_or_offers_to_park_is_refused(self):
        spend = "Raise the limit for PR 12 to $20? (reserved: spend)"
        for got in (self.card(spend, ("Yes, up to $20", "One review, then I merge it."), ("No", "I look for a cheaper way.")),
                    self.card("Merge PR 12 (reserved: spend)"), self.card(spend, reason="The review is clean, so it can merge."),
                    self.card("Merge PR 12? (reserved: spend)", reason=" "), self.card(spend, ("# Merge", "- I run it."), ("No", "> It ends."))):
            for r in got:
                self.assertIn(self.MERGE, r)
        for got in (self.card(spend, ("Yes, up to $20", "I finish it."), ("No", "It stays parked, and nothing breaks.")),
                    self.card(spend, context="It is unfinished.")):
            for r in got:
                self.assertIn(self.PARK, r)

    def test_an_ordinary_card_goes_through(self):
        for got in (self.card("Raise Vercel's monthly limit to $1,000? (reserved: spend)"), self.card("Which one? Pick a layout. (escalated: 1a2b3c)", ("Flat?", "Why not?")),
                    self.card("Approve PR 12, which changes a protected file? (reserved: release)", ("Approve", "I merge it after that.")),
                    self.card("Merge PR 12 with the finding open? (reserved: release) (escalated: 1a2b3c)", ("No", "It stays parked."))):
            self.assertEqual(got, ["", ""])

    def test_an_edited_message_and_the_line_on_a_widget_are_read_like_a_post(self):
        for tool in ("mcp__hearthbot__edit_message", "mcp__hearthbot__post_widget"):
            say = lambda text: fire({"tool_name": tool, "tool_input": {"message_id": "m1", "text": text,
                                     "input": {"kind": "email", "variants": [{"label": "a", "body": "Can you merge it?"}]}}})
            self.assertIn(self.MERGE, say(self.TYPED), tool)
            self.assertIn(self.PARK, say(self.PARKED), tool)
            self.assertIn(self.COUNCIL, say("Which one do you prefer?"), tool)
            self.assertEqual(say("A draft to the vendor is ready for you to read."), "", tool)

    def test_what_the_owner_reads_of_a_new_thread_is_read_and_its_instructions_are_not(self):
        start = lambda **f: fire({"tool_name": "mcp__hearthbot__start_thread", "tool_input": {"title": "Fix the import", "instructions": "Ask me: which one?", **f}})
        self.assertIn(self.MERGE, start(project_ack="Started. Tell me when to merge."))
        self.assertIn(self.PARK, start(thread_ack="It stays parked. If you do want it finished, say so."))
        self.assertIn(self.COUNCIL, start(title="Which layout?"))
        self.assertEqual(start(project_ack="I'm on it.", thread_ack="Building it now."), "")

    def test_an_untagged_question_is_refused_and_a_quoted_one_is_not(self):
        self.assertIn(self.COUNCIL, self.post("The two layouts both work. Which one do you prefer?"))
        for ok in ('You asked "why is it slow?" The index was missing.', "It's at https://example.com/a?b=1 now.",
                   "> Which one?\n\nThe first one.", "The call is `x ? y : z`."):
            self.assertEqual(self.post(ok), "", ok)

    def test_an_ordinary_spending_question_and_a_plain_report_go_through(self):
        for ok in ("Can I spend up to $20 in total on PR 12, past your $10 limit? (reserved: spend) $8 is spent.",
                   "[Stop goals asking me to merge](#t2): can I spend $5 past your limit? (reserved: spend)",
                   "PR 12 is merged. The import is live.",
                   "The import waits on the vendor's file. I'll tell you when it's in.",
                   "Once PR 12's review is clean, I merge it myself.",
                   "I merge PR 12 once its review is clean.\n\nCan I spend $5 past your limit? (reserved: spend)",
                   "Please approve PR 12 on GitHub, because it changes a protected file. I merge it after that. (reserved: release)"):
            self.assertEqual(self.post(ok), "", ok)

    def test_a_tag_is_read_as_the_ask_gate_reads_it(self):
        sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "council" / "scripts"))
        import ask_gate
        bundle = R.load()
        marks = [f"{close}{gap}({kind}:{a}{value}{b})" for close in ("", "**", '"') for gap in ("", " ", "\t", "\n")
                 for kind in ("reserved", "escalated", "Reserved") for a in ("", " ", "\t ", "\n")
                 for value in ("spend", "release", "Release", "money", "unrun", "") for b in ("", " ", "\n")]
        for mark in marks:
            text = "Can I spend $5 on the merge?" + mark
            tag = ask_gate.TAG.match(text, text.index("?") + 1)
            hits = " ".join(n for n, _ in R.refused(bundle, event("mcp__hearthbot__post_message", "message", text, "")))
            self.assertEqual("questions-that-aren-t" not in hits, bool(tag and ask_gate.valid(tag)), repr(text))
            self.assertEqual("the-agent-merges" not in hits, mark.lstrip("*\" \t\n").startswith("(reserved:")
                             and mark.split(":")[1].strip(" \t\n)") == "release", repr(text))

    def test_a_question_mark_with_no_space_after_it_still_asks(self):
        for bad, rule in (("Can I proceed?Thanks.", self.COUNCIL), ("Should I merge?Thanks.", self.MERGE),
                          ("Should it stay parked?Thanks.", self.PARK), ("Yes?/No", self.COUNCIL), ("Really?1 or 2", self.COUNCIL)):
            self.assertIn(rule, self.post(bad), bad)
        for ok in ("The path is /search?q=x now.", "It's at example.com?q=x&why=1 now.", "It's at localhost:3000/a?b=1%20c."):
            self.assertEqual(self.post(ok), "", ok)

    def test_a_phrase_counts_over_a_line_break_and_in_bold(self):
        for bad, rule in (("Please\napprove the merge.", self.MERGE), ("Please **approve** the merge.", self.MERGE),
                          ("I need your _yes_ for the _merge_.", self.MERGE), ("Tell\n  me, then I **merge**.", self.MERGE),
                          ("It stays **parked**. **If you do want it\nfinished**, say so.", self.PARK),
                          ("Nothing\nbreaks, so let *me* know.", self.PARK)):
            self.assertIn(rule, self.post(bad), bad)
        for ok in ("Please\n\napprove PR 12 on GitHub. It's a protected file.", "I emerge now. Tell me more about it."):
            self.assertEqual(self.post(ok), "", ok)

    def test_links_addresses_code_and_quotes_count_for_no_check(self):
        for ok in ("[Please reply](https://example.com). I merge PR 12 now.",
                   "[Please reply](https://example.com). The old plan said to abandon it.",
                   "The call is ``x ? y : z``.", "The call is ``a `b` ? c``.",
                   "You asked \u2018Which one?\u2019 I chose the first.", "You asked 'Which one?' I chose the first.",
                   "You asked 'why don't we?' The index was missing.",
                   "It's at https://example.com/report?-view=full now.", "It's at example.com/report?-view=full now.",
                   "See [the report](https://example.com/a?-b) for it.",
                   "The result is at https://example.com/search?q=why? now.", "It's at https://example.com/search?? now.",
                   "The result is at https://example.com/search?q=why?.",
                   "The result is at https://example.com/search?q=why?\nwith full details.",
                   "[Please reply][r]. I merge PR 12 now.\n\n[r]: https://example.com",
                   "[Please reply][]. I merge PR 12 now.\n\n[please reply]: https://example.com",
                   "[Please reply]. I merge PR 12 now.\n\n[Please reply]: https://example.com/a?-b",
                   "    Which option?\n", "The code:\n\n    Please approve the merge.\n\n    a ? b : c\n\nIt runs.",
                   "\tWhich option?", "- One\n\n      Which option?",
                   "# Example\n    Which option?\n", "# Example\n    Please approve the merge.\n", "Example\n---\n    Which option?",
                   "- # Example\n      Which option?", "-     Which option?", "```\nx\n```\n    Which option?",
                   "[r]: https://example.com\n    Which option?",
                   "[Please reply][r]. I merge PR 12 now.\n\n[r]:\n  https://example.com",
                   "[Please reply][r]. I merge PR 12 now.\n\n[a]: b\n[r]: <https://example.com/a b>\n  'A title'",
                   "[Please\nreply][r]. I merge PR 12 now.\n\n- [r]: https://example.com",
                   "[Please \\] reply][r]. I merge PR 12 now.\n\n[r]: https://example.com",
                   "```\n    ```\nWhich option?\n```", "- a\n  ```\n      ```\n  Which option?\n  ```",
                   "[Please reply][r]. I merge PR 12 now.\n\n-\t[r]:\thttps://example.com",
                   "[Please\nreply](https://example.com). I merge PR 12 now."):
            self.assertEqual(self.post(ok), "", ok)
        for bad, rule in (("Please approve the merge. [notes (reserved: release)](https://example.com)", self.MERGE),
                          ("Please approve the merge, as in `(reserved: release)`.", self.MERGE),
                          ("Please approve the merge. [notes (reserved: release)][r]\n\n[r]: https://example.com", self.MERGE),
                          ("Please approve the merge. [notes (reserved: release)][r]\n\n[r]:\nhttps://example.com", self.MERGE),
                          ("Please approve the merge. [notes (reserved: release)][r]\n\n[r]:\thttps://example.com", self.MERGE),
                          ("Please confirm it stays parked. [notes (escalated: unrun)][r]\n\n[r]:\thttps://example.com", self.PARK),
                          ("One\n    ```\nCan I go on?", self.COUNCIL),
                          ("Please approve the merge. [notes\n(reserved: release)](https://example.com)", self.MERGE),
                          ("Please approve the merge.\n# Example\n    (reserved: release)", self.MERGE),
                          ("Please approve the\n[merge]: now", self.MERGE),
                          ("- One\n  - Two\n\n  Three.\n\n    Can I go on?", self.COUNCIL),
                          ("Please confirm it stays parked. [notes (escalated: unrun)][r]\n\n[r]: https://example.com", self.PARK),
                          ("Please approve the merge. [Notes (reserved: release)]\n\n[notes (reserved: release)]: https://example.com", self.MERGE),
                          ("[Note]: please approve the merge.", self.MERGE), ("Please approve the [merge].", self.MERGE), ("Please approve\n    the merge.", self.MERGE),
                          ("Please approve the merge.\n\n    (reserved: release)", self.MERGE),
                          ("1. The import works.\n\n    Can I go on?", self.COUNCIL), ("- One\n    - Can I go on?", self.COUNCIL),
                          ("Please confirm that PR 12 stays parked. [notes (escalated: unrun)](https://example.com)", self.PARK),
                          ("Please look at this\n> quoted line\nand tell me if I merge it.", self.MERGE),
                          ("Is it https://example.com/a?", self.COUNCIL), ("Is it https://example.com/a?b=1? I can't tell.", self.COUNCIL),
                          ("Is it https://example.com/a?b=1?\nI can't tell.", self.COUNCIL), ("Is it [this one](https://example.com/a)?", self.COUNCIL),
                          ("You asked 'why?' Which one do you want?", self.COUNCIL),
                          ("It's the agents' choice. Isn't it?", self.COUNCIL)):
            self.assertIn(rule, self.post(bad), bad)


if __name__ == "__main__":
    unittest.main()
