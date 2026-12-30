"""Offline, synthetic tests for the two independent daily desks."""

from copy import deepcopy
from datetime import date, timedelta

import pytest

from scripts.cn_market import phase6 as p
from scripts.cn_market import phase6_news as news
from scripts.cn_market import phase6_score as s
from scripts.cn_market.phase2_data import BENCHMARKS
from scripts.cn_market.source import write_once

URL = "https://tv.cctv.com/2026/06/23/VIDEfake260623.shtml"


def sample():
    dates = [(date(2026, 6, 1) + timedelta(days=i)).strftime("%Y%m%d") for i in range(26)]
    names = {"A": "甲", "B": "乙"}
    data = {
        c: {d: {"close": 100, "open": 100, "amount": 10, "pct_change": 0} for d in dates}
        for c in [*names, *BENCHMARKS]
    }
    data["A"][dates[12]].update(close=105, amount=20)
    return dates, names, data


def test_programme_checks_both_directory_and_issue():
    tag = f'<a href="{URL}" title="《新闻联播》 20260622 21:00">'
    assert news.programme("20260622", tag * 2) == URL
    with pytest.raises(ValueError):
        news.programme("20260622", tag.replace("tv.cctv.com", "invalid.test"))
    with pytest.raises(ValueError):
        news.programme("20260622", tag + tag.replace("fake", "other"))
    page = "<title>《新闻联播》 20260622</title><p>本期节目主要内容：1.甲；2.国内联播快讯：（1）乙；（2）丙。</p>"
    assert news.topics("20260622", page) == ["甲", "国内联播快讯：（1）乙", "丙"]
    with pytest.raises(ValueError):
        news.topics("20260623", page)


def test_holiday_packet_keeps_gaps_no_current_day(tmp_path):
    obj = {"date": "20260622", "url": URL, "items": ["甲"], "retrieved_at": "2026-07-01T12:00:00Z"}
    write_once(tmp_path / "20260622.json", obj)
    write_once(tmp_path / "20260623.json", obj)
    q = p.packet({"day": "20260623", "since": "20260620"}, tmp_path)
    assert q["missing"] == ["20260620", "20260621"] and "20260623" not in q["reports"]
    lead = dict(
        date="20260622",
        item=1,
        industry="甲",
        event="公告",
        why="供给",
        against="库存",
        verify="产能",
    )
    r = dict(day="20260623", sources=p.fingerprint(q), note="说明", leads=[lead])
    assert p.review([q], ["甲"], [r]) == [r]
    for change in (dict(date="20260623"), dict(item=0), dict(against=""), dict(industry="乙")):
        with pytest.raises(ValueError):
            p.review([q], ["甲"], [dict(r, leads=[lead | change])])
    with pytest.raises(ValueError, match="repeat"):
        p.review([q], ["甲"], [dict(r, leads=[lead, lead])])
    q["reports"]["20260622"]["items"].insert(0, "新增")
    with pytest.raises(ValueError, match="changed"):
        p.review([q], ["甲"], [r])


def test_no_future_prices_and_missing_amount_disables_market_only():
    panel = sample()
    dates, _, data = panel
    before = p.market(panel, dates[12])
    assert before["ranking"][0]["candidate"]
    for daily in data.values():
        del daily[dates[13]]
    assert p.market(panel, dates[12]) == before
    del data["B"][dates[10]]["amount"]
    frame = p.market(panel, dates[12])
    assert not frame["complete"] and not any(r["candidate"] for r in frame["ranking"])


def test_merge_capacity_updates_and_expiry():
    first = p.combine([], ["甲", "乙"], ["丙", "丁"])
    assert first["both"] == ["甲", "丙"]
    second = p.combine([first], ["戊", "己"], ["甲", "乙"])
    assert second["cross"] == ["甲", "乙"]
    assert second["both"] == ["乙", "戊"]
    empty = p.combine([], [], [])
    assert p.combine([first, empty, empty], [], ["甲"])["cross"] == ["甲"]
    assert p.combine([first, empty, empty, empty], ["甲"], ["甲"])["both"] == []
    assert p.combine([first, empty, empty, empty, empty], ["甲"], [])["both"] == ["甲"]
    assert p.combine([], ["甲", "乙"], ["甲", "丙"])["both"] == ["甲", "乙"]


def test_episodes_do_not_extend_forever_or_double_count_and_gaps_are_unknown():
    rows = [
        dict(
            day=str(i),
            window=1,
            frame={"complete": True},
            news={"missing": []},
            picks=p.combine([], [], []),
        )
        for i in range(6)
    ]
    rows[1]["picks"] = p.combine([], ["甲"], [])
    rows[2]["picks"] = p.combine([], [], ["甲"])
    values = [
        {"甲": dict(hit=True, open_excess=4, open_return=2, loss_3=False, worst_close=-1)}
    ] * 6
    report = s.summarize(rows, values)
    assert len(report["episodes"]) == 2
    assert report["totals"]["both"]["captured"] == 1
    assert report["totals"]["both"]["missed"] == 1
    assert report["timeline"][0]["lead"] == -1
    rows[3]["news"]["missing"] = ["20260622"]
    totals = s.summarize(rows, values)["totals"]
    assert totals["market"]["active"] is not None
    assert totals["both"]["active"] is None and totals["info"]["missed"] is None


def test_only_positive_absolute_returns_count_and_unfinished_days_never_score():
    panel = sample()
    day = panel[0][12]
    panel[2]["A"][panel[0][17]]["close"] = 99
    panel[2][BENCHMARKS[0]][panel[0][17]]["close"] = 92
    result = s.outcomes(panel, [{"day": day}])[0]["甲"]
    assert result["open_excess"] == 7 and not result["hit"]
    with pytest.raises(ValueError, match="incomplete"):
        s.outcomes(panel, [{"day": panel[0][-1]}])


def test_cross_window_reset_and_matching_source_required():
    panel = sample()
    packets = []
    drafts = []
    for w in (1, 2):
        day = panel[0][11 + w]
        q = {"day": day, "since": panel[0][10 + w], "window": w, "reports": {}, "missing": []}
        packets.append(q)
        drafts.append({"day": day, "note": "无", "sources": p.fingerprint(q), "leads": []})
    box = {"packets": packets, "industries": sorted(panel[1].values())}
    reviews = {"inbox": p.digest(box), "rows": drafts}
    rows = p.decisions(panel, box, reviews)
    assert rows[0]["picks"]["market"] == ["甲"]
    altered = deepcopy(box)
    altered["packets"][0]["since"] = "20260601"
    with pytest.raises(ValueError, match="mismatched"):
        p.decisions(panel, altered, reviews)


def test_scoring_needs_locked_review_before_accessing_prices(tmp_path, monkeypatch):
    monkeypatch.setattr(s, "market_panel", lambda *_: pytest.fail("prices opened early"))
    with pytest.raises(FileNotFoundError):
        s.score(tmp_path, tmp_path)


def test_pair_uses_the_same_day_and_drops_best():
    result = s.compare(
        [{"dates": ["a", "b", "c"], "active": {"market": [-1, 0, 1], "both": [3, -1, 0]}}]
    )
    assert result["gap"] == pytest.approx(2 / 3) and result["without"] == -1


def test_later_batch_can_only_append_observations():
    dates, names, data = sample()
    history = (
        dates[:-5],
        names,
        {c: {d: table[d] for d in dates[:-5]} for c, table in data.items()},
    )
    s.check_extension(history, (dates, names, data))
    revised = deepcopy(data)
    revised["A"][dates[0]]["close"] = 101
    with pytest.raises(ValueError, match="history"):
        s.check_extension(history, (dates, names, revised))
    with pytest.raises(ValueError, match="calendar"):
        s.check_extension(history, (dates[1:], names, data))
