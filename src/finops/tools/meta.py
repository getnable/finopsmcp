# SPDX-License-Identifier: Apache-2.0
"""meta MCP tools (extracted from server.py; see finops/tools/__init__.py).

Server-local helpers, globals, and the mcp instance are reached through the live
server module (_srv.NAME) so monkeypatching finops.server.* still works and no
import-order coupling exists."""
from __future__ import annotations

from .. import server as _srv
from ..license import checkout_url, plan_label, plan_name, pro_pitch, trial_line


def _month_pair(today):
    """The two month windows a month-over-month view should compare.

    Returns (cur_start, cur_end, prev_start, prev_end, on_the_first).

    On the 1st, month-to-date is an empty range. Cost providers reject it, the
    fetch errors, and the caller's `.get("total_usd", 0.0)` turns that into a
    clean-looking $0.00 with a -100% change against last month. So one day in
    thirty, the mom and by_service views reported that every provider's spend
    had collapsed to nothing. On that day there is no month-to-date to compare,
    so compare the two months that have actually closed instead, and let the
    caller say so.
    """
    first_this = today.replace(day=1)
    last_prev = first_this - _srv.timedelta(days=1)
    first_prev = last_prev.replace(day=1)
    if today == first_this:
        last_prev2 = first_prev - _srv.timedelta(days=1)
        return first_prev, last_prev, last_prev2.replace(day=1), last_prev2, True
    return first_this, today, first_prev, last_prev, False


def _month_windows(today):
    """The windows the month views ask a provider for, and the days they name.

    Returns (cur_start, cur_end, prev_start, prev_end, on_the_first) with each
    end EXCLUSIVE, which is how Cost Explorer (and the GCP connector) read a
    window. A closed month is asked for up to the 1st of the next month: asked
    up to its last day, it was read without that day, and a flat bill showed a
    pace change. Month to date ends today, which is not read.
    """
    one = _srv.timedelta(days=1)
    cur_start, cur_end, prev_start, prev_end, on_the_first = _month_pair(today)
    return (cur_start, cur_end + one if on_the_first else cur_end,
            prev_start, prev_end + one, on_the_first)


def _days(start, end_exclusive) -> str:
    """The days [start, end_exclusive) covers, as a reader counts them."""
    return f"{start} to {end_exclusive - _srv.timedelta(days=1)}"


# Cloud providers federate in-chat through their own connect_* MCP tool: no
# terminal, no secret ever typed into the conversation.
_CLOUD_CONNECT_TOOL = {"aws": "connect_aws", "azure": "connect_azure", "gcp": "connect_gcp"}

# Every other provider needs a real credential, which the chat must never
# collect (see nable_setup_status's hard rule against pasting a key into this
# conversation), so the fix is the local `finops setup <slug>` command that
# deep-links the key page and stores it in the vault. A registry key and its
# CLI slug usually match; this maps the few that do not, and the one provider
# (vertex) with no dedicated setup command of its own.
_SAAS_CLI_SLUG = {
    "new_relic": "newrelic",
    "mongodb_atlas": "mongodb",
    # Vertex billing rides on the same GCP credentials as connect_gcp / finops
    # setup gcp; there is no separate `finops setup vertex`.
    "vertex": "gcp",
}


def _remediation(name: str) -> str:
    """The correct "go do this" string for a not-connected provider.

    Every provider used to point here at "call connect_aws", whatever it
    actually was: Azure, GCP, and all sixteen SaaS/AI providers told the user
    to run the AWS connector. This is the one place that decides the real
    remediation, so list_connected_providers cannot drift back to a single
    hardcoded answer.
    """
    tool = _CLOUD_CONNECT_TOOL.get(name)
    if tool:
        return f"not connected: call {tool}, or run 'uvx nable'"
    slug = _SAAS_CLI_SLUG.get(name, name)
    return f"not connected: run 'finops setup {slug}' to add your key, or run 'uvx nable'"


@_srv.mcp.tool()
async def list_connected_providers() -> dict:
    """
    List every cloud, SaaS, and LLM provider nable knows, each marked connected or
    not-configured, plus the active plan. The starting point for "what am I
    connected to" and for spotting which connector still needs credentials
    (each not-configured entry names the setup command to run).

    Examples:
        - "Which providers are connected?"
        - "Is GCP set up yet?"
        - "What plan am I on?"
    """
    from ..demo_data import (
        SAMPLE_PROVIDERS_NOTE, is_demo, connected_providers as _demo_connected,
    )

    result: dict[str, dict] = {}

    # Demo mode: list the sample provider set, as sample data. The live probes
    # below read real credentials, which a demo instance does not have. These
    # were reported "connected" with no demo flag, while what_can_nable_do said
    # nothing was connected; both now say the same thing: sample providers,
    # none of the user's own accounts.
    if is_demo():
        for entry in _demo_connected():
            result[entry["name"]] = {
                "category": entry["category"],
                "configured": False,
                "sample_data": True,
                "status": "sample data (demo mode), not a connected account",
            }
        result["_demo_mode"] = True  # type: ignore[assignment]
        result["_demo_note"] = SAMPLE_PROVIDERS_NOTE  # type: ignore[assignment]
        status = _srv.get_status()
        if status.mode == "trial":
            result["_plan"] = {"plan": "trial", "days_remaining": status.days_remaining}
        elif status.mode == "pro":
            result["_plan"] = {"plan": "pro", "email": status.email}
        else:
            result["_plan"] = {"plan": status.mode}
        return result

    # is_configured() checks that credentials are present, not that they work.
    # Calling that "connected" told users a typo'd key was live.
    _configured = "configured (not yet verified)"
    for category, pool in [("cloud", _srv.CLOUD_CONNECTORS), ("saas", _srv.SAAS_CONNECTORS)]:
        for name, connector in pool.items():
            configured = await connector.is_configured()
            result[name] = {
                "category": category,
                "configured": configured,
                "status": _configured if configured else _remediation(name),
            }

    # LLM / AI providers are module-level (not in the class registry above), so
    # surface them explicitly. This is where AI-native accounts actually spend:
    # direct model APIs, gateways (OpenRouter/LiteLLM), and GPU/inference infra.
    from ..connectors.saas import (
        openai_usage, anthropic_usage, vertex_costs, openrouter, litellm, gpu_infra,
    )
    _llm_async = {
        "openai": openai_usage.is_configured,
        "anthropic": anthropic_usage.is_configured,
        "vertex": vertex_costs.is_configured,
        "openrouter": openrouter.is_configured,
        "litellm": litellm.is_configured,
    }
    for name, check in _llm_async.items():
        try:
            configured = await check()
        except Exception:
            configured = False
        result[name] = {
            "category": "llm",
            "configured": configured,
            "status": _configured if configured else _remediation(name),
        }
    _llm_sync = {
        "modal": gpu_infra.modal_configured,
        "together": gpu_infra.together_configured,
        "replicate": gpu_infra.replicate_configured,
    }
    for name, check in _llm_sync.items():
        configured = bool(check())
        result[name] = {
            "category": "llm",
            "configured": configured,
            "status": "configured (cost via invoice import)" if configured
                      else _remediation(name),
        }
    result["_note"] = (
        "configured means the credentials are present, not that they work. "
        "Run check_connector_health to verify each one."
    )

    # Surface plan status so Claude can proactively mention upgrade when relevant
    status = _srv.get_status()
    if status.mode == "trial":
        result["_plan"] = {
            "plan": "trial",
            "days_remaining": status.days_remaining,
            "note": (
                f"{trial_line(status)} Keep Pro after the trial: {plan_label('pro')}, "
                f"{checkout_url('pro')}"
            ),
        }
    elif status.mode == "free":
        result["_plan"] = {
            "plan": "free",
            "note": (
                f"Free tier: cost queries, anomaly detection, rightsizing, Slack/Teams alerts "
                f"on request, PR comments, budgets, K8s analysis, Helm visibility, and all "
                f"connectors included. {pro_pitch()} Upgrade at {checkout_url('pro')}."
            ),
        }
    elif status.mode in ("pro", "team", "enterprise"):
        result["_plan"] = {"plan": status.mode, "name": plan_name(status.mode),
                           "email": status.email, "expires": status.expires}

    return result


@_srv.mcp.tool()
async def check_connector_health() -> dict:
    """
    Actively test every configured connector with a real API call. Reports
    health status, last successful data time, and fix instructions for failures.

    Examples:
        - "Are all my connectors healthy?"
        - "Which connectors are broken or stale?"
        - "Why am I not getting data from Datadog?"
    """
    from ..demo_data import (
        SAMPLE_PROVIDERS_NOTE, is_demo, connected_providers as _demo_connected,
    )
    if is_demo():
        # Nothing real to probe in demo. Say so rather than report nine
        # "healthy" connectors the user never connected.
        probes = [{
            "name": e["name"], "configured": False, "sample_data": True,
            "healthy": None, "last_data": None, "response_ms": None,
            "error": None, "fix": None,
        } for e in _demo_connected()]
        return {
            "summary": (f"Demo mode: {len(probes)} sample-data providers, no real "
                        "connectors to test"),
            "healthy_count": 0,
            "broken_count": 0,
            "unconfigured_count": 0,
            "sample_count": len(probes),
            "connectors": probes,
            "broken": [],
            "tip": ("Connect a real account with connect_aws, connect_gcp or "
                    "connect_azure, then check health again."),
            "_demo_mode": True,
            "_demo_note": SAMPLE_PROVIDERS_NOTE,
        }

    import asyncio
    import time
    from datetime import datetime, timedelta, timezone
    from sqlalchemy import select, func, text as sql_text
    from ..storage.db import get_engine, cost_snapshots

    # Get last-seen data per provider from DB
    last_seen: dict[str, str] = {}
    try:
        engine = get_engine()
        with engine.connect() as conn:
            rows = conn.execute(
                select(
                    cost_snapshots.c.provider,
                    func.max(cost_snapshots.c.captured_at).label("last_at"),
                ).group_by(cost_snapshots.c.provider)
            ).fetchall()
            for r in rows:
                last_seen[r.provider] = r.last_at.isoformat() if r.last_at else None
    except Exception:
        pass

    def _age_label(ts: str | None) -> str:
        if not ts:
            return "never"
        try:
            dt = datetime.fromisoformat(ts)
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=timezone.utc)
            delta = datetime.now(timezone.utc) - dt
            h = delta.total_seconds() / 3600
            if h < 2:
                return f"{int(delta.total_seconds() / 60)}m ago"
            if h < 48:
                return f"{int(h)}h ago"
            return f"{int(h / 24)}d ago"
        except Exception:
            return "unknown"

    async def _probe(name: str, connector) -> dict:
        t0 = time.monotonic()
        result: dict = {"name": name, "configured": False, "healthy": False,
                        "last_data": _age_label(last_seen.get(name)),
                        "response_ms": None, "error": None, "fix": None}
        try:
            result["configured"] = await connector.is_configured()
            if not result["configured"]:
                result["fix"] = f"Run: finops setup {name}"
                return result

            # Minimal live probe, list_accounts is the lightest call on every connector
            await asyncio.wait_for(connector.list_accounts(), timeout=10.0)
            result["healthy"] = True
            result["response_ms"] = int((time.monotonic() - t0) * 1000)
        except asyncio.TimeoutError:
            result["error"] = "Timeout (>10s), credentials may be valid but API is slow"
            result["fix"] = "Check network connectivity or API endpoint status"
        except Exception as e:
            msg = str(e)
            result["error"] = msg[:200]
            # Map common errors to actionable fixes
            if any(k in msg.lower() for k in ("expired", "token", "refresh")):
                result["fix"] = f"Credentials expired. Run: finops setup {name}"
            elif any(k in msg.lower() for k in ("access denied", "unauthorized", "403", "401")):
                result["fix"] = f"Permission denied. Re-authorize: finops setup {name}"
            elif any(k in msg.lower() for k in ("not found", "404")):
                result["fix"] = f"Resource not found. Re-configure: finops setup {name}"
            elif any(k in msg.lower() for k in ("rate limit", "throttl", "429")):
                result["fix"] = "Rate limited, nable will auto-retry. No action needed."
            else:
                result["fix"] = f"Re-run setup: finops setup {name}"
        return result

    # LLM providers are module-level readers, not registry connectors, so the
    # loop above never saw them and an AI-spend user's health check listed
    # every cloud and none of the keys they had set. Probe each with a one-day
    # cost read: that is the call the cost tools make, so it fails the same way.
    from ..connectors.llm_costs import _unread_reason
    from ..connectors.saas import anthropic_usage, litellm, openai_usage, openrouter
    _llm_readers = {
        "openai": openai_usage, "anthropic": anthropic_usage,
        "openrouter": openrouter, "litellm": litellm,
    }

    async def _probe_llm(name: str, mod) -> dict:
        t0 = time.monotonic()
        result: dict = {"name": name, "configured": False, "healthy": False,
                        "last_data": "n/a", "response_ms": None, "error": None, "fix": None}
        try:
            result["configured"] = bool(await mod.is_configured())
            if not result["configured"]:
                result["fix"] = f"Run: finops setup {name}"
                return result
            today = datetime.now(timezone.utc).date()
            data = await asyncio.wait_for(
                asyncio.to_thread(mod.get_costs, today - timedelta(days=1), today),
                timeout=10.0)
            reason = _unread_reason(data or {})
            if reason is None:
                result["healthy"] = True
                result["response_ms"] = int((time.monotonic() - t0) * 1000)
            else:
                result["error"] = reason[:200]
                result["fix"] = (
                    f"Re-run: finops setup {name}. Cost data needs an admin key "
                    "(OpenAI sk-admin-..., Anthropic sk-ant-admin-...), not a regular API key."
                    if name in ("openai", "anthropic") else f"Re-run: finops setup {name}")
        except asyncio.TimeoutError:
            result["error"] = "Timeout (>10s), credentials may be valid but API is slow"
            result["fix"] = "Check network connectivity or API endpoint status"
        except Exception as e:
            result["error"] = str(e)[:200]
            result["fix"] = f"Re-run setup: finops setup {name}"
        return result

    # Run all probes in parallel (don't await serially, would take minutes)
    tasks = [_probe(name, conn) for name, conn in _srv._ALL_CONNECTORS.items()]
    tasks += [_probe_llm(name, mod) for name, mod in _llm_readers.items()]
    probes = await asyncio.gather(*tasks, return_exceptions=False)

    healthy = [p for p in probes if p["healthy"]]
    broken = [p for p in probes if p["configured"] and not p["healthy"]]
    unconfigured = [p for p in probes if not p["configured"]]
    stale = [p for p in probes if p["healthy"] and p["last_data"] not in ("never",) and
             any(x in p["last_data"] for x in ("d ago",)) and
             int(p["last_data"].split("d")[0]) > 2]

    summary_parts = []
    if healthy:
        summary_parts.append(f"{len(healthy)} healthy")
    if broken:
        summary_parts.append(f"{len(broken)} broken")
    if unconfigured:
        summary_parts.append(f"{len(unconfigured)} not configured")
    if stale:
        summary_parts.append(f"{len(stale)} stale (>2 days since last data)")

    return {
        "summary": ", ".join(summary_parts) or "No connectors found",
        "healthy_count": len(healthy),
        "broken_count": len(broken),
        "unconfigured_count": len(unconfigured),
        "connectors": sorted(probes, key=lambda p: (p["healthy"], not p["configured"])),
        "broken": [{"name": p["name"], "error": p["error"], "fix": p["fix"]} for p in broken],
        "tip": "Run 'finops-doctor' for a full credential and permission audit." if broken else None,
    }


@_srv.mcp.tool()
async def compare_providers(
    category: str | None = None,
    start_date: str | None = None,
    end_date: str | None = None,
) -> dict:
    """
    Side-by-side cost comparison across all configured providers.

    Args:
        category: "cloud" or "saas". None = all.
        start_date: ISO date. Defaults to 30 days ago.
        end_date: ISO date. Defaults to today.

    Examples:
        - "Which cloud are we spending the most on?"
        - "Compare our SaaS tool spending"
        - "How does AWS compare to Azure and GCP?"
    """
    from ..demo_data import compare_providers as _demo_compare, is_demo
    if is_demo():
        return _demo_compare({"category": category, "start_date": start_date,
                              "end_date": end_date})

    from .cost_queries import (
        _NOTHING_CONNECTED,
        _bad_category,
        _cost_window,
        _no_rows_flags,
        _partial,
        _read_status,
        _unread_costs,
    )

    sd, ed, bad, window_notes = _cost_window(start_date, end_date)
    if bad is None:
        bad = _bad_category(category)
    if bad is not None:
        return bad

    pool = _srv.CLOUD_CONNECTORS if category == "cloud" else _srv.SAAS_CONNECTORS if category == "saas" else _srv._ALL_CONNECTORS
    targets = await _srv._active(pool)
    if not targets:
        return {"error": _NOTHING_CONNECTED}

    provider_totals: list[dict] = []
    grand_total = 0.0
    read_status: dict[str, dict] = {}

    async def _one_total(name: str, connector: _srv.Any):
        try:
            return name, await _srv._fetch_costs_cached(name, connector, sd, ed), None
        except Exception as exc:
            return name, None, str(exc)

    for name, summary, err in await _srv.asyncio.gather(*[_one_total(n, c) for n, c in targets.items()]):
        read_status[name] = _read_status(summary, err)
        if err is not None:
            provider_totals.append({"provider": name, "error": err})
            continue
        provider_totals.append({
            "provider": name,
            "category": "cloud" if name in _srv.CLOUD_CONNECTORS else "saas",
            "total_usd": round(summary.total_usd, 4),
            "total_formatted": _srv._fmt_usd(summary.total_usd),
            "top_services": [
                {"service": k, "amount_usd": round(v, 4)}
                for k, v in sorted(summary.by_service.items(), key=lambda x: -x[1])[:5]
            ],
        })
        grand_total += summary.total_usd

    for p in provider_totals:
        if "total_usd" in p:
            p["pct_of_total"] = round(p["total_usd"] / grand_total * 100, 1) if grand_total else 0

    provider_totals.sort(key=lambda x: -x.get("total_usd", 0))

    # The comparison is only as good as what was read: no total when nothing
    # was, a partial label when some provider failed. Same rule and wording as
    # get_cost_summary.
    refusal = _unread_costs(targets, read_status)
    if refusal is not None:
        return refusal
    result = {
        "period": {"start": sd.isoformat(), "end": ed.isoformat()},
        "grand_total_usd": round(grand_total, 4),
        "grand_total_formatted": _srv._fmt_usd(grand_total),
        "providers": provider_totals,
        **window_notes,
    }
    result.update(_no_rows_flags(read_status))
    failed = {n: s["error"] for n, s in read_status.items() if s.get("error")}
    if failed:
        result.update(_partial([n for n in read_status if n not in failed], failed))
    return result


@_srv.mcp.tool()
async def list_accounts(provider: str | None = None) -> dict:
    """
    List all cloud accounts, subscriptions, and SaaS org IDs that nable can see,
    grouped by provider: AWS account ids, Azure subscriptions, GCP billing
    accounts, and each SaaS provider's org. Use it to find the account id or
    name other tools accept as their account argument.

    Args:
        provider: Limit to one provider (e.g. "aws"). None = all providers.

    Examples:
        - "What accounts is nable connected to?"
        - "List my Azure subscriptions"
    """
    from ..demo_data import is_demo, demo_accounts as _demo_accounts
    if is_demo():
        accts = _demo_accounts()
        return {provider: accts[provider]} if provider and provider in accts else accts

    pool = {provider: _srv._ALL_CONNECTORS[provider]} if provider and provider in _srv._ALL_CONNECTORS else _srv._ALL_CONNECTORS
    targets = await _srv._active(pool)
    async def _one_accts(name: str, connector: _srv.Any):
        try:
            return name, await connector.list_accounts()
        except Exception as exc:
            return name, [{"error": str(exc)}]

    pairs = await _srv.asyncio.gather(*[_one_accts(n, c) for n, c in targets.items()])
    return dict(pairs)


@_srv.mcp.tool()
def set_alert_policy(
    provider: str = "*",
    service_pattern: str = "*",
    muted: bool = False,
    min_pct_change: float | None = None,
    min_usd_change: float | None = None,
    note: str = "",
) -> dict:
    """
    Set a custom alert policy for anomaly detection on a specific provider or service.

    Use this to:
    - Mute noisy services you don't care about (e.g. DataTransfer, Tax)
    - Raise the threshold for services that are naturally volatile
    - Set a minimum $ delta to ignore tiny fluctuations

    Supports glob patterns: "DataTransfer*", "*Transfer*", "EC2*"

    Args:
        provider: "aws", "azure", "gcp", or "*" for all providers
        service_pattern: Exact service name or glob pattern (e.g. "DataTransfer*", "*")
        muted: If True, all anomalies matching this rule are silenced
        min_pct_change: Only alert if change exceeds this % (overrides default 20%)
        min_usd_change: Only alert if absolute change exceeds this $ amount
        note: Why this policy exists (shown in list_alert_policies)

    Examples:
        - "Mute DataTransfer anomalies, they're always noisy"
        - "Only alert on EC2 if it changes by more than 40%"
        - "Ignore AWS Tax service anomalies"
        - "Only alert on changes over $500, ignore tiny fluctuations"
        - "Set a 50% threshold for Support charges"
    """
    if (err := _srv.require_pro("alerts")):
        return err
    if err := _srv.require_role("analyst"):
        return err
    try:
        from ..storage.db import get_engine, alert_policies as _ap_table
        from sqlalchemy import select, delete
        from datetime import datetime
        engine = get_engine()
        with engine.begin() as conn:
            # Delete existing policy for same provider+service
            conn.execute(
                _ap_table.delete().where(
                    _ap_table.c.provider == provider,
                    _ap_table.c.service_pattern == service_pattern,
                )
            )
            conn.execute(
                _ap_table.insert().values(
                    provider=provider,
                    service_pattern=service_pattern,
                    muted=muted,
                    min_pct_change=min_pct_change,
                    min_usd_change=min_usd_change,
                    note=note or None,
                    created_at=datetime.utcnow(),
                )
            )
        action = "muted" if muted else f"threshold set to {min_pct_change or 20}%"
        return {
            "created": True,
            "provider": provider,
            "service_pattern": service_pattern,
            "action": action,
            "message": f"Alert policy saved: {provider}/{service_pattern} → {action}",
        }
    except Exception as e:
        return {"error": str(e)}


@_srv.mcp.tool()
def list_alert_policies() -> dict:
    """
    List all custom alert policies for anomaly detection.

    Shows which services are muted, which have custom thresholds, and why.

    Examples:
        - "What alert policies do I have?"
        - "Which services are muted from anomaly detection?"
        - "Show my alert thresholds"
    """
    policies = _srv._load_alert_policies()
    if not policies:
        return {
            "policies": [],
            "message": "No custom alert policies set. All services use the default 20% / z=2.0 threshold.",
        }
    formatted = []
    for p in policies:
        desc_parts = []
        if p["muted"]:
            desc_parts.append("MUTED")
        if p.get("min_pct_change"):
            desc_parts.append(f"min {p['min_pct_change']:.0f}% change to alert")
        if p.get("min_usd_change"):
            desc_parts.append(f"min ${p['min_usd_change']:,.0f} delta to alert")
        formatted.append({
            "id": p["id"],
            "provider": p["provider"],
            "service_pattern": p["service_pattern"],
            "description": " · ".join(desc_parts) or "no filter",
            "note": p.get("note"),
            "created_at": p["created_at"].isoformat() if p.get("created_at") else None,
        })
    return {
        "count": len(formatted),
        "policies": formatted,
        "tip": "Use set_alert_policy() to add or update a policy. Use delete_alert_policy(id) to remove one.",
    }


@_srv.mcp.tool()
def delete_alert_policy(policy_id: int) -> dict:
    """
    Remove a custom alert policy. The service will revert to the default threshold.

    Args:
        policy_id: The ID from list_alert_policies()

    Examples:
        - "Delete alert policy 3"
        - "Remove the mute on DataTransfer"
    """
    if err := _srv.require_role("analyst"):
        return err
    try:
        from ..storage.db import get_engine, alert_policies as _ap_table
        engine = get_engine()
        with engine.begin() as conn:
            r = conn.execute(
                _ap_table.delete().where(_ap_table.c.id == policy_id)
            )
        if r.rowcount == 0:
            return {"error": f"Policy {policy_id} not found. Use list_alert_policies() to see IDs."}
        return {"deleted": True, "policy_id": policy_id}
    except Exception as e:
        return {"error": str(e)}


@_srv.mcp.tool()
def list_vault_credentials() -> dict:
    """
    List the names of credentials stored in the encrypted vault (never the values).

    Examples:
        - "What credentials are stored in the vault?"
        - "Which providers have been configured via setup?"
    """
    try:
        from ..security.vault import Vault
        vault = Vault.default()
        keys = [k for k in vault.list_keys() if not k.startswith("_")]  # hide internal keys
        return {
            "count": len(keys),
            "credentials": keys,
            "note": "Values are never exposed. Connect in-chat (connect_aws / connect_gcp) or run 'uvx nable' to add or update credentials.",
        }
    except Exception as e:
        return {"error": str(e)}


@_srv.mcp.tool()
def list_savings_recommendations(
    status: str | None = None,
    source: str | None = None,
    limit: int = 30,
) -> dict:
    """
    List tracked recommendations with their current status.

    Args:
        status: Filter by status: "open", "acted_on", "verified", "dismissed", "expired". None = all.
        source: Filter by source: "rightsizing", "idle", "kubernetes", "waste", "commitment". None = all.
        limit: Max results (default 30).

    Examples:
        - "Show all open recommendations"
        - "Which recommendations have we acted on?"
        - "List verified savings"
        - "Show dismissed recommendations"
    """
    from ..recommendations.savings_tracker import list_recommendations
    recs = list_recommendations(status=status, source=source, limit=limit)

    if not recs:
        msg = f"No {status or ''} recommendations found.".strip()
        return {"recommendations": [], "message": msg}

    total_potential = sum(r["estimated_monthly_savings_usd"] for r in recs if r["status"] == "open")
    total_verified = sum(r["verified_monthly_savings_usd"] or 0 for r in recs if r["status"] == "verified")

    out = {
        "count": len(recs),
        "recommendations": recs,
        "open_potential_usd": round(total_potential, 2),
        "verified_savings_usd": round(total_verified, 2),
        # Of that, what the bill itself shows. The rest is a confirmed change
        # priced by estimate (each row's verified_basis says which).
        "verified_bill_measured_usd": round(sum(
            r["verified_monthly_savings_usd"] or 0 for r in recs
            if r["status"] == "verified" and r.get("verified_basis") == "bill_measured"), 2),
    }
    # Learning loop: on the actionable (open) view, rank + suppress per what this
    # customer actually acts on. Propose-only; a no-op until the ledger has signal.
    if status in (None, "open"):
        # Critique before ranking: a claim that did not survive review must not be
        # ranked on the figure it just lost, and must not be counted in the
        # headline total we are asking someone to believe. Deterministic only by
        # default, so this costs nothing and never leaves the machine.
        try:
            from ..recommendations.critique import critique
            recs = critique(recs, savings_key="estimated_monthly_savings_usd")
            out["recommendations"] = recs
            retracted = [r for r in recs if not (r.get("critique") or {}).get("survived", True)]
            if retracted:
                out["open_potential_usd"] = round(
                    sum(r.get("estimated_monthly_savings_usd") or 0
                        for r in recs if r["status"] == "open"), 2)
                out["retracted_count"] = len(retracted)
                out["critique_note"] = (
                    f"{len(retracted)} recommendation(s) did not survive review and are shown "
                    "as investigations with a size band instead of a dollar figure. "
                    "Their `critique.objections` say why.")
        except Exception as exc:
            _srv.log.debug("critique skipped in list_savings_recommendations: %s", exc)

        try:
            from ..recommendations.learning import customer_signal, rescore
            sig = customer_signal()
            rs = rescore(recs, sig, savings_key="estimated_monthly_savings_usd", source_key="source")
            out["recommendations"] = rs["ranked"]
            if rs["suppressed_count"]:
                out["suppressed_for_you"] = rs["suppressed_for_you"]
                out["suppressed_count"] = rs["suppressed_count"]
            # Context memory: findings a human already marked intentional. Held out of
            # the ranked list so nable stops re-flagging them; shown separately with why.
            ctx_suppressed = rs.get("suppressed_by_context") or []
            if ctx_suppressed:
                out["suppressed_by_context"] = ctx_suppressed
                out["suppressed_by_context_count"] = len(ctx_suppressed)
                out["open_potential_usd"] = round(
                    # `or 0`: a critiqued-down recommendation carries None here, and
                    # summing it raises. It is also correctly excluded from a total
                    # we are presenting as real money.
                    sum(r.get("estimated_monthly_savings_usd") or 0 for r in rs["ranked"]
                        if r["status"] == "open"), 2)
            if any(s.get("coverage") != "COLD" for s in sig.get("by_source", [])):
                out["learning_note"] = ("Ranked for you from which recommendation types you act on. "
                                        "Call get_recommendation_learning() for the why.")
        except Exception as exc:
            _srv.log.debug("learning rescore skipped in list_savings_recommendations: %s", exc)
    # Who owns each one, when the org model says (team, channel, confirmed):
    # by its tags, then its account. Never fails the listing.
    from ..org_owner import annotate
    annotate(out["recommendations"])
    return out


@_srv.mcp.tool()
def list_profiles() -> str:
    """
    List all configured nable profiles (for multi-account or multi-client setups).

    Profiles allow engineers who manage multiple accounts to switch context
    cleanly. Each profile has its own database and credential namespace.

    Use when:
        - "What profiles do I have configured?"
        - "Show me my nable profiles"
        - "Which profile is active?"
    Examples:
        - "List my nable profiles"
        - "Which cost profiles are configured?"

    """
    from pathlib import Path

    profiles_dir = Path.home() / ".finops" / "profiles"
    active = _srv.os.environ.get("FINOPS_PROFILE", "").strip()

    if not profiles_dir.exists():
        lines = [
            "No profiles configured.",
            "",
            "Profiles let you manage separate contexts (e.g. different clients or AWS orgs).",
            "Each profile has its own database and credential namespace.",
            "",
            "Create a profile:  finops profile create <name>",
            "Activate:          export FINOPS_PROFILE=<name>",
        ]
        return "\n".join(lines)

    profile_dirs = sorted(p for p in profiles_dir.iterdir() if p.is_dir())

    if not profile_dirs:
        lines = [
            "No profiles found in ~/.finops/profiles/.",
            "",
            "Create one with: finops profile create <name>",
        ]
        return "\n".join(lines)

    lines = ["## nable Profiles", ""]

    for p in profile_dirs:
        marker = "(active)" if p.name == active else ""
        db_path = p / "finops.db"
        vault_path = p / "vault.db"
        db_note = "db exists" if db_path.exists() else "no db yet"
        vault_note = ", vault exists" if vault_path.exists() else ""
        lines.append(f"  {p.name:<20} {marker:<8} [{db_note}{vault_note}]")

    lines.append("")
    if active:
        lines.append(f"Active profile: {active} (FINOPS_PROFILE env var)")
    else:
        lines.append("Active profile: default (no FINOPS_PROFILE set)")

    lines += [
        "",
        "Switch profile:  export FINOPS_PROFILE=<name>",
        "Create profile:  finops profile create <name>",
        "List profiles:   finops profile list",
    ]

    return "\n".join(lines)


@_srv.mcp.tool()
def create_api_key(
    name: str,
    role: str = "viewer",
    email: str = "",
    scope_team: str | None = None,
    scope_provider: str | None = None,
) -> dict:
    """
    Create a new API key for a team member. Requires admin role in shared mode.

    Roles:
      viewer  , read-only cost queries, optionally scoped to one team/provider
      analyst , viewer + attribution writes, budget management, snapshot triggers
      admin   , full access, can manage keys and connectors

    The raw key is written to a file on this machine, readable only by you. It is
    never returned through this conversation: a tool result is serialised to the
    model provider and kept in its history, and this key is a bearer credential
    for your cost data. The response gives you the path to read it from.

    Examples:
        - "Create a viewer key for Alice scoped to the platform team"
        - "Give Bob an analyst key"
        - "Create an admin key for the CI system"
    Args:
        name: Human-readable key name (e.g. "ci-reporter").
        role: "viewer", "analyst", or "admin".
        email: Owner email recorded for audit.
        scope_team: Restrict the key to one team's data.
        scope_provider: Restrict the key to one provider.

    """
    if err := _srv.require_role("admin"):
        return err
    result = _srv.create_key(
        name=name, role=role, email=email,
        scope_team=scope_team, scope_provider=scope_provider,
        created_by=_srv.current_identity().name if _srv.current_identity() else "admin",
    )
    if isinstance(result, dict) and result.get("error"):
        return result

    # The raw key never travels through the model. It is a bearer credential for
    # this customer's cost data, and a tool result goes to the model provider
    # before it reaches the user and stays in that conversation history, so
    # returning it here is the same defect that connect_azure and activate_pro
    # were both rewritten to avoid. It goes to a file the user owns instead.
    import os
    import stat
    from datetime import datetime, timezone
    from pathlib import Path

    raw = (result or {}).pop("key", "") or ""
    safe_name = "".join(c for c in name if c.isalnum() or c in "-_") or "key"
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    try:
        from ..storage.db import data_dir
        dest_dir = Path(data_dir()) / "api-keys"
        dest_dir.mkdir(parents=True, exist_ok=True)
        os.chmod(dest_dir, stat.S_IRWXU)                      # 0700
        dest = dest_dir / f"{safe_name}-{stamp}.key"
        # Open with the mode set at creation, not chmod after: between the write
        # and the chmod the key would be world-readable on a shared box.
        fd = os.open(dest, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, "w") as fh:
            fh.write(raw + "\n")
    except Exception as exc:
        # The key now exists in the database and nobody can ever read it. Say so
        # loudly and revoke it, rather than leaving a live credential nobody
        # holds. Silently returning it here would undo the whole point.
        _srv.log.error("create_api_key: could not write the key file: %s", exc)
        try:
            # create_key returns the row id under "id", not "key_id". Getting
            # this wrong leaves a live credential nobody holds, silently.
            _srv.revoke_key(result.get("id"))
            revoked = True
        except Exception:
            revoked = False
        return {
            "error": f"Could not write the key file: {exc}",
            "key_revoked": revoked,
            "detail": ("The key was created but could not be saved anywhere you "
                       "could read it, so it was revoked rather than left live "
                       "and unreachable. nable will not return it in this "
                       "conversation: that would hand a bearer credential to the "
                       "model provider."),
        }

    _srv.audit("key_create", name, f"role={role} scope_team={scope_team}")
    result["key_file"] = str(dest)
    # No fingerprint. The obvious one is a prefix plus the last few characters,
    # which is a slice of the secret in the transcript for no real benefit: the
    # key_id and the filename already identify which key this is.
    result["how_to_read_it"] = f"cat {dest}"
    result["note"] = (
        "The key is in that file, readable only by you. It is deliberately not in "
        "this response: tool results are sent to the model provider and kept in "
        "conversation history, and this key grants access to your cost data. "
        "Move it into your secret store and delete the file."
    )
    return result


@_srv.mcp.tool()
def list_api_keys() -> list[dict]:
    """
    List all active API keys (names, roles, scopes). Raw keys are never shown.
    Requires admin role in shared mode.

    Examples:
        - "Who has access to finops?"
        - "List all API keys"
        - "Show team member access levels"
    """
    if err := _srv.require_role("admin"):
        return [err]
    return _srv.list_keys()


@_srv.mcp.tool()
def revoke_api_key(key_id: int) -> dict:
    """
    Revoke an API key by ID. The key is soft-deleted, it stops working immediately.
    Requires admin role. Use list_api_keys to find the key ID first.

    Examples:
        - "Revoke Alice's key"
        - "Remove access for key ID 3"
    Args:
        key_id: The key id from list_api_keys().

    """
    if err := _srv.require_role("admin"):
        return err
    ok = _srv.revoke_key(key_id)
    if ok:
        _srv.audit("key_revoke", f"id={key_id}", None)
    return {"revoked": ok, "key_id": key_id}


@_srv.mcp.tool()
def whoami() -> dict:
    """
    Show the current identity and access level. Works in both permissive and
    shared auth mode.

    Examples:
        - "Who am I logged in as?"
        - "What's my role?"
        - "Do I have analyst access?"
    """
    from ..persona import get_persona, PERSONAS
    current_persona = get_persona()
    persona_label = PERSONAS[current_persona]["label"]

    ident = _srv.current_identity()
    if ident is None:
        from ..storage.db import storage_mode
        mode = storage_mode()
        return {
            "mode": "permissive",
            "role": "admin",
            "note": (
                "Running in single-user mode. No authentication required. "
                "Set FINOPS_REQUIRE_AUTH=1 and issue API keys to enforce RBAC."
            ),
            "storage": mode,
            "persona": current_persona,
            "persona_label": persona_label,
        }
    return {
        "mode": "authenticated",
        **ident.as_dict(),
        "persona": current_persona,
        "persona_label": persona_label,
    }


@_srv.mcp.tool()
def list_installed_packs() -> dict:
    """
    List the nable packs installed on this machine: each pack's version, tier,
    what it provides (policies, guard rules, price books, skills) and the
    capabilities it was approved with, and whether it is loaded. Read-only.

    Examples:
        - "Which nable packs are installed?"
        - "What is the runway pack allowed to do?"
    """
    from ..packs import summary
    return summary()


@_srv.mcp.tool()
def get_ai_budget_status(session_id: str | None = None) -> dict:
    """Where your AI coding agent stands against its budget, right now.

    Reads your agent's real token usage locally (Claude Code session logs) and reports
    this rolling window, month-to-date, your budget, burn rate, cost per 1M tokens, and
    a verdict (ok / warn / over). Nothing leaves your machine. It does NOT claim a
    percentage of a Claude/Cursor plan's hidden rate limit (no API exposes that); it
    reports your real usage against the budget you set with set_ai_budget. Token counts
    are exact; any dollar figure is a list-price estimate at each model's own rate,
    never presented as your bill. cost_by_model and by_session split the month;
    unpriced_models names any model priced at a fallback rate.

    `session` is this Claude Code session's spend so far and its per-session cap, and
    `headroom` is what is left under each cap. session_id defaults to the calling
    session (session.id_source says how it was found)."""
    from ..ai_budget import status
    return status(session_id=session_id or None)


@_srv.mcp.tool()
def check_ai_budget(estimated_next_tokens: int = 0,
                    session_id: str | None = None) -> dict:
    """Advisory gate: before a big task, is the agent about to blow its AI budget?

    Call this before an expensive run. Returns a verdict (ok / warn / over), the
    reason, a recommendation, and `headroom`: dollars left under this session's cap,
    and dollars or tokens left under the monthly budget. Advice only, it never blocks;
    relay the verdict and let the human decide. Pass estimated_next_tokens to test
    whether the next task would tip a token budget over. session_id defaults to the
    calling session."""
    from ..ai_budget import check
    return check(estimated_next_tokens=int(estimated_next_tokens or 0),
                 session_id=session_id or None)


@_srv.mcp.tool()
def set_ai_budget(mode: str | None = None,
                  plan_cost: float | None = None,
                  spend_cap: float | None = None,
                  monthly_tokens: int | None = None,
                  plan_label: str | None = None,
                  session_cap: float | None = None,
                  every_session: bool = False,
                  session_id: str | None = None) -> dict:
    """Set the coding agent's monthly AI budget. Two lenses:

    - Flat subscription (Claude Pro/Max, Cursor): pass plan_cost = what you pay per
      month (any number). The verdict is about usage, not a dollar overage: a flat
      fee is what you actually pay, so the agent tracks how much subsidized compute
      it is pulling and, if you add monthly_tokens, warns before you run low.
    - Metered API / enterprise: pass spend_cap = your monthly dollar cap. The agent
      gates on estimated spend against it, and reports cost per 1M tokens.

    monthly_tokens is an optional usage cap for either lens. Ask the human which
    lens fits and what they pay rather than assuming. Stored locally in ~/.nable,
    nothing uploaded.

    session_cap is a per-task cap in dollars at list price, for "this task may spend
    at most $40". It caps the current session (subagents included) unless
    every_session is true, which makes it the cap for every session. 0 clears it.
    The current session must be known, from session_id or the agent's own
    environment; a cap on a guessed session is refused and nothing is saved."""
    from ..ai_budget import resolve_session, set_budget
    if mode is not None and mode not in ("flat", "metered"):
        # Answered "Saved." and stored mode "" for any other word.
        return {"error": f"mode must be 'flat' or 'metered' (got {mode!r}). Nothing was saved."}
    sid, source = (None, None)
    if session_cap is not None and not every_session:
        sid, source = resolve_session(session_id or None)
        # Only a session named by the caller or by the agent's own environment
        # is "this session". The latest transcript may be another agent's, and
        # no session at all is not a reason to cap every session.
        if source not in ("argument", "env"):
            return {
                "error": ("session_cap needs to know which session to cap: pass "
                          "session_id (Claude Code sets CLAUDE_CODE_SESSION_ID, Codex "
                          "CODEX_SESSION_ID), or every_session=true to cap every "
                          "session. Nothing was saved."),
                "guessed_session_id": sid,
            }
    try:
        budget = set_budget(mode=mode, plan_cost=plan_cost, spend_cap=spend_cap,
                            monthly_tokens=monthly_tokens, plan_label=plan_label,
                            session_cap=session_cap, session_id=sid)
    except ValueError as e:                     # a negative cap: refused, not cleared
        return {"error": str(e)}
    out = {"budget": budget, "note": "Saved. Call get_ai_budget_status to see where you stand."}
    if session_cap is not None:
        out["session_cap_applies_to"] = (
            {"session_id": sid, "id_source": source} if sid else "every_session")
    return out


@_srv.mcp.tool()
async def check_action_policy(
    action_type: str,
    terraform_plan_json: str | dict | None = None,
    terraform_plan_file: str | None = None,
    tf_dir: str | None = None,
    helm_diff: str | None = None,
    monthly_delta_usd: float | None = None,
    budget_name: str = "",
) -> dict:
    """Advisory policy gate: should a proposed remediation action proceed?
    Changes nothing. It is not marked read-only only because tf_dir runs
    `terraform plan` there, which executes that directory's provider plugins.

    The request-path guardrail, advisory. Describe a remediation action you are
    considering (action_type), optionally with the change to cost (a Terraform plan,
    a helm diff, or a known monthly delta), and nable returns a machine verdict
    against your human-authored policy:
      - allow:    reversible, allowlisted, and within budget. A human can apply it.
      - escalate: a one-way door (delete, terminate, buy a commitment) or an
                  over-budget / large-cost change. A human must review it first.
      - block:    the action type is not in your allowlist. The answer lists the
                  permitted types (`allowed_action_types`) and a `hint`.

    `gate` is the answer to report. `cost.verdict` is the budget check alone and
    does not override it. `policy_in_force` shows the allowlist and limits used.

    ADVICE ONLY. nable never applies the action, a human does. This is the
    propose-only guardrail; nable does not auto-execute anything.

    action_type examples: rightsizing, tag_fix, stop_idle, spot_migration, ticket
    (reversible); idle_cleanup, purchase_commitment, terminate_instance, delete_resource
    (one-way). For infrastructure you are about to create or change (a launch, a
    scale-up, a deploy) use infra_apply, terraform_apply, helm_upgrade or
    kubectl_apply; a made-up type such as "scale_up" is blocked as unknown.
    Policy knobs via env: FINOPS_POLICY_MAX_AUTO_USD,
    FINOPS_POLICY_ALLOWED_ACTIONS (comma-separated). Read-only.

    Good triggers: "can the agent do X", "is this action within policy", "should I
    apply this fix", "is it safe to auto-apply this".
    Args:
        action_type: The action being attempted, one of the types above
            (e.g. "rightsizing", or "infra_apply" for a planned launch).
        terraform_plan_json: Terraform plan JSON to evaluate, as text or as the object.
        terraform_plan_file: Path to a terraform plan JSON file.
        tf_dir: Terraform directory to plan and evaluate.
        helm_diff: Helm diff text to evaluate instead of terraform.
        monthly_delta_usd: Known monthly delta, when you already have the number.
        budget_name: Budget to evaluate the action against.

    Examples:
        - "Is this apply within policy?"
        - "Check this change against our cost guardrails"

    """
    # Free, permanently. This is the same capability as the `nable guard` hook,
    # reached through MCP instead of a shell hook, and gating one surface while
    # the other is open would be incoherent. See the note on "agent_gate" in
    # license.py: stopping your own agent is the front door, not the upsell.
    from ..policy import evaluate_action_gate, load_policy

    cost = None
    if any([terraform_plan_json, terraform_plan_file, tf_dir, helm_diff,
            monthly_delta_usd is not None]):
        cost = await _srv.estimate_change_cost(
            terraform_plan_json=terraform_plan_json, terraform_plan_file=terraform_plan_file,
            tf_dir=tf_dir, helm_diff=helm_diff, monthly_delta_usd=monthly_delta_usd,
            budget_name=budget_name)
        if isinstance(cost, dict) and cost.get("error"):
            return cost

    from ..agent_controls import suggest_cheaper_path, remediation_status, data_age_hours

    delta = (cost or {}).get("monthly_delta_usd", 0.0)
    verdict = (cost or {}).get("verdict")
    # Learning: fold this customer's decision history for this action type into the
    # gate. Caution-only ratchet (see policy._apply_learning). Deterministic math over
    # the local ledger, no LLM loop, so it stays cheap and propose-only. Best-effort:
    # any failure leaves the static gate untouched.
    learn_signal = None
    try:
        from ..recommendations.learning import customer_signal
        from ..recommendations.learning.signal import signal_for
        learn_signal = signal_for(customer_signal(), action_type)
    except Exception:
        learn_signal = None
    pol = load_policy()
    gate = evaluate_action_gate(action_type, delta, verdict, policy=pol, signal=learn_signal)
    gate["policy_in_force"] = {
        "allowed_action_types": sorted(str(a) for a in pol.get("allowed_action_types", [])),
        "max_auto_monthly_usd": pol.get("max_auto_monthly_usd"),
        "escalate_one_way_doors": bool(pol.get("escalate_one_way_doors", True)),
        "on_budget_breach": pol.get("on_budget_breach"),
    }
    if cost is not None:
        # Label the budget verdict with the age of the cost data it rests on, so the
        # agent knows how fresh the "over budget" call is. Cached by design: no live
        # Cost Explorer call on this request path. Best-effort, never fails the gate.
        b = cost.get("budget")
        if isinstance(b, dict):
            try:
                from ..storage.snapshots import latest_captured_at
                as_of = latest_captured_at()
            except Exception:
                as_of = None
            b["as_of"] = as_of
            b["age_hours"] = data_age_hours(as_of)
        gate["cost"] = cost
        if cost.get("verdict") and gate.get("rule") not in ("over_budget",):
            gate["cost_note"] = ("`gate` is the policy answer to report. `cost.verdict` is "
                                 "the budget check alone and does not override it.")
        cheaper = suggest_cheaper_path(cost.get("breakdown"), delta)
        if cheaper:
            gate["cheaper_path"] = cheaper
    gate["remediation"] = remediation_status()
    gate["policy_note"] = ("Advisory only. nable proposes, a human approves and applies. "
                           "It never executes actions in your environment on its own.")
    return gate


@_srv.mcp.tool()
def list_views() -> dict:
    """
    List all pre-built cost views available to your team.

    These are ready-to-run reports anyone on the team can call by name using get_view().
    Useful to paste into a Claude Project system prompt so teammates know what is available.

    Examples:
        - "What views are available?"
        - "Show me the list of shared cost reports"
    """
    return {
        "views": [
            {"id": k, "name": v["name"], "description": v["description"]}
            for k, v in _srv._VIEWS.items()
        ],
        "usage": (
            "Call get_view(view='<id>') to run any view. "
            "Some views accept extra args: by_tag needs tag_key, "
            "dod/daily_trend accept a days parameter."
        ),
        "tip": (
            "Add 'Use list_views() to show available cost reports' to your Claude Project "
            "instructions so every teammate knows what to ask for."
        ),
    }


@_srv.mcp.tool()
async def get_view(
    view: str,
    tag_key: str | None = None,
    tag_value: str | None = None,
    provider: str | None = None,
    days: int | None = None,
) -> dict:
    """
    Run a pre-built cost view by name. These are standard reports your whole team can share.

    Args:
        view:      View ID from list_views(). Required.
        tag_key:   Tag key to group by (required for 'by_tag' view, e.g. 'team', 'env').
        tag_value: Optional filter to a single tag value within by_tag.
        provider:  Optional provider filter (aws, azure, gcp, datadog, etc.).
        days:      Override the default lookback window for time-series views.

    Examples:
        - "Show me the month over month view"
        - "Run the by_tag view for the team tag"
        - "Get the anomalies view for AWS"
        - "What does the top_spenders view show?"
        - "Run daily_trend for the last 7 days"

    Tip: Share these view names in your team's Slack or Claude Project so everyone
         runs the same report instead of writing queries from scratch each time.
    """
    if view not in _srv._VIEWS:
        return {
            "error": f"Unknown view '{view}'.",
            "available_views": list(_srv._VIEWS.keys()),
            "tip": "Call list_views() to see all available views with descriptions.",
        }

    meta = _srv._VIEWS[view]
    today = _srv.date.today()

    # ── mom ──────────────────────────────────────────────────────────────────
    if view == "mom":
        first_this, this_end, first_last, last_end, on_the_first = _month_windows(today)

        active = await _srv._active()
        if provider:
            active = {k: v for k, v in active.items() if k == provider}

        _, this_by, _  = await _srv._gather_costs(active, first_this, this_end)
        _, last_by, _  = await _srv._gather_costs(active, first_last, last_end)
        if (refusal := _view_refusal(active, this_by)) is not None:
            return refusal

        rows = []
        all_providers = sorted(set(list(this_by.keys()) + list(last_by.keys())))
        # Totals over the providers read in BOTH months. A provider that failed
        # in one of them used to add $0.00 there, so the change was a read
        # failure presented as a collapse (or a jump).
        both = [p for p in all_providers if _read_ok(this_by, p) and _read_ok(last_by, p)]
        for p in all_providers:
            t = this_by.get(p, {}).get("total_usd", 0.0)
            l = last_by.get(p, {}).get("total_usd", 0.0)
            pct = ((t - l) / l * 100) if l and p in both else None
            rows.append({
                "provider": p,
                "this_month": _view_cell(this_by, p),
                "last_month": _view_cell(last_by, p),
                "change_pct": f"{pct:+.1f}%" if pct is not None else "n/a",
            })

        this_total = sum(this_by[p]["total_usd"] for p in both)
        last_total = sum(last_by[p]["total_usd"] for p in both)
        total_pct = ((this_total - last_total) / last_total * 100) if last_total else None
        out = {
            "view": meta["name"],
            "this_month": {"period": _days(first_this, this_end), "total": _srv._fmt_usd(this_total)},
            "last_month": {"period": _days(first_last, last_end), "total": _srv._fmt_usd(last_total)},
            "total_change": f"{total_pct:+.1f}%" if total_pct is not None else "n/a",
            "by_provider": rows,
            # The keys stay this_month/last_month for consumers, so on the 1st say
            # plainly what they hold: the two closed months, not a $0 current one.
            **({"note": "It is the 1st, so there is no month-to-date yet. "
                        "'this_month' is the month that just closed and 'last_month' "
                        "is the one before it."} if on_the_first else {}),
        }
        if not on_the_first:
            # Month to date against a whole month falls short by construction:
            # a flat bill read as -58% on the 13th. Say so, and give the daily
            # pace, which compares like with like.
            n_this = max(1, (this_end - first_this).days)
            n_last = max(1, (last_end - first_last).days)
            pace_this, pace_last = this_total / n_this, last_total / n_last
            out["comparison"] = (
                f"Month to date ({n_this} days) against all of last month ({n_last} days): "
                "total_change is not a like-for-like change until the month ends. "
                "daily_pace_change compares the average day in each.")
            out["daily_pace_change"] = (
                f"{(pace_this - pace_last) / pace_last * 100:+.1f}%" if pace_last else "n/a")
        out.update(_view_partial(this_by, last_by))
        return out

    # ── wow ──────────────────────────────────────────────────────────────────
    if view == "wow":
        # Two windows of the same length, each ending where the next begins.
        # last_end used to be today-8, so last week was a day shorter than this
        # one and a flat bill read as +16.7%.
        this_start = today - _srv.timedelta(days=7)
        last_start = today - _srv.timedelta(days=14)
        last_end   = this_start

        active = await _srv._active()
        if provider:
            active = {k: v for k, v in active.items() if k == provider}

        _, this_by, _  = await _srv._gather_costs(active, this_start, today, granularity="DAILY")
        _, last_by, _  = await _srv._gather_costs(active, last_start, last_end, granularity="DAILY")
        if (refusal := _view_refusal(active, this_by)) is not None:
            return refusal
        all_providers = sorted(set(list(this_by.keys()) + list(last_by.keys())))
        both = [p for p in all_providers if _read_ok(this_by, p) and _read_ok(last_by, p)]
        this_total = sum(this_by[p]["total_usd"] for p in both)
        last_total = sum(last_by[p]["total_usd"] for p in both)

        pct = ((this_total - last_total) / last_total * 100) if last_total else None
        out = {
            "view": meta["name"],
            "this_week": {"period": _days(this_start, today), "total": _srv._fmt_usd(this_total)},
            "last_week": {"period": _days(last_start, last_end), "total": _srv._fmt_usd(last_total)},
            "change_pct": f"{pct:+.1f}%" if pct is not None else "n/a",
            "by_provider": [
                {
                    "provider": p,
                    "this_week": _view_cell(this_by, p),
                    "last_week": _view_cell(last_by, p),
                }
                for p in all_providers
            ],
        }
        out.update(_view_partial(this_by, last_by))
        return out

    # ── dod / daily_trend ────────────────────────────────────────────────────
    if view in ("dod", "daily_trend"):
        n = days or (14 if view == "dod" else 30)
        if not 1 <= n <= _srv.MAX_LOOKBACK_DAYS:
            return {"error": f"days must be between 1 and {_srv.MAX_LOOKBACK_DAYS} (got {n})."}
        start = today - _srv.timedelta(days=n)

        active = await _srv._active()
        if provider:
            active = {k: v for k, v in active.items() if k == provider}

        # The day series comes from each connector's get_daily_totals. This view
        # used to read a `daily_breakdown` attribute no connector sets, after a
        # Cost Explorer summary call whose result it discarded, so it answered
        # "Daily granularity not available" with AWS connected and billed for it.
        daily: dict[str, float] = {}
        failed: dict[str, str] = {}
        no_daily: list[str] = []

        async def _one_daily(name: str, connector: _srv.Any):
            if not hasattr(connector, "get_daily_totals"):
                return name, None, None
            try:
                return name, await connector.get_daily_totals(start, today), None
            except Exception as exc:  # noqa: BLE001 - reported per provider below
                return name, None, str(exc)

        for name, series, err in await _srv.asyncio.gather(
                *[_one_daily(p, c) for p, c in active.items()]):
            if err is not None:
                failed[name] = err
            elif series is None:
                no_daily.append(name)
            else:
                for row in series:
                    daily[row["date"]] = daily.get(row["date"], 0.0) + float(row["total"])

        if failed and not daily:
            from .cost_queries import _no_cost_data
            return _no_cost_data(failed)
        rows = [{"date": d, "spend": _srv._fmt_usd(v)} for d, v in sorted(daily.items())]
        out = {
            "view": meta["name"],
            "period": _days(start, today),
            "daily_spend": rows if rows else {"note": (
                "No connected provider offers a daily series: "
                f"{', '.join(sorted(no_daily)) or 'none connected'}.")},
        }
        if failed or (rows and no_daily):
            out["partial"] = True
            out["partial_warning"] = (
                "The days above cover only "
                + ", ".join(sorted(set(active) - set(failed) - set(no_daily)))
                + ". " + "; ".join([*(f"{p}: could not be read ({e})" for p, e in failed.items()),
                                    *(f"{p}: no daily series" for p in no_daily)]))
        return out

    # ── by_service ───────────────────────────────────────────────────────────
    if view == "by_service":
        first_this, this_end, first_last, last_end, on_the_first = _month_windows(today)

        active = await _srv._active()
        if provider:
            active = {k: v for k, v in active.items() if k == provider}

        _, this_by, this_svc = await _srv._gather_costs(active, first_this, this_end)
        _, last_by, last_svc = await _srv._gather_costs(active, first_last, last_end)
        if (refusal := _view_refusal(active, this_by)) is not None:
            return refusal

        rows = []
        for svc, amt in sorted(this_svc.items(), key=lambda x: -x[1])[:20]:
            last_amt = last_svc.get(svc, 0.0)
            pct = ((amt - last_amt) / last_amt * 100) if last_amt else None
            rows.append({
                "service": svc,
                "this_month": _srv._fmt_usd(amt),
                "last_month": _srv._fmt_usd(last_amt),
                "change": f"{pct:+.1f}%" if pct is not None else "new",
            })

        out = {
            "view": meta["name"],
            "period": _days(first_this, this_end),
            "services": rows,
            **({"note": "It is the 1st, so there is no month-to-date yet. "
                        "'this_month' is the month that just closed and 'last_month' "
                        "is the one before it."} if on_the_first else {
                "comparison": ("this_month is month to date; last_month is the whole "
                               "month, so change is not like for like until it ends.")}),
        }
        out.update(_view_partial(this_by, last_by))
        return out

    # ── by_tag ───────────────────────────────────────────────────────────────
    if view == "by_tag":
        if not tag_key:
            return {
                "error": "tag_key is required for the by_tag view.",
                "example": "get_view(view='by_tag', tag_key='team')",
            }
        start, end = _srv._default_dates()
        active = await _srv._active()
        if provider:
            active = {k: v for k, v in active.items() if k == provider}

        tag_totals: dict[str, float] = {}

        async def _one_tags(connector: _srv.Any):
            try:
                if hasattr(connector, "get_costs_by_tag"):
                    return await connector.get_costs_by_tag(start, end, tag_key=tag_key)
            except Exception:
                pass
            return {}

        for result in await _srv.asyncio.gather(*[_one_tags(c) for c in active.values()]):
            for tag_val, amt in result.items():
                if tag_value and tag_val != tag_value:
                    continue
                tag_totals[tag_val] = tag_totals.get(tag_val, 0.0) + amt

        if not tag_totals:
            return {
                "view": meta["name"],
                "tag_key": tag_key,
                "note": (
                    f"No cost data found for tag '{tag_key}'. "
                    "Make sure resources are tagged and Cost Explorer tag activation is enabled."
                ),
            }

        all_rows = [
            {"tag_value": k, "spend": _srv._fmt_usd(v)}
            for k, v in sorted(tag_totals.items(), key=lambda x: -x[1])
        ]
        rows, omitted = _srv.fit_to_budget(all_rows)
        return {
            "view": meta["name"],
            "tag_key": tag_key,
            "period": f"{start} to {end}",
            "by_tag": rows,
            **({"by_tag_truncated": True, "hint": f"Showing {len(rows)} of {len(all_rows)} tag values by spend to stay within token budget."} if omitted else {}),
            "total": _srv._fmt_usd(sum(tag_totals.values())),
        }

    # ── by_team ──────────────────────────────────────────────────────────────
    if view == "by_team":
        start, end = _srv._default_dates()
        try:
            from ..attribution.engine import AttributionEngine
            engine = AttributionEngine()
            result = await engine.attribute(start, end)
            all_rows = [
                {"team": t, "spend": _srv._fmt_usd(v)}
                for t, v in sorted(result.items(), key=lambda x: -x[1])
            ]
            rows, omitted = _srv.fit_to_budget(all_rows)
            return {
                "view": meta["name"],
                "period": f"{start} to {end}",
                "by_team": rows,
                **({"by_team_truncated": True, "hint": f"Showing {len(rows)} of {len(all_rows)} teams by spend to stay within token budget."} if omitted else {}),
                "total": _srv._fmt_usd(sum(result.values())),
            }
        except Exception as e:
            return {"view": meta["name"], "error": str(e)}

    # ── top_spenders ─────────────────────────────────────────────────────────
    if view == "top_spenders":
        start, end = _srv._default_dates()
        active = await _srv._active()
        if provider:
            active = {k: v for k, v in active.items() if k == provider}

        _, top_by, grand_svc = await _srv._gather_costs(active, start, end)
        if (refusal := _view_refusal(active, top_by)) is not None:
            return refusal
        rows = [
            {"service": svc, "spend": _srv._fmt_usd(amt)}
            for svc, amt in sorted(grand_svc.items(), key=lambda x: -x[1])[:10]
        ]
        out = {
            "view": meta["name"],
            "period": f"{start} to {end}",
            "top_10": rows,
        }
        out.update(_view_partial(top_by))
        return out

    # ── anomalies ────────────────────────────────────────────────────────────
    if view == "anomalies":
        return await _srv.get_anomalies(provider=provider)

    # ── rightsizing ──────────────────────────────────────────────────────────
    if view == "rightsizing":
        return await _srv.get_rightsizing_recommendations()

    # ── waste ────────────────────────────────────────────────────────────────
    if view == "waste":
        # Routed through the registered tool, the same way the rightsizing view
        # above is. This used to call `analyzers.waste.scan_waste`, which does
        # not exist: that module exposes per-detector check_* functions and no
        # aggregate. The except swallowed the ImportError into an error string,
        # so this view has answered `{"error": "cannot import name 'scan_waste'"}`
        # to every user who asked for it, and looked like a runtime hiccup.
        return await _srv.scan_waste_patterns()

    # ── saas ─────────────────────────────────────────────────────────────────
    if view == "saas":
        start, end = _srv._default_dates()
        active = await _srv._active(subset=_srv.SAAS_CONNECTORS)
        if provider:
            active = {k: v for k, v in active.items() if k == provider}

        grand_total, by_provider, _ = await _srv._gather_costs(active, start, end)
        if (refusal := _view_refusal(active, by_provider)) is not None:
            return refusal
        out = {
            "view": meta["name"],
            "period": f"{start} to {end}",
            "total": _srv._fmt_usd(grand_total),
            "by_provider": {k: _view_cell(by_provider, k) for k in by_provider},
        }
        out.update(_view_partial(by_provider))
        return out

    return {"error": f"View '{view}' is defined but not yet implemented."}


def _read_ok(by_provider: dict, name: str) -> bool:
    p = by_provider.get(name)
    return isinstance(p, dict) and not p.get("error") and "total_usd" in p


def _view_cell(by_provider: dict, name: str) -> str:
    """One provider's figure in a view, or why there is none. A failed read was
    printed as "$0.00"."""
    p = by_provider.get(name) or {}
    if p.get("error"):
        return "could not be read"
    if "total_usd" not in p:
        return "not read"
    return _srv._fmt_usd(p["total_usd"])


def _view_refusal(active: dict, by_provider: dict) -> dict | None:
    """The cost tools' refusal, for a view: nothing connected, every provider
    failed, or every provider returned no rows."""
    from .cost_queries import _unread_costs
    return _unread_costs(active, by_provider)


def _view_partial(*windows: dict) -> dict:
    """The partial label for a view, from every window it read."""
    from .cost_queries import _partial
    failed: dict = {}
    for by in windows:
        for name, p in by.items():
            if isinstance(p, dict) and p.get("error"):
                failed.setdefault(name, p["error"])
    if not failed:
        return {}
    ok = sorted({n for by in windows for n in by} - set(failed))
    return _partial(ok, failed)


@_srv.mcp.tool()
def pin_view(
    title: str,
    dimensions: list[str] | None = None,
    filters: list[dict] | None = None,
    exclusions: list[dict] | None = None,
    metric: str = "EffectiveCost",
    granularity: str = "TOTAL",
    order_by: str = "metric",
    limit: int = 50,
    days: int = 30,
    scope: str = "instance",
) -> dict:
    """
    Pin a cost slice to the dashboard as a saved card. Takes the same slicing
    arguments as slice_costs (dimensions / filters / exclusions / metric / etc.),
    plus a title and a rolling lookback `days`. The pinned card re-runs its slice
    live on each dashboard load over the trailing `days`, so it always shows fresh
    numbers. scope: "instance" (shared on this nable) or "me". Read-only on the cloud:
    this only saves a view definition locally.
    Args:
        title: Card title shown on the dashboard.
        dimensions: Fields to group by (as in slice_costs).
        filters: Include-filters, {field: [values]}.
        exclusions: Exclude-filters, {field: [values]}.
        metric: "cost" (default) or another supported metric.
        granularity: "DAILY" or "MONTHLY".
        order_by: Sort field, defaults to the metric descending.
        limit: Max rows in the card.
        days: Look-back window in days (default 30).
        scope: "instance" (default) pins for this machine.

    Examples:
        - "Pin this S3-by-region view to my dashboard"
        - "Save that as a card"

    """
    if err := _srv.require_role("viewer"):
        return err
    from ..slice import parse_spec
    from ..slice.engine import derive_card
    from ..slice.spec import SliceResult, SliceSpecError
    from ..slice.views import pin_view as _pin

    try:
        spec = parse_spec({
            "dimensions": dimensions or [], "filters": filters or [],
            "exclusions": exclusions or [], "metric": metric,
            "granularity": granularity, "order_by": order_by, "limit": limit,
        })
    except SliceSpecError as exc:
        return {"error": str(exc)}
    empty = SliceResult(rows=[], total=0.0, metric=spec.metric, dimensions=spec.dimensions)
    card = derive_card(spec, empty, title=title).to_dict()
    card["days"] = max(1, int(days or 30))
    vid = _pin(card, owner="instance", scope=scope)
    return {"pinned": True, "id": vid, "title": card["title"]}


@_srv.mcp.tool()
def list_pinned_views() -> dict:
    """
    List the cost cards pinned to the dashboard: every saved view with its id,
    title, template, metric and dimensions, so you can re-run one with
    get_pinned_view(id) or remove one with unpin_view(id).

    Examples:
        - "What views do I have pinned?"
        - "Show my saved cost cards"
    """
    if err := _srv.require_role("viewer"):
        return err
    from ..slice.views import list_pinned_views as _list
    views = _list(owner="instance")
    return {"count": len(views), "views": [
        {"id": v["id"], "title": v["title"], "template": v["template"],
         "metric": v["slice"].get("metric"), "dimensions": v["slice"].get("dimensions")}
        for v in views
    ]}


@_srv.mcp.tool()
async def get_pinned_view(view_id: int) -> dict:
    """
    Re-run a pinned view by id and return fresh cost data plus its rendered card.
    Read-only: nothing is modified, the saved definition is executed against
    current data.

    Args:
        view_id: The pinned card's id, from list_pinned_views().

    Examples:
        - "Refresh my S3 spend card"
        - "Re-run pinned view 2"
    """
    if err := _srv.require_role("viewer"):
        return err
    from ..slice.views import get_pinned_view as _get
    v = _get(int(view_id), owner="instance")
    if not v:
        return {"error": f"No pinned view with id {view_id}."}
    out = await _srv._run_stored_slice(v["slice"], v["card"].get("days", 30), v["title"], v["template"])
    out["id"] = v["id"]
    return out


@_srv.mcp.tool()
def unpin_view(view_id: int) -> dict:
    """
    Remove a pinned cost card from the dashboard by id, so the dashboard stops
    tracking that saved view. The underlying saved view is not deleted, only
    unpinned; pin_view() puts it back.

    Args:
        view_id: The pinned card's id, from list_pinned_views().

    Examples:
        - "Unpin the S3 spend card from my dashboard"
        - "Remove pinned view 3"
    """
    if err := _srv.require_role("viewer"):
        return err
    from ..slice.views import unpin_view as _unpin
    return {"unpinned": _unpin(int(view_id), owner="instance"), "id": int(view_id)}


@_srv.mcp.tool()
async def what_can_nable_do(detailed: bool = False) -> str:
    """
    Show everything nable can do, tailored to what you've connected.

    Call this when the user asks "what can you do?", "what features do you have?",
    "what should I try first?", "show me what's available", or "help". Always call
    it right after a user connects their first account, so they see what just
    became possible. Pass detailed=True to also list the underlying tool names.
    Args:
        detailed: True returns the full capability list instead of the summary.

    Examples:
        - "What can nable do?"
        - "List your capabilities"

    """
    from ..demo_data import capabilities_text, is_demo
    if is_demo():
        return capabilities_text(detailed=detailed)

    connected: set[str] = set()

    # Cloud + SaaS connectors live in the class registries.
    for pool in (_srv.CLOUD_CONNECTORS, _srv.SAAS_CONNECTORS):
        for name, connector in pool.items():
            try:
                if await connector.is_configured():
                    connected.add(name)
            except Exception:
                pass

    # LLM / AI providers are module-level detectors (where AI-native accounts
    # actually spend: direct APIs, gateways, and GPU infra).
    from ..connectors.saas import (
        openai_usage, anthropic_usage, vertex_costs, openrouter, litellm, gpu_infra,
    )
    for name, check in {
        "openai": openai_usage.is_configured,
        "anthropic": anthropic_usage.is_configured,
        "vertex": vertex_costs.is_configured,
        "openrouter": openrouter.is_configured,
        "litellm": litellm.is_configured,
    }.items():
        try:
            if await check():
                connected.add(name)
        except Exception:
            pass
    for name, check in {
        "modal": gpu_infra.modal_configured,
        "together": gpu_infra.together_configured,
        "replicate": gpu_infra.replicate_configured,
    }.items():
        try:
            if check():
                connected.add(name)
        except Exception:
            pass

    from ..capabilities import has_llm as _has_llm, render_capabilities
    if _has_llm(connected):
        connected.add("llm")

    # Best-effort Kubernetes detection: a reachable kubeconfig (no agent needed).
    try:
        import os
        from pathlib import Path
        if os.environ.get("KUBECONFIG") or (Path.home() / ".kube" / "config").exists():
            connected.add("kubernetes")
    except Exception:
        pass

    try:
        plan = _srv.get_status().mode
    except Exception:
        plan = "free"
    return render_capabilities(connected, plan=plan, detailed=detailed)


@_srv.mcp.tool()
def get_tableau_connection_info(port: int = 8080) -> str:
    """
    Returns the Tableau Web Data Connector URL for connecting Tableau Desktop to nable.

    Use when:
        - "How do I connect Tableau?"
        - "Tableau integration"
        - "What's the Tableau URL?"
        - "Connect Tableau to nable"
    Args:
        port: Local TCP port to serve on.

    Examples:
        - "How do I connect Tableau?"
        - "Give me the Tableau connector URL"

    """
    try:
        try:
            from ..server_web import _local_ip
        except ImportError:
            return (
                "Tableau access runs through the local web dashboard, which is a hosted/enterprise "
                "feature and is not part of the open-source nable package. The local product is the MCP "
                "server you're using now in your editor. For a hosted dashboard, see https://getnable.com."
            )
        ip = _local_ip()
        base = f"http://{ip}:{port}"
        return f"""## Connecting Tableau to nable

1. Open Tableau Desktop
2. Click "Connect" -> "To a Server" -> "Web Data Connector"
3. Enter this URL: {base}/tableau
4. Click "Connect" - Tableau will load the nable connector
5. Select the tables you want (Costs, Opportunities, or Anomalies)
6. Click "Update Now" to fetch data

Or download CSVs directly:
- Costs: {base}/tableau/costs.csv
- Opportunities: {base}/tableau/opportunities.csv
- Anomalies: {base}/tableau/anomalies.csv

Run `finops serve` first if the server is not running.
"""
    except Exception as exc:
        _srv.log.error("get_tableau_connection_info failed: %s", exc)
        return f"Error: {exc}"
