"""All inputs are fictional. These checks never read the actual trial outcomes."""

import json
from copy import deepcopy
from datetime import date, timedelta

import pytest

from scripts.cn_market import phase4, phase4_score
from scripts.cn_market.phase2_data import BENCHMARKS
from scripts.cn_market.research import read_snapshot, save_snapshot
from scripts.cn_market.source import write_once


def panel():
    days = [(date(2026, 1, 20) + timedelta(days=i)).strftime("%Y%m%d") for i in range(42)]
    names = {"A": "甲", "B": "乙"}
    data = {
        c: {d: {"close": 100, "open": 100, "amount": 1, "pct_change": 0} for d in days}
        for c in [*names, *BENCHMARKS]
    }
    data["A"]["20260202"]["close"] = 103
    data["A"]["20260209"]["close"] = 104
    return days, names, data


def fixture():
    p = panel()
    return [phase4.packet(p, d, d, []) for d in ["20260202", "20260209"]]


def decisions():
    first = [[d, "乙", None, None, "乙", "依据", "反证", "复查"] for d in ("20260202", "20260209")]
    second = [[d, ["A"], "甲", "相同", "相异", "理由", "下一步"] for d in ("20260202", "20260209")]
    return first, second


def test_packet_never_reads_the_next_day_or_news_from_another_day():
    days, names, data = panel()
    d = "20260202"
    news = [{"date": "20260201", "title": "旧消息"}]
    before = phase4.packet((days, names, data), d, d, news)
    for c in data:
        del data[c]["20260203"]
    assert phase4.packet((days, names, data), d, d, news) == before
    assert before["rule"] == "甲"
    with pytest.raises(ValueError, match="news date"):
        phase4.packet((days, names, data), d, d, [{"date": d, "title": "过晚"}])
    assert phase4.titles(news * 2, d) == ["旧消息"]


def test_calendar_moves_forward_but_never_reuses_an_outcome(monkeypatch):
    dates = panel()[0]
    monkeypatch.setattr(phase4, "ANCHORS", ("20260202", "20260209"))
    dates.remove("20260202")
    assert phase4.timeline(dates)[0] == ("20260202", "20260203")
    monkeypatch.setattr(phase4, "ANCHORS", ("20260202", "20260208"))
    with pytest.raises(ValueError, match="overlapping"):
        phase4.timeline(dates)


def test_no_invented_headlines_no_future_memory_and_no_unlisted_switch():
    frames = fixture()
    first, second = decisions()
    invalid = deepcopy(first)
    invalid[0][2:4] = ["甲", 1]
    with pytest.raises(ValueError, match="news link"):
        phase4.validate(frames, invalid)
    initial = phase4.validate(frames, first)
    with pytest.raises(ValueError, match="unavailable"):
        phase4.validate(frames, second, initial, [{"id": "A", "through": "20260202"}])
    second[0][2] = "丙"
    with pytest.raises(ValueError, match="unsupported"):
        phase4.validate(frames, second, initial, [{"id": "A", "through": "20250331"}])
    with pytest.raises(ValueError):
        phase4.validate(frames, first[:-1])


def test_reveal_is_gated_before_raw_inputs_and_locks_cannot_be_rewritten(tmp_path, monkeypatch):
    f = fixture()
    save_snapshot({"version": 1, "frames": f}, tmp_path / "evidence")
    first, second = decisions()
    write_once(tmp_path / "m.json", first)
    write_once(tmp_path / "k.json", second)
    monkeypatch.setattr(phase4_score, "inputs", lambda *_: pytest.fail("read outcomes too soon"))
    with pytest.raises(FileNotFoundError):
        phase4.lock(tmp_path, "K", tmp_path / "k.json")
    phase4.lock(tmp_path, "M", tmp_path / "m.json")
    with pytest.raises(FileExistsError):
        phase4.lock(tmp_path, "M", tmp_path / "m.json")
    with pytest.raises(FileNotFoundError):
        phase4_score.reveal(tmp_path, tmp_path)
    phase4.lock(tmp_path, "K", tmp_path / "k.json")
    assert phase4.checked(tmp_path)[0] == f
    snap = read_snapshot(tmp_path / "M")
    snap["rows"][0]["pick"] = None
    (tmp_path / "M/snapshot.json").write_text(json.dumps(snap), "utf8")
    with pytest.raises(ValueError, match="integrity"):
        phase4.checked(tmp_path)


def test_skip_is_neither_a_win_nor_a_fabricated_trade():
    p = panel()
    frames = fixture()
    first, second = decisions()
    second[0][2] = None
    p[2]["A"]["20260207"]["close"] = 110
    p[2]["A"]["20260214"]["close"] = 84
    m = phase4.validate(frames, first)
    k = phase4.validate(frames, second, m, [{"id": "A", "through": "20250331"}])
    rows = [phase4_score.measure(p, f, a, b) for f, a, b in zip(frames, m, k, strict=True)]
    r = phase4_score.assess(rows)
    assert r["totals"]["K"]["skipped_rule_positive"] == 1
    assert r["totals"]["K"]["continued"] == 0
    assert r["totals"]["K"]["losses"] == 1
    assert r["totals"]["K"]["mean_active"] == -8
    assert r["totals"]["K"]["selected_active"] == -16
    assert not r["additional_test_only"]
    p[2]["A"]["20260203"]["open"] = None
    with pytest.raises(ValueError, match="missing open"):
        phase4_score.measure(p, frames[0], m[0], k[0])


def test_best_period_cannot_hide_other_losses():
    rows = [{"day": i, "active": {"K": v, "R": 0}} for i, v in enumerate([9, -5, 1, 1])]
    t = {k: {"losses": 0} for k in ("R", "K")}
    result = phase4_score.compare(rows, "K", "R", t)
    assert result["mean"] > 0 and result["without_best"] < 0
    assert not result["passes"]


def test_missing_news_is_explicit_and_market_must_be_complete(tmp_path):
    from scripts.cn_market.phase4_data import batch, plan, seal_news

    folder = tmp_path / "news"
    folder.mkdir()
    name, api, params, fields = next(plan("news"))
    entry = {
        "api": api,
        "params": params,
        "fields": fields,
        "retrieved_at": "2026-12-30T12:00:00+08:00",
        "data": {"fields": ["date", "title"], "items": [[params["date"], "已取到"]]},
    }
    write_once(folder / (name + ".json"), entry)
    assert seal_news(tmp_path) == list(phase4.ANCHORS[1:])
    assert list(batch("news", tmp_path)) == [name]
    with pytest.raises(FileNotFoundError):
        batch("market", tmp_path)
    with pytest.raises(FileExistsError):
        seal_news(tmp_path)
    write_once(folder / "20260302.json", entry)
    with pytest.raises(ValueError, match="missing news"):
        batch("news", tmp_path)


def test_full_report_is_offline_and_headlines_are_inert(tmp_path, monkeypatch):
    f = fixture()
    f[0]["headlines"] = ["</script><script>alert(1)</script>"]
    save_snapshot({"version": 1, "frames": f}, tmp_path / "evidence")
    for stage, draft in zip("MK", decisions(), strict=True):
        path = tmp_path / (stage + ".json")
        write_once(path, draft)
        phase4.lock(tmp_path, stage, path)
    for key in ("market", "news"):
        (tmp_path / key).mkdir()
        write_once(tmp_path / key / "manifest.json", {})
    monkeypatch.setattr(phase4_score, "inputs", lambda root: (panel(), f))
    phase4_score.reveal(tmp_path, tmp_path)
    html = (tmp_path / "results/index.html").read_text("utf8")
    assert "__PAYLOAD__" not in html and "<script>alert(1)" not in html
    assert "AI 初判" in (tmp_path / "results/review.md").read_text("utf8")
    f[1]["count"] = 999
    with pytest.raises(ValueError, match="recomputed evidence"):
        phase4_score.reveal(tmp_path, tmp_path)
