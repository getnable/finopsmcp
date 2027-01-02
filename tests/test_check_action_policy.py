"""The check_action_policy MCP tool: composes the cost preflight with the policy gate.

Gate logic is covered in test_policy.py; here we exercise the tool's wiring.
"""
from __future__ import annotations

import asyncio

import pytest

from finops import server


@pytest.fixture(autouse=True)
def _pro(monkeypatch):
    """These tests exercise the gate logic itself; run them as Pro. The free-tier
    gating behavior has dedicated tests in test_agent_gating.py."""
    monkeypatch.setattr("finops.server.require_pro", lambda f: None)


def test_one_way_door_escalates_and_carries_cost(monkeypatch):
    monkeypatch.setattr("finops.budget.enforcer.list_budgets", lambda **k: [])
    r = asyncio.run(server.check_action_policy(action_type="idle_cleanup", monthly_delta_usd=-300.0))
    assert r["gate"] == "escalate"
    assert r["door"] == "one_way"
    assert "cost" in r and r["cost"]["monthly_delta_usd"] == -300.0
    assert "never executes" in r["policy_note"]


def test_reversible_saving_is_allowed(monkeypatch):
    monkeypatch.setattr("finops.budget.enforcer.list_budgets", lambda **k: [])
    r = asyncio.run(server.check_action_policy(action_type="rightsizing", monthly_delta_usd=-120.0))
    assert r["gate"] == "allow"
    assert r["cost"]["monthly_delta_usd"] == -120.0


def test_works_without_a_cost_input():
    # No change described -> pure policy gate, no cost preflight, no DB.
    r = asyncio.run(server.check_action_policy(action_type="rightsizing"))
    assert r["gate"] == "allow"
    assert "cost" not in r


def test_unknown_action_is_blocked():
    r = asyncio.run(server.check_action_policy(action_type="nuke_everything"))
    assert r["gate"] == "block"


def test_over_budget_change_escalates_even_for_a_reversible_action(monkeypatch):
    monkeypatch.setattr(
        "finops.budget.enforcer.list_budgets",
        lambda **k: [{"name": "prod", "limit_usd": 1000, "alert_at_pct": 80}])
    monkeypatch.setattr(
        "finops.budget.enforcer.check_budget",
        lambda b, conn=None: {"name": "prod", "limit": 1000.0, "run_rate_monthly": 950.0})
    # rightsizing that ADDS $200/mo: 950 + 200 = 1150 over the 1000 limit -> escalate
    r = asyncio.run(server.check_action_policy(action_type="rightsizing", monthly_delta_usd=200.0))
    assert r["gate"] == "escalate"
    assert r["cost"]["verdict"] == "over_budget"


def test_a_blocked_launch_is_told_which_type_to_ask_with():
    r = asyncio.run(server.check_action_policy(action_type="scale_up"))
    assert r["gate"] == "block"
    assert "infra_apply" in r["allowed_action_types"]
    assert "'infra_apply'" in r["hint"]
    again = asyncio.run(server.check_action_policy(action_type="infra_apply"))
    assert again["gate"] == "allow"


def test_the_answer_shows_the_policy_in_force(monkeypatch):
    monkeypatch.setenv("FINOPS_POLICY_ALLOWED_ACTIONS", "rightsizing,ticket")
    monkeypatch.setenv("FINOPS_POLICY_MAX_AUTO_USD", "250")
    r = asyncio.run(server.check_action_policy(action_type="rightsizing"))
    pol = r["policy_in_force"]
    assert pol["allowed_action_types"] == ["rightsizing", "ticket"]
    assert pol["max_auto_monthly_usd"] == 250.0
    assert pol["escalate_one_way_doors"] is True
    assert pol["on_budget_breach"] in ("ask", "deny")


def test_a_block_beside_an_ok_budget_says_which_to_report(monkeypatch):
    monkeypatch.setattr("finops.budget.enforcer.list_budgets", lambda **k: [])
    r = asyncio.run(server.check_action_policy(action_type="scale_up", monthly_delta_usd=50.0))
    assert r["gate"] == "block" and r["cost"]["verdict"] == "no_budget"
    assert "`gate` is the policy answer to report" in r["cost_note"]
    plain = asyncio.run(server.check_action_policy(action_type="rightsizing"))
    assert "cost_note" not in plain
