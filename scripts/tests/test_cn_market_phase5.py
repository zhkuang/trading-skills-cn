"""Fictional prices only. These tests do not load any local market archive."""

import json
from datetime import date, timedelta

import pytest

from scripts.cn_market import phase5 as p
from scripts.cn_market import phase5_score as s
from scripts.cn_market.phase2_data import BENCHMARKS
from scripts.cn_market.source import write_once


def fixture():
    dates = [(date(2025, 6, 1) + timedelta(days=i)).strftime("%Y%m%d") for i in range(245)]
    data = {
        k: {d: {"open": 100, "close": 100, "pct_change": 0} for d in dates}
        for k in [*BENCHMARKS, p.AUTO]
    }
    prices = {
        "product": {d: {"open": 100, "close": 100, "vol": 10} for d in dates},
        "factor": {d: {"adj_factor": 1} for d in dates},
        "limits": {d: {"up_limit": 110, "down_limit": 90} for d in dates},
    }
    panel = (dates, {p.AUTO: "汽车"}, data)
    return panel, prices, json.loads(p.REGISTER.read_text("utf8"))


def test_freeze_only_uses_published_versions_and_past_prices():
    panel, _, rows = fixture()
    r = rows[0]
    day = r["analysis"]["published"]
    before = p.asof(panel, r, day)
    assert list(before["documents"]) == ["forecast"] and "gap" not in before
    r["analysis"]["total"] = 999
    r["ranking"]["total"] = 888
    panel[2][p.AUTO]["20250810"]["close"] = 500
    assert p.asof(panel, r, day) == before
    with pytest.raises(ValueError, match="not yet"):
        p.asof(panel, r, r["forecast"]["published"])
    assert p.asof(panel, r, r["ranking"]["published"])["documents"]["analysis"]["total"] == 999


def test_reject_duplicate_source_wrong_month_missing_or_invalid_coverage():
    _, _, rows = fixture()
    with pytest.raises(ValueError, match="six"):
        p.validate(rows[:-1])
    rows[0]["analysis"]["source"] = rows[1]["forecast"]["source"]
    with pytest.raises(ValueError, match="source"):
        p.validate(rows)
    rows[0]["analysis"]["source"] = 123
    rows[0]["ranking"]["published"] = "20250901"
    with pytest.raises(ValueError, match="publication"):
        p.validate(rows)
    rows[0]["ranking"]["published"] = "20250811"
    rows[0]["ranking"]["nev"] = 999
    with pytest.raises(ValueError, match="component"):
        p.validate(rows)


def test_no_invented_beat_and_no_zero_for_missing_prices():
    panel, _, rows = fixture()
    r = rows[0]
    r["ranking"]["total"] = None
    f = p.asof(panel, r, "20250812")
    assert f["criteria"]["beat"] is None and f["revision"] is None
    assert s.stats([None], [None])["active"] is None
    assert s.stats([True], [None])["active"] is None
    assert s.stats([False], [None])["active"] == 0
    r["ranking"]["total"] = r["forecast"]["total"]
    f = p.asof(panel, r, "20250812")
    assert f["criteria"]["beat"] is False


def test_fund_excess_different_from_absolute_and_guard_factors():
    (dates, _, data), fund, _ = fixture()
    day = "20250812"
    fund["product"]["20250817"]["close"] = 98
    data[BENCHMARKS[0]]["20250817"]["close"] = 95
    fund["limits"]["20250813"]["up_limit"] = 100
    a = s.product_path(dates, data, fund, day)
    assert a["open_excess"] == 3 and a["open_return"] == -2
    assert a["inside_limits"] == [False, True]
    fund["factor"]["20250816"]["adj_factor"] = 2
    assert s.product_path(dates, data, fund, day) is None
    del fund["factor"]["20250816"]
    assert s.product_path(dates, data, fund, day) is None


def test_search_window_left_boundary_and_three_paths():
    panel, prices, rows = fixture()
    panel[2][p.AUTO]["20250720"]["close"] = 105
    f = p.evidence(panel, rows)[0]
    r = s.measure(panel, prices, f)
    assert r["left_censored"] and r["trigger_offset"] == -5
    assert r["paths"]["ranking"]["entry"] == "20250813"
    # The synthetic calendar has a session on every day, including weekends.
    assert r["paths"]["analysis"]["entry"] == "20250810"
    assert p.next_day(["20250808", "20250811", "20250812"], "20250808") == "20250811"


def test_review_precedes_scoring_and_changed_input_fails(tmp_path, monkeypatch):
    panel, prices, _ = fixture()
    write_once(tmp_path / "manifest.json", {})
    run = tmp_path / "run"
    monkeypatch.setattr(p, "inputs", lambda *_: (panel, prices))
    p.freeze(tmp_path, tmp_path, run)
    monkeypatch.setattr(s, "inputs", lambda *_: pytest.fail("premature price access"))
    with pytest.raises(FileNotFoundError):
        s.score(tmp_path, tmp_path, run)
    p.lock(run, p.NOTES)
    with pytest.raises(FileExistsError):
        p.lock(run, p.NOTES)
    monkeypatch.setattr(s, "inputs", lambda *_: (panel, prices))
    audit = s.score(tmp_path, tmp_path, run)
    assert audit["totals"]["industry"]["beat"]["active"] == 0
    assert "__DATA__" not in (run / "results/index.html").read_text("utf8")
    (tmp_path / "manifest.json").write_text('{"different":1}', "utf8")
    with pytest.raises(ValueError, match="changed"):
        s.score(tmp_path, tmp_path, run)


def test_remove_best_month_uses_matched_contributions():
    frames = [{"ranking": {"criteria": {"growth": True, "market": False, "beat": True}}}] * 3
    rows = [
        {
            "month": i,
            "paths": {
                "ranking": {"industry": {"open_excess": x, "worst_close": x, "loss_3": x <= -3}}
            },
        }
        for i, x in enumerate([8, -2, -4])
    ]
    totals = s.summarize(frames, rows)
    assert totals["beat"]["without_best"] == -3
    assert totals["market"]["selected"] is None
    assert totals["market"]["active"] == 0
