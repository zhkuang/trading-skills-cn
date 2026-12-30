"""Fixed-budget prospective trial. Missing observations are neither misses nor zeroes."""

from statistics import mean, median

from .research import numeric

ARMS = ("baseline", "v2")


def etf_outcome(series, cost_bps):
    if not series:
        return None
    for q in series:
        if not q or any(
            not numeric(q.get(k)) or q[k] <= 0 for k in ("amount", "open", "close", "factor")
        ):
            return None
    for q, key in [(series[0], "open"), (series[-1], "close")]:
        limits = q.get("limits", {})
        if not all(numeric(limits.get(k)) and limits[k] > 0 for k in ("up_limit", "down_limit")):
            return None
        if not limits["down_limit"] < q[key] < limits["up_limit"]:
            return None
    cost = cost_bps / 10000
    entry = series[0]["open"] * series[0]["factor"] * (1 + cost)
    path = [100 * (q["close"] * q["factor"] * (1 - cost) / entry - 1) for q in series]
    return dict(net_pct=round(path[-1], 6), worst_pct=round(min(path), 6))


def avg(values):
    return mean(values) if values else None


def score(observations, *, final):
    eligible = [r for r in observations if r.get("values") and r["comparable"]]
    metrics = {}
    for arm in ARMS:
        total = [r["values"][name] for r in eligible for name in r[arm]]
        byday = {
            r["day"]: sum(r["values"][name]["open_excess"] for name in r[arm]) / 2 for r in eligible
        }
        potential = sum(
            len(r[arm]) * mean(p["hit"] for p in r["values"].values()) for r in eligible
        )
        metrics[arm] = dict(
            count=len(total),
            daily=byday,
            excess=avg(list(byday.values())),
            absolute=avg([p["open_return"] for p in total]),
            hits=sum(p["hit"] for p in total),
            expected_hits=potential,
            loss_rate=avg([p["loss_3"] for p in total]),
        )
    b, v = (metrics[k] for k in ARMS)
    diff = [(r["index"], v["daily"][r["day"]] - b["daily"][r["day"]]) for r in eligible]
    halves = [avg([delta for i, delta in diff if i // 10 == segment]) for segment in [0, 1]]
    delta = [d for _, d in diff]
    trimmed = avg(sorted(delta)[:-1])
    enough = len(eligible) >= 18 and min(b["count"], v["count"]) >= 10
    passes = bool(
        enough
        and avg(delta) > 0
        and trimmed > 0
        and min(halves) >= 0
        and v["loss_rate"] <= b["loss_rate"]
    )
    if not final:
        status = "观察中"
    elif not enough:
        status = "证据不足，到期停止"
    else:
        status = "进入独立验证" if passes else "回退自动排序"
    groups = []
    recent = {}
    mistakes = []
    for r in eligible:
        for name in r["v2"]:
            p = r["values"][name]
            if not p["hit"]:
                mistakes.append((p["open_excess"], r["day"], name))
        for name, p in r["values"].items():
            if not p["hit"]:
                continue
            group = recent.get(name)
            if not group or r["index"] - group["index"] >= 5:
                group = dict(
                    name=name, index=r["index"], day=r["day"], first={}, best=p["open_excess"]
                )
                groups.append(group)
                recent[name] = group
            group["best"] = max(group["best"], p["open_excess"])
            for arm in ARMS:
                if name in r[arm]:
                    group["first"].setdefault(arm, r["index"])
    leads = [g["first"]["baseline"] - g["first"]["v2"] for g in groups if len(g["first"]) == 2]
    missed = [(g["best"], g["day"], g["name"]) for g in groups if "v2" not in g["first"]]
    for arm in ARMS:
        metrics[arm]["missed"] = sum(arm not in g["first"] for g in groups)
    paired = {}
    for n in ("5", "10"):
        pairs = []
        for r in eligible:
            values = r.get("etf", {})
            if not all(r[arm] for arm in ARMS):
                continue
            both = [[values.get(name, {}).get(n) for name in r[arm]] for arm in ARMS]
            if all(v for group in both for v in group):
                pairs.append([mean(v["net_pct"] for v in group) for group in both])
        paired[n] = dict(days=len(pairs), improvement_pp=avg([y - x for x, y in pairs]))
    return dict(
        status=status,
        days=len(eligible),
        metrics=metrics,
        halves=halves,
        trimmed=trimmed,
        gap=avg(delta),
        groups=groups,
        common=len(leads),
        lead=median(leads) if leads else None,
        earlier=bool(final and len(leads) >= 5 and median(leads) > 0),
        miss=max(missed, default=None),
        false=min(mistakes, default=None),
        etf=paired,
        etf_confirmed=bool(
            final
            and passes
            and paired["5"]["days"] == len(eligible)
            and paired["5"]["improvement_pp"] > 0
        ),
    )


def usability(days, weekly, *, final, violations):
    observed = [d for d in days if numeric(d.get("minutes")) and d["minutes"] >= 0]
    complete = sum(bool(d.get("ready")) for d in days)
    duration = median(d["minutes"] for d in observed) if observed else None
    measured = (
        len(observed) == 20 and len(weekly) == 4 and all(numeric(n) and n >= 0 for n in weekly)
    )
    if violations:
        status = "未通过，存在安全或留档异常"
    elif not final:
        status = "试用中"
    elif len(days) != 20 or not all(d.get("recorded") for d in days) or complete < 18:
        status = "未通过，留档或完整率不足"
    elif not measured:
        status = "人工耗时未验证"
    elif duration > 15 or max(weekly) > 60:
        status = "未通过，操作耗时超标"
    else:
        status = "通过（仅研究与模拟）"
    return dict(
        status=status,
        records=sum(bool(d.get("recorded")) for d in days),
        complete=complete,
        measured_days=len(observed),
        median_minutes=duration,
        weekly=weekly,
        violations=violations,
    )
