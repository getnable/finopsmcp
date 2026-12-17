# SPDX-License-Identifier: Apache-2.0
"""
Allocation: shared costs spread over the teams that use them, and teams rolled
up into the hierarchy finance reports on.

Tag attribution answers "which team's tag is on this dollar". Two things a
chargeback needs sit on top of that and used to be left to the reader:

  shared costs   a platform account, a NAT gateway, a Datadog bill, the
                 untagged remainder. Nobody's tag is on them and everybody
                 uses them. A pool collects them and a method spreads them.
  hierarchy      teams belong to something larger: a domain, a zone, a
                 business unit. The level names are the org's own.

Both are written in the same file as the tag rules (tag_rules.yaml), so there
is one place that says how the bill is split:

  hierarchy:
    levels: [domain, zone]            # outermost first, any names
    teams:
      payments: {domain: commerce, zone: checkout}
      ledger:   {domain: commerce, zone: money-movement}
      search:   {domain: discovery, zone: retrieval}

  shared_costs:
    - name: platform
      match: {team: [platform, shared]}      # every key must match, any value in a key
      method: proportional                   # by each target's direct cost
    - name: observability
      match: {provider: [datadog]}
      method: fixed
      weights: {payments: 50, ledger: 30, search: 20}
    - name: untagged
      match: {team: [unattributed]}
      method: even
      targets: [payments, ledger]            # default: every team with direct cost

match keys: team, service, account_id, provider, environment. Values are
shell-style patterns, compared without case. A row belongs to the first pool
that matches it.

Every dollar that goes in comes out once: direct plus allocated plus whatever
a pool could not place equals the input total, and the result says so
(reconciles). A pool that cannot be placed (no targets, a proportional basis
of zero) is reported with its amount and the reason, never dropped and never
spread by a rule nobody wrote.

Pure functions, no I/O beyond reading the rules the mapper already loaded.
"""
from __future__ import annotations

from fnmatch import fnmatch
from typing import Any

METHODS = ("proportional", "even", "fixed")
MATCH_KEYS = ("team", "service", "account_id", "provider", "environment")
UNMAPPED = "unmapped"
UNATTRIBUTED = "unattributed"


def _low(v: Any) -> str:
    return str(v if v is not None else "").strip().lower()


def _as_list(v: Any) -> list[str]:
    if v is None:
        return []
    return [_low(x) for x in (v if isinstance(v, (list, tuple, set)) else [v])]


def parse_config(cfg: dict | None) -> tuple[dict[str, Any], list[str]]:
    """(clean config, problems). A pool or level that does not validate is left
    out and named in problems; the rest still applies."""
    cfg = cfg or {}
    problems: list[str] = []

    levels: list[str] = []
    teams: dict[str, dict[str, str]] = {}
    h = cfg.get("hierarchy") or {}
    if h and not isinstance(h, dict):
        problems.append("hierarchy must be a mapping with levels and teams.")
        h = {}
    for lv in h.get("levels") or []:
        name = _low(lv)
        if not name or name in levels or name in ("team", "direct_usd", "shared_usd", "total_usd"):
            problems.append(f"hierarchy level {lv!r} is blank, repeated or a reserved name.")
            continue
        levels.append(name)
    for team, place in (h.get("teams") or {}).items():
        if not isinstance(place, dict):
            problems.append(f"hierarchy.teams.{team} must map level names to values.")
            continue
        unknown = [k for k in place if _low(k) not in levels]
        if unknown:
            problems.append(f"hierarchy.teams.{team} names levels not in hierarchy.levels: {unknown}.")
        teams[_low(team)] = {_low(k): str(v) for k, v in place.items() if _low(k) in levels}

    pools: list[dict[str, Any]] = []
    seen: set[str] = set()
    for i, raw in enumerate(cfg.get("shared_costs") or []):
        where = f"shared_costs[{i}]"
        if not isinstance(raw, dict):
            problems.append(f"{where} must be a mapping.")
            continue
        name = str(raw.get("name") or "").strip()
        if not name or _low(name) in seen:
            problems.append(f"{where} needs a name no other pool uses.")
            continue
        match = raw.get("match") or {}
        if not isinstance(match, dict) or not match:
            problems.append(f"{where} ({name}) needs a match with at least one of {list(MATCH_KEYS)}.")
            continue
        bad = [k for k in match if k not in MATCH_KEYS]
        if bad:
            # A misspelt key would otherwise match every row.
            problems.append(f"{where} ({name}) match has unknown keys {bad}.")
            continue
        method = _low(raw.get("method") or "proportional")
        if method not in METHODS:
            problems.append(f"{where} ({name}) method must be one of {list(METHODS)}.")
            continue
        weights: dict[str, float] = {}
        if method == "fixed":
            try:
                weights = {_low(t): float(w) for t, w in (raw.get("weights") or {}).items()}
            except (TypeError, ValueError):
                weights = {}
            if not weights or any(w <= 0 for w in weights.values()):
                problems.append(f"{where} ({name}) is fixed and needs weights above zero.")
                continue
        seen.add(_low(name))
        pools.append({
            "name": name,
            "match": {k: _as_list(v) for k, v in match.items()},
            "method": method,
            "targets": _as_list(raw.get("targets")),
            "weights": weights,
        })
    return {"levels": levels, "teams": teams, "pools": pools}, problems


def is_configured(cfg: dict | None) -> bool:
    cfg = cfg or {}
    return bool(cfg.get("shared_costs") or cfg.get("hierarchy"))


def _matches(row: dict[str, Any], match: dict[str, list[str]]) -> bool:
    for key, patterns in match.items():
        value = _low(row.get(key)) or (UNATTRIBUTED if key == "team" else "")
        if not any(fnmatch(value, p) for p in patterns):
            return False
    return True


def allocate(rows: list[dict[str, Any]], cfg: dict | None) -> dict[str, Any]:
    """Spread shared pools and roll teams up.

    rows: attributed costs, each {team, provider, service, account_id,
    environment, total_usd}. Returns by_team, by_level, shared_pools and the
    reconciliation.
    """
    conf, problems = parse_config(cfg)
    levels, places, pools = conf["levels"], conf["teams"], conf["pools"]

    direct: dict[str, float] = {}
    label: dict[str, str] = {}              # lowercased team -> as first written
    pool_total: dict[str, float] = {p["name"]: 0.0 for p in pools}
    grand = 0.0

    for r in rows:
        amt = float(r.get("total_usd") or 0.0)
        grand += amt
        pool = next((p for p in pools if _matches(r, p["match"])), None)
        if pool is not None:
            pool_total[pool["name"]] += amt
            continue
        team = str(r.get("team") or UNATTRIBUTED)
        key = _low(team)
        label.setdefault(key, team)
        direct[key] = direct.get(key, 0.0) + amt

    shared: dict[str, dict[str, float]] = {}
    pool_report: list[dict[str, Any]] = []
    unallocated = 0.0

    for p in pools:
        total = pool_total[p["name"]]
        report: dict[str, Any] = {"name": p["name"], "method": p["method"],
                                  "pool_usd": round(total, 2)}
        if p["method"] == "fixed":
            targets = list(p["weights"])
        elif p["targets"]:
            targets = p["targets"]
        else:
            # Everyone with a direct bill, except the untagged remainder: it is
            # not a team and handing it a share would hide the share.
            targets = [t for t in direct if t != UNATTRIBUTED]

        if p["method"] == "fixed":
            basis = dict(p["weights"])
        elif p["method"] == "even":
            basis = {t: 1.0 for t in targets}
        else:
            basis = {t: max(direct.get(t, 0.0), 0.0) for t in targets}
        denom = sum(basis.values())

        if total == 0:
            report.update({"allocated_usd": 0.0, "unallocated_usd": 0.0, "targets": len(targets)})
        elif not targets or denom <= 0:
            unallocated += total
            report.update({
                "allocated_usd": 0.0, "unallocated_usd": round(total, 2), "targets": len(targets),
                "note": ("No team to spread this over." if not targets else
                         "The target teams have no direct cost to spread this in proportion to. "
                         "Name targets with spend, or use even or fixed."),
            })
        else:
            for t, b in basis.items():
                if b <= 0:
                    continue
                label.setdefault(t, t)
                direct.setdefault(t, 0.0)
                shared.setdefault(t, {})[p["name"]] = total * b / denom
            report.update({"allocated_usd": round(total, 2), "unallocated_usd": 0.0,
                           "targets": sum(1 for b in basis.values() if b > 0)})
        pool_report.append(report)

    by_team: list[dict[str, Any]] = []
    for key, d in direct.items():
        s = shared.get(key, {})
        entry: dict[str, Any] = {"team": label[key]}
        for lv in levels:
            entry[lv] = places.get(key, {}).get(lv, UNMAPPED)
        entry.update({
            "direct_usd": round(d, 2),
            "shared_usd": round(sum(s.values()), 2),
            "total_usd": round(d + sum(s.values()), 2),
        })
        if s:
            entry["shared_from"] = {n: round(v, 2) for n, v in s.items()}
        entry["_total"] = d + sum(s.values())
        entry["_direct"] = d
        by_team.append(entry)
    by_team.sort(key=lambda e: -e["_total"])

    by_level: dict[str, list[dict[str, Any]]] = {}
    for i, lv in enumerate(levels):
        path = levels[: i + 1]
        agg: dict[tuple, dict[str, float]] = {}
        for e in by_team:
            k = tuple(e[x] for x in path)
            a = agg.setdefault(k, {"direct": 0.0, "total": 0.0, "teams": 0})
            a["direct"] += e["_direct"]
            a["total"] += e["_total"]
            a["teams"] += 1
        by_level[lv] = sorted(
            ({**dict(zip(path, k)),
              "direct_usd": round(a["direct"], 2),
              "shared_usd": round(a["total"] - a["direct"], 2),
              "total_usd": round(a["total"], 2),
              "teams": int(a["teams"])} for k, a in agg.items()),
            key=lambda x: -x["total_usd"])

    placed = sum(e["_total"] for e in by_team)
    for e in by_team:
        del e["_total"], e["_direct"]

    out: dict[str, Any] = {
        "by_team": by_team,
        "shared_pools": pool_report,
        "unallocated_shared_usd": round(unallocated, 2),
        "grand_total_usd": round(grand, 2),
        # Direct, allocated and unplaced add back up to what came in.
        "reconciles": abs(placed + unallocated - grand) < 0.005,
    }
    if levels:
        out["levels"] = levels
        out["by_level"] = by_level
        missing = sorted(label[k] for k in direct if k not in places and k != UNATTRIBUTED)
        if missing:
            out["teams_not_in_hierarchy"] = missing
    if problems:
        out["config_problems"] = problems
    return out
