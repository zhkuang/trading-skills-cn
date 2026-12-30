"""Deterministic public-history reconstruction for the appliance pilot."""

import json
import math
import statistics
from datetime import datetime
from pathlib import Path

from scripts.evaluation_coverage import build_evaluation_coverage

from .source import (
    BENCH,
    DAY,
    ETF,
    QUOTE_PAGES,
    QUOTE_SIZE,
    ROSTER_PAGES,
    ROSTER_SIZE,
    SW,
    digest,
    validate_table,
    write_once,
)

POLICY = [
    (
        "plan",
        "20240313",
        "行动方案提出家电换新方向，3 月 13 日 19:46 已公开。",
        "https://www.miit.gov.cn/xwdt/szyw/art/2024/art_a2452750705944c2ac56ea809ba7f2aa.html",
    ),
    (
        "increase",
        "20240725",
        "8 类家电补贴 15%，高能效再加 5%。不能据此推算净新增需求。",
        "https://www.ndrc.gov.cn/xxgk/zcfb/tz/202407/t20240725_1391941.html",
    ),
    (
        "implementation",
        "20240826",
        "四部门细化央地衔接和执行安排，原比例不是第二次加码。",
        "https://app.www.gov.cn/govdata/gov/202408/26/518675/article.html",
    ),
]


def normalize(records):
    tables = {name: validate_table(row["data"], row["fields"]) for name, row in records.items()}
    tables["stocks_L"] = pages(tables, "active", ROSTER_PAGES, ROSTER_SIZE)
    return tables


def pages(tables, prefix, count, size):
    parts = [tables.get(f"{prefix}_{i}", []) for i in range(count)]
    if not all(len(r) == size for r in parts[:-1]) or not 0 < len(parts[-1]) < size:
        return []
    records = [r for part in parts for r in part]
    if len({r["ts_code"] for r in records}) != len(records):
        raise ValueError("overlapping pages")
    return records


def calendar(tables):
    days = sorted(r["cal_date"] for r in tables["calendar"] if str(r["is_open"]) == "1")
    if len(set(days)) != len(days) or not days:
        raise ValueError("invalid trading calendar")
    for value in days:
        datetime.strptime(value, "%Y%m%d")
    return days


def disclosed(ann, day, days):
    if not isinstance(ann, str) or len(ann) != 8 or not ann.isdigit():
        return False
    try:
        datetime.strptime(ann, "%Y%m%d")
    except ValueError:
        return False
    return any(ann < d <= day for d in days)


def events(day, days):
    return [
        {"id": i, "published": d, "summary": summary, "url": url}
        for i, d, summary, url in POLICY
        if (i == "plan" and d <= day) or disclosed(d, day, days)
    ]


def active(row, day):
    # Provisional exclusive out_date. A boundary must be independently checked.
    return bool(
        row["in_date"]
        and row["in_date"] <= day
        and (not row.get("out_date") or row["out_date"] > day)
    )


def domestic(code):
    return code.endswith((".SH", ".SZ"))


def price_map(rows, day):
    prices = {}
    for row in rows:
        code = row["ts_code"]
        if row["trade_date"] != day:
            raise ValueError("unexpected quote date")
        if not domestic(code) or (code == "302132.SZ" and day < "20250217"):
            continue
        if code in prices:
            raise ValueError(f"duplicate quote: {code}")
        prices[code] = row
    return prices


def numeric(v):
    return type(v) in (float, int) and math.isfinite(v)


def breadth(members, prices, suspended):
    outcomes = {}
    changes = []
    for code in sorted(members):
        v = prices.get(code, {}).get("pct_chg")
        if numeric(v):
            changes.append(v)
            outcomes[code] = None
        else:
            outcomes[code] = "suspended" if code in suspended else "missing_data"
    return {
        "roster": len(members),
        "observed": len(changes),
        "up": sum(v > 0 for v in changes),
        "flat": changes.count(0),
        "down": sum(v < 0 for v in changes),
        "median_pct": round(statistics.median(changes), 4) if changes else None,
        "halted": [k for k, v in outcomes.items() if v == "suspended"],
        "unexplained": [k for k, v in outcomes.items() if v == "missing_data"],
        "evaluation_coverage": build_evaluation_coverage(outcomes),
    }


def series(tables, name, code, days):
    result = {}
    for row in tables.get(name, []):
        d = row["trade_date"]
        if d not in days:
            continue
        if row["ts_code"] != code or d in result:
            raise ValueError(f"wrong symbol or duplicate: {name} {d}")
        result[d] = row
    return result


def change(quotes, days):
    if len(days) != 6:
        return None
    values = [quotes.get(d, {}).get("close") for d in days]
    if not all(numeric(v) and v > 0 for v in values):
        return None
    return round((values[-1] / values[0] - 1) * 100, 6)


def slices(tables):
    return price_map(pages(tables, "quote", QUOTE_PAGES, QUOTE_SIZE), DAY)


def universe(tables):
    if not all(tables.get(k) for k in ("stocks_L", "stocks_D", "industry_Y", "industry_N")):
        return None
    active_codes = set()
    if any(not r.get("delist_date") for r in tables["stocks_D"] if domestic(r["ts_code"])):
        return None
    for row in tables["stocks_L"] + tables["stocks_D"]:
        code = row["ts_code"]
        if (
            domestic(code)
            and row["list_date"]
            and row["list_date"] <= DAY
            and (not row.get("delist_date") or row["delist_date"] > DAY)
        ):
            active_codes.add("300114.SZ" if code == "302132.SZ" else code)
    industry = set()
    for row in tables["industry_Y"] + tables["industry_N"]:
        if row["l1_code"] != SW:
            raise ValueError("unexpected industry")
        if DAY in (row.get("in_date"), row.get("out_date")):
            return None
        if active(row, DAY):
            industry.add(row["ts_code"])
    return active_codes, active_codes & industry


def cross_section(tables):
    pools = universe(tables)
    quotes = slices(tables)
    if not pools or not quotes:
        return None
    listed, members = pools
    halted = {
        r["ts_code"]
        for r in tables.get("suspensions", [])
        if r["trade_date"] == DAY and r["suspend_type"] == "S"
    }
    basket = {
        r["con_code"]
        for r in tables.get("basket", [])
        if r["ts_code"] == ETF
        and r["trade_date"] == DAY
        and numeric(r["qty"])
        and r["qty"] > 0
        and domestic(r["con_code"])
    }
    if not members:
        return None
    return {
        "listed": breadth(listed, quotes, halted),
        "sector": breadth(members, quotes, halted),
        "extra_quotes": sorted(quotes.keys() - listed),
        "members": sorted(members),
        "basket": sorted(basket),
        "overlap": len(basket & members) if basket else None,
        "inputs": [[c, quotes.get(c, {}).get("pct_chg"), c in halted] for c in sorted(listed)],
    }


def freeze(tables, day, provenance=None):
    datetime.strptime(day, "%Y%m%d")
    days = [d for d in calendar(tables) if d <= day]
    if not days or days[-1] != day:
        raise ValueError("cutoff must be a declared trading day")
    hist = {}
    for name, code in (
        ("market", BENCH),
        ("sector", SW),
        ("product", ETF),
        ("limits", ETF),
        ("factor", ETF),
    ):
        hist[name] = series(tables, name, code, days[-6:])
    returns = {k: change(hist[k], days[-6:]) for k in ("market", "sector", "product")}
    factors = [hist["factor"].get(d, {}).get("adj_factor") for d in days[-6:]]
    if not all(numeric(v) and v > 0 for v in factors) or len(set(factors)) != 1:
        returns["product"] = None
    diff = None
    if returns["market"] is not None and returns["sector"] is not None:
        diff = round(returns["sector"] - returns["market"], 6)
    market_candidate = None if diff is None else diff > 0 and returns["sector"] > 0
    info = events(day, days)
    holdings = [
        r
        for r in tables.get("holdings", [])
        if r.get("ts_code") == ETF
        and r.get("end_date")
        and r["end_date"] <= day
        and disclosed(r.get("ann_date"), day, days)
    ]
    latest = max(((r["end_date"], r["ann_date"]) for r in holdings), default=None)
    holdings = sorted(
        [r for r in holdings if (r["end_date"], r["ann_date"]) == latest], key=lambda r: r["symbol"]
    )
    nav = [
        r
        for r in tables.get("nav", [])
        if r.get("ts_code") == ETF
        and r["nav_date"] <= day
        and disclosed(r.get("ann_date"), day, days)
    ]
    # No release timestamp for monthly weights. Do not treat them as known positions.
    weights = [
        r
        for r in tables.get("weights", [])
        if r["trade_date"] <= day
        and r.get("index_code") == "930697.CSI"
        and disclosed(r.get("ann_date"), day, days)
    ]
    provenance = {
        **(provenance or {}),
        "as_of": datetime.strptime(day, "%Y%m%d").date().isoformat(),
    }
    return {
        "case": "appliances-2024",
        "rules": "pilot-1",
        "day": day,
        "cutoff": datetime.strptime(day, "%Y%m%d").date().isoformat() + "T20:00:00+08:00",
        "basis": "public_reconstruction",
        "data_provenance": provenance or {},
        "window": days[-6:],
        "series": hist,
        "returns_5d_pct": returns,
        "excess_pp": diff,
        "market_candidate": market_candidate,
        "information": info,
        "evidence": {"holdings": holdings, "nav": nav, "weights": weights},
        "breadth": cross_section(tables) if day == DAY else None,
        "risk": {"account": "unknown", "allow_new": False, "positions_verified": False},
    }


def save_snapshot(snapshot, directory):
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=False)
    write_once(directory / "snapshot.json", snapshot)
    write_once(directory / "manifest.json", {"sha256": digest(snapshot), "schema_version": "1.0"})


def read_snapshot(directory):
    directory = Path(directory)
    snapshot = json.loads((directory / "snapshot.json").read_text(encoding="utf8"))
    manifest = json.loads((directory / "manifest.json").read_text(encoding="utf8"))
    if digest(snapshot) != manifest["sha256"]:
        raise ValueError("snapshot integrity check failed")
    return snapshot
