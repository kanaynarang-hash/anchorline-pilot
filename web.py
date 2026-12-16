"""Dashboard pages (plain HTML, no framework). Three views: /karthik, /family, /anand."""
import html
import os

import services as S

START = 100000.0
CSS = """body{font:15px/1.5 -apple-system,Segoe UI,sans-serif;margin:0;background:#0f1115;color:#e7e9ee}
main{max-width:1050px;margin:0 auto;padding:24px 18px 60px}h1{font-size:22px;margin:0 0 4px}h2{font-size:15px;color:#9aa3b2;margin:30px 0 8px;font-weight:600;text-transform:uppercase;letter-spacing:.06em}
.sub{color:#9aa3b2;margin-bottom:18px}nav a{color:#9aa3b2;margin-right:16px;text-decoration:none}nav a:hover{color:#fff}
.kpis{display:flex;gap:12px;flex-wrap:wrap}.k{background:#171a21;border:1px solid #232733;border-radius:10px;padding:12px 16px;min-width:150px}
.k b{display:block;font-size:22px}.k span{color:#9aa3b2;font-size:12px}table{width:100%;border-collapse:collapse;background:#171a21;border-radius:10px;overflow:hidden}
th,td{text-align:left;padding:8px 10px;border-bottom:1px solid #232733;vertical-align:top;font-size:13px}th{color:#9aa3b2;font-weight:600}
.up{color:#4ade80}.dn{color:#f87171}a{color:#7aa2ff}.note{color:#9aa3b2;font-size:12px;margin-top:6px}"""


def e(x):
    return html.escape(str(x if x is not None else ""))


def page(title, nav, body):
    links = "".join('<a href="/%s">%s</a>' % (p, n) for p, n in (("karthik", "Karthik (full)"), ("family", "Family view"), ("anand", "Mr Anand (summary)")))
    return ("<!doctype html><meta charset=utf-8><meta name=viewport content='width=device-width,initial-scale=1'><title>%s</title><style>%s</style>"
            "<main><nav>%s</nav><h1>%s</h1>%s</main>" % (e(title), CSS, links, e(title), body))


def pct(x):
    return '<span class="%s">%+.2f%%</span>' % ("up" if x >= 0 else "dn", x * 100)


def chart(snaps):
    if len(snaps) < 2:
        return "<p class=note>Chart appears once the system has recorded a few readings.</p>"
    step = max(1, len(snaps) // 200)
    v = [float(s["equity"]) for s in snaps][::step]
    lo, hi = min(v + [START]) - 250, max(v + [START]) + 250  # padding keeps a flat line mid-chart
    span = hi - lo
    pts = " ".join("%.1f,%.1f" % (i * 800 / (len(v) - 1), 150 - (y - lo) / span * 140 - 5) for i, y in enumerate(v))
    base = 150 - (START - lo) / span * 140 - 5
    return ("<svg viewBox='0 0 800 150' style='width:100%%;background:#171a21;border-radius:10px'><line x1=0 x2=800 y1=%.1f y2=%.1f stroke='#333' stroke-dasharray=4 />"
            "<polyline fill=none stroke='#7aa2ff' stroke-width=2 points='%s'/></svg><p class=note>Equity over time. Dashed line = $100,000 start.</p>" % (base, base, pts))


def load():
    acct = S.alp("/v2/account")
    return {"acct": acct, "eq": float(acct["equity"]), "cash": float(acct["cash"]),
            "trades": S.q("SELECT * FROM trades ORDER BY id DESC"), "snaps": S.q("SELECT equity FROM snap ORDER BY ts")}


def kpis(items):
    return '<div class="kpis">' + "".join('<div class="k"><b>%s</b><span>%s</span></div>' % (v, l) for l, v in items) + "</div>"


def stats(d):
    closed = [t for t in d["trades"] if t["status"] == "closed"]
    wins = [t for t in closed if (t["ret"] or 0) > 0]
    return closed, wins, [t for t in d["trades"] if t["status"] in ("open", "pending", "closing")]


def karthik():
    d = load(); closed, wins, openp = stats(d)
    eq = d["eq"]
    cost_days = S.q("SELECT day, sum(usd) AS u, count(*) AS n FROM costs GROUP BY day ORDER BY day DESC")
    rows = "".join("<tr><td>%s</td><td><b>%s</b></td><td>%s</td><td>$%.0f</td><td>%s</td><td>%s<div class=note>Source: <a href='%s' target=_blank>%s</a> (%s, trust key)</div></td><td>%s</td></tr>" % (
        e(t["entry_ts"][:16].replace("T", " ")), e(t["symbol"]), e(t["status"]), t["notional"] or 0,
        pct(t["ret"]) if t["ret"] is not None else "–", e(t["reason"]), e(t["news_url"] if str(t["news_url"]).startswith("http") else "#"), e(t["headline"]), e(t["source"]), e(t["exit_reason"])) for t in d["trades"])
    mail = "".join("<tr><td>%s</td><td>%s</td><td>%s</td><td>%s</td></tr>" % (e(m["ts"][:16]), e(m["subject"]), e(m["status"]), e(m["note"]))
                   for m in S.q("SELECT * FROM mail ORDER BY ts DESC LIMIT 15"))
    trust = "".join("<tr><td>%s</td><td>%.2f</td><td>%s</td></tr>" % (e(r["source"]), r["score"], r["n"]) for r in S.q("SELECT * FROM trust ORDER BY score DESC"))
    cost = "".join("<tr><td>%s</td><td>$%.4f</td><td>%s</td></tr>" % (e(c["day"]), c["u"], c["n"]) for c in cost_days)
    news = S.q("SELECT decision, count(*) AS n FROM seen_news GROUP BY decision")
    nn = ", ".join("%s %s" % (r["decision"], r["n"]) for r in news) or "none yet"
    skips = "".join("<tr><td>%s</td><td>%s</td></tr>" % (e(r["headline"][:100]), e(r["why"])) for r in S.q("SELECT headline, why FROM seen_news WHERE decision='skip' ORDER BY ts DESC LIMIT 10"))
    logs = "".join("<div class=note>%s %s</div>" % (e(r["ts"][:19]), e(r["msg"])) for r in S.q("SELECT * FROM log ORDER BY ts DESC LIMIT 12"))
    ov = S.cfg().get("overrides", {})
    body = ('<div class=sub>Full picture: every trade, its reason and the daily cost of running the system. Paper account, no real money.</div>' +
            kpis([("Portfolio value", "$%.2f" % eq), ("Return", pct(eq / START - 1)), ("Cash", "$%.0f" % d["cash"]), ("Completed trades", len(closed)),
                  ("Win rate", "%d%%" % (100 * len(wins) / len(closed)) if closed else "–"), ("Open positions", len(openp))]) +
            chart(d["snaps"]) + "<h2>Every trade</h2><table><tr><th>Opened (UTC)</th><th>Stock</th><th>Status</th><th>Size</th><th>Return</th><th>Reason and news</th><th>Exit</th></tr>%s</table>" % (rows or "<tr><td colspan=7>No trades yet.</td></tr>") +
            "<h2>Cost of running the system, per day</h2><table><tr><th>Day (IST)</th><th>Model cost</th><th>Calls</th></tr>%s</table>" % (cost or "<tr><td colspan=3>No calls yet.</td></tr>") +
            "<h2>News judged</h2><p class=note>%s. A quiet day is a decision: the latest skips and why:</p><table><tr><th>Headline</th><th>Why skipped</th></tr>%s</table>" % (e(nn), skips) +
            "<h2>Conditions in force (from Karthik's emails)</h2><p class=note>%s</p><table><tr><th>Received</th><th>Subject</th><th>Result</th><th>Summary</th></tr>%s</table>" % (e(ov or "defaults"), mail) +
            "<h2>Source trust (learned from closed trades)</h2><table><tr><th>Source | event type</th><th>Trust</th><th>Closed trades</th></tr>%s</table>" % (trust or "<tr><td colspan=3>Starts at 0.50; updates after each closed trade.</td></tr>") +
            "<h2>System log</h2>" + logs)
    return page("Anchorline Capital: pilot dashboard (Karthik)", "karthik", body)


def family():
    d = load(); closed, wins, openp = stats(d)
    share = float(os.environ.get("FAMILY_SHARE", 1 / 14))
    eq = d["eq"]
    rows = "".join("<tr><td>%s</td><td><b>%s</b></td><td>$%.0f</td><td>%s</td><td>%s</td></tr>" % (
        e(t["entry_ts"][:10]), e(t["symbol"]), (t["notional"] or 0) * share, pct(t["ret"]) if t["ret"] is not None else e(t["status"]), e(t["reason"]))
        for t in d["trades"] if t["status"] != "failed")
    body = ("<div class=sub>Representative family view: this family holds %.1f%% of the pilot portfolio (1 of 14 equal shares, shown pro rata).</div>" % (share * 100) +
            kpis([("Your family's share", "$%.2f" % (eq * share)), ("Started with", "$%.2f" % (START * share)),
                  ("Gain / loss", "$%+.2f" % ((eq - START) * share)), ("Return", pct(eq / START - 1))]) +
            chart(d["snaps"]) + "<h2>Your share of each trade</h2><table><tr><th>Date</th><th>Stock</th><th>Your amount</th><th>Result</th><th>Why we bought</th></tr>%s</table>" % (rows or "<tr><td colspan=5>No trades yet.</td></tr>") +
            "<p class=note>Paper trading with pretend money. Not investment advice.</p>")
    return page("Your family's view", "family", body)


def anand():
    d = load(); closed, wins, openp = stats(d)
    eq = d["eq"]
    last = "".join("<li><b>%s</b> %s: %s</li>" % (e(t["symbol"]), pct(t["ret"]) if t["ret"] is not None else e(t["status"]), e(t["headline"][:90])) for t in d["trades"][:6] if t["status"] != "failed")
    body = ("<div class=sub>How the portfolio is doing overall.</div>" +
            kpis([("Portfolio value", "$%.2f" % eq), ("Total return", pct(eq / START - 1)), ("Completed trades", len(closed)),
                  ("Winning trades", "%d of %d" % (len(wins), len(closed)) if closed else "–"), ("Open now", len(openp))]) +
            chart(d["snaps"]) + "<h2>Latest activity</h2><ul>%s</ul>" % (last or "<li>No trades yet.</li>"))
    return page("Anchorline Capital pilot: summary", "anand", body)


def home():
    return page("Anchorline Capital: news-driven pilot", "", "<p class=sub>Paper-trading pilot on Alpaca. Choose a view above.</p>")
