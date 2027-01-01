"""slice_costs: a field the source does not report is named, and end_date is
exclusive on every path.

Reproduced from dogfooding. slice_costs(dimensions=["RegionId", "ServiceName"])
against the default AWS read answered every row with RegionId "(none)" and no
word that the source has no region: a single "(none)" bucket reads as a
breakdown. And a week asked for as "25th to 31st" covered six days with
period.end echoing the 31st as if it were included.
"""
from __future__ import annotations

from datetime import date, datetime, timedelta, timezone

import pytest

from finops.focus.schema import FocusRecord
from finops.slice import parse_spec
from finops.slice.engine import empty_dimensions
from tests.mcp_support import Reads, connectors_fixture

# A window near today: the tools hold a start date to the lookback limit.
_END = date.today() - timedelta(days=1)
_START = _END - timedelta(days=6)
_LAST = _END - timedelta(days=1)
_PERIOD = {"start": _START.isoformat(), "end": _END.isoformat(),
           "end_exclusive": True, "last_day": _LAST.isoformat()}


@pytest.fixture
def connectors(monkeypatch, tmp_path):
    yield from connectors_fixture(monkeypatch, tmp_path)


def _rec(provider="AWS", service="Amazon EC2", region="", resource="", amount=10.0):
    dt = datetime(2026, 12, 1, tzinfo=timezone.utc)
    return FocusRecord(
        BilledCost=amount, EffectiveCost=amount, ListCost=amount,
        ResourceId=resource, ResourceName=None, ResourceType=None,
        ServiceName=service, ServiceCategory="Compute",
        ProviderName=provider, PublisherName=provider,
        RegionId=region or None, RegionName=region or None,
        BillingPeriodStart=dt, BillingPeriodEnd=dt,
        ChargePeriodStart=dt, ChargePeriodEnd=dt,
        ChargeCategory="Usage", ChargeDescription=None,
        CommitmentDiscountId=None, CommitmentDiscountType=None,
        Tags={}, SubAccountId="1", SubAccountName=None,
    )


# ── the engine names the dimensions the data does not carry ───────────────────

def test_empty_dimensions_names_a_field_no_record_has():
    spec = parse_spec({"dimensions": ["RegionId", "ServiceName"]})
    recs = [_rec(service="Amazon EC2"), _rec(service="Amazon S3")]
    assert empty_dimensions(spec, recs) == {"RegionId": ["AWS"]}


def test_empty_dimensions_is_silent_when_any_record_has_a_value():
    spec = parse_spec({"dimensions": ["RegionId"]})
    recs = [_rec(region="us-east-1"), _rec(region="")]
    assert empty_dimensions(spec, recs) == {}


def test_empty_dimensions_is_per_provider():
    spec = parse_spec({"dimensions": ["RegionId"]})
    recs = [_rec(provider="AWS"), _rec(provider="GCP", region="us-central1")]
    assert empty_dimensions(spec, recs) == {"RegionId": ["AWS"]}


def test_empty_dimensions_covers_filters_and_skips_date_and_tags():
    spec = parse_spec({
        "dimensions": ["date", "Tags[team]"],
        "filters": [{"dimension": "ResourceId", "op": "contains", "values": ["i-"]}],
    })
    assert empty_dimensions(spec, [_rec()]) == {"ResourceId": ["AWS"]}


# ── slice_costs says so ───────────────────────────────────────────────────────

def _run(monkeypatch, records, **kwargs):
    """Through the real MCP dispatch, with only the provider fetch replaced."""
    from finops import server
    from tests.mcp_support import call

    async def _records(sd, ed, provider=None, **kw):
        return records, {}, ["aws"]

    monkeypatch.setattr(server, "_fetch_focus_records", _records)
    return call("slice_costs", {"start_date": _START.isoformat(),
                                "end_date": _END.isoformat(), **kwargs})


def test_slice_costs_names_a_region_the_source_does_not_report(monkeypatch):
    out = _run(monkeypatch, [_rec(), _rec(service="Amazon S3")],
               dimensions=["RegionId", "ServiceName"])

    assert {r["RegionId"] for r in out["result"]["rows"]} == {"(none)"}
    note = out["dimension_notes"]["RegionId"]
    assert "AWS" in note and "does not report it" in note
    assert "not a breakdown" in note
    assert 'via="cur"' in note
    assert "ServiceName" not in out["dimension_notes"]


def test_slice_costs_note_for_a_provider_among_several(monkeypatch):
    out = _run(monkeypatch, [_rec(), _rec(provider="GCP", region="us-central1")],
               dimensions=["RegionId"])

    note = out["dimension_notes"]["RegionId"]
    assert "AWS" in note and "GCP" not in note
    assert "not a breakdown" not in note and 'under "(none)"' in note


def test_slice_costs_note_for_a_filter_on_a_missing_field(monkeypatch):
    out = _run(monkeypatch, [_rec()], dimensions=["ServiceName"],
               exclusions=[{"dimension": "ResourceId", "op": "eq", "values": ["x"]}])

    assert "matches none of their rows" in out["dimension_notes"]["ResourceId"]


def test_slice_costs_has_no_note_when_the_field_is_there(monkeypatch):
    out = _run(monkeypatch, [_rec(region="us-east-1", resource="r1")],
               dimensions=["RegionId", "ResourceId"])

    assert "dimension_notes" not in out


# ── end_date is exclusive, and the answer says which day was last ─────────────

def test_slice_costs_period_names_the_last_day_covered(monkeypatch):
    out = _run(monkeypatch, [_rec(region="us-east-1")], dimensions=["ServiceName"])

    assert out["result"]["period"] == _PERIOD
    assert out["card"]["period"] == _PERIOD
    assert out["card"]["days"] == 6


def test_slice_costs_refuses_a_window_with_no_days(monkeypatch):
    out = _run(monkeypatch, [_rec()], dimensions=["ServiceName"],
               start_date=_END.isoformat(), end_date=_END.isoformat())

    assert "exclusive" in out["error"]
    assert (_END + timedelta(days=1)).isoformat() in out["error"]


def test_get_cost_summary_period_names_the_last_day_covered(connectors):
    from tests.mcp_support import call

    connectors(aws=Reads("aws", {"Amazon EC2": 5.0}))
    out = call("get_cost_summary", {"start_date": _START.isoformat(),
                                    "end_date": _END.isoformat()})

    assert out["period"] == _PERIOD


def test_cur_path_reads_the_same_window_as_the_default_path(monkeypatch):
    from finops.slice import cur_engine

    monkeypatch.setenv("CUR_ATHENA_DATABASE", "curdb")
    monkeypatch.setenv("CUR_ATHENA_TABLE", "curtbl")
    spec = parse_spec({"dimensions": ["usage_type"]})
    sql, _ = cur_engine.build_cur_sql(spec, date(2026, 12, 25), date(2027, 1, 1))

    assert ">= DATE '2026-12-25'" in sql and "< DATE '2027-01-01'" in sql
    # The last day read is Dec 31, so January's partition is not scanned.
    assert "month='12'" in sql and "month='01'" not in sql
