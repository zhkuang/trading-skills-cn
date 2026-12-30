"""Score only after checking the sealed nominations, market decisions and review."""

from statistics import mean

from .persistence import follow
from .phase6 import ARMS, daily_rows, decisions, load, market_panel, updates
from .research import read_snapshot
from .source import digest, write_once


def timeline(rows):
    hits = {}
    for i, r in enumerate(rows):
        for arm in ARMS[:2]:
            for name in r["picks"][arm]:
                hits.setdefault(name, {}).setdefault(arm, i)
    result = []
    for name, first in hits.items():
        result.append(
            {
                "name": name,
                **{a: rows[first[a]]["day"] if a in first else None for a in ARMS[:2]},
                "lead": first["market"] - first["info"] if len(first) == 2 else None,
            }
        )
    return result


def outcomes(panel, rows):
    dates, names, data = panel
    all_days = []
    for row in rows:
        values = {}
        for code, name in sorted(names.items()):
            path = follow(dates, data, row["day"], code)
            if path["open_excess"] is None:
                raise ValueError("incomplete follow-up, leave the scan unscored")
            values[name] = {
                **path,
                "hit": path["open_return"] > 0 and path["open_excess"] >= 3,
            }
        all_days.append(values)
    return all_days


def episodes(rows, paths):
    result = []
    current = {}
    for i, (r, values) in enumerate(zip(rows, paths, strict=True)):
        for name, p in values.items():
            if not p["hit"]:
                continue
            last = current.get(name)
            if last is None or i - last["index"] >= 5:
                last = {"index": i, "name": name, "start": r["day"], "days": [], "captured": []}
                current[name] = last
                result.append(last)
            last["days"].append(r["day"])
            for k in ARMS:
                if name in r["picks"][k] and k not in last["captured"]:
                    last["captured"].append(k)
    return result


def summarize(rows, paths):
    groups = episodes(rows, paths)
    totals = {}
    active = {}
    for arm in ARMS:
        available = [
            (arm == "market" or not r["news"]["missing"])
            and (arm == "info" or r["frame"]["complete"])
            for r in rows
        ]
        picks = [[p[k] for k in r["picks"][arm]] for r, p in zip(rows, paths, strict=True)]
        active[arm] = [
            sum(x["open_excess"] for x in day) / 2 if ok else None
            for day, ok in zip(picks, available, strict=True)
        ]
        valid = [p for day, ok in zip(picks, available, strict=True) if ok for p in day]
        hit = sum(p["hit"] for p in valid)
        covered = sum(arm in g["captured"] for g in groups)
        totals[arm] = {
            "complete": sum(available),
            "empty": sum(not items and ok for items, ok in zip(picks, available, strict=True)),
            "n": len(valid),
            "positive": sum(p["open_excess"] > 0 for p in valid),
            "mean": mean(p["open_excess"] for p in valid) if valid else None,
            "absolute": mean(p["open_return"] for p in valid) if valid else None,
            "hit": hit,
            "false": len(valid) - hit,
            "captured": covered if all(available) else None,
            "missed": len(groups) - covered if all(available) else None,
            "active": mean(active[arm]) if all(available) else None,
            "losses": sum(p["loss_3"] for p in valid),
            "worst": min((p["worst_close"] for p in valid), default=None),
        }
    return {
        "days": len(rows),
        "timeline": timeline(rows),
        "episodes": groups,
        "totals": totals,
        "active": active,
    }


def compare(windows):
    values = []
    for window in windows:
        for day, m, b in zip(
            window["dates"], window["active"]["market"], window["active"]["both"], strict=True
        ):
            if m is None or b is None:
                return None
            values.append((day, b - m))
    best = max(values, key=lambda x: x[1])
    rest = [x for d, x in values if d != best[0]]
    return {
        "gap": mean(v for _, v in values),
        "best": best[0],
        "contribution": best[1],
        "without": mean(rest) if rest else None,
    }


def check_extension(original, extended):
    dates, names, data = original
    future, labels, prices = extended
    if names != labels or dates != future[: len(dates)] or set(prices) != set(data):
        raise ValueError("changed calendar or coverage")
    if any(prices[k].get(d) != v for k, items in data.items() for d, v in items.items()):
        raise ValueError("changed market history")


def score(root, out, followup=None):
    rows, seal = daily_rows(out)
    review = read_snapshot(out / "review")
    if review["daily"] != seal["daily"] or digest(load(root / "manifest.json")) != seal["market"]:
        raise ValueError("wrong study or review")
    panel = market_panel(root)
    if decisions(panel, read_snapshot(out / "inbox"), read_snapshot(out / "info")) != rows:
        raise ValueError("reconstructed decisions differ")
    if followup is not None:
        extended = market_panel(followup)
        check_extension(panel, extended)
        panel = extended
    paths = outcomes(panel, rows)
    windows = []
    for number in sorted({r["window"] for r in rows}):
        indices = [i for i, r in enumerate(rows) if r["window"] == number]
        part = [rows[i] for i in indices]
        summary = summarize(part, [paths[i] for i in indices])
        summary["dates"] = [r["day"] for r in part]
        windows.append(summary)
    audit = {
        "seal": seal,
        "review": digest(review),
        "windows": windows,
        "comparison": compare(windows),
        "outcomes": {r["day"]: p for r, p in zip(rows, paths, strict=True)},
        "updates": {r["day"]: updates(rows, i) for i, r in enumerate(rows)},
    }
    if followup is not None:
        audit["followup"] = digest(load(followup / "manifest.json"))
    from .phase6_report import render

    html = render(rows, review, audit)
    folder = out / "results"
    folder.mkdir(exist_ok=False)
    write_once(folder / "audit.json", audit)
    (folder / "index.html").write_text(html, "utf8")
    print(audit["comparison"])
    return audit
