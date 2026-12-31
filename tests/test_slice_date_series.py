"""slice_costs by date: a real series, never the epoch.

Reproduced from dogfooding: slice_costs(dimensions=["date", "ServiceName"],
granularity="DAILY") over a week of AWS spend answered one row per service, all
dated 1970-01-01. Two causes. The AWS connector wrote each record's period with
datetime.isoformat() ("2026-12-01T00:00:00+00:00") and the FOCUS translator
could not read a UTC offset, so it fell back to the epoch. And the fetch never
asked Cost Explorer for days, and dropped each row's own period when it did.
"""
from __future__ import annotations

import asyncio
from datetime import date, datetime, timezone

import pytest

from finops.connectors.aws import AWSConnector
from finops.focus.translators.aws import _parse_dt

EPOCH = datetime(1970, 1, 1, tzinfo=timezone.utc)


# ── the translator reads what the connector writes ────────────────────────────

@pytest.mark.parametrize(("raw", "expected"), [
    ("2026-12-01T00:00:00+00:00", datetime(2026, 12, 1, tzinfo=timezone.utc)),
    ("2026-12-01T00:00:00Z", datetime(2026, 12, 1, tzinfo=timezone.utc)),
    ("2026-12-01T00:00:00.000Z", datetime(2026, 12, 1, tzinfo=timezone.utc)),
    ("2026-12-01 00:00:00", datetime(2026, 12, 1, tzinfo=timezone.utc)),
    ("2026-12-01", datetime(2026, 12, 1, tzinfo=timezone.utc)),
    # An offset is converted, not dropped.
    ("2026-12-01T05:30:00+05:30", datetime(2026, 12, 1, tzinfo=timezone.utc)),
    (datetime(2026, 12, 1), datetime(2026, 12, 1, tzinfo=timezone.utc)),
])
def test_parse_dt_reads_iso_timestamps(raw, expected):
    assert _parse_dt(raw) == expected


def test_parse_dt_reads_an_aware_isoformat_round_trip():
    stamp = datetime(2026, 12, 24, tzinfo=timezone.utc)
    assert _parse_dt(stamp.isoformat()) == stamp


@pytest.mark.parametrize("raw", [None, "", "NULL", "not a date"])
def test_parse_dt_still_falls_back_on_what_is_not_a_date(raw):
    assert _parse_dt(raw) == EPOCH


# ── the connector keeps each Cost Explorer row's own period ───────────────────

def _ce_day(day: str, next_day: str, groups: dict[str, float]) -> dict:
    return {
        "TimePeriod": {"Start": day, "End": next_day},
        "Groups": [
            {"Keys": [svc], "Metrics": {"UnblendedCost": {"Amount": str(amt), "Unit": "USD"}}}
            for svc, amt in groups.items()
        ],
    }


_THREE_DAYS = {"ResultsByTime": [
    _ce_day("2026-12-01", "2026-12-02", {"Amazon EC2": 10.0, "Amazon S3": 1.0}),
    _ce_day("2026-12-02", "2026-12-03", {"Amazon EC2": 20.0}),
    _ce_day("2026-12-03", "2026-12-04", {"Amazon EC2": 30.0, "Amazon S3": 3.0}),
]}


def _connector() -> AWSConnector:
    # No session and no network: only the pure paths are exercised.
    return AWSConnector.__new__(AWSConnector)


def test_build_summary_keeps_the_period_of_each_row():
    summary = _connector()._build_summary(
        "111111111111", date(2026, 12, 1), date(2026, 12, 4), _THREE_DAYS)

    assert [(e.service, e.metadata["period_start"], e.metadata["period_end"])
            for e in summary.entries] == [
        ("Amazon EC2", "2026-12-01", "2026-12-02"),
        ("Amazon S3", "2026-12-01", "2026-12-02"),
        ("Amazon EC2", "2026-12-02", "2026-12-03"),
        ("Amazon EC2", "2026-12-03", "2026-12-04"),
        ("Amazon S3", "2026-12-03", "2026-12-04"),
    ]
    assert summary.total_usd == pytest.approx(64.0)


def _focus_records(granularity: str, response: dict = _THREE_DAYS) -> tuple[list, list[str]]:
    conn = _connector()
    asked: list[str] = []

    async def _get_costs(start_date, end_date, granularity="MONTHLY", **_kw):
        asked.append(granularity)
        return conn._build_summary("111111111111", start_date, end_date, response)

    conn.get_costs = _get_costs
    recs = asyncio.run(conn.get_costs_as_focus(
        date(2026, 12, 1), date(2026, 12, 4), granularity=granularity))
    return recs, asked


def test_daily_focus_records_are_dated_by_day_not_the_epoch():
    recs, asked = _focus_records("DAILY")

    assert asked == ["DAILY"]
    assert all(r.ChargePeriodStart != EPOCH for r in recs)
    assert sorted({r.ChargePeriodStart.date().isoformat() for r in recs}) == [
        "2026-12-01", "2026-12-02", "2026-12-03"]
    first = recs[0]
    assert first.ChargePeriodEnd == datetime(2026, 12, 2, tzinfo=timezone.utc)
    # The billing period is still the window that was asked for.
    assert first.BillingPeriodStart == datetime(2026, 12, 1, tzinfo=timezone.utc)
    assert first.BillingPeriodEnd == datetime(2026, 12, 4, tzinfo=timezone.utc)


def test_rows_without_a_period_fall_back_to_the_window():
    """A summary cached before rows carried a period, or built by a caller that
    passes none, is dated at the window as before, never at the epoch."""
    response = {"ResultsByTime": [{"Groups": _THREE_DAYS["ResultsByTime"][0]["Groups"]}]}
    recs, _ = _focus_records("MONTHLY", response)

    assert {r.ChargePeriodStart for r in recs} == {datetime(2026, 12, 1, tzinfo=timezone.utc)}
    assert {r.ChargePeriodEnd for r in recs} == {datetime(2026, 12, 4, tzinfo=timezone.utc)}


def test_a_daily_slice_of_those_records_is_a_series():
    from finops.slice import parse_spec, run_slice

    recs, _ = _focus_records("DAILY")
    spec = parse_spec({"dimensions": ["date"], "granularity": "DAILY",
                       "metric": "BilledCost", "order_by": "date"})
    rows = run_slice(spec, recs).to_dict()["rows"]

    assert [(r["date"], r["metric"]) for r in rows] == [
        ("2026-12-01", pytest.approx(11.0)),
        ("2026-12-02", pytest.approx(20.0)),
        ("2026-12-03", pytest.approx(33.0)),
    ]


# ── slice_costs asks for days only when the slice is over time ────────────────

def _run_slice_costs(monkeypatch, records, **kwargs):
    """Through the real MCP dispatch, with only the provider fetch replaced."""
    from finops import server
    from tests.mcp_support import call

    calls: list[dict] = []

    async def _records(sd, ed, provider=None, **kw):
        calls.append(kw)
        return records, {}, ["aws"]

    monkeypatch.setattr(server, "_fetch_focus_records", _records)
    out = call("slice_costs", {"start_date": "2026-12-01", "end_date": "2026-12-04", **kwargs})
    return out, calls


def test_slice_costs_by_date_fetches_daily_and_returns_a_series(monkeypatch):
    recs, _ = _focus_records("DAILY")
    out, calls = _run_slice_costs(
        monkeypatch, recs, dimensions=["date"], granularity="DAILY",
        metric="BilledCost", order_by="date")

    assert calls == [{"granularity": "DAILY"}]
    assert [r["date"] for r in out["result"]["rows"]] == [
        "2026-12-01", "2026-12-02", "2026-12-03"]
    assert "time_series_note" not in out


def test_slice_costs_without_date_fetches_as_before(monkeypatch):
    recs, _ = _focus_records("MONTHLY")
    out, calls = _run_slice_costs(monkeypatch, recs, dimensions=["ServiceName"])

    assert calls == [{}]
    assert "time_series_note" not in out


def test_slice_costs_says_so_when_a_provider_has_no_series(monkeypatch):
    """A source that reports one figure for the window is one date bucket. The
    answer names it instead of passing the bucket off as one day's spend."""
    response = {"ResultsByTime": [{"Groups": _THREE_DAYS["ResultsByTime"][0]["Groups"]}]}
    recs, _ = _focus_records("MONTHLY", response)
    out, _calls = _run_slice_costs(
        monkeypatch, recs, dimensions=["date"], granularity="DAILY", metric="BilledCost")

    assert [r["date"] for r in out["result"]["rows"]] == ["2026-12-01"]
    note = out["time_series_note"]
    assert "AWS" in note and "per-day" in note and "whole window" in note
