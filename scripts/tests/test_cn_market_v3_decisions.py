from datetime import timedelta
from pathlib import Path
from unittest.mock import patch

import pytest

from scripts.cn_market import (
    desk_risk,
    events,
    v3,
)
from scripts.cn_market import v3_book as book
from scripts.cn_market import v3_discovery as engine
from scripts.cn_market import v3_products as products
from scripts.cn_market import v3_score as score
from scripts.cn_market.market_batch import BENCHMARKS, load
from scripts.cn_market.research import read_snapshot
from scripts.cn_market.source import digest

D = "20261229"
S = "512480.SH"
ROOT = Path(__file__).resolve().parents[2]


def registry():
    return load(ROOT / "docs/internal/cases/desk-v3-registry.json")


def test_coverage_and_eligibility():
    reg = registry()
    assert (len(reg["style"]), len(reg["themes"]), len(reg["products"])) == (31, 11, 21)
    assert (
        sum(x["amount_at_screen"] >= reg["min_amount_cny"] for x in reg["products"].values()) == 20
    )
    assert set(reg["style"].values()) == set(BENCHMARKS)
    assert reg["etf_eligible"]
    cat = dict(products={S: dict(reg["products"][S], amount_20d=1e8)}, gaps={})
    choices = products.match(reg, cat, ["电子", "环保"])
    assert choices["电子"]["status"] == "proxy" and choices["环保"]["status"] == "unavailable"
    cat["gaps"][S] = ["待核"]
    assert products.match(reg, cat, ["电子"])["电子"]["status"] == "unknown"


def sample():
    r = registry()
    c = dict(
        r["products"][S],
        amount_20d=1e8,
        trade_date=D,
        close=1.01,
        premium_pct=None,
        coverage="direct",
        limits=dict(up_limit=1.1, down_limit=0.9),
    )
    cat = dict(products={S: c}, registry=digest(r), gaps={}, day=D)
    plan = dict(
        code=S,
        industry="电子",
        source=c["source"],
        known_on=c["known_on"],
        coverage="direct",
        logic_exit="L",
        price_exit="P",
        risk_exit="R",
        execution="E",
        expires="20270104",
        total_cost=100,
        stress_loss=10,
        max_premium_pct=2,
        max_spread_pct=1,
        min_amount=1,
    )
    return cat, plan


def test_pending_does_not_bypass_execution_or_proxy(tmp_path):
    cat, plan = sample()
    r = dict(
        row=dict(frame=dict(complete=True), news=dict(missing=[])),
        v3=dict(picks=["电子"], tools={"电子": dict(chosen=S)}),
        coverage=dict(comparable=True),
    )
    state = dict(
        day=D, risk=dict(blocks=[]), account=dict(positions=[], cash=500, remaining_risk=100)
    )
    review = dict(
        day=D,
        watch="电子",
        plan=plan,
        scan=digest(r),
        reason="解释",
        against="反证",
        next="待办",
        review_on="20261230",
        abandon="放弃",
    )
    decision = book.decision(state, r, cat, review)
    assert decision["nav_pending"] and not decision["blocks"] and not decision["allow_trade"]
    q = dict(
        code=S,
        received="2026-12-30T09:29:00+08:00",
        as_of="2026-12-30T09:28:00+08:00",
        bid=1,
        ask=1.001,
        iopv=1,
        down_limit=0.9,
        up_limit=1.1,
        amount=100,
        suspended=False,
        source="样例",
    )

    def reader(api, params, fields):
        return dict(
            api=api,
            params=params,
            fields=fields,
            retrieved_at="2026-12-30T08:00:00+08:00",
            data=dict(fields=fields.split(","), items=[[S, D, "20261230", 1]]),
        )

    class Clock:
        @classmethod
        def now(cls, tz):
            return events.cutoff("20261230").replace(hour=8, minute=5)

    with patch.object(products, "datetime", Clock):
        nav = products.append_nav(tmp_path, D, cat, reader)
    assert (
        read_snapshot(nav)["rows"][S]["premium"] == 1 and cat["products"][S]["premium_pct"] is None
    )

    def check(q, receipt=nav):
        return products.execution(D, "20261230", S, cat, plan, decision, q, receipt)

    Clock.now = lambda tz: events.cutoff("20261230")
    with patch.object(products, "datetime", Clock):
        assert not check(q)["blocks"] and check(q)["formal_premium"] == 1
        assert check(q, None)["blocks"] and check(dict(q, ask=1.1))["blocks"]
        assert check(dict(q, received="2026-12-30T09:31:00+08:00"))["blocks"]
        cat["products"][S]["coverage"] = "proxy"
        assert check(q)["blocks"] and book.decision(state, r, cat, review)["blocks"]
    assert desk_risk.account(D, None, cat)["blocks"]
    assert desk_risk.available(
        D, dict(available_qty=100, lots=[dict(bought_on=D, qty=100)]), cat["products"][S]
    ) == (0, 100)


def test_paired_empty_day_and_missing_components():
    def q(v):
        return dict(net_pct=v, worst_pct=v - 3)

    rows = []
    for i in range(20):
        rows.append(
            dict(
                day=str(i),
                index=i,
                comparable=True,
                baseline=["甲"],
                v3=["乙"] if i < 19 else [],
                values={
                    k: dict(open_excess=v, open_return=v, hit=v >= 3, loss_3=False)
                    for k, v in [("甲", 1), ("乙", 4)]
                },
                etf={"甲": {"5": q(1)}, "乙": {"5": q(2)}},
            )
        )

    def calc():
        return score.summarize(rows, final=True, qualified=True)

    result = calc()
    assert result["etf_confirmed"] and result["etf"]["5"]["days"] == 19
    assert result["etf"]["5"]["arms"]["v3"]["total"] == 19
    assert not score.summarize(rows, final=True, qualified=True, violations=["错误放行"])[
        "etf_confirmed"
    ]
    for r in rows[:6]:
        r["etf"]["乙"] = {}
    assert not calc()["etf_confirmed"]
    p = dict(
        trade_date=D,
        amount=1,
        close=1,
        open=1.1,
        factor=1,
        limits=dict(up_limit=1.1, down_limit=0.9),
    )
    assert score.outcome([p], [D])[1] == "不可成交"
    assert score.outcome([None], [D])[1] == "数据未知"


def test_switches_and_cooldown():
    names = ["甲", "乙", "丙"]
    reg = dict(style=dict(zip(names, BENCHMARKS)), products={})
    row = dict(
        day=D,
        frame=dict(
            ranking=[
                dict(
                    name=k,
                    rank=i,
                    code=k,
                    met=k != "丙",
                    new=False,
                    daily_pct=1,
                    shift_pp=1 if k == "乙" else -1,
                )
                for i, k in enumerate(names)
            ]
        ),
        picks=dict(both=["乙"]),
    )
    frames = {
        n: dict(industry={k: dict(excess=[1, -1, -1]) for k in names}) for n in ("5", "10", "20")
    }

    def theme(n):
        return dict(
            name="产业甲",
            basket=S,
            industry="甲",
            participation=dict(
                stock=["1", "2"],
                eligible=["1", "2"],
                issues=[],
                coverage=1,
                missing=[],
                median_pct=2,
                beat=["1"][:n],
            ),
        )

    cat = dict(day=D, themes=[theme(1)], registry=digest(reg), products={}, gaps={})
    prev = dict(themes=[theme(0)], timeline={}, picks=[])
    with patch.object(engine.desk_v2, "horizons", return_value=frames):

        def run(leads, **kw):
            return engine.diagnose(None, row, dict(leads=leads, **kw), cat, reg, [prev])

        r = run([dict(industry="丙")])
        assert r["picks"] == ["甲", "丙"] and r["timeline"]["乙"]["stage"] == "风格反弹"
        assert r["ablation"]["event"] == ["甲"]
        assert r["ablation"]["middle"] == r["ablation"]["breadth"] == ["丙"]
        assert run([])["ablation"]["style"] == ["甲", "乙"]
        assert not run([], withdraw={"甲": "原文未覆盖"})["picks"]
        prev["picks"] = ["甲"]
        assert not run([])["picks"]
        cat["themes"][0]["participation"]["issues"] = ["缺失"]
        assert not run([])["affected"]
        prev["picks"] = []
        assert run([])["affected"] == ["甲"]


def test_boundaries(tmp_path):
    assert v3.recovery_test()
    with patch.object(v3, "program", return_value={}), patch.object(v3, "datetime") as clock:
        clock.now.return_value = events.cutoff("20261230") - timedelta(hours=1)
        p = v3.register(tmp_path, v3.RUNS[0], registry())
        assert p["sessions"] == ["20261231", "20270104", "20270105", "20270106", "20270107"]
        with pytest.raises(FileExistsError):
            v3.register(tmp_path, v3.RUNS[0], registry())
        with pytest.raises(FileNotFoundError):
            v3.register(tmp_path, "formal", registry())
    rows = [
        dict(day=d, ready=i != 0, recorded=True, replayed=True) for i, d in enumerate(p["sessions"])
    ]

    def check(nav=True):
        return score.rehearsal(rows, weekend=["20270104"], nav=nav, recovered=True, violations=[])[
            "passed"
        ]

    assert check() and not check(False)
    rows[1]["ready"] = False
    assert not check()
