# SPDX-License-Identifier: Apache-2.0
"""cost_queries MCP tools (extracted from server.py; see finops/tools/__init__.py).

Server-local helpers, globals, and the mcp instance are reached through the live
server module (_srv.NAME) so monkeypatching finops.server.* still works and no
import-order coupling exists."""
from __future__ import annotations

from .. import server as _srv


@_srv.mcp.tool()
async def get_cost_summary(
    provider: str | None = None,
    category: str | None = None,
    start_date: str | None = None,
    end_date: str | None = None,
    granularity: str = "MONTHLY",
    account: str | None = None,
) -> dict:
    """
    Get total spend summarized by service, account, and region.

    Args:
        provider: Provider name (e.g. "aws", "datadog"). None = all.
        category: "cloud" or "saas". None = all.
        start_date: ISO date (YYYY-MM-DD). Defaults to 30 days ago.
        end_date: ISO date, exclusive: the window is [start_date, end_date), and
            period.last_day in the answer is the last day covered. Defaults to today.
        granularity: "DAILY" or "MONTHLY".
        account: Named AWS account from accounts.yaml. Uses default when omitted.

    Examples:
        - "How much did we spend last month?"
        - "Give me an AWS cost summary for January"
        - "What did the production account spend this month?"
    """
    from ..demo_data import is_demo, get_demo_response
    if is_demo():
        return get_demo_response("get_cost_summary", {
            "provider": provider, "category": category,
            "start_date": start_date, "end_date": end_date}) or {}

    sd, ed, bad, window_notes = _cost_window(start_date, end_date)
    if bad is None:
        bad = _bad_category(category)
    if bad is None:
        granularity, bad = _granularity(granularity)
    if bad is None:
        provider, bad = _provider_name(provider, llm_ok=True)
    if bad is not None:
        return bad

    # An LLM provider's spend lives on the LLM cost path, not in the cloud
    # connector registry. get_cost_summary(provider="anthropic") used to find no
    # connector by that name and answer "No cloud accounts connected ... call
    # connect_aws" to someone whose Anthropic key was set.
    if provider and not account and provider.strip().lower() in _LLM_COST_PROVIDERS:
        key = provider.strip().lower()
        llm = await _srv.get_llm_cost_by_model(days=max(1, (ed - sd).days), provider=key)
        if isinstance(llm, dict):
            llm = {**llm, "source_tool": "get_llm_cost_by_model",
                   "note": (f"{key} spend comes from the LLM cost path. For every AI "
                            "provider at once, call get_llm_costs.")}
            if ed != _srv.date.today():
                llm["period_note"] = ("LLM spend is read for the last "
                                      f"{max(1, (ed - sd).days)} days ending today.")
        return llm

    # Multi-account: swap in an account-specific AWS connector when requested
    if account:
        from ..accounts import get_boto3_session, resolve_named_account
        from ..connectors.aws import AWSConnector as _AWSConnector
        acct_cfg, acct_err = resolve_named_account(account)
        if acct_err:
            return acct_err
        # A role_arn account means a synchronous sts:AssumeRole here, on
        # botocore's 60s default timeouts; keep it off the event loop.
        session = await _srv.asyncio.to_thread(get_boto3_session, acct_cfg)
        acct_connector = _AWSConnector(session=session)
        pool = {"aws": acct_connector}
        targets = {"aws": acct_connector} if await acct_connector.is_configured() else {}
        if not targets:
            return {"error": f"Could not connect to account '{acct_cfg.name}'. Check credentials."}
    elif provider:
        pool = {provider: _srv._ALL_CONNECTORS[provider]} if provider in _srv._ALL_CONNECTORS else {}
        targets = await _srv._active(pool)
    elif category == "cloud":
        pool = _srv.CLOUD_CONNECTORS
        targets = await _srv._active(pool)
    elif category == "saas":
        pool = _srv.SAAS_CONNECTORS
        targets = await _srv._active(pool)
    else:
        pool = _srv._ALL_CONNECTORS
        targets = await _srv._active(pool)
    if not targets:
        return await _not_connected(provider)

    grand_total, by_provider, grand_by_service = await _srv._gather_costs(targets, sd, ed, granularity)
    # With several providers the per-provider service detail is the token-bloat driver.
    # Keep full detail for a single-provider query (that's where the detail is wanted);
    # cap it once the answer spans multiple providers. grand_by_service keeps the full
    # cross-provider ranking regardless.
    if len(by_provider) > 1:
        by_provider = _srv._cap_provider_service_detail(by_provider)

    # A total is only a total if something was actually read. Providers that
    # errored contribute 0 to grand_total, so a run where every provider failed
    # used to return "$0.00" with the reason buried in by_provider, and a model
    # reading that tells the user they spent nothing this month. A confident
    # wrong number is worse than a refusal.
    _failed = {name: p.get("error") for name, p in by_provider.items()
               if isinstance(p, dict) and p.get("error")}
    _ok = [name for name in by_provider if name not in _failed]

    if _failed and not _ok:
        # Every provider failed. Refuse, and lead with the first reason, which
        # carries the setup instructions when it is a missing billing export.
        first = next(iter(_failed.values()))
        return {
            "error": "no_cost_data",
            "message": str(first),
            "failed_providers": _failed,
            "note": ("No provider returned cost data, so nable has no total to "
                     "report. This is not a finding of zero spend."),
        }

    _ranked_services = sorted(grand_by_service.items(), key=lambda x: -x[1])
    result = {
        "period": _period(sd, ed),
        "grand_total_usd": round(grand_total, 4),
        "grand_total_formatted": _srv._fmt_usd(grand_total),
        "by_provider": by_provider,
        "grand_by_service": {k: round(v, 4) for k, v in _ranked_services[:50]},
        **window_notes,
    }
    if account:
        result["account"] = acct_cfg.name
    # This is the front door of the funnel, so it carries the map to the next
    # room. nable advertises only entry points; the drill-down tools are callable
    # but unlisted, and naming the ones that fit THIS answer is what keeps them
    # reachable without paying for 130 tool definitions on every message.
    from ..tool_surface import drilldown_for
    result["next_tools"] = drilldown_for(k for k, _ in _ranked_services[:8])
    result.update(_no_rows_flags(by_provider))
    if _failed:
        # Some read, some did not. The total is real but incomplete, and nothing
        # downstream may present it as the whole bill.
        result["partial"] = True
        result["failed_providers"] = _failed
        result["partial_warning"] = (
            f"This total covers {', '.join(sorted(_ok))} only. "
            f"{', '.join(sorted(_failed))} could not be read, so real spend is "
            f"higher than the figure above."
        )
    # If any provider reports a non-USD currency, the grand total mixes currencies
    # and must not be presented as USD. nable does not convert, surface it loudly.
    _currencies = {
        p.get("currency", "USD") for p in by_provider.values()
        if isinstance(p, dict) and "error" not in p
    }
    _non_usd = {c for c in _currencies if c and c != "USD"}
    if _non_usd:
        result["currency_warning"] = (
            "Cost data spans more than one currency "
            f"({', '.join(sorted(_currencies))}). nable does not convert currencies, so "
            "grand_total_usd sums raw amounts across currencies and is NOT a true USD total. "
            "Read each provider's own currency under by_provider.<provider>.currency."
        )
    if len(_ranked_services) > 50:
        # grand_total_usd covers ALL services; the dict shows only the top 50.
        # Flag it so the model doesn't read the parts as not summing to the whole.
        result["grand_by_service_truncated"] = (
            f"Showing top 50 of {len(_ranked_services)} services by cost. "
            "grand_total_usd reflects all services."
        )

    # Subtle nudge after the first real cost query -- mention anomaly alerts + ticket creation
    # Only fires for free users with real spend data (not $0 accounts)
    if grand_total > 10:
        nudge = _srv._team_nudge(
            "To open Jira, Linear, or GitHub tickets for waste findings, upgrade to "
            "Pro:"
        , context="cost_summary")
        if nudge:
            result["_tip"] = nudge

    # Credits: if this AWS account is running on Activate credits, volunteer the
    # true burn so a near-$0 cash bill does not read as "free". Best-effort and
    # cached; nothing shows for a normal cash-paying account.
    aws_conn = targets.get("aws")
    if aws_conn is not None:
        ctx = await _srv._credit_context(aws_conn, account or "default")
        if ctx:
            result["_credit_context"] = ctx

    return result


@_srv.mcp.tool()
async def get_costs_by_service(
    service_filter: str | None = None,
    provider: str | None = None,
    category: str | None = None,
    start_date: str | None = None,
    end_date: str | None = None,
    account: str | None = None,
) -> dict:
    """
    Cost breakdown by service, optionally filtered to a keyword.

    Args:
        service_filter: Case-insensitive substring (e.g. "compute", "storage").
        provider: Specific provider. None = all.
        category: "cloud" or "saas". None = all.
        start_date: ISO date. Defaults to 30 days ago.
        end_date: ISO date. Defaults to today.
        account: Named AWS account from accounts.yaml.

    Examples:
        - "How much did compute cost us?"
        - "Show me all Datadog product costs"
        - "What did the staging account spend on EC2?"
    """
    sd, ed, bad, window_notes = _cost_window(start_date, end_date)
    if bad is None:
        bad = _bad_category(category)
    if bad is None:
        provider, bad = _provider_name(provider)
    if bad is not None:
        return bad

    if account:
        from ..accounts import get_boto3_session, resolve_named_account
        from ..connectors.aws import AWSConnector as _AWSConnector
        acct_cfg, acct_err = resolve_named_account(account)
        if acct_err:
            return acct_err
        # sts:AssumeRole for role_arn accounts; off the loop (see get_cost_summary).
        session = await _srv.asyncio.to_thread(get_boto3_session, acct_cfg)
        acct_connector = _AWSConnector(session=session)
        targets = {"aws": acct_connector} if await acct_connector.is_configured() else {}
    elif provider:
        pool = {provider: _srv._ALL_CONNECTORS[provider]} if provider in _srv._ALL_CONNECTORS else {}
        targets = await _srv._active(pool)
    elif category == "cloud":
        targets = await _srv._active(_srv.CLOUD_CONNECTORS)
    elif category == "saas":
        targets = await _srv._active(_srv.SAAS_CONNECTORS)
    else:
        targets = await _srv._active(_srv._ALL_CONNECTORS)
    if not targets:
        return await _not_connected(provider)

    combined: dict[str, dict[str, float]] = {}
    errors: dict[str, str] = {}
    read_status: dict[str, dict] = {}

    async def _one_svc(name: str, connector: _srv.Any):
        try:
            return name, await _srv._fetch_costs_cached(name, connector, sd, ed), None
        except Exception as exc:
            return name, None, str(exc)

    for name, summary, err in await _srv.asyncio.gather(*[_one_svc(n, c) for n, c in targets.items()]):
        read_status[name] = _read_status(summary, err)
        if err is not None:
            errors[name] = err
            continue
        for svc, amt in summary.by_service.items():
            if service_filter and service_filter.lower() not in svc.lower():
                continue
            if svc not in combined:
                combined[svc] = {}
            combined[svc][name] = combined[svc].get(name, 0.0) + amt

    ranked = sorted(
        [
            {
                "service": svc,
                "total_usd": round(sum(by_prov.values()), 4),
                "total_formatted": _srv._fmt_usd(sum(by_prov.values())),
                "by_provider": {k: round(v, 4) for k, v in by_prov.items()},
            }
            for svc, by_prov in combined.items()
        ],
        key=lambda x: -x["total_usd"],
    )

    # Same rule as get_cost_summary: an errored provider adds 0, so "every
    # provider failed" used to come back as total_usd 0 with the reason under
    # "errors", which reads as "spent nothing on this". A provider that was read
    # and sent back no rows is the same story, and get_cost_summary refuses it
    # too: two tools must not give two answers about one bill.
    ok = [n for n in targets if n not in errors]
    refusal = _unread_costs(targets, read_status)
    if refusal is not None:
        return refusal

    total_usd = round(sum(s["total_usd"] for s in ranked), 4)
    kept, omitted = _srv.fit_to_budget(ranked)
    result: dict[str, _srv.Any] = {
        "period": {"start": sd.isoformat(), "end": ed.isoformat()},
        "filter": service_filter,
        "services": kept,
        "total_usd": total_usd,
        **window_notes,
    }
    if account:
        result["account"] = acct_cfg.name
    if omitted:
        result["services_truncated"] = True
        result["hint"] = f"Showing top {len(kept)} of {len(ranked)} services by cost to stay within token budget. total_usd reflects all services."
    result.update(_no_rows_flags(read_status))
    if errors:
        result["errors"] = errors
        result.update(_partial(ok, errors))
    return result


@_srv.mcp.tool()
async def get_top_cost_drivers(
    limit: int = 10,
    provider: str | None = None,
    category: str | None = None,
    start_date: str | None = None,
    end_date: str | None = None,
    account: str | None = None,
) -> dict:
    """
    Return the top N most expensive services across all configured providers.

    Args:
        limit: Number of top services to return (default 10).
        provider: Specific provider. None = all.
        category: "cloud" or "saas". None = all.
        start_date: ISO date. Defaults to 30 days ago.
        end_date: ISO date. Defaults to today.
        account: Named AWS account from accounts.yaml.

    Examples:
        - "What are our biggest cost drivers this month?"
        - "Top 5 most expensive things in AWS"
        - "Top cost drivers in the staging account"
    """
    if limit < 1:
        return {"error": f"limit must be 1 or more (got {limit}).",
                "hint": "Pass the number of services to return, e.g. limit=10."}
    result = await _srv.get_costs_by_service(
        service_filter=None,
        provider=provider,
        category=category,
        start_date=start_date,
        end_date=end_date,
        account=account,
    )
    if "error" in result:
        return result

    grand = result.get("total_usd", 0.0)
    top = result["services"][:limit]
    for svc in top:
        svc["pct_of_total"] = round(svc["total_usd"] / grand * 100, 1) if grand else 0

    out = {
        "period": result["period"],
        "top_services": top,
        "grand_total_usd": grand,
        "grand_total_formatted": _srv._fmt_usd(grand),
    }
    # The labels get_costs_by_service put on this total travel with it. Dropping
    # them turned a partial read into a total with nothing saying a provider was
    # missing from it.
    for key in ("account", "period_note", "partial", "failed_providers", "partial_warning",
                "errors", "providers_with_no_rows", "no_rows_note", "services_truncated",
                "hint"):
        if key in result:
            out[key] = result[key]
    return out


@_srv.mcp.tool()
async def get_cost_trends(
    provider: str | None = None,
    category: str | None = None,
    days: int = 30,
    granularity: str = "DAILY",
) -> dict:
    """
    Spend over the last N days: one total per provider and per service for the
    whole window, not a day-by-day or month-by-month series. For a series use
    slice_costs with dimensions=["date"] and granularity "DAILY" or "MONTHLY".

    Args:
        provider: Specific provider. None = all.
        category: "cloud" or "saas". None = all.
        days: Look-back window in days ending today (default 30).
        granularity: "DAILY" or "MONTHLY", how providers that support it are
            queried. The totals are the same either way.

    Examples:
        - "How much did we spend on AWS in the last 90 days?"
        - "What did our SaaS tools cost over the last 2 weeks?"
    """
    if not 1 <= days <= _srv.MAX_LOOKBACK_DAYS:
        return {"error": (f"days must be between 1 and {_srv.MAX_LOOKBACK_DAYS} (got {days}): "
                          "the look-back window ending today.")}
    bad = _bad_category(category)
    if bad is None:
        granularity, bad = _granularity(granularity)
    if bad is None:
        provider, bad = _provider_name(provider)
    if bad is not None:
        return bad
    end = _srv.date.today()
    start = end - _srv.timedelta(days=days)

    # A named provider is that provider only. An unrecognised name used to leave
    # the pool at every provider, so the answer was everyone's spend.
    if provider:
        pool = {provider: _srv._ALL_CONNECTORS[provider]}
    else:
        pool = _srv.CLOUD_CONNECTORS if category == "cloud" else _srv.SAAS_CONNECTORS if category == "saas" else _srv._ALL_CONNECTORS

    targets = await _srv._active(pool)
    if not targets:
        return await _not_connected(provider)

    grand_total, by_provider, _ = await _srv._gather_costs(targets, start, end, granularity)

    # Mirrors get_cost_summary: errored providers contribute 0 to grand_total,
    # and a trend of all zeros reads as "spend fell to nothing".
    failed = {name: p.get("error") for name, p in by_provider.items()
              if isinstance(p, dict) and p.get("error")}
    ok = [name for name in by_provider if name not in failed]
    if failed and not ok:
        return _no_cost_data(failed)

    result = {
        "period": {"start": start.isoformat(), "end": end.isoformat(), "granularity": granularity},
        "grand_total_usd": round(grand_total, 4),
        "grand_total_formatted": _srv._fmt_usd(grand_total),
        "by_provider": by_provider,
        "note": ("Totals for the whole window. For a per-day or per-month series, call "
                 'slice_costs with dimensions=["date"] and granularity "DAILY" or "MONTHLY".'),
    }
    result.update(_no_rows_flags(by_provider))
    if failed:
        result.update(_partial(ok, failed))
    return result


@_srv.mcp.tool()
async def get_cost_summary_all_accounts(
    start_date: str | None = None,
    end_date: str | None = None,
    granularity: str = "MONTHLY",
) -> dict:
    """
    Fan out cost queries across ALL configured AWS accounts and return a combined
    view sorted by total spend. Shows each account's total and top services.

    Args:
        start_date: ISO date (YYYY-MM-DD). Defaults to 30 days ago.
        end_date: ISO date. Defaults to today.
        granularity: "DAILY" or "MONTHLY".

    Examples:
        - "Show costs across all my AWS accounts"
        - "What is each client account spending this month?"
        - "Compare spend across production and staging accounts"
    """
    from datetime import date, timedelta
    from ..accounts import list_accounts as _list_accounts, get_boto3_session
    from ..connectors.aws import AWSConnector

    sd = date.fromisoformat(start_date) if start_date else date.today() - timedelta(days=30)
    ed = date.fromisoformat(end_date) if end_date else date.today()

    accounts = _list_accounts()
    if not accounts:
        return {
            "error": (
                "No accounts configured. Run 'finops setup aws' to add one, "
                "or 'finops setup aws --org' to auto-discover from AWS Organizations."
            )
        }

    results = []
    grand_total = 0.0
    errors: dict[str, str] = {}

    for acct in accounts:
        try:
            # sts:AssumeRole per role_arn account; off the loop (see get_cost_summary).
            session = await _srv.asyncio.to_thread(get_boto3_session, acct)
            # Identity is what keeps this loop from serving account #1's spend
            # for every account: one connector per account, one cache entry each.
            connector = AWSConnector(
                session=session, identity=acct.account_id or acct.name)
            summary = await connector.get_costs(sd, ed, granularity=granularity)
            top_services = sorted(summary.by_service.items(), key=lambda x: -x[1])[:5]
            results.append({
                "account": acct.name,
                "account_id": acct.account_id or summary.by_account and list(summary.by_account.keys())[0] or "",
                "total_usd": round(summary.total_usd, 4),
                "total_formatted": _srv._fmt_usd(summary.total_usd),
                "top_services": [
                    {"service": s, "amount_usd": round(a, 4)} for s, a in top_services
                ],
            })
            grand_total += summary.total_usd
        except Exception as exc:
            errors[acct.name] = str(exc)

    # Every account failing is not a $0 estate. Same refusal as get_cost_summary.
    if errors and not results:
        return _no_cost_data(errors, noun="account")

    results.sort(key=lambda x: -x["total_usd"])
    for r in results:
        r["pct_of_total"] = round(r["total_usd"] / grand_total * 100, 1) if grand_total else 0

    out: dict = {
        "period": {"start": sd.isoformat(), "end": ed.isoformat()},
        "grand_total_usd": round(grand_total, 4),
        "grand_total_formatted": _srv._fmt_usd(grand_total),
        "account_count": len(results),
        "accounts": results,
    }
    if errors:
        out["errors"] = errors
        out.update(_partial([r["account"] for r in results], errors, noun="account"))
    return out


@_srv.mcp.tool()
async def get_saas_spend_summary(
    start_date: str | None = None,
    end_date: str | None = None,
) -> dict:
    """
    Dedicated summary of all SaaS tool spending (Datadog, Snowflake, GitHub, etc.).
    Useful for understanding your software vendor bill separate from cloud infrastructure.

    Examples:
        - "How much are we spending on SaaS tools?"
        - "What's our total software vendor spend?"
        - "Break down our SaaS costs by tool"
    Args:
        start_date: ISO date (YYYY-MM-DD). Defaults to 30 days ago.
        end_date: ISO date (YYYY-MM-DD). Defaults to today.

    """
    if not await _srv._active(_srv.SAAS_CONNECTORS):
        # A Snowflake question used to get get_cost_summary's cloud answer:
        # "call connect_aws", plus a hint that nable "can only show sample data".
        return {
            "error": "no_saas_connected",
            "message": (
                "No SaaS or data platform is connected, so no SaaS spend was read. "
                "Connect one from your terminal (the key is entered there, never in "
                "the chat): `finops setup snowflake`, `finops setup databricks`, "
                "`finops setup datadog`, or `finops setup` for the full list. Then "
                "restart your editor and ask again."),
            "note": f"No SaaS cost data was read. {_NOT_ZERO}",
        }
    result = await _srv.get_cost_summary(
        category="saas", start_date=start_date, end_date=end_date)
    if isinstance(result, dict):
        # get_cost_summary tags its answer as sample data when no CLOUD account
        # is connected. SaaS spend read from Snowflake or Datadog is real data.
        result.pop("_connect_hint", None)
    return result


@_srv.mcp.tool()
async def get_total_spend_all_sources(
    start_date: str | None = None,
    end_date: str | None = None,
) -> dict:
    """
    Grand total across ALL connected sources, cloud infrastructure + SaaS tools combined.
    The true "total technology spend" number.

    Examples:
        - "What is our total tech spend this month?"
        - "How much are we spending on everything combined?"
        - "Give me our full cloud + software cost picture"
    Args:
        start_date: ISO date (YYYY-MM-DD). Defaults to 30 days ago.
        end_date: ISO date (YYYY-MM-DD). Defaults to today.

    """
    sd, ed, bad, window_notes = _cost_window(start_date, end_date)
    if bad is not None:
        return bad

    targets = await _srv._active(_srv._ALL_CONNECTORS)
    if not targets:
        return {"error": _NOTHING_CONNECTED}

    grand_total, by_provider, grand_by_service = await _srv._gather_costs(targets, sd, ed)
    # A total is only a total if something was read: the same refusal and the
    # same partial label as get_cost_summary, so the two never disagree.
    refusal = _unread_costs(targets, by_provider)
    if refusal is not None:
        return refusal
    failed = {n: p.get("error") for n, p in by_provider.items()
              if isinstance(p, dict) and p.get("error")}
    ok = [n for n in by_provider if n not in failed]
    # Cross-provider tool: top_services already carries the ranked drivers, so cap the
    # per-provider service detail to keep the payload flat as providers scale.
    by_provider = _srv._cap_provider_service_detail(by_provider)

    cloud_total = sum(
        by_provider[p]["total_usd"]
        for p in _srv.CLOUD_CONNECTORS
        if p in by_provider and "total_usd" in by_provider[p]
    )
    saas_total = sum(
        by_provider[p]["total_usd"]
        for p in _srv.SAAS_CONNECTORS
        if p in by_provider and "total_usd" in by_provider[p]
    )

    result = {
        "period": {"start": sd.isoformat(), "end": ed.isoformat()},
        "grand_total_usd": round(grand_total, 4),
        "grand_total_formatted": _srv._fmt_usd(grand_total),
        "cloud_total_usd": round(cloud_total, 4),
        "cloud_total_formatted": _srv._fmt_usd(cloud_total),
        "saas_total_usd": round(saas_total, 4),
        "saas_total_formatted": _srv._fmt_usd(saas_total),
        "cloud_pct": round(cloud_total / grand_total * 100, 1) if grand_total else 0,
        "saas_pct": round(saas_total / grand_total * 100, 1) if grand_total else 0,
        "by_provider": by_provider,
        "top_services": [
            {"service": k, "amount_usd": round(v, 4), "formatted": _srv._fmt_usd(v)}
            for k, v in sorted(grand_by_service.items(), key=lambda x: -x[1])[:10]
        ],
        **window_notes,
    }
    result.update(_no_rows_flags(by_provider))
    if failed:
        result.update(_partial(ok, failed))
    return result


@_srv.mcp.tool()
def get_cost_history(
    provider: str,
    service: str,
    account_id: str,
    days: int = 30,
) -> dict:
    """
    Return historical daily cost data for a specific provider + service.
    Used for trend analysis and understanding anomaly context.

    Args:
        provider: e.g. "aws"
        service: e.g. "Amazon EC2"
        account_id: The account/subscription ID
        days: Look-back window in days (default 30)

    Examples:
        - "Show me 30 days of history for AWS EC2"
        - "What did Datadog cost each day this month?"
    """
    from ..storage.snapshots import get_history

    rows = get_history(provider, service, account_id, days=days)
    if not rows:
        return {
            "data": [],
            "message": "No history found. Ensure daily snapshots are running.",
        }

    amounts = [r["amount_usd"] for r in rows]
    import statistics
    return {
        "provider": provider,
        "service": service,
        "account_id": account_id,
        "days_of_data": len(rows),
        "mean_usd": round(statistics.mean(amounts), 4) if amounts else 0,
        "max_usd": round(max(amounts), 4) if amounts else 0,
        "min_usd": round(min(amounts), 4) if amounts else 0,
        "data": [
            {"date": r["snapshot_date"], "amount_usd": round(r["amount_usd"], 4)}
            for r in rows
        ],
    }


@_srv.mcp.tool()
def get_effective_rate_profile() -> dict:
    """
    Auto-detect the account's effective private rates by comparing actual
    billed amounts against public on-demand prices.

    Captures EDP discounts, MOSA/negotiated rates, and private pricing
    automatically from Cost Explorer or CUR, no manual input needed.

    Used internally by the commitment optimizer and PR cost estimator.
    Useful for understanding how large your negotiated discount actually is.

    Examples:
        - "What's our effective AWS discount?"
        - "Do we have private pricing on AWS?"
        - "How does our actual rate compare to on-demand list prices?"
    """
    try:
        from ..recommendations.rate_detector import detect_effective_rates
        profile = detect_effective_rates()
        result: dict = {
            "source": profile.source,
            "confidence": profile.confidence,
            "has_private_pricing": profile.has_private_pricing,
            "overall_discount_pct": round(profile.overall_discount_pct * 100, 1),
            "note": (
                f"Your effective rate is {profile.overall_discount_pct*100:.1f}% below public "
                f"on-demand prices (detected from {profile.source}, confidence: {profile.confidence})."
            ) if profile.has_private_pricing else (
                "No significant private pricing detected. Public on-demand rates apply."
            ),
        }
        if profile.per_service_discount:
            top = sorted(profile.per_service_discount.items(), key=lambda x: x[1], reverse=True)[:8]
            result["top_service_discounts"] = [
                {"service": k, "discount_pct": round(v * 100, 1)} for k, v in top
            ]
        result["metadata"] = profile.metadata
        return result
    except Exception as e:
        return {"error": str(e)}


@_srv.mcp.tool()
async def get_workload_costs(
    namespace: str | None = None,
    kind: str | None = None,
    sort_by: str = "cost",
    context: str | None = None,
    limit: int = 50,
) -> dict:
    """
    Detailed Kubernetes workload cost breakdown with efficiency grades.
    Supports filtering by namespace and workload kind, sorting by cost or waste.

    Args:
        namespace: Filter to a specific namespace (e.g. "production")
        kind:      Filter by workload type: Deployment, StatefulSet, DaemonSet, Job
        sort_by:   "cost" (default) | "waste" | "efficiency" (worst first)
        context:   Kubeconfig context (default: current context)
        limit:     Max workloads returned (default 50)

    Each workload includes: cost, waste, CPU/memory requests vs actual usage,
    efficiency grade (A-F), and pod labels for attribution.

    Examples:
        - "Show me all workload costs in the production namespace"
        - "Which Deployments are wasting the most money?"
        - "Show me StatefulSet costs sorted by waste"
        - "What are the least efficient workloads in the cluster?"
        - "List all DaemonSet costs"
        - "Show me every workload cost sorted by efficiency"
    """
    try:
        from ..connectors.kubernetes import KubernetesConnector
    except ImportError:
        return {"error": "kubernetes package not installed. Run: pip install finops-mcp[kubernetes]"}

    if sort_by not in ("cost", "waste", "efficiency"):
        return {"error": "sort_by must be 'cost', 'waste', or 'efficiency'"}

    try:
        connector = KubernetesConnector()
        if not await connector.is_configured():
            return {"error": "No kubeconfig found. Set KUBECONFIG or ensure ~/.kube/config exists."}

        # analyze_cluster lists nodes, pods and metrics from the Kubernetes API.
        report = await _srv.asyncio.to_thread(connector.analyze_cluster, context)
        result = connector.get_workload_breakdown(
            report,
            namespace=namespace,
            kind=kind,
            sort_by=sort_by,
            limit=limit,
        )

        total_waste = sum(w.get("wasted_usd", 0) for w in result.get("workloads", []))
        result["summary"] = (
            f"{result['filtered_workloads']} workload(s) in cluster '{report.cluster}' "
            f"(filtered from {result['total_workloads']} total), "
            f"sorted by {sort_by}. "
            f"Estimated waste in view: ${total_waste:,.0f}/mo."
        )

        return result
    except Exception as e:
        _srv.log.exception("Workload cost breakdown failed")
        return {"error": str(e)}


@_srv.mcp.tool()
def get_top_spending_accounts(limit: int = 10, days_back: int = 30) -> dict:
    """
    Show the highest-spending AWS accounts in the organization.
    Requires a Pro plan (org_reports).

    Args:
        limit: Number of top accounts to return (default 10)
        days_back: Look-back period in days (default 30)

    Examples:
        - "Which 5 accounts are spending the most?"
        - "Show top spending accounts this month"
        - "Which teams are the biggest AWS spenders?"
    """
    if err := _srv.require_pro("org_reports"):
        return err
    try:
        from ..connectors.aws_org import top_spending_accounts
        return {**top_spending_accounts(limit=limit, days_back=days_back), "days_back": days_back}
    except Exception as e:
        return {"error": str(e)}


@_srv.mcp.tool()
def get_storage_info() -> dict:
    """
    Show the current storage backend (SQLite local or Postgres shared).
    Helps teams understand whether they're in single-engineer or shared mode.

    Examples:
        - "What database is nable using?"
        - "Are we in shared mode?"
        - "Show storage configuration"
    """
    try:
        from ..storage.db import storage_mode
        info = storage_mode()
        if info["mode"] == "sqlite":
            info["upgrade_note"] = (
                "To share data across your team, set DATABASE_URL=postgresql://user:pass@host/finops "
                "in your environment. All engineers with this URL will share one database."
            )
        else:
            info["note"] = "Running in shared Postgres mode. All team members with DATABASE_URL access the same data."
        return info
    except Exception as e:
        return {"error": str(e)}


@_srv.mcp.tool()
async def get_credit_status(months: int = 6) -> dict:
    """
    Track AWS promotional-credit (Activate) burn-down and detect the moment
    billing flips from credits to cash, the cliff where an early startup first
    feels cost pain. AWS sends no native alert for this.

    Reads Cost Explorer's RECORD_TYPE (Charge type) to separate gross usage,
    credits applied, and net cash per month. No CUR/Athena setup needed. AWS has
    no API for the remaining Activate balance, so runway is inferred from the
    observed monthly credit-consumption trend, not a stated balance.

    Args:
        months: Months of history to analyze (default 6).

    Examples:
        - "Are my AWS credits about to run out?"
        - "When do my credits flip to cash?"
        - "How much of my bill is still covered by credits?"
    """
    from ..demo_data import is_demo, get_demo_response
    if is_demo():
        return get_demo_response("get_credit_status") or {}
    try:
        from ..connectors.credit_tracking import get_credit_status as _gcs
        return await _srv.asyncio.to_thread(_gcs, months)
    except Exception as e:
        return {"error": str(e)}


@_srv.mcp.tool()
async def benchmark_costs(
    account_id: str | None = None,
    vertical: str = "default",
    days: int = 30,
) -> dict:
    """
    Compare this account's spend profile against anonymised peer group medians.

    Shows where you're above or below the median for companies in your industry
    vertical across metrics like: EC2%, RDS%, savings plan coverage, idle
    resource %, LLM spend %, data transfer %, and rightsizing opportunity %.

    Args:
        account_id: AWS account ID to analyse. Auto-discovered from the connected
                    AWS account when omitted.
        vertical:   industry peer group, saas, ecommerce, fintech, media, ai_ml, default
        days:       lookback period for metric calculation

    Returns per-metric comparisons with assessments (better/similar/worse) and insights.
    Examples:
        - "How does our cloud spend compare to similar companies?"
        - "Benchmark our costs"

    """
    account_id = await _srv._resolve_account_id(account_id)
    if not account_id:
        return {"error": "No account_id provided and none could be auto-discovered.",
                "hint": "Connect AWS with `finops setup aws`, or pass account_id explicitly."}
    try:
        from ..analytics.benchmarks import compare
        return compare(account_id=account_id, vertical=vertical, days=days)
    except Exception as e:
        return {"error": str(e)}


@_srv.mcp.tool()
def estimate_terraform_cost(
    plan_json: str | None = None,
    plan_file: str | None = None,
    tf_dir: str | None = None,
) -> dict:
    """
    Estimate the monthly AWS cost change from a Terraform plan BEFORE applying it.
    Changes nothing. It is not marked read-only only because tf_dir runs
    `terraform plan` there, which executes that directory's provider plugins.

    Provide one of:
      - plan_json: raw JSON string from `terraform show -json plan.tfplan`
      - plan_file: path to a saved plan JSON file
      - tf_dir:    directory to run `terraform plan` in automatically

    Returns a cost delta breakdown per resource with adds, changes, and removes.
    Prices: AWS on-demand us-east-1. Supports EC2, RDS, Aurora, ElastiCache,
    EKS, NAT Gateways, ALB/NLB, ECS Fargate, Lambda, EBS, OpenSearch, MSK, Redshift.
    Args:
        plan_json: Terraform plan JSON string (`terraform show -json`).
        plan_file: Path to a terraform plan JSON file.
        tf_dir: Terraform directory to plan and price.

    Examples:
        - "What will this terraform plan cost?"
        - "Price the plan in ./infra"

    """
    try:
        from ..connectors.terraform_estimate import estimate_plan, estimate_from_file, estimate_from_dir
        import json as _json

        if plan_json:
            data = _json.loads(plan_json)
            result = estimate_plan(data)
        elif plan_file:
            safe_file = _srv._resolve_safe_path(plan_file, must_exist=True)
            if isinstance(safe_file, dict):
                return safe_file
            result = estimate_from_file(safe_file)
        elif tf_dir:
            safe_dir = _srv._resolve_safe_path(tf_dir, must_exist=True)
            if isinstance(safe_dir, dict):
                return safe_dir
            result = estimate_from_dir(safe_dir)
        else:
            return {
                "error": "Provide plan_json, plan_file, or tf_dir.",
                "usage": (
                    "Run: terraform plan -out=plan.tfplan && "
                    "terraform show -json plan.tfplan > plan.json, "
                    "then pass the file path as plan_file."
                ),
            }

        return result
    except Exception as e:
        return {"error": str(e)}


def _terraform_plan_from_arg(value: object) -> dict:
    """The plan a caller passed as terraform_plan_json, as a dict.

    Clients do not agree on how to send JSON in a string argument. Some pass the
    text, some parse it first and send the object, and some send the text encoded
    a second time. All three are the same plan, so all three are read. Anything
    that is not a JSON object in the end is refused in words a caller can act on.
    """
    import json as _json

    plan = value
    for _ in range(2):  # the text, or the text encoded once more
        if not isinstance(plan, str):
            break
        try:
            plan = _json.loads(plan)
        except ValueError as exc:
            raise ValueError(f"terraform_plan_json is not valid JSON ({exc})") from None
    if not isinstance(plan, dict):
        kind = "text" if isinstance(plan, str) else type(plan).__name__
        raise ValueError(
            "terraform_plan_json must be a JSON object, the output of "
            f"`terraform show -json <planfile>`; got {kind}")
    return plan


@_srv.mcp.tool()
def estimate_change_cost(
    terraform_plan_json: str | dict | None = None,
    terraform_plan_file: str | None = None,
    tf_dir: str | None = None,
    helm_diff: str | None = None,
    monthly_delta_usd: float | None = None,
    budget_name: str = "",
) -> dict:
    """Cost preflight for a proposed change: what it costs and whether it fits budget.

    Agent-native. Call this BEFORE applying an infrastructure change to get a machine
    verdict (ok / warn / over_budget / no_budget) plus the monthly and annual cost
    delta and the budget headroom. It estimates and checks, it never applies anything.
    Changes nothing. It is not marked read-only only because tf_dir runs
    `terraform plan` there, which executes that directory's provider plugins.

    Describe the change one of these ways:
      - terraform_plan_json / terraform_plan_file / tf_dir : a Terraform plan
      - helm_diff : output of `helm diff upgrade` or a values.yaml diff
      - monthly_delta_usd : a known monthly cost delta (escape hatch for any change the
        estimators don't parse, e.g. "launch a db.r6g.4xlarge")

    budget_name selects which budget to check against; default is the first active
    budget. With no budget configured the verdict is "no_budget" and the cost delta is
    still returned.

    Good triggers: "will this fit my budget", "what will this terraform/helm change cost
    before I apply it", "cost preflight", "can the agent afford this change".
    Args:
        terraform_plan_json: Terraform plan JSON to price, as text or as the object.
        terraform_plan_file: Path to a terraform plan JSON file.
        tf_dir: Terraform directory to plan and price.
        helm_diff: Helm diff text to price instead of terraform.
        monthly_delta_usd: Known monthly delta, when you already have the number.
        budget_name: Budget to check the delta against.

    Examples:
        - "What would this change cost per month?"
        - "Preflight the cost of this terraform plan"

    """
    from ..preflight import evaluate_preflight

    # 1. Resolve the monthly cost delta + a short breakdown from whichever input is given.
    change_kind: str | None = None
    breakdown: list = []
    delta: float | None = None
    try:
        if terraform_plan_json or terraform_plan_file or tf_dir:
            from ..connectors.terraform_estimate import (
                estimate_plan, estimate_from_file, estimate_from_dir)
            if terraform_plan_json:
                est = estimate_plan(_terraform_plan_from_arg(terraform_plan_json))
            elif terraform_plan_file:
                safe = _srv._resolve_safe_path(terraform_plan_file, must_exist=True)
                if isinstance(safe, dict):
                    return safe
                est = estimate_from_file(safe)
            else:
                safe = _srv._resolve_safe_path(tf_dir, must_exist=True)
                if isinstance(safe, dict):
                    return safe
                est = estimate_from_dir(safe)
            if isinstance(est, dict) and est.get("error"):
                return est
            # The budget verdict judges at a figure a price book can raise,
            # never lower (terraform_estimate.estimate_plan).
            delta = float(est.get("gate_monthly_delta_usd", est.get("monthly_delta_usd", 0.0))
                          or 0.0)
            breakdown = (est.get("lines") or [])[:20]
            change_kind = "terraform"
        elif helm_diff:
            from ..connectors.helm import estimate_helm_diff
            d = estimate_helm_diff(diff_text=helm_diff)
            delta = float(d.delta_monthly_usd)
            breakdown = list(d.changes)
            change_kind = "helm"
        elif monthly_delta_usd is not None:
            delta = float(monthly_delta_usd)
            change_kind = "manual"
        else:
            return {"error": "Describe the change: pass terraform_plan_json / "
                             "terraform_plan_file / tf_dir, helm_diff, or monthly_delta_usd."}
    except Exception as e:
        return {"error": f"Could not estimate the change cost: {e}",
                "hint": ("terraform_plan_json must be the JSON from `terraform show -json "
                         "<planfile>` (run `terraform plan -out=tf.plan` first). Or pass "
                         "tf_dir and nable runs the plan itself.")}

    # 2. Budget to check against (first active, or by name). Best-effort: no DB / no
    #    budgets configured falls through to a "no_budget" verdict, never an error.
    budget_for_eval = None
    budget_unread = None
    run_rate_read: dict = {}
    alert_pct = 80.0
    try:
        from ..budget.enforcer import list_budgets, check_budget
        budgets = list_budgets(active_only=True) or []
        chosen = None
        if budget_name:
            chosen = next((b for b in budgets if b.get("name") == budget_name), None)
        chosen = chosen or (budgets[0] if budgets else None)
        if chosen:
            alert_pct = float(chosen.get("alert_at_pct", 80.0) or 80.0)
            status = check_budget(chosen)
            if status.get("status") == "no_data":
                # No cost rows this period: a $0 run-rate is nothing read,
                # not room in the budget.
                budget_unread = status.get("name", chosen.get("name", ""))
            else:
                budget_for_eval = {
                    "name": status.get("name", chosen.get("name", "")),
                    "limit_usd": status.get("limit", chosen.get("limit_usd", 0)),
                    "run_rate_usd": status.get("run_rate_monthly", 0.0),
                }
                run_rate_read = {k: status.get(k) for k in
                                 ("run_rate_basis", "days_with_cost_data", "spend_through")}
    except Exception:
        budget_for_eval = None

    # 3. Verdict.
    result = evaluate_preflight(delta, budget=budget_for_eval, alert_pct=alert_pct)
    if budget_unread:
        note = (f"Not checked against the '{budget_unread}' budget: it has no cost data "
                "for this period yet, and that is not $0 spent.")
        for said in ("No budget configured to check it against.", "No budget configured."):
            result["reason"] = result["reason"].replace(said, note)
        result["budget_not_checked"] = budget_unread
    if isinstance(result.get("budget"), dict) and run_rate_read.get("run_rate_basis"):
        # What the run rate the change is added to was read from, so a verdict
        # resting on one day of billing says so.
        result["budget"].update(run_rate_read)
        days, through = run_rate_read.get("days_with_cost_data"), run_rate_read.get("spend_through")
        if run_rate_read["run_rate_basis"] == "days_with_cost_data" and through:
            result["budget"]["run_rate_note"] = (
                f"The current run rate is this period's spend over the {days} day(s) "
                f"that have cost data, through {through}, scaled to the whole period.")
        else:
            result["budget"]["run_rate_note"] = (
                "The current run rate is this period's spend over the calendar days "
                "gone by, scaled to the whole period.")
    result["change_kind"] = change_kind
    if breakdown:
        result["breakdown"] = breakdown
    result["summary"] = result["reason"]
    return result


@_srv.mcp.tool()
def set_business_metrics(
    arr_usd: float | None = None,
    mrr_usd: float | None = None,
    mau: int | None = None,
    dau: int | None = None,
    paying_customers: int | None = None,
    api_calls_monthly: int | None = None,
    employees: int | None = None,
    custom_metrics: dict | None = None,
    notes: str | None = None,
    metric_date: str | None = None,
    cash_on_hand_usd: float | None = None,
    last_raise_amount_usd: float | None = None,
    last_raise_date: str | None = None,
    monthly_opex_usd: float | None = None,
) -> dict:
    """
    Store your business metrics so nable can connect cloud costs to business outcomes.

    Call this once a month (or whenever metrics change) and nable will track trends
    over time and answer "so what?" when your cloud spend changes.

    Args:
        arr_usd:            Annual Recurring Revenue in USD (e.g. 1_200_000 for $1.2M ARR)
        mrr_usd:            Monthly Recurring Revenue in USD. Use this OR arr_usd, not both.
        mau:                Monthly Active Users
        dau:                Daily Active Users
        paying_customers:   Number of paying customers / accounts
        api_calls_monthly:  Your product's API calls per month (not cloud API calls)
        employees:          Total headcount
        custom_metrics:     Any other metric as a dict, e.g. {"free_signups": 4200, "nps": 42}
        notes:              Free-text context, e.g. "Post Series A, hired 8 engineers"
        metric_date:        Date these metrics apply to (YYYY-MM-DD). Defaults to today.
        cash_on_hand_usd:   Cash in the bank, in USD. Powers runway in get_unit_economics().
        last_raise_amount_usd: Size of your last round, in USD.
        last_raise_date:    Date of your last round (YYYY-MM-DD).
        monthly_opex_usd:   Total monthly burn including payroll, in USD. Without this,
                            runway is reported as "infra runway" (excludes payroll);
                            with it, nable reports true company runway.

    Calling this repeatedly for the same date MERGES: fields you omit keep their
    prior value, so you can set revenue one call and cash the next.

    Examples:
        - "Set our MRR to $45,000 and MAU to 1,200"
        - "Update business metrics: ARR $2.4M, 340 paying customers, 8,200 MAU"
        - "Set cash on hand to $2.4M and monthly opex to $210k"
    """

    # Validation: reject nonsensical values loudly instead of storing them.
    for name, val in (
        ("cash_on_hand_usd", cash_on_hand_usd),
        ("last_raise_amount_usd", last_raise_amount_usd),
        ("monthly_opex_usd", monthly_opex_usd),
    ):
        if val is not None and val < 0:
            return {"error": f"{name} cannot be negative (got {val})."}
    for name, val in (("metric_date", metric_date), ("last_raise_date", last_raise_date)):
        if val is not None:
            try:
                _srv.date.fromisoformat(val)
            except ValueError:
                return {"error": f"{name} must be YYYY-MM-DD (got {val!r})."}

    from ..connectors.business_metrics import save_metrics

    date_str = metric_date or _srv.date.today().isoformat()
    result = save_metrics(
        metric_date=date_str,
        arr_usd=arr_usd,
        mrr_usd=mrr_usd,
        mau=mau,
        dau=dau,
        paying_customers=paying_customers,
        api_calls_monthly=api_calls_monthly,
        employees=employees,
        custom_metrics=custom_metrics,
        notes=notes,
        cash_on_hand_usd=cash_on_hand_usd,
        last_raise_amount_usd=last_raise_amount_usd,
        last_raise_date=last_raise_date,
        monthly_opex_usd=monthly_opex_usd,
    )

    stored = {k: v for k, v in {
        "arr_usd": arr_usd, "mrr_usd": mrr_usd, "mau": mau, "dau": dau,
        "paying_customers": paying_customers, "api_calls_monthly": api_calls_monthly,
        "employees": employees, "custom_metrics": custom_metrics,
        "cash_on_hand_usd": cash_on_hand_usd, "last_raise_amount_usd": last_raise_amount_usd,
        "last_raise_date": last_raise_date, "monthly_opex_usd": monthly_opex_usd,
    }.items() if v is not None}

    return {
        **result,
        "stored": stored,
        "tip": (
            "Call get_unit_economics() to see hosting cost as % of MRR, cost per user, "
            "cost per customer, and more. Call explain_cost_change() to understand what "
            "recent cost movements mean for the business."
        ),
    }


@_srv.mcp.tool()
async def get_business_metrics(history_days: int = 90) -> dict:
    """
    Return stored business metrics and trend over time.

    Args:
        history_days: How many days of history to return (default 90).

    Examples:
        - "Show our business metrics"
        - "What business metrics do we have on file?"
        - "Show MRR and MAU history for the last 6 months"
    """

    from ..connectors.business_metrics import resolve_business_metrics, get_metrics_history

    latest = await resolve_business_metrics()
    history = get_metrics_history(days=history_days)

    if not latest or latest.get("_source") == "none":
        return {
            "metrics": None,
            "message": (
                "No business metrics stored yet. "
                "Use set_business_metrics() to record MRR, MAU, paying customers, etc., "
                "or connect Stripe (STRIPE_SECRET_KEY) and nable pulls MRR and paying "
                "customers automatically. Once set, nable connects your cloud costs to "
                "business outcomes."
            ),
        }

    out = {
        "latest": latest,
        "history": history,
        "history_days": history_days,
        "tip": "Call get_unit_economics() to see cost per customer, hosting as % of MRR, and more.",
    }
    if latest.get("_source") in ("stripe", "stored+stripe"):
        out["metrics_source"] = (
            f"MRR and paying customers pulled live from Stripe "
            f"(as of {latest.get('_stripe_as_of')})."
        )
    return out


@_srv.mcp.tool()
async def get_unit_economics(period_days: int = 30) -> dict:
    """
    Connect your total cloud and SaaS spend to business metrics.

    Shows hosting cost as % of MRR/ARR, cost per customer, cost per MAU,
    cost per API call, and other ratios your finance team and investors care about.

    Requires business metrics to be set with set_business_metrics() first.

    Args:
        period_days: Cost window to use for the calculation (default 30 days).

    Examples:
        - "What are our unit economics?"
        - "What's our hosting cost as a percentage of MRR?"
        - "How much does it cost us per customer per month?"
        - "What's our cost per API call?"
        - "Show me our infrastructure unit economics"
    """

    from ..connectors.business_metrics import (
        resolve_business_metrics, compute_unit_economics, compute_runway,
    )

    metrics = await resolve_business_metrics()
    if not (
        metrics.get("mrr_usd") or metrics.get("arr_usd")
        or metrics.get("paying_customers") or metrics.get("mau")
        or metrics.get("employees")
    ):
        return {
            "error": "No business metrics on file.",
            "fix": (
                "Run set_business_metrics(mrr_usd=..., mau=..., paying_customers=...), "
                "or connect Stripe (STRIPE_SECRET_KEY) and nable will pull MRR and "
                "paying customers automatically. Then it connects cost to business outcomes."
            ),
        }

    start = _srv.date.today() - _srv.timedelta(days=period_days)
    end = _srv.date.today()

    active = await _srv._active()
    total_cost, by_provider, by_service = await _srv._gather_costs(active, start, end)
    # Unit economics over a cost nobody read is "$0.00 per customer" and "0% of
    # MRR (healthy)": refuse instead, and say what was not read.
    if (unread := _unread_costs(active, by_provider)) is not None:
        return unread

    econ = compute_unit_economics(total_cost, metrics)

    # Normalize the period cost to a monthly burn for the runway calc.
    infra_monthly_burn = total_cost * (30.0 / period_days) if period_days else total_cost
    runway = compute_runway(
        cash_on_hand_usd=metrics.get("cash_on_hand_usd"),
        infra_monthly_burn_usd=infra_monthly_burn,
        monthly_opex_usd=metrics.get("monthly_opex_usd"),
        mrr_usd=metrics.get("mrr_usd") or (metrics.get("arr_usd", 0) / 12 if metrics.get("arr_usd") else None),
    )

    top_services = sorted(by_service.items(), key=lambda x: -x[1])[:5]

    out = {
        "period": f"{start} to {end} ({period_days} days)",
        "total_infrastructure_cost": _srv._fmt_usd(total_cost),
        "unit_economics": econ,
        "runway": runway,
        "by_provider": {k: _srv._fmt_usd(v.get("total_usd", 0)) for k, v in by_provider.items()},
        "top_cost_drivers": [{"service": s, "cost": _srv._fmt_usd(a)} for s, a in top_services],
        "metrics_as_of": metrics.get("metric_date"),
        "tip": (
            "Call explain_cost_change() to understand what recent cost movements "
            "mean for the business in plain English."
        ),
    }
    _failed = {n: p.get("error") for n, p in by_provider.items()
               if isinstance(p, dict) and p.get("error")}
    if _failed:
        out.update(_partial([n for n in by_provider if n not in _failed], _failed))
    if metrics.get("_source") in ("stripe", "stored+stripe"):
        out["metrics_source"] = (
            f"MRR and paying customers pulled live from Stripe "
            f"(as of {metrics.get('_stripe_as_of')}). "
            f"Override anytime with set_business_metrics()."
        )
        if metrics.get("_stripe_caveats"):
            out["metrics_caveats"] = metrics["_stripe_caveats"]
    return out


async def _timing_series(active: dict, start, end) -> tuple[dict[str, dict[str, float]], list[str]]:
    """Daily series for the billing-timing read: ({label: {day: usd}}, unread).

    Per provider, best source first:
      1. stored daily snapshots, one series per service, when they cover the span
      2. the connector's get_daily_totals, one series for the whole provider
    A provider with neither is returned in `unread` and its change is reported
    as billed. Never raises: a timing read that fails must not cost the caller
    the comparison itself.
    """
    from sqlalchemy import and_, func, select
    from ..storage.db import cost_snapshots, get_engine

    span_days = max(1, (end - start).days)
    series: dict[str, dict[str, float]] = {}
    covered: set[str] = set()
    try:
        cs = cost_snapshots
        with get_engine().connect() as conn:
            rows = conn.execute(
                select(cs.c.provider, cs.c.service, cs.c.snapshot_date, func.sum(cs.c.amount_usd))
                .where(and_(cs.c.snapshot_date >= start.isoformat(),
                            cs.c.snapshot_date < end.isoformat(),
                            cs.c.granularity == "DAILY",
                            cs.c.provider.in_(list(active))))
                .group_by(cs.c.provider, cs.c.service, cs.c.snapshot_date)
            ).fetchall()
        days_by_provider: dict[str, set[str]] = {}
        for prov, _svc, day, _amt in rows:
            days_by_provider.setdefault(prov, set()).add(day)
        covered = {p for p, d in days_by_provider.items() if len(d) >= 0.8 * span_days}
        for prov, svc, day, amt in rows:
            if prov not in covered:
                continue
            key = f"{prov}: {svc}"
            if key not in series:
                # A service that bills on one day a month has rows on that day
                # only. The days it is absent are zero, not missing.
                series[key] = {d: 0.0 for d in days_by_provider[prov]}
            series[key][day] = float(amt or 0.0)
    except Exception as exc:  # noqa: BLE001 - snapshots are optional
        _srv.log.debug("billing timing: snapshot read failed: %s", exc)
        series, covered = {}, set()

    unread: list[str] = []

    async def _totals(name: str, connector):
        if connector is None or not hasattr(connector, "get_daily_totals"):
            return name, None
        try:
            return name, await connector.get_daily_totals(start, end)
        except Exception as exc:  # noqa: BLE001
            _srv.log.debug("billing timing: daily totals failed for %s: %s", name, exc)
            return name, None

    # Callers hand over the connector map. Given names alone there is no
    # connector to ask, so those providers are unread, which is the documented
    # answer; raising here would cost the caller the comparison itself.
    pairs = active.items() if isinstance(active, dict) else [(n, None) for n in active]
    pending = [(n, c) for n, c in pairs if n not in covered]
    for name, daily in await _srv.asyncio.gather(*[_totals(n, c) for n, c in pending]):
        if not daily:
            unread.append(name)
            continue
        series[f"{name}: all services"] = {r["date"]: float(r["total"]) for r in daily}
    return series, unread


@_srv.mcp.tool()
async def explain_cost_change(
    compare_days: int = 30,
) -> dict:
    """
    Explain what recent cost changes actually mean for the business.

    Compares this period to the previous period across all providers, then
    connects the change to your business metrics to answer: is this spend
    increase growth-driven and healthy, or is it pure cost inflation?

    A charge that posts on a schedule (support, a subscription, a commitment's
    recurring fee) can land twice in one window and once in the other. That is
    reported as billing timing and taken out before any verdict is drawn.

    Without business metrics on file it still answers: the services that
    moved the bill, ranked, and the net change (what explain_recent_cost_drivers
    returns), with `business_context.available` false. Record metrics with
    set_business_metrics() to get the growth-or-inflation verdict as well.

    Args:
        compare_days: Length of each comparison window in days (default 30).
                      Uses this period vs the same-length period immediately before.

    Examples:
        - "Explain our cost changes this month"
        - "Is our infrastructure spend healthy given our growth?"
        - "Why did our bill go up and does it matter?"
        - "What do the cost changes mean for our gross margin?"
        - "Are we scaling efficiently?"
    """

    from ..connectors.business_metrics import (
        get_latest_metrics, get_metrics_history,
        compute_unit_economics, explain_cost_change as _explain,
    )

    history = get_metrics_history(days=compare_days * 3)
    latest = get_latest_metrics(n=1)

    if not latest:
        # "No business metrics on file." was the whole answer, to the question
        # this tool is the front door for: why did the bill move. The services
        # that moved it need no business metrics, so answer with those and say
        # what the metrics would add.
        answer = await explain_recent_cost_drivers(days=compare_days)
        if isinstance(answer, dict):
            answer["business_context"] = {
                "available": False,
                "note": (
                    "No business metrics on file, so this says which services "
                    "moved the bill and by how much, not whether the change is "
                    "growth or cost inflation."),
                "to_add": (
                    "Record MRR, MAU or paying customers with "
                    "set_business_metrics() and this answer also relates the "
                    "change to them."),
            }
        return answer

    today = _srv.date.today()
    period_end = today
    period_start = today - _srv.timedelta(days=compare_days)
    prev_end = period_start - _srv.timedelta(days=1)
    prev_start = prev_end - _srv.timedelta(days=compare_days)

    active = await _srv._active()
    cost_now, prov_now, by_service_now = await _srv._gather_costs(active, period_start, period_end)
    if (unread := _unread_costs(active, prov_now)) is not None:
        # "Costs went down $0.00 (unknown %)" was the answer when nothing was read.
        return unread
    cost_before, prov_before, by_service_before = await _srv._gather_costs(
        active, prev_start, prev_end)
    prior_unread = _unread_costs(active, prov_before)

    # Use latest metrics for "now" and the oldest available for "before"
    metrics_now = latest[0]
    metrics_before = history[0] if len(history) > 1 else latest[0]
    enough_history = len(history) > 1

    # Billing timing. Read the daily shape of both windows, plus enough history
    # before them for a monthly charge to show twice, and restate the comparison
    # with scheduled charges spread over the days they cover.
    from .. import billing_timing as _bt
    timing = None
    if prior_unread is None:
        _series, _unread = await _timing_series(
            active, prev_start - _srv.timedelta(days=_bt.LOOKBACK_PAD_DAYS), period_end)
        timing = _bt.analyze(_series, period_start, period_end, prev_start, prev_end,
                             unchecked=_unread)

    explanation = _explain(
        cost_now=cost_now,
        cost_before=cost_before,
        metrics_now=metrics_now,
        metrics_before=metrics_before,
        period_label=f"{period_start} to {period_end} vs {prev_start} to {prev_end}",
        timing=timing,
    )

    # Cost-driver attribution: which services moved the bill, ranked by absolute
    # change. This is the "what specifically changed" the unit-economics engine
    # does not compute. Pure data, no LLM call.
    services = set(by_service_now) | set(by_service_before)
    deltas = []
    for svc in services:
        now_v = by_service_now.get(svc, 0.0)
        prev_v = by_service_before.get(svc, 0.0)
        change = now_v - prev_v
        if abs(change) >= 0.01:
            deltas.append({
                "service": svc,
                "before": round(prev_v, 2),
                "now": round(now_v, 2),
                "change_usd": round(change, 2),
                "direction": "up" if change > 0 else "down",
            })
    deltas.sort(key=lambda d: -abs(d["change_usd"]))
    top_drivers = deltas[:5]
    explanation["cost_drivers"] = top_drivers

    if prior_unread is not None:
        # The current period was read; the one before it was not, so there is
        # no real change to report, only this period's spend.
        explanation["comparison_unavailable"] = True
        explanation["comparison_note"] = (
            f"The previous period ({prev_start} to {prev_end}) could not be read: "
            f"{prior_unread.get('message', '')} The change against it is not a real "
            "comparison.")

    if not enough_history:
        explanation["history_note"] = (
            "Only one month of business metrics on file, so the business-metric "
            "comparison reuses the latest values. Record another month with "
            "set_business_metrics() for a true period-over-period read."
        )

    # context_blob: a compact, prompt-ready object the host model turns into prose.
    # nable ships this structured context; it never calls an LLM itself.
    explanation["context_blob"] = {
        "cost_change": explanation.get("cost_change"),
        "billing_timing": explanation.get("billing_timing"),
        "verdict": explanation.get("verdict"),
        "signals": explanation.get("signals"),
        "top_cost_drivers": top_drivers,
        "cost_per_customer_now": explanation.get("unit_economics_now", {}).get("cost_per_customer_label"),
        "cost_per_customer_before": explanation.get("unit_economics_before", {}).get("cost_per_customer_label"),
        "instruction": (
            "Write a 2-3 sentence plain-English summary for a founder. State the "
            "cost change, the single biggest driver, and what it means for unit "
            "economics. Do not invent causes beyond top_cost_drivers and signals. "
            "If billing_timing has a timing_delta_usd, say that part of the change is "
            "a scheduled charge posting, not growth or waste, and quote the "
            "accrual_basis change. If billing_timing.checked is false, do not call "
            "the change inflation."
        ),
    }

    return explanation


@_srv.mcp.tool()
async def get_focus_costs(
    start_date: str | None = None,
    end_date: str | None = None,
    provider: str | None = None,
    group_by: str | None = None,
) -> dict:
    """
    Return unified cost data in FOCUS 1.2 format across all connected providers,
    clouds plus supported usage-based SaaS (e.g. Snowflake).

    FOCUS (FinOps Open Cost and Usage Specification) is an open standard for
    normalizing cost data into one vendor-neutral schema. nable extends it past the
    clouds to the usage-based long tail, so you can query total spend across AWS,
    Azure, GCP, and SaaS providers in a single shape.

    Args:
        start_date: ISO date string (YYYY-MM-DD). Defaults to 30 days ago.
        end_date:   ISO date string (YYYY-MM-DD). Defaults to today.
        provider:   Optional filter, e.g. "aws", "azure", "gcp", "snowflake". Omit for all.
        group_by:   Optional grouping. One of "ServiceName", "ServiceCategory",
                    "RegionId", "SubAccountId". Returns aggregated totals when set.

    Returns:
        FOCUS 1.2 normalized cost records with fields: BilledCost, EffectiveCost,
        ServiceName, ServiceCategory, ProviderName, RegionId, SubAccountId, Tags, etc.
    Examples:
        - "Show costs in FOCUS format grouped by service category"

    """
    if err := _srv.require_role("viewer"):
        return err

    from ..focus import normalize as _focus_normalize
    from dataclasses import asdict

    sd, ed = _srv._default_dates()
    if start_date:
        try:
            sd = _srv.date.fromisoformat(start_date)
        except ValueError:
            return {"error": f"Invalid start_date: {start_date!r}. Use YYYY-MM-DD."}
    sd = _srv._clamp_start_date(sd)
    if end_date:
        try:
            ed = _srv.date.fromisoformat(end_date)
        except ValueError:
            return {"error": f"Invalid end_date: {end_date!r}. Use YYYY-MM-DD."}

    # Fan out across every FOCUS-capable source: clouds, usage-based SaaS, and the
    # aggregated LLM/AI providers. Shared with slice_costs so coverage stays in sync.
    all_records, errors, providers = await _srv._fetch_focus_records(sd, ed, provider)

    if provider and not all_records:
        from ..connectors.llm_costs import _LLM_FOCUS_NAMES
        p = provider.lower()
        perr = errors.get(p)
        _llm_names = set(_LLM_FOCUS_NAMES) | {v.lower() for v in _LLM_FOCUS_NAMES.values()}
        if perr == "unknown provider" and p not in _llm_names and p not in ("llm", "ai"):
            _capable = sorted(n for n, c in {**_srv.CLOUD_CONNECTORS, **_srv.SAAS_CONNECTORS}.items()
                              if hasattr(c, "get_costs_as_focus"))
            return {"error": f"Provider {provider!r} does not emit FOCUS yet. FOCUS-capable: "
                             f"{', '.join(_capable) or 'none'}, plus AI providers "
                             f"(openai, anthropic, openrouter, litellm)."}
        if perr == "not configured":
            return {"error": f"Provider {provider!r} is not configured. Run 'finops-mcp setup' to connect it."}
        if p in _llm_names or p in ("llm", "ai"):
            return {"error": f"Provider {provider!r} is not configured or has no spend in the selected range."}

    if not all_records and errors:
        return {"error": "All providers failed", "details": errors}

    if not all_records:
        return {"error": "No FOCUS-capable providers are configured. Connect AWS, Azure, GCP, a "
                         "supported usage-based provider like Snowflake, or an AI provider like OpenAI."}

    # Serialize records to dicts, converting datetime fields to ISO strings
    def _serialize(rec) -> dict:
        d = asdict(rec)
        for key in ("BillingPeriodStart", "BillingPeriodEnd", "ChargePeriodStart", "ChargePeriodEnd"):
            if d.get(key):
                d[key] = d[key].isoformat()
        return d

    serialized = [_serialize(r) for r in all_records]

    # Apply grouping if requested
    valid_group_by = {"ServiceName", "ServiceCategory", "RegionId", "SubAccountId"}
    if group_by and group_by in valid_group_by:
        grouped: dict[str, dict] = {}
        for rec in all_records:
            key_val = getattr(rec, group_by, None) or "__none__"
            if key_val not in grouped:
                grouped[key_val] = {
                    "key": key_val,
                    "group_by": group_by,
                    "BilledCost": 0.0,
                    "EffectiveCost": 0.0,
                    "ListCost": 0.0,
                    "record_count": 0,
                    "providers": set(),
                }
            g = grouped[key_val]
            g["BilledCost"] = round(g["BilledCost"] + rec.BilledCost, 4)
            g["EffectiveCost"] = round(g["EffectiveCost"] + rec.EffectiveCost, 4)
            g["ListCost"] = round(g["ListCost"] + rec.ListCost, 4)
            g["record_count"] += 1
            g["providers"].add(rec.ProviderName)

        # Convert sets to sorted lists for JSON serialization
        grouped_list = []
        for g in sorted(grouped.values(), key=lambda x: -x["BilledCost"]):
            g["providers"] = sorted(g["providers"])
            grouped_list.append(g)

        return {
            "focus_version": "1.2",
            "period": {"start": sd.isoformat(), "end": ed.isoformat()},
            "providers_queried": providers,
            "group_by": group_by,
            "total_billed_cost": round(sum(r.BilledCost for r in all_records), 4),
            "total_effective_cost": round(sum(r.EffectiveCost for r in all_records), 4),
            "record_count": len(all_records),
            "grouped": grouped_list,
            **({"errors": errors} if errors else {}),
        }

    # Token-aware cap: keep records until we hit the response budget rather than a
    # flat row count, so the model never receives a ledger that costs more to read
    # than the answer is worth. Records carry no inherent priority, so this is a
    # last resort; the cheap path is group_by, which aggregates server-side.
    kept, omitted = _srv.fit_to_budget(serialized)
    return {
        "focus_version": "1.2",
        "period": {"start": sd.isoformat(), "end": ed.isoformat()},
        "providers_queried": providers,
        "total_billed_cost": round(sum(r.BilledCost for r in all_records), 4),
        "total_effective_cost": round(sum(r.EffectiveCost for r in all_records), 4),
        "record_count": len(serialized),
        **({"records_truncated": True, "hint": f"Showing {len(kept)} of {len(serialized)} records to stay within token budget. Use group_by=ServiceName for a complete aggregated view at a fraction of the tokens."} if omitted else {}),
        "records": kept,
        **({"errors": errors} if errors else {}),
    }


@_srv.mcp.tool()
async def slice_costs(
    dimensions: list[str] | None = None,
    filters: list[dict] | None = None,
    exclusions: list[dict] | None = None,
    metric: str = "EffectiveCost",
    granularity: str = "TOTAL",
    order_by: str = "metric",
    limit: int = 50,
    start_date: str | None = None,
    end_date: str | None = None,
    provider: str | None = None,
    title: str | None = None,
    via: str = "auto",
) -> dict:
    """
    Slice cloud cost any way you want. This is the flexible, moldable cost query:
    group and filter by ANY combination of dimensions, over any date range, instead
    of a fixed set of canned reports. Returns both the numbers and a `card` describing
    how to chart them (which the UI can render and pin to the dashboard).

    Dimensions (group by, up to 3): ServiceName, ServiceCategory, ProviderName,
    RegionId, RegionName, SubAccountId, SubAccountName, ResourceId, ResourceName,
    ResourceType, ChargeCategory, ChargeDescription, CommitmentDiscountId,
    CommitmentDiscountType, plus "date" (a time series, use granularity) and
    "Tags[<key>]" for any tag (e.g. "Tags[team]"). For line-item detail (AWS only,
    needs CUR + Athena set up): "usage_type", "instance_type", "resource_id" — using
    any of these auto-routes the query to the CUR pushdown.

    filters / exclusions: each is {dimension, op, values}. op is one of eq, in, neq,
    not_in, contains, regex. filters keep matching rows; exclusions drop matching rows.
    Example "EC2 by region last 90 days, excluding Savings Plan credits":
      dimensions=["RegionId"], filters=[{"dimension":"ServiceName","op":"eq","values":["Amazon EC2"]}],
      exclusions=[{"dimension":"ChargeCategory","op":"in","values":["Credit"]}], metric="EffectiveCost"

    metric: BilledCost | EffectiveCost (amortized, default) | ListCost.
    granularity: TOTAL | DAILY | MONTHLY (only matters when "date" is a dimension).
    order_by: "metric" (default, descending) or a dimension name.
    start_date / end_date: YYYY-MM-DD (default last 30 days). end_date is exclusive:
    the window is [start_date, end_date), so "through Dec 31" is end_date Jan 1 and
    two weeks in a row share a boundary date. The answer's period.last_day is the
    last day covered. provider: aws|azure|gcp (default all).

    A field the data source does not fill comes back as "(none)". When that is
    every row from a provider, `dimension_notes` says so and names what has it.
    via: "auto" (default; CUR only when a line-item dimension is requested), "focus", or "cur".

    This is read-only: it slices and charts cost data. It never changes anything.
    Args:
        dimensions: Fields to group by (e.g. ["service", "region"]).
        filters: Include-filters, {field: [values]}.
        exclusions: Exclude-filters, {field: [values]}.
        metric: "cost" (default) or another supported metric.
        granularity: "DAILY" or "MONTHLY".
        order_by: Sort field, defaults to the metric descending.
        limit: Max rows to return.
        start_date: ISO date (YYYY-MM-DD). Defaults to 30 days ago.
        end_date: ISO date (YYYY-MM-DD), exclusive. Defaults to today.
        provider: Limit to one provider (e.g. "aws"). None = all.
        title: Optional title for the resulting card.
        via: Internal: how the slice was invoked.

    """
    if err := _srv.require_role("viewer"):
        return err
    from ..slice import parse_spec, run_slice
    from ..slice.engine import derive_card
    from ..slice.spec import SliceSpecError

    try:
        spec = parse_spec({
            "dimensions": dimensions or [],
            "filters": filters or [],
            "exclusions": exclusions or [],
            "metric": metric,
            "granularity": granularity,
            "order_by": order_by,
            "limit": limit,
        })
    except SliceSpecError as exc:
        return {"error": str(exc)}

    sd, ed = _srv._default_dates()
    if start_date:
        try:
            sd = _srv.date.fromisoformat(start_date)
        except ValueError:
            return {"error": f"Invalid start_date: {start_date!r}. Use YYYY-MM-DD."}
    sd = _srv._clamp_start_date(sd)
    if end_date:
        try:
            ed = _srv.date.fromisoformat(end_date)
        except ValueError:
            return {"error": f"Invalid end_date: {end_date!r}. Use YYYY-MM-DD."}
    if sd >= ed:
        return {"error": (
            f"start_date ({sd}) must be before end_date ({ed}): end_date is "
            f"exclusive. For the single day {sd}, pass end_date "
            f"{sd + _srv.timedelta(days=1)}.")}

    # Route to the CUR/Athena pushdown for line-item dimensions (usage_type etc.).
    from ..slice.spec import needs_cur
    via = (via or "auto").lower()
    if via not in ("auto", "focus", "cur"):
        via = "auto"
    if via == "focus" and needs_cur(spec):
        return {"error": "usage_type / instance_type / resource_id need the CUR path; drop via='focus'."}
    if via == "cur" or (via == "auto" and needs_cur(spec)):
        from ..connectors.cur import is_configured as _cur_ok
        if not _cur_ok():
            return {"error": ("Slicing by usage_type / instance_type / resource_id needs the CUR + "
                              "Athena integration (AWS). Set CUR_S3_BUCKET, CUR_ATHENA_DATABASE, "
                              "CUR_ATHENA_TABLE, CUR_ATHENA_RESULTS_BUCKET.")}
        from ..slice import cur_engine
        try:
            result = await _srv.asyncio.to_thread(cur_engine.run_slice_cur, spec, sd, ed)
        except Exception as exc:
            _srv.log.error("CUR slice failed: %s", exc)
            return {"error": f"CUR slice failed: {exc}"}
        card = derive_card(spec, result, title=title)
        period = _period(sd, ed)
        return {
            "result": {**result.to_dict(), "period": period, "providers": ["aws"], "via": "cur"},
            "card": {**card.to_dict(), "period": period, "days": (ed - sd).days, "via": "cur"},
            "metric_note": cur_engine.METRIC_NOTE,
        }

    # A slice over time needs records dated by day. Without "date" the fetch is
    # the same one call as before.
    from ..slice.spec import TIME_DIMENSION
    over_time = TIME_DIMENSION in spec.dimensions
    if over_time and spec.granularity != "MONTHLY":
        records, errors, providers = await _srv._fetch_focus_records(
            sd, ed, provider, granularity="DAILY")
    else:
        records, errors, providers = await _srv._fetch_focus_records(sd, ed, provider)
    if not records:
        if errors:
            return {"error": "Could not fetch cost data", "details": errors}
        return {"error": "No cost data for that range. Connect a provider with 'finops setup', or widen the dates."}

    result = run_slice(spec, records)
    card = derive_card(spec, result, title=title)
    period = _period(sd, ed)
    out = {
        "result": {**result.to_dict(), "period": period, "providers": providers},
        "card": {**card.to_dict(), "period": period, "days": (ed - sd).days},
        **({"partial_errors": errors} if errors else {}),
    }
    if over_time:
        note = _time_series_note(records, sd, ed, spec.granularity)
        if note:
            out["time_series_note"] = note
    notes = _dimension_notes(spec, records)
    if notes:
        out["dimension_notes"] = notes
    return out


def _period(sd, ed) -> dict:
    """The window an answer covers. Providers read [start, end), so `end` alone
    reads as a day that was included; `last_day` is the one that was."""
    return {"start": sd.isoformat(), "end": ed.isoformat(), "end_exclusive": True,
            "last_day": (ed - _srv.timedelta(days=1)).isoformat()}


# Dimensions the CUR pushdown can group by (slice.cur_engine._CUR_COL), named
# here so a note does not import the Athena client to say so.
_CUR_HAS = frozenset({"RegionId", "RegionName", "SubAccountId", "ResourceId"})


def _dimension_notes(spec, records: list) -> dict[str, str]:
    """One sentence per dimension the data does not carry, keyed by dimension."""
    from ..slice.engine import empty_dimensions

    providers = {getattr(r, "ProviderName", None) or "unknown" for r in records}
    notes: dict[str, str] = {}
    for dim, missing in empty_dimensions(spec, records).items():
        text = (f"No {dim} in the cost data from {', '.join(missing)}: that source does "
                "not report it. ")
        if dim not in spec.dimensions:
            text += "A filter or exclusion on it matches none of their rows."
        elif set(missing) == providers:
            text += 'The "(none)" row is the whole total, not a breakdown.'
        else:
            text += f'Their spend is under "(none)"; it is not spend without a {dim}.'
        if dim in _CUR_HAS and any(name.upper() == "AWS" for name in missing):
            text += (f" For AWS, {dim} is read from the Cost and Usage Report: with CUR + "
                     'Athena set up, pass via="cur".')
        notes[dim] = text
    return notes


def _time_series_note(records: list, sd, ed, granularity: str) -> str | None:
    """Say so when a slice over time has no series in it.

    Some sources report one figure for the whole window, dated at its first day.
    Grouped by date that is a single bucket, which reads as "all the spend was on
    that day". Name the providers whose records all carry one date across a
    window of more than one period; None when every provider has a series or the
    window is a single period."""
    if granularity == "MONTHLY":
        if (sd.year, sd.month) == (ed.year, ed.month):
            return None
        fmt, unit = "%Y-%m", "month"
    else:
        if (ed - sd).days <= 1:
            return None
        fmt, unit = "%Y-%m-%d", "day"
    stamps: dict[str, set[str]] = {}
    for rec in records:
        dt = getattr(rec, "ChargePeriodStart", None)
        stamps.setdefault(getattr(rec, "ProviderName", None) or "unknown", set()).add(
            dt.strftime(fmt) if dt is not None else "(none)")
    # One date, and it is the window's first day: a figure for the whole window.
    # A provider whose only spend fell on some other single day has a real series.
    first = sd.strftime(fmt)
    flat = sorted(name for name, seen in stamps.items() if seen == {first})
    if not flat:
        return None
    return (f"No per-{unit} data from {', '.join(flat)}: each reports one figure for the "
            f"whole window, shown here under a single date. Read those rows as the "
            f"window's total, not as one {unit}'s spend.")


@_srv.mcp.tool()
def list_active_services(
    provider: str = "",
    start_date: str = "",
    end_date: str = "",
) -> dict:
    """
    List every cloud service that has spend in the period, across AWS, Azure, and GCP.

    Use this to discover what services are running before querying a specific one.
    Returns services sorted by cost so you can see the top drivers at a glance.

    Works for any service, EC2, RDS, ElastiCache, AppSync, Kendra, IoT Core,
    WorkSpaces, Pinpoint, or anything else in your account.

    Args:
        provider:   "aws", "azure", "gcp", or blank for all connected providers.
        start_date: ISO date (YYYY-MM-DD). Defaults to 30 days ago.
        end_date:   ISO date. Defaults to today.

    Examples:
        - "What services are we running on AWS?"
        - "Show me all GCP services with spend this month"
        - "What cloud services do we use?"
    """
    from ..connectors.universal import list_all_services
    from datetime import date, timedelta

    end = date.fromisoformat(end_date) if end_date else date.today()
    start = date.fromisoformat(start_date) if start_date else end - timedelta(days=30)

    result = list_all_services(
        provider=provider.lower() if provider else None,
        start_date=start,
        end_date=end,
    )

    # Bound token cost: a noisy org can have 200+ services per cloud. Cap each
    # provider's detail list to the top 50 by cost, but always keep the full
    # service count and full spend total so totals are never lost.
    TOP_N = 50
    for prov in ("aws", "azure", "gcp"):
        services = result.get(prov)
        if not isinstance(services, list):
            continue
        services.sort(key=lambda r: r.get("cost_usd", 0) or 0, reverse=True)
        total_count = len(services)
        total_usd = round(sum((r.get("cost_usd", 0) or 0) for r in services), 2)
        result[f"{prov}_service_count"] = total_count
        result[f"{prov}_total_usd"] = total_usd
        if total_count > TOP_N:
            kept = services[:TOP_N]
            omitted = total_count - TOP_N
            shown_usd = round(sum((r.get("cost_usd", 0) or 0) for r in kept), 2)
            result[prov] = kept
            result[f"{prov}_truncated"] = (
                f"showing top {TOP_N} of {total_count} {prov} services by cost "
                f"(${shown_usd:,.2f} of ${total_usd:,.2f} shown); "
                f"{omitted} smaller services omitted. Use get_service_cost for a specific one."
            )

    return result


@_srv.mcp.tool()
def get_service_cost(
    service_name: str,
    provider: str = "",
    start_date: str = "",
    end_date: str = "",
    granularity: str = "DAILY",
) -> dict:
    """
    Get cost breakdown for any named cloud service on AWS, Azure, or GCP.

    Handles any service, common ones like EC2 and RDS, or less common ones
    like AppSync, Kendra, MSK, WorkSpaces, IoT Core, Pinpoint, Forecast,
    MemoryDB, Clean Rooms, Lake Formation, and 200+ others.

    Short names and abbreviations are resolved automatically:
      "ElastiCache" → "Amazon ElastiCache"
      "MSK" or "Kafka" → "Amazon Managed Streaming for Apache Kafka"
      "Step Functions" → "AWS Step Functions"

    If the service name is ambiguous, returns a list of close matches.

    Args:
        service_name: Name of the service (short name or full name both work).
        provider:     "aws", "azure", "gcp", or blank to auto-detect.
        start_date:   ISO date. Defaults to 30 days ago.
        end_date:     ISO date. Defaults to today.
        granularity:  "DAILY" or "MONTHLY".

    Examples:
        - "How much did we spend on ElastiCache this month?"
        - "Show me AppSync costs for the last 7 days"
        - "What's our MSK spend?"
        - "How much are we spending on Azure Cognitive Services?"
        - "Show me GCP BigQuery costs"
    """
    from ..connectors.universal import get_any_service_cost
    from datetime import date, timedelta

    if not service_name:
        return {"error": "service_name is required."}

    end = date.fromisoformat(end_date) if end_date else date.today()
    start = date.fromisoformat(start_date) if start_date else end - timedelta(days=30)

    return get_any_service_cost(
        service_name=service_name,
        provider=provider.lower() if provider else None,
        start_date=start,
        end_date=end,
        granularity=granularity,
    )


# The collapse rule lives with the sweep that produces the findings it folds.
# Re-exported under its original private name because it is the audit's own
# vocabulary at the call site below, and the tests that pin the 141-156%
# overstatement import it from here.
from ..recommendations.sweep import collapse_per_resource as _collapse_per_resource


@_srv.mcp.tool()
async def run_full_cost_audit(
    regions: list[str] | None = None,
    top_n: int = 10,
) -> str:
    """
    Run a full cost optimization audit across all connected AWS resources.
    Use this when the user explicitly asks for a full audit, cost scan, or
    optimization sweep. For simple cost questions ("what did I spend last month?")
    prefer get_cost_summary or get_costs_by_service, they are faster and cheaper.

    Good triggers: "run a cost audit", "scan for savings", "find waste",
    "full optimization report", "what should I optimize?".
    Not needed for: point-in-time cost queries, single-service questions, forecasts.

    Covers: Graviton, public IPv4, Lambda concurrency, S3 Bucket Keys,
    non-prod scheduling, RDS snapshots, spot adoption, CloudWatch cardinality,
    CloudWatch orphaned alarms, Logs IA migration, Lambda SnapStart, EFS cross-AZ,
    NLB cross-zone, S3 IT, S3 Transfer Acceleration, EBS replication, Database SPs,
    idle/orphaned resources (unattached EBS, unused EIPs, old snapshots, stopped
    EC2, idle load balancers), and idle RDS instances (no connections in 14d).

    Each scanner runs independently. After showing results, ask the user which
    opportunity to investigate first.

    After showing results, offer to export with: 'Want me to export these to CSV?'
    Args:
        regions: AWS regions to scan. Defaults to all enabled regions.
        top_n: How many top results to return.

    Examples:
        - "Run a full cost audit"
        - "Find everything we could save"

    """
    if err := _srv.require_role("analyst"):
        return _srv.deny_text(err)

    aws = _srv.CLOUD_CONNECTORS.get("aws")
    if aws is None or not await aws.is_configured():
        return "AWS is not connected. Call connect_aws right here in the chat (it detects credentials already on this machine), or run 'uvx nable' in a terminal."

    from ..recommendations.sweep import (
        COMMITMENTS_NOT_IN_TOTAL,
        split_total,
        sweep,
        to_confirm_line,
    )

    result = await sweep(aws, regions)
    if result.timed_out:
        return ("The audit took unusually long (a region or API may be slow). Try a single "
                "scan such as get_rightsizing_recommendations, or pass a specific region.")

    findings = result.findings
    errors = result.errors
    learned_note = result.learned_note

    top = findings[:top_n]
    coverage = result.coverage_lines()

    if not top:
        if errors or result.partial:
            # Nothing found is only a verdict on what was read. With every scanner
            # failed, or every AWS call denied, this said "Your infrastructure
            # looks well-optimized". Name the checks that could not run or read
            # everything, and why.
            return "\n\n".join([
                "## Cost Audit: incomplete, no findings from the checks that ran",
                *coverage,
                ("This is not a finding that the account is optimized: the checks above "
                 "did not look. Fix the access they name (the AWS permissions for those "
                 "services) and run the audit again."),
                COMMITMENTS_NOT_IN_TOTAL,
            ])
        return ("No savings opportunities found by any of the "
                f"{result.scanners_run} checks, and none of them reported a failed read. "
                + COMMITMENTS_NOT_IN_TOTAL)

    # A finding the critique retracted carries None, not a number, and it must not
    # be counted toward a total we are asking someone to believe. `or 0` keeps it
    # out of the headline while the row below still shows its magnitude band.
    #
    # Collapse first. Twenty-one scanners each look at the same account from a
    # different angle, and several of them land on the same resource with answers
    # that are alternatives, not additions: an instance can be migrated to
    # Graviton, or converted to Spot, or scheduled off out of hours, or shut down
    # as idle. You can bank one of those, not all four. Summed raw, the audit
    # claimed 141-156% of an instance's own cost as savings on it, which is not a
    # number anyone can act on and not a number that survives a customer checking
    # it. Counting only the best per resource is conservative and defensible; the
    # alternatives stay attached to the winner so nothing is hidden.
    top, collapsed = _collapse_per_resource(top)

    # Recoverable is what the checks measured; a row its check filed as an
    # inference is to confirm, shown beside the total and not added in, the
    # split `nable scan` makes. This added both into one figure.
    total_monthly, to_confirm, n_to_confirm = split_total(top)
    total_annual = total_monthly * 12
    # The headline covers the rows shown. Say what the rest is worth, on the same
    # one-fix-per-resource basis, so it is not read as the whole sweep (the CSV
    # export of "these results" lists up to 50 and totalled a larger figure).
    everything, _ = _collapse_per_resource(findings)
    rest_rows = len(everything) - len(top)
    all_recoverable, all_to_confirm, _ = split_total(everything)
    rest_usd = max(0.0, all_recoverable - total_monthly)
    rest_to_confirm = max(0.0, all_to_confirm - to_confirm)

    def _savings_cell(f: dict) -> str:
        """The dollar figure, or the band when the claim did not survive review."""
        v = f.get("monthly_savings")
        if v is None:
            return f"{f.get('magnitude', 'unconfirmed')} (needs confirming)"
        # A row outside us-east-1 priced at us-east-1 list rates says so here,
        # where the figure is (sweep._listed).
        above = f.get("to_confirm_above_usd")
        tags = [t for t, on in (("to confirm", f.get("to_confirm")),
                                (f"+${above or 0:,.2f} to confirm", above),
                                ("us-east-1 list", f.get("us_east_1_list"))) if on]
        return f"${v:,.2f}" + (f" ({'; '.join(tags)})" if tags else "")

    # Show a Confidence column only when at least one shown finding carries real
    # learned signal, so a cold ledger keeps the original clean 4-column table.
    def _confidence_label(f: dict) -> str:
        learned = f.get("learned") or {}
        verdict = learned.get("source_verdict")
        coverage = learned.get("coverage")
        if not verdict or coverage in (None, "COLD"):
            return ""
        if verdict == "boost":
            return "you act on these"
        if verdict == "suppress":
            return "rarely acted on"
        return "neutral"

    show_confidence = any(_confidence_label(f) for f in top)

    lines = [
        f"## Cost Audit, Top {len(top)} Opportunities",
        f"**Estimated monthly saving: ${total_monthly:,.2f} | Annual: ${total_annual:,.2f}** (recoverable, the {len(top)} shown)"
        + (f"  \n*{to_confirm_line(to_confirm, n_to_confirm)}*" if n_to_confirm else "")
        + (f"  \n*{rest_rows} more opportunit{'ies' if rest_rows != 1 else 'y'} worth ${rest_usd:,.2f}/mo "
           + (f"recoverable and ${rest_to_confirm:,.2f}/mo to confirm " if rest_to_confirm else "")
           + "are not shown (raise top_n, or export to CSV).*" if rest_rows > 0 else "")
        + (f"  \n*{collapsed} alternative fix(es) on the same resources are not counted in this total: you can bank one fix per resource, not all of them. They are listed against the winning row.*" if collapsed else "")
        + f"  \n*{COMMITMENTS_NOT_IN_TOTAL}*",
        "",
    ]
    if show_confidence:
        lines.append("| # | Opportunity | Category | Monthly Saving | Confidence (your ledger) |")
        lines.append("|---|-------------|----------|---------------|--------------------------|")
        for i, f in enumerate(top, 1):
            conf = _confidence_label(f) or "-"
            lines.append(f"| {i} | {f['title']} | {f['category']} | {_savings_cell(f)} | {conf} |")
    else:
        lines.append("| # | Opportunity | Category | Monthly Saving |")
        lines.append("|---|-------------|----------|---------------|")
        for i, f in enumerate(top, 1):
            lines.append(f"| {i} | {f['title']} | {f['category']} | {_savings_cell(f)} |")

    if learned_note:
        lines.append("")
        lines.append(f"*{learned_note}*")

    lines.append("")
    lines.append("*Run any individual tool for full details and remediation commands.*")
    lines.append("")
    lines.append("**What do you want to do with these results?**")
    lines.append("- `export to CSV`, save to ~/Downloads for Excel or Sheets")
    lines.append("- `publish to Notion`, share with your team (requires NOTION_API_KEY)")
    lines.append("- `push to n8n`, trigger your automation workflow")
    lines.append("- `tell me more about #1`, deep dive on the top opportunity")

    if errors or result.partial:
        # These could not run, or ran with a region or a read missing, so the total
        # above is missing whatever they would have found. This said "no data or
        # not configured" whatever the reason, and only for scanners that raised.
        lines.append("")
        lines.extend(f"*{line}*" for line in coverage)

    body = "\n".join(lines)
    # Make the token cost visible against the savings found. Under our pricing,
    # the customer pays for the tool, so this is the ROI made explicit: pennies
    # of context against dollars of monthly waste.
    lines.append(f"\n*{_srv.cost_note(body, savings_found_usd=total_monthly)}*")
    return "\n".join(lines)


@_srv.mcp.tool()
async def explain_recent_cost_drivers(
    days: int = 30,
    top_n: int = 10,
    root_cause: bool = False,
) -> dict:
    """
    Explain what drove cost changes across all connected providers in the last N days.

    Compares this period to the same-length period before it, finds the top drivers
    of increase and decrease, and summarizes the net change. Works on the free tier
    without requiring business metrics.

    Use when:
        - "Why did my bill go up?"
        - "What changed in our costs this month?"
        - "Show me the top cost drivers vs last month"
        - "Which services had the biggest cost changes?"
        - "What's driving our AWS spend increase?"

    Args:
        days:  Comparison window length in days (default 30)
        top_n: Number of top drivers to return (default 10)
        root_cause: For the top 3 AWS services that increased, also find the
            usage types and resources behind each increase and the change
            that started it (CloudTrail: who, when, via console/cli/terraform,
            and the guard's verdict), labelled "confirmed (resource id match)"
            or "likely", plus what could not be read. Off by default: it makes
            billed Cost Explorer requests (about $0.01 each, 2 or more per
            service) and the answer says how many. Set it when the user asks
            which resource or whose change drove an increase, or after a first
            call showed an AWS service rising and they want to know why.
    Examples:
        - "Why did costs go up this week?"
        - "What drove spend recently?"
        - "Which instances made EC2 go up, and who launched them?" (root_cause=True)

    """
    from ..demo_data import is_demo, get_demo_response
    if is_demo():
        return get_demo_response("explain_recent_cost_drivers",
                                 {"days": days, "top_n": top_n}) or {}
    try:
        today = _srv.date.today()
        period_end = today
        period_start = today - _srv.timedelta(days=days)
        prev_end = period_start
        prev_start = period_start - _srv.timedelta(days=days)

        active = await _srv._active()
        if not active:
            return {
                "error": "No providers connected.",
                "fix": "Run 'finops setup aws' (or azure/gcp/datadog) to connect a provider.",
            }

        # _gather_costs returns (grand_total, by_provider, grand_by_service).
        # We diff the per-service breakdown, so take the third element, not the
        # float total (taking [0] caused "'float' object has no attribute 'keys'").
        #
        # by_provider is NOT discarded any more, and that is the whole fix. It
        # carries by_provider[name]["error"] for a provider whose read failed,
        # and this tool used to unpack `_, _, cost_now` and throw exactly that
        # away. A provider missing from the current window while present in the
        # prior one then read as its entire spend disappearing:
        #
        #   "Costs decreased by $451,000 (-92.0%) vs the prior 30-day period"
        #
        # with every AWS service listed under top_decreases, on the day the
        # customer's credentials expired. The most reassuring possible sentence,
        # produced by a failure, which is worse than an alarming one: nobody
        # investigates good news.
        #
        # get_cost_summary refuses on this same data and has since it was
        # written. One tool over, same _gather_costs call, opposite behaviour.
        _, prov_now, cost_now = await _srv._gather_costs(active, period_start, period_end)
        _, prov_prev, cost_prev = await _srv._gather_costs(active, prev_start, prev_end)

        def _failures(by_provider: dict) -> dict:
            return {name: p.get("error") for name, p in (by_provider or {}).items()
                    if isinstance(p, dict) and p.get("error")}

        failed_now, failed_prev = _failures(prov_now), _failures(prov_prev)
        # A provider that failed in EITHER window makes the comparison invalid
        # for that provider, in both directions: absent-now reads as a drop,
        # absent-before reads as a spike.
        failed = {**failed_prev, **failed_now}

        if failed and len(failed) >= len(active):
            return {
                "error": "no_cost_data",
                "message": str(next(iter(failed.values()))),
                "failed_providers": failed,
                "note": ("No provider returned cost data for both windows, so "
                         "there is nothing to compare. This is not a finding of "
                         "zero spend or of a cost decrease."),
            }

        # Read, and nothing came back. "Costs increased by $0 (+N/A%)" was the
        # answer when Cost Explorer returned no rows for either window.
        rows_now, rows_prev = _no_rows_flags(prov_now), _no_rows_flags(prov_prev)
        if rows_now.get("no_cost_rows"):
            return {
                "error": "no_cost_data",
                "message": rows_now["no_rows_note"],
                "note": ("No provider returned cost rows for the current window, so "
                         "there is nothing to compare. This is not a finding of zero "
                         "spend or of a cost change."),
                "next_step": ("Check that Cost Explorer (or the provider's billing "
                              "export) has data for this period, then ask again."),
            }
        no_prior_rows = bool(rows_prev.get("no_cost_rows"))

        # Build per-provider + per-service breakdown
        drivers: list[dict] = []
        all_keys: set = set(cost_now.keys()) | set(cost_prev.keys())
        for key in all_keys:
            now_val = cost_now.get(key, 0.0)
            prev_val = cost_prev.get(key, 0.0)
            delta = now_val - prev_val
            if abs(delta) < 1.0:
                continue
            pct = (delta / prev_val * 100) if prev_val > 0 else None
            drivers.append({
                "key": key,
                "current": round(now_val, 2),
                "previous": round(prev_val, 2),
                "delta": round(delta, 2),
                "delta_pct": round(pct, 1) if pct is not None else None,
                "direction": "increase" if delta > 0 else "decrease",
            })

        drivers.sort(key=lambda x: abs(x["delta"]), reverse=True)
        top = drivers[:top_n]

        increases = [d for d in drivers if d["direction"] == "increase"]
        decreases = [d for d in drivers if d["direction"] == "decrease"]
        total_increase = sum(d["delta"] for d in increases)
        total_decrease = sum(abs(d["delta"]) for d in decreases)
        net_change = total_increase - total_decrease

        total_now = sum(cost_now.values())
        total_prev = sum(cost_prev.values())
        net_pct = ((total_now - total_prev) / total_prev * 100) if total_prev > 0 else None

        result = {
            "period": f"{period_start} to {period_end}",
            "comparison_period": f"{prev_start} to {prev_end}",
            "total_current_usd": round(total_now, 2),
            "total_previous_usd": round(total_prev, 2),
            "net_change_usd": round(net_change, 2),
            "net_change_pct": round(net_pct, 1) if net_pct is not None else None,
            "top_increases": [d for d in top if d["direction"] == "increase"][:5],
            "top_decreases": [d for d in top if d["direction"] == "decrease"][:5],
            "all_drivers": top,
            "summary": (
                f"Costs {'increased' if net_change >= 0 else 'decreased'} by "
                f"${abs(net_change):,.0f} "
                + (f"({'+' if net_change >= 0 else ''}{round(net_pct, 1)}%) "
                   if net_pct is not None else "")
                + f"vs the prior {days}-day period. "
                f"{len(increases)} services had cost increases, {len(decreases)} had decreases."
            ),
        }
        if no_prior_rows:
            # Every service "increased" by its whole spend against a window that
            # returned nothing. That is not a change; report this period only.
            result.update({
                "comparison_unavailable": True,
                "net_change_usd": None,
                "net_change_pct": None,
                "top_increases": [],
                "top_decreases": [],
                "all_drivers": [],
                "current_by_service": {k: round(v, 2) for k, v in sorted(
                    cost_now.items(), key=lambda x: -x[1])[:top_n]},
                "no_rows_note": rows_prev["no_rows_note"],
                "summary": (
                    f"Costs this {days}-day period: ${total_now:,.0f}. The prior "
                    f"{days}-day period returned no cost rows, so there is no "
                    "change to compare against."
                ),
            })
        if not no_prior_rows and not failed:
            # A charge that posts on a schedule can land a different number of
            # times in each window. Say how much of the net change is that,
            # in the headline, so it is not read as growth or waste.
            from .. import billing_timing as _bt
            _series, _unread = await _timing_series(
                active, prev_start - _srv.timedelta(days=_bt.LOOKBACK_PAD_DAYS), period_end)
            _t = _bt.analyze(_series, period_start, period_end, prev_start, prev_end,
                             unchecked=_unread)
            result["billing_timing"] = _t
            _td = _t.get("timing_delta_usd") or 0.0
            if _t.get("checked") and abs(_td) >= max(1.0, 0.005 * abs(total_prev)):
                _run = net_change - _td
                result["net_change_run_rate_usd"] = round(_run, 2)
                result["summary"] += (
                    f" ${abs(_td):,.0f} of that is billing timing (a scheduled charge "
                    f"posting a different number of times in each window), so run rate "
                    f"{'rose' if _run >= 0 else 'fell'} ${abs(_run):,.0f}.")
        if failed:
            # Same contract get_cost_summary uses, so a reader who has seen one
            # of these knows what the other means.
            _read = sorted(n for n in active if n not in failed)
            result["partial"] = True
            result["failed_providers"] = failed
            result["partial_warning"] = (
                f"{', '.join(sorted(failed))} could not be read in one or both "
                f"windows, so this comparison covers {', '.join(_read) or 'no provider'} "
                f"only. A provider missing from one window shows up here as a "
                f"change of its entire spend, which is a failed read and not a "
                f"real cost movement."
            )
            # The headline is the sentence a model repeats verbatim, so the
            # caveat has to be IN it. A flag on a sibling key gets dropped the
            # moment the summary is quoted on its own.
            result["summary"] = (
                f"PARTIAL: {', '.join(sorted(failed))} could not be read. "
                + result["summary"]
            )
        if root_cause:
            result["root_cause"] = await _drivers_root_cause(
                active, prov_now, [] if no_prior_rows else increases, days, today)
        return result
    except Exception as exc:
        _srv.log.error("explain_recent_cost_drivers failed: %s", exc)
        return {"error": str(exc)}


_ROOT_CAUSE_SERVICES = 3


async def _drivers_root_cause(active: dict, prov_now: dict, increases: list[dict],
                              days: int, today) -> dict:
    """The drill-down for the top AWS services that increased. Billed Cost
    Explorer requests: counted and said in the answer."""
    import asyncio

    from ..anomaly.drilldown import windows_for_period
    from ..anomaly.root_cause import combine, explain

    aws = (prov_now or {}).get("aws") or {}
    if "aws" not in active or aws.get("error"):
        return {"lines": [], "note": ("Root cause reads AWS only (Cost Explorer and "
                                      "CloudTrail), and AWS is not connected or was not "
                                      "read for this period.")}
    aws_services = set(aws.get("by_service") or {})
    services = [d["key"] for d in sorted(increases, key=lambda d: -d["delta"])
                if d["key"] in aws_services][:_ROOT_CAUSE_SERVICES]
    if not services:
        return {"lines": [], "note": "No AWS service increased over this period."}
    # None lets explain() build the default session inside the worker thread:
    # resolving credentials can block, and this runs on the event loop.
    session = getattr(active.get("aws"), "_session", None)
    current, baseline = windows_for_period(days, today)
    results = [await asyncio.to_thread(explain, svc, current, baseline, session=session)
               for svc in services]
    return combine(results)


@_srv.mcp.tool()
def get_nable_roi(
    period_days: int = 90,
) -> dict:
    """
    Shows the return on investment from using nable: savings found, acted on, and verified
    versus the cost of the tool itself.

    This report is unique to nable, no other FinOps tool can show this calculation
    because they cost more per month than many teams' actual savings.

    Use when:
        - "Is nable worth it?"
        - "How much has nable saved us?"
        - "Show me the ROI on using nable"
        - "What's the payback period on the Pro plan?"
        - "How do savings compare to the subscription cost?"

    Args:
        period_days: Lookback window for savings (default 90 days)
    Examples:
        - "What has nable saved us versus what it costs?"
        - "Show nable ROI"

    """
    try:
        from ..storage.db import get_engine, savings_recommendations
        from sqlalchemy import select
        from datetime import datetime, timedelta, timezone

        from ..license import PLANS, plan_name, pro_pitch

        lic = _srv.get_status()
        # LicenseStatus carries the plan as `mode`. This read `lic.plan`, which
        # does not exist, so every real call returned an AttributeError.
        plan = getattr(lic, "mode", "free")
        monthly_cost = float(PLANS.get(plan, {}).get("monthly_usd") or 0.0)
        period_cost = monthly_cost * (period_days / 30)

        cutoff = datetime.now(timezone.utc) - timedelta(days=period_days)
        sr = savings_recommendations
        engine = get_engine()

        with engine.connect() as conn:
            rows = conn.execute(select(sr).where(sr.c.generated_at >= cutoff)).fetchall()

        # One computation for every surface (savings_tracker.headline_totals):
        # legacy duplicate rows fold, and one resource counts once, so this
        # report, get_savings_summary and the ledger read the same figures. Summed
        # raw, two fixes on one instance and a row written twice by an older
        # release both counted in full here.
        from ..recommendations.savings_tracker import (
            headline_totals,
            recoverable_block,
            row_dict,
        )
        totals = headline_totals([row_dict(r) for r in rows])
        found_total = totals["found"]
        # Found, split as the scan and the sweep split a total: what was
        # measured (recoverable) and what rests on an inference (to confirm).
        found_split = recoverable_block(totals["found_recoverable"], totals["found_to_confirm"],
                                        totals["found_to_confirm_count"])
        acted_total = totals["acted_pending"]
        # Verified = changes confirmed against live cloud state, priced on the best
        # basis available: the bill itself (CUR before and after), else the
        # customer's effective rate, else list price. Only the bill-measured part
        # is money seen leaving the bill; the rest is a confirmed change with an
        # estimated value, and is labelled so. Never the predicted estimate.
        verified_total = totals["verified"]
        verified_bill = totals["verified_bill_measured"]
        verified_est = totals["verified_estimated"]
        verified_count = totals["verified_count"]

        found_annualized = found_total * 12
        verified_annualized = verified_total * 12
        annual_tool_cost = monthly_cost * 12

        roi_on_verified = ((verified_total - monthly_cost) / monthly_cost * 100) if monthly_cost > 0 else None
        # A monthly fee against monthly savings pays back only when the savings
        # are at least the fee; then it is the fraction of a month the first fee
        # takes to earn back. Below the fee it never pays back, and 25 / 10 =
        # "2.5 months" was printed as if it would.
        payback_months = (monthly_cost / verified_total
                          if monthly_cost > 0 and verified_total >= monthly_cost else None)

        def _split() -> str:
            if not verified_est:
                return "measured on your bill"
            if not verified_bill:
                return ("priced from your rates or list price after nable confirmed "
                        "the change, not yet measured on your bill")
            return (f"${verified_bill:,.0f}/mo measured on your bill, ${verified_est:,.0f}/mo "
                    f"priced from your rates or list price after nable confirmed the change")

        # Hero line: lead with verified savings, kept clearly distinct from
        # predicted/found opportunity, and say how much of it the bill itself shows.
        if verified_total > 0:
            hero = (f"**Verified savings: ${verified_total:,.0f}/mo "
                    f"(${verified_annualized:,.0f}/yr) across {verified_count} confirmed "
                    f"change{'s' if verified_count != 1 else ''}, {_split()}.** "
                    f"Verified banked savings, measured on the bill: ${verified_bill:,.0f}/mo.")
        else:
            hero = ("**Verified banked savings: $0/mo so far.** This tracks money that "
                    "actually left your bill. Mark recommendations acted on, then run "
                    "verify_savings() to bank the first confirmed savings.")

        lines = [
            f"## nable ROI Report ({period_days}-day window)",
            "",
            hero,
            "",
            f"**Tool cost:** ${period_cost:,.0f} over {period_days} days "
            f"(${monthly_cost:,.0f}/mo · {plan_name(plan)} plan)",
            "",
            "### Savings pipeline",
            (f"- Found (predicted): ${found_total:,.0f}/mo in opportunities "
             f"({len(rows)} recommendations): "
             f"${found_split['monthly_usd']:,.0f}/mo recoverable, "
             f"${found_split['to_confirm_monthly_usd']:,.0f}/mo to confirm "
             f"({found_split['to_confirm_findings']} resting on an inference)"),
            f"- Acted on (predicted, pending verification): ${acted_total:,.0f}/mo",
            f"- Verified (change confirmed): ${verified_total:,.0f}/mo, of which "
            f"${verified_bill:,.0f}/mo measured on the bill",
            "",
        ]

        if monthly_cost == 0 and PLANS.get(plan, {}).get("monthly_usd") is None:
            # A contract price nable does not know: no made-up ROI figure.
            lines += [
                "### ROI",
                f"The {plan_name(plan)} plan is priced by contract, so compare the "
                f"verified ${verified_total:,.0f}/mo above against it.",
            ]
        elif monthly_cost == 0:
            # Payback of Pro against what has been verified, said only when true.
            # This printed "less than 1 week" for any verified amount above zero.
            pro_price = float(PLANS.get("pro", {}).get("monthly_usd") or 0.0)
            if verified_total <= 0 or not pro_price:
                payback_line = ("Once savings are verified, compare them with the Pro "
                                f"price (${pro_price:,.0f}/mo).")
            elif verified_total < pro_price:
                payback_line = (f"At ${verified_total:,.0f}/mo verified savings, Pro "
                                f"(${pro_price:,.0f}/mo) would cost more than it has "
                                "verifiably saved so far.")
            else:
                weeks = pro_price / verified_total * (30.4 / 7)
                when = "less than 1 week" if weeks < 1 else f"about {weeks:.0f} weeks"
                payback_line = (f"At ${verified_total:,.0f}/mo verified savings, Pro "
                                f"(${pro_price:,.0f}/mo) pays back in {when}.")
            lines += [
                "### ROI",
                f"**The {plan_name(plan)} plan costs nothing.** You're getting "
                f"${found_total:,.0f}/mo in recommendations at zero cost.",
                f"Annualized opportunity: ${found_annualized:,.0f}.",
                "",
                pro_pitch(),
                payback_line,
            ]
        else:
            roi_str = f"{roi_on_verified:.0f}%" if roi_on_verified is not None else "N/A"
            payback_str = (f"{payback_months:.1f} months" if payback_months is not None
                           else ("not reached: verified savings are below the tool cost"
                                 if verified_total > 0 else "no verified savings yet"))
            lines += [
                "### ROI",
                f"- Monthly net savings (after tool cost): ${max(0, verified_total - monthly_cost):,.0f}",
                f"- Annualized verified savings: ${verified_annualized:,.0f}",
                f"- Annualized tool cost: ${annual_tool_cost:,.0f}",
                f"- ROI on verified savings: {roi_str}",
                f"- Payback period: {payback_str}",
            ]
            if verified_total > monthly_cost * 5:
                lines.append(f"\n**nable is paying for itself {verified_total / monthly_cost:.0f}x over.**")
            elif verified_total >= monthly_cost:
                lines.append("\n**Verified savings cover tool cost.** Act on remaining recommendations to grow ROI.")
            elif verified_total > 0:
                lines.append(f"\n**Verified savings do not yet cover tool cost** "
                             f"(${verified_total:,.0f}/mo against ${monthly_cost:,.0f}/mo). "
                             "Act on remaining recommendations to close the gap.")
            else:
                lines.append("\n**No verified savings yet.** Run verify_savings() after acting on recommendations.")

        # How the others price, not what they would cost here: they charge on
        # managed cloud spend, which this report does not read. The cells used to
        # be those percentages of nable's verified savings, labelled as a share
        # of spend.
        lines += [
            "",
            "### Competitor comparison",
            "| Tool | How it is priced | What you get |",
            "|------|------------------|-------------|",
            f"| nable (this) | ${annual_tool_cost:,.0f}/yr | Multi-cloud + SaaS + AI, local-first |",
            "| CloudHealth | ~2.5% of managed cloud spend | Dashboard, enterprise only |",
            "| Cloudability | ~1.5% of cloud spend | Dashboard, no AI |",
            "| ProsperOps | 30-35% of RI savings | RI management only |",
        ]

        return {
            "summary": "\n".join(lines),
            "period_days": period_days,
            "plan": plan,
            "monthly_cost_usd": monthly_cost,
            "found_monthly_usd": round(found_total, 2),
            "recoverable": found_split,
            "acted_monthly_usd": round(acted_total, 2),
            "verified_monthly_usd": round(verified_total, 2),
            # Banked: money measured leaving the bill, and only that. A change
            # confirmed in the cloud but priced at a rate is verified, not banked:
            # it is verified_estimated_monthly_usd.
            "verified_banked_monthly_usd": round(verified_bill, 2),
            "verified_banked_annual_usd": round(verified_bill * 12, 2),
            "verified_bill_measured_monthly_usd": round(verified_bill, 2),
            "verified_estimated_monthly_usd": round(verified_est, 2),
            "verified_count": verified_count,
            "found_annualized_usd": round(found_annualized, 2),
            "verified_annualized_usd": round(verified_annualized, 2),
            "annual_tool_cost_usd": round(annual_tool_cost, 2),
            "roi_pct": round(roi_on_verified, 1) if roi_on_verified is not None else None,
            "payback_months": round(payback_months, 1) if payback_months is not None else None,
        }
    except Exception as exc:
        _srv.log.error("get_nable_roi failed: %s", exc)
        return {"error": str(exc)}


# ── a total is only a total if something was read ─────────────────────────────
# get_cost_summary's refusal and partial label, shared by the other cost tools
# that sum across providers or accounts. A read that failed adds 0 to the sum,
# so without these an all-failed run answers "$0.00" and a model tells the user
# they spent nothing.

def _no_cost_data(failed: dict, noun: str = "provider") -> dict:
    first = next(iter(failed.values()))
    return {
        "error": "no_cost_data",
        "message": str(first),
        f"failed_{noun}s": failed,
        "note": (f"No {noun} returned cost data, so nable has no total to "
                 "report. This is not a finding of zero spend."),
    }


_NOT_ZERO = "This is not a finding of zero spend."

# Providers whose spend get_all_llm_costs reads (connectors/llm_costs.py).
_LLM_COST_PROVIDERS = frozenset({
    "openai", "anthropic", "bedrock", "vertex", "openrouter", "litellm",
})


def _unread_costs(targets: dict, by_provider: dict) -> dict | None:
    """The refusal for a cost total nothing stands behind, or None.

    Three ways to have read nothing: no provider connected, every provider
    failed, or every provider answered with no cost rows. Each of them summed
    to $0.00 and was reported as if it were the bill.
    """
    if not targets:
        return {
            "error": "no_cost_data",
            "message": (
                "No cost provider is connected, so no cost data was read. Connect "
                "one right here in the chat: call connect_aws, connect_gcp or "
                "connect_azure."),
            "note": f"No cost data was read. {_NOT_ZERO}",
        }
    failed = {n: p.get("error") for n, p in by_provider.items()
              if isinstance(p, dict) and p.get("error")}
    ok = [n for n in by_provider if n not in failed]
    if failed and not ok:
        return _no_cost_data(failed)
    empty = [n for n in ok if by_provider[n].get("no_rows")]
    if ok and len(empty) == len(ok):
        out: dict = {
            "error": "no_cost_data",
            "message": " ".join(by_provider[n].get("no_rows_note", "") for n in empty).strip(),
            "providers_with_no_rows": empty,
            "note": f"Every provider was read but returned no cost rows. {_NOT_ZERO}",
        }
        if failed:
            out["failed_providers"] = failed
        return out
    return None


# ── arguments the cost tools cannot honour ────────────────────────────────────
# Shared so that every cost tool refuses the same bad argument the same way.
# Before these, an unknown provider read as "No cloud accounts connected yet",
# a provider named in capitals matched nothing, an unknown category or a
# provider get_cost_trends did not recognise silently widened to every
# provider, and a window past the lookback cap was labelled with the start the
# caller asked for over a total that covered only the last 365 days.

_CATEGORIES = ("cloud", "saas")
_GRANULARITIES = ("DAILY", "MONTHLY")
_NOTHING_CONNECTED = (
    "No cloud accounts connected yet. Connect one right here in the chat: call "
    "connect_aws or connect_gcp (they detect credentials already on this machine) or "
    "connect_azure. No terminal, no restart. Prefer a guided terminal setup? Run "
    "'uvx nable' instead.")


def _cost_window(start_date: str | None, end_date: str | None):
    """(start, end, error, notes) for a cost query's date arguments.

    The start is held to FINOPS_MAX_LOOKBACK_DAYS before the end, which is what
    the AWS connector reads anyway; doing it here means every provider reads the
    same window and the answer's period is the one that was read."""
    sd, ed = _srv._default_dates()
    try:
        if start_date:
            sd = _srv.date.fromisoformat(start_date)
        if end_date:
            ed = _srv.date.fromisoformat(end_date)
    except (TypeError, ValueError):
        return None, None, {"error": (
            f"Invalid date (start_date={start_date!r}, end_date={end_date!r}). "
            "Use YYYY-MM-DD.")}, {}
    if sd >= ed:
        # Providers read [start_date, end_date): Cost Explorer's End is
        # exclusive and the GCP connector reads the same way, so an equal pair
        # is a window with no days in it. Cost Explorer rejected it; GCP would
        # have answered with no rows, which reads as an empty bill.
        return None, None, {"error": (
            f"start_date ({sd}) must be before end_date ({ed}): end_date is "
            f"exclusive. For the single day {sd}, pass end_date "
            f"{sd + _srv.timedelta(days=1)}.")}, {}
    notes: dict = {}
    earliest = ed - _srv.timedelta(days=_srv.MAX_LOOKBACK_DAYS)
    if sd < earliest:
        notes["period_note"] = (
            f"Asked from {sd}, read from {earliest}: cost queries cover at most "
            f"{_srv.MAX_LOOKBACK_DAYS} days before the end date "
            "(FINOPS_MAX_LOOKBACK_DAYS). The total covers the period shown.")
        sd = earliest
    return sd, ed, None, notes


def _bad_category(category: str | None) -> dict | None:
    if category is None or category in _CATEGORIES:
        return None
    return {"error": f"Unknown category '{category}'. Use 'cloud', 'saas', or omit it."}


def _granularity(granularity: str) -> tuple[str, dict | None]:
    g = str(granularity or "").strip().upper()
    if g in _GRANULARITIES:
        return g, None
    return g, {"error": (f"Unknown granularity '{granularity}'. Use "
                         f"{' or '.join(_GRANULARITIES)}.")}


def _provider_name(provider: str | None, *, llm_ok: bool = False):
    """(normalized provider or None, error or None). Case and whitespace do not
    matter; a name nable does not know is named as unknown."""
    if provider is None or not str(provider).strip():
        return None, None
    p = str(provider).strip().lower()
    if p in _srv._ALL_CONNECTORS or (llm_ok and p in _LLM_COST_PROVIDERS):
        return p, None
    if p in _LLM_COST_PROVIDERS:
        return None, {
            "error": (f"{p} spend is read on the LLM cost path, not by this tool."),
            "next_tool": "get_llm_cost_by_model",
            "next_tool_args": {"provider": p},
        }
    return None, {
        "error": f"Unknown provider '{provider}'.",
        "known_providers": sorted(set(_srv._ALL_CONNECTORS) | set(_LLM_COST_PROVIDERS)),
        "hint": "list_connected_providers shows which of these are connected.",
    }


async def _not_connected(provider: str | None) -> dict:
    """The answer when nothing matching the request is connected. Naming the
    provider matters: "No cloud accounts connected" told a user with AWS
    connected to go and connect AWS."""
    if not provider:
        return {"error": _NOTHING_CONNECTED}
    connected = sorted(await _srv._active())
    return {
        "error": f"{provider} is not connected, so there is no {provider} spend to read.",
        "connected_providers": connected,
        "hint": "list_connected_providers shows how to connect it.",
    }


def _read_status(summary, err: str | None) -> dict:
    """One provider's read in the by_provider shape _unread_costs and
    _no_rows_flags take: its error, or that it came back with no cost rows.
    For tools that hold CostSummary objects rather than the dicts
    _gather_costs builds."""
    if err is not None:
        return {"error": err}
    from ..connectors.base import no_rows_message, returned_no_rows
    if returned_no_rows(summary):
        return {"no_rows": True, "no_rows_note": no_rows_message(summary.provider)}
    return {}


def _no_rows_flags(by_provider: dict) -> dict:
    """Keys that tell "no rows returned" apart from "read, and zero".

    A provider that answered with no rows sums to $0.00 exactly like one whose
    bill really was $0.00. The second carries its own note (AWS flags a real
    zero-spend account); the first gets this.
    """
    ok = [n for n, p in by_provider.items() if isinstance(p, dict) and not p.get("error")]
    empty = [n for n in ok if by_provider[n].get("no_rows")]
    if not empty:
        return {}
    notes = " ".join(by_provider[n].get("no_rows_note", "") for n in empty).strip()
    if len(empty) == len(ok):
        return {
            "no_cost_rows": True,
            "grand_total_formatted": "unknown (no cost rows returned)",
            "no_rows_note": f"{notes} {_NOT_ZERO}",
        }
    return {
        "providers_with_no_rows": empty,
        "no_rows_note": (f"{notes} The total covers the other providers only; "
                         f"for {', '.join(empty)} it is not a finding of zero spend."),
    }


def _partial(ok, failed: dict, noun: str = "provider") -> dict:
    return {
        "partial": True,
        f"failed_{noun}s": failed,
        "partial_warning": (
            f"This total covers {', '.join(sorted(ok))} only. "
            f"{', '.join(sorted(failed))} could not be read, so real spend is "
            f"higher than the figure above."
        ),
    }
