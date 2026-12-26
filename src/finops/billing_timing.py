# SPDX-License-Identifier: Apache-2.0
"""
Billing timing: tell a charge that posts on a schedule from a change in run rate.

A support plan, a marketplace subscription, a commitment's recurring fee or a
monthly SaaS invoice posts its whole period on one day. Two windows of equal
length do not always hold the same number of those days: a rolling 30-day
window ending on the 1st holds two month-start postings, the 30 days before it
hold one. The bill did not change and the comparison says it rose by a full
monthly fee. explain_cost_change read that as "pure cost inflation".

This module finds charges that post on a schedule in a daily series and
restates each window on an accrual basis, so a window bears the share of the
charge that its days cover, however many postings happen to land inside it.

Only a charge proven to repeat is restated. A single large day stays in the
comparison untouched and is listed as an isolated charge: it may be an annual
fee, an upfront purchase or a runaway job, and one posting cannot say which.

Pure functions, no I/O. The caller brings the daily series.
"""
from __future__ import annotations

import statistics
from dataclasses import dataclass
from datetime import date, timedelta
from typing import Any

# A day is a posting when it stands this far above the series' usual day.
_MAD_MULTIPLIER = 3.0
_BASELINE_FRACTION = 0.5
_MIN_POSTING_USD = 1.0

# Canonical billing periods, as (name, shortest gap, longest gap, accrual days).
# Monthly gaps run 28 to 31 days; one day of slack either side covers a posting
# that slips over a weekend.
_PERIODS = (
    ("weekly", 6, 8, 7.0),
    ("biweekly", 13, 15, 14.0),
    ("monthly", 27, 32, 30.44),
)

# Postings of one charge should be about the same size. A charge may be
# repriced, so this is loose; it only rejects two unrelated spikes that happen
# to sit a month apart.
_MAX_AMOUNT_RATIO = 2.0

# Extra history read before the earlier window so a monthly charge shows at
# least two postings. 61 days can hold a single month-start.
LOOKBACK_PAD_DAYS = 35

# More loose postings than this in one series is its normal shape.
_MAX_ISOLATED_PER_SERIES = 3

# A daily series this sparse cannot support a timing read.
_MIN_COVERAGE = 0.8


@dataclass(frozen=True)
class Posting:
    day: date
    amount_usd: float      # the day's cost above the series' usual day


@dataclass(frozen=True)
class PeriodicCharge:
    key: str               # the series it was found in, e.g. "aws: AWS Support"
    period: str            # weekly | biweekly | monthly
    period_days: float
    postings: tuple[Posting, ...]


def _as_date(d: Any) -> date:
    return d if isinstance(d, date) else date.fromisoformat(str(d)[:10])


def find_postings(series: dict[Any, float]) -> list[Posting]:
    """Days that stand well above the series' usual day, oldest first."""
    days = sorted((_as_date(d), float(v or 0.0)) for d, v in series.items())
    if len(days) < 3:
        return []
    values = [v for _, v in days]
    baseline = statistics.median(values)
    mad = statistics.median(abs(v - baseline) for v in values) * 1.4826
    threshold = max(_MAD_MULTIPLIER * mad, _BASELINE_FRACTION * baseline, _MIN_POSTING_USD)
    return [Posting(d, round(v - baseline, 2)) for d, v in days if v - baseline > threshold]


def _period_for(gaps: list[int]) -> tuple[str, float] | None:
    for name, lo, hi, accrual in _PERIODS:
        if all(lo <= g <= hi for g in gaps):
            return name, accrual
    return None


def classify(key: str, series: dict[Any, float]) -> tuple[PeriodicCharge | None, list[Posting]]:
    """(the periodic charge in this series, or None; its isolated postings).

    Periodic needs two or more postings, every gap inside one canonical period
    and amounts within a factor of two. Anything else is isolated.
    """
    postings = find_postings(series)
    if len(postings) < 2:
        return None, postings
    gaps = [(b.day - a.day).days for a, b in zip(postings, postings[1:])]
    period = _period_for(gaps)
    amounts = [p.amount_usd for p in postings]
    if period is None or max(amounts) > _MAX_AMOUNT_RATIO * min(amounts):
        return None, postings
    return PeriodicCharge(key, period[0], period[1], tuple(postings)), []


def _coverage(series: dict[Any, float], start: date, end: date) -> float:
    span = max(1, (end - start).days)
    have = sum(1 for d in series if start <= _as_date(d) < end)
    return have / span


def _window_artifact(charge: PeriodicCharge, start: date, end: date) -> tuple[float, float, int]:
    """(posted, accrued, postings) for one charge in [start, end).

    posted is what landed in the window. accrued is what the window's days
    cover, priced at the latest posting on or before the window's last day, or
    the first one after it when the charge had not posted yet.
    """
    inside = [p for p in charge.postings if start <= p.day < end]
    posted = sum(p.amount_usd for p in inside)
    earlier = [p for p in charge.postings if p.day < end]
    ref = earlier[-1] if earlier else charge.postings[0]
    accrued = ref.amount_usd * (end - start).days / charge.period_days
    return posted, accrued, len(inside)


def analyze(
    daily_by_key: dict[str, dict[Any, float]],
    now_start: date,
    now_end: date,
    before_start: date,
    before_end: date,
    unchecked: list[str] | None = None,
) -> dict[str, Any]:
    """Restate a two-window comparison on an accrual basis.

    daily_by_key maps a series label to {day: usd}. Windows are [start, end).
    The series should reach LOOKBACK_PAD_DAYS before before_start.

    Returns:
      checked               False when no series had enough days to read
      timing_delta_usd      part of (now - before) that is posting count, not
                            run rate. Subtract it from the raw change.
      now_adjustment_usd    subtract from the current window's cost
      before_adjustment_usd subtract from the earlier window's cost
      periodic_charges      what was restated, largest effect first
      isolated_charges      single large days inside either window, untouched
      unchecked             providers or series with no usable daily data
    """
    unchecked = list(unchecked or [])
    span_start = before_start - timedelta(days=LOOKBACK_PAD_DAYS)
    periodic: list[dict[str, Any]] = []
    isolated: list[dict[str, Any]] = []
    now_adj = before_adj = 0.0
    read = 0

    for key, series in daily_by_key.items():
        if not series or _coverage(series, before_start, now_end) < _MIN_COVERAGE:
            unchecked.append(key)
            continue
        read += 1
        in_span = {d: v for d, v in series.items() if span_start <= _as_date(d) < now_end}
        charge, loose = classify(key, in_span)
        if charge is not None:
            n_posted, n_accrued, n_count = _window_artifact(charge, now_start, now_end)
            b_posted, b_accrued, b_count = _window_artifact(charge, before_start, before_end)
            n_art, b_art = n_posted - n_accrued, b_posted - b_accrued
            now_adj += n_art
            before_adj += b_art
            periodic.append({
                "series": key,
                "period": charge.period,
                "typical_posting_usd": round(statistics.median(p.amount_usd for p in charge.postings), 2),
                "posting_days": [p.day.isoformat() for p in charge.postings],
                "postings_now": n_count,
                "postings_before": b_count,
                "timing_delta_usd": round(n_art - b_art, 2),
            })
        # A series with many loose postings has a spiky shape (weekend peaks,
        # batch days), not a charge worth naming.
        for p in loose if len(loose) <= _MAX_ISOLATED_PER_SERIES else []:
            if now_start <= p.day < now_end or before_start <= p.day < before_end:
                isolated.append({
                    "series": key,
                    "day": p.day.isoformat(),
                    "amount_usd": p.amount_usd,
                    "window": "now" if p.day >= now_start else "before",
                })

    periodic.sort(key=lambda c: -abs(c["timing_delta_usd"]))
    isolated.sort(key=lambda c: -c["amount_usd"])
    out: dict[str, Any] = {
        "checked": read > 0,
        "timing_delta_usd": round(now_adj - before_adj, 2),
        "now_adjustment_usd": round(now_adj, 2),
        "before_adjustment_usd": round(before_adj, 2),
        "periodic_charges": periodic,
        "isolated_charges": isolated[:5],
    }
    if unchecked:
        out["unchecked"] = sorted(set(unchecked))
    return out
