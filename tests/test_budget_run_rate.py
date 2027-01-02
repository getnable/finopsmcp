"""A budget's run rate is spend over the days that have cost data.

Invariants under test:
  - a bill that trails the calendar does not read as less spend: the run rate
    divides by the days of the period that have cost rows, not by the days
    gone by, and the answer says which days those were
  - a gap in local history is not counted as days of $0
  - a provider or account budget counts its own rows' days
  - an invoice is one lump on one date, not a day of spend: a budget with
    nothing else to read keeps the calendar basis and says so
  - no cost data is still "no_data", with a run rate of 0 and no basis claimed
  - estimate_change_cost adds the change to that run rate and says what it
    was read from
"""
from __future__ import annotations

import asyncio
from datetime import date

import pytest

from finops.budget import enforcer

TODAY = date(2027, 1, 10)          # a 31-day month, ten days in


@pytest.fixture
def isolated_db(monkeypatch, tmp_path):
    from finops.storage import db
    monkeypatch.setenv("FINOPS_DATA_DIR", str(tmp_path))
    monkeypatch.delenv("FINOPS_PROFILE", raising=False)
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.delenv("FINOPS_DB_PATH", raising=False)
    if db._ENGINE is not None:
        db._ENGINE.dispose()
    monkeypatch.setattr(db, "_ENGINE", None)
    monkeypatch.setattr(db, "_DATA_DIR", None)
    yield tmp_path
    if db._ENGINE is not None:
        db._ENGINE.dispose()


def _today(monkeypatch, day: date) -> None:
    class _Date(date):
        @classmethod
        def today(cls):
            return cls(day.year, day.month, day.day)
    monkeypatch.setattr(enforcer, "date", _Date)


def _spend(days, amount=100.0, provider="aws", account="111"):
    from finops.storage.snapshots import store_snapshots
    store_snapshots([{"provider": provider, "service": "EC2", "account_id": account,
                      "region": "us-east-1", "snapshot_date": date(2027, 1, d),
                      "amount_usd": amount} for d in days])


def _check(name="Total", scope_type="total", scope_value="*", limit=10_000.0):
    return enforcer.check_budget(
        enforcer.create_budget(name, scope_type, limit, scope_value=scope_value)
        | {"name": name, "scope_type": scope_type, "scope_value": scope_value,
           "limit_usd": limit, "period": "monthly"})


def test_a_bill_three_days_behind_is_not_less_spend(isolated_db, monkeypatch):
    _today(monkeypatch, TODAY)
    _spend(range(1, 8))                           # the 1st to the 7th, $100 a day
    b = _check()
    assert b["spent"] == 700.0
    assert b["days_elapsed"] == 10 and b["days_with_cost_data"] == 7
    assert b["spend_through"] == "2027-01-07"
    assert b["run_rate_basis"] == "days_with_cost_data"
    assert b["run_rate_monthly"] == 3100.0        # $100 a day, not 700 / 10 * 31


def test_the_second_of_the_month_with_one_day_billed(isolated_db, monkeypatch):
    _today(monkeypatch, date(2027, 1, 2))
    _spend([1])
    b = _check()
    assert b["days_elapsed"] == 2 and b["days_with_cost_data"] == 1
    assert b["run_rate_monthly"] == 3100.0


def test_a_gap_in_history_is_not_days_of_zero(isolated_db, monkeypatch):
    _today(monkeypatch, TODAY)
    _spend([2, 5])
    b = _check()
    assert b["days_with_cost_data"] == 2 and b["spend_through"] == "2027-01-05"
    assert b["run_rate_monthly"] == 3100.0


def test_a_provider_budget_counts_its_own_days(isolated_db, monkeypatch):
    _today(monkeypatch, TODAY)
    _spend(range(1, 8))
    _spend(range(1, 11), amount=10.0, provider="gcp", account="proj")
    aws = _check("AWS", "provider", "aws")
    assert aws["days_with_cost_data"] == 7 and aws["run_rate_monthly"] == 3100.0
    gcp = _check("GCP", "provider", "gcp")
    assert gcp["days_with_cost_data"] == 10 and gcp["spend_through"] == "2027-01-10"
    assert gcp["run_rate_monthly"] == 310.0
    acct = _check("Acct", "account", "proj")
    assert acct["days_with_cost_data"] == 10


def test_full_history_reads_as_before(isolated_db, monkeypatch):
    _today(monkeypatch, TODAY)
    _spend(range(1, 11))
    b = _check()
    assert b["days_with_cost_data"] == b["days_elapsed"] == 10
    assert b["run_rate_monthly"] == 3100.0


def test_an_invoice_is_a_lump_not_a_day_of_spend(isolated_db, monkeypatch):
    _today(monkeypatch, TODAY)
    _spend([3], amount=900.0, provider="invoice/acme", account="acme")
    b = _check()
    assert b["status"] == "ok" and b["spent"] == 900.0
    assert b["run_rate_basis"] == "calendar_days" and b["days_with_cost_data"] == 0
    assert b["spend_through"] is None
    assert b["run_rate_monthly"] == 2790.0        # 900 / 10 * 31, not 900 * 31


def test_no_cost_data_claims_no_basis_of_its_own(isolated_db, monkeypatch):
    _today(monkeypatch, TODAY)
    b = _check()
    assert b["status"] == "no_data"
    assert b["run_rate_monthly"] == 0.0 and b["days_with_cost_data"] == 0
    assert b["spend_through"] is None


def test_the_budget_list_carries_the_basis(isolated_db, monkeypatch):
    _today(monkeypatch, TODAY)
    _spend(range(1, 8))
    enforcer.create_budget("Total", "total", 10_000.0)
    (b,) = enforcer.check_all_budgets()
    assert b["run_rate_basis"] == "days_with_cost_data" and b["days_with_cost_data"] == 7


def test_the_preflight_adds_the_change_to_that_run_rate(isolated_db, monkeypatch):
    from finops import server
    _today(monkeypatch, TODAY)
    _spend(range(1, 8))
    enforcer.create_budget("Total", "total", 10_000.0)
    r = asyncio.run(server.estimate_change_cost(monthly_delta_usd=500.0))
    budget = r["budget"]
    assert budget["current_run_rate_usd"] == 3100.0
    assert budget["projected_run_rate_usd"] == 3600.0
    assert budget["run_rate_basis"] == "days_with_cost_data"
    assert budget["days_with_cost_data"] == 7 and budget["spend_through"] == "2027-01-07"
    assert "7 day(s)" in budget["run_rate_note"] and "2027-01-07" in budget["run_rate_note"]
