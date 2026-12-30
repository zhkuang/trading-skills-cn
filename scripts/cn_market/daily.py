"""A-share after-close research. Intake is separate from offline review."""

import argparse
from datetime import datetime, timezone
from pathlib import Path

from . import desk_v2, events, instruments
from . import phase6 as p
from .desk_risk import account, check_plan, filled, valid_day
from .market_batch import PROVIDERS, Reader, acquire
from .phase6_score import outcomes, summarize
from .research import read_snapshot, save_snapshot
from .source import digest, write_once


def fetch_inputs(day, market, news, *, since=None, lookback=20, provider="gateway", pool=None):
    dates = acquire(market, day, since=since, lookback=lookback, provider=provider, pool=pool)
    if pool is None:
        p.fetch(news, dates[-2], day)


def check_time(mode, day, sources):
    if mode != "paper":
        return
    cutoff = datetime.fromisoformat(day + "T20:00:00+08:00")
    if datetime.now(timezone.utc) < cutoff:
        raise ValueError("当日研究截止时刻未到")
    for s in sources:
        if s and datetime.fromisoformat(s["retrieved_at"]) > cutoff:
            raise ValueError("材料晚于截止时间，只能另建历史回放")


def paper_batch(day, market):
    # Validate availability only. No rankings or prices go to the information reader.
    sources = {}
    dates, _, _ = p.market_panel(market, sources=sources)
    check_time("paper", day, sources.values())
    close_at = datetime.fromisoformat(day + "T15:00:00+08:00")
    if dates[-1] != day or any(
        datetime.fromisoformat(s["retrieved_at"]) < close_at
        for s in sources.values()
        if s["api"] in ("sw_daily", "index_daily")
    ):
        raise ValueError("模拟跟踪需要截至观察日的收盘后行情")


def risk_text(risk):
    dd = risk["drawdown_pct"]
    return "\n".join(
        [
            "## 存量风险与待办",
            "",
            *["- " + t for t in risk["tasks"]],
            *[
                f"- {c['code']} · 收盘 {c['close'] if c['close'] is not None else '未知'} · 可卖份额 {c['available_qty'] if c['available_qty'] is not None else '未知'}"
                for c in risk.get("checks", [])
            ],
            "账户回撤　" + ("未知" if dd is None else f"{dd:.2f}%"),
            "账户限制　" + ("、".join(risk["blocks"]) or "无，仍需核查工具和计划"),
        ]
    )


def page(path, text):
    with path.open("x", encoding="utf8", newline="\n") as out:
        out.write(text.rstrip() + "\n")


def degraded(book, day, mode, a, products, reason):
    """Keep unsuccessful attempts separate from the immutable daily chain."""
    risk = account(day, a, products)
    payload = dict(
        day=day,
        mode=mode,
        risk=risk,
        reason=reason,
        allow_trade=False,
        recorded_at=datetime.now(timezone.utc).isoformat(),
    )
    folder = book / "attempts" / day / digest(payload)
    save_snapshot(payload, folder)
    page(
        folder / "status.md",
        f"# {day} · 数据未就绪，暂停新增风险\n\n{reason}\n\n" + risk_text(risk),
    )
    print(folder / "status.md")


def prior_folders(book, day, mode):
    # A paper draft left unfinished on a previous day is permanently unscored.
    # A decision directory, even a corrupt one, must always be checked.
    return sorted(
        x
        for x in book.glob("*")
        if valid_day(x.name) and x.name < day and (mode != "paper" or (x / "decision").exists())
    )


def start(book, day, market, news, mode, a, products=None, event_dir=None):
    folder = book / day
    if any(valid_day(x.name) and x.name >= day for x in book.glob("*")):
        raise ValueError("按日期追加，不能回填或覆盖旧判断")
    prior = prior_folders(book, day, mode)
    if prior:
        last = closed(prior[-1])
        if last["mode"] != mode:
            raise ValueError("历史回放和模拟跟踪需分账")
        old = read_snapshot(prior[-1] / "inbox")
        if ("events" in old) != (event_dir is not None):
            raise ValueError("不同规则版本需使用不同账本")
        if (
            mode == "paper"
            and event_dir is not None
            and (old.get("products") or {}).get("registry") != (products or {}).get("registry")
        ):
            raise ValueError("模拟期间不可更换登记池")
    risk = account(day, a, products)
    print(risk_text(risk))
    slots, names = p.schedule(market, [(day, day)])
    packet = p.packet(slots[0], news)
    check_time(mode, day, packet["reports"].values())
    if mode == "paper":
        paper_batch(day, market)
    box = {"packets": [packet], "industries": names}
    metadata = p.load(market / "manifest.json")
    if metadata.get("mode") == "derived-mixed-sources":
        risk["blocks"].append("临时补源，需正式日线核实")
    state = {
        "mode": mode,
        "box": box,
        "account": a,
        "products": products,
        "rules": "baseline-v1",
        "risk": risk,
        "batch": digest(metadata),
        "previous": digest(last) if prior else None,
    }
    if mode == "paper":
        state["recorded_at"] = datetime.now(timezone.utc).isoformat()
    if event_dir is not None:
        state["events"] = events.window(event_dir, slots[0]["since"], day)
        state["rules"] = "desk-v2"
        if state["events"]["issues"]:
            risk["blocks"].append("快讯或公告覆盖异常")
        if not products or not products.get("registry"):
            risk["blocks"].append("缺少产品池登记")
        elif products.get("warnings"):
            risk["blocks"].append("产品证据不完整或使用临时来源")
    save_snapshot(state, folder / "inbox")
    write_once(
        folder / "ideas.json",
        {"day": day, "sources": p.fingerprint(packet), "note": "", "leads": []},
    )
    lines = [f"# {day} · 信息初读", "", risk_text(risk), "", "行业范围　" + "、".join(names)]
    for d, report in packet["reports"].items():
        lines.extend(["", f"## {d}", ""])
        if report:
            lines.append(f"[目录原文]({report['url']})")
            lines.extend(f"{i}. {s}" for i, s in enumerate(report["items"], 1))
        else:
            lines.append("目录缺失，事件有无未知。")
    page(folder / "inbox.md", "\n".join(lines))
    print(folder / "inbox.md", folder / "ideas.json")


def scanned(folder):
    state = read_snapshot(folder / "inbox")
    info = read_snapshot(folder / "info")
    result = read_snapshot(folder / "scan")
    if (
        result["input"] != digest(state)
        or result["info"] != digest(info)
        or result["row"]["day"] != folder.name
        or "events" in state
        and (
            read_snapshot(folder / "signals") != result["event_review"]
            or digest(result["event_review"]) != result["v2"]["signals"]
        )
    ):
        raise ValueError("日档输入与扫描不一致")
    return state, result


def closed(folder):
    state, result = scanned(folder)
    entry = read_snapshot(folder / "decision")
    if entry["review"]["scan"] != digest(result) or entry["mode"] != state["mode"]:
        raise ValueError("判断与扫描不一致")
    return entry


def history(folder, dates, state):
    prior = prior_folders(folder.parent, folder.name, state["mode"])
    if state["previous"] != (digest(closed(prior[-1])) if prior else None):
        raise ValueError("上一份日档与登记不一致")
    i = dates.index(folder.name)
    rows = []
    expected = state["previous"]
    for old, day in zip(reversed(prior), reversed(dates[i - 4 : i])):
        if old.name != day:
            break
        if digest(closed(old)) != expected:
            raise ValueError("连续日档不一致")
        prev, s = scanned(old)
        expected = prev["previous"]
        rows.insert(0, s["row"])
    return rows


def history_slice(panel, day, lookback=10):
    dates, names, data = panel
    i = dates.index(day)
    window = dates[max(0, i - lookback) : i + 1]
    return {
        "dates": window,
        "names": names,
        "series": {c: [values[d] for d in window] for c, values in data.items()},
    }


def scan(folder, market):
    state = read_snapshot(folder / "inbox")
    box = state["box"]
    day = folder.name
    if digest(p.load(market / "manifest.json")) != state["batch"]:
        raise ValueError("行情批次发生变化")
    ideas = p.load(folder / "ideas.json")
    info = {"inbox": digest(box), "rows": p.review(box["packets"], box["industries"], [ideas])}
    if (folder / "info").exists():
        if read_snapshot(folder / "info") != info:
            raise ValueError("信息判断已锁定")
    else:
        save_snapshot(info, folder / "info")
    if "events" in state:
        packet = state["events"]
        draft = folder / "event_review.json"
        if not draft.exists():
            page(folder / "events.md", events.render(packet))
            write_once(draft, dict(day=day, sources=digest(packet), note="", leads=[], withdraw={}))
            print(folder / "events.md", draft)
            return
        notes = events.review(packet, box["industries"], p.load(draft))
        if not set(notes.get("withdraw", {})) <= {x["industry"] for x in ideas["leads"]}:
            raise ValueError("只可撤回本日目录提名")
        if not (folder / "signals").exists():
            save_snapshot(notes, folder / "signals")
        elif read_snapshot(folder / "signals") != notes:
            raise ValueError("当日事件判断已封存")
    sources = {}
    panel = p.market_panel(market, sources=sources)
    check_time(state["mode"], day, sources.values())
    prior = history(folder, panel[0], state)
    (row,) = p.decisions(panel, box, info, previous=[r["picks"] for r in prior])
    if row["day"] != day:
        raise ValueError("日档日期错误")
    updates = p.updates([*prior, row], len(prior))
    result = {
        "input": digest(state),
        "info": digest(info),
        "row": row,
        "updates": updates,
        "history": [r["day"] for r in prior],
        "previous_check": closed(folder.parent / prior[-1]["day"])["review"]["next"]
        if prior
        else None,
        "panel": history_slice(panel, day),
    }
    if "events" in state:
        past = [scanned(folder.parent / q["day"])[1]["v2"] for q in prior]
        result["event_review"] = notes
        result["v2"] = desk_v2.compare(panel, row, notes, state["products"], past)
        if state["mode"] == "paper":
            result["prepared_at"] = datetime.now(timezone.utc).isoformat()
        result["panel20"] = history_slice(panel, day, 20)
    save_snapshot(result, folder / "scan")
    write_once(
        folder / "review.json",
        {
            "day": day,
            "scan": digest(result),
            "watch": None,
            "reason": "",
            "against": "",
            "next": "",
            "plan": None,
        },
    )
    page(folder / "scan.md", brief(state, result))
    print(folder / "scan.md", folder / "review.json")


def brief(state, result, entry=None):
    row = result["row"]
    mode = "历史回放，采集可能晚于观察日" if state["mode"] == "replay" else "模拟跟踪"
    lines = [
        f"# {row['cutoff']} · {mode}",
        "",
        "仅供研究，不提供交易授权。",
        "",
        risk_text(state["risk"]),
    ]
    if entry:
        r = entry["review"]
        blocks = [x for x in entry["blocks"] if x not in state["risk"]["blocks"]]
        text = "仅提交人工复核"
        if entry["blocks"]:
            text = "暂停 · " + ("、".join(blocks[:3]) or "见上方账户限制")
            if len(blocks) > 3:
                text += f"（另 {len(blocks) - 3} 项见[决定记录](decision/snapshot.json)）"
        lines.extend(
            [
                "",
                "## 今日决定",
                "",
                "新增风险　" + text,
                "",
                f"优先复核　{r['watch'] or '跳过'} · {r['reason']}",
                "",
                "反证或替代解释　" + r["against"],
                "",
                "下次核对　" + r["next"],
            ]
        )
        plan = r.get("plan") or {}
        lines.extend(
            [
                "",
                f"ETF　{plan.get('code', '未指定')} · 覆盖 {plan.get('coverage', '未知')} · {plan.get('source', '无产品证据')}",
            ]
        )
    if "v2" in result:
        return "\n".join([*lines, "", *desk_v2.render(state, result)])
    continuing = [v["name"] for v in row["frame"]["ranking"] if v["met"] and not v["new"]]
    lines.extend(
        [
            "",
            "## 两条发现路径",
            "",
            *p.note(row, with_header=False).splitlines(),
            "",
            "## 已有观察的变化",
            "",
            "上期待核　" + (result["previous_check"] or "无连续前档"),
            "",
            "持续走强（按五日口径，最多列前三）　" + ("、".join(continuing[:3]) or "无"),
        ]
    )
    for u in result["updates"]:
        lines.append(
            f"- {u['name']} · {u['event']} · 信息 {u['info']}，市场 {u['market']} · "
            + ("本次入选" if u["new"] else "只更新，不重复提名")
        )
    lines.extend(
        [
            "",
            "连续前档　" + ("、".join(result["history"]) or "暂无，冷却重新起算"),
            "",
            f"行情批次 `{state['batch'][:12]}` · [当日证据](scan/snapshot.json)",
        ]
    )
    return "\n".join(lines)


def close(folder):
    state, result = scanned(folder)
    review = p.load(folder / "review.json")
    row = result["row"]
    picks = row["picks"]
    allowed = result["v2"]["picks"] if "v2" in result else [*picks["both"], *picks["cross"]]
    if (
        review["day"] != folder.name
        or review["scan"] != digest(result)
        or review["watch"] not in [None, *allowed]
        or not all(filled(review.get(k)) for k in ("reason", "against", "next"))
        or review.get("plan") is not None
        and not isinstance(review["plan"], dict)
    ):
        raise ValueError("核对扫描版本、候选、理由、反证和下一次检查")
    blocks = check_plan(
        folder.name, review, state["account"], state["risk"], row, state.get("products")
    )
    entry = {"mode": state["mode"], "review": review, "blocks": blocks, "allow_trade": False}
    if state["mode"] == "paper":
        entry["recorded_at"] = datetime.now(timezone.utc).isoformat()
    save_snapshot(entry, folder / "decision")
    page(folder / "brief.md", brief(state, result, entry))
    print(folder / "brief.md")


def week(book, day, market, since):
    sources = {}
    dates, names, data = p.market_panel(market, sources=sources)
    if day not in dates or since > day:
        raise ValueError("截止日需在行情内且不早于起点")
    dates = dates[: dates.index(day) + 1]
    panel = dates, names, data
    logs, groups, pending = [], [], []
    lines = [
        f"# 截至 {day} · 研究复盘",
        "",
        "观察次日开盘到第五日收盘，行业上涨且跑赢沪深 300 至少 3 个百分点算达标。行业表现不计入账户。",
        "",
    ]
    last_day = None
    for folder in sorted(book.glob("*")):
        d = folder.name
        if not valid_day(d) or not since <= d <= day:
            continue
        entry = closed(folder)
        state, result = scanned(folder)
        check_time(state["mode"], day, sources.values())
        if logs and state["previous"] != logs[-1]["seal"]:
            raise ValueError("日档断链")
        r = entry["review"]
        logs.append(
            {"day": d, "seal": digest(entry), "watch": r["watch"], "blocks": entry["blocks"]}
        )
        lines.append(
            f"- [{d}](../../{d}/brief.md) · {r['watch'] or '主动跳过'} · "
            + ("暂停新增" if entry["blocks"] else "待人工复核")
            + " · "
            + r["next"]
        )
        if d not in dates or dates.index(d) < 10:
            raise ValueError("请扩大行情范围或用 --since 指定起始日")
        if history_slice(panel, d) != result["panel"]:
            raise ValueError("历史行情修订，保留原判断，需另建版本")
        if dates.index(d) + 5 >= len(dates):
            pending.append(d)
            continue
        if not groups or dates[dates.index(d) - 1] != last_day:
            groups.append([])
        groups[-1].append(result["row"])
        last_day = d
    if not logs:
        raise ValueError("区间没有已封存的日档")
    lines.extend(["", "未满五日，暂不计分　" + ("、".join(pending) or "无")])
    summaries = []
    for rows in groups:
        paths = outcomes(panel, rows)
        summary = summarize(rows, paths)
        summaries.append({"summary": summary, "paths": paths, "days": [r["day"] for r in rows]})
        lines.extend(
            ["", f"## {rows[0]['day']} 至 {rows[-1]['day']} · {len(summary['episodes'])} 段", ""]
        )
        for arm, label in zip(p.ARMS, ("市场", "信息", "合并"), strict=True):
            t = summary["totals"][arm]
            capture = (
                f"捕获 {t['captured']} 段，漏掉 {t['missed']} 段"
                if t["captured"] is not None
                else "有缺页，捕获未知"
            )
            lines.append(
                f"- {label} · 有效提名 {t['n']} 次，达标 {t['hit']} 次，未达标 {t['false']} 次 · {capture}"
            )
        if summary["totals"]["both"]["missed"]:
            missed = [
                f"{e['start']} {e['name']}"
                for e in summary["episodes"]
                if "both" not in e["captured"]
            ]
            lines.extend(["", "漏报复核（按时间取前三段）　" + "、".join(missed[:3])])
        lines.extend(["", "### 每日优先复核对象", ""])
        for r, values in zip(rows, paths, strict=True):
            name = closed(book / r["day"])["review"]["watch"]
            if name:
                v = values[name]
                lines.append(
                    f"- {r['day']} 优先复核 {name} · 相对 {v['open_excess']:+.2f} 个百分点，最低收盘相对起点 {v['worst_close']:+.2f}%"
                )
    target = book / "reviews" / (since + "-" + day)
    save_snapshot(
        {
            "day": day,
            "logs": logs,
            "pending": pending,
            "windows": summaries,
            "batch": digest(p.load(market / "manifest.json")),
        },
        target,
    )
    page(target / "week.md", "\n".join(lines))
    print(target / "week.md")


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    sub = cli.add_subparsers(dest="action", required=True)
    instrument = sub.add_parser("products", help="按事前名录取数或离线构建 ETF 证据")
    instrument.add_argument("day")
    instrument.add_argument("--market", type=Path)
    instrument.add_argument("--registry", type=Path, required=True)
    instrument.add_argument("--raw", type=Path, required=True)
    instrument.add_argument("--out", type=Path, required=True)
    instrument.add_argument("--mode", choices=["replay", "paper"], required=True)
    instrument.add_argument("--fetch", action="store_true")
    instrument.add_argument("--provider", choices=list(PROVIDERS), default="gateway")
    intake = sub.add_parser("events", help="采集当日快讯及公告，或登记外部原文")
    intake.add_argument("day")
    intake.add_argument("--events", type=Path, default=Path("state/cn/events"))
    origin = intake.add_mutually_exclusive_group(required=True)
    origin.add_argument("--previous")
    origin.add_argument("--manual", type=Path)
    intake.add_argument("--provider", choices=list(PROVIDERS), default="gateway")
    for action in ("fetch", "risk", "open", "scan", "close", "week"):
        cmd = sub.add_parser(action)
        cmd.add_argument("day")
        if action not in ("fetch", "risk"):
            cmd.add_argument("--book", type=Path, default=Path("state/cn/desk"))
        if action in ("fetch", "open", "scan", "week"):
            cmd.add_argument("--market", type=Path)
        if action in ("fetch", "open"):
            cmd.add_argument("--news", type=Path, default=Path("state/cn/news"))
        if action in ("open", "risk"):
            cmd.add_argument("--risk", type=Path)
            cmd.add_argument("--products", type=Path)
        if action == "fetch":
            cmd.add_argument("--since")
            cmd.add_argument("--lookback", type=int, default=20)
            source = cmd.add_mutually_exclusive_group()
            source.add_argument("--provider", choices=list(PROVIDERS), default="gateway")
            source.add_argument("--pool", type=Path, help="本地导出，只读且不联网")
        if action == "open":
            cmd.add_argument("--mode", choices=["paper", "replay"], required=True)
            cmd.add_argument("--events", type=Path)
        if action == "week":
            cmd.add_argument("--since", required=True)
    a = cli.parse_args()
    day = a.day
    if not valid_day(day) or getattr(a, "since", None) is not None and not valid_day(a.since):
        cli.error("日期格式 YYYYMMDD")
    market = getattr(a, "market", None) or Path("state/cn/market") / day
    try:
        products = p.load(a.products) if getattr(a, "products", None) else None
        if a.action == "products":
            registry = p.load(a.registry)
            if a.fetch:
                instruments.fetch_products(a.raw, day, registry, a.provider)
            data = instruments.build(a.raw, day, registry, p.market_panel(market), a.mode)
            a.out.parent.mkdir(parents=True, exist_ok=True)
            write_once(a.out, data)
            print(a.out, len(data["products"]), data["warnings"])
        elif a.action == "events":
            if a.manual:
                print(events.manual(a.events, a.manual))
            elif valid_day(a.previous):
                print(events.collect(a.events, a.previous, day, Reader(a.provider)))
            else:
                cli.error("需提供上一交易日")
        elif a.action == "fetch":
            fetch_inputs(
                day,
                market,
                a.news,
                since=a.since,
                lookback=a.lookback,
                provider=a.provider,
                pool=a.pool,
            )
        elif a.action == "risk":
            print(risk_text(account(day, p.load(a.risk) if a.risk else None, products)))
        elif a.action == "open":
            wallet = p.load(a.risk) if a.risk else None
            try:
                start(a.book, day, market, a.news, a.mode, wallet, products, a.events)
            except (ValueError, KeyError, TypeError, OSError, IndexError) as error:
                if not (a.book / day).exists():
                    degraded(a.book, day, a.mode, wallet, products, str(error))
                raise
        elif a.action == "scan":
            scan(a.book / day, market)
        elif a.action == "close":
            close(a.book / day)
        else:
            week(a.book, day, market, a.since)
    except (ValueError, KeyError, TypeError, OSError, IndexError) as error:
        cli.error(str(error))


if __name__ == "__main__":
    main()
