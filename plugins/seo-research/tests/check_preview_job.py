"""SEO-005 runtime check: a real run_topic_research on the Vercel preview of HEAD answers at once, and get_job reports it done.
Reads VERCEL_TOKEN, VERCEL_PROTECTION_BYPASS and SEO_RESEARCH_TOKEN from the environment and prints none of them."""
import json, os, subprocess, sys, time, urllib.request
head = subprocess.check_output(["git", "rev-parse", "HEAD"]).decode().strip()
topic = sys.argv[1]
for _ in range(60):
    u = "https://api.vercel.com/v6/deployments?projectId=prj_dwMtOZRmkXiAsE8DO3N9igdwOOhd&teamId=team_ZMY9B7DGIAx64mkrYrpfAAln&limit=10"
    r = json.loads(urllib.request.urlopen(urllib.request.Request(u, headers={"Authorization": "Bearer " + os.environ["VERCEL_TOKEN"]})).read())
    d = [x for x in r["deployments"] if x["meta"].get("githubCommitSha") == head]
    if d and (d[0].get("state") or d[0].get("readyState")) == "READY":
        host = "https://" + d[0]["url"]; break
    time.sleep(10)
else:
    sys.exit("no ready preview for " + head)
def post(msg):
    req = urllib.request.Request(f"{host}/mcp/{os.environ['SEO_RESEARCH_TOKEN']}", json.dumps(msg).encode(),
        {"Content-Type": "application/json", "Accept": "application/json, text/event-stream", "x-vercel-protection-bypass": os.environ["VERCEL_PROTECTION_BYPASS"]})
    with urllib.request.urlopen(req, timeout=60) as x: return json.loads(x.read())["result"]
info = post({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2025-06-18"}})["serverInfo"]
print("preview", host.split("//")[1], "serverInfo", info)
assert info["commit"] == head, "preview isn't this head"
t0 = time.time()
res = post({"jsonrpc": "2.0", "id": 2, "method": "tools/call", "params": {"name": "run_topic_research", "arguments": {"topic": topic}}})
answered = time.time() - t0
job = res["structuredContent"]["job"]
print(f"run_topic_research answered in {answered:.1f}s: {res['content'][0]['text']} (job {job['status']})")
assert answered < 10 and job["status"] == "running"
while True:
    time.sleep(4)
    g = post({"jsonrpc": "2.0", "id": 3, "method": "tools/call", "params": {"name": "get_job", "arguments": {"job": job["id"]}}})
    if g["structuredContent"]["job"]["status"] != "running": break
snap = (g["structuredContent"].get("selected") or {}).get("snapshot") or {}
print(f"get_job {g['structuredContent']['job']['status']} after {time.time() - t0:.0f}s: {g['content'][0]['text']}")
print("snapshot", snap.get("topic"), snap.get("run_at"), "searches", (snap.get("metrics") or {}).get("monthly_searches", {}).get("value"), "top10", len((snap.get("rankers") or {}).get("rows", [])))
print("billed via", snap.get("billed_via"))
assert g["structuredContent"]["job"]["status"] == "done" and snap.get("topic") == topic
assert snap.get("billed_via") == "composio connect (consumer key)", "the run wasn't billed through Composio Connect"
