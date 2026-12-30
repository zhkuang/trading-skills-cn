"""Two independent information seals, deterministic comparison and a paper-only risk log."""

from datetime import datetime, timedelta

from . import (
    daily,
    desk_risk,
    events,
    phase6,
    trial,
    v3_breadth,
    v3_discovery,
    v3_news,
    v3_products,
)
from .market_batch import load
from .research import read_snapshot, save_snapshot
from .source import digest, write_once


def freeze(path, obj):
    if path.exists():
        if read_snapshot(path) != obj:
            raise ValueError("已冻结，拒绝改写 " + path.name)
    else:
        save_snapshot(obj, path)


def slots(profile, day):
    i = profile["sessions"].index(day)
    return profile["sessions"][i - 1] if i else profile["previous"]


def open_day(root, profile, day, wallet):
    reg = profile["registry"]
    path = root / "inputs" / day
    prior = slots(profile, day)
    issues = []
    batch = None
    try:
        market = path / "market"
        daily.paper_batch(day, market)
        panel = phase6.market_panel(market)
        if panel[0][-2] != prior or panel[1] != reg["industries"] or len(panel[0]) < 21:
            raise ValueError("日历、行业或历史不符")
        batch = digest(load(market / "manifest.json"))
    except (OSError, KeyError, ValueError, IndexError, TypeError):
        issues.append("行情、日历或分类缺失，暂停排名")
    raw = trial.product_batches(path)
    if not issues:
        catalog = v3_products.build(raw[-1] if raw else path / "empty", day, reg, panel)
    else:
        catalog = dict(
            day=day,
            registry=digest(reg),
            products={},
            gaps={c: ["行情待核"] for c in reg["products"]},
            themes=[],
            warnings=issues,
        )
    freeze(path / "products", catalog)
    if profile["sessions"].index(day) >= profile["observations"]:
        return
    folder = root / "book" / day
    if folder.exists():
        raise ValueError("日档已开启")
    packet = phase6.packet(dict(day=day, since=prior, window=1), root / "news")
    daily.check_time("paper", day, packet["reports"].values())
    box = dict(industries=sorted(reg["industries"].values()), packets=[packet])
    info = v3_news.window(root / "events", prior, day, reg["issuers"])
    risk = desk_risk.account(day, wallet, catalog)
    state = dict(
        day=day,
        profile=digest(profile),
        box=box,
        events=info,
        market=issues,
        batch=batch,
        products=digest(catalog),
        risk=risk,
        account=wallet,
        recorded_at=datetime.now(events.CN).isoformat(),
    )
    save_snapshot(state, folder / "inbox")
    write_once(
        folder / "ideas.json", dict(day=day, sources=phase6.fingerprint(packet), note="", leads=[])
    )
    lines = [
        "# " + day + " · 原目录独立初读",
        "",
        daily.risk_text(risk),
        "",
        "行业　" + "、".join(box["industries"]),
    ]
    for d, b in packet["reports"].items():
        lines.extend(
            ["", "## " + d, ""]
            + ([f"{i}. {title}" for i, title in enumerate(b["items"], 1)] if b else ["目录未取得"])
        )
    daily.page(folder / "inbox.md", "\n".join(lines))
    return folder / "inbox.md"


def previous(root, profile, day):
    i = profile["sessions"].index(day)
    result = []
    for d in profile["sessions"][max(0, i - 4) : i]:
        folder = root / "book" / d
        if not (folder / "scan").exists():
            result.append(None)
        else:
            result.append(read_snapshot(folder / "scan"))
    return result


def calculate(root, profile, state, ideas, notes):
    day = state["day"]
    box = state["box"]
    catalog = read_snapshot(root / "inputs" / day / "products")
    if state["profile"] != digest(profile) or state["products"] != digest(catalog):
        raise ValueError("登记或产品证据已变化")
    info = dict(inbox=digest(box), rows=phase6.review(box["packets"], box["industries"], [ideas]))
    v3_discovery.review(state["events"], box["industries"], notes, ideas)
    past = previous(root, profile, day)
    old = [r["row"]["picks"] if r and r["row"] else dict(both=[], market=[], info=[]) for r in past]
    recent = [r["v3"] if r else dict(picks=[], timeline={}, themes=[]) for r in past]
    gaps = list(state["market"])
    row = None
    saved = None
    if not gaps:
        market = root / "inputs" / day / "market"
        if digest(load(market / "manifest.json")) != state["batch"]:
            raise ValueError("市场批次变动")
        panel = phase6.market_panel(market)
        (row,) = phase6.decisions(panel, box, info, previous=old)
        saved = daily.history_slice(panel, day, 20)
        v = v3_discovery.diagnose(panel, row, notes, catalog, profile["registry"], recent)
        if not row["frame"]["complete"]:
            gaps.append("成交占比未知")
    else:
        early = [q["industry"] for q in notes["leads"]]
        v = dict(
            picks=[],
            baseline=[],
            early=early,
            tools={},
            topics={},
            themes=[],
            affected=[],
            timeline={},
            why={},
            market=[],
            ablation={},
        )
    if box["packets"][0]["missing"]:
        gaps.append("旧目录缺失")
    if any(not r or not r["row"] for r in past):
        gaps.append("四日冷却历史不完整")
    cover = v3_breadth.coverage(
        gaps,
        state["events"],
        v["topics"],
        catalog["gaps"],
        state["risk"]["blocks"],
        uncertain_seats=v["affected"],
    )
    return dict(
        day=day,
        input=digest(state),
        info=digest(ideas),
        signals=digest(notes),
        previous=[digest(r) for r in past],
        row=row,
        panel20=saved,
        v3=v,
        coverage=cover,
    )


def scan(root, profile, day):
    path = root / "book" / day
    state = read_snapshot(path / "inbox")
    ideas = load(path / "ideas.json")
    phase6.review(state["box"]["packets"], state["box"]["industries"], [ideas])
    freeze(path / "info", ideas)
    packet = state["events"]
    if not (path / "event_review.json").exists():
        daily.page(path / "events.md", v3_news.render(packet))
        daily.page(path / "events-all.md", v3_news.render(packet, True))
        write_once(
            path / "event_review.json",
            dict(day=day, sources=digest(packet), note="", leads=[], withdraw={}),
        )
        return path / "events.md"
    notes = v3_discovery.review(
        packet, state["box"]["industries"], load(path / "event_review.json"), ideas
    )
    freeze(path / "signals", notes)
    result = calculate(root, profile, state, ideas, notes)
    result["prepared_at"] = datetime.now(events.CN).isoformat()
    save_snapshot(result, path / "scan")
    write_once(
        path / "review.json",
        dict(
            day=day,
            scan=digest(result),
            watch=None,
            reason="",
            against="",
            next="",
            review_on="",
            abandon="",
            plan=None,
        ),
    )
    daily.page(path / "scan.md", brief(state, result, notes))
    return path / "scan.md"


def decision(state, result, catalog, review):
    day = state["day"]
    v = result["v3"]
    watch = review.get("watch")
    if (
        review["day"] != day
        or review["scan"] != digest(result)
        or watch is not None
        and watch not in v["picks"]
        or not all(
            desk_risk.filled(review.get(k)) for k in ("reason", "against", "next", "abandon")
        )
        or not desk_risk.valid_day(review.get("review_on"))
        or review["review_on"] <= day
    ):
        raise ValueError("需明确复核对象或跳过、理由、反证、下一步、日期与放弃条件")
    if not watch and review.get("plan") is not None:
        raise ValueError("跳过不能登记新增计划")
    plan = review.get("plan")
    if plan is not None and (not isinstance(plan, dict) or not desk_risk.symbol(plan.get("code"))):
        raise ValueError("计划须指向已核验工具")
    blocks = list(state["risk"]["blocks"])
    pending = False
    if result["row"]:
        blocks = desk_risk.check_plan(
            day, review, state["account"], state["risk"], result["row"], catalog
        )
        if plan:
            code = plan["code"]
            item = catalog["products"].get(code, {})
            if v["tools"][watch]["chosen"] != code:
                blocks.append("未使用事前首选工具")
            if item.get("premium_pct") is None and item.get("coverage") == "direct":
                pending = True
                blocks = [b for b in blocks if b != "未核实直接覆盖或当日折溢价"]
    if not result["coverage"]["comparable"]:
        blocks.append("两线材料有待核缺口")
    return dict(day=day, review=review, blocks=blocks, nav_pending=pending, allow_trade=False)


def brief(state, result, notes, entry=None):
    v = result["v3"]
    c = result["coverage"]
    lines = [
        "# " + state["day"] + " · 盘后研究与模拟",
        "",
        daily.risk_text(state["risk"]),
        "",
        "## 新事实与反证",
        "",
        notes["note"],
    ]
    for lead in notes["leads"]:
        lines.append(
            f"- {lead['industry']} · 事件 {lead['item']} · {lead['increment']} · {lead['impact']}。反证　{lead['against']}"
        )
    for k, why in notes.get("withdraw", {}).items():
        lines.append("- 撤回 " + k + " · " + why)
    lines.extend(["", "## 今日复核方向", ""])
    for name in v["picks"]:
        t = v["tools"][name]
        lines.append(
            f"- {name} · {v['why'][name]} · {v['timeline'][name]['style']} 五日超额 {v['timeline'][name]['excess']:+.2f} 个百分点"
        )
        lines.append(
            "  - "
            + (
                {
                    "proxy": "部分代理",
                    "direct": "直接覆盖",
                    "unknown": "证据未知",
                    "unavailable": "无合适工具",
                }[t["status"]]
            )
            + "　"
            + "、".join(t["codes"])
        )
        for code, p in t["comparison"].items():
            drift = p["tracking_gap"]
            lines.append(
                f"  - {code} {p['index']} · 日均 {p['amount_20d'] / 10000:.0f} 万元 · 5/20 日偏离 {drift.get('5')} / {drift.get('20')} 个百分点 · 前十占股票 {p['holdings']['top10_stock_pct']}% · {p['limitation']}"
            )
    if not v["picks"]:
        lines.append("无提名，保留到期复核。")
    if not c["comparable"]:
        lines.append(
            "不计入对照　" + "、".join((c["market"] + c["information"] + c["affected"])[:6])
        )
    lines.append(
        f"参与面未知 {len(c['topics'])} 项，产品待核 {len(c['tools'])} 项。详见 scan/snapshot.json。"
    )
    if entry:
        r = entry["review"]
        lines.extend(
            [
                "",
                "## " + (r["watch"] or "跳过") + " · " + r["reason"],
                "",
                r["against"],
                r["review_on"] + "　" + r["next"],
                "放弃条件　" + r["abandon"],
                "新增限制　"
                + "、".join(
                    entry["blocks"]
                    + (["正式净值待核"] if entry["nav_pending"] else [])
                    + ["仅研究，禁止下单"]
                ),
            ]
        )
    return "\n".join(lines) + "\n"


def close(root, profile, day):
    path = root / "book" / day
    state = read_snapshot(path / "inbox")
    result = read_snapshot(path / "scan")
    notes = read_snapshot(path / "signals")
    catalog = read_snapshot(root / "inputs" / day / "products")
    entry = decision(state, result, catalog, load(path / "review.json"))
    entry["recorded_at"] = datetime.now(events.CN).isoformat()
    save_snapshot(entry, path / "decision")
    daily.page(path / "desk.md", brief(state, result, notes, entry))
    return path / "desk.md"


def replay(root, profile, day):
    path = root / "book" / day
    state = read_snapshot(path / "inbox")
    result = read_snapshot(path / "scan")
    entry = read_snapshot(path / "decision")
    ideas = read_snapshot(path / "info")
    notes = read_snapshot(path / "signals")
    ref = events.cutoff(day)
    t = [
        events.local(s) for s in (state["recorded_at"], result["prepared_at"], entry["recorded_at"])
    ]
    if not ref <= t[0] <= t[1] <= t[2] or t[2].date() != ref.date():
        raise ValueError("时序异常")
    if any(events.local(x["available"]) > ref for x in state["events"]["items"]):
        raise ValueError("未来信息")
    catalog = read_snapshot(root / "inputs" / day / "products")
    if desk_risk.account(day, state["account"], catalog) != state["risk"]:
        raise ValueError("风险结果变化")
    if not state["market"]:
        raw = trial.product_batches(root / "inputs" / day)
        market = root / "inputs" / day / "market"
        daily.paper_batch(day, market)
        if catalog != v3_products.build(
            raw[-1] if raw else root / "inputs" / day / "empty",
            day,
            profile["registry"],
            phase6.market_panel(market),
        ):
            raise ValueError("产品原始证据变动")
    if state["events"] != v3_news.window(
        root / "events", slots(profile, day), day, profile["registry"]["issuers"]
    ):
        raise ValueError("事件实收证据变动")
    packet = phase6.packet(dict(day=day, since=slots(profile, day), window=1), root / "news")
    if state["box"]["packets"] != [packet]:
        raise ValueError("旧目录证据变动")
    computed = calculate(root, profile, state, ideas, notes)
    if result != dict(computed, prepared_at=result["prepared_at"]) or entry != dict(
        decision(state, result, catalog, entry["review"]), recorded_at=entry["recorded_at"]
    ):
        raise ValueError("离线复算不一致")
    v = result["v3"]
    coverage = result["coverage"]
    return dict(
        day=day,
        recorded=True,
        replayed=True,
        ready=coverage["complete"] and t[2] <= ref + timedelta(minutes=30),
        comparable=coverage["comparable"],
        baseline=v["baseline"],
        v3=v["picks"],
        tools=v["tools"],
        coverage=coverage,
        shadow=v.get("shadow"),
        status="已封存",
        seal=digest(entry),
    )
