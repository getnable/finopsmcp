"""Shared costs spread over teams, teams rolled up, every dollar once.

Worked example:
  direct     payments $6,000   ledger $3,000   search $1,000
  platform   $2,000, proportional to direct (6:3:1): $1,200 / $600 / $200
  datadog    $1,000, fixed 50/30/20:                 $500 / $300 / $200
  untagged   $500, even over payments and ledger:    $250 / $250
  totals     payments $7,950   ledger $4,150   search $1,400   = $13,500
"""
from __future__ import annotations

from datetime import date

import pytest

from finops.attribution import allocation as al


def _r(team, usd, provider="aws", service="EC2", account="1", env="prod"):
    return {"team": team, "provider": provider, "service": service,
            "account_id": account, "environment": env, "total_usd": usd}


ROWS = [
    _r("payments", 6000.0), _r("ledger", 3000.0, service="RDS"),
    _r("search", 1000.0, account="2"),
    _r("platform", 2000.0, service="VPC", account="9", env="shared"),
    _r("unattributed", 1000.0, provider="datadog", service="APM", account="dd", env=""),
    _r("unattributed", 500.0, service="S3", env=""),
]

CFG = {
    "hierarchy": {
        "levels": ["domain", "zone"],
        "teams": {
            "payments": {"domain": "commerce", "zone": "checkout"},
            "ledger": {"domain": "commerce", "zone": "money-movement"},
            "search": {"domain": "discovery", "zone": "retrieval"},
        },
    },
    "shared_costs": [
        {"name": "platform", "match": {"team": ["platform", "shared"]}, "method": "proportional"},
        {"name": "observability", "match": {"provider": ["datadog"]}, "method": "fixed",
         "weights": {"payments": 50, "ledger": 30, "search": 20}},
        {"name": "untagged", "match": {"team": ["unattributed"]}, "method": "even",
         "targets": ["payments", "ledger"]},
    ],
}


def _teams(out):
    return {t["team"]: t for t in out["by_team"]}


def test_the_worked_example():
    out = al.allocate(ROWS, CFG)
    t = _teams(out)
    assert {k: v["total_usd"] for k, v in t.items()} == {
        "payments": 7950.0, "ledger": 4150.0, "search": 1400.0}
    assert t["payments"]["shared_from"] == {
        "platform": 1200.0, "observability": 500.0, "untagged": 250.0}
    assert t["search"]["shared_from"] == {"platform": 200.0, "observability": 200.0}
    assert out["grand_total_usd"] == 13500.0
    assert out["unallocated_shared_usd"] == 0.0
    assert out["reconciles"] is True
    assert "config_problems" not in out


def test_levels_roll_up_and_a_zone_is_inside_its_domain():
    out = al.allocate(ROWS, CFG)
    domains = {d["domain"]: d for d in out["by_level"]["domain"]}
    assert domains["commerce"]["total_usd"] == 12100.0
    assert domains["commerce"]["direct_usd"] == 9000.0
    assert domains["commerce"]["teams"] == 2
    assert domains["discovery"]["total_usd"] == 1400.0
    zones = {(z["domain"], z["zone"]): z["total_usd"] for z in out["by_level"]["zone"]}
    assert zones == {("commerce", "checkout"): 7950.0,
                     ("commerce", "money-movement"): 4150.0,
                     ("discovery", "retrieval"): 1400.0}
    assert sum(d["total_usd"] for d in out["by_level"]["domain"]) == out["grand_total_usd"]


def test_a_team_missing_from_the_hierarchy_is_named_not_dropped():
    cfg = {"hierarchy": {"levels": ["domain"], "teams": {"payments": {"domain": "commerce"}}}}
    out = al.allocate([_r("payments", 10.0), _r("search", 5.0)], cfg)
    assert out["teams_not_in_hierarchy"] == ["search"]
    assert {d["domain"]: d["total_usd"] for d in out["by_level"]["domain"]} == {
        "commerce": 10.0, "unmapped": 5.0}


def test_a_pool_with_nowhere_to_go_is_reported_with_its_amount():
    cfg = {"shared_costs": [{"name": "platform", "match": {"team": ["platform"]},
                             "targets": ["nobody"]}]}
    out = al.allocate(ROWS, cfg)
    (pool,) = out["shared_pools"]
    assert pool["unallocated_usd"] == 2000.0 and pool["allocated_usd"] == 0.0
    assert "note" in pool
    assert out["unallocated_shared_usd"] == 2000.0
    assert out["reconciles"] is True


def test_the_untagged_remainder_is_not_handed_a_share_by_default():
    cfg = {"shared_costs": [{"name": "platform", "match": {"team": ["platform"]}}]}
    t = _teams(al.allocate(ROWS, cfg))
    assert t["unattributed"]["shared_usd"] == 0.0
    assert t["unattributed"]["direct_usd"] == 1500.0


def test_first_matching_pool_takes_the_row_and_every_key_must_match():
    cfg = {"shared_costs": [
        {"name": "vpc", "match": {"service": ["vpc"], "account_id": ["9"]}, "method": "even"},
        {"name": "platform", "match": {"team": ["platform"]}, "method": "even"},
        {"name": "wrong-account", "match": {"service": ["ec2"], "account_id": ["nope"]}},
    ]}
    pools = {p["name"]: p["pool_usd"] for p in al.allocate(ROWS, cfg)["shared_pools"]}
    assert pools == {"vpc": 2000.0, "platform": 0.0, "wrong-account": 0.0}


@pytest.mark.parametrize("pool, word", [
    ({"name": "x", "match": {"tem": ["a"]}}, "unknown keys"),
    ({"name": "x", "match": {}}, "needs a match"),
    ({"name": "x", "match": {"team": ["a"]}, "method": "magic"}, "method must be"),
    ({"name": "x", "match": {"team": ["a"]}, "method": "fixed"}, "weights above zero"),
    ({"match": {"team": ["a"]}}, "needs a name"),
])
def test_a_pool_that_does_not_validate_is_left_out_and_named(pool, word):
    out = al.allocate(ROWS, {"shared_costs": [pool]})
    assert out["shared_pools"] == []
    assert word in out["config_problems"][0]
    assert out["reconciles"] is True and out["grand_total_usd"] == 13500.0


def test_no_rules_means_not_configured():
    assert al.is_configured({"rules": [], "team_aliases": {}}) is False
    assert al.is_configured(CFG) is True


def test_storage_rows_carry_the_grain_allocation_matches_on(tmp_path, monkeypatch):
    import finops.storage.db as db_mod
    prev_engine, prev_dir = db_mod._ENGINE, db_mod._DATA_DIR
    monkeypatch.setenv("FINOPS_DB_PATH", str(tmp_path / "finops.db"))
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.delenv("FINOPS_PROFILE", raising=False)
    db_mod._ENGINE = None
    db_mod._DATA_DIR = None
    try:
        from finops.storage.snapshots import (
            get_attributed_rows, get_costs_by_team, store_attributed_cost,
        )
        day = date(2026, 9, 1)
        store_attributed_cost("aws", "EC2", "1", "payments", "prod", day, 6000.0)
        store_attributed_cost("aws", "VPC", "9", "platform", "shared", day, 2000.0)
        store_attributed_cost("datadog", "APM", "dd", "unattributed", "", day, 1000.0)
        rows = get_attributed_rows(day, day)
        assert sum(r["total_usd"] for r in rows) == sum(
            r["total_usd"] for r in get_costs_by_team(day, day)) == 9000.0
        out = al.allocate(rows, {"shared_costs": [
            {"name": "platform", "match": {"account_id": ["9"]}},
            {"name": "obs", "match": {"provider": ["datadog"]}}]})
        assert _teams(out)["payments"]["total_usd"] == 9000.0
        assert get_attributed_rows(day, day, provider="datadog")[0]["service"] == "APM"
    finally:
        if db_mod._ENGINE is not None and db_mod._ENGINE is not prev_engine:
            db_mod._ENGINE.dispose()
        db_mod._ENGINE = prev_engine
        db_mod._DATA_DIR = prev_dir
