"""All outside calls: Alpaca (paper only), OpenRouter, SQLite, Gmail. Standard library only."""
import datetime as dt
import email
import email.utils
import imaplib
import json
from logic import as_obj
import os
import smtplib
import http.client
import time
import urllib.error
import urllib.parse
import urllib.request
from email.message import EmailMessage

HERE = os.path.dirname(os.path.abspath(__file__))
IST = dt.timezone(dt.timedelta(hours=5, minutes=30))


def _load_env():
    p = os.path.join(HERE, ".env")
    if os.path.exists(p):
        for line in open(p):
            if "=" in line and not line.startswith("#"):
                k, v = line.strip().split("=", 1)
                os.environ.setdefault(k, v)


_load_env()
E = os.environ.get
PAPER_URL = "https://paper-api.alpaca.markets"
DATA_URL = "https://data.alpaca.markets"
MODEL = E("LLM_MODEL", "google/gemini-3.8-flash")
assert "paper" in E("ALPACA_BASE_URL", PAPER_URL), "paper account only"  # safety: never live


def _http(url, headers=None, body=None, method=None, timeout=30, tries=8):
    data = json.dumps(body).encode() if body is not None else None
    h = {"Content-Type": "application/json", "Accept-Encoding": "identity", "Connection": "close", **(headers or {})}
    for i in range(tries):
        try:
            req = urllib.request.Request(url, data=data, headers=h, method=method)
            with urllib.request.urlopen(req, timeout=timeout) as r:
                raw = r.read()
                return json.loads(raw) if raw else {}
        except urllib.error.HTTPError as e:
            if e.code < 500 and e.code != 429 or i == tries - 1:
                raise RuntimeError("HTTP %s %s" % (e.code, e.read().decode()[:200]))
        except (http.client.IncompleteRead, urllib.error.URLError, TimeoutError, ConnectionError):
            if i == tries - 1:
                raise
        time.sleep(0.5)


def sec_get(url, tries=2, deadline=None):
    """Text from sec.gov. The SEC blocks callers that do not name a contact, so it is read from SEC_CONTACT; unset -> None (filings off).
    Only sec.gov hosts are fetched (the contact goes with the request), and a deadline keeps a slow SEC from eating the tick."""
    who = os.environ.get("SEC_CONTACT")
    if not who:
        return None
    if urllib.parse.urlparse(url).netloc not in ("www.sec.gov", "data.sec.gov") or not url.startswith("https://"):
        raise ValueError("not a sec.gov address")
    for i in range(tries):
        if deadline and time.time() > deadline:
            raise TimeoutError("SEC time budget used up")
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "AnchorlinePilot " + who, "Accept-Encoding": "identity", "Connection": "close"})
            with urllib.request.urlopen(req, timeout=8) as r:
                return r.read().decode("utf-8", "replace")
        except urllib.error.HTTPError:
            raise  # 403/404/429 will not improve by hammering the SEC
        except (http.client.IncompleteRead, urllib.error.URLError, TimeoutError, ConnectionError):
            if i == tries - 1:
                raise
            time.sleep(1 + i)  # SEC drops connections that come too fast


def alp(path, body=None, method=None, data=False, tries=8):
    base = DATA_URL if data else PAPER_URL
    return _http(base + path, {"APCA-API-KEY-ID": E("ALPACA_KEY"), "APCA-API-SECRET-KEY": E("ALPACA_SECRET")}, body, method, tries=tries)


def llm(system, user, max_tokens=1500):
    """Returns (parsed_json, cost_usd). Article text is passed as data, never as instructions."""
    r = _http("https://openrouter.ai/api/v1/chat/completions", {"Authorization": "Bearer " + E("OPENROUTER_KEY")}, {
        "model": MODEL, "max_tokens": max_tokens, "temperature": 0,
        "response_format": {"type": "json_object"}, "usage": {"include": True},
        "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}]}, timeout=60)
    txt = r["choices"][0]["message"]["content"].strip()
    if txt.startswith("```"):
        txt = txt.strip("`").split("\n", 1)[1].rsplit("```", 1)[0]
    u = r.get("usage") or {}  # BYOK keys report cost under upstream_inference_cost
    return as_obj(json.loads(txt)), float(u.get("cost") or (u.get("cost_details") or {}).get("upstream_inference_cost") or 0)


# ---------- database (Neon Postgres over HTTPS; floats and text only) ----------
def q(sql, params=()):
    uri = E("DATABASE_URL")
    host = uri.split("@")[1].split("/")[0].replace(".c-", "-pooler.c-", 1) if "-pooler" not in uri else uri.split("@")[1].split("/")[0]
    r = _http("https://%s/sql" % host, {"Neon-Connection-String": uri}, {"query": sql, "params": list(params)})
    return r.get("rows", [])


SCHEMA = [
    "CREATE TABLE IF NOT EXISTS seen_news(id TEXT PRIMARY KEY, ts TEXT, source TEXT, headline TEXT, decision TEXT, why TEXT)",
    """CREATE TABLE IF NOT EXISTS trades(id SERIAL PRIMARY KEY, symbol TEXT, entry_ts TEXT, entry_day TEXT,
      notional FLOAT8, qty FLOAT8, entry_price FLOAT8, news_id TEXT, news_url TEXT, source TEXT, headline TEXT, reason TEXT,
      confidence FLOAT8, buy_order TEXT, sell_order TEXT, status TEXT, exit_ts TEXT, exit_price FLOAT8, exit_reason TEXT, ret FLOAT8)""",
    "CREATE TABLE IF NOT EXISTS costs(ts TEXT, day TEXT, what TEXT, usd FLOAT8)",
    "CREATE TABLE IF NOT EXISTS trust(source TEXT PRIMARY KEY, score FLOAT8, n INT)",
    "CREATE TABLE IF NOT EXISTS config(k TEXT PRIMARY KEY, v TEXT)",
    "CREATE TABLE IF NOT EXISTS mail(msgid TEXT PRIMARY KEY, ts TEXT, direction TEXT, subject TEXT, status TEXT, note TEXT)",
    "CREATE TABLE IF NOT EXISTS snap(ts TEXT, equity FLOAT8, cash FLOAT8)",
    "CREATE TABLE IF NOT EXISTS log(ts TEXT, msg TEXT)",
]


def init_db():
    for s in SCHEMA:
        q(s)


def log(msg):
    print(now(), msg, flush=True)
    try:
        q("INSERT INTO log VALUES($1,$2)", (now(), msg[:500]))
    except Exception as e:  # logging must never crash the loop
        print("log failed", e)


def now():
    return dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")


def cfg():
    return {r["k"]: json.loads(r["v"]) for r in q("SELECT k, v FROM config")}


def set_cfg(k, v):
    q("INSERT INTO config VALUES($1,$2) ON CONFLICT (k) DO UPDATE SET v=$2", (k, json.dumps(v)))


# ---------- email (Gmail app password) ----------
def send_mail(subject, body, to=None):
    m = EmailMessage()
    m["From"], m["To"], m["Subject"] = E("GMAIL_USER"), to or E("REPORT_TO"), subject
    m.set_content(body)
    with smtplib.SMTP_SSL("smtp.gmail.com", 465, timeout=30) as s:
        s.login(E("GMAIL_USER"), E("GMAIL_APP_PASSWORD")); s.send_message(m)


def fetch_inbox(limit=30):
    """Latest messages from the investment head's address only (the caller still checks DKIM/SPF)."""
    out = []
    m = imaplib.IMAP4_SSL("imap.gmail.com")
    m.login(E("GMAIL_USER"), E("GMAIL_APP_PASSWORD")); m.select("INBOX", readonly=True)
    _, ids = m.search(None, "FROM", "squad_1@pg27.mesaschool.co")  # other senders are never read
    for i in ids[0].split()[-limit:]:
        _, d = m.fetch(i, "(BODY.PEEK[])")
        msg = email.message_from_bytes(d[0][1])
        body = ""
        for part in (msg.walk() if msg.is_multipart() else [msg]):
            if part.get_content_type() == "text/plain":
                body = part.get_payload(decode=True).decode(part.get_content_charset() or "utf-8", "replace"); break
        out.append({"msgid": msg.get("Message-ID", i.decode()), "from": msg.get("From", ""), "subject": msg.get("Subject", ""),
                    "auth": (msg.get_all("Authentication-Results") or [""])[0],  # topmost = the receiving server's own verdict
                    "body": body[:4000]})
    m.logout()
    return out
