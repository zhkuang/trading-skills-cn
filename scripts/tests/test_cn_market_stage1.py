"""Fictional acceptance checks for the daily case extension."""

import json
from datetime import date, timedelta

import pytest

from scripts.cn_market.assessment import comparison, structure_report, weights
from scripts.cn_market.evidence import NET_ASSETS, PRODUCTS, exposure, ledger, thesis_state
from scripts.cn_market.extend import roster
from scripts.cn_market.participation import at_close
from scripts.cn_market.replay import scenario
from scripts.cn_market.research import SW, freeze
from scripts.cn_market.source import ETF

DAYS = [
    "20240719",
    "20240722",
    "20240723",
    "20240724",
    "20240725",
    "20240726",
    "20240729",
    "20240730",
    "20240731",
    "20240801",
    "20240802",
    "20240805",
]


def sample():
    return {
        "calendar": [{"cal_date": d, "is_open": 1} for d in DAYS],
        "stocks_L": [
            {"ts_code": "001111.SZ", "list_date": "20200303"},
            {"ts_code": "002222.SZ", "list_date": "20240730"},
        ],
        "stocks_D": [{"ts_code": "600333.SH", "list_date": "20200101", "delist_date": "20240729"}],
        "industry_N": [
            {
                "ts_code": c,
                "in_date": "20210101",
                "out_date": "20240729",
                "l1_code": SW,
                "l2_code": "old",
            }
            for c in ("001111.SZ", "600333.SH")
        ],
        "industry_Y": [
            {"ts_code": c, "in_date": "20240730", "out_date": None, "l1_code": SW, "l2_code": "new"}
            for c in ("001111.SZ", "002222.SZ")
        ],
    }


def test_roster_switch_and_sensitivity():
    t = sample()
    assert len(roster(t, "20240726")) == 2
    assert roster(t, "20240729") == {"001111.SZ": "old"}
    assert roster(t, "20240729", inclusive=False) == {}
    assert roster(t, "20240730") == {"001111.SZ": "new", "002222.SZ": "new"}
    t["industry_Y"][0]["in_date"] = "20240729"
    with pytest.raises(ValueError, match="overlapping"):
        roster(t, "20240729")


def test_no_backfilling_quarterly_disclosures():
    rows = [
        {
            "ts_code": ETF,
            "symbol": symbol,
            "ann_date": "20240719",
            "end_date": "20240630",
            "mkv": NET_ASSETS / 10,
        }
        for symbol in PRODUCTS
    ]
    t = sample()
    t["holdings"] = rows
    assert exposure(freeze(t, "20240719")["evidence"]["holdings"]) is None
    visible = freeze(t, "20240722")
    f = exposure(visible["evidence"]["holdings"])
    assert (f["covered_pct"], f["top_pct"], f["other_pct"]) == (60, 30, 40)
    revised = [dict(r, ann_date="20240730", mkv=r["mkv"] / 2) for r in rows]
    t["holdings"] = rows + revised
    assert freeze(t, "20240722") == visible
    assert exposure(freeze(t, "20240731")["evidence"]["holdings"])["covered_pct"] == 30
    with pytest.raises(ValueError):
        exposure(rows + revised)
    with pytest.raises(ValueError):
        weights([{"con_code": "A", "weight": 1}])


def test_unknown_is_not_a_losing_stock_and_future_is_invisible():
    d = "20240730"
    s = freeze(sample(), d)
    row = {"trade_date": d, "pct_change": 1, "amount": 23, "close": 1}
    sectors = {k: {d: row} for k in [SW, "801120.SI"] + [str(i) for i in range(29)]}
    stocks = {"001111.SZ": {d: {"pct_chg": 0.0, "amount": 3}}}
    data = (sectors, {"000905": {}, "000852": {}}, stocks, {d: {"002222.SZ"}})
    x = at_close(s, sample(), data)
    assert x["stock_breadth"]["halted"] == ["002222.SZ"]
    assert x["stock_breadth"]["flat"] == 1
    assert x["rank_5d"] is None
    assert x["industry_breadth"]["up"] == 31
    s["structure"] = x
    assert structure_report(s) == structure_report(json.loads(json.dumps(s, sort_keys=True)))
    stocks["001111.SZ"]["20240731"] = {"pct_chg": 99}
    assert at_close(s, sample(), data) == x
    del sectors["0"][d]
    assert at_close(s, sample(), data)["industry_share"] is None


def test_logic_exit_has_distinct_decision_and_fill():
    shock = ("synthetic", "20240801", None, "invalidate", "虚构撤销，仅供测试", "fixture")

    def series(shocks):
        return [
            {
                "day": d,
                "market_candidate": True,
                "excess_pp": 2,
                "information": ledger(d, DAYS, shocks),
                "series": {
                    "product": {d: {"open": 1, "close": 1, "vol": 100}},
                    "factor": {d: {"adj_factor": 1}},
                    "limits": {d: {"up_limit": 1.1, "down_limit": 0.9}},
                },
            }
            for d in DAYS
        ]

    original = series([])
    shocked = series([shock])
    assert original[:-2] == shocked[:-2]
    assert scenario(original, "thesis")["exit"] is None
    for mode in ("thesis", "market", "risk"):
        r = scenario(shocked, mode)
        assert r["exit_trigger"] == {"day": "20240802", "reasons": ["逻辑证伪"]}
        assert r["exit"]["day"] == "20240805"
    assert "撤销" in thesis_state(shocked[-1]["information"])


def test_no_new_entry_after_revocation_and_no_trigger_from_weak_retail():
    days = ["20240725", "20240726", "20240807", "20240815", "20240816"]
    end = ledger(days[-1], days)
    assert any(e["id"] == "retail_july" for e in end)
    assert "复核" in thesis_state(end)
    assert all(e.get("kind") != "invalidate" for e in end)
    assert any(e["id"] == "hubei" for e in ledger("20240807", days))
    assert not any(e["id"] == "retail_july" for e in ledger("20240815", days))
    cancelled = [
        {
            "day": d,
            "information": [{"id": "increase"}, {"id": "stop", "kind": "invalidate"}],
            "market_candidate": True,
        }
        for d in days
    ]
    assert scenario(cancelled, "risk")["entry_trigger"] is None


def test_separate_triggers_with_fixed_horizon_and_net_drawdown():
    days = [(date(2024, 7, 25) + timedelta(days=i)).strftime("%Y%m%d") for i in range(25)]
    study = [
        {
            "day": d,
            "market_candidate": i >= 3,
            "information": [{"id": "increase"}] if i >= 1 else [],
            "series": {
                "product": {d: {"open": 1, "close": 1.1 if i == 2 else 1, "vol": 100}},
                "factor": {d: {"adj_factor": 1}},
                "limits": {d: {"up_limit": 1.2, "down_limit": 0.9}},
                "market": {d: {"open": 100}},
            },
        }
        for i, d in enumerate(days)
    ]
    info, market, both = comparison(study)
    assert info["entry"]["day"] == days[2] and info["exit"]["day"] == days[22]
    assert market["entry"] == both["entry"] == {"day": days[4], "price": 1}
    assert market["excess_pp"] == market["net_pct"] == -0.1998
    assert info["drawdown_pct"] == info["giveback_pct"] == -9.1818
    assert comparison(study[:8])[0]["drawdown_pct"] is None
