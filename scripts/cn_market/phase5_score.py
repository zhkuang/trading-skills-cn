"""Only the post-seal step reads prices past each observation."""

import json
from statistics import mean

from .persistence import MARKET, follow
from .phase5 import AUTO, REGISTER, checked, evidence, inputs, manifest
from .phase5_data import ETF
from .research import numeric, read_snapshot
from .scan import at_day
from .source import digest, write_once


def product_path(dates, data, prices, day):
    i = dates.index(day)
    window = dates[i + 1 : i + 6]
    if len(window) != 5:
        return None
    factors = [prices["factor"].get(d, {}).get("adj_factor") for d in window]
    quotes = prices["product"]
    if not all(numeric(x) and x > 0 for x in factors) or len(set(factors)) != 1:
        return None
    if not all(
        numeric(quotes.get(d, {}).get("close")) and quotes[d]["close"] > 0 for d in [day, *window]
    ):
        return None
    result = follow(dates, {MARKET: data[MARKET], ETF: quotes}, day, ETF)
    if result["open_excess"] is None:
        return None
    checks = []
    for d, field in ((window[0], "open"), (window[-1], "close")):
        limits = prices["limits"].get(d, {})
        lo, hi, vol = limits.get("down_limit"), limits.get("up_limit"), quotes[d].get("vol")
        if not all(numeric(x) and x > 0 for x in (lo, hi, vol)):
            checks.append(None)
        else:
            checks.append(lo < quotes[d][field] < hi)
    return {k: result[k] for k in ("open_return", "open_excess", "worst_close", "loss_3")} | {
        "inside_limits": checks
    }


def measure(panel, prices, event):
    dates, names, data = panel
    a = dates.index(event["forecast"]["day"])
    b = dates.index(event["ranking"]["day"])
    if a < 10 or b + 5 >= len(dates) or b <= a:
        raise ValueError("insufficient window")
    trigger = None
    for j in range(a - 5, b + 1):
        frame = at_day(dates, names, data, dates[j])
        if next(r["met"] for r in frame["ranking"] if r["code"] == AUTO):
            trigger = j
            break

    def move(code):
        return 100 * (data[code][dates[b]]["close"] / data[code][dates[a]]["close"] - 1)

    paths = {}
    for stage, record in event.items():
        day = record["day"]
        i = dates.index(day)
        paths[stage] = {
            "entry": dates[i + 1],
            "end": dates[i + 5],
            "industry": follow(dates, data, day, AUTO),
            "product": product_path(dates, data, prices, day),
        }
    return {
        "month": event["ranking"]["month"],
        "trigger": dates[trigger] if trigger is not None else None,
        "left_censored": trigger == a - 5,
        "trigger_offset": trigger - a if trigger is not None else None,
        "sessions": b - a,
        "between_pp": round(move(AUTO) - move(MARKET), 6),
        "paths": paths,
    }


def stats(picks, paths):
    selected = [p for flag, p in zip(picks, paths, strict=True) if flag is True]
    valid = [p for p in selected if p and p["open_excess"] is not None]
    complete = None not in picks and len(valid) == len(selected)
    scored = [p["open_excess"] for p in valid]
    return {
        "unknown_flags": picks.count(None),
        "n": len(selected),
        "known": len(valid),
        "positive": sum(v > 0 for v in scored),
        "selected": mean(scored) if complete and scored else None,
        "active": sum(scored) / len(picks) if complete else None,
        "worst": min((p["worst_close"] for p in valid), default=None) if complete else None,
        "losses": sum(p["loss_3"] for p in valid) if complete else None,
    }


def summarize(frames, rows, kind="industry"):
    flags = {k: [f["ranking"]["criteria"][k] for f in frames] for k in ("growth", "beat", "market")}
    paths = [r["paths"]["ranking"][kind] for r in rows]
    totals = {k: stats(v, paths) for k, v in flags.items()}
    for k, t in totals.items():
        t.update(best_month=None, without_best=None)
        if t["active"] is None or totals["market"]["active"] is None or k == "market":
            continue
        diffs = [
            (int(a) - int(b)) * p["open_excess"] if a != b else 0.0
            for a, b, p in zip(flags[k], flags["market"], paths, strict=True)
        ]
        i = diffs.index(max(diffs))
        t.update(best_month=rows[i]["month"], without_best=mean(diffs[:i] + diffs[i + 1 :]))
    return totals


def score(panel_dir, fund_dir, out):
    frames, meta = checked(out)
    review = read_snapshot(out / "interpretation")
    if review["evidence"] != digest(meta):
        raise ValueError("wrong interpretation batch")
    panel, prices = inputs(panel_dir, fund_dir)
    if manifest(panel_dir, fund_dir, frames) != meta or frames != evidence(
        panel, json.loads(REGISTER.read_text("utf8"))
    ):
        raise ValueError("inputs or observations changed")
    rows = [measure(panel, prices, f) for f in frames]
    narrow = [
        i
        for i, f in enumerate(frames)
        if f["ranking"]["gap_pct"] is not None and abs(f["ranking"]["gap_pct"]) > 1
    ]
    audit = {
        "seal": meta,
        "rows": rows,
        "review": review,
        "totals": {k: summarize(frames, rows, k) for k in ("industry", "product")},
        "outside_one_pct": [rows[i]["month"] for i in narrow],
        "sensitivity": summarize([frames[i] for i in narrow], [rows[i] for i in narrow])
        if len(narrow) > 1
        else None,
    }
    from .phase5_report import render

    html = render(frames, audit)
    folder = out / "results"
    folder.mkdir(exist_ok=False)
    write_once(folder / "audit.json", audit)
    (folder / "index.html").write_text(html, "utf8")
    print(json.dumps(audit["totals"], ensure_ascii=False))
    return audit
