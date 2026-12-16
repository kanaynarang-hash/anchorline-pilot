"""Push project files to GitHub via the Contents API (token stays in .env.github, never in code)."""
import base64, http.client, json, os, sys, time, urllib.request, urllib.error
HERE = os.path.dirname(os.path.abspath(__file__))
env = dict(l.strip().split("=", 1) for l in open(os.path.join(HERE, ".env.github")) if "=" in l)
SKIP_DIRS = {".git", "__pycache__", ".claude"}
only_workflows = "--workflows" in sys.argv
def api(method, path, body=None):
    r = urllib.request.Request("https://api.github.com" + path, method=method, data=json.dumps(body).encode() if body else None,
        headers={"Authorization": "Bearer " + env["GITHUB_TOKEN"], "Accept": "application/vnd.github+json", "User-Agent": "anchorline-build", "Accept-Encoding": "identity", "Connection": "close"})
    for i in range(15):
        try: return json.load(urllib.request.urlopen(r, timeout=60))
        except urllib.error.HTTPError as e:
            if e.code == 404: return None
            sys.exit("%s %s" % (e.code, e.read().decode()[:200]))
        except http.client.IncompleteRead: time.sleep(1)
    sys.exit("truncated")
for root, dirs, fs in os.walk(HERE):
    dirs[:] = [d for d in dirs if d not in SKIP_DIRS]
    for f in fs:
        rel = os.path.relpath(os.path.join(root, f), HERE)
        if f.startswith(".env") or f.endswith((".pyc", ".bak")) or f == "HANDOFF.md": continue
        if rel.startswith(".github") != only_workflows: continue
        data = open(os.path.join(root, f), "rb").read()
        cur = api("GET", "/repos/%s/contents/%s" % (env["GITHUB_REPO"], rel))
        if cur and base64.b64decode(cur["content"]) == data: continue
        body = {"message": "Add " + rel if not cur else "Update " + rel, "content": base64.b64encode(data).decode()}
        if cur: body["sha"] = cur["sha"]
        api("PUT", "/repos/%s/contents/%s" % (env["GITHUB_REPO"], rel), body); print("pushed", rel)
