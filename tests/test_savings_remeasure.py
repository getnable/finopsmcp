"""An estimate must not stand in for the bill once the bill can answer.

A change confirmed on day 2 has under a week of settled billing, so measure.py
prices it at the effective rate or list price and labels it. Nothing came back
for that row: auto_verify_acted_on reads acted_on rows only, so the estimate
stayed as the verified figure after CUR had months of evidence.

Worked example: an instance rightsized, estimated at $120.00/mo at list price.
The bill shows $10.00/day before and $7.00/day after: $91.20/mo measured.
"""
from __future__ import annotations

import tempfile
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
from sqlalchemy import update

from finops.recommendations import measure


@pytest.fixture
def ledger(monkeypatch):
    td = tempfile.TemporaryDirectory()
    monkeypatch.setenv("FINOPS_DB_PATH", str(Path(td.name) / "t.db"))
    import finops.storage.db as db_mod
    db_mod._ENGINE = None
    yield db_mod
    db_mod._ENGINE = None
    td.cleanup()


def _verified_on_estimate(db_mod, resource_id="i-1", est=120.0, days_since_acted=20):
    from finops.recommendations.savings_tracker import mark_verified, record_recommendation
    rid = record_recommendation("rightsizing", "aws", resource_id, "ec2", "acct", {}, {"t": 1},
                                f"downsize {resource_id}", est)
    acted = datetime.now(timezone.utc) - timedelta(days=days_since_acted)
    with db_mod.get_engine().begin() as conn:
        conn.execute(update(db_mod.savings_recommendations)
                     .where(db_mod.savings_recommendations.c.id == rid)
                     .values(status="acted_on", acted_on_at=acted))
    mark_verified(rid, est, basis="list_price")
    return rid, acted


def test_an_estimated_verification_is_repriced_off_the_bill(ledger, monkeypatch):
    from finops.recommendations.savings_tracker import (
        get_recommendation, get_summary, remeasure_estimated,
    )
    rid, acted = _verified_on_estimate(ledger)
    assert get_summary()["verified_bill_measured_monthly_usd"] == 0.0

    monkeypatch.setattr(measure, "_resource_daily_cost",
                        lambda r, start, end: 10.0 if start < acted.date() else 7.0)
    (up,) = remeasure_estimated()

    want = round(3.0 * measure.DAYS_PER_MONTH, 2)
    assert up["previous_basis"] == "list_price" and up["previous_monthly_savings_usd"] == 120.0
    assert up["verified_monthly_savings_usd"] == want
    row = get_recommendation(rid)
    assert row["verified_basis"] == "bill_measured"
    s = get_summary()
    assert s["verified_monthly_usd"] == want
    assert s["verified_bill_measured_monthly_usd"] == want
    assert s["verified_estimated_monthly_usd"] == 0.0
    # Measured rows are not read again.
    assert remeasure_estimated() == []


def test_without_bill_evidence_the_estimate_stays_and_stays_labelled(ledger, monkeypatch):
    from finops.recommendations.savings_tracker import get_recommendation, remeasure_estimated
    rid, _ = _verified_on_estimate(ledger)
    monkeypatch.setattr(measure, "_resource_daily_cost", lambda r, start, end: None)
    assert remeasure_estimated() == []
    assert get_recommendation(rid)["verified_basis"] == "list_price"


def test_a_bill_that_did_not_move_replaces_the_estimate_with_zero(ledger, monkeypatch):
    from finops.recommendations.savings_tracker import get_summary, remeasure_estimated
    _verified_on_estimate(ledger)
    monkeypatch.setattr(measure, "_resource_daily_cost", lambda r, start, end: 10.0)
    (up,) = remeasure_estimated()
    assert up["verified_monthly_savings_usd"] == 0.0
    assert get_summary()["verified_monthly_usd"] == 0.0


# ── a deleted resource ───────────────────────────────────────────────────────

def _row(days_since_acted=20):
    from types import SimpleNamespace
    return SimpleNamespace(
        resource_id="vol-1", resource_type="ebs", region="us-east-1",
        estimated_monthly_savings_usd=80.0,
        acted_on_at=datetime.now(timezone.utc) - timedelta(days=days_since_acted))


def test_a_deleted_resource_is_measured_at_zero_when_the_bill_covers_the_window(monkeypatch):
    row = _row()
    monkeypatch.setattr(measure, "_resource_daily_cost",
                        lambda r, start, end: 2.5 if start < row.acted_on_at.date() else None)
    monkeypatch.setattr(measure, "_cur_has_rows", lambda start, end: True)
    usd, basis = measure.measure_realized_savings(row, 80.0)
    assert basis == "bill_measured"
    assert usd == round(2.5 * measure.DAYS_PER_MONTH, 2)


def test_a_stalled_export_is_not_read_as_a_deleted_resource(monkeypatch):
    row = _row()
    monkeypatch.setattr(measure, "_resource_daily_cost",
                        lambda r, start, end: 2.5 if start < row.acted_on_at.date() else None)
    monkeypatch.setattr(measure, "_cur_has_rows", lambda start, end: False)
    monkeypatch.setattr(measure, "_effective_rate", lambda est, r: None)
    usd, basis = measure.measure_realized_savings(row, 80.0)
    assert (usd, basis) == (80.0, "list_price")


def test_the_after_window_stops_at_a_month(monkeypatch):
    row = _row(days_since_acted=200)
    seen = []

    def daily(r, start, end):
        seen.append((start, end))
        return 5.0
    monkeypatch.setattr(measure, "_resource_daily_cost", daily)
    measure._bill_measured(row)
    after_start, after_end = seen[-1]
    assert (after_end - after_start).days + 1 == measure._MAX_AFTER_DAYS
