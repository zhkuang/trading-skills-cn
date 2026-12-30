"""Snapshot-only phase descriptions, followed by independent outcome checks."""

from collections import defaultdict
from statistics import mean

from .phase2_data import BENCHMARKS
from .research import numeric
from .scan import at_day, matched_days, outcome

MARKET = BENCHMARKS[0]
WINDOWS = {"A": ("20241008", "20241231"), "B": ("20250401", "20251231")}


def classify(dates, names, data, day):
    """Only eleven consecutive closes through day affect these labels."""
    i = dates.index(day)
    if i < 10:
        raise ValueError("need ten sessions of prior history")
    frame = at_day(dates, names, data, day)
    prior = [
        {r["code"]: r["met"] for r in at_day(dates, names, data, d)["ranking"]}
        for d in dates[i - 5 : i]
    ]
    window = frame["window"]

    def moves(c):
        return [
            data[c][b]["close"] / data[c][a]["close"] - 1
            for a, b in zip(window[:-1], window[1:], strict=True)
        ]

    market = moves(MARKET)
    for row in frame["ranking"]:
        code = row["code"]
        previous = [p[code] for p in prior]
        strong = sum(r > 0 and r > m for r, m in zip(moves(code), market, strict=True))
        if row["met"]:
            state = "repeat" if previous[-1] else "start"
        else:
            state = "lost" if previous[-1] else "absent"
        row.update(
            state=state,
            strong_days=strong,
            restarted=any(previous) if state == "start" else None,
            previous=previous,
            group=("multiple" if strong >= 3 else "few") if state == "start" else None,
        )
    frame["prior_start"] = dates[i - 10]
    return frame


def follow(dates, data, day, code):
    i = dates.index(day)
    future = dates[i + 1 : i + 6]
    result = outcome(dates, data, day, code, dates[-1])
    result.update(open_return=None, open_excess=None, worst_close=None, loss_3=None)
    if len(future) != 5:
        return result
    a, b = [data[c][future[0]].get("open") for c in (code, MARKET)]
    if not all(numeric(p) and p > 0 for p in (a, b)):
        return result
    closes = [data[code][d]["close"] for d in future]
    if not all(numeric(p) and p > 0 for p in [*closes, data[MARKET][future[-1]]["close"]]):
        return result
    result.update(
        open_return=round(100 * (closes[-1] / a - 1), 6),
        open_excess=round(100 * (closes[-1] / a - data[MARKET][future[-1]]["close"] / b), 6),
        worst_close=round(100 * (min(closes) / a - 1), 6),
        loss_3=min(closes) <= a * 0.97,
    )
    return result


def metrics(rows):
    tracked = [r for r in rows if r["continued"] is not None]
    priced = [r for r in rows if r["loss_3"] is not None]
    return {
        "n": len(rows),
        "known": len(tracked),
        "wins": sum(r["continued"] for r in tracked),
        "rate": 100 * mean(r["continued"] for r in tracked) if tracked else None,
        "priced": len(priced),
        "loss_rate": 100 * mean(r["loss_3"] for r in priced) if priced else None,
        **{
            k: mean(r[k] for r in priced) if priced else None
            for k in ("open_return", "open_excess", "worst_close")
        },
    }


def paired(rows):
    buckets = defaultdict(lambda: {"multiple": [], "few": []})
    for r in rows:
        if r["state"] == "start":
            buckets[r["day"]][r["group"]].append(r)
    pairs = []
    for d, groups in buckets.items():
        m = {g: metrics(v) for g, v in groups.items()}
        if all(x["known"] and x["known"] == x["n"] for x in m.values()):
            pairs.append({"day": d, **m})
    summary = {"days": len(pairs), "daily": pairs}
    for field in ("rate", "loss_rate", "open_return", "open_excess", "worst_close"):
        subset = [
            p
            for p in pairs
            if field == "rate" or all(p[k]["priced"] == p[k]["n"] for k in ("multiple", "few"))
        ]
        diffs = [p["multiple"][field] - p["few"][field] for p in subset]
        summary[field] = {
            "days": len(subset),
            "positive": sum(x > 0 for x in diffs),
            "gap": mean(diffs) if diffs else None,
            **{
                g: mean(p[g][field] for p in subset) if subset else None
                for g in ("multiple", "few")
            },
        }
    return summary


def evaluate_window(frames, dates, data):
    rows = []
    for frame in frames:
        day = frame["day"]
        for row in frame["ranking"]:
            rows.append({"day": day, **row, **follow(dates, data, day, row["code"])})
    groups = {
        k: metrics([r for r in rows if r["state"] == k or r["group"] == k])
        for k in ("start", "repeat", "lost", "absent", "multiple", "few")
    }
    for k, flag in [("restart", True), ("fresh", False)]:
        groups[k] = metrics([r for r in rows if r["restarted"] is flag])
    baseline = matched_days([dict(r, state="absent" if not r["met"] else r["state"]) for r in rows])
    return {
        "groups": groups,
        "paired": paired(rows),
        "baseline": baseline,
        "rows": rows,
        "sessions": len(frames),
        "no_signal": [f["day"] for f in frames if not f["count"]],
    }
