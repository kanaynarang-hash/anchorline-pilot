"""Pure rules: no network, fully tested. The LLM never decides these."""
import math
import re

RAILS = {  # hard limits: even a real email from the investment head cannot cross them
    "max_position_pct": (0.01, 0.10),
    "max_hold_days": (1, 3),
    "min_confidence": (0.5, 0.95),
    "max_daily_trades": (1, 30),
}
SENDER = "squad_1@pg27.mesaschool.co"


def clamp_changes(raw):
    out = {}
    for k, (lo, hi) in RAILS.items():
        if k in raw and isinstance(raw[k], (int, float)) and not isinstance(raw[k], bool):
            v = min(max(raw[k], lo), hi)
            out[k] = int(v) if k in ("max_hold_days", "max_daily_trades") else v
    if isinstance(raw.get("halt_new_buys"), bool):
        out["halt_new_buys"] = raw["halt_new_buys"]
    syms = [s.upper() for s in raw.get("excluded_symbols", []) if isinstance(s, str) and re.fullmatch(r"[A-Za-z.]{1,6}", s)]
    if syms:
        out["excluded_symbols"] = syms
    notes = [n[:300] for n in raw.get("notes", []) if isinstance(n, str) and n.strip()][:5]
    if notes:
        out["notes"] = notes
    return out


def update_trust(old, ret, eta=0.08, k=25):
    """Source trust in [0.10, 0.95]; moves with the closed trade's return."""
    return min(0.95, max(0.10, old + eta * math.tanh(k * ret)))


def size_order(equity, cash, existing, confidence, max_pct, base_pct=0.05, reserve_pct=0.05):
    want = base_pct * equity * confidence
    cap = max_pct * equity - existing
    spendable = cash - reserve_pct * equity
    return max(0, round(min(want, cap, spendable), 2))


def sender_ok(from_header, auth_results):
    """Needs the receiving server's own verdict that the mail really came from the school domain.
    Passing SPF/DKIM for someone else's domain (a forged From line) is not enough."""
    m = re.search(r"<([^>]+)>", from_header or "")
    addr = (m.group(1) if m else (from_header or "")).strip().lower()
    if addr != SENDER:
        return False
    a = (auth_results or "").lower()
    school = r"(?:[\w-]+\.)*mesaschool\.co(?![\w.-])"  # whole domain: not mesaschool.co.evil.com, not notmesaschool.co
    dkim = re.search(r"dkim=pass[^;]*?header\.(?:i|d)=(?:[\w.+-]+@|@)?" + school, a)
    dmarc = re.search(r"dmarc=pass[^;]*?header\.from=" + school, a)
    spf = re.search(r"spf=pass[^;]*?smtp\.mailfrom=(?:[^;\s@]*@)?" + school, a)
    return bool(dkim or dmarc or spf)


def clamp01(x):
    try:
        return min(1.0, max(0.0, float(x)))
    except (TypeError, ValueError):
        return 0.0


STOP, TAKE = -0.04, 0.05


def exit_reason(entry_day, today, trading_days, max_hold_days, unrealized):
    """Exit a day early (hold-1) so a missed tick can never breach the 'sold within 3 trading days' rule."""
    if unrealized <= STOP:
        return "stop loss"
    if unrealized >= TAKE:
        return "take profit"
    held = len([d for d in trading_days if entry_day < d <= today])
    return "time limit" if held >= max(1, max_hold_days - 1) else None


def closing_out(pilot_end, today, minutes_to_close, window=45):
    """On the last pilot day, sell everything near the close so every trade is completed before the pilot ends."""
    return today > pilot_end or (today == pilot_end and minutes_to_close <= window)


def parse_8k_feed(xml_text, tickers):
    """SEC 'latest 8-K' Atom feed -> one record per listed filer. tickers maps CIK (int) -> symbol."""
    import html as _h
    out, seen = [], set()
    for e in re.findall(r"<entry>(.*?)</entry>", xml_text or "", re.S):
        t = re.search(r"<title[^>]*>\s*8-K[^-<]*-\s*(.*?)\s*\((\d{4,10})\)\s*\(Filer\)", e, re.S)
        acc = re.search(r"AccNo:(?:</b>|&lt;/b&gt;)\s*(\d{10}-\d{2}-\d{6})", e)
        link = re.search(r'<link[^>]*href="([^"]+)"', e)
        if not (t and acc and link) or acc.group(1) in seen or int(t.group(2)) not in tickers:
            continue
        seen.add(acc.group(1))
        when = re.search(r"<updated>(.*?)</updated>", e)
        out.append({"acc": acc.group(1), "name": _h.unescape(t.group(1)), "symbol": tickers[int(t.group(2))],
                    "items": re.findall(r"Item\s+(\d\.\d{2})", _h.unescape(e)), "url": link.group(1), "time": when.group(1) if when else ""})
    return out


def filing_text(html_text, limit=1500, require_item=True):
    """Plain text of a filing, starting at its first 'Item x.xx' (skips the boilerplate cover page).
    A press release (require_item=False) has no such heading, so its text starts at the top."""
    import html as _h
    t = _h.unescape(re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html_text or ""))).strip()
    m = re.search(r"Item\s+\d\.\d{2}", t)
    if m:
        return t[m.start():m.start() + limit].strip()
    return "" if require_item else t[:limit]


def filing_docs(index_html):
    """From an EDGAR filing page: (main 8-K document path, press-release exhibit 99 path), either may be None."""
    paths = []
    for p in re.findall(r"(/Archives/edgar/data/[^\"'<>\s]+?\.htm)", index_html or ""):
        if "-index" not in p and p not in paths:
            paths.append(p)
    is_ex = lambda p: re.search(r"(^|[_\-/])d?ex[\-_]?\d", p.rsplit("/", 1)[-1], re.I)
    main = next((p for p in paths if not is_ex(p)), None)
    press = next((p for p in paths if re.search(r"ex[\-_]?99", p.rsplit("/", 1)[-1], re.I)), None)
    return main, press


def as_obj(x):
    """The model sometimes answers with a bare list instead of {"decisions": [...]}; never let that crash a scan."""
    return {"decisions": x} if isinstance(x, list) else x if isinstance(x, dict) else {}


def no_new_buys(pilot_end, today, minutes_to_close, window=60):
    """Stop buying once the pilot window is over, and in the final hour of its last day (nothing could be sold in time)."""
    return today > pilot_end or closing_out(pilot_end, today, minutes_to_close, window)
