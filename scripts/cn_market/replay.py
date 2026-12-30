"""Walk-forward observation log. Simulation is separate from frozen evidence."""

from .participation import enrich
from .research import DAY, calendar, freeze, numeric
from .source import digest

CASH = 100000
SIZE = 1000
COST = 0.001


def execution(snapshot):
    day = snapshot["day"]
    bar = snapshot["series"]["product"].get(day, {})
    limits = snapshot["series"]["limits"].get(day, {})
    price = bar.get("open")
    lo, hi = limits.get("down_limit"), limits.get("up_limit")
    if not all(numeric(v) and v > 0 for v in (price, lo, hi, bar.get("vol"))):
        return None
    return price if lo < price < hi else None


def scenario(snapshots, mode, *, entry_path="both"):
    if entry_path not in ("information", "market", "both"):
        raise ValueError("unknown entry path")
    result = {
        "mode": mode,
        "entry_trigger": None,
        "entry": None,
        "exit_trigger": None,
        "exit": None,
        "unfilled": [],
        "status": "无信号",
        "pnl_cny": None,
        "max_drawdown_pct": None,
    }
    peak = CASH
    drawdown = 0
    for i, s in enumerate(snapshots):
        d = s["day"]
        invalidated = any(e.get("kind") == "invalidate" for e in s["information"])
        if result["entry_trigger"] is None:
            informed = any(e["id"] == "increase" for e in s["information"])
            if (
                not invalidated
                and (entry_path == "information" or s["market_candidate"])
                and (entry_path == "market" or informed)
            ):
                result.update(entry_trigger=d, status="等待下一交易日")
            continue
        if result["entry"] is None:
            price = execution(s)
            if price is None or price * SIZE * (1 + COST) > CASH:
                result["unfilled"].append(d)
                result["status"] = "入场无法确认，取消本次模拟"
                return result
            start = i
            factor = s["series"]["factor"].get(d, {}).get("adj_factor")
            result["entry"] = {"day": d, "price": price}
            result["status"] = "持有至样本末，未实现"
        entry = result["entry"]["price"]
        if (
            not numeric(factor)
            or factor <= 0
            or s["series"]["factor"].get(d, {}).get("adj_factor") != factor
        ):
            result["status"] = "因子变化或缺失，停止估算"
            return result
        if result["exit_trigger"]:
            price = execution(s)
            if price is not None:
                pnl = round(SIZE * (price * (1 - COST) - entry * (1 + COST)), 2)
                result.update(
                    exit={"day": d, "price": price},
                    pnl_cny=pnl,
                    status="假设成交",
                    max_drawdown_pct=round(min(drawdown, (CASH + pnl) / peak - 1) * 100, 4),
                )
                return result
            result["unfilled"].append(d)
        close = s["series"]["product"].get(d, {}).get("close")
        if not numeric(close) or close <= 0:
            result["status"] = "持仓估值未知，停止估算"
            return result
        value = CASH + SIZE * (close - entry * (1 + COST))
        peak = max(peak, value)
        drawdown = min(drawdown, value / peak - 1)
        reasons = []
        if invalidated:
            reasons.append("逻辑证伪")
        if mode != "thesis" and s["excess_pp"] is not None and s["excess_pp"] < 0:
            reasons.append("行情转弱")
        if mode == "risk" and close <= entry * 0.97:
            reasons.append("价格损失")
        if i - start + 1 >= 20:
            reasons.append("时间到期")
        if reasons and not result["exit_trigger"]:
            result["exit_trigger"] = {"day": d, "reasons": reasons}
            result["status"] = "退出待执行，敞口保留"
    return result


def walk(tables, provenance, extra=None):
    snapshots = [
        freeze(tables, d, provenance) for d in calendar(tables) if extra is not None or d >= DAY
    ]
    if not snapshots:
        raise ValueError("missing observation period")
    if extra is not None:
        enrich(snapshots, tables, extra)
    log = []
    for s in snapshots:
        log.append(
            {
                "day": s["day"],
                "market": s["market_candidate"],
                "excess_pp": s["excess_pp"],
                "policy": [e["id"] for e in s["information"]],
                "snapshot": digest(s),
            }
        )
    study = [s for s in snapshots if s["day"] >= DAY]
    return snapshots, log, [scenario(study, m) for m in ("thesis", "market", "risk")]
