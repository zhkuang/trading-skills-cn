"""Two historical windows, dated evidence, decision pages and separate outcome files."""

import argparse
from pathlib import Path

from .assessment import fmt
from .persistence import MARKET, WINDOWS, classify, evaluate_window, follow
from .phase2 import decision
from .phase2_data import batch as previous_batch
from .phase3_cases import CASES, DIRECT, RECHECK
from .phase3_data import END, FUNDS, START, batch
from .replay import COST, scenario
from .research import change, numeric, save_snapshot, series
from .scan import match, prepare
from .source import digest, write_once

STATES = {"start": "新触发", "repeat": "持续满足", "lost": "刚失去条件", "absent": "仍未满足"}


def funds(key, tables, dates):
    code = FUNDS[key]
    raw = {k: tables[key + "_" + k] for k in ("product", "limits", "factor", "holdings")}
    if any(row["ts_code"] != code for rows in raw.values() for row in rows):
        raise ValueError("unexpected fund")
    return {k: series(raw, k, code, dates) for k in ("product", "limits", "factor")}, raw[
        "holdings"
    ]


def etf_change(prices, window):
    factors = [prices["factor"].get(d, {}).get("adj_factor") for d in window]
    if len(window) != 6 or not all(numeric(v) and v > 0 for v in factors) or len(set(factors)) != 1:
        return None
    return change(prices["product"], window)


def observe(key, frame, control, prices, holdings):
    case = CASES[key]
    s = decision(frame, case, FUNDS[key], prices, control, holdings)
    s["case"] = key
    s["instrument_role"] = "跳过，仅保留价格对照" if key == "debt" else "券商代理，限研究"
    s["product_5d"] = etf_change(prices, frame["window"])
    s["window"] = frame["window"]
    s["recheck"] = RECHECK[key]
    s["eligible_subset_pct"] = None
    if key == "swap" and any(e["id"] == "eligible" for e in s["information"]) and s["fund"]:
        pos = s["fund"]["positions"]
        if set(DIRECT) <= pos.keys():
            s["eligible_subset_pct"] = round(sum(pos[c] for c in DIRECT), 4)
    return s


def status(s):
    row = s["sector"]
    if row["state"] == "lost":
        return "先检查已有风险。即便政策还在执行，原市场条件已失效。"
    if not row["met"]:
        return "仅跟踪已公布的事实，等待价格重新确认。"
    if not any(x["id"] == "increase" for x in s["information"]):
        return "已见相对强势，尚未纳入主要文件。"
    if s["product_5d"] is None:
        return "产品路径待核，不估计可参与空间。"
    if s["product_5d"] <= 0:
        return "行业满足而产品未上涨，先复核持仓差异。"
    return "两个观察条件同时满足。需单独检验受益环节与已发生的价格反应。"


def note(s):
    row = s["sector"]
    f = s["fund"]
    lines = [
        f"# {s['day']} · {row['name']}",
        "",
        f"北京时间 20 点，历史重建。{s['instrument_role']}。无账户输入，禁止新增。",
        "",
        f"**{STATES[row['state']]}**　{status(s)}",
        "",
        f"近 5 日行业 {fmt(row['return_5d'])}%，ETF {fmt(s['product_5d'])}%。行业有 {row['strong_days']} 天上涨且跑赢沪深 300。此前五天是否触发过由当时收盘判断，不能当作成分股扩散。",
        f"当日 {s['up']}/31 个行业上涨。近 5 日行业排名 {row['rank']}/31。超额（百分点）　"
        + "　".join(f"{k} {fmt(v)}" for k, v in sorted(s["relative"].items())),
        "",
        "## 已公开的变化",
        "",
    ]
    lines.extend(
        [f"- [{e['published']}]({e['url']})　{e['summary']}" for e in s["information"]]
        or ["当前未纳入相关原文。"]
    )
    lines += ["", "## 产品和复核", ""]
    if f:
        lines.append(
            f"[{s['product']} 中报]({f['url']})　{f['note']} 6 月底前三大占净资产 {fmt(f['top3_pct'])}%。"
        )
    if s["eligible_subset_pct"] is not None:
        lines.append(
            f"6 月底中信证券、华泰证券、国泰君安和招商证券合计 {fmt(s['eligible_subset_pct'])}%。只核对四个同名持仓，不能推断实际使用比例。"
        )
    lines += [
        "",
        s["recheck"],
        "",
        "复核已有模拟持仓时，按原计划检查逻辑证伪、5 日相对转负、较买入价下跌 3% 和 20 日到期。触发后最早次日尝试执行。",
    ]
    return "\n".join(lines) + "\n"


def events(case, dates, names, data, prices):
    grouped = {}
    for _, publication, summary, url in case.events:
        d = next(d for d in dates if d > publication)
        grouped.setdefault(d, []).append({"published": publication, "summary": summary, "url": url})
    checks = []
    for day, items in grouped.items():
        i = dates.index(day)
        past = dates[i - 5 : i + 1]
        future = dates[i : i + 6]
        row = next(
            x for x in classify(dates, names, data, day)["ranking"] if x["code"] == case.sector
        )
        checks.append(
            {
                "day": day,
                "facts": items,
                "sector": row,
                "etf_before": etf_change(prices, past),
                "etf_after": etf_change(prices, future),
                "outcome": follow(dates, data, day, case.sector),
                "peers": {names[c]: change(data[c], future) for c in case.peers},
            }
        )
    return checks


def simulate(snaps, prices):
    trials = [scenario(snaps, m) for m in ("thesis", "market", "risk")]
    for t in trials:
        t.update(
            net_pct=None,
            post_exit=None,
            difference=None,
            trigger_close=None,
            execution_gap_pct=None,
            worst_close_pct=None,
        )
        if not t["exit"]:
            continue
        start = t["entry"]["price"] * (1 + COST)
        end = t["exit"]["price"] * (1 - COST)
        t["net_pct"] = round(100 * (end / start - 1), 5)
        trigger = prices["product"][t["exit_trigger"]["day"]]["close"]
        t["trigger_close"] = trigger
        t["execution_gap_pct"] = round(100 * (t["exit"]["price"] / trigger - 1), 5)
        held = [
            prices["product"][s["day"]]["close"]
            for s in snaps
            if t["entry"]["day"] <= s["day"] < t["exit"]["day"]
        ]
        t["worst_close_pct"] = round(100 * (min(held) / start - 1), 5)
        if not trials[0]["exit"]:
            continue
        t["difference"] = round(t["pnl_cny"] - trials[0]["pnl_cny"], 2)
        a, b = t["exit"]["day"], trials[0]["exit"]["day"]
        levels = [
            prices["product"].get(s["day"], {}).get("close") for s in snaps if a <= s["day"] < b
        ]
        if levels and all(numeric(v) and v > 0 for v in levels):
            t["post_exit"] = [
                round(100 * (v / t["exit"]["price"] - 1), 4) for v in (min(levels), max(levels))
            ]
    return trials


def case_run(key, panel, tables, frames, out):
    case = CASES[key]
    dates, names, data = panel
    prices, holdings = funds(key, tables, dates)
    prices.update(industry=data[case.sector], market=data[MARKET])
    control = match(dates, names, data, case.start, case.sector, case.peers)
    snaps = []
    for frame in frames:
        s = observe(key, frame, control, prices, holdings)
        folder = out / key / "days" / s["day"]
        save_snapshot(s, folder)
        (folder / "review.md").write_text(note(s), encoding="utf8")
        snaps.append(s)
    trials = simulate(snaps, prices)
    dates_in_case = {s["day"] for s in snaps}
    report = {
        "name": case.name,
        "code": FUNDS[key],
        "role": snaps[0]["instrument_role"],
        "days": len(snaps),
        "snapshots": {s["day"]: digest(s) for s in snaps},
        "control": control,
        "exposure": snaps[0]["fund"],
        "missing": {
            k: sorted(dates_in_case - set(prices[k])) for k in ("product", "factor", "limits")
        },
        "events": events(case, dates, names, data, prices),
        "trials": trials,
    }
    write_once(out / key / "results.json", report)
    return report


def build(prior, folder, out):
    sources = {"old": {}, "new": {}}
    a = previous_batch("scan", prior / "scan", sources=sources["old"])
    b = batch(folder, sources=sources["new"])
    panels = {"A": prepare(a), "B": prepare(b, start=START, end=END)}
    out.mkdir(parents=True, exist_ok=False)
    windows = {}
    cases = {}
    for label, (start, end) in WINDOWS.items():
        dates, names, data = panels[label]
        frames = [classify(dates, names, data, d) for d in dates if start <= d <= end]
        for frame in frames:
            save_snapshot(frame, out / label / frame["day"])
        windows[label] = evaluate_window(frames, dates, data)
        write_once(out / label / "outcomes.json", windows[label])
        if label == "A":
            cases = {key: case_run(key, panels[label], b, frames, out) for key in CASES}
    audit = {
        "sources": sources,
        "historical_reconstruction": True,
        "account_approval": False,
        "windows": {
            k: {
                "sessions": v["sessions"],
                "observations": len(v["rows"]),
                "unresolved": sum(r["continued"] is None for r in v["rows"]),
                "missing_open_path": sum(r["loss_3"] is None for r in v["rows"]),
            }
            for k, v in windows.items()
        },
    }
    write_once(out / "quality.json", audit)
    from .phase3_report import render

    render(out, windows, cases)


def main():
    parser = argparse.ArgumentParser(description="行业持续性与政策传导检验")
    commands = parser.add_subparsers(dest="action", required=True)
    commands.add_parser("fetch").add_argument("folder", type=Path)
    run = commands.add_parser("build")
    for arg in ("prior", "folder", "out"):
        run.add_argument(arg, type=Path)
    args = parser.parse_args()
    if args.action == "fetch":
        batch(args.folder, online=True)
        if not (args.folder / "manifest.json").exists():
            parser.error("incomplete batch, resume with same folder")
    else:
        build(args.prior, args.folder, args.out)


if __name__ == "__main__":
    main()
