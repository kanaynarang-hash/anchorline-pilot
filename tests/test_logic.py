import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import datetime as dt
from logic import clamp_changes, update_trust, size_order, sender_ok, exit_reason, clamp01, closing_out, parse_8k_feed, filing_text, filing_docs, as_obj, no_new_buys


def test_clamp_never_exceeds_pilot_rules():
    c = clamp_changes({"max_position_pct": 0.5, "max_hold_days": 9, "min_confidence": 0.0, "bogus": 1})
    assert c == {"max_position_pct": 0.10, "max_hold_days": 3, "min_confidence": 0.5}


def test_clamp_halt_and_symbols():
    c = clamp_changes({"halt_new_buys": True, "excluded_symbols": ["tsla", "x" * 40, 5]})
    assert c == {"halt_new_buys": True, "excluded_symbols": ["TSLA"]}


def test_trust_moves_with_outcome_and_stays_bounded():
    assert update_trust(0.5, 0.04) > 0.5
    assert update_trust(0.5, -0.04) < 0.5
    assert update_trust(0.95, 0.5) == 0.95
    assert update_trust(0.1, -0.5) == 0.1


def test_size_scales_with_confidence_and_respects_cap():
    assert size_order(100_000, 100_000, 0, confidence=1.0, max_pct=0.10, base_pct=0.05) == 5_000
    assert size_order(100_000, 100_000, 8_000, confidence=1.0, max_pct=0.10, base_pct=0.05) == 2_000
    assert size_order(100_000, 3_000, 0, confidence=1.0, max_pct=0.10, base_pct=0.05) == 0


def test_sender_must_match_exactly():
    ok = "Karthik <squad_1@pg27.mesaschool.co>"
    assert sender_ok(ok, "mx: dkim=pass header.d=pg27.mesaschool.co")
    assert not sender_ok("evil <squad_1@pg27.mesaschool.co.evil.com>", "dkim=pass")
    assert not sender_ok(ok, "dkim=fail spf=fail")


DAYS = [dt.date(2026, 12, d) for d in (14, 15, 16, 17, 18)]


def test_time_exit_happens_a_day_early_so_we_never_breach_three_days():
    entry = dt.date(2026, 12, 14)
    assert exit_reason(entry, dt.date(2026, 12, 15), DAYS, 3, 0.0) is None
    assert exit_reason(entry, dt.date(2026, 12, 16), DAYS, 3, 0.0) == "time limit"


def test_stop_loss_and_take_profit_fire_any_day():
    d = dt.date(2026, 12, 14)
    assert exit_reason(d, d, DAYS, 3, -0.05) == "stop loss"
    assert exit_reason(d, d, DAYS, 3, 0.06) == "take profit"


def test_notes_are_trimmed():
    c = clamp_changes({"notes": ["a" * 500, 7, "keep energy out"]})
    assert c["notes"] == ["a" * 300, "keep energy out"]


def test_forged_sender_with_attackers_own_dkim_is_rejected():
    ok = "Karthik <squad_1@pg27.mesaschool.co>"
    spoof = "mx.google.com; spf=pass smtp.mailfrom=x@attacker.com; dkim=pass header.i=@attacker.com; dmarc=fail header.from=pg27.mesaschool.co"
    assert not sender_ok(ok, spoof)


def test_real_workspace_mail_is_accepted():
    ok = "Karthik <squad_1@pg27.mesaschool.co>"
    assert sender_ok(ok, "mx.google.com; dkim=pass header.i=@pg27.mesaschool.co header.s=google; dmarc=pass header.from=pg27.mesaschool.co")
    assert sender_ok(ok, "mx.google.com; spf=pass smtp.mailfrom=a@pg27.mesaschool.co; dmarc=pass (p=NONE) header.from=pg27.mesaschool.co")


def test_confidence_is_always_between_0_and_1():
    assert clamp01(85) == 1.0 and clamp01(-3) == 0.0 and clamp01("high") == 0.0 and clamp01("0.7") == 0.7


def test_spf_pass_for_the_school_domain_is_accepted_but_not_for_others():
    ok = "Karthik <squad_1@pg27.mesaschool.co>"
    assert sender_ok(ok, "mx.google.com; spf=pass (google.com: domain of squad_1@pg27.mesaschool.co designates 1.2.3.4) smtp.mailfrom=squad_1@pg27.mesaschool.co")
    assert not sender_ok(ok, "mx.google.com; spf=pass smtp.mailfrom=bot@attacker.com")


def test_everything_is_closed_out_in_the_last_45_minutes_of_the_final_day_only():
    assert closing_out("2026-12-18", "2026-12-18", 40)
    assert not closing_out("2026-12-18", "2026-12-18", 120)
    assert not closing_out("2026-12-18", "2026-12-17", 10)


SAMPLE_FEED = """<?xml version="1.0" encoding="ISO-8859-1" ?>
<feed xmlns="http://www.w3.org/2005/Atom"><title>Latest Filings</title>
<entry><title>8-K - Acme Corp (0000123456) (Filer)</title>
<link rel="alternate" type="text/html" href="https://www.sec.gov/Archives/edgar/data/123456/000012345626000007/0000123456-26-000007-index.htm"/>
<summary type="html"> &lt;b&gt;Filed:&lt;/b&gt; 2026-12-16 &lt;b&gt;AccNo:&lt;/b&gt; 0000123456-26-000007 &lt;b&gt;Size:&lt;/b&gt; 120 KB&lt;br&gt;Item 2.02: Results of Operations and Financial Condition&lt;br&gt;Item 9.01: Financial Statements and Exhibits</summary>
<updated>2026-12-16T08:05:11-05:00</updated><id>urn:tag:sec.gov,2008:accession-number=0000123456-26-000007</id></entry>
<entry><title>8-K - Tiny Unlisted LLC (0000999999) (Filer)</title>
<link rel="alternate" type="text/html" href="https://www.sec.gov/Archives/edgar/data/999999/000099999926000001/0000999999-26-000001-index.htm"/>
<summary type="html"> &lt;b&gt;AccNo:&lt;/b&gt; 0000999999-26-000001&lt;br&gt;Item 8.01: Other Events</summary>
<updated>2026-12-16T08:06:00-05:00</updated><id>urn:tag:sec.gov,2008:accession-number=0000999999-26-000001</id></entry>
<entry><title>8-K - Acme Corp (0000123456) (Subject)</title>
<link rel="alternate" type="text/html" href="https://www.sec.gov/Archives/edgar/data/123456/000012345626000007/0000123456-26-000007-index.htm"/>
<summary type="html">&lt;b&gt;AccNo:&lt;/b&gt; 0000123456-26-000007&lt;br&gt;Item 2.02: Results</summary><updated>2026-12-16T08:05:11-05:00</updated><id>x</id></entry>
</feed>"""


def test_feed_keeps_listed_companies_once_with_items_and_link():
    got = parse_8k_feed(SAMPLE_FEED, {123456: "ACME"})
    assert len(got) == 1 and got[0]["symbol"] == "ACME" and got[0]["acc"] == "0000123456-26-000007"
    assert got[0]["items"] == ["2.02", "9.01"] and got[0]["url"].endswith("-index.htm")


def test_feed_survives_garbage():
    assert parse_8k_feed("<html>blocked</html>", {1: "X"}) == []


def test_filing_text_starts_at_the_first_item():
    html = "<html><body><p>UNITED STATES SEC FORM 8-K</p><p>Item 2.02 Results of Operations.</p><p>Revenue rose 12% to $4.1 billion.</p></body></html>"
    t = filing_text(html)
    assert t.startswith("Item 2.02") and "Revenue rose 12%" in t and "<p>" not in t
    assert filing_text("<p>nothing here</p>") == ""


def test_press_release_text_is_kept_even_without_an_item_heading():
    html = "<html><body><h1>Acme Reports Record Quarter</h1><p>Revenue rose 12% to $4.1 billion and the board raised guidance.</p></body></html>"
    assert filing_text(html, require_item=False).startswith("Acme Reports Record Quarter")
    assert filing_text(html) == ""


def test_filing_page_links_split_into_main_document_and_press_release():
    page = ('<a href="/ix?doc=/Archives/edgar/data/1/000/tm1_8k.htm">8-K</a><a href="/Archives/edgar/data/1/000/tm1_ex2-3.htm">x</a>'
            '<a href="/Archives/edgar/data/1/000/tm1_ex99-1.htm">pr</a><a href="/Archives/edgar/data/1/000/0001-26-000001-index.htm">i</a>'
            '<a href="/Archives/edgar/data/1/000/pic.jpg">img</a>')
    main, press = filing_docs(page)
    assert main.endswith("tm1_8k.htm") and press.endswith("tm1_ex99-1.htm")
    assert filing_docs("<p>none</p>") == (None, None)


def test_model_reply_that_is_a_bare_list_still_reads_as_decisions():
    assert as_obj([{"id": "1"}]) == {"decisions": [{"id": "1"}]}
    assert as_obj({"decisions": []}) == {"decisions": []}
    assert as_obj("oops") == {}


def test_no_new_buys_after_the_pilot_window_or_in_the_last_hour_of_its_final_day():
    assert not no_new_buys("2026-12-18", "2026-12-16", 300)      # normal day: buying allowed
    assert no_new_buys("2026-12-18", "2026-12-18", 50)           # last hour of the last day
    assert not no_new_buys("2026-12-18", "2026-12-18", 200)      # earlier on the last day
    assert no_new_buys("2026-12-18", "2026-12-21", 390)          # after the window


def test_forged_auth_headers_with_lookalike_domains_are_rejected():
    frm = "Karthik <squad_1@pg27.mesaschool.co>"
    for bad in ("mx; dkim=pass header.i=@mesaschool.co.evil.com",
                "mx; spf=pass smtp.mailfrom=x@notmesaschool.co",
                "mx; spf=pass smtp.mailfrom=bounce@mesaschool.co.evil.com",
                "mx; dmarc=pass header.from=mesaschool.co.evil.com",
                "mx; dkim=pass header.d=notmesaschool.co"):
        assert not sender_ok(frm, bad), bad
    for good in ("mx; dkim=pass header.i=@pg27.mesaschool.co header.s=g",
                 "mx; dkim=pass header.i=squad_1@pg27.mesaschool.co",
                 "mx; dkim=pass header.d=mesaschool.co",
                 "mx; spf=pass smtp.mailfrom=squad_1@pg27.mesaschool.co",
                 "mx; dmarc=pass (p=NONE) header.from=pg27.mesaschool.co"):
        assert sender_ok(frm, good), good


def test_leftover_positions_are_closed_out_on_any_day_after_the_pilot_ends():
    assert closing_out("2026-12-18", "2026-12-21", 390)
    assert not closing_out("2026-12-18", "2026-12-17", 5)
