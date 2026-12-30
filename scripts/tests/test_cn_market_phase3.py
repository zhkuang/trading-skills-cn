"""Fictional inputs for close-only persistence and dated policy gates."""

import copy
from datetime import date, timedelta

import pytest

from scripts.cn_market.persistence import MARKET, classify, evaluate_window, follow, paired
from scripts.cn_market.phase2_data import BENCHMARKS
from scripts.cn_market.phase3 import etf_change, note, observe, simulate
from scripts.cn_market.phase3_cases import DEBT, DIRECT, SWAP
from scripts.cn_market.research import read_snapshot, save_snapshot


def panel():
    days = [(date(2024, 10, 1) + timedelta(days=i)).strftime("%Y%m%d") for i in range(43)]
    names = {c: c for c in {SWAP.sector, DEBT.sector, *SWAP.peers, *DEBT.peers}}
    data = {
        c: {d: {"close": 100, "open": 100, "pct_change": 0} for d in days}
        for c in [*names, *BENCHMARKS]
    }
    return days, names, data


def test_stage_is_frozen_before_followup_and_looks_back_at_window_boundary():
    dates, names, data = panel()
    for i, p in enumerate([98, 99, 100, 99, 101], 6):
        data[SWAP.sector][dates[i]]["close"] = p
    data[DEBT.sector][dates[10]]["close"] = 105
    f = classify(dates, names, data, dates[10])
    r = {x["code"]: x for x in f["ranking"]}
    assert (r[SWAP.sector]["strong_days"], r[SWAP.sector]["group"]) == (3, "multiple")
    assert (r[DEBT.sector]["strong_days"], r[DEBT.sector]["group"]) == (1, "few")
    assert not r[SWAP.sector]["restarted"]
    data[SWAP.sector][dates[11]]["close"] = 500
    assert classify(dates, names, data, dates[10]) == f
    assert (
        next(
            x
            for x in classify(dates, names, data, dates[11])["ranking"]
            if x["code"] == SWAP.sector
        )["state"]
        == "repeat"
    )
    data[SWAP.sector][dates[8]]["close"] = 102
    assert next(
        x for x in classify(dates, names, data, dates[10])["ranking"] if x["code"] == SWAP.sector
    )["restarted"]
    with pytest.raises(ValueError):
        classify(dates, names, data, dates[9])


def test_close_and_open_outcomes_are_separate_and_no_empty_tail_is_a_loss():
    dates, names, data = panel()
    c = SWAP.sector
    data[c][dates[11]]["open"] = 110
    data[c][dates[15]]["close"] = 103
    check = follow(dates, data, dates[10], c)
    assert check["continued"] and check["loss_3"] and check["open_return"] < 0
    data[c][dates[11]]["open"] = None
    check = follow(dates, data, dates[10], c)
    assert check["continued"] and check["loss_3"] is None
    assert follow(dates, data, dates[-5], c)["continued"] is None
    frame = classify(dates, names, data, dates[10])
    result = evaluate_window([frame], dates, data)
    assert result["groups"]["absent"]["n"] == len(names)
    assert result["paired"]["rate"]["gap"] is None


def test_day_weighting_does_not_pool_sectors_and_risk_has_own_denominator():
    def row(day, group, win, risk):
        return dict(
            day=day,
            state="start",
            group=group,
            continued=win,
            loss_3=risk,
            worst_close=0,
            open_return=0,
            open_excess=0,
        )

    sample = [row("a", "multiple", True, False)] * 3 + [
        row("a", "few", False, True),
        row("b", "multiple", False, None),
        row("b", "few", True, False),
        row("c", "multiple", True, True),
        row("d", "few", None, None),
        row("d", "multiple", False, False),
    ]
    s = paired(sample)
    assert s["days"] == 2 and s["rate"]["gap"] == 0
    assert s["loss_rate"]["days"] == 1 and s["loss_rate"]["gap"] == -100


def test_conservative_eligibility_no_backfill_and_skip_product(tmp_path):
    dates, names, data = panel()
    prices = {"product": data[MARKET], "factor": {d: {"adj_factor": 1} for d in dates}}
    rows = [
        dict(symbol=c, ann_date=SWAP.report_date, end_date=SWAP.period, mkv=0.05 * SWAP.assets)
        for c in DIRECT
    ]

    def day(d, key="swap"):
        return observe(key, classify(dates, names, data, d), None, prices, rows)

    before = day("20241018")
    assert before["eligible_subset_pct"] is None
    assert day("20241021")["eligible_subset_pct"] == 20
    assert day("20241021")["risk"]["allow_new"] is False
    assert "跳过" in day("20241021", "debt")["instrument_role"]
    assert "usage" not in {x["id"] for x in day("20241021")["information"]}
    assert "usage" in {x["id"] for x in day("20241022")["information"]}
    save_snapshot(before, tmp_path / "one")
    assert note(read_snapshot(tmp_path / "one")) == note(before)
    prices["factor"][dates[3]]["adj_factor"] = 2
    assert etf_change(prices, dates[:6]) is None


def test_post_exit_counterfactual_excludes_sale_day_of_baseline():
    dates, _, _ = panel()
    prices = {
        "product": {d: {"open": 1, "close": 1, "vol": 10} for d in dates},
        "limits": {d: {"up_limit": 1.1, "down_limit": 0.9} for d in dates},
        "factor": {d: {"adj_factor": 1} for d in dates},
    }
    prices["product"][dates[3]]["close"] = 0.95
    prices["product"][dates[21]]["close"] = 1.09
    snapshots = [
        {
            "day": d,
            "market_candidate": True,
            "excess_pp": 1,
            "information": [{"id": "increase"}],
            "series": {k: {d: v[d]} for k, v in prices.items()},
        }
        for d in dates
    ]
    original = copy.deepcopy(snapshots)
    trials = simulate(snapshots, prices)
    assert trials[0]["exit"]["day"] == dates[21]
    assert trials[2]["exit"]["day"] == dates[4]
    assert trials[2]["post_exit"] == [0, 0]
    assert trials[2]["trigger_close"] == 0.95
    assert trials[2]["execution_gap_pct"] == pytest.approx(5.26316)
    assert snapshots == original
