"""Reconstruct diffusion from dated membership, with explicit comparison universes."""

from collections import defaultdict
from statistics import median

from .evidence import TOP, exposure, ledger, thesis_state
from .extend import roster
from .research import DAY, SW, breadth, calendar, change, numeric


def photo(rows, code, days):
    found = {}
    for r in rows:
        d = r["trade_date"]
        if r["ts_code"] != code or d in found or d not in days:
            raise ValueError("off-scope or duplicate record for " + code)
        found[d] = r
    return found


def distribution(records):
    values = [x for x in records if numeric(x)]
    return {
        "n": len(values),
        "up": sum(x > 0 for x in values),
        "median": round(median(values), 4) if values else None,
    }


def pct(a, b):
    return round(100 * a / b, 4) if numeric(a) and numeric(b) and b > 0 else None


def relative(a, b):
    return round(a - b, 5) if numeric(a) and numeric(b) else None


def lookup(tables, extra):
    days = set(calendar(tables))
    sectors = {r["index_code"]: r["industry_name"] for r in extra["def"]}
    if len(sectors) != 31 or SW not in sectors:
        raise ValueError("unexpected SW2021 L1 roster")
    markets = {
        code: photo(tables["sector"] if code == SW else extra["sw_" + code[:6]], code, days)
        for code in sectors
    }
    indexes = {k: photo(extra["index_" + k], k + ".SH", days) for k in ("000905", "000852")}
    securities = {r["ts_code"] for r in tables["industry_N"] + tables["industry_Y"]}
    stocks = {
        c: photo(extra["stock_" + c[:6]], c, days) for c in securities if "stock_" + c[:6] in extra
    }
    halts = defaultdict(set)
    for r in extra["halts"]:
        if r["suspend_type"] == "S":
            halts[r["trade_date"]].add(r["ts_code"])
    return markets, indexes, stocks, halts


def at_close(snapshot, tables, data):
    markets, indexes, stocks, halts = data
    day = snapshot["day"]
    window = snapshot["window"]
    current = {c: q.get(day, {}) for c, q in markets.items()}
    members = roster(tables, day)
    alternates = roster(tables, day, inclusive=False)
    quotes = {c: stocks.get(c, {}).get(day, {}) for c in members}
    observed = breadth(members, quotes, halts[day])
    if day == DAY and snapshot["breadth"]:
        original = {c: v for c, v, _ in snapshot["breadth"]["inputs"]}
        if sorted(members) != snapshot["breadth"]["members"] or any(
            quotes[c].get("pct_chg") != original[c] for c in members
        ):
            raise ValueError("two independent extracts disagree on 25 July")
    if observed["unexplained"]:
        observed["quality"] = "缺报价，统计仅限已观测成员"
    monthly = exposure(snapshot["evidence"]["holdings"])
    leaders = TOP if monthly and monthly["top_pct"] is not None else set()
    group = defaultdict(list)
    for c, industry in members.items():
        group[industry].append(quotes[c].get("pct_chg"))
    industry_turnover = [r.get("amount") for r in current.values()]
    turnover = [r.get("amount") for r in quotes.values() if numeric(r.get("pct_chg"))]
    total = (
        sum(turnover) if all(numeric(v) for v in turnover) and not observed["unexplained"] else None
    )
    leading = sum(quotes.get(c, {}).get("amount") or 0 for c in sorted(leaders))
    sector_change = {c: r.get("pct_change") for c, r in current.items()}
    sector_5 = {c: change(q, window) for c, q in markets.items()}
    own = sector_5[SW]
    controls = {
        "中证500": change(indexes["000905"], window),
        "中证1000": change(indexes["000852"], window),
        "食品饮料": sector_5["801120.SI"],
        "沪深300": snapshot["returns_5d_pct"]["market"],
    }
    sector_amount = (
        sum(industry_turnover) if all(numeric(a) and a > 0 for a in industry_turnover) else None
    )
    up_scope = distribution(sector_change.values())
    eligible = [x for x in sector_5.values() if numeric(x)]
    s = {
        "sector_returns": sector_change,
        "industry_breadth": up_scope,
        "industry_share": pct(current[SW].get("amount"), sector_amount),
        "rank_5d": 1 + sum(x > own for x in eligible)
        if len(eligible) == 31 and numeric(own)
        else None,
        "excess_5d": {k: relative(own, v) for k, v in controls.items()},
        "comparison_5d": controls,
        "stock_breadth": observed,
        "up_pct": pct(observed["up"], observed["observed"]),
        "sensitivity": breadth(alternates, quotes, halts[day]) if alternates != members else None,
        "member_changes": {
            c: [members[c], q.get("pct_chg"), q.get("amount")] for c, q in sorted(quotes.items())
        },
        "groups": {k: distribution(v) for k, v in group.items()},
        "outside_top": breadth(members.keys() - leaders, quotes, halts[day]) if leaders else None,
        "top": breadth(leaders & members.keys(), quotes, halts[day]) if leaders else None,
        "turnover_top_pct": pct(leading, total)
        if leaders <= members.keys()
        and leaders
        and all(numeric(quotes[c].get("amount")) for c in leaders)
        else None,
        "sector_amount": current[SW].get("amount"),
        "fund": monthly,
    }
    return s


def enrich(snapshots, tables, extra):
    data = lookup(tables, extra)
    days = calendar(tables)
    seen = set()
    for s in snapshots:
        s["rules"] = "appliance-2"
        s["information"] = ledger(s["day"], days)
        s["thesis"] = thesis_state(s["information"])
        s["new_evidence"] = [e["id"] for e in s["information"] if e["id"] not in seen]
        seen.update(s["new_evidence"])
        s["structure"] = at_close(s, tables, data)
