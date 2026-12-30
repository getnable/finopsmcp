"""explain_cost_change answers without business metrics.

It is the tool an engineer reaches for when the bill moved, and with no
business metrics recorded its whole answer was

    {"error": "No business metrics on file.", "fix": "Use set_business_metrics() ..."}

The services that moved the bill need no business metrics. Without them the
tool now returns the drivers comparison and says what the metrics would add;
with them the business answer is what it was.
"""
from __future__ import annotations

from datetime import date, timedelta

import pytest

from tests.mcp_support import Reads, connectors_fixture, summary
from tests.mcp_support import call as _call

_BEFORE = {"Amazon Elastic Compute Cloud - Compute": 1000.0, "Amazon Simple Storage Service": 200.0}
_NOW = {"Amazon Elastic Compute Cloud - Compute": 1600.0, "Amazon Simple Storage Service": 150.0}


class Moved(Reads):
    """A provider whose bill is `_NOW` for a window starting in the last
    `days` days and `_BEFORE` for any window starting earlier."""

    def __init__(self, days=7):
        super().__init__("aws", _NOW)
        self._days = days

    async def get_costs(self, start, end, granularity="MONTHLY", **kw):
        self.asked.append((start, end))
        recent = start >= date.today() - timedelta(days=self._days)
        return summary(self.provider, start, end, _NOW if recent else _BEFORE)


@pytest.fixture
def connectors(monkeypatch, tmp_path):
    yield from connectors_fixture(monkeypatch, tmp_path)


def _metrics(monkeypatch, rows):
    from finops.connectors import business_metrics as bm
    monkeypatch.setattr(bm, "get_latest_metrics", lambda n=1: rows[:n])
    monkeypatch.setattr(bm, "get_metrics_history", lambda days=90: list(rows))


def test_without_business_metrics_it_names_what_moved_the_bill(connectors, monkeypatch):
    _metrics(monkeypatch, [])
    connectors(aws=Moved())

    out = _call("explain_cost_change", {"compare_days": 7})

    assert "error" not in out, out
    assert out["total_current_usd"] == pytest.approx(1750.0)
    assert out["total_previous_usd"] == pytest.approx(1200.0)
    assert out["net_change_usd"] == pytest.approx(550.0)
    assert [d["key"] for d in out["top_increases"]] == ["Amazon Elastic Compute Cloud - Compute"]
    assert [d["key"] for d in out["top_decreases"]] == ["Amazon Simple Storage Service"]
    assert "7-day" in out["summary"]
    ctx = out["business_context"]
    assert ctx["available"] is False
    assert "set_business_metrics()" in ctx["to_add"]


def test_the_same_answer_as_the_drivers_tool(connectors, monkeypatch):
    _metrics(monkeypatch, [])
    connectors(aws=Moved())
    ours = _call("explain_cost_change", {"compare_days": 7})
    connectors(aws=Moved())
    theirs = _call("explain_recent_cost_drivers", {"days": 7})
    ours.pop("business_context")
    assert ours == theirs


def test_nothing_connected_is_still_said_plainly(connectors, monkeypatch):
    _metrics(monkeypatch, [])
    connectors()
    out = _call("explain_cost_change", {})
    assert out["error"] == "No providers connected."
    assert out["business_context"]["available"] is False


def test_with_business_metrics_the_business_answer_is_unchanged(connectors, monkeypatch):
    row = {"metric_date": "2026-12-01", "mau": 10_000, "mrr_usd": 200_000.0}
    _metrics(monkeypatch, [row])
    connectors(aws=Moved())

    out = _call("explain_cost_change", {"compare_days": 7})

    assert "business_context" not in out
    assert "verdict" in out and "cost_drivers" in out and "context_blob" in out
