"""Dashboard pages (plain HTML, no framework). Three views: /karthik, /family, /anand."""
import html
import os

import services as S

START = 100000.0
CSS = """
:root{--ink:#111;--mute:#767676;--line:#e9e9e9;--chip:#efefef;--red:#e60023;--gain:#0a7a3d;--gain-bg:#e3f3e8;--loss:#b3261e;--loss-bg:#fde8e6;--open-bg:#f1f1ee}
*{box-sizing:border-box}
body{margin:0;background:#fff;color:var(--ink);font:15px/1.5 -apple-system,"Helvetica Neue",Helvetica,Arial,sans-serif}
a{color:inherit}a:focus-visible,button:focus-visible{outline:3px solid #0074e8;outline-offset:2px;border-radius:8px}
header{position:sticky;top:0;z-index:5;background:rgba(255,255,255,.94);backdrop-filter:blur(8px);display:flex;align-items:center;gap:8px;padding:12px 20px;flex-wrap:wrap}
.logo{display:flex;align-items:center;gap:10px;font-weight:700;font-size:18px;margin-right:12px;text-decoration:none}
.logo i{width:34px;height:34px;border-radius:50%;background:var(--red);color:#fff;display:grid;place-items:center;font-style:normal;font-weight:700}
nav{display:flex;gap:4px;flex-wrap:wrap}
nav a{padding:10px 16px;border-radius:999px;font-weight:600;text-decoration:none}
nav a:hover{background:var(--chip)}nav a[aria-current=page]{background:var(--ink);color:#fff}
main{max-width:1180px;margin:0 auto;padding:12px 20px 64px}
h1{font-size:34px;line-height:1.15;margin:18px 0 6px;letter-spacing:-.02em}
h2{font-size:22px;margin:40px 0 14px;letter-spacing:-.01em}
.sub{color:var(--mute);margin:0 0 22px;max-width:62ch}
.tiles{display:grid;grid-template-columns:repeat(auto-fit,minmax(160px,1fr));gap:12px}
.tile{background:var(--chip);border-radius:24px;padding:18px 20px}
.tile b{display:block;font-size:30px;line-height:1.1;letter-spacing:-.02em}.tile>span{color:var(--mute);font-size:14px}
.tile.hero{grid-column:span 2;background:var(--ink);color:#fff}.tile.hero>span{color:#bdbdbd}.tile.hero b{font-size:44px}
.up{color:var(--gain)}.dn{color:var(--loss)}.hero .up{color:#7ee2a1}.hero .dn{color:#ff9a92}
.card{background:#fff;border:1px solid var(--line);border-radius:24px;padding:18px 20px;margin-top:12px}
.masonry{columns:3 280px;column-gap:16px}
.pin{break-inside:avoid;margin:0 0 16px;border-radius:24px;overflow:hidden;background:#fff;border:1px solid var(--line);transition:box-shadow .15s}
.pin:hover{box-shadow:0 6px 24px rgba(0,0,0,.12)}
.pin .top{padding:20px 20px 18px;background:var(--open-bg)}
.pin.gain .top{background:var(--gain-bg)}.pin.loss .top{background:var(--loss-bg)}
.pin .sym{font-size:34px;font-weight:800;letter-spacing:-.03em;line-height:1}
.pin .res{font-size:18px;font-weight:700;margin-top:6px}
.pin .body{padding:14px 20px 18px}.pin h3{font-size:16px;line-height:1.3;margin:0 0 8px}.pin h3 a{text-decoration:none}.pin h3 a:hover{text-decoration:underline}.pin p{margin:0 0 10px;color:#333}
.meta{display:flex;flex-wrap:wrap;gap:6px;margin-top:8px}
.chip{background:var(--chip);border-radius:999px;padding:4px 12px;font-size:13px;font-weight:600}
.chip.red{background:var(--red);color:#fff}
.src{font-size:13px;color:var(--mute);word-break:break-word}
.grid2{display:grid;grid-template-columns:repeat(auto-fit,minmax(340px,1fr));gap:16px;align-items:start}
table{width:100%;border-collapse:collapse}th,td{text-align:left;padding:8px 6px;border-bottom:1px solid var(--line);font-size:14px;vertical-align:top}th{color:var(--mute);font-weight:600}
tr:last-child td{border-bottom:0}
.note{color:var(--mute);font-size:13px;margin:6px 0 0}.empty{padding:28px;text-align:center;color:var(--mute);background:var(--chip);border-radius:24px}
.card h2{margin:0 0 10px;font-size:18px}
@media(max-width:640px){h1{font-size:28px}.tile.hero b{font-size:38px}header{padding:10px 14px}main{padding:8px 14px 48px}}
@media(prefers-reduced-motion:reduce){*{transition:none!important}}
"""


def e(x):
    return html.escape(str(x if x is not None else ""))


def page(title, current, body):
    links = "".join('<a href="/%s"%s>%s</a>' % (p, ' aria-current="page"' if p == current else "", n)
                    for p, n in (("karthik", "Karthik"), ("family", "Family"), ("anand", "Mr Anand")))
    return ("<!doctype html><html lang=en><meta charset=utf-8><meta name=viewport content='width=device-width,initial-scale=1'><title>%s</title><style>%s</style>"
            "<header><a class=logo href=/><i>A</i>Anchorline</a><nav>%s</nav></header><main>%s</main></html>" % (e(title), CSS, links, body))


def pct(x):
    return '<span class="%s">%+.2f%%</span>' % ("up" if x >= 0 else "dn", x * 100)


def chart(snaps):
    if len(snaps) < 2:
        return "<div class=empty>The chart appears after the system records a few readings.</div>"
    step = max(1, len(snaps) // 200)
    v = [float(s["equity"]) for s in snaps][::step]
    lo, hi = min(v + [START]) - 250, max(v + [START]) + 250  # padding keeps a flat line mid-chart
    span = hi - lo
    xy = [(i * 800 / (len(v) - 1), 170 - (y - lo) / span * 150 - 10) for i, y in enumerate(v)]
    pts = " ".join("%.1f,%.1f" % p for p in xy)
    base = 170 - (START - lo) / span * 150 - 10
    return ("<div class=card><svg viewBox='0 0 800 170' style='width:100%%;height:auto' role=img aria-label='Portfolio value over time'>"
            "<polygon fill='#fdecee' points='0,170 %s 800,170'/><line x1=0 x2=800 y1=%.1f y2=%.1f stroke='#cfcfcf' stroke-dasharray='5 5'/>"
            "<polyline fill=none stroke='#e60023' stroke-width=3 stroke-linejoin=round points='%s'/><circle cx=%.1f cy=%.1f r=5 fill='#e60023'/></svg>"
            "<p class=note>Portfolio value over time. The dashed line is the $100,000 start.</p></div>" % (pts, base, base, pts, xy[-1][0], xy[-1][1]))


def load():
    acct = S.alp("/v2/account")
    trades = S.q("SELECT * FROM trades ORDER BY id DESC")
    try:  # current gain on open positions; if Alpaca is slow the page still loads without it
        now = {p["symbol"]: float(p["unrealized_plpc"]) for p in S.alp("/v2/positions", tries=2)}
    except Exception:
        now = {}
    for t in trades:
        t["live"] = now.get(t["symbol"]) if t["status"] in ("open", "closing") else None
    return {"acct": acct, "eq": float(acct["equity"]), "cash": float(acct["cash"]),
            "trades": trades, "snaps": S.q("SELECT equity FROM snap ORDER BY ts")}


def tiles(items, hero=None):
    out = ""
    if hero:
        out += '<div class="tile hero"><b>%s</b><span>%s</span></div>' % (hero[1], hero[0])
    return '<div class=tiles>' + out + "".join('<div class=tile><b>%s</b><span>%s</span></div>' % (v, l) for l, v in items) + "</div>"


def stats(d):
    closed = [t for t in d["trades"] if t["status"] == "closed"]
    wins = [t for t in closed if (t["ret"] or 0) > 0]
    return closed, wins, [t for t in d["trades"] if t["status"] in ("open", "pending", "closing")]


def tone(t):
    r = t["ret"] if t["ret"] is not None else t.get("live") or 0
    return "gain" if r > 0 else "loss" if r < 0 else ""


def pin(t, share=None, full=True):
    amt = (t["notional"] or 0) * (share or 1)
    since = "Open since %s" % e(t["entry_day"])
    res = pct(t["ret"]) if t["ret"] is not None else (pct(t["live"]) + " so far") if t.get("live") is not None else since
    href = t["news_url"] if str(t["news_url"]).startswith("http") else "#"
    chips = '<span class=chip>$%.0f%s</span>' % (amt, "" if share else " bought")
    if t["ret"] is None and t.get("live") is not None:
        chips += '<span class=chip>%s</span>' % since
    if t["exit_reason"]:
        chips += '<span class=chip>Sold: %s</span>' % e(t["exit_reason"])
    if t["status"] in ("pending", "closing"):
        chips += '<span class="chip red">%s</span>' % ("Order placed" if t["status"] == "pending" else "Selling")
    head = ('<a href="%s" target=_blank rel=noopener>%s</a>' % (e(href), e(t["headline"]))) if full else "Why we bought"
    src = '<div class=src>News source: %s</div>' % e(str(t["source"]).replace("|", ", ")) if full else ""
    return ('<article class="pin %s"><div class=top><div class=sym>%s</div><div class=res>%s</div></div><div class=body><h3>%s</h3><p>%s</p>%s<div class=meta>%s</div></div></article>'
            % (tone(t), e(t["symbol"]), res, head, e(t["reason"]), src, chips))


def rows(items, cols, none):
    if not items:
        return "<div class=empty>%s</div>" % none
    return "<table><tr>%s</tr>%s</table>" % ("".join("<th>%s</th>" % c for c in cols), "".join("<tr>%s</tr>" % "".join("<td>%s</td>" % c for c in r) for r in items))


def karthik():
    d = load(); closed, wins, openp = stats(d)
    eq = d["eq"]
    cost_days = S.q("SELECT day, sum(usd) AS u, count(*) AS n FROM costs GROUP BY day ORDER BY day DESC")
    pins = "".join(pin(t) for t in d["trades"] if t["status"] != "failed") or "<div class=empty>No trades yet. The system buys only when a specific news event gives a clear reason, so quiet days are normal.</div>"
    mail = rows([(e(m["ts"][:16].replace("T", " ")), e(m["subject"]), e(m["status"]), e(m["note"])) for m in S.q("SELECT * FROM mail ORDER BY ts DESC LIMIT 15")],
                ("Received", "Subject", "Result", "Summary"), "No emails from Karthik yet.")
    trust = rows([(e(r["source"]), "%.2f" % r["score"], r["n"]) for r in S.q("SELECT * FROM trust ORDER BY score DESC")],
                 ("Source and event type", "Trust", "Closed trades"), "Every source starts at 0.50 and moves after each closed trade.")
    cost = rows([(e(c["day"]), "$%.4f" % c["u"], c["n"]) for c in cost_days], ("Day (IST)", "Model cost", "Calls"), "No model calls yet.")
    nn = ", ".join("%s %s" % (r["decision"], r["n"]) for r in S.q("SELECT decision, count(*) AS n FROM seen_news GROUP BY decision")) or "none yet"
    skips = rows([(e(r["headline"][:90]), e(r["why"])) for r in S.q("SELECT headline, why FROM seen_news WHERE decision='skip' ORDER BY ts DESC LIMIT 10")],
                 ("News headline", "Why we passed"), "Nothing judged yet.")
    logs = "".join("<p class=note>%s  %s</p>" % (e(r["ts"][:19].replace("T", " ")), e(r["msg"])) for r in S.q("SELECT * FROM log ORDER BY ts DESC LIMIT 12"))
    ov = S.cfg().get("overrides", {})
    body = ("<h1>Pilot dashboard</h1><p class=sub>Every trade with its reason, plus what the system costs to run each day. Paper account: no real money.</p>" +
            tiles([("Return", pct(eq / START - 1)), ("Cash", "${:,.0f}".format(d["cash"])), ("Completed trades", len(closed)),
                   ("Win rate", "%d%%" % (100 * len(wins) / len(closed)) if closed else "None yet"), ("Open positions", len(openp))],
                  ("Portfolio value", "${:,.2f}".format(eq))) + chart(d["snaps"]) +
            "<h2>Every trade</h2><div class=masonry>%s</div>" % pins +
            "<div class=grid2><div class=card><h2>Running cost per day</h2>%s</div>" % cost +
            "<div class=card><h2>News judged</h2><p class=note>%s. Passing is a decision too. The latest passes:</p>%s</div>" % (e(nn), skips) +
            "<div class=card><h2>Conditions from Karthik</h2><p class=note>In force: %s</p>%s</div>" % (e(ov or "the defaults"), mail) +
            "<div class=card><h2>Source trust</h2>%s</div></div>" % trust +
            "<div class=card><h2>System log</h2>%s</div>" % logs)
    return page("Anchorline pilot dashboard", "karthik", body)


def family():
    d = load(); closed, wins, openp = stats(d)
    share = float(os.environ.get("FAMILY_SHARE", 1 / 14))
    eq = d["eq"]
    pins = "".join(pin(t, share, full=False) for t in d["trades"] if t["status"] != "failed") or "<div class=empty>No trades yet. We will show each one here, with the reason, as it happens.</div>"
    body = ("<h1>Your family's share</h1><p class=sub>This family holds %.1f%% of the pilot portfolio (one of 14 equal shares). Amounts below are your share of each trade.</p>" % (share * 100) +
            tiles([("Started with", "${:,.2f}".format(START * share)), ("Gain or loss", ("+" if eq >= START else "-") + "${:,.2f}".format(abs((eq - START) * share))), ("Return", pct(eq / START - 1))],
                  ("Your share today", "${:,.2f}".format(eq * share))) + chart(d["snaps"]) +
            "<h2>Trades made for you</h2><div class=masonry>%s</div>" % pins +
            "<p class=note>Paper trading with pretend money. Not investment advice.</p>")
    return page("Your family's share", "family", body)


def anand():
    d = load(); closed, wins, openp = stats(d)
    eq = d["eq"]
    last = "".join(pin(t, full=False) for t in d["trades"][:6] if t["status"] != "failed") or "<div class=empty>No trades yet.</div>"
    body = ("<h1>How the portfolio is doing</h1><p class=sub>The overall picture in one screen.</p>" +
            tiles([("Total return", pct(eq / START - 1)), ("Completed trades", len(closed)),
                   ("Winning trades", "%d of %d" % (len(wins), len(closed)) if closed else "None yet"), ("Open now", len(openp))],
                  ("Portfolio value", "${:,.2f}".format(eq))) + chart(d["snaps"]) +
            "<h2>Latest trades</h2><div class=masonry>%s</div>" % last)
    return page("Portfolio summary", "anand", body)


def home():
    return page("Anchorline", "", "<h1>Anchorline news-driven pilot</h1><p class=sub>A paper-trading pilot on Alpaca. Pick a view in the top bar.</p>")
