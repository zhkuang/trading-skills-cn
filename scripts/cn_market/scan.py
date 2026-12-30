"""Close-only sector scan. No event, instrument or outcome inputs to selection."""

import json
from datetime import date, timedelta
from pathlib import Path
from statistics import mean

from .extend import sector_codes
from .phase2_data import BENCHMARKS, END, START, batch
from .research import calendar, change, numeric
from .source import digest, write_once

FIRST, LAST = "20250205", "20250331"


def prepare(tables, *, start=START, end=END):
    dates = calendar(tables)
    n = (date.fromisoformat(end) - date.fromisoformat(start)).days + 1
    expected = {
        (date.fromisoformat(start) + timedelta(days=i)).strftime("%Y%m%d") for i in range(n)
    }
    rows = tables["calendar"]
    if (
        len(rows) != n
        or {r["cal_date"] for r in rows} != expected
        or any(str(r["is_open"]) not in ("0", "1") for r in rows)
    ):
        raise ValueError("incomplete calendar")
    names = {r["index_code"]: r["industry_name"] for r in tables["def"]}
    if len(tables["def"]) != 31 or set(names) != set(sector_codes()):
        raise ValueError("unexpected classification")
    data = {}
    for c in [*sorted(names), *BENCHMARKS]:
        source = tables[c[:6]]
        series = {r["trade_date"]: r for r in source}
        col = "pct_change" if c in names else "pct_chg"
        if (
            len(source) != len(series)
            or set(series) != set(dates)
            or any(
                r["ts_code"] != c
                or not numeric(r["close"])
                or r["close"] <= 0
                or not numeric(r[col])
                for r in source
            )
        ):
            raise ValueError("invalid or incomplete series: " + c)
        data[c] = series
    return dates, names, data


def at_day(dates, names, data, day):
    i = dates.index(day)
    if i < 5:
        raise ValueError("insufficient history")
    window = dates[i - 5 : i + 1]
    benchmarks = {c: change(data[c], window) for c in BENCHMARKS}
    values = {c: change(data[c], window) for c in names}
    if any(v is None for v in [*values.values(), *benchmarks.values()]):
        raise ValueError("incomplete ranking")
    ranked = []
    for rank, c in enumerate(sorted(names, key=lambda k: (-values[k], k)), 1):
        excess = round(values[c] - benchmarks[BENCHMARKS[0]], 6)
        ranked.append(
            {
                "code": c,
                "name": names[c],
                "rank": rank,
                "return_5d": values[c],
                "daily_pct": data[c][day]["pct_change"],
                "excess_pp": excess,
                "met": values[c] > 0 and excess > 0,
            }
        )
    return {
        "day": day,
        "window": window,
        "benchmarks": benchmarks,
        "ranking": ranked,
        "up": sum(x["daily_pct"] > 0 for x in ranked),
        "count": sum(x["met"] for x in ranked),
    }


def first_pick(dates, names, data):
    for d in dates:
        if FIRST <= d <= LAST:
            snap = at_day(dates, names, data, d)
            if snap["count"]:
                return snap
    return None


def freeze_pick(root, folder):
    sources = {}
    dates, names, data = prepare(batch("scan", Path(root) / "scan", sources=sources))
    snap = first_pick(dates, names, data)
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=False)
    write_once(folder / "pick.json", snap)
    write_once(folder / "manifest.json", {"selection": digest(snap), "sources": digest(sources)})
    print(snap["day"], snap["ranking"][0]) if snap else print("no candidate")


def verify_pick(root, folder):
    sources = {}
    dates, names, data = prepare(batch("scan", Path(root) / "scan", sources=sources))
    pick = json.loads((folder / "pick.json").read_text("utf8"))
    meta = json.loads((folder / "manifest.json").read_text("utf8"))
    if meta != {"selection": digest(pick), "sources": digest(sources)} or pick != first_pick(
        dates, names, data
    ):
        raise ValueError("selection mismatch")
    return dates, names, data, pick, sources


def match(dates, names, data, start, code, peers):
    i = dates.index(start)
    if i < 15:
        return None
    days = dates[i - 15 : i]

    def mse(other):
        return (
            sum((data[code][d]["pct_change"] - data[other][d]["pct_change"]) ** 2 for d in days)
            / 15
        )

    errors = {c: mse(c) for c in names if c != code and c not in peers}
    other = min(errors, key=lambda c: (errors[c], c))
    return {
        "code": other,
        "name": names[other],
        "period": [days[0], days[-1]],
        "mse": round(errors[other], 6),
    }


def outcome(dates, data, day, code, end):
    i = dates.index(day)
    window = dates[i : i + 6]
    if len(window) < 6 or window[-1] > end:
        return {"through": None, "continued": None}
    a = change(data[code], window)
    b = change(data[BENCHMARKS[0]], window)
    if a is None or b is None:
        return {"through": window[-1], "continued": None}
    return {
        "through": window[-1],
        "return_pct": a,
        "excess_pp": round(a - b, 6),
        "continued": a > 0 and a > b,
    }


def matched_days(observations):
    """Post-hoc diagnostic only. Compare sector groups within the same sessions."""
    buckets = {}
    for r in observations:
        if r["continued"] is not None and r["state"] in ("start", "absent"):
            bucket = buckets.setdefault(r["day"], {"start": [], "absent": []})
            bucket[r["state"]].append(r["continued"])
    rates = [
        {"day": d, **{k: mean(v) * 100 for k, v in bucket.items()}}
        for d, bucket in buckets.items()
        if all(bucket.values())
    ]
    return {
        "days": len(rates),
        "start_better": sum(r["start"] > r["absent"] for r in rates),
        "start_pct": round(mean(r["start"] for r in rates), 3) if rates else None,
        "absent_pct": round(mean(r["absent"] for r in rates), 3) if rates else None,
        "by_day": rates,
    }


def evaluate(frames, dates, data):
    previous = {}
    observations = []
    for frame in frames:
        for row in frame["ranking"]:
            code = row["code"]
            met = row["met"]
            state = (
                ("initial" if code not in previous else "repeat" if previous[code] else "start")
                if met
                else "absent"
            )
            previous[code] = met
            observations.append(
                {
                    "day": frame["day"],
                    "code": code,
                    "state": state,
                    **outcome(dates, data, frame["day"], code, frames[-1]["day"]),
                }
            )
    totals = {}
    for state in ("initial", "start", "repeat", "absent"):
        group = [r["continued"] for r in observations if r["state"] == state]
        totals[state] = {
            "total": len(group),
            "continued": group.count(True),
            "failed": group.count(False),
            "unknown": group.count(None),
        }
    return {
        "totals": totals,
        "matched": matched_days(observations),
        "no_signal": [f["day"] for f in frames if not f["count"]],
        "rows": observations,
    }
