import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import datetime as dt
from logic import clamp_changes, update_trust, size_order, sender_ok, exit_reason, clamp01, closing_out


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
