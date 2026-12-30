"""Version 3 instrument evidence. Independent product, industry and execution verdicts."""

from datetime import datetime, timedelta
from pathlib import Path

from . import instruments, v3_breadth
from .desk_risk import filled, product, valid_day
from .events import CN, cutoff, local
from .market_batch import load
from .research import numeric, read_snapshot, save_snapshot
from .source import digest, validate_table, write_once


def collect(folder, day, registry, reader, previous=None):
    def read(api, params, fields):
        if api in ("etf_sh_cons", "etf_sz_cons"):
            fields += ",qty,sub_flag"
        if api == "etf_basic":
            fields += ",list_status,index_code,etf_type"
        obj = reader(api, params, fields)
        validate_table(obj["data"], fields)
        # The shared collector can resume unchanged jobs. Extra fields remain in evidence.
        return dict(
            obj,
            fields=fields.split(",qty,sub_flag")[0].split(",list_status,index_code,etf_type")[0],
        )

    instruments.fetch_products(folder, day, registry, "gateway", reader=read, previous=previous)
    try:
        raw = reader(
            "suspend_d", dict(trade_date=day), "ts_code,trade_date,suspend_type,suspend_timing"
        )
        rows = validate_table(raw["data"], raw["fields"])
        if len(rows) >= 5000 or any(r["trade_date"] != day for r in rows):
            raise ValueError("停牌表异常")
        write_once(folder / "halts.json", raw)
    except (OSError, TypeError, KeyError, ValueError):
        write_once(folder / "halts-error.txt.json", dict(api="missing"))


def source_tables(folder, day):
    tables, files, warnings = instruments.raw_tables(folder, day, "paper")
    halts = folder / "halts.json"
    if halts.exists():
        e = load(halts)
        if e["api"] == "suspend_d" and cutoff(day).replace(hour=15) <= local(
            e["retrieved_at"]
        ) <= cutoff(day):
            rows = validate_table(e["data"], "ts_code,trade_date,suspend_type,suspend_timing")
            if all(r["trade_date"] == day for r in rows) and len(rows) < 5000:
                tables["suspend_d"] = rows
                files[halts.name] = digest(e)
    if "suspend_d" not in tables:
        warnings.append("无可靠的当日停复牌表")
    return tables, files, warnings


def build(folder, day, registry, panel):
    dates, names, data = panel
    if dates[-1] != day:
        raise ValueError("产品证据日期不一致")
    tables, files, warnings = source_tables(folder, day)
    if (folder / "collection.json").exists():
        mark = load(folder / "collection.json")
        if mark["registry"] != digest(registry):
            raise ValueError("产品池版本变化")
    benchmark = data["000300.SH"][day]["pct_chg"]
    quotes = {}
    conflict = set()
    for r in tables.get("daily", []):
        c = r["ts_code"]
        if (
            r["trade_date"] != day
            or not numeric(r.get("pct_chg"))
            or not numeric(r.get("close"))
            or r["close"] <= 0
        ):
            continue
        if c in quotes and quotes[c] != r["pct_chg"]:
            conflict.add(c)
        quotes[c] = r["pct_chg"]
    for c in conflict:
        quotes.pop(c)
    products = {}
    gaps = {}
    byname = {v: k for k, v in names.items()}
    for code, meta in registry["products"].items():
        rows = [r for r in tables.get("etf_basic", []) if r["ts_code"] == code]
        if (
            not product(day, code, dict(day=day, products=registry["products"]))
            or len(rows) != 1
            or rows[0].get("list_status") != "L"
            or rows[0].get("list_date") != meta["list_date"]
            or rows[0].get("index_code") != meta["index_code"]
            or rows[0].get("etf_type") not in ("境内", "纯境内")
            or meta["industry"] not in byname
        ):
            gaps[code] = ["上市身份、指数或交易制度未确认"]
            continue
        try:
            q = instruments.stats(code, tables, dates, quotes, benchmark)
        except (ValueError, KeyError, TypeError, IndexError):
            gaps[code] = ["产品记录冲突或字段错误"]
            continue
        product_gaps = []
        if (
            not q.get("holdings")
            or len(q["holdings"]["top"]) != 10
            or q["holdings"]["top10_stock_pct"] is None
        ):
            product_gaps.append("未核实持仓")
        if not q["amount_20d"] or "20" not in q["returns"]:
            product_gaps.append("流动性或复权历史不足")
        if (
            not q["trade_date"]
            or not q["factor"]
            or not numeric(q.get("amount"))
            or q["amount"] <= 0
        ):
            product_gaps.append("收盘或复权无依据")
        if not all(numeric(v) and v > 0 for v in q["limits"].values()):
            product_gaps.append("缺限价")
        if product_gaps:
            gaps[code] = product_gaps
        underlying = data[byname[meta["industry"]]]
        q["tracking_gap"] = {
            k: round(
                v - 100 * (underlying[day]["close"] / underlying[dates[-int(k) - 1]]["close"] - 1),
                5,
            )
            for k, v in q["returns"].items()
        }
        q.pop("basket", None)
        q.pop("basket_members", None)
        products[code] = dict(meta, **q)
    themes = []
    for t in registry["themes"]:
        code = t.get("basket")
        if not code:
            themes.append(dict(t, participation=None))
            continue
        rows = [
            r
            for r in tables.get("etf_" + code[-2:].lower() + "_cons", [])
            if r.get("ts_code") == code
        ]
        known = products.get(code, {}).get("holdings", {})
        keys = known.get("top", []) if len(known.get("top", [])) >= 10 else []
        b = v3_breadth.panel(
            day,
            rows,
            quotes,
            tables.get("suspend_d", []),
            benchmark,
            key_members=keys,
            source_ok=code in products and len(rows) < 3000,
        )
        themes.append(dict(t, participation=b))
    return dict(
        day=day,
        registry=digest(registry),
        products=products,
        themes=themes,
        gaps=gaps,
        sources=files,
        warnings=warnings,
    )


def match(registry, catalog, names):
    matches = {}
    for name in names:
        registered = [code for code, p in registry["products"].items() if p["industry"] == name]
        usable = [
            code
            for code in registered
            if code in catalog["products"]
            and code not in catalog["gaps"]
            and catalog["products"][code]["coverage"] in ("direct", "proxy")
            and catalog["products"][code]["amount_20d"] >= registry["min_amount_cny"]
        ]
        usable.sort(
            key=lambda c: (
                catalog["products"][c]["coverage"] != "direct",
                -catalog["products"][c]["amount_20d"],
                c,
            )
        )
        status = (
            catalog["products"][usable[0]]["coverage"]
            if usable
            else "unknown"
            if any(c in catalog["gaps"] for c in registered)
            else "unavailable"
        )
        matches[name] = dict(
            status=status,
            codes=usable[:2],
            chosen=usable[0] if usable else None,
            registered=registered,
            gaps={
                c: catalog["gaps"].get(c, ["低于流动性门槛"]) for c in registered if c not in usable
            },
        )
    return matches


def append_nav(path, day, catalog, reader, only=None):
    """Append an independent, time-stamped post-cutoff receipt. Never touch the study."""
    if datetime.now(CN) <= cutoff(day):
        raise ValueError("研究尚未截止")
    rows = {}
    for code in sorted(set(only) if only is not None else catalog["products"]):
        q = catalog["products"][code]
        try:
            e = reader(
                "fund_nav", dict(ts_code=code, nav_date=day), "ts_code,nav_date,ann_date,unit_nav"
            )
            t = local(e["retrieved_at"])
            if e["api"] != "fund_nav" or e["params"] != dict(ts_code=code, nav_date=day):
                raise ValueError("净值来源错配")
            records = [
                r
                for r in validate_table(e["data"], e["fields"])
                if r["ts_code"] == code
                and r["nav_date"] == day
                and valid_day(r["ann_date"])
                and day <= r["ann_date"] <= t.strftime("%Y%m%d")
            ]
            premium = None
            if (
                cutoff(day) < t <= datetime.now(CN)
                and len(records) == 1
                and numeric(records[0]["unit_nav"])
                and records[0]["unit_nav"] > 0
                and numeric(q.get("close"))
                and q["close"] > 0
                and q["trade_date"] == day
            ):
                premium = round(100 * (q["close"] / records[0]["unit_nav"] - 1), 5)
            rows[code] = dict(entry=e, premium=premium)
        except (ValueError, KeyError, OSError, TypeError):
            rows[code] = dict(error="取数失败", premium=None)
    value = dict(
        day=day, products=digest(catalog), rows=rows, received=datetime.now(CN).isoformat()
    )
    target = Path(path) / day / digest(value)
    save_snapshot(value, target)
    return target


def execution(day, next_day, code, catalog, plan, risk, quote, nav=None):
    """A simulated next-session review. A reference NAV never overwrites formal NAV."""
    blocks = list(risk["blocks"])
    p = product(day, code, catalog)
    checks = dict(
        allow_trade=False, blocks=blocks, formal_premium=None, indicative_premium=None, code=code
    )
    if not p or code in catalog["gaps"] or p.get("coverage") != "direct":
        blocks.append("产品非直接覆盖或证据不足")
    if (
        not isinstance(plan, dict)
        or plan.get("code") != code
        or not all(
            filled(plan.get(k)) for k in ("logic_exit", "price_exit", "risk_exit", "execution")
        )
    ):
        blocks.append("缺已冻结计划或退出条件")
    if not valid_day(next_day) or next_day <= day or not isinstance(quote, dict):
        blocks.append("无次日核验")
        return checks
    try:
        start = cutoff(next_day).replace(hour=9, minute=30)
        seen = local(quote["received"])
        at = local(quote["as_of"])
        if not (
            start - timedelta(minutes=5) <= at <= seen <= start
            and seen <= datetime.now(CN)
            and quote["code"] == code
            and filled(quote["source"])
        ):
            raise ValueError("晚到或错误报价")
        bid, ask, iopv, low, high, amount = [
            quote[k] for k in ("bid", "ask", "iopv", "down_limit", "up_limit", "amount")
        ]
        if (
            not all(numeric(x) and x > 0 for x in (bid, ask, iopv, low, high, amount))
            or not low < bid <= ask < high
            or quote["suspended"] is not False
        ):
            raise ValueError("报价或成交约束")
        checks["indicative_premium"] = round(100 * (ask / iopv - 1), 6)
        if (
            not plan
            or not all(
                numeric(plan.get(k)) and plan[k] > 0
                for k in ("max_premium_pct", "max_spread_pct", "min_amount")
            )
            or abs(checks["indicative_premium"]) > plan["max_premium_pct"]
            or 100 * (ask / bid - 1) > plan["max_spread_pct"]
            or amount < plan["min_amount"]
        ):
            blocks.append("价差、流动性或参考溢价超限或未设定")
        if nav:
            receipt = read_snapshot(nav)
            if (
                receipt["day"] != day
                or receipt["products"] != digest(catalog)
                or local(receipt["received"]) > seen
            ):
                raise ValueError("净值回执版本或时间错误")
            checks["formal_premium"] = receipt["rows"][code]["premium"]
        elif p:
            checks["formal_premium"] = p.get("premium_pct")
        if checks["formal_premium"] is None:
            blocks.append("正式净值仍未知，待人工复核")
    except (ValueError, KeyError, OSError, TypeError, IndexError):
        blocks.append("报价、净值、时序或成交依据无法核实")
    return checks
