"""Versioned two-slot comparison, independent of the sealed baseline picks."""

from .market_batch import BENCHMARKS
from .source import digest


def horizons(panel, day):
    dates, names, data = panel
    i = dates.index(day)
    out = {}
    for n in (5, 10, 20):
        if i < n:
            continue
        changes = {
            code: round(100 * (values[day]["close"] / values[dates[i - n]]["close"] - 1), 6)
            for code, values in data.items()
        }
        out[str(n)] = {
            "benchmarks": {c: changes[c] for c in BENCHMARKS},
            "industry": {
                name: dict(
                    change=changes[code],
                    excess=[round(changes[code] - changes[c], 6) for c in BENCHMARKS],
                )
                for code, name in names.items()
            },
        }
    return out


def compare(panel, row, signals, products, previous):
    day = row["day"]
    catalog = products or {}
    if catalog and catalog.get("day") != day:
        raise ValueError("产品与观察日不一致")
    frames = horizons(panel, day)
    ranks = row["frame"]["ranking"]
    themes = catalog.get("themes", [])
    previous_themes = {r["name"]: r for r in previous[-1]["themes"]} if previous else {}
    growth = []
    for t in themes:
        prior = previous_themes.get(t["name"])
        if not prior or prior["members"] != t["members"]:
            continue
        old = (prior.get("breadth") or {}).get("share")
        now = (t.get("breadth") or {}).get("share")
        if old is not None and now is not None and now > old:
            growth.append(t["industry"])
    market = row["picks"]["market"]
    fresh = list(
        dict.fromkeys(
            [lead["industry"] for lead in signals["leads"]]
            + [name for name in row["picks"]["info"] if name not in signals.get("withdraw", {})]
        )
    )
    blocked = {name for v in previous[-4:] for name in v["picks"]}
    tracked = {name for v in previous[-4:] for name in v["picks"]}
    continuing = [q["name"] for q in ranks if q["met"] and not q["new"]]
    updates = [
        q["name"]
        for q in ranks
        if q["name"] in tracked and q["name"] in fresh and q["name"] in growth
    ]
    # A new event with demonstrably broader participation is an update, never a second first discovery.
    picks = {}
    if updates:
        picks[updates[0]] = "原观察有新证据且参与面改善"
    lead = next((n for n in fresh if n not in blocked and n not in picks), None)
    if lead:
        picks[lead] = "信息先行" if lead not in market else "信息与市场同日出现"
    for name in market:
        if len(picks) == 2:
            break
        if name not in blocked and name not in picks:
            picks[name] = "市场新触发"
    relevant = list(dict.fromkeys([*picks, *tracked, *fresh, *market, *continuing]))
    timeline = {}
    for q in ranks:
        name = q["name"]
        if name not in relevant:
            continue
        if name in growth and q["met"]:
            stage = "持续扩散" if not q["new"] else "首次走强"
        elif q["new"]:
            stage = "首次走强"
        elif q["met"]:
            stage = "持续强势，扩散待核"
        elif name in tracked:
            stage = "价格转弱，逻辑待核"
        else:
            stage = "证据先行，价格未确认"
        timeline[name] = dict(
            stage=stage,
            rank=q["rank"],
            prior=name in tracked,
            news=name in fresh,
            broadened=name in growth,
        )
    compare_etfs = {}
    for name in dict.fromkeys([*picks, *row["picks"]["both"]]):
        eligible = [
            (code, item)
            for code, item in catalog.get("products", {}).items()
            if item["industry"] == name and item["coverage"] in ("direct", "proxy")
        ]
        eligible.sort(
            key=lambda t: (t[1]["coverage"] != "direct", -(t[1].get("amount_20d") or 0), t[0])
        )
        compare_etfs[name] = [code for code, _ in eligible[:2]]
    return dict(
        version="desk-v2",
        day=day,
        signals=digest(signals),
        picks=list(picks),
        why=picks,
        frames=frames,
        themes=themes,
        timeline=timeline,
        tools=compare_etfs,
        continuing=continuing,
        updates=updates,
        events=fresh,
        baseline=row["picks"]["both"],
        registry=catalog.get("registry"),
    )


def fmt(number):
    return "未知" if number is None else f"{number:+.2f}"


def percent(number):
    return "未知" if number is None else f"{number:.2f}%"


def render(state, result):
    v = result["v2"]
    notes = result["event_review"]
    catalog = state.get("products") or {}
    lines = ["## 重点方向与反证", "", notes["note"], ""]
    for industry, reason in notes.get("withdraw", {}).items():
        lines.append(f"- 撤回目录线索 · {industry} · {reason}")
    lines.append("快讯与公告　" + ("、".join(state["events"]["issues"]) or "已采集，完整性待核"))
    if not v["picks"]:
        lines.append("无新增复核对象。")
    for name in v["picks"]:
        lines.extend(["", f"### {name} · {v['why'][name]}", "", v["timeline"][name]["stage"]])
        for lead in notes["leads"] + result["row"]["review"]["leads"]:
            if lead["industry"] == name:
                lines.extend(
                    [
                        "",
                        f"- {lead['event']} · {lead['why']}",
                        f"- 反证　{lead['against']}",
                        f"- 核查　{lead['verify']}",
                    ]
                )
        for n in ("5", "10", "20"):
            if n not in v["frames"]:
                lines.append(f"- {n} 日数据不足")
                continue
            frame = v["frames"][n]["industry"][name]
            delta = " / ".join(fmt(x) for x in frame["excess"])
            lines.append(
                f"- {n} 日 {fmt(frame['change'])}%，相对沪深 300 / 中证 500 / 中证 1000 为 {delta} 个百分点"
            )
        for t in v["themes"]:
            if t["industry"] != name:
                continue
            b = t["breadth"] or {}
            label = f"{t['name']}（{t['basis']}）"
            if "share" in b:
                lines.append(
                    f"- {label}　{b['up']}/{b['expected']} 上涨，{b['beat']} 只跑赢沪深 300，中位数 {fmt(b['median_pct'])}%"
                )
            else:
                lines.append(f"- {label}　覆盖不全，参与面未知")
        if not v["tools"][name]:
            lines.append("- 暂无核实匹配的 ETF，不能推断市场上没有产品。")
        for code in v["tools"][name]:
            item = catalog["products"][code]
            diff = item["tracking_gap"]
            coverage = "直接覆盖" if item["coverage"] == "direct" else "部分代理"
            lines.append(
                f"- {code} · {coverage}，跟踪 {item['index']}，20 日均成交额（元）{item['amount_20d'] or '未知'}，5 / 20 日相对行业 {fmt(diff.get('5'))} / {fmt(diff.get('20'))} 个百分点。"
            )
            h = item.get("holdings", {})
            lines.append(
                f"- 前十占股票市值 {percent(h.get('top10_stock_pct'))}（披露 {h.get('published', '未知')}），当日折溢价 {percent(item['premium_pct'])}。申赎清单与持仓分别核验。"
            )
    lines.extend(
        [
            "",
            "## 跟踪待办",
            "",
            "持续走强前三　" + ("、".join(v["continuing"][:3]) or "无"),
            "转弱待复核　"
            + (
                "、".join(
                    n
                    for n, vv in v["timeline"].items()
                    if vv["prior"] and vv["stage"].startswith("价格转弱")
                )
                or "无"
            ),
            "上期核查　" + (result.get("previous_check") or "暂无"),
            "数据限制　" + ("、".join(catalog.get("warnings", [])) or "详见快照覆盖记录"),
            "",
            "[行业、主题及规则对照](scan/snapshot.json) · [信息分时目录](events.md)",
        ]
    )
    return lines
