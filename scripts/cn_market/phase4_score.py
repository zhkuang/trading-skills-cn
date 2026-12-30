"""Post-decision outcomes. Require both AI records before opening the price panel."""

from statistics import mean

from .persistence import follow
from .phase4 import checked, inputs, load
from .research import read_snapshot
from .source import digest, write_once

ARMS = ("R", "M", "K")


def measure(panel, frame, first, review):
    dates, names, data = panel
    codes = {v: k for k, v in names.items()}
    picks = {"R": frame["rule"], "M": first["pick"], "K": review["pick"]}
    candidates = {*picks.values(), first["market"], first["info"]} - {None}
    results = {}
    for name in sorted(candidates):
        result = follow(dates, data, frame["day"], codes[name])
        if result["open_excess"] is None or result["continued"] is None:
            raise ValueError("missing open path or five-day outcome")
        results[name] = result
    active = {k: results[v]["open_excess"] if v is not None else 0.0 for k, v in picks.items()}
    i = dates.index(frame["day"])
    return {
        "day": frame["day"],
        "entry": dates[i + 1],
        "end": dates[i + 5],
        "picks": picks,
        "first": first,
        "review": review,
        "results": results,
        "active": active,
        "rule_eligible": frame["count"],
        "headlines": len(frame["headlines"]),
        "changed": picks["M"] != picks["K"],
    }


def summarize(rows, arm):
    picks = [r["results"][r["picks"][arm]] for r in rows if r["picks"][arm] is not None]
    skips = [r for r in rows if r["picks"][arm] is None]
    return {
        "periods": len(rows),
        "picks": len(picks),
        "skips": len(skips),
        "continued": sum(x["continued"] for x in picks),
        "losses": sum(x["loss_3"] for x in picks),
        "mean_active": mean(r["active"][arm] for r in rows),
        "selected_active": mean(x["open_excess"] for x in picks) if picks else None,
        "positive": sum(x["open_excess"] > 0 for x in picks),
        "worst_close": min((x["worst_close"] for x in picks), default=None),
        "skipped_rule_positive": sum(r["active"]["R"] > 0 for r in skips),
        "skipped_rule_negative": sum(r["active"]["R"] < 0 for r in skips),
    }


def compare(rows, arm, base, totals):
    if len(rows) < 2 or len(rows) % 2:
        raise ValueError("need two equal groups")
    gap = [round(r["active"][arm] - r["active"][base], 6) for r in rows]
    i = gap.index(max(gap))
    half = len(rows) // 2
    early, late = mean(gap[:half]), mean(gap[half:])
    rest = mean(gap[:i] + gap[i + 1 :])
    risk = totals[arm]["losses"] - totals[base]["losses"]
    return {
        "arm": arm,
        "base": base,
        "mean": mean(gap),
        "early": early,
        "late": late,
        "best_day": rows[i]["day"],
        "best": gap[i],
        "without_best": rest,
        "better": sum(x > 0 for x in gap),
        "worse": sum(x < 0 for x in gap),
        "same": gap.count(0),
        "risk_difference": risk,
        "passes": min(early, late, rest) > 0 and risk <= 0,
    }


def assess(rows):
    totals = {k: summarize(rows, k) for k in ARMS}
    comparisons = [compare(rows, k, b, totals) for k, b in (("M", "R"), ("K", "R"), ("K", "M"))]
    return {
        "totals": totals,
        "comparisons": comparisons,
        "changed": sum(r["changed"] for r in rows),
        "additional_test_only": all(c["passes"] for c in comparisons[1:]),
        "rows": rows,
    }


def reveal(root, run):
    frames, initial, reviews, checks = checked(run)
    panel, replayed = inputs(root)
    if frames != replayed:
        raise ValueError("recomputed evidence differs from locked packet")
    rows = [measure(panel, f, m, k) for f, m, k in zip(frames, initial, reviews, strict=True)]
    report = assess(rows)
    report["locks"] = checks
    report["sources"] = {k: digest(load(root / k / "manifest.json")) for k in ("market", "news")}
    from .phase4_report import render

    report_dir = run / "results"
    report_dir.mkdir(exist_ok=False)
    write_once(report_dir / "audit.json", report)
    render(report_dir, report, frames, read_snapshot(run / "K")["memory"])
    return report
