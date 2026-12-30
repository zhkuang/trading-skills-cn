"""Paper-only checks. An exit is a task, never an assumed fill."""

import re
from datetime import date

from .research import numeric


def valid_day(s):
    if not isinstance(s, str) or not re.fullmatch("[0-9]{8}", s):
        return False
    try:
        date.fromisoformat(s)
        return True
    except ValueError:
        return False


def filled(s):
    return isinstance(s, str) and bool(s.strip())


def symbol(s):
    return isinstance(s, str) and re.fullmatch(r"[0-9]{6}\.(SH|SZ)", s) is not None


def product(day, code, catalog):
    """Only a separately supplied, dated security master can identify an ETF."""
    if not symbol(code) or not isinstance(catalog, dict) or catalog.get("day") != day:
        return None
    products = catalog.get("products")
    item = products.get(code) if isinstance(products, dict) else None
    if not isinstance(item, dict):
        return None
    if (
        item.get("type") != "domestic_equity_etf"
        or item.get("status") != "listed"
        or type(item.get("t_plus")) is not int
        or item["t_plus"] != 1
        or not valid_day(item.get("list_date"))
        or item["list_date"] > day
        or not valid_day(item.get("known_on"))
        or item["known_on"] > day
        or not filled(item.get("source"))
        or not filled(item.get("index"))
        or item.get("delist_date") is not None
        and (not valid_day(item["delist_date"]) or item["delist_date"] <= day)
    ):
        return None
    return item


def available(day, position, item):
    lots = position.get("lots")
    cap = position.get("available_qty")
    if not item or not isinstance(lots, list) or not lots or type(cap) is not int or cap < 0:
        return None
    total = eligible = 0
    for lot in lots:
        if (
            not isinstance(lot, dict)
            or not valid_day(lot.get("bought_on"))
            or not item["list_date"] <= lot["bought_on"] <= day
        ):
            return None
        qty = lot.get("qty")
        if type(qty) is not int or qty <= 0:
            return None
        total += qty
        if lot["bought_on"] < day:
            eligible += qty
    if cap > total or position.get("qty", total) != total:
        return None
    return min(eligible, cap), total


def account(day, a, products=None):
    result = {"blocks": [], "tasks": [], "drawdown_pct": None, "checks": []}
    blocks = result["blocks"]
    if not isinstance(a, dict) or a.get("day") != day:
        blocks.append("缺少当日模拟账户，持仓退出待核实")
        return result
    if a.get("market_ok") is not True or not filled(a.get("market_basis")):
        blocks.append("市场条件未确认，复核市场依据")
    if a.get("overlap_ok") is not True:
        blocks.append("底仓与主题重叠风险待核实")
    until = a.get("cooldown_until")
    if "cooldown_until" not in a or until is not None and not valid_day(until):
        blocks.append("账户冷却状态未知")
    elif until and day <= until:
        blocks.append(f"冷却至 {until} 含当日，期满后重查")
    nav, peak, limit = (a.get(k) for k in ("nav", "peak", "max_drawdown_pct"))
    if not all(numeric(v) for v in (nav, peak, limit)) or not (
        0 < nav <= peak and 0 < limit <= 100
    ):
        blocks.append("净值、高水位或回撤限额待核实")
    else:
        dd = 100 * (peak - nav) / peak
        result["drawdown_pct"] = round(dd, 6)
        if dd >= limit:
            blocks.append("达到回撤限额，等待账户复核")
    for key, label in (("cash", "可用现金"), ("remaining_risk", "剩余风险额度")):
        if not numeric(a.get(key)) or a[key] <= 0:
            blocks.append(label + "不足或未知")
    positions = a.get("positions")
    if not isinstance(positions, list):
        blocks.append("持仓清单缺失")
        return result
    seen = set()
    for p in positions:
        if (
            not isinstance(p, dict)
            or not symbol(p.get("code"))
            or p.get("book") not in ("core", "satellite")
        ):
            blocks.append("持仓代码或归属不清，逐项复核")
            continue
        code = p["code"]
        if code in seen:
            blocks.append(code + " 重复或跨账，先核清归属")
        seen.add(code)
        sleeve = "底仓" if p["book"] == "core" else "主题"
        reasons = []
        item = product(day, code, products)
        if not item:
            blocks.append(code + " 当日产品身份或交易制度未知")
        price = item.get("close") if item and item.get("trade_date") == day else None
        stop = p.get("stop_close")
        price_failed = None
        if numeric(price) and numeric(stop) and price > 0 and stop > 0:
            price_failed = price <= stop
        quantities = available(day, p, item)
        if quantities is None:
            blocks.append(code + " 缺少可卖依据")
        elif quantities[0] < quantities[1]:
            blocks.append(f"{code} 仅可卖 {quantities[0]}/{quantities[1]} 份，未成交仍计风险")
        result["checks"].append(
            dict(
                code=code,
                book=p["book"],
                price_failed=price_failed,
                available_qty=quantities[0] if quantities else None,
                close=price,
                stop_close=stop,
            )
        )
        flags = dict(p, price_failed=True if p.get("price_failed") is True else price_failed)
        if result["drawdown_pct"] is not None and result["drawdown_pct"] >= limit:
            flags["risk_failed"] = True
        for key, label in (
            ("logic_failed", "逻辑证伪"),
            ("price_failed", "行情破位"),
            ("risk_failed", "风险触发"),
        ):
            if flags.get(key) is True:
                reasons.append(label)
            elif flags.get(key) is not False:
                reasons.append(label + "待核")
        if not valid_day(p.get("review_on")):
            reasons.append("复核日期未知")
        elif day >= p["review_on"]:
            reasons.append("复核到期")
        if reasons:
            timing = (
                f"可卖 {quantities[0]} 份，待核成交"
                if quantities and quantities[0] > 0
                else "不可卖或状态未知，继续计入风险"
            )
            result["tasks"].append(f"{sleeve} {code} · {'、'.join(reasons)} · {timing}")
    if result["tasks"]:
        blocks.append("先处理存量持仓待办")
    return result


def check_plan(day, review, a, risk, row, products=None):
    blocks = list(risk["blocks"])
    if not row["frame"]["complete"] or row["news"]["missing"]:
        blocks.append("研究材料缺失")
    if not review["watch"]:
        blocks.append("主动跳过")
    plan = review.get("plan")
    if not isinstance(plan, dict):
        return [*blocks, "ETF 覆盖与计划未核实"]
    item = product(day, plan.get("code"), products)
    if item and products.get("registry"):
        if item.get("coverage") != "direct" or item.get("premium_pct") is None:
            blocks.append("未核实直接覆盖或当日折溢价")
        limits = item.get("limits") or {}
        if (
            not all(numeric(limits.get(k)) and limits[k] > 0 for k in ("up_limit", "down_limit"))
            or not numeric(item.get("close"))
            or not limits["down_limit"] < item["close"] < limits["up_limit"]
        ):
            blocks.append("限价依据缺失或触及边界")
    if (
        not item
        or item.get("industry") != review["watch"]
        or plan.get("coverage") != "direct"
        or plan.get("industry") != review["watch"]
    ):
        blocks.append("未确认直接覆盖目标的境内 ETF")
    if item and (
        item.get("trade_date") != day
        or not numeric(item.get("close"))
        or item["close"] <= 0
        or not numeric(item.get("amount_20d"))
        or item["amount_20d"] <= 0
    ):
        blocks.append("缺少当日价格或二十日流动性证据")
    if (
        not filled(plan.get("source"))
        or not valid_day(plan.get("known_on"))
        or plan["known_on"] >= day
    ):
        blocks.append("缺少此前已公开的产品证据")
    if not all(filled(plan.get(k)) for k in ("logic_exit", "price_exit", "risk_exit", "execution")):
        blocks.append("补全三类退出和成交约束")
    if not valid_day(plan.get("expires")) or plan["expires"] <= day:
        blocks.append("计划已过期或缺失有效期")
    if not risk["blocks"]:
        if any(p["code"] == plan.get("code") for p in a["positions"]):
            blocks.append("已有同一工具，禁止跨账或自动加仓")
        cost, loss = plan.get("total_cost"), plan.get("stress_loss")
        if not numeric(cost) or not 0 < cost <= a["cash"]:
            blocks.append("含费支出超过现金或未知")
        if not numeric(loss) or not 0 < loss <= a["remaining_risk"]:
            blocks.append("压力损失超额或未知")
    return blocks
