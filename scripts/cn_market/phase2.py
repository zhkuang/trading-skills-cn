"""Run the pre-registered cross-case replay with separate decisions and outcomes."""

import argparse
from pathlib import Path

from .assessment import comparison, fmt
from .phase2_cases import CASES
from .phase2_data import BENCHMARKS, FUNDS, batch
from .replay import scenario
from .research import numeric, save_snapshot, series
from .scan import FIRST, LAST, at_day, evaluate, freeze_pick, match, outcome, verify_pick
from .source import digest, write_once


def fund_at(case, rows, day):
    if day <= case.report_date:
        return None
    visible = [
        r for r in rows if r["end_date"] == case.period and r["ann_date"] == case.report_date
    ]
    result = {
        "published": case.report_date,
        "period": case.period,
        "url": case.report,
        "note": case.exposure,
        "net_assets": case.assets,
        "top3_pct": None,
        "covered_pct": None,
        "positions": {},
    }
    if not visible:
        return result
    values = {r["symbol"]: r["mkv"] for r in visible}
    if len(values) != len(visible) or any(not numeric(x) or x < 0 for x in values.values()):
        raise ValueError("unreconciled holdings")
    positions = {k: round(v * 100 / case.assets, 5) for k, v in sorted(values.items())}
    result.update(
        positions=positions, covered_pct=round(100 * sum(values.values()) / case.assets, 4)
    )
    if len(values) >= 3:
        result["top3_pct"] = round(
            100 * sum(sorted(values.values(), reverse=True)[:3]) / case.assets, 4
        )
    return result


def information(case, day):
    return [
        {"id": kind, "kind": kind, "published": pub, "summary": note, "url": url}
        for kind, pub, note, url in case.events
        if pub < day
    ]


def decision(frame, case, code, prices, control, holdings):
    day = frame["day"]
    scores = {r["code"]: r for r in frame["ranking"]}
    row = scores[case.sector]
    sector = row["return_5d"]
    peers = [*case.peers, control["code"]] if control else list(case.peers)
    diffs = {scores[c]["name"]: round(sector - scores[c]["return_5d"], 6) for c in peers}
    diffs.update({c: round(sector - v, 6) for c, v in frame["benchmarks"].items()})
    return {
        "day": day,
        "cutoff": day + " 20:00 Asia/Shanghai",
        "series": {k: {day: v[day]} if day in v else {} for k, v in prices.items()},
        "sector": row,
        "up": frame["up"],
        "control": control,
        "relative": diffs,
        "product": code,
        "fund": fund_at(case, holdings, day),
        "market_candidate": row["met"],
        "excess_pp": row["excess_pp"],
        "information": information(case, day),
        "risk": {"allow_new": False, "account": "unknown"},
        "basis": "public_reconstruction",
    }


def note(s):
    row = s["sector"]
    fund = s["fund"]
    headlines = [f"- [{x['published']}]({x['url']})　{x['summary']}" for x in s["information"]]
    lines = [
        f"# {row['name']} · {s['day']} 盘后",
        "",
        "历史公开材料重建，截止北京时间 20 点。未接真实账户，禁止新增。",
        "",
        f"近 5 日行业 {fmt(row['return_5d'])}%，相对沪深 300 的收益差为 {fmt(row['excess_pp'])} 个百分点。行业排名 {row['rank']}/31，当日上涨行业 {s['up']}/31。",
        "市场观察条件" + ("满足。" if row["met"] else "未满足。"),
        "同窗超额（百分点）　"
        + "　".join(f"{k} {fmt(v)}" for k, v in sorted(s["relative"].items())),
        "",
        "## 截止当日可见的信息",
        "",
        *(headlines or ["登记材料暂无新增依据，不能推断没有消息。"]),
        "",
        f"## {s['product']} 产品核对",
        "",
    ]
    if fund:
        lines.extend(
            [
                f"[{fund['period']} 季报]({fund['url']})　{fund['note']}",
                f"同版接口持仓中前三大占净资产 {fmt(fund['top3_pct'])}%。持仓只代表报告期末。",
            ]
        )
    else:
        lines.append("尚未纳入对应报告，不以之后持仓判断当前覆盖。")
    missing = [k for k, v in s["series"].items() if s["day"] not in v]
    if missing:
        lines.append("当日缺行　" + "、".join(missing))
    lines += [
        "",
        "若后续没有相对强势，复核共同上涨、工具偏离和退出条件。禁止用后来的材料改写本页。",
    ]
    return "\n".join(lines) + "\n"


def run_case(root, out, key, case, dates, names, data, sources):
    instrument = FUNDS[key][0]
    tables = batch(key, root / key, sources=sources)
    if any(r["ts_code"] != instrument for rows in tables.values() for r in rows):
        raise ValueError("wrong instrument")
    days = [d for d in dates if case.start <= d <= case.end]
    control = match(dates, names, data, case.start, case.sector, case.peers)
    prices = {k: series(tables, k, instrument, days) for k in ("product", "limits", "factor")}
    prices["market"] = data[BENCHMARKS[0]]
    prices["industry"] = data[case.sector]
    snaps = []
    for d in days:
        s = decision(
            at_day(dates, names, data, d), case, instrument, prices, control, tables["holdings"]
        )
        folder = out / key / "days" / d
        save_snapshot(s, folder)
        (folder / "review.md").write_text(note(s), encoding="utf8")
        snaps.append(s)
    entries = comparison(snaps, start_day=case.start)
    anchored = any(event[0] == "increase" for event in case.events)
    exit_origin = "both" if anchored else "market"
    exits = [scenario(snaps, m, entry_path=exit_origin) for m in ("thesis", "market", "risk")]
    if not anchored:
        for trial in [entries[0], entries[2]]:
            trial["status"] = "未预设信息锚，不评价"
    for trial in entries:
        if trial["entry_trigger"]:
            trial["forward"] = outcome(dates, data, trial["entry_trigger"], case.sector, case.end)
    diary = [
        {
            "day": s["day"],
            "trigger": s["market_candidate"],
            "rank": s["sector"]["rank"],
            "excess_pp": s["excess_pp"],
            "events": [x["id"] for x in s["information"]],
            "snapshot": digest(s),
        }
        for s in snaps
    ]
    for item in exits:
        item["post_exit_range"] = None
        if item["exit"] and exits[0]["exit"]:
            a = item["exit"]["day"]
            b = exits[0]["exit"]["day"]
            levels = [prices["product"].get(d, {}).get("close") for d in days if a <= d < b]
            if levels and all(numeric(v) and v > 0 for v in levels):
                item["post_exit_range"] = [
                    round(100 * (v / item["exit"]["price"] - 1), 4)
                    for v in (min(levels), max(levels))
                ]
    first = next((s for s in snaps if s["market_candidate"]), None)
    check = None
    if first:
        start = first["day"]
        i = days.index(start)
        window = days[i : i + 6]
        if len(window) == 6:
            from .research import change

            product = change(prices["product"], window)
            factors = [prices["factor"].get(d, {}).get("adj_factor") for d in window]
            if not (all(numeric(f) and f > 0 for f in factors) and len(set(factors)) == 1):
                product = None
            check = {
                "from": start,
                "through": window[-1],
                "industry": change(prices["industry"], window),
                "product": product,
                "benchmarks": {c: change(data[c], window) for c in BENCHMARKS},
                "peers": {names[c]: change(data[c], window) for c in case.peers},
                "matched": change(data[control["code"]], window) if control else None,
            }
    result = {
        "name": case.name,
        "sector": case.sector,
        "instrument": instrument,
        "days": len(days),
        "control": control,
        "entries": entries,
        "exit_origin": exit_origin,
        "after_market_signal": check,
        "exits": exits,
        "bars_missing": {
            k: sorted(set(days) - set(prices[k])) for k in ("product", "limits", "factor")
        },
        "observations": diary,
        "exposure": snaps[0]["fund"],
    }
    write_once(out / key / "replay.json", result)
    return result


def build(root, lock, out):
    dates, names, data, pick, sources = verify_pick(root, lock)
    out.mkdir(parents=True, exist_ok=False)
    frames = [at_day(dates, names, data, d) for d in dates if FIRST <= d <= LAST]
    for f in frames:
        save_snapshot(f, out / "scan" / f["day"])
    report = evaluate(frames, dates, data)
    write_once(out / "outcomes.json", report)
    audit = {
        "sources": {"scan": sources},
        "days": len(dates),
        "scan_days": len(frames),
        "rows": len(report["rows"]),
        "point_in_time": False,
        "selection": digest(pick),
    }
    results = {}
    cases = dict(CASES)
    if "selected" in cases and (not pick or cases["selected"].sector != pick["ranking"][0]["code"]):
        raise ValueError("wrong selected case")
    for key, case in cases.items():
        audit["sources"][key] = {}
        results[key] = run_case(root, out, key, case, dates, names, data, audit["sources"][key])
    write_once(out / "quality.json", audit)
    from .phase2_report import render

    render(out, frames, report, results, pick)


def main():
    p = argparse.ArgumentParser(description="跨案例盘后研究")
    sub = p.add_subparsers(dest="action", required=True)
    fetch = sub.add_parser("fetch")
    fetch.add_argument("scope", choices=["scan", *FUNDS])
    build_cmd = sub.add_parser("build")
    for cmd in (fetch, sub.add_parser("select"), build_cmd):
        cmd.add_argument("root", type=Path)
        if cmd != fetch:
            cmd.add_argument("lock", type=Path)
        if cmd is build_cmd:
            cmd.add_argument("output", type=Path)
    args = p.parse_args()
    if args.action == "fetch":
        folder = args.root / args.scope
        batch(args.scope, folder, online=True)
        if not (folder / "manifest.json").exists():
            p.error("incomplete batch, resume with the same directory")
    elif args.action == "select":
        freeze_pick(args.root, args.lock)
    else:
        build(args.root, args.lock, args.output)


if __name__ == "__main__":
    main()
