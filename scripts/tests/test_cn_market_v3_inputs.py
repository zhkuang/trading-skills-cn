"""Coverage boundaries of version 3. No secrets, live requests or network fixtures."""

import pytest

from scripts.cn_market import events
from scripts.cn_market import v3_breadth as breadth
from scripts.cn_market import v3_news as news
from scripts.cn_market.research import save_snapshot
from scripts.cn_market.source import digest

D = "20261230"
P = "20261229"
STAMP = "2026-12-30T19:50:00+08:00"


def frame(n, *, missing=(), halt=None, unknown=(), qty=None):
    cons = [dict(con_code=f"{i:06}.SZ", qty=1, trade_date=D) for i in range(50)]
    quotes = {r["con_code"]: int(i < n) for i, r in enumerate(cons) if i not in missing}
    if qty is not None:
        cons[-1]["qty"] = qty
    return breadth.panel(D, cons, quotes, halt or [], 0, key_members=list(unknown))


def test_true_suspension_vs_missing_intraday_and_reopen():
    r = dict(ts_code="000049.SZ", trade_date=D, suspend_type="S", suspend_timing=None)
    full = frame(20, missing=[49], halt=[r])
    assert full["expected"] == 49 and full["coverage"] == 1 and full["stopped"] == [r["ts_code"]]
    for flag in [
        dict(r, suspend_timing="10:30-11:30"),
        dict(r, suspend_type="R"),
        {k: v for k, v in r.items() if k != "suspend_timing"},
    ]:
        x = frame(20, missing=[49], halt=[flag])
        assert x["expected"] == 50 and x["bounds"] == [0.4, 0.42] and x["issues"]
    assert frame(20, halt=[r])["issues"]
    assert breadth.growth(frame(20), full)["common"] == 49


def test_known_out_of_scope_rows_are_not_missing_quotes():
    basket = [
        dict(trade_date=D, con_code=k, qty=v)
        for k, v in [("XJ", 0), ("920699.BJ", 100), ("000001.SZ", 100)]
    ]
    f = breadth.panel(D, basket, {"000001.SZ": 1}, [], 0)
    assert not f["issues"] and f["expected"] == 1 and len(f["excluded"]) == 2
    basket[1]["con_code"] = "??"
    assert breadth.panel(D, basket, {"000001.SZ": 1}, [], 0)["issues"]


def test_improvement_only_when_bounds_do_not_overlap():
    q = frame(20, missing=[49], unknown=["000001.SZ"])
    assert breadth.growth(frame(19), q)["improved"]
    assert breadth.growth(frame(20), q)["improved"] is None
    assert breadth.growth(frame(21), q)["improved"] is False
    assert (
        breadth.growth(frame(1), frame(4, missing=[49], unknown=["000049.SZ"]))["improved"] is None
    )
    assert breadth.growth(frame(10), frame(22, qty=0))["improved"] is None
    assert breadth.growth(frame(10), frame(30, missing=range(7, 50)))["improved"] is None
    gaps = {"地产": dict(reason="缺关键权重", improved=None)}
    assert breadth.coverage([], dict(issues=[]), gaps, ["A缺价"], ["未知账户"])["comparable"]
    assert not breadth.coverage([], dict(issues=[]), gaps, [], [], uncertain_seats=["地产"])[
        "comparable"
    ]


def table(api, p, rows, t=STAMP):
    fields = (
        ["ann_date", "ts_code", "url", "title", "rec_time"]
        if api == "anns_d"
        else ["datetime", "title", "content"]
    )
    return dict(api=api, params=p, fields="", retrieved_at=t, data=dict(fields=fields, items=rows))


def ann(i, p):
    return [
        p["ann_date"],
        "000001.SZ",
        "https://example.org/" + str(i),
        "重大合同" + str(i),
        "16:10:00",
    ]


@pytest.mark.parametrize(
    "mode,status",
    [
        ("normal", "ok"),
        ("repeat", "repeat"),
        ("omit", "boundary"),
        ("limit", "capped"),
        ("none", "empty"),
        ("error", "failed"),
    ],
)
def test_pagination(mode, status):
    def read(api, p, fields):
        i = p["offset"]
        if mode == "error":
            raise OSError()
        if i and mode == "repeat":
            i = 0
        if i and mode == "omit":
            i += 1
        n = 0 if mode == "none" else 6
        return table(api, p, [ann(j, p) for j in range(i, min(i + 3, n))])

    res = news.pages(read, dict(ann_date=D), size=3, max_pages=1 if mode == "limit" else 10)
    assert res["status"] == status
    if mode == "normal":
        assert res["records"] == 6 and len(res["entries"]) == 3


def test_recovery_timing_and_summary(tmp_path):
    def reader(api, p, fields):
        if api == "news":
            t = "2026-12-30 09:15:00"
            rows = [[t, "消息", "证据"]] if p["start_date"] <= t < p["end_date"] else []
            return table(api, p, rows, stamp)
        return table(api, p, [ann(i, p) for i in range(32)], stamp)

    stamp = "2026-12-30T18:00:00+08:00"
    before = news.collect(tmp_path, P, D, reader, ["000001.SZ"])
    assert any("early" in i for i in news.window(tmp_path, P, D, ["000001.SZ"])["issues"])
    stamp = STAMP
    after = news.collect(tmp_path, P, D, reader, ["000001.SZ"])
    result = news.window(tmp_path, P, D, ["000001.SZ"])
    assert before != after and before.is_dir() and not result["issues"]
    assert news.render(result).count("- [") == 20
    assert news.render(result, True).count("- [") == len(result["items"])
    assert news.window(tmp_path, P, D, [])["issues"]


@pytest.mark.parametrize("mode", ["empty", "partial", "failed_probe", "consistent"])
def test_long_window_cannot_hide_observed_events(tmp_path, mode):
    first = ["2026-12-30 08:05:00", "开盘前", "早间消息"]
    after = ["2026-12-30 15:30:00", "合同取消", "反证"]

    def reader(api, p, fields):
        if api == "anns_d":
            return table(api, p, [], STAMP)
        a, b = p["start_date"], p["end_date"]
        if mode == "failed_probe" and a == "2026-12-30 15:00:00":
            raise OSError()
        rows = [r for r in (first, after) if a <= r[0] < b]
        if a == "2026-12-30 08:00:00" and mode in ("empty", "partial"):
            rows = [] if mode == "empty" else [first]
        return table(api, p, rows, STAMP)

    news.collect(tmp_path, P, D, reader)
    result = news.window(tmp_path, P, D)
    assert sum(e["title"] == "合同取消" for e in result["items"]) == 1
    if mode == "consistent":
        assert not result["issues"] and len(result["items"]) == 2
    elif mode == "failed_probe":
        assert any("未完成" in s for s in result["issues"])
    else:
        assert any("长窗口缺 1 条" in s for s in result["issues"])
        news.collect(tmp_path, P, D, reader)
        assert news.window(tmp_path, P, D)["issues"]


def test_late_data_updates_and_never_backfills(tmp_path):
    rows = []
    for i, (clock, title) in enumerate(
        [("19:59", "印发政策通知"), ("20:00", "风险澄清"), ("20:01", "重大合同")]
    ):
        rows.append(
            events.event(
                "manual",
                str(i),
                title,
                "https://example.org",
                "2026-12-30 15:00:00",
                "2026-12-30T" + clock + ":00+08:00",
            )
        )
    rows.append(dict(rows[0], key="another", title="转载：" + rows[0]["title"]))
    obj = dict(day=D, manual=rows)
    save_snapshot(obj, tmp_path / D / digest(obj))
    a = news.window(tmp_path, P, D)
    b = news.window(tmp_path, D, "20261231")
    assert len(a["items"]) == 3 and len(news.rank_items(a)) == 2
    assert len(b["items"]) == 1 and b["items"][0]["title"] == "重大合同"
    assert "风险与反证" in news.render(a) and "印发政策通知" in news.render(a)
    assert "重大合同" not in news.render(a)
