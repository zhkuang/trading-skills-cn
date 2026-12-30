"""Write case artifacts. No broker state or credentials are read."""

import csv
from datetime import datetime

from .assessment import comparison, diagnostics, fmt, structure_report, write_diary
from .dashboard import render
from .extend import load_extension
from .replay import walk
from .research import DAY, calendar, normalize, save_snapshot, slices
from .source import digest, load_batch, queries, write_once


def pct(value):
    return "未知" if value is None else f"{value:+.4f}%"


def daily_report(s):
    day = s["day"]
    lines = [
        f"# 家电以旧换新 · {day} 盘后观察",
        "",
        f"截止 {s['cutoff']} ｜ 历史公开资料重建 ｜ 快照 `{digest(s)[:12]}`",
        "",
        "**风险**　无真实账户或持仓输入，待核现有敞口，禁止新增。仅作研究。",
        "",
        "## 市场路径",
        "",
        "| 对象 | 当日涨跌 | 近 5 日价格变化 |",
        "|---|---:|---:|",
    ]
    for name, title in (("market", "沪深 300"), ("sector", "申万家电"), ("product", "家电 ETF")):
        row = s["series"][name].get(day, {})
        lines.append(
            f"| {title} | {pct(row.get('pct_change', row.get('pct_chg')))} | {pct(s['returns_5d_pct'][name])} |"
        )
    signal = {True: "触发", False: "未触发", None: "资料不足"}[s["market_candidate"]]
    lines.extend(["", f"行业近 5 日上涨且跑赢宽基的条件{signal}。相对强弱不足以说明政策贡献。"])
    b = s["breadth"]
    if b:
        r = b["sector"]
        m = b["listed"]
        lines.extend(
            [
                "",
                f"沪深名册 {m['roster']}，有涨跌幅 {m['observed']}，停牌缺行 {len(m['halted'])}，未解释缺行 {len(m['unexplained'])}，名册外报价 {len(b['extra_quotes'])}。",
                f"家电 {r['observed']} / {r['roster']} 有涨跌幅，{r['up']} 涨、{r['flat']} 平、{r['down']} 跌，中位数 {pct(r['median_pct'])}。",
            ]
        )
        day_pct = s["series"]["sector"].get(day, {}).get("pct_change")
        if day_pct is not None and day_pct < 0 and r["up"] > r["observed"] / 2:
            lines.append(
                "多数样本上涨而行业指数下跌。须核对权重贡献，不能把参与面直接当作 ETF 收益。"
            )
    elif "structure" not in s:
        lines.append("当日缺完整成员或行情分片，不判断个股扩散。")
    if "structure" in s:
        lines.extend(structure_report(s))
    lines.extend(["", "## 信息路径", ""])
    if "thesis" in s:
        lines.extend([s["thesis"], ""])
    for e in s["information"]:
        label = "**本日纳入** " if e.get("id") in s.get("new_evidence", []) else ""
        lines.append(f"- {label}[{e['published']}]({e['url']})　{e['summary']}")
    lines.extend(
        [
            "",
            "仅列人工核验的材料。只有发布日期时延后到下一交易日，未证明历史系统实收。",
            "",
            "## 工具与后续核查",
            "",
        ]
    )
    if b and b["basket"]:
        lines.append(
            f"当日申赎篮子中 {len(b['basket'])} 个正数量证券，{b['overlap']} 个在行业样本内。名称交集不能代表资金暴露。"
        )
    elif "structure" not in s:
        lines.append("未取得这个截面的申赎篮子，不估算成分覆盖。")
    fund = s.get("structure", {}).get("fund")
    if fund:
        lines.append(
            f"[6 月末持仓]({fund['source']})按 {fund['published']} 版披露。持仓市值占净资产 {fmt(fund['covered_pct'])}%，前三大 {fmt(fund['top_pct'])}%，六家整机相关公司 {fmt(fund['related_pct'])}%。历史持仓不代表当天精确权重或受补贴收入占比。"
        )
    e = s["evidence"]
    lines.extend(
        [
            f"已纳入的持仓披露行数 {len(e['holdings'])}，净值记录 {len(e['nav'])}，明确披露的权重记录 {len(e['weights'])}。不同披露版本不相加。",
            "观察需求是否提前释放、利润能否留在家电环节。若相对表现转弱，单独复核行情风险。缺乏同风格对照、完整信息流和历史权重，暂不判断独立因果或建议参与。",
        ]
    )
    return "\n".join(lines) + "\n"


def iso(d):
    return datetime.strptime(d, "%Y%m%d").date().isoformat()


def export_panel(out, tables, s):
    if not s["breadth"]:
        return
    members = s["breadth"]["members"]
    bars = slices(tables)
    master = {r["ts_code"]: r["list_date"] for r in tables["stocks_L"] + tables["stocks_D"]}
    folder = out / "panel"
    folder.mkdir()

    def csv_file(name, columns, rows):
        with (folder / name).open("x", encoding="utf8", newline="") as stream:
            writer = csv.writer(stream)
            writer.writerow(columns.split(","))
            writer.writerows(rows)

    csv_file("calendar.csv", "date", [[iso(DAY)]])
    csv_file(
        "membership.csv",
        "security_id,start_date,end_date,industry",
        [[code, iso(DAY), "", "申万家电"] for code in members],
    )
    csv_file(
        "master.csv",
        "security_id,symbol,security_type,listing_date,delisting_date,delisting_reason,terminal_outcome",
        [[c, c, "common_stock", iso(master[c]), "", "", ""] for c in members],
    )
    rows = []
    for code in members:
        if code in bars:
            r = bars[code]
            rows.append(
                [iso(DAY), code, r["open"], r["high"], r["low"], r["close"], round(r["vol"] * 100)]
            )
    csv_file("observations.csv", "date,security_id,open,high,low,close,volume", rows)
    manifest = {
        "contract": "research_panel",
        "schema_version": "1.0",
        "source": {
            "provider": "tushare-compatible",
            "dataset": "appliances-fixed-one-day",
            "retrieved_at": s["data_provenance"]["retrieved_at"],
        },
        "as_of_clock": {
            "timezone": "Asia/Shanghai",
            "observation_time": "close",
            "decision_rule": "same_day_close",
            "decision_time": "20:00",
            "availability_column": None,
            "availability": "assumed_from_decision_rule",
        },
        "universe": {
            "name": "SW appliances one day",
            "membership_file": "membership.csv",
            "security_master_file": "master.csv",
            "allowed_security_types": ["common_stock"],
            "membership_kind": "fixed_basket",
        },
        "observations_file": "observations.csv",
        "calendar_file": "calendar.csv",
        "corporate_actions": {
            "price_adjustment": "raw",
            "total_return": False,
            "delisting_returns": "not_applicable",
        },
        "period": {"start": iso(DAY), "end": iso(DAY)},
    }
    write_once(folder / "manifest.json", manifest)


def intervals(snapshots):
    """Post-hoc price decomposition. Never enters detection or risk decisions."""
    closes = {
        s["day"]: {
            name: s["series"][name].get(s["day"], {}).get("close")
            for name in ("market", "sector", "product")
        }
        for s in snapshots
    }
    windows = [
        ("20240725", "20240726", "加力文件发布后首个交易日"),
        ("20240726", "20240731", "从信息纳入至 7 月末"),
        ("20240731", "20240826", "7 月末至执行细化文件发布"),
        ("20240826", "20240923", "执行细化至 9 月下旬"),
        ("20240923", "20240930", "9 月末共同上涨窗口"),
    ]
    rows = []
    for start, end, label in windows:
        values = {}
        for name in ("market", "sector", "product"):
            a = closes.get(start, {}).get(name)
            b = closes.get(end, {}).get(name)
            values[name] = (b / a - 1) * 100 if a and b and a > 0 and b > 0 else None
        rows.append({"start": start, "end": end, "label": label, **values})
    return rows


def summary(log, scenarios, missing, windows):
    def price(v):
        return f"{v['day']} @ {v['price']}" if v else "—"

    first = next((x["day"] for x in log if x["market"]), "未观察到")
    info = next((x["day"] for x in log if "increase" in x["policy"]), "未知")
    lines = [
        "# 2024 年家电政策案例 · 事后模拟",
        "",
        f"覆盖 {log[0]['day']} 至 {log[-1]['day']}，共 {len(log)} 个交易日。缺少数据分片 {len(missing)} 个，详见 [覆盖检查](quality.json)。",
        f"窗口内首次满足市场条件为 {first}，加力政策按日期保守纳入为 {info}。两条线都以家电为已知研究对象，不能证明自动发现能力。",
        "",
        "## 行情在哪一段发生",
        "",
        "| 事后划分 | 收盘至收盘 | 沪深 300 | 申万家电 | 家电 ETF |",
        "|---|---|---:|---:|---:|",
        *[
            f"| {w['label']} | {w['start']} → {w['end']} | {pct(w['market'])} | {pct(w['sector'])} | {pct(w['product'])} |"
            for w in windows
        ],
        "",
        "以上为未复权价格变化，窗口为事后诊断，不能视作可获得的交易收益。没有同风格非受益对照，不能从时间重合推断政策造成涨跌。",
        "",
        "## 退出条件对照",
        "",
        "| 退出情景 | 入场信号 | 假设买入 | 退出触发 | 假设卖出 | 损益（元） | 模拟账户最大回撤 | 状态 |",
        "|---|---|---|---|---|---:|---:|---|",
    ]
    for name, x in zip(("逻辑或到期", "加行情条件", "再加风险上限"), scenarios, strict=True):
        trig = x["exit_trigger"]
        reason = "—" if not trig else trig["day"] + " " + "、".join(trig["reasons"])
        pnl = x["pnl_cny"] if x["pnl_cny"] is not None else "未知"
        lines.append(
            f"| {name} | {x['entry_trigger'] or '—'} | {price(x['entry'])} | {reason} | {price(x['exit'])} | {pnl} | {pct(x['max_drawdown_pct'])} | {x['status']} |"
        )
    lines.extend(
        [
            "",
            "假设资金 10 万元，买入 1000 份，双边各计 10 基点成本。触发后最早下一交易日按开盘价估算，日线无法证明可成交。20 个交易日到期，行情条件为行业 5 日相对收益转负，风险条件为 ETF 收盘较入场跌 3%。",
            "本例实际材料中未见撤销核心补贴的硬证伪事件，第一组以时间到期退出。最大回撤按每日收盘估值和卖出后净值计算，未观察盘中路径。仅用于检查规则，禁止解读为策略业绩。",
        ]
    )
    return "\n".join(lines) + "\n"


def build(batch, out, daily=None):
    records = load_batch(batch)
    tables = normalize(records)
    days = calendar(tables)
    required = [name for name, _, _, _ in queries()]
    missing = [name for name in required if name not in records]
    cal = tables["calendar"]
    expected = {
        datetime.fromordinal(datetime(2024, 7, 1).toordinal() + i).strftime("%Y%m%d")
        for i in range(92)
    }
    if (
        len(cal) != 92
        or {r["cal_date"] for r in cal} != expected
        or DAY not in days
        or any(str(r["is_open"]) not in {"0", "1"} for r in cal)
    ):
        raise ValueError("calendar range or opening status incomplete")
    provenance = {
        "schema_version": "1.0",
        "provider": "tushare-compatible",
        "endpoint": "appliances-public-reconstruction",
        "retrieved_at": max(r["retrieved_at"] for r in records.values()),
        "timezone": "Asia/Shanghai",
        "adjusted": False,
        "point_in_time": False,
        "survivorship_free": False,
        "corporate_actions_handled": False,
    }
    sources = {}
    extra = load_extension(batch, daily, sources=sources) if daily else None
    if sources:
        provenance["retrieved_at"] = max(
            [provenance["retrieved_at"], *(v["retrieved_at"] for v in sources.values())],
            key=datetime.fromisoformat,
        )
    snapshots, log, scenarios = walk(tables, provenance, extra)
    out.mkdir(parents=True, exist_ok=False)
    for s in snapshots:
        folder = out / "days" / s["day"]
        save_snapshot(s, folder)
        (folder / "review.md").write_text(daily_report(s), encoding="utf8")
    first = next(s for s in snapshots if s["day"] == DAY)
    export_panel(out, tables, first)
    audit = {
        "data_provenance": first["data_provenance"],
        "missing": missing,
        "sources": {
            k: {
                "api": v["api"],
                "digest": digest(v),
                "rows": len(v["data"]["items"]),
                "retrieved_at": v["retrieved_at"],
            }
            for k, v in records.items()
        },
        "bars_missing": {
            name: sorted(set(days) - {r["trade_date"] for r in tables.get(name, [])})
            for name in ("market", "product", "sector", "limits", "factor")
        },
        "coverage": {k: first["breadth"][k] for k in ("listed", "sector")}
        if first["breadth"]
        else None,
    }
    if extra is not None:
        audit["extension"] = write_diary(out, snapshots, extra, daily)
        audit["extension"]["sources"] = sources
    write_once(out / "quality.json", audit)
    write_once(out / "observations.json", log)
    write_once(out / "simulation.json", scenarios)
    windows = intervals(snapshots)
    write_once(out / "intervals.json", windows)
    registered_log = [r for r in log if r["day"] >= DAY]
    report = summary(registered_log, scenarios, missing, windows)
    if extra is not None:
        trials = comparison(snapshots)
        write_once(out / "entry-comparison.json", trials)
        report += diagnostics(snapshots, extra, tables, scenarios, trials)
    (out / "review.md").write_text(report, encoding="utf8")
    (out / "index.html").write_text(render(snapshots, scenarios), encoding="utf8")
