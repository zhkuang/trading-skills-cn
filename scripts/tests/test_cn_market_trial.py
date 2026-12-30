from datetime import date, timedelta

import pytest

from scripts.cn_market import trial
from scripts.cn_market.desk_v2 import compare
from scripts.cn_market.instruments import breadth, stats
from scripts.cn_market.market_batch import BENCHMARKS
from scripts.cn_market.trial_score import etf_outcome, score, usability


def observations():
    def path(v):
        return dict(open_return=v, open_excess=v, hit=v >= 3, loss_3=v <= -3)

    return [
        dict(
            index=i,
            day=d,
            comparable=True,
            baseline=["甲"],
            v2=["乙"],
            values={"甲": path(0), "乙": path(4)},
            etf={},
        )
        for i, d in enumerate(trial.sessions()[:20])
    ]


def test_locked_calendar():
    dates = trial.sessions()
    assert [dates[i] for i in [0, 19, 29]] == ["20261231", "20270128", "20270219"]
    assert "20270101" not in dates and not any("20270205" <= d < "20270215" for d in dates)


def test_interrupted_draft_does_not_block_next_session(tmp_path):
    d1, d2, d3 = trial.sessions()[:3]
    (tmp_path / d1 / "decision").mkdir(parents=True)
    (tmp_path / d2 / "inbox").mkdir(parents=True)
    assert trial.daily.prior_folders(tmp_path, d3, "paper") == [tmp_path / d1]
    assert trial.daily.prior_folders(tmp_path, d3, "replay") == [tmp_path / d1, tmp_path / d2]
    assert len(trial.program_hash()) == 64


def test_thirty_session_report_boundaries(tmp_path, monkeypatch):
    dates = trial.sessions()
    sample = observations()
    profile = {"sessions": dates}
    for i, r in enumerate(sample):
        folder = tmp_path / "book" / r["day"]
        (folder / "decision").mkdir(parents=True)
        trial.save_snapshot(dict(v2=dict(timeline={"乙": dict(stage="首次走强")})), folder / "scan")
        r.update(
            recorded=True,
            ready=True,
            previous=str(i - 1) if i else None,
            seal=str(i),
            tools={},
            visible={"baseline": ["甲"], "v2": ["乙"]},
        )

    def record(root, profile, d):
        return {k: v for k, v in sample[dates.index(d)].items() if k != "values"}

    monkeypatch.setattr(trial, "day_record", record)
    monkeypatch.setattr(trial, "market_result", lambda root, days, i: sample[i]["values"])
    for i, count in [(0, 0), (4, 0), (5, 1), (19, 15), (24, 20), (28, 20), (29, 20)]:
        audit = trial.evaluate(tmp_path, profile, dates[i])
        assert audit["research"]["days"] == count
        assert audit["final"] is (i == 29)
        assert audit["research"]["status"] == ("进入独立验证" if i == 29 else "观察中")
        assert "最弱未达标提名" in trial.render(audit)
    assert audit["milestones"]["乙"]["v2"]["nominated"] == dates[0]
    assert audit["milestones"]["乙"]["baseline"]["visible"] is None
    assert audit["usage"]["status"] == "人工耗时未验证"
    sample[1]["previous"] = "不匹配"
    stopped = trial.evaluate(tmp_path, profile, dates[-1])
    assert stopped["usage"]["violations"] and "暂停" in stopped["research"]["status"]


def test_decision_gate_and_budget():
    sample = observations()
    outcome = score(sample, final=True)
    assert outcome["status"] == "进入独立验证" and not outcome["etf_confirmed"]
    assert outcome["metrics"]["v2"]["hits"] == 20 and len(outcome["groups"]) == 4
    assert outcome["metrics"]["baseline"]["missed"] == 4 and not outcome["earlier"]
    assert score(sample, final=False)["status"] == "观察中"
    assert "证据不足" in score(sample[:17], final=True)["status"]
    sample[0]["values"]["乙"]["loss_3"] = True
    assert "回退" in score(sample, final=True)["status"]
    sample = observations()
    for r in sample[1:]:
        r["v2"] = ["甲"]
    assert (
        score(sample, final=True)["trimmed"] == 0 and "回退" in score(sample, final=True)["status"]
    )
    assert "证据不足" in score([], final=True)["status"]


def test_usage_requires_actual_time_and_no_safety_incident():
    rows = [dict(recorded=True, ready=i < 18) for i in range(20)]
    assert "未验证" in usability(rows, [], final=True, violations=[])["status"]
    measured = [dict(r, minutes=15) for r in rows]
    assert usability(measured, [60] * 4, final=True, violations=[])["status"].startswith("通过")
    for w, alerts in [([61] * 4, []), ([45] * 4, ["错误放行"])]:
        assert "未通过" in usability(measured, w, final=True, violations=alerts)["status"]
    rows[0]["recorded"] = False
    assert "未通过" in usability(rows, [], final=True, violations=[])["status"]


def test_no_assumed_fills_and_adjustment():
    q = dict(amount=100, open=1, close=1, factor=1, limits=dict(up_limit=1.1, down_limit=0.9))
    assert etf_outcome([q] * 5, 10)["net_pct"] == pytest.approx(-0.1998, abs=0.00001)
    assert etf_outcome([q | {"open": 1.1}, q], 10) is None
    assert etf_outcome([q, q | {"close": 0.9}], 10) is None
    assert etf_outcome([q, None], 10) is None
    assert etf_outcome([q, q | {"factor": 2}], 0)["net_pct"] == 100


def test_comparable_members_only_and_no_future_input():
    dates = [(date(2026, 1, 1) + timedelta(days=i)).strftime("%Y%m%d") for i in range(23)]
    panel = (
        dates,
        {"A": "甲", "B": "乙"},
        {k: {d: dict(close=i + 1) for i, d in enumerate(dates)} for k in ["A", "B", *BENCHMARKS]},
    )
    day = dates[-2]
    row = dict(
        day=day,
        frame=dict(
            ranking=[
                dict(name="甲", rank=1, met=True, new=False),
                dict(name="乙", rank=2, met=True, new=True),
            ]
        ),
        picks=dict(market=["乙"], info=[], both=["乙"]),
    )
    signals = {"leads": [dict(industry="甲")]}

    def themes(value, members="same"):
        return [dict(name="细分", industry="甲", members=members, breadth=dict(share=value))]

    previous = [dict(themes=themes(0.3), picks=["甲"])]
    catalog = dict(day=day, themes=themes(0.7))
    result = compare(panel, row, signals, catalog, previous)
    assert result["updates"] == ["甲"] and result["picks"] == ["甲", "乙"]
    assert result["timeline"]["甲"]["stage"] == "持续扩散"
    panel[2]["A"][dates[-1]]["close"] = 1e9
    assert compare(panel, row, signals, catalog, previous) == result
    assert compare(panel, row, signals, dict(catalog, themes=themes(0.7, "changed")), previous)[
        "picks"
    ] == ["乙"]
    assert breadth(["A", "B"], {"A": 1}, 0) == {"expected": 2, "observed": 1}


def test_dated_etf_metrics():
    code = "515170.SH"
    days = [(date(2026, 1, 1) + timedelta(days=i)).strftime("%Y%m%d") for i in range(21)]
    tables = {
        "fund_daily": [dict(ts_code=code, trade_date=d, amount=2, close=1) for d in days],
        "fund_adj": [dict(ts_code=code, trade_date=d, adj_factor=1) for d in days],
        "fund_portfolio": [
            dict(ts_code=code, ann_date=days[-1], end_date=days[0], symbol="A", mkv=9)
        ],
        "fund_nav": [dict(ts_code=code, ann_date=days[-1], nav_date=days[-1], unit_nav=0.8)],
    }
    item = stats(code, tables, days, {}, 0)
    assert item["returns"]["20"] == 0 and item["amount_20d"] == 2000
    assert "holdings" not in item and item["premium_pct"] is None
    tables["fund_adj"].pop()
    assert not stats(code, tables, days, {}, 0)["returns"]


def test_retry_products_preserves_first_batch(tmp_path):
    day = "20261231"
    registry = dict(
        products={
            "515170.SH": dict(
                type="domestic_equity_etf",
                status="listed",
                t_plus=1,
                list_date="20210113",
                known_on="20250530",
                source="公告",
                index="食品",
            )
        }
    )
    calls = []

    def query(api, params, fields):
        calls.append(api)
        if api == "fund_daily" and calls.count(api) <= 2:
            raise OSError("网关故障")
        values = dict(ts_code="515170.SH", trade_date=day, con_code="600000.SH")
        if api == "daily":
            values["ts_code"] = "600000.SH"
        cols = fields.split(",")
        return dict(
            api=api,
            params=params,
            fields=fields,
            data=dict(fields=cols, items=[[values.get(k, 1) for k in cols]]),
        )

    first = tmp_path / "raw-1"
    second = tmp_path / "raw-2"
    trial.instruments.fetch_products(first, day, registry, "gateway", reader=query)
    before = trial.load(first / "collection.json")
    assert len(before["failures"]) == 1
    trial.instruments.fetch_products(second, day, registry, "gateway", reader=query, previous=first)
    assert not trial.load(second / "collection.json")["failures"]
    assert calls.count("fund_daily") == 3 and calls.count("fund_adj") == 1
    assert trial.load(first / "collection.json") == before
    assert trial.product_batches(tmp_path) == [first, second]
