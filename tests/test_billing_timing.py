"""A charge that posts on a schedule is not a change in run rate.

A rolling 30-day window ending on the 1st holds two month-start postings; the
30 days before it hold one. With a flat $100/day of usage and a $10,000 support
fee on the 1st, the bill is the same every month and explain_cost_change said
costs rose $10,000 and, with flat users, called it "pure cost inflation".

Worked example used throughout:
  usage    $100/day, every day
  fee      $10,000 on the 1st of each month
  now      2026-11-01 to 2026-12-02 (31 days): Nov 1 and Dec 1 post, $23,100
  before   2026-10-01 to 2026-11-01 (31 days): Oct 1 posts, $13,100
  raw change +$10,000, run-rate change $0
"""
from __future__ import annotations

from datetime import date, timedelta

import pytest

from finops import billing_timing as bt
from finops.connectors.business_metrics import explain_cost_change

NOW = (date(2026, 11, 1), date(2026, 12, 2))
BEFORE = (date(2026, 10, 1), date(2026, 11, 1))
SPAN_START = BEFORE[0] - timedelta(days=bt.LOOKBACK_PAD_DAYS)


def _series(base=100.0, fee=10_000.0, fee_day=1, start=SPAN_START, end=NOW[1], growth=0.0):
    out, d, i = {}, start, 0
    while d < end:
        out[d.isoformat()] = base + growth * i + (fee if d.day == fee_day else 0.0)
        d += timedelta(days=1)
        i += 1
    return out


def _window(series, start, end):
    return sum(v for d, v in series.items() if start <= date.fromisoformat(d) < end)


def _analyze(series_by_key, **kw):
    return bt.analyze(series_by_key, NOW[0], NOW[1], BEFORE[0], BEFORE[1], **kw)


def test_the_worked_example_is_what_the_docstring_says():
    s = _series()
    assert _window(s, *NOW) == pytest.approx(23_100.0)
    assert _window(s, *BEFORE) == pytest.approx(13_100.0)


def test_a_monthly_fee_posting_twice_is_timing_not_change():
    t = _analyze({"aws: AWS Support": _series()})
    assert t["checked"] is True
    assert t["timing_delta_usd"] == pytest.approx(10_000.0, abs=1.0)
    (charge,) = t["periodic_charges"]
    assert charge["period"] == "monthly"
    assert (charge["postings_now"], charge["postings_before"]) == (2, 1)
    assert charge["typical_posting_usd"] == pytest.approx(10_000.0)


def test_real_growth_is_left_alone():
    t = _analyze({"aws: EC2": _series(fee=0.0, growth=2.0)})
    assert t["checked"] is True
    assert t["timing_delta_usd"] == 0.0
    assert t["periodic_charges"] == []


def test_a_repriced_fee_shows_as_a_real_change():
    # The fee doubles from Nov 1. Windows that each hold one posting.
    s = _series()
    for d in list(s):
        if date.fromisoformat(d) >= date(2026, 11, 1) and date.fromisoformat(d).day == 1:
            s[d] += 9_000.0
    now = (date(2026, 11, 1), date(2026, 12, 1))
    before = (date(2026, 10, 1), date(2026, 10, 31))
    t = bt.analyze({"k": s}, now[0], now[1], before[0], before[1])
    raw = _window(s, *now) - _window(s, *before)
    # One posting in each window, so nearly all of the raw change survives.
    assert raw - t["timing_delta_usd"] == pytest.approx(9_000.0, rel=0.06)


def test_a_weekend_shape_is_not_a_schedule():
    s, d = {}, SPAN_START
    while d < NOW[1]:
        s[d.isoformat()] = 300.0 if d.weekday() >= 5 else 100.0
        d += timedelta(days=1)
    t = _analyze({"k": s})
    assert t["periodic_charges"] == [] and t["timing_delta_usd"] == 0.0
    assert t["isolated_charges"] == []


def test_one_large_day_is_listed_and_not_restated():
    s = _series(fee=0.0)
    s["2026-11-12"] += 5_000.0
    t = _analyze({"k": s})
    assert t["timing_delta_usd"] == 0.0
    assert t["isolated_charges"] == [
        {"series": "k", "day": "2026-11-12", "amount_usd": 5_000.0, "window": "now"}]


def test_a_series_with_too_few_days_is_not_read():
    s = {d: v for d, v in _series().items() if d >= "2026-11-20"}
    t = _analyze({"gcp: all services": s}, unchecked=["datadog"])
    assert t["checked"] is False
    assert t["timing_delta_usd"] == 0.0
    assert t["unchecked"] == ["datadog", "gcp: all services"]


# ── explain_cost_change ──────────────────────────────────────────────────────

_FLAT = {"mau": 10_000, "mrr_usd": 200_000.0}


def test_flat_users_and_a_double_posting_is_not_called_inflation():
    s = _series()
    out = explain_cost_change(
        cost_now=_window(s, *NOW), cost_before=_window(s, *BEFORE),
        metrics_now=_FLAT, metrics_before=_FLAT,
        timing=_analyze({"aws: AWS Support": s}))
    text = " ".join(out["findings"])
    assert "inflation" not in text
    assert "billing timing" in out["findings"][0]
    assert out["verdict"] == "healthy"
    assert not [x for x in out["signals"] if x["type"] == "negative"]
    # As billed is still reported, beside the accrual restatement.
    assert out["cost_change"]["delta"] == "$+10,000.00"
    assert out["billing_timing"]["timing_delta_usd"] == pytest.approx(10_000.0, abs=1.0)
    assert abs(out["billing_timing"]["run_rate_delta_usd"]) < 1.0


def test_real_inflation_is_still_called_inflation_when_timing_was_read():
    s = _series(fee=0.0, growth=3.0)
    out = explain_cost_change(
        cost_now=_window(s, *NOW), cost_before=_window(s, *BEFORE),
        metrics_now=_FLAT, metrics_before=_FLAT,
        timing=_analyze({"aws: EC2": s}))
    assert "pure cost inflation" in " ".join(out["findings"])
    assert out["verdict"] == "investigate"


def test_without_a_daily_series_the_cause_is_not_asserted():
    out = explain_cost_change(
        cost_now=23_100.0, cost_before=13_100.0,
        metrics_now=_FLAT, metrics_before=_FLAT)
    text = " ".join(out["findings"])
    assert "pure cost inflation" not in text
    assert "has not been ruled out" in text
    assert out["billing_timing"]["checked"] is False
