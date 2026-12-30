"""Local review, available only after the two decision files have been sealed."""

import json
from pathlib import Path

LABELS = {"R": "简单规则", "M": "AI 初判", "K": "案例复核"}


def fmt(x):
    return "—" if x is None else f"{x:+.2f}"


def markdown(report):
    lines = [
        "# 第四阶段 · 同一批材料，三种判断",
        "",
        "次日开盘至第 5 日收盘，相对沪深 300 的差额以百分点计。跳过保留基准，贡献为零，不计命中。行业指数仅用于研究。",
        "",
        "| 方法 | 选择 | 跳过 | 全期均值 | 仅选择时均值 | 相对为正 | 收盘信号延续 | 曾跌 3% | 最低收盘相对开盘 % | 跳过时规则正 / 负 |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for key, t in report["totals"].items():
        lines.append(
            f"| {LABELS[key]} | {t['picks']} | {t['skips']} | {fmt(t['mean_active'])} | "
            f"{fmt(t['selected_active'])} | {t['positive']} | {t['continued']} | {t['losses']} | "
            f"{fmt(t['worst_close'])} | {t['skipped_rule_positive']} / {t['skipped_rule_negative']} |"
        )
    lines += [
        "",
        "信号延续要求从观察日收盘至第 5 日收盘上涨且跑赢沪深 300。跌幅检查使用此后五个收盘相对次日开盘的最低变化。",
        "",
        "| 配对 | 平均差 | 较好 / 较差 / 持平 | 前半 | 后半 | 贡献最大日 | 去掉该日 | 触线次数差 | 通过预设检查 |",
        "|---|---:|---:|---:|---:|---|---:|---:|---|",
    ]
    for c in report["comparisons"]:
        lines.append(
            f"| {c['arm']} − {c['base']} | {fmt(c['mean'])} | {c['better']} / {c['worse']} / {c['same']} | "
            f"{fmt(c['early'])} | {fmt(c['late'])} | {c['best_day']} | {fmt(c['without_best'])} | "
            f"{c['risk_difference']:+d} | {'是' if c['passes'] else '否'} |"
        )
    lines += [
        "",
        f"复核改变 {report['changed']} 次。仅供后续验证。同一 AI 顺序复核，无法分离经验、上下文和二次思考的影响。",
        "",
        "| 观察日 | R 简单规则 | M AI 初判 | K 案例复核 | 计分窗口 |",
        "|---|---|---|---|---|",
    ]
    for r in report["rows"]:
        choices = [f"{r['picks'][k] or '跳过'} {fmt(r['active'][k])}" for k in LABELS]
        lines.append(f"| {r['day']} | {' | '.join(choices)} | {r['entry']} 至 {r['end']} |")
    return "\n".join(lines) + "\n"


def render(out, report, frames, cards):
    payload = json.dumps(
        {"audit": report, "frames": frames, "cards": cards}, ensure_ascii=False, allow_nan=False
    ).replace("<", "\\u003c")
    template = Path(__file__).with_name("phase4.html").read_text("utf8")
    (out / "index.html").write_text(template.replace("__PAYLOAD__", payload), "utf8")
    (out / "review.md").write_text(markdown(report), "utf8")
