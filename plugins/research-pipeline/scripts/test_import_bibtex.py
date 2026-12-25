#!/usr/bin/env python3
"""XE-094: the BibTeX import, with the network and the model replaced by stubs."""
import contextlib
import http.server
import io
import json
import socket
import sys
import tempfile
import threading
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import import_bibtex as ib  # noqa: E402

BIB = r'''@string{acm = "ACM"}
@comment{ignored, year = 1}
@article{kept, title = {{The {NASA {Deep}} Study}}, author = "O'Neil, {\"A}nn", year = 2020,
  abstract = {Published, with {braces} and x = {1}.}, month = jan # "~1", doi = {10.1/kept}}
@article{byDoi, title={A Study of Things}, year={2021}, doi={https://doi.org/10.1/found}, abstract={N/A}}
@article{wrongDoi, title={Quantum Widgets}, doi={10.1/other}}@misc{page, title={A Page}, url={https://example.org/good}}
@misc{thin, title={A Login}, url={https://example.org/thin}}
@misc{dead, title={Gone}, url={https://example.org/dead}}
@misc{byDoi, title={A Study of Things}, abstract={From the second copy.}}
@article{doiPage, title={Closed Paper}, doi={10.1/closed}}
@misc{ title = {No key, here} }
'''
REAL_FETCH = ib.fetch


def fake_fetch(url):
    if "crossref" in url and "found" in url:
        return "application/json", json.dumps({"message": {"title": ["A study of things: a subtitle"],
                                                           "abstract": "<jats:title>Abstract</jats:title><jats:p>We $rows$ it&amp;s.</jats:p>"}})
    if "crossref" in url and "closed" in url:
        return "application/json", json.dumps({"message": {"title": ["Closed Paper"]}})
    if "crossref" in url:
        return "application/json", json.dumps({"message": {"title": ["Medieval Farming"], "abstract": "Wrong paper."}})
    if url.startswith(("https://example.org/", "https://doi.org/10.1/closed")) and "dead" not in url:
        return "text/html", f"<script>evil()</script><p>{url} {'words ' * 100}</p>"
    raise OSError("HTTP Error 404")


STUB = '''import json, sys, pathlib
a = sys.argv; jobs = json.load(open(a[a.index("--jobs") + 1])); out = pathlib.Path(a[a.index("--out") + 1]); out.mkdir(exist_ok=True)
for j in jobs:
    assert "evil" not in j["messages"][1]["content"]
    text = "NONE" if "A Login" in j["messages"][1]["content"] else "A summary."
    (out / (j["id"] + ".json")).write_text(json.dumps({"ok": True, "response": {"choices": [{"message": {"content": text}}]}}))
'''


def run(bib, *extra):
    with tempfile.TemporaryDirectory() as d:
        d = Path(d)
        (d / "in.bib").write_text(bib)
        (d / "stub.py").write_text(STUB)
        extra = [str(d / "stub.py") if e == "STUB" else e for e in extra]
        sys.argv = ["x", str(d / "in.bib"), "--library-id", "5", "--out", str(d / "out"), *extra]
        with contextlib.redirect_stdout(io.StringIO()):
            assert ib.main() == 0
        out = d / "out"
        return json.loads((out / "summary.json").read_text()), \
            "".join(p.read_text() for p in sorted(out.glob("insert-*.sql"))), (out / "bibliography.md").read_text()


def rows_in(sql):
    tag = sql.split("jsonb_to_recordset(")[1].split("[")[0]
    return {r["citation_key"]: r for r in json.loads(sql.split(tag)[1])}


ib.fetch = fake_fetch

# a real run: every source of an abstract, and every reason for having none
bib = BIB.replace("@misc{byDoi, title={A Study of Things}, abstract={From the second copy.}}\n", "")
summary, sql, md = run(bib, "--dispatcher", "STUB")
rows = rows_in(sql)
assert rows["kept"]["title"] == "{The {NASA {Deep}} Study}" and rows["kept"]["year"] == 2020
assert rows["kept"]["abstract"] == "Published, with {braces} and x = {1}." and rows["kept"]["doi"] == "10.1/kept"
assert rows["byDoi"]["abstract"] == "We $rows$ it&s." and rows["byDoi"]["metadata"] == {"abstract_source": "crossref"}
assert "$rowsx$" in sql, "the quoting tag must change when the data holds it"
assert rows["wrongDoi"]["abstract"] is None and "Medieval Farming" in str(summary["notes"]["wrongDoi"])
assert rows["page"]["abstract"] == "[AI-generated] A summary."
assert rows["doiPage"]["metadata"] == {"abstract_source": "generated"}, "a DOI with no URL is read through doi.org"
assert rows["thin"]["abstract"] is None and "not about this work" in str(summary["notes"]["thin"])
assert rows["dead"]["abstract"] is None and rows["dead"]["url"] == "https://example.org/dead", "a dead link is kept"
assert summary["abstracts"] == {"original": 1, "crossref": 1, "generated": 2, "none": 3}
assert len(summary["skipped_entries"]) == 1 and "No abstract available." in md

# a repeated key is one row, and takes the abstract the first copy lacks
summary, sql, _ = run(BIB)
assert summary["duplicate_keys"] == ["byDoi"] and rows_in(sql)["byDoi"]["abstract"] == "From the second copy."
# without a dispatcher no model runs
assert "generated" not in summary["abstracts"] and rows_in(sql)["page"]["abstract"] is None
# and every empty abstract has its reason
summary, _, _ = run("@misc{link, title={A}, url={https://example.org/good}}\n@misc{bare, title={B}}")
assert "--dispatcher" in str(summary["notes"]["link"]) and "no DOI" in str(summary["notes"]["bare"])

# long imports split, and nothing is lost
many = "\n".join(f"@misc{{k{i}, title={{T{i}}}, abstract={{{'long text ' * 100}}}}}" for i in range(60))
summary, sql, _ = run(many)
assert len(summary["sql_files"]) > 1 and sum(sql.count(f'"k{i}"') for i in range(60)) == 60

# an entry ends at its own bracket: parentheses work, an entry quoted in an abstract stays there,
# and one that never closes is reported without losing the entries around it
entries, _, skipped = ib.parse_bibtex(r'''@misc{first, title={First}, eprint={12345678}}
@article(second, title = "Second :) (really)", abstract={Shows
@misc{fake, title={Fake}}
inside.}, year = 2020)
@misc{broken, title={Never {closed}
@comment{
@misc{hidden, title={Hidden}}
}
@misc{last, title={Last}, eprint={2101.00001v2}}, @misc{same, title={Same line}}''')
assert [e["citation_key"] for e in entries] == ["first", "second", "last", "same"], entries
first, second, last, _ = entries
assert first["title"] == "First" and first["arxiv_id"] is None and last["arxiv_id"] == "2101.00001v2"
assert second["title"] == "Second :) (really)" and second["year"] == 2020
assert second["abstract"] == "Shows\n@misc{fake, title={Fake}}\ninside.", "an abstract keeps its own line breaks"
assert len(skipped) == 1 and skipped[0].startswith("@misc{broken")

# one title may lack the other's subtitle, but opening with the same words isn't the same paper
for ours, theirs, same in (("Art", "Artificial intelligence in medicine", False), ("Art", "Art of war in the middle ages", False),
                           ("Deep Study", "Deep study: a survey", True), ("Deep Study --- A Survey", "Deep Study", True),
                           ("Why Rules? A Long Look at Policy", "Why rules?", True), ("量子力学导论", "量子力学导论", True),
                           ("量子力学导论", "中世纪农业", False), ("Gödel's Proof", r"G{\"o}del's proof", True)):
    assert ib.same_title(ours, theirs) is same and ib.same_title(theirs, ours) is same, (ours, theirs)

# OpenAlex and arXiv each supply an abstract when the one before has none
ib.time.sleep = lambda _: None
ib.fetch = lambda url: ("", json.dumps({"title": "Open Work", "abstract_inverted_index": {"again": [2], "Words": [0], "and": [1]}})
                        if "openalex" in url and "open" in url.rsplit("/", 1)[1] else
                        "<feed><title>q</title><entry><title>Preprint</title><summary> From\n arXiv. </summary></entry></feed>"
                        if "arxiv" in url and "2101.00001" in url else json.dumps({"message": {}}))
summary, sql, _ = run("@article{oa, title={Open Work}, doi={10.1/open}}\n@misc{ax, title={Preprint}, eprint={2101.00001}}")
assert summary["abstracts"] == {"openalex": 1, "arxiv": 1}, summary
assert rows_in(sql)["oa"]["abstract"] == "Words and again" and rows_in(sql)["ax"]["abstract"] == "From arXiv."

# text Postgres can't store is dropped, and text that only looks like it is kept
_, sql, _ = run(r"@misc{nul, title={A \u0000 B}, abstract={x" + "\0" + r"y \u0000}}")
assert rows_in(sql)["nul"]["title"] == r"A \u0000 B" and rows_in(sql)["nul"]["abstract"] == r"xy \u0000"
assert ib.storable("a\0b\ud800") == "ab?"


# links into this machine or its network are refused, before any request
class Handler(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        hits.append(self.path)
        self.send_response(302 if self.path.endswith("/redirect") else 200)
        self.send_header("Location", f"http://127.0.0.1:{port}/private")
        self.send_header("Content-Type", "text/plain")
        self.end_headers()
        self.wfile.write(b"read")

    def log_message(self, *_):
        pass


def refused(url):
    try:
        ib.fetch(url)
    except (ValueError, OSError) as e:
        return str(e)
    raise AssertionError(f"{url} was fetched")


ib.fetch = REAL_FETCH
PUBLIC, proxies, hits, connected = "93.184.216.34", {}, [], []
ib.urllib.request.getproxies = lambda: proxies
ib.urllib.request.proxy_bypass = lambda host: False
server = http.server.HTTPServer(("127.0.0.1", 0), Handler)
port = server.server_port
threading.Thread(target=server.serve_forever, daemon=True).start()
real_lookup, real_connect, answers = socket.getaddrinfo, socket.create_connection, []


def lookup(host, *args, **kwargs):
    if host == "gone.test":
        raise socket.gaierror("unknown name")
    return real_lookup(answers.pop(0) if host == "moving.test" else PUBLIC if host == "public.test" else host, *args, **kwargs)


def connect(address, *args, **kwargs):
    """The public address stands for the local server; any other goes where it says."""
    connected.append(address[0])
    return real_connect(("127.0.0.1", port) if address[0] == PUBLIC else address, *args, **kwargs)


socket.getaddrinfo, socket.create_connection = lookup, connect
for bad in ("http://127.0.0.1/x", "http://169.254.169.254/latest", "file:///etc/passwd", "http://[::1]/", "http://gone.test/"):
    refused(bad)
assert not connected
assert ib.fetch(f"http://public.test:{port}/ok") == ("text/plain", "read") and connected == [PUBLIC]
assert "private" in refused(f"http://public.test:{port}/redirect") and hits == ["/ok", "/redirect"]
# a name that turns private between the check and the connection
answers[:] = [PUBLIC, "127.0.0.1"]
assert "private" in refused(f"http://moving.test:{port}/moved") and not answers and len(hits) == 2
# a proxy picks the address itself, so it has to be vouched for, the lookup services included
proxies["http"] = f"http://127.0.0.1:{port}"
assert "--trust-proxy" in refused("http://public.test/x") and "--trust-proxy" in refused("http://gone.test/x") and len(hits) == 2
proxies["https"] = proxies["http"]
for api in ("https://api.crossref.org/works/1", "https://api.openalex.org/works/1", "http://export.arxiv.org/api/query"):
    assert "--trust-proxy" in refused(api) and len(hits) == 2
ib.trust_proxy = True
assert "private" in refused("http://gone.test/redirect"), "a redirect is checked too"
assert ib.fetch("http://gone.test/x")[1] == "read" and "private" in refused("http://127.0.0.1/x")

print("test_import_bibtex: ok")
