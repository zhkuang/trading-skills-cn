"""Point-in-time basket participation, conservative uncertainty and local impact."""

import re
from statistics import median

from .desk_risk import symbol
from .research import numeric


def panel(day, constituents, quotes, halts, benchmark, *, key_members=(), source_ok=True):
    """Only confirmed all-day suspensions without a traded quote leave the denominator."""
    stock = set()
    excluded = []
    cash = []
    errors = []
    for row in constituents:
        if row.get("trade_date") != day:
            continue
        code = row.get("con_code")
        qty = row.get("qty")
        if code == "XJ" and qty == 0:
            excluded.append(dict(code=code, qty=qty, reason="现金替代行"))
            continue
        if isinstance(code, str) and re.fullmatch(r"[0-9]{6}\.BJ", code):
            excluded.append(dict(code=code, qty=qty, reason="北交所股票，沪深样本范围外"))
            continue
        if not symbol(code) or not numeric(qty) or qty <= 0:
            excluded.append(dict(code=code, qty=qty, reason="非股票或非正数量"))
            if (symbol(code) and not numeric(qty)) or (
                not symbol(code) and numeric(qty) and qty > 0
            ):
                errors.append("成员身份或数量不明")
            continue
        if code in stock:
            errors.append("重复成员 " + code)
        stock.add(code)
        if row.get("sub_flag") in ("必须", "2", "4", "6", 2, 4, 6):
            cash.append(code)
    flags = {}
    for r in halts:
        c = r.get("ts_code")
        if r.get("trade_date") != day or c not in stock:
            continue
        kind = r.get("suspend_type")
        if kind == "R":
            tag = "resumed"
        elif kind == "S" and "suspend_timing" in r:
            tag = "intraday" if str(r["suspend_timing"] or "").strip() else "all_day"
        else:
            tag = "uncertain"
        flags.setdefault(c, set()).add(tag)
    if not stock:
        errors.append("缺当日有效成员")
    if not source_ok:
        errors.append("成员或行情批次未通过核验")
    if not numeric(benchmark):
        errors.append("统一基准缺失")
    quoted = {c: quotes[c] for c in sorted(stock) if numeric(quotes.get(c))}
    stopped = sorted(c for c, t in flags.items() if t == {"all_day"} and c not in quoted)
    if any(t == {"all_day"} and c in quoted for c, t in flags.items()):
        errors.append("全天停牌与报价冲突")
    eligible = sorted(stock - set(stopped))
    missing = sorted(set(eligible) - set(quoted))
    unknown_keys = bool(missing and (not key_members or set(missing).intersection(key_members)))
    if unknown_keys:
        errors.append("关键权重缺报价或权重不可知")
    if not eligible:
        errors.append("无可交易成员")
    n = len(eligible)
    beat = sorted(c for c, p in quoted.items() if numeric(benchmark) and p > benchmark)
    return dict(
        day=day,
        stock=sorted(stock),
        excluded=excluded,
        cash=sorted(cash),
        stopped=stopped,
        halts={k: sorted(t) for k, t in flags.items()},
        eligible=eligible,
        observed=len(quoted),
        expected=n,
        coverage=len(quoted) / n if n else None,
        missing=missing,
        beat=beat,
        up=sum(v > 0 for v in quoted.values()),
        median_pct=median(quoted.values()) if quoted else None,
        issues=sorted(set(errors)),
        bounds=[len(beat) / n, (len(beat) + len(missing)) / n]
        if n and numeric(benchmark)
        else None,
    )


def growth(before, now):
    """Require identical registered membership. Compare on the same tradeable subset."""
    if not before or not now:
        return dict(improved=None, reason="前后日缺失")
    res = dict(previous=before["coverage"], current=now["coverage"], improved=None)
    if before["stock"] != now["stock"]:
        return dict(res, reason="换成分，环比未知")
    common = set(before["eligible"]) & set(now["eligible"])
    res["common"] = len(common)
    if not common or before["issues"] or now["issues"]:
        return dict(res, reason="成员、权重或成交证据不足")

    def bounds(frame):
        won = len(common.intersection(frame["beat"]))
        missing = len(common.intersection(frame["missing"]))
        return [won / len(common), (won + missing) / len(common)]

    a, b = bounds(before), bounds(now)
    res.update(old_bounds=a, new_bounds=b)
    if b[0] > a[1]:
        return dict(res, improved=True, reason="最低估计仍改善")
    if b[1] <= a[0]:
        return dict(res, improved=False, reason="未改善")
    return dict(res, reason="可能区间重叠")


def coverage(market_issues, packet, topics, products, risk, *, uncertain_seats=()):
    """Report full usability separately from the eligibility of the industry comparison."""
    affected = sorted(set(uncertain_seats))
    gaps = {k: v["reason"] for k, v in topics.items() if v.get("improved") is None}
    required = bool(not market_issues and not packet["issues"] and not affected)
    return dict(
        market=list(market_issues),
        information=packet["issues"],
        topics=gaps,
        tools=products,
        account=risk,
        affected=affected,
        comparable=required,
        complete=required,
        all_optional_present=not products and not gaps,
    )
