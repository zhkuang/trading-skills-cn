"""Offline fictional inputs for selection, attribution and exposure."""

import json
from datetime import date, timedelta
from pathlib import Path

import pytest

from scripts.cn_market.extend import load_jobs
from scripts.cn_market.phase2 import fund_at, information
from scripts.cn_market.phase2_cases import TRAVEL
from scripts.cn_market.phase2_data import BENCHMARKS
from scripts.cn_market.scan import at_day, evaluate, first_pick, match, outcome
from scripts.cn_market.source import digest, write_once


def fixture():
    days = [(date(2025, 1, 10) + timedelta(days=i)).strftime("%Y%m%d") for i in range(48)]
    names = {"B": "乙", "A": "甲", "C": "丙", "D": "丁"}
    data = {c: {d: {"close": 100, "pct_change": 0} for d in days} for c in [*names, *BENCHMARKS]}
    return days, names, data


def test_freeze_first_pick_ignores_the_next_day_and_breaks_ties_by_code():
    d, n, t = fixture()
    assert first_pick(d, n, t) is None
    for c in ("A", "B"):
        t[c]["20250206"]["close"] = 102
    original = first_pick(d, n, t)
    assert original["day"] == "20250206"
    assert original["ranking"][0]["code"] == "A"
    assert original["count"] == 2
    t["C"]["20250207"]["close"] = 220
    assert first_pick(d, n, t) == original
    t["A"]["20250204"]["close"] = None
    with pytest.raises(ValueError, match="incomplete ranking"):
        first_pick(d, n, t)


def test_relative_strength_alone_does_not_pass():
    d, n, t = fixture()
    t["A"][d[7]]["close"] = 97
    t[BENCHMARKS[0]][d[7]]["close"] = 94
    assert at_day(d, n, t, d[7])["count"] == 0
    assert outcome(d, t, d[7], "A", d[11])["continued"] is None
    assert outcome(d, t, d[7], "A", d[12])["continued"] is False


def test_initial_new_repeat_missing_and_absent_are_not_pooled():
    d, n, t = fixture()
    for k in (15, 16):
        t["A"][d[k]]["close"] = 110
    t["B"][d[16]]["close"] = 104
    t["C"][d[20]]["close"] = 101
    frames = [at_day(d, n, t, day) for day in d[15:23]]
    r = evaluate(frames, d, t)
    assert r["totals"]["initial"]["failed"] == 1
    assert r["totals"]["repeat"]["failed"] == 1
    assert r["totals"]["start"]["failed"] == 1
    assert r["totals"]["start"]["unknown"] == 1
    assert r["totals"]["absent"]["continued"] == 1
    assert d[17] in r["no_signal"]
    assert sum(row["continued"] is None for row in r["rows"]) == 5 * len(n)


def test_match_uses_only_the_fifteen_days_before_the_start():
    d, n, t = fixture()
    t["C"][d[5]]["pct_change"] = 0.5
    control = match(d, n, t, d[20], "A", ("B",))
    assert control["code"] == "D"
    t["D"][d[20]]["pct_change"] = 99
    assert match(d, n, t, d[20], "A", ("B",)) == control
    assert match(d, n, t, d[14], "A", ("B",)) is None


def test_same_date_diagnostic_excludes_partial_and_unmatched_days():
    from scripts.cn_market.scan import matched_days

    rows = [
        {"day": d, "state": s, "continued": v}
        for d, s, v in (
            ("a", "start", True),
            ("a", "start", True),
            ("a", "absent", False),
            ("b", "start", False),
            ("b", "absent", True),
            ("c", "start", True),
            ("d", "start", True),
            ("d", "absent", None),
        )
    ]
    m = matched_days(rows)
    assert (m["days"], m["start_better"], m["start_pct"], m["absent_pct"]) == (2, 1, 50, 50)


def test_disclosed_fund_version_cannot_be_replaced_by_later_release():
    row = {
        "symbol": "stub",
        "end_date": TRAVEL.period,
        "ann_date": TRAVEL.report_date,
        "mkv": TRAVEL.assets * 0.11,
    }
    assert fund_at(TRAVEL, [row], TRAVEL.report_date) is None
    late = dict(row, mkv=TRAVEL.assets, ann_date="20240830")
    f = fund_at(TRAVEL, [row, late], "20240722")
    assert f["top3_pct"] is None
    assert f["covered_pct"] == 11
    assert f == fund_at(TRAVEL, [row, late], "20240906")
    with pytest.raises(ValueError):
        fund_at(TRAVEL, [row, row], "20240722")
    assert "increase" not in [x["id"] for x in information(TRAVEL, "20240803")]
    assert "increase" in [x["id"] for x in information(TRAVEL, "20240805")]


def test_batch_rejects_corruption_and_wrong_plan(tmp_path: Path):
    job = ("sample", "daily", {}, "close")
    entry = {
        "api": "daily",
        "params": {},
        "fields": "close",
        "retrieved_at": "2026-12-01T12:00:00+08:00",
        "data": {"fields": ["close"], "items": [[1]]},
    }
    write_once(tmp_path / "sample.json", entry)
    write_once(
        tmp_path / "manifest.json", {"version": 1, "base": "v1", "files": {"sample": digest(entry)}}
    )
    assert load_jobs(tmp_path, [job], "v1")["sample"] == [{"close": 1}]
    with pytest.raises(ValueError):
        load_jobs(tmp_path, [job], "v2")
    (tmp_path / "sample.json").write_text(json.dumps(dict(entry, params={"limit": 1})), "utf8")
    with pytest.raises(ValueError):
        load_jobs(tmp_path, [job], "v1")


def test_complete_pipeline_with_no_pick_and_unfilled_entry(tmp_path, monkeypatch):
    from scripts.cn_market import phase2, scan
    from scripts.cn_market.extend import sector_codes
    from scripts.cn_market.phase2_data import FUNDS
    from scripts.cn_market.research import read_snapshot

    def fake(scope, folder, sources):
        start = date(2024, 4, 1)
        days = [(start + timedelta(days=i)).strftime("%Y%m%d") for i in range(365)]
        if scope == "scan":
            codes = sector_codes()
            result = {
                "calendar": [{"cal_date": d, "is_open": 1} for d in days],
                "def": [{"index_code": c, "industry_name": c} for c in codes],
            }
            for c in [*codes, *BENCHMARKS]:
                result[c[:6]] = [
                    {
                        "trade_date": d,
                        "ts_code": c,
                        "open": 10,
                        "close": 10,
                        "pct_chg": 0,
                        "pct_change": 0,
                    }
                    for d in days
                ]
            return result
        code = FUNDS[scope][0]
        rows = [
            {"ts_code": code, "trade_date": d, "open": 1, "close": 1, "vol": 100, "adj_factor": 1}
            for d in days
        ]
        return {"product": rows, "limits": [], "factor": rows, "holdings": []}

    monkeypatch.setattr(scan, "batch", fake)
    monkeypatch.setattr(phase2, "batch", fake)
    monkeypatch.setattr(phase2, "CASES", {"travel": TRAVEL})
    lock = tmp_path / "lock"
    out = tmp_path / "result"
    scan.freeze_pick(tmp_path, lock)
    assert json.loads((lock / "pick.json").read_text("utf8")) is None
    phase2.build(tmp_path, lock, out)
    report = json.loads((out / "travel/replay.json").read_text("utf8"))
    assert report["entries"][0]["unfilled"] == ["20240805"]
    assert report["entries"][0]["pnl_cny"] is None
    assert report["entries"][1]["entry"] is None
    snap = read_snapshot(out / "travel/days/20240722")
    assert phase2.note(snap) == (out / "travel/days/20240722/review.md").read_text("utf8")
    assert len(read_snapshot(out / "scan/20250205")["ranking"]) == 31
    assert (out / "index.html").is_file()
    (lock / "pick.json").write_text("{}", "utf8")
    with pytest.raises(ValueError, match="selection mismatch"):
        phase2.build(tmp_path, lock, tmp_path / "changed")
