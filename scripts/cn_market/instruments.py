"""Convert dated product evidence into an offline ETF and theme comparison sheet."""

from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
from statistics import mean, median

from .desk_risk import product, symbol, valid_day
from .events import cutoff, local
from .market_batch import Reader, load
from .research import numeric
from .source import digest, validate_table, write_once


def fetch_products(folder, day, registry, provider, *, reader=None, previous=None):
    """Fetch only the registered products and their creation baskets. Reruns go into new folders."""
    if folder.exists():
        raise ValueError("产品取数目录已存在，重取需另开版本")
    folder.mkdir(parents=True)
    read = reader or Reader(provider)
    start = date.fromisoformat(day)
    failures = []
    retries = []
    reused = []
    if previous:
        mark = load(previous / "collection.json")
        if (
            mark["day"] != day
            or mark["registry"] != digest(registry)
            or mark.get("provider") != provider
        ):
            raise ValueError("产品补取来源不一致")

    def get(name, api, params, fields=""):
        if previous and (previous / (name + ".json")).is_file():
            old = load(previous / (name + ".json"))
            if (old["api"], old["params"], old["fields"]) != (api, params, fields):
                raise ValueError("产品分片参数变化")
            rows = validate_table(old["data"], fields)
            # Recheck the last page, a missing trading day and incomplete baskets.
            valid = bool(rows) and (
                api not in ("fund_daily", "fund_adj", "etf_limit", "etf_sh_cons", "etf_sz_cons")
                or any(r.get("trade_date") == day for r in rows)
            )
            if valid and not (api == "daily" and mark["missing"]):
                write_once(folder / (name + ".json"), old)
                reused.append(name)
                return rows
        try:
            try:
                entry = read(api, params, fields)
            except OSError:
                retries.append(name)
                entry = read(api, params, fields)
            rows = validate_table(entry["data"], fields)
            if not rows:
                failures.append(name + " 空表")
            elif api in (
                "fund_daily",
                "fund_adj",
                "etf_limit",
                "etf_sh_cons",
                "etf_sz_cons",
            ) and not any(r.get("trade_date") == day for r in rows):
                failures.append(name + " 缺当日")
            write_once(folder / (name + ".json"), entry)
            return rows
        except (ValueError, OSError, TypeError, KeyError):
            failures.append(name + " 取数失败")
            return []

    codes = set()

    def fetch_one(code):
        if not product(day, code, dict(registry, day=day)):
            return []
        get(
            "listed" + code[:6],
            "etf_basic",
            {"list_status": "L", "ts_code": code},
            "ts_code,list_date",
        )
        span = dict(
            ts_code=code, end_date=day, start_date=(start - timedelta(days=65)).strftime("%Y%m%d")
        )
        for api in ("fund_daily", "fund_adj", "etf_limit", "fund_nav", "fund_portfolio"):
            params = span
            if api == "fund_portfolio":
                params = dict(span, start_date=(start - timedelta(days=210)).strftime("%Y%m%d"))
            fields = {
                "fund_daily": "ts_code,trade_date,open,close,amount",
                "fund_adj": "ts_code,trade_date,adj_factor",
                "etf_limit": "ts_code,trade_date,up_limit,down_limit",
                "fund_nav": "ts_code,nav_date,ann_date,unit_nav",
                "fund_portfolio": "ts_code,ann_date,end_date,symbol,mkv,stk_mkv_ratio",
            }[api]
            get(code[:6] + api, api, params, fields)
        basket = get(
            "basket" + code[:6],
            "etf_" + code[-2:].lower() + "_cons",
            dict(ts_code=code, trade_date=day),
            "ts_code,trade_date,con_code",
        )
        return [x["con_code"] for x in basket if symbol(x.get("con_code"))]

    with ThreadPoolExecutor(max_workers=4) as workers:
        for members in workers.map(fetch_one, registry["products"]):
            codes.update(members)
    for theme in registry.get("themes", []):
        codes.update(theme.get("members", []))
    # Paginated market quotes, avoiding unsupported comma-separated security lists.
    if codes:
        for offset in range(0, 12000, 500):
            rows = get(
                "prices" + str(offset),
                "daily",
                dict(trade_date=day, limit=500, offset=offset),
                "ts_code,trade_date,close,pre_close,pct_chg",
            )
            codes.difference_update(x["ts_code"] for x in rows)
            if not codes or len(rows) < 500:
                break
    write_once(
        folder / "collection.json",
        dict(
            day=day,
            registry=digest(registry),
            provider=provider,
            reused=sorted(reused),
            origin=previous.name if previous else None,
            missing=sorted(codes),
            failures=sorted(failures),
            retried=sorted(retries),
        ),
    )


def raw_tables(folder, day, mode):
    tables = {}
    sources = {}
    warnings = []
    mark = folder / "collection.json"
    if mark.exists():
        meta = load(mark)
        if meta["day"] != day:
            raise ValueError("产品批次日期错误")
        warnings += meta["failures"]
    for path in sorted(folder.glob("*.json")):
        if path.name == "collection.json":
            continue
        e = load(path)
        if path.name == "public_quotes.json" and "content" in e:
            if mode != "replay":
                warnings.append("第三方补价仅作回放")
                continue
            sources[path.name] = digest(e)
            for line in e["content"].splitlines():
                q = line.split("~")
                if len(q) < 33 or not q[30].startswith(day) or q[30][8:12] < "1500":
                    continue
                code = q[2] + "." + line[2:4].upper()
                if not symbol(code) or line[4:10] != q[2] or not float(q[4]) > 0:
                    raise ValueError("补价证券身份错误")
                if abs(100 * (float(q[3]) / float(q[4]) - 1) - float(q[32])) > 0.011:
                    raise ValueError("补价涨幅不一致")
                tables.setdefault("fallback", []).append(
                    dict(ts_code=code, trade_date=day, pct_chg=float(q[32]))
                )
            warnings.append("申赎篮子含第三方收盘补价")
            continue
        if e.get("api") not in (
            "etf_basic",
            "fund_daily",
            "fund_adj",
            "etf_limit",
            "fund_nav",
            "fund_portfolio",
            "etf_sh_cons",
            "etf_sz_cons",
            "daily",
        ):
            continue
        stamp = local(e["retrieved_at"])
        if mode == "paper" and stamp > cutoff(day):
            warnings.append(path.name + " 晚到")
            continue
        if (
            mode == "paper"
            and e["api"] in ("daily", "fund_daily")
            and stamp < cutoff(day).replace(hour=15)
        ):
            warnings.append(path.name + " 早于收盘")
            continue
        sources[path.name] = digest(e)
        rows = validate_table(e["data"], e["fields"])
        if e["api"] == "fund_nav" and cutoff(day).replace(hour=15) <= stamp <= cutoff(day):
            for row in rows:
                row.setdefault("available_at", stamp.isoformat())
        tables.setdefault(e["api"], []).extend(rows)
    return tables, sources, warnings


def breadth(members, quotes, benchmark):
    if not members or len(set(members)) != len(members):
        return None
    values = [quotes[k] for k in members if k in quotes]
    result = dict(expected=len(members), observed=len(values))
    if len(values) == len(members):
        result.update(
            up=sum(x > 0 for x in values),
            beat=sum(x > benchmark for x in values),
            median_pct=round(median(values), 4),
            mean_pct=round(mean(values), 4),
            share=round(sum(x > benchmark for x in values) / len(values), 6),
        )
    return result


def unique(rows, key):
    out = {}
    for row in rows:
        if row[key] in out and row != out[row[key]]:
            raise ValueError("同一证券或日期出现不同版本 " + str(row[key]))
        out[row[key]] = row
    return out


def stats(code, tables, dates, quotes, market):
    day = dates[-1]

    def rows(api):
        return [r for r in tables.get(api, []) if r["ts_code"] == code]

    def series(api):
        return unique((r for r in rows(api) if r["trade_date"] in dates), "trade_date")

    prices = series("fund_daily")
    factors = series("fund_adj")
    limit = series("etf_limit").get(day, {})
    result = {
        "close": prices.get(day, {}).get("close"),
        "open": prices.get(day, {}).get("open"),
        "amount": prices.get(day, {}).get("amount"),
        "factor": factors.get(day, {}).get("adj_factor"),
        "trade_date": day if day in prices else None,
        "amount_20d": None,
        "returns": {},
        "limits": {k: limit.get(k) for k in ("up_limit", "down_limit")},
    }
    amounts = [prices.get(d, {}).get("amount") for d in dates[-20:]]
    if len(amounts) == 20 and all(numeric(x) and x >= 0 for x in amounts):
        result["amount_20d"] = round(1000 * mean(amounts), 2)
    for n in (5, 10, 20):
        part = dates[-n - 1 :]
        if len(part) != n + 1:
            continue
        values = []
        for d in part:
            close = prices.get(d, {}).get("close")
            adj = factors.get(d, {}).get("adj_factor")
            if not numeric(close) or close <= 0 or not numeric(adj) or adj <= 0:
                break
            values.append(close * adj)
        if len(values) == n + 1:
            result["returns"][str(n)] = round(100 * (values[-1] / values[0] - 1), 6)
    known = [
        r
        for r in rows("fund_portfolio")
        if valid_day(r.get("ann_date"))
        and valid_day(r.get("end_date"))
        and r["end_date"] <= r["ann_date"] < day
    ]
    if known:
        report = max((r["end_date"], r["ann_date"]) for r in known)
        holdings = unique([r for r in known if (r["end_date"], r["ann_date"]) == report], "symbol")
        top = sorted(
            (r for r in holdings.values() if numeric(r.get("mkv"))), key=lambda r: -r["mkv"]
        )[:10]
        weights = [r.get("stk_mkv_ratio") for r in top]
        result["holdings"] = dict(
            period=report[0],
            published=report[1],
            top=[r["symbol"] for r in top],
            top10_stock_pct=round(sum(weights), 3)
            if len(weights) == 10
            and all(numeric(v) and 0 <= v <= 100 for v in weights)
            and sum(weights) <= 100.1
            else None,
        )
    # A NAV for an earlier valuation date cannot establish today's premium.
    navs = [
        r
        for r in rows("fund_nav")
        if r.get("nav_date") == day
        and valid_day(r.get("ann_date"))
        and r["ann_date"] <= day
        and numeric(r.get("unit_nav"))
        and r["unit_nav"] > 0
    ]
    result["premium_pct"] = None
    if (
        len(navs) == 1
        and numeric(result["close"])
        and navs[0].get("available_at")
        and local(navs[0]["available_at"]) <= cutoff(day)
    ):
        result["premium_pct"] = round(100 * (result["close"] / navs[0]["unit_nav"] - 1), 4)
    members = [
        r["con_code"]
        for r in rows("etf_" + code[-2:].lower() + "_cons")
        if r["trade_date"] == day and symbol(r.get("con_code"))
    ]
    result["basket"] = breadth(members, quotes, market)
    result["basket_members"] = sorted(members)
    return result


def build(folder, day, registry, panel, mode):
    dates, names, data = panel
    dates = dates[: dates.index(day) + 1]
    tables, sources, warnings = raw_tables(folder, day, mode)
    if (folder / "collection.json").exists() and load(folder / "collection.json")[
        "registry"
    ] != digest(registry):
        raise ValueError("产品登记与原始采集不一致")
    quotes = {}
    for api in ("fallback", "daily"):
        rows = unique([r for r in tables.get(api, []) if r.get("trade_date") == day], "ts_code")
        for k, r in rows.items():
            if numeric(r.get("pct_chg")):
                quotes[k] = r["pct_chg"]
    market = data["000300.SH"][day]["pct_chg"]
    result = dict(
        day=day,
        registry=digest(registry),
        sources=sources,
        products={},
        themes=[],
        warnings=warnings,
    )
    for code, meta in registry["products"].items():
        if mode == "paper":
            listed = [r for r in tables.get("etf_basic", []) if r["ts_code"] == code]
            if len(listed) != 1 or listed[0].get("list_date") != meta["list_date"]:
                warnings.append(code + " 当日上市名录未确认")
                continue
        if (
            not product(day, code, dict(registry, day=day))
            or meta.get("industry") not in names.values()
            or meta.get("coverage") not in ("direct", "proxy", "unknown", "unavailable")
        ):
            warnings.append(str(code) + " 名录或映射失效")
            continue
        values = stats(code, tables, dates, quotes, market)
        if not values["trade_date"] or not values["amount_20d"] or "20" not in values["returns"]:
            warnings.append(code + " 价格、复权或流动性证据不足")
        if not values.get("holdings") or (values["basket"] or {}).get("share") is None:
            warnings.append(code + " 可知持仓或篮子参与面不足")
        parent = next(c for c, n in names.items() if n == meta["industry"])
        values["tracking_gap"] = {
            period: round(
                value
                - 100
                * (data[parent][day]["close"] / data[parent][dates[-int(period) - 1]]["close"] - 1),
                5,
            )
            for period, value in values["returns"].items()
        }
        keep = (
            "type",
            "list_date",
            "delist_date",
            "known_on",
            "index",
            "status",
            "t_plus",
            "source",
            "industry",
            "coverage",
        )
        result["products"][code] = {**{k: meta[k] for k in keep if k in meta}, **values}
    themes = registry.get("themes", [])
    if len(themes) > 12 or len({x["name"] for x in themes}) != len(themes):
        raise ValueError("细查池最多十二个且名称唯一")
    for t in themes:
        if (
            t.get("industry") not in names.values()
            or not valid_day(t.get("known_on"))
            or t["known_on"] > day
            or not t.get("source")
            or not t.get("name")
        ):
            raise ValueError("细分范围未经事前登记")
        if "basket" in t:
            b = result["products"].get(t["basket"], {})
            if b and b["industry"] != t["industry"]:
                raise ValueError("代理篮子与一级行业不一致")
            participation = b.get("basket")
            members = b.get("basket_members", [])
        else:
            members = t.get("members", [])
            participation = breadth(members, quotes, market)
        result["themes"].append(
            dict(
                name=t["name"],
                industry=t["industry"],
                source=t["source"],
                basis=t.get("basket", "事前成员"),
                breadth=participation,
                members=digest(sorted(members)),
            )
        )
    return result
