"""Separate information and market hypotheses. Ranking cannot read later outcomes."""

from . import desk_v2, events, phase6, v3_breadth, v3_products
from .desk_risk import filled
from .market_batch import BENCHMARKS
from .source import digest


def review(packet, names, notes, old):
    events.review(packet, names, notes)
    if not set(notes.get("withdraw", {})) <= {x["industry"] for x in old["leads"]}:
        raise ValueError("撤回必须指向当日旧目录提名")
    used = set()
    for lead in notes["leads"]:
        if not all(filled(lead.get(k)) for k in ("prior", "increment", "impact", "abandon")):
            raise ValueError("缺此前预期、增量、受益或受损环节、放弃条件")
        if lead["industry"] in notes.get("withdraw", {}):
            raise ValueError("撤回的判断不能同时升级")
        if lead["industry"] in used:
            raise ValueError("同业线索应合并")
        used.add(lead["industry"])
    return notes


def route(market, early, continuations, blocked):
    chosen = {}
    if continuations:
        chosen[continuations[0]] = "延续 · 中期领先且参与面改善"
    for key in early:
        if key not in blocked and key not in chosen:
            chosen[key] = "信息先行 · 核查新增事实"
            break
    for key in market:
        if len(chosen) == 2:
            break
        if key not in blocked and key not in chosen:
            chosen[key] = "初步确认 · 风格与成交通过"
    return chosen


def compare(panel, row, notes, catalog, registry, previous=(), *, omit=()):
    day = row["day"]
    if catalog["day"] != day or catalog["registry"] != digest(registry):
        raise ValueError("错用证据或名录")
    frames = desk_v2.horizons(panel, day)
    if "20" not in frames:
        raise ValueError("不足二十日")
    styles = registry["style"]
    ranks = row["frame"]["ranking"]
    if set(styles) != {q["name"] for q in ranks}:
        raise ValueError("行业与风格事前登记不一致")
    old = row["picks"]
    blocked = {name for v in previous[-4:] for name in v["picks"]}
    tracked = {
        name for v in previous[-4:] for name in v["timeline"] if v["timeline"][name]["nominated"]
    }
    early = list(dict.fromkeys(x["industry"] for x in notes["leads"]))
    if "event" in omit:
        early = []
    last = {x["name"]: x for x in previous[-1]["themes"]} if previous else {}
    topics = {}
    checks = {}
    for x in catalog["themes"]:
        if not x.get("basket"):
            continue
        prior = last.get(x["name"], {}).get("participation")
        outcome = v3_breadth.growth(prior, x["participation"])
        topics[x["name"]] = outcome
        checks.setdefault(x["industry"], []).append((x, outcome))
    market = []
    continuation = []
    unknown = []
    trace = {}
    for q in ranks:
        name = q["name"]
        style = styles[name]
        bench = BENCHMARKS[0] if "style" in omit else style
        j = BENCHMARKS.index(bench)
        data = {n: f["industry"][name] for n, f in frames.items()}
        excess = data["5"]["excess"][j]
        key = (-excess, -(q["shift_pp"] or 0), q["code"], name)
        first = bool(q["met"] and (q["shift_pp"] or 0) > 0 and excess > 0)
        middle = all(data[k]["excess"][0] > 0 for k in ("10", "20"))
        if "middle" in omit:
            middle = False
        known = False
        uncertain = False
        for x, change in checks.get(name, []):
            # Require a complete basket to use its median member return as a lead.
            b = x.get("participation") or {}
            narrow = None
            if b.get("coverage") == 1 and not b.get("issues") and b.get("median_pct") is not None:
                narrow = b["median_pct"] > q["daily_pct"]
            evidence = name in early or narrow
            if change["improved"] is True and evidence:
                known = True
            elif previous and change["improved"] is not False and (evidence or narrow is None):
                uncertain = True
        if "breadth" in omit:
            known = uncertain = False
        withdrawn = "event" not in omit and name in notes.get("withdraw", {})
        if name not in blocked and not withdrawn:
            if first:
                market.append(key)
            if middle and known:
                continuation.append(key)
            elif middle and uncertain:
                unknown.append(key)
        if withdrawn:
            stage = "反证撤回"
        elif middle and known:
            stage = "主线延续"
        elif first:
            stage = "初步确认"
        elif name in tracked and (not q["met"] or excess <= 0):
            stage = "转弱待复核"
        elif name in early:
            stage = "潜在启动"
        elif q["met"] and excess <= 0:
            stage = "风格反弹"
        elif q["met"] and not q["new"]:
            stage = "持续走强待核"
        else:
            stage = "未确认"
        trace[name] = dict(
            stage=stage,
            style=bench,
            excess=excess,
            middle=middle,
            improved=known,
            uncertain=uncertain,
            early=name in early,
            market=first,
            blocked=name in blocked,
            rank=q["rank"],
            withdrawn=withdrawn,
        )

    def order(items):
        return [q[-1] for q in sorted(items)]

    candidates = order(market)
    strong = order(continuation)
    chosen = route(candidates, early, strong, blocked)
    affected = []
    for key in unknown:
        possible = route(candidates, early, order(continuation + [key]), blocked)
        if set(possible) != set(chosen):
            affected.append(key[-1])
    for name, v in trace.items():
        v["nominated"] = name in chosen
    visible = [k for k, v in trace.items() if v["early"] or v["market"] or v["stage"] == "主线延续"]
    names = list(dict.fromkeys([*chosen, *old["both"]]))
    tools = v3_products.match(registry, catalog, names)
    for choice in tools.values():
        choice["comparison"] = {
            code: {
                key: catalog["products"][code].get(key)
                for key in (
                    "index",
                    "limitation",
                    "amount_20d",
                    "holdings",
                    "tracking_gap",
                    "premium_pct",
                    "coverage",
                )
            }
            for code in choice["codes"]
        }
    return dict(
        version="desk-v3",
        day=day,
        frames=frames,
        market=candidates,
        continuing=strong,
        timeline=trace,
        picks=list(chosen),
        why=chosen,
        baseline=old["both"],
        visible=visible,
        signals=digest(notes),
        affected=affected,
        tools=tools,
        topics=topics,
        themes=catalog["themes"],
        registry=digest(registry),
        early=early,
    )


def diagnose(panel, row, notes, catalog, registry, previous):
    result = compare(panel, row, notes, catalog, registry, previous)
    result["ablation"] = {
        part: compare(panel, row, notes, catalog, registry, previous, omit=[part])["picks"]
        for part in ("style", "middle", "breadth", "event")
    }
    baseline_info = [dict(industry=x["industry"]) for x in row.get("review", {}).get("leads", [])]
    market_history = [
        dict(v, picks=v.get("shadow", {}).get("replace_market", [])) for v in previous
    ]
    market_only = compare(panel, row, dict(leads=baseline_info), catalog, registry, market_history)
    info_only = phase6.combine(
        [r["shadow"]["old_rule"] for r in previous if r.get("shadow")],
        [x["name"] for x in row["frame"]["ranking"] if x.get("candidate")],
        result["early"],
    )
    result["shadow"] = dict(
        replace_market=market_only["picks"],
        replace_information=info_only["both"],
        old_rule=info_only,
    )
    return result
