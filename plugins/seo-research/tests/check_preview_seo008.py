"""SEO-008 runtime check against the Vercel preview of HEAD: real suggestions (Ahrefs for stigviewer.com, the fallbacks for
opencontrols.ai) and a real topic run that saves titles, snippets and cited pages. Spends about $0.40 of the Composio wallet.
Reads VERCEL_TOKEN, VERCEL_PROTECTION_BYPASS and SEO_RESEARCH_TOKEN from the environment and prints none of them."""
import json, os, subprocess, sys, time, urllib.request
head = subprocess.check_output(["git", "rev-parse", "HEAD"]).decode().strip()
for _ in range(60):
    u = "https://api.vercel.com/v6/deployments?projectId=prj_dwMtOZRmkXiAsE8DO3N9igdwOOhd&teamId=team_ZMY9B7DGIAx64mkrYrpfAAln&limit=10"
    r = json.loads(urllib.request.urlopen(urllib.request.Request(u, headers={"Authorization": "Bearer " + os.environ["VERCEL_TOKEN"]})).read())
    d = [x for x in r["deployments"] if x["meta"].get("githubCommitSha") == head]
    if d and (d[0].get("state") or d[0].get("readyState")) == "READY":
        host = "https://" + d[0]["url"]; break
    time.sleep(10)
else:
    sys.exit("no ready preview for " + head)
def call(name, args):
    req = urllib.request.Request(f"{host}/mcp/{os.environ['SEO_RESEARCH_TOKEN']}", json.dumps({"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": name, "arguments": args}}).encode(),
        {"Content-Type": "application/json", "Accept": "application/json, text/event-stream", "x-vercel-protection-bypass": os.environ["VERCEL_PROTECTION_BYPASS"]})
    with urllib.request.urlopen(req, timeout=60) as x: return json.loads(x.read())["result"]
def run(name, args):
    res = call(name, args)
    assert not res.get("isError"), res["content"][0]["text"]
    job = res["structuredContent"]["job"]
    while job["status"] == "running":
        time.sleep(4); res = call("get_job", {"job": job["id"]}); job = res["structuredContent"]["job"]
    assert job["status"] == "done", job
    return res
info = call("open_dashboard", {})
print("preview", host.split("//")[1])
for domain, kind, want in [("stigviewer.com", "keywords", "AHREFS_RETRIEVE_ORGANIC_KEYWORDS"), ("stigviewer.com", "competitors", "AHREFS_RETRIEVE_ORGANIC_COMPETITORS"),
                           ("opencontrols.ai", "keywords", "DATAFORSEO_GET_KW_GOOGLE_ADS_KW_FOR_KW_LIVE"), ("opencontrols.ai", "competitors", "saved topics' top 10")]:
    res = run("suggest_for_site", {"domain": domain, "kind": kind})
    sg = [s for s in res["structuredContent"]["sites"] if s["domain"] == domain][0]["suggest"][kind]
    print(f"{domain} {kind}: {res['content'][0]['text']} source={sg['source']} first={[r['value'] for r in sg['rows'][:5]]}")
    assert sg["source"] == want and sg["rows"], (domain, kind, sg["source"], len(sg["rows"]))
res = run("run_topic_research", {"topic": "STIG"})
snap = res["structuredContent"]["selected"]["snapshot"]
if not snap["rankers"]["rows"] and "didn't finish in time" in snap["rankers"].get("note", ""):
    # DataForSEO's task queue is sometimes slower than the run's deadline; the run says so. One more try.
    print("top 10 not ready in time; running again")
    res = run("run_topic_research", {"topic": "STIG"}); snap = res["structuredContent"]["selected"]["snapshot"]
r0 = snap["rankers"]["rows"][0]; pages = [p for r in snap["ai_cited"]["rows"] for p in r.get("pages", [])]
print("topic run:", res["content"][0]["text"], "| top result:", r0.get("title"), "|", (r0.get("snippet") or "")[:80], "| cited pages:", [p["url"] for p in pages][:3])
assert r0.get("url") and r0.get("title") and r0.get("snippet") and pages and all(p.get("url") for p in pages)
