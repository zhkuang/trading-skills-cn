"""Daily research notes, audit totals and explicitly retrospective diagnostics."""

import csv
import json
from pathlib import Path
from statistics import mean

from .evidence import PRODUCTS, TOP
from .replay import COST, SIZE, scenario
from .research import DAY, numeric
from .source import digest, write_once


def fmt(v):
    return "未知" if v is None else f"{v:.2f}"


def structure_report(s):
    v = s["structure"]
    b = v["stock_breadth"]
    a = v["industry_breadth"]
    outside = v["outside_top"]
    lines = [
        "",
        "### 参与面与成交",
        "",
        f"申万一级行业 {a['up']} / {a['n']} 上涨，家电近 5 日排名 {v['rank_5d'] or '待核'} / 31。家电占可比行业成交额 {fmt(v['industry_share'])}%。",
        f"家电在册 {b['roster']}，有涨跌幅 {b['observed']}，上涨 {b['up']}，中位数 {fmt(b['median_pct'])}%。停牌缺行 {len(b['halted'])}，未解释 {len(b['unexplained'])}。",
        "家电 5 日超额（百分点）　"
        + "　".join(
            f"{name} {fmt(v['excess_5d'][name])}"
            for name in ("沪深300", "中证500", "中证1000", "食品饮料")
        ),
    ]
    if outside:
        lines.append(
            f"剔除已披露前三大后，{outside['up']} / {outside['observed']} 上涨。前三大占家电成员成交额 {fmt(v['turnover_top_pct'])}%。"
        )
    if v["sensitivity"]:
        z = v["sensitivity"]
        lines.append(
            f"分类切换日另按退出日不含计算，{z['up']} / {z['observed']} 上涨，不单凭当日变化判断扩散。"
        )
    if s["day"] < DAY:
        lines.append("政策加力前的观察期。只作对照，不进入模拟。")
    return lines


def write_diary(out, snapshots, extra, directory):
    manifest = json.loads((Path(directory) / "manifest.json").read_text(encoding="utf8"))
    daily = []
    for s in snapshots:
        v = s["structure"]
        stock = v["stock_breadth"]
        outside = v["outside_top"]
        m = v["industry_breadth"]
        daily.append(
            {
                "日期": s["day"],
                "行业上涨": m["up"],
                "行业有效": m["n"],
                "家电在册": stock["roster"],
                "有报价": stock["observed"],
                "停牌缺行": len(stock["halted"]),
                "未解释": len(stock["unexplained"]),
                "上涨": stock["up"],
                "下跌": stock["down"],
                "持平": stock["flat"],
                "上涨占比%": v["up_pct"],
                "中位数%": stock["median_pct"],
                "剔除前三大后上涨": outside["up"] if outside else None,
                "剔除前三大后样本数": outside["observed"] if outside else None,
                "前三大成交占比%": v["turnover_top_pct"],
                "家电成交占比%": v["industry_share"],
                "家电5日排名": v["rank_5d"],
                **{f"对{k}5日超额百分点": x for k, x in v["excess_5d"].items()},
                "市场条件": s["market_candidate"],
                "新增材料": "|".join(s["new_evidence"]),
                "逻辑复核": s["thesis"],
                "截止": s["cutoff"],
            }
        )
    with (out / "daily.csv").open("x", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(daily[0]))
        w.writeheader()
        w.writerows(daily)
    write_once(
        out / "market-path.json",
        [
            {
                "day": s["day"],
                "met": s["market_candidate"],
                "rank": s["structure"]["rank_5d"],
                "excess": s["structure"]["excess_5d"],
            }
            for s in snapshots
        ],
    )
    write_once(
        out / "information-path.json",
        [
            {
                "day": s["day"],
                "added": [e for e in s["information"] if e["id"] in s["new_evidence"]],
                "assessment": s["thesis"],
            }
            for s in snapshots
        ],
    )
    return {
        "manifest": digest(manifest),
        "files": len(extra),
        "days": len(daily),
        "industry_cells": sum(r["行业有效"] for r in daily),
        "industry_expected": len(daily) * 31,
        "member_days": sum(r["家电在册"] for r in daily),
        "quoted": sum(r["有报价"] for r in daily),
        "halted": sum(r["停牌缺行"] for r in daily),
        "missing": sum(r["未解释"] for r in daily),
        "boundary_days": [s["day"] for s in snapshots if s["structure"]["sensitivity"]],
        "first_day_crosscheck": "20240725"
        if next(s for s in snapshots if s["day"] == DAY)["breadth"]
        else None,
    }


def weights(rows):
    values = {r["con_code"]: r["weight"] for r in rows}
    if len(values) != len(rows) or abs(sum(values.values()) - 100) > 0.3:
        raise ValueError("cannot reconcile index weights")
    return [
        sum(values[k] for k in sorted(group)) if group <= values.keys() else None
        for group in (TOP, PRODUCTS)
    ]


def comparison(snapshots, *, start_day=DAY):
    """Post-hoc comparison. Same 20-session rule, no tuning on subsequent prices."""
    study = [s for s in snapshots if s["day"] >= start_day]
    by_day = {s["day"]: s for s in study}
    result = []
    for path in ("information", "market", "both"):
        trial = scenario(study, "thesis", entry_path=path)
        trial.update(path=path, net_pct=None, drawdown_pct=None, excess_pp=None, giveback_pct=None)
        result.append(trial)
        if not trial["exit"]:
            continue
        start, end = trial["entry"]["day"], trial["exit"]["day"]
        cost = trial["entry"]["price"] * (1 + COST)
        observations = [
            s["series"]["product"][s["day"]]["close"] for s in study if start <= s["day"] < end
        ]
        proceeds = trial["exit"]["price"] * (1 - COST)
        peak, dd = cost, 0
        for value in [*observations, proceeds]:
            peak = max(peak, value)
            dd = min(dd, value / peak - 1)
        net = 100 * (proceeds / cost - 1)
        trial.update(
            net_pct=round(net, 4),
            drawdown_pct=round(dd * 100, 4),
            giveback_pct=round(100 * (proceeds / peak - 1), 4),
        )
        a, b = [by_day[d]["series"]["market"].get(d, {}).get("open") for d in (start, end)]
        if all(numeric(v) and v > 0 for v in (a, b)):
            trial["excess_pp"] = round(net - 100 * (b / a - 1), 4)
    return result


def diagnostics(snapshots, extra, tables, scenarios, trials):
    by_day = {s["day"]: s for s in snapshots}
    lines = [
        "",
        "## 逐日核对",
        "",
        "另有 7 月 1 日至 24 日的前置观察期。查看 [逐日明细](daily.csv)、[独立市场记录](market-path.json)和[独立信息记录](information-path.json)。",
        "市场广度按申万一级行业计算，家电广度按沪深当期行业成员计算。7 月 25 日另用全市场股票日线逐一核对。",
        "",
        "| 收盘日 | 上涨行业 | 上涨家电股 | 剔除前三大后 | 家电成交占比 | 家电 5 日排名 | 比中证 500 | 比中证 1000 | 比食品饮料 |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for d in (
        "20240719",
        "20240724",
        "20240725",
        "20240726",
        "20240729",
        "20240730",
        "20240731",
        "20240805",
        "20240807",
        "20240815",
        "20240826",
        "20240827",
        "20240913",
        "20240923",
        "20240924",
        "20240926",
        "20240930",
    ):
        if d not in by_day:
            continue
        v = by_day[d]["structure"]

        def fraction(b):
            return f"{b['up']}/{b.get('n', b.get('observed'))}" if b else "—"

        cols = [
            d,
            fraction(v["industry_breadth"]),
            fraction(v["stock_breadth"]),
            fraction(v["outside_top"]),
            fmt(v["industry_share"]) + "%",
            str(v["rank_5d"] or "—"),
        ]
        cols.extend(fmt(v["excess_5d"][k]) for k in ("中证500", "中证1000", "食品饮料"))
        lines.append("| " + " | ".join(cols) + " |")
    lines.extend(
        [
            "",
            "后三列为家电指数与对照的 5 日收益差，单位为百分点。三类对照均不是严格的因果识别。",
            "",
            "## 参与面是否持续",
            "",
            "| 区间（含两端） | 交易日 | 家电多数上涨天数 | 家电 5 日跑赢宽基天数 | 31 行业多数上涨天数 | 日均家电成交占比 |",
            "|---|---:|---:|---:|---:|---:|",
        ]
    )
    for start, end in (
        ("20240719", "20240725"),
        ("20240726", "20240731"),
        ("20240801", "20240826"),
        ("20240827", "20240923"),
        ("20240924", "20240930"),
    ):
        group = [s for s in snapshots if start <= s["day"] <= end]
        if not group:
            continue

        def majority(v):
            return v["industry_breadth"]["up"] > 15 if v["industry_breadth"]["n"] == 31 else None

        def counted(xs):
            valid = [x for x in xs if x is not None]
            return f"{sum(bool(x) for x in valid)}/{len(valid)}"

        vs = [s["structure"] for s in group]
        a = counted([v["up_pct"] > 50 if v["up_pct"] is not None else None for v in vs])
        b = counted([s["excess_pp"] > 0 if s["excess_pp"] is not None else None for s in group])
        c = counted([majority(v) for v in vs])
        shares = [v["industry_share"] for v in vs if v["industry_share"] is not None]
        lines.append(
            f"| {start} 至 {end} | {len(group)} | {a} | {b} | {c} | {fmt(mean(shares) if shares else None)}% |"
        )
    lines.extend(
        [
            "",
            "## 工具口径复核（仅事后）",
            "",
            "前三大固定为二季报的美的、格力、海尔智家。六家整机相关公司另含海信家电、四川长虹、海信视像。该分类不包含全部相关公司，也不能推断其补贴业务收入比例。",
            "",
            "| 月末 | 指数成分数 | 前三大权重 | 六家权重 | 当日申赎篮子与指数交集 |",
            "|---|---:|---:|---:|---:|",
        ]
    )
    for wk, bk in (
        ("weights", "basket"),
        ("weight_08", "basket_20240830"),
        ("weight_09", "basket_20240930"),
    ):
        rows = tables[wk] if wk in tables else extra[wk]
        basket = tables[bk] if bk in tables else extra[bk]
        d = max(r["trade_date"] for r in rows)
        rows = [r for r in rows if r["trade_date"] == d]
        w1, w2 = weights(rows)
        codes = {
            r["con_code"]
            for r in basket
            if r["trade_date"] == d
            and r["qty"]
            and r["qty"] > 0
            and r["con_code"].endswith((".SZ", ".SH"))
        }
        overlap = str(len(codes & {r["con_code"] for r in rows})) if codes else "无同日篮子"
        lines.append(f"| {d} | {len(rows)} | {fmt(w1)}% | {fmt(w2)}% | {overlap} |")
    lines.append(
        "\n7 月 25 日篮子不能充当 7 月 31 日篮子。上表不回填月内日期。持仓按 6 月底基金净资产归一，不根据后来版本改写先前披露。"
    )
    lines.extend(
        [
            "",
            "## 风控复盘",
            "",
            "空仓对照的交易损益为 0，忽略现金利息。所有情景使用相同起点。下列路径只为核对提前退出的代价，不选择事后最高价。",
        ]
    )
    baseline = scenarios[0]["exit"]
    for x in scenarios[1:]:
        if x["exit"] and baseline and x["pnl_cny"] is not None:
            saved = x["pnl_cny"] - scenarios[0]["pnl_cny"]
            after = [s for s in snapshots if x["exit"]["day"] <= s["day"] < baseline["day"]]
            prices = [s["series"]["product"].get(s["day"], {}).get("close") for s in after]
            if prices and all(prices):
                path = [100 * (v / x["exit"]["price"] - 1) for v in prices]
                lines.append(
                    f"- {x['exit']['day']} 假设退出，相对到期组损益差 {saved:+.2f} 元。至到期卖出前一交易日，相对该退出价的后续收盘变化范围 {min(path):+.2f}% 至 {max(path):+.2f}%。"
                )
    lines.extend(
        [
            "",
            "## 先看到政策，还是等市场确认",
            "",
            f"事后补做的对照。都从 7 月 25 日开始，首次触发后次日开盘模拟买 {SIZE} 份。只看逻辑证伪或 20 日到期，单边成本 {COST * 10000:.0f} 基点。信息条件限全国加力文件，市场条件限行业 5 日上涨且跑赢沪深 300。",
            "",
            "| 观察条件 | 触发 | 假设买入 | 假设卖出 | 损益（元） | 持仓净收益 | 对沪深 300（百分点） | 持仓最大回撤 | 退出时距峰值 |",
            "|---|---|---|---|---:|---:|---:|---:|---:|",
        ]
    )
    for name, x in zip(("信息", "市场", "两者同时"), trials, strict=True):
        cols = [
            name,
            x["entry_trigger"] or "无",
            (x["entry"] or {}).get("day", "—"),
            (x["exit"] or {}).get("day", x["status"]),
            fmt(x["pnl_cny"]),
            fmt(x["net_pct"]) + "%",
            fmt(x["excess_pp"]),
            fmt(x["drawdown_pct"]) + "%",
            fmt(x["giveback_pct"]) + "%",
        ]
        lines.append("| " + " | ".join(cols) + " |")
    lines.append(
        "\n持仓收益按含买入费的实际投入计算。回撤用入场成本、持有日收盘和扣费卖出价计算，未观察盘中路径。宽基取相同买卖日的开盘指数变化。不同触发日会改变到期日，无法单独识别等待的影响。同日触发的两行只有一条独立路径。"
    )
    return "\n".join(lines) + "\n"
