"""Retrospective report. No outcome is used by the observation code."""

import json
from pathlib import Path

from .assessment import fmt
from .persistence import WINDOWS
from .phase3 import STATES

TITLES = {
    "start": "新触发",
    "multiple": "其中多日走强",
    "few": "其中少数日走强",
    "fresh": "此前五日未满足",
    "restart": "五日内重新满足",
    "repeat": "持续满足",
    "lost": "刚失去条件",
    "absent": "持续未满足",
}
METRICS = {
    "rate": "5 日延续比例",
    "loss_rate": "曾收盘亏损至少 3% 的比例",
    "open_return": "次日开盘至第 5 日收盘",
    "open_excess": "上述收益相对沪深 300",
    "worst_close": "期间最差收盘相对开盘",
}


def pct(x):
    return fmt(x) + "%" if x is not None else "未知"


def verdict(windows):
    results = [x["paired"] for x in windows.values()]
    if len(results) != 2 or not all(p["days"] for p in results):
        return "可比样本不足，保留原观察条件。"
    if not all(p["rate"]["gap"] > 0 for p in results):
        return "延续比例优势没有跨窗口复现。继续把走势作为观察线索。"
    if not all(p["loss_rate"]["gap"] is not None and p["loss_rate"]["gap"] <= 0 for p in results):
        return "延续比例更高，但下行风险未通过两窗检查。保留原观察条件。"
    return "两窗方向一致，只支持继续检验。不能从指数结果推出 ETF 可交易性。"


def summary(windows, cases):
    lines = [
        "# 第三阶段 · 行业持续性和政策传导",
        "",
        verdict(windows),
        "",
        "全期事后复核。新触发指昨日未满足、今日近 5 日行业上涨且超过沪深 300。多日组在过去 5 日中有至少 3 个交易日同时上涨并跑赢沪深 300。少数日组为其余新触发。",
        "",
    ]
    for key, study in windows.items():
        m = study["paired"]
        b = study["baseline"]
        lines.extend(
            [
                f"## {key}　{WINDOWS[key][0]} 至 {WINDOWS[key][1]}",
                "",
                f"{study['sessions']} 天，{len(study['rows'])} 个行业日。同日有两组的日期 {m['days']} 天，按日等权。无信号日 {len(study['no_signal'])} 天。详见[原始统计]({key}/outcomes.json)。",
                "",
                "| 每日等权指标 | 可比日 | 多日组 | 少数日组 | 差值（百分点） | 多日组数值更高的天数 |",
                "|---|---:|---:|---:|---:|---:|",
            ]
        )
        for field, title in METRICS.items():
            t = m[field]
            lines.append(
                f"| {title} | {t['days']} | {pct(t['multiple'])} | {pct(t['few'])} | {fmt(t['gap'])} | {t['positive']} |"
            )
        lines += [
            "",
            f"同日对照中，新触发与当日未满足的延续比例分别为 {pct(b['start_pct'])} 和 {pct(b['absent_pct'])}，共 {b['days']} 个可比日。",
            "",
            "下表按行业日计数。多日和少数日是一种拆分，首次和重启是另一种拆分，不可重复加总。",
            "",
            "| 状态 | 总数 | 后续可评 | 延续 | 比例 | 次日可评 | 触及损失比例 |",
            "|---|---:|---:|---:|---:|---:|---:|",
        ]
        for state, title in TITLES.items():
            r = study["groups"][state]
            lines.append(
                f"| {title} | {r['n']} | {r['known']} | {r['wins']} | {pct(r['rate'])} | {r['priced']} | {pct(r['loss_rate'])} |"
            )
    lines += [
        "",
        "延续按信号日收盘至随后第五个交易日收盘衡量，要求绝对上涨且跑赢沪深 300。开盘路径从次日开盘算起，只观察随后五个收盘。指数不可直接成交。风险比例越高越不利。",
        "",
    ]
    for key, c in cases.items():
        lines += [
            f"## {c['name']} · {c['code']}",
            "",
            c["role"] + "。同一可见日合并展示，连续节点的后续窗口存在重叠。",
            "",
            "| 可见日 | 当时的新增事实 | 行业已涨跌 | 产品已涨跌 | 随后行业 | 随后超额（百分点） | 随后 ETF |",
            "|---|---|---:|---:|---:|---:|---:|",
        ]
        for event in c["events"]:
            d = event["day"]
            facts = " ".join(
                f"[{e['published']}]({e['url']}) {e['summary']}" for e in event["facts"]
            )
            if d in c["snapshots"]:
                d = f"[{d}]({key}/days/{d}/review.md)"
            o = event["outcome"]
            lines.append(
                f"| {d} | {facts} | {pct(event['sector']['return_5d'])} | {pct(event['etf_before'])} | {pct(o.get('return_pct'))} | {fmt(o.get('excess_pp'))} | {pct(event['etf_after'])} |"
            )
        lines += [
            "",
            "上述各列以纳入日收盘为界，前后各五个交易日。[模拟记录及对照]("
            + key
            + "/results.json)",
            "",
            "| 退出 | 共同信号 | 假设买入 | 触发 | 假设卖出 | 净收益 | 损益（元） | 相对到期组（元） | 此后收盘范围 |",
            "|---|---|---|---|---|---:|---:|---:|---|",
        ]
        for title, t in zip(("逻辑或到期", "加行情", "加价格止损"), c["trials"], strict=True):
            trigger = t["exit_trigger"]

            def fill(k, t=t):
                return f"{t[k]['day']} @ {t[k]['price']}" if t[k] else "—"

            trigger = (
                trigger["day"] + " " + "、".join(trigger["reasons"]) if trigger else t["status"]
            )
            interval = " 至 ".join(pct(v) for v in t["post_exit"]) if t["post_exit"] else "—"
            lines.append(
                "| "
                + " | ".join(
                    [
                        title,
                        t["entry_trigger"] or "无",
                        fill("entry"),
                        trigger,
                        fill("exit"),
                        pct(t["net_pct"]),
                        fmt(t["pnl_cny"]),
                        fmt(t["difference"]),
                        interval,
                    ]
                )
                + " |"
            )
        lines.append("")
        for label, t in zip(("逻辑或到期", "加行情", "加价格止损"), c["trials"], strict=True):
            if t["exit"]:
                lines.append(
                    f"- {label}。触发日收盘 {t['trigger_close']:.3f} 元，到模拟卖价变动 {pct(t['execution_gap_pct'])}。持有期最低收盘相对含费买入价 {pct(t['worst_close_pct'])}。"
                )
    lines += [
        "",
        "模拟假设 10 万元，单笔 1000 份，单边 10 基点，净收益以含成本投入计算。收盘信号下一交易日开盘尝试，盘中路径不可核实。提前卖出后的变化按卖价到原到期卖出前一日的收盘范围计算。未实际交易。",
    ]
    return "\n".join(lines) + "\n"


def render(out, windows, cases):
    (out / "review.md").write_text(summary(windows, cases), encoding="utf8")
    payload = {
        "verdict": verdict(windows),
        "windows": {
            k: {
                "paired": x["paired"],
                "period": WINDOWS[k],
                "days": x["sessions"],
                "n": x["groups"]["start"]["n"],
            }
            for k, x in windows.items()
        },
        "cases": {
            k: {a: c[a] for a in ("name", "code", "role", "events", "trials")}
            for k, c in cases.items()
        },
        "states": STATES,
    }
    page = Path(__file__).with_name("phase3.html").read_text("utf8")
    (out / "index.html").write_text(
        page.replace(
            "/*DATA*/",
            json.dumps(payload, ensure_ascii=False, allow_nan=False).replace("<", "\\u003c"),
        ),
        encoding="utf8",
    )
