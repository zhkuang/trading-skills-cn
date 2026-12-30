"""Arrival boundaries, missing source flags and version-aware duplicate suppression."""

import pytest

from scripts.cn_market import events as e
from scripts.cn_market.research import read_snapshot


def notice(stamp, key="one", version="v1", published="2026-12-30T15:33:00"):
    return e.event(
        "manual", key, "政策", "https://example.org/p", published, stamp + "+08:00", version=version
    )


def test_cutoff_and_dedup():
    first = notice("2026-12-30T19:59:00")
    late = notice("2026-12-30T20:01:00", "two")
    version = notice("2026-12-30T20:00:00", version="v2")
    rows = [first, late, version, notice("2026-12-31T10:00:00")]
    today = e.select(rows, "20261229", "20261230")
    tomorrow = e.select(rows, "20261230", "20261231")
    assert [r["version"] for r in today] == ["v1", "v2"]
    assert all(r["after_close"] for r in today)
    assert [r["key"] for r in tomorrow] == ["two"]
    assert not tomorrow[0]["after_close"]


def test_bare_dates_and_placeholder_midnight():
    for published in ["20261230", "2026-12-30 00:00:00"]:
        r = notice("2026-12-30T11:00:00", published=published)
        assert e.select([r], "20261229", "20261230") == []
        assert e.select([r], "20261230", "20261231")[0]["time_unknown"]
    with pytest.raises(ValueError):
        e.local("2026-12-30 15:00:00")


def test_reader_queries_both_sources_and_reports_degradation(tmp_path):
    def query(api, params, fields):
        if api == "anns_d":
            if params["start_date"] == "20261229":
                raise OSError("offline")
            data = dict(
                fields=["ann_date", "ann_time", "ts_code", "url", "title"],
                items=[["20261230", "18:10:00", "000001.SZ", "https://example.org/a", "公告"]],
            )
        else:
            data = dict(fields=fields.split(","), items=[["2026-12-30 15:05:00", None, "快讯正文"]])
        return dict(api=api, params=params, data=data, retrieved_at="2026-12-30T11:55:00Z")

    folder = e.collect(tmp_path, "20261229", "20261230", query)
    assert len(read_snapshot(folder)["runs"]) == 7
    result = e.window(tmp_path, "20261229", "20261230")
    assert result["issues"] == ["anns_d failed"]
    assert {r["title"] for r in result["items"]} == {"公告", "快讯正文"}
    assert all(r["after_close"] for r in result["items"])
    assert len(e.window(tmp_path, "20261230", "20261231")["items"]) == 0
    assert len(e.window(tmp_path, "20261230", "20261231")["issues"]) == 2


@pytest.mark.parametrize("time,flag", [("11:41:00", "early"), ("12:01:00", "late")])
def test_partial_slice_cannot_masquerade_as_full_day(tmp_path, time, flag):
    def query(api, params, fields):
        if api == "anns_d":
            data = dict(
                fields=["ann_date", "ts_code", "url", "title"],
                items=[[params["start_date"], "000001.SZ", "https://example.org/a", "公告"]],
            )
        else:
            data = dict(fields=fields.split(","), items=[["2026-12-30 18:10:00", "快讯", "正文"]])
        stamp = time if params["end_date"] == "2026-12-30 20:00:00" else "11:55:00"
        return dict(api=api, params=params, data=data, retrieved_at=f"2026-12-30T{stamp}Z")

    e.collect(tmp_path, "20261229", "20261230", query)
    result = e.window(tmp_path, "20261229", "20261230")
    assert result["issues"] == ["news " + flag]
    assert "最后实收" in e.render(result)
