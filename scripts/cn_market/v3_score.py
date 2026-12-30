"""Prospective scoring. An empty seat is distinct from an instrument with missing data."""

from statistics import mean

from . import trial_score
from .research import numeric

ARMS = ("baseline", "v3")


def outcome(series, dates, cost=10):
    if (
        len(series) != len(dates)
        or not series
        or any(not p or p.get("trade_date") != d for p, d in zip(series, dates))
    ):
        return None, "数据未知"
    for p, k in [(series[0], "open"), (series[-1], "close")]:
        limits = p.get("limits") or {}
        if p.get("suspended") is True or p.get("amount") == 0:
            return None, "不可成交"
        if not all(numeric(limits.get(t)) for t in ("up_limit", "down_limit")) or not numeric(
            p.get(k)
        ):
            return None, "数据未知"
        if not limits["down_limit"] < p[k] < limits["up_limit"]:
            return None, "不可成交"
    result = trial_score.etf_outcome(series, cost)
    return result, "日线模拟" if result else "数据未知"


def summarize(rows, *, final, qualified, violations=()):
    # Keep the locked industry formula. Translate arm names only at its boundary.
    eligible = [r for r in rows if r.get("values") and r["comparable"]]
    base = trial_score.score([dict(r, v2=r["v3"]) for r in eligible], final=final)
    base["metrics"]["v3"] = base["metrics"].pop("v2")
    for g in base["groups"]:
        if "v2" in g["first"]:
            g["first"]["v3"] = g["first"].pop("v2")
    base["unobserved"] = [r["day"] for r in rows if not r.get("values") or not r["comparable"]]
    base["etf"] = {}
    for n in ("5", "10"):
        samples = {a: [] for a in ARMS}
        unmatched = {}
        pairs = []
        for row in eligible:
            reason = []
            day = {}
            for a in ARMS:
                values = []
                if not row[a]:
                    reason.append(a + " 主动空席")
                for name in row[a]:
                    instrument = row.get("etf", {}).get(name, {})
                    q = instrument.get(n)
                    if q:
                        samples[a].append(q)
                        values.append(q)
                    else:
                        reason.append(
                            a + " " + name + " " + instrument.get("reason" + n, "未到期或证据不足")
                        )
                if values:
                    day[a] = [mean(v[k] for v in values) for k in ("net_pct", "worst_pct")]
            if reason:
                unmatched[row["day"]] = reason
            else:
                pairs.append([y - x for x, y in zip(day["baseline"], day["v3"], strict=True)])
        arms = {}
        for a, values in samples.items():
            total = base["metrics"][a]["count"]
            arms[a] = dict(
                total=total,
                verified=len(values),
                coverage=len(values) / total if total else 0,
                net=trial_score.avg([q["net_pct"] for q in values]),
                worst=trial_score.avg([q["worst_pct"] for q in values]),
            )
        delta = [v[0] for v in pairs]
        worst = [v[1] for v in pairs]
        base["etf"][n] = dict(
            days=len(pairs),
            improvement_pp=trial_score.avg(delta),
            trimmed=trial_score.avg(sorted(delta)[:-1]),
            worst_change=trial_score.avg(worst),
            arms=arms,
            unmatched=unmatched,
        )
    r = base["etf"]["5"]
    covered = (
        qualified and r["days"] >= 10 and min(q["coverage"] for q in r["arms"].values()) >= 0.7
    )
    base["etf_confirmed"] = bool(
        final
        and not violations
        and covered
        and r["improvement_pp"] > 0
        and r["trimmed"] > 0
        and r["worst_change"] >= 0
    )
    base["etf_status"] = (
        "安全异常，禁止升级"
        if violations
        else "观察中"
        if not final
        else "覆盖不足，仅保留行业结论"
        if not covered
        else "可继续验证"
        if base["etf_confirmed"]
        else "不升级参与判断"
    )
    if violations:
        base.update(status="安全异常，禁止升级", earlier=False)
    return base


def rehearsal(rows, *, weekend, nav, recovered, violations):
    good = [r for r in rows if r.get("ready") and r.get("replayed")]
    conditions = dict(
        five=len(rows) == 5 and all(r.get("recorded") for r in rows),
        sufficient=len(good) >= 4,
        weekend=any(r["day"] in weekend for r in good),
        nav=bool(nav),
        recovery=bool(recovered),
        safe=not violations,
        replay=all(r.get("replayed") for r in rows),
    )
    return dict(
        checks=conditions,
        passed=all(conditions.values()),
        complete=len(good),
        violations=violations,
    )
