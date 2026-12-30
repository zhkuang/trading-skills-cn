"""Synthetic sessions only. Fail on network use. Never touch the live ledger."""

import sys
from pathlib import Path
from unittest.mock import patch

from scripts.cn_market import (
    daily,
    events,
    phase6,
    v3,
    v3_book,
    v3_news,
    v3_products,
)
from scripts.cn_market import verify_trial as sandbox
from scripts.cn_market.market_batch import acquire, load
from scripts.cn_market.research import read_snapshot
from scripts.cn_market.source import encoded


def test_two_seals_replay_and_stop(tmp_path, monkeypatch):
    home = Path(__file__).resolve().parents[2]
    path = home / "docs/internal/cases/desk-v3-registry.json"
    reg = load(path)
    clock = sandbox.TestClock
    for m in (v3, v3_products, v3_book, v3_news, daily):
        monkeypatch.setattr(m, "datetime", clock)
    monkeypatch.setattr(v3, "version", lambda pkg: "isolated")
    monkeypatch.setattr(phase6, "fetch", sandbox.news)
    monkeypatch.setattr(
        "socket.socket.connect", lambda *a: (_ for _ in ()).throw(AssertionError("network"))
    )

    def edit(file, **kw):
        file.write_bytes(encoded(load(file) | kw))

    def invoke(action, day, h=20, m=0):
        clock.stamp = events.cutoff(day).replace(hour=h, minute=m)
        with patch.object(sys, "argv", ["v3", action, day, "--run", run, "--base", str(tmp_path)]):
            v3.main()

    clock.stamp = events.cutoff("20261230")
    for run in ("rehearsal-1", "formal"):
        root = tmp_path / run
        profile = v3.register(tmp_path, run, reg)
        for i, day in enumerate(profile["sessions"]):
            raw = sandbox.fixture(v3.trial, profile, day)

            def reader(api, p, fields, *, raw=raw, day=day):
                code = p.get("ts_code")
                if api == "news":
                    at = p["start_date"][:10] + " 09:10:00"
                    rows = (
                        [[at, "模拟消息" + at, "隔离样例"]]
                        if p["start_date"] <= at < p["end_date"]
                        else []
                    )
                elif api == "anns_d":
                    d = p["ann_date"]
                    rows = [[d, "16:00:00", code, f"https://example.invalid/{code}/{d}", "合同"]]
                elif api == "suspend_d":
                    rows = []
                elif api == "etf_basic":
                    product = reg["products"][code]
                    rows = [[code, product["list_date"], "L", product["index_code"], "纯境内"]]
                elif api == "index_classify":
                    rows = [list(x) for x in reg["industries"].items()]
                elif api.startswith("etf_") and api.endswith("cons"):
                    rows = [[code, day, "600001.SH", 1, "允许"]]
                else:
                    data = raw(api, p, fields)
                    if api == "fund_daily":
                        for r in data["data"]["items"]:
                            r[-1] = 20000
                    return data
                return dict(
                    api=api,
                    params=p,
                    fields=fields,
                    retrieved_at=clock.stamp.isoformat(),
                    data=dict(
                        fields=fields.split(",")
                        if fields
                        else ["ann_date", "ann_time", "ts_code", "url", "title"],
                        items=rows,
                    ),
                )

            monkeypatch.setattr(v3, "Reader", lambda provider: reader)
            invoke("collect", day, 18, 20)
            if i < profile["observations"]:
                invoke("events", day, 19, 46)
            invoke("open", day)
            if not i:
                local = root / "local"
                acquire(local, day, pool=root / "inputs" / day / "market")
                assert phase6.market_panel(local) == phase6.market_panel(
                    root / "inputs" / day / "market"
                )
            folder = root / "book" / day
            if i >= profile["observations"]:
                assert not folder.exists()
                continue
            edit(folder / "ideas.json", note="样例无新增")
            invoke("scan", day)
            assert not (folder / "scan.md").exists()
            lead = dict(
                item=1,
                industry=list(reg["products"].values())[i % 6]["industry"],
                event="合同",
                prior="意向",
                increment="签署",
                why="订单",
                impact="销量",
                against="延期",
                verify="交付",
                abandon="取消",
            )
            edit(folder / "event_review.json", note="合同样例", leads=[lead])
            invoke("scan", day)
            edit(
                folder / "review.json",
                reason="跳过",
                against="缺账户",
                next="待交付",
                review_on="20271231",
                abandon="取消",
            )
            invoke("close", day, 20, 10)
            assert not read_snapshot(folder / "decision")["allow_trade"]
            if not i:
                invoke("nav", day, 21)
        invoke("finish", day, 21, 30)
        report = read_snapshot(root / "conclusion")
        assert not report["violations"]
        if run == "formal":
            assert report["score"]["days"] == 20 and report["usability"]["complete"] == 20
            assert report["score"]["etf"]["5"]["arms"]["v3"]["verified"] == 20
            assert report["usability"]["status"] == "人工耗时未验证"
        else:
            assert report["rehearsal"]["passed"]
