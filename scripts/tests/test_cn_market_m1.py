"""Fault injection for the day desk's batch boundary and paper risk checks."""

from datetime import date, datetime, timedelta

import pytest

from scripts.cn_market import daily, trial
from scripts.cn_market import market_batch as mb
from scripts.cn_market.desk_risk import account, product
from scripts.cn_market.phase6 import market_panel
from scripts.cn_market.source import encoded

END = "20261009"


def test_paper_day_seals_both_arms_without_broker(tmp_path, monkeypatch):
    class AfterClose(datetime):
        @classmethod
        def now(cls, tz=None):
            return datetime.fromisoformat("2026-10-09T20:02:00+08:00").astimezone(tz)

    monkeypatch.setattr(daily, "datetime", AfterClose)
    base = tmp_path / "inputs" / END
    days = mb.acquire(base / "market", END, reader=synthetic([]))
    profile = dict(
        sessions=[END], previous=days[-2], rules="desk-v2", registry=dict(products={}, themes=[])
    )
    trial.prepare(tmp_path, profile, END, None)
    folder = tmp_path / "book" / END

    def edit(name, **fields):
        path = folder / (name + ".json")
        path.write_bytes(encoded(mb.load(path) | fields))

    edit("ideas", note="目录缺失，跳过")
    daily.scan(folder, base / "market")
    assert (folder / "events.md").exists() and not (folder / "scan").exists()
    edit("event_review", note="采集失败，未知")
    daily.scan(folder, base / "market")
    edit("review", reason="无提名", against="资料缺失", next="次日重查")
    daily.close(folder)
    record = trial.day_record(tmp_path, profile, END)
    assert record["recorded"] and not record["ready"] and not record["comparable"]
    assert record["risk"] and record["baseline"] == record["v2"] == []
    assert trial.evaluate(tmp_path, profile, END)["usage"]["records"] == 1


def synthetic(log, fault=None):
    def read(api, params, fields):
        k = params.get("ts_code", api)
        log.append(k)
        if api == "index_classify":
            rows = [[s, s[:6]] for s in mb.sector_codes()]
        else:
            start = date.fromisoformat(params["start_date"])
            length = (date.fromisoformat(params["end_date"]) - start).days + 1
            days = [start + timedelta(days=i) for i in range(length)]

            def opened(d):
                return d.weekday() < 5 and not "20261001" <= d.strftime("%Y%m%d") <= "20261007"

            if api == "trade_cal":
                rows = [[d.strftime("%Y%m%d"), int(opened(d))] for d in days]
            else:
                rows = [[k, d.strftime("%Y%m%d"), 100, 101, 50, 1] for d in days if opened(d)]
                if k == "801010.SI" and fault:
                    fault(rows)
        return dict(
            api=api,
            params=params,
            fields=fields,
            retrieved_at="2026-10-09T09:05:00Z",
            data=dict(fields=fields.split(","), items=rows),
        )

    return read


@pytest.mark.parametrize(
    "fault", [lambda r: r.pop(), lambda r: r.append(r[0]), lambda r: r[-1].__setitem__(3, None)]
)
def test_retry_only_incomplete_on_cross_month_holiday(tmp_path, fault):
    calls = []
    with pytest.raises(ValueError, match="801010"):
        mb.acquire(tmp_path, END, since="20260901", reader=synthetic(calls, fault))
    assert len(calls) == 36 and not (tmp_path / "manifest.json").exists()
    kept = (tmp_path / "000300.json").read_bytes()
    calls.clear()
    dates = mb.acquire(tmp_path, END, since="20260901", reader=synthetic(calls))
    assert calls == ["801010.SI"] and dates.index("20260901") >= 21
    assert (tmp_path / "000300.json").read_bytes() == kept
    assert market_panel(tmp_path)[0] == dates
    assert mb.acquire(tmp_path, END, since="20260901", reader=synthetic(calls)) == dates
    assert len(calls) == 1


def test_unsealed_stale_on_disk_and_revised_export(tmp_path, monkeypatch):
    folder = tmp_path / "g"
    calls = []
    with pytest.raises(ValueError):
        mb.acquire(folder, END, reader=synthetic(calls, lambda r: r.pop()))
    job = next(
        j
        for j in mb.jobs_for(mb.load(folder / "calendar.json")["params"]["start_date"], END)
        if j[0] == "801010"
    )
    stale = synthetic([], lambda r: r.pop())(*job[1:])
    (folder / "801010.json").write_bytes(encoded(stale))
    calls.clear()
    mb.acquire(folder, END, reader=synthetic(calls))
    assert calls == ["801010.SI"]

    def offline(*args, **kwargs):
        pytest.fail("offline export must not use the network")

    monkeypatch.setattr(mb, "Reader", offline)
    monkeypatch.setattr(daily.p, "fetch", offline)
    target = tmp_path / "pool"
    daily.fetch_inputs(END, target, tmp_path / "news", pool=folder)
    assert market_panel(target) == market_panel(folder)
    raw = folder / "801010.json"
    old = mb.load(raw)
    old["data"]["items"][-1][3] += 1
    raw.write_bytes(encoded(old))
    with pytest.raises(ValueError, match="evidence mismatch"):
        mb.acquire(target, END, pool=folder)
    manifest = mb.load(folder / "manifest.json")
    manifest["files"]["801010"] = mb.digest(old)
    (folder / "manifest.json").write_bytes(encoded(manifest))
    with pytest.raises(ValueError, match="修订"):
        mb.acquire(target, END, pool=folder)
    assert mb.load(target / "801010.json") != old


def test_trusted_provider(monkeypatch):
    monkeypatch.setenv("TS_GATEWAY_URL", "https://unexpected.invalid")
    with pytest.raises(ValueError):
        mb.Reader("gateway")
    assert mb.Reader("pro").variable == "TUSHARE_TOKEN"


def catalog(**changes):
    item = dict(
        type="domestic_equity_etf",
        status="listed",
        t_plus=1,
        industry="甲",
        index="X",
        known_on="20260731",
        list_date="20210101",
        close=0.8,
        trade_date=END,
        source="模拟名录",
    )
    return {"day": END, "products": {"515170.SH": item | changes}}


def portfolio(**changes):
    position = dict(
        code="515170.SH",
        book="satellite",
        lots=[dict(bought_on=END, qty=200)],
        stop_close=0.9,
        review_on="20261012",
        sellable=True,
        available_qty=200,
        logic_failed=False,
        risk_failed=False,
        price_failed=False,
    )
    return dict(
        day=END,
        market_ok=True,
        market_basis="test",
        overlap_ok=True,
        cooldown_until=None,
        nav=100,
        peak=100,
        max_drawdown_pct=4,
        cash=10,
        remaining_risk=1,
        positions=[position | changes],
    )


def test_dated_inventory_and_unexecuted_stop():
    assert not product(END, "600519.SH", catalog())
    for invalid in [
        dict(t_plus=0),
        dict(status="delisted"),
        dict(type="stock"),
        dict(known_on="20261010"),
        dict(delist_date=END),
    ]:
        assert not product(END, "515170.SH", catalog(**invalid))
    a = portfolio()
    r = account(END, a, catalog())
    assert r["checks"][0]["available_qty"] == 0
    assert r["checks"][0]["price_failed"] and "行情破位" in r["tasks"][0]
    assert "继续计入风险" in r["tasks"][0]
    a["positions"][0]["lots"].append(dict(bought_on="20260930", qty=100))
    a.update(nav=96)
    r = account(END, a, catalog())
    assert r["checks"][0]["available_qty"] == 100
    assert "风险触发" in r["tasks"][0] and r["drawdown_pct"] == 4
    assert account(END, a, catalog(trade_date="20260930"))["checks"][0]["price_failed"] is None
    assert account(END, portfolio(lots=[]), catalog())["blocks"]
    assert account(END, None, catalog())["blocks"]


def test_missing_market_keeps_exit_without_sealing_the_day(tmp_path, monkeypatch):
    import sys

    from scripts.cn_market.research import read_snapshot

    wallet, products = tmp_path / "account.json", tmp_path / "products.json"
    wallet.write_bytes(encoded(portfolio()))
    products.write_bytes(encoded(catalog()))
    book = tmp_path / "desk"
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "daily",
            "open",
            END,
            "--mode",
            "paper",
            "--market",
            str(tmp_path / "missing"),
            "--book",
            str(book),
            "--risk",
            str(wallet),
            "--products",
            str(products),
        ],
    )
    with pytest.raises(SystemExit) as e:
        daily.main()
    assert e.value.code != 0 and not (book / END).exists()
    status = read_snapshot(next((book / "attempts" / END).iterdir()))
    assert not status["allow_trade"] and "行情破位" in status["risk"]["tasks"][0]
