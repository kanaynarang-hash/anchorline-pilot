"""Deploy to Vercel from local files. Secrets come from .env files and go to Vercel as encrypted env vars."""
import base64, http.client, json, os, sys, time, urllib.request, urllib.error
HERE = os.path.dirname(os.path.abspath(__file__))
def kv(p): return dict(l.strip().split("=", 1) for l in open(os.path.join(HERE, p)) if "=" in l)
env, tok = kv(".env"), kv(".env.vercel")["VERCEL_TOKEN"]
NAME = "anchorline-pilot"
def api(method, path, body=None):
    r = urllib.request.Request("https://api.vercel.com" + path, data=json.dumps(body).encode() if body is not None else None, method=method,
                               headers={"Authorization": "Bearer " + tok, "Content-Type": "application/json", "Accept-Encoding": "identity", "Connection": "close"})
    for i in range(20):  # the sandbox proxy sometimes truncates responses; retry
        try: return json.load(urllib.request.urlopen(r, timeout=120))
        except urllib.error.HTTPError as e: return {"error": e.code, "body": e.read().decode()[:400]}
        except http.client.IncompleteRead: time.sleep(1)
    sys.exit("too many truncated responses")
p = api("GET", "/v9/projects/" + NAME)
if "error" in p: p = api("POST", "/v11/projects", {"name": NAME})
if "error" in p: sys.exit(p)
print("project", p["id"])
keys = ["ALPACA_KEY", "ALPACA_SECRET", "ALPACA_BASE_URL", "OPENROUTER_KEY", "GMAIL_USER", "GMAIL_APP_PASSWORD", "REPORT_TO", "DATABASE_URL"] + (["SEC_CONTACT"] if env.get("SEC_CONTACT") else [])
r = api("POST", "/v10/projects/%s/env?upsert=true" % p["id"], [{"key": k, "value": env[k], "type": "encrypted", "target": ["production", "preview"]} for k in keys])
print("env:", "ok" if "error" not in r else r)
files = []
for root, dirs, fs in os.walk(HERE):
    dirs[:] = [d for d in dirs if d not in (".git", "__pycache__", "tests", ".claude")]
    for f in fs:
        if f.startswith(".env") or f in ("deploy.py", "HANDOFF.md") or f.endswith(".pyc"): continue
        rel = os.path.relpath(os.path.join(root, f), HERE)
        if rel.startswith(".github"): continue
        files.append({"file": rel, "data": base64.b64encode(open(os.path.join(root, f), "rb").read()).decode(), "encoding": "base64"})
d = api("POST", "/v13/deployments?forceNew=1", {"name": NAME, "project": NAME, "target": "production", "files": files, "projectSettings": {"framework": None}})
print(json.dumps({k: d.get(k) for k in ("id", "url", "readyState", "alias", "error")}, indent=1) if "error" not in d else d)
