"""Small, fictional fixtures. These tests never request network data."""

from datetime import date, timedelta

import pytest

from scripts.cn_market import research as cn
from scripts.cn_market.replay import scenario
from scripts.cn_market.source import DAY, digest, load_batch, validate_table, write_once


def sessions():
    return [
        (date(2024, 7, 22) + timedelta(days=i)).strftime("%Y%m%d") for i in range(20) if i % 7 < 5
    ]


def test_disclosure_cutoff():
    days = sessions()
    assert cn.disclosed("20240725", DAY, days) is False
    assert cn.disclosed("20240725", "20240726", days)
    assert not cn.disclosed("20240726", "20240727", days)
    assert not cn.disclosed(None, DAY, days)
    assert not any(r["id"] == "increase" for r in cn.events(DAY, days))
    assert any(r["id"] == "increase" for r in cn.events("20240726", days))


def test_identity_and_membership():
    assert cn.active({"in_date": "20240401", "out_date": DAY}, DAY) is False
    assert cn.active({"in_date": DAY, "out_date": None}, DAY)
    rows = [
        {"ts_code": c, "trade_date": DAY, "pct_chg": 1}
        for c in ("300114.SZ", "302132.SZ", "830001.BJ")
    ]
    assert set(cn.price_map(rows, DAY)) == {"300114.SZ"}
    with pytest.raises(ValueError):
        cn.price_map(rows + rows, DAY)


def test_schema_and_missing_quotes():
    with pytest.raises(ValueError):
        validate_table({"fields": ["close"], "items": [[]]}, "close")
    r = cn.breadth({"A", "B", "C", "D"}, {"A": {"pct_chg": 0}, "B": {"pct_chg": 2}}, {"D"})
    assert r["up"] == 1 and r["flat"] == 1 and r["down"] == 0
    assert r["unexplained"] == ["C"] and r["halted"] == ["D"]
    assert r["evaluation_coverage"]["verdict"] == "partial"


def test_history_never_bridges_a_gap():
    days = sessions()
    quotes = {d: {"close": 100 + i} for i, d in enumerate(days)}
    assert cn.change(quotes, days[:6]) == 5
    quotes.pop(days[3])
    assert cn.change(quotes, days[:6]) is None


def test_frozen_report_and_tamper(tmp_path):
    base = cn.freeze(fake(), DAY)
    original = digest(base)
    assert base["evidence"]["weights"] == []
    assert base["evidence"]["nav"] == []
    other = fake()
    other["sector"].append({"trade_date": "20240731", "ts_code": cn.SW, "close": 777})
    assert digest(cn.freeze(other, DAY)) == original
    out = tmp_path / "one"
    cn.save_snapshot(base, out)
    assert cn.read_snapshot(out) == base
    (out / "snapshot.json").write_text("{}", encoding="utf8")
    with pytest.raises(ValueError):
        cn.read_snapshot(out)


def fake():
    days = sessions()
    return {
        "calendar": [{"cal_date": d, "is_open": 1} for d in days],
        "sector": [{"trade_date": DAY, "ts_code": cn.SW, "close": 101, "pct_change": 1}],
        "weights": [{"trade_date": "20240731", "con_code": "000123.SZ"}],
        "nav": [{"nav_date": DAY, "ann_date": "20240726", "unit_nav": 1.0}],
        "holdings": [{"ann_date": "20240830", "end_date": "20240630"}],
    }


def test_no_lookahead_in_holdings_and_nav():
    tables = fake()
    tables["holdings"] = [
        {"ann_date": d, "end_date": "20240630", "symbol": symbol, "ts_code": cn.ETF}
        for d, symbol in [("20240719", "A"), ("20240725", "B"), ("20240726", "C")]
    ]
    tables["nav"][0]["ts_code"] = cn.ETF
    assert [r["symbol"] for r in cn.freeze(tables, DAY)["evidence"]["holdings"]] == ["A"]
    assert [r["symbol"] for r in cn.freeze(tables, "20240726")["evidence"]["holdings"]] == ["B"]
    assert [r["symbol"] for r in cn.freeze(tables, "20240729")["evidence"]["holdings"]] == ["C"]
    assert cn.freeze(tables, "20240726")["evidence"]["nav"] == []
    assert cn.freeze(tables, "20240729")["evidence"]["nav"]
    assert not cn.disclosed("20240230", DAY, sessions())


def test_partial_and_duplicate_pages():
    parts = {"q_0": [{"ts_code": "A"}, {"ts_code": "B"}]}
    assert cn.pages(parts, "q", 2, 2) == []
    parts["q_1"] = [{"ts_code": "A"}]
    with pytest.raises(ValueError, match="overlapping"):
        cn.pages(parts, "q", 2, 2)


def test_local_batch_integrity(tmp_path):
    from scripts.cn_market.source import queries

    name, api, params, fields = next(queries())
    entry = {
        "api": api,
        "params": params,
        "fields": fields,
        "data": {"fields": ["cal_date", "is_open"], "items": [[DAY, 1]]},
    }
    write_once(tmp_path / "batch.json", {"version": 1, "files": {name: digest(entry)}})
    write_once(tmp_path / "calendar.json", entry)
    assert cn.normalize(load_batch(tmp_path))["calendar"] == [{"cal_date": DAY, "is_open": 1}]
    (tmp_path / "calendar.json").write_text("{}", encoding="utf8")
    with pytest.raises(ValueError, match="mismatch"):
        load_batch(tmp_path)


def simulated_days():
    result = []
    for i, d in enumerate(sessions()[:5]):
        result.append(
            {
                "day": d,
                "market_candidate": i == 0,
                "excess_pp": -1 if i > 1 else 1,
                "information": [{"id": "increase"}],
                "series": {
                    "limits": {d: {"down_limit": 9, "up_limit": 11}},
                    "product": {
                        d: {"open": 9 if i == 2 else 10, "close": 9.6 if i >= 1 else 10, "vol": 50}
                    },
                    "factor": {d: {"adj_factor": 1}},
                },
            }
        )
    return result


def test_scenario_waits_for_next_open_and_preserves_unfilled_risk():
    days = simulated_days()
    risk = scenario(days, "risk")
    assert risk["entry"]["day"] == days[1]["day"]
    assert risk["exit_trigger"]["day"] == days[1]["day"]
    assert risk["unfilled"] == [days[2]["day"]]
    assert risk["exit"]["day"] == days[3]["day"]
    assert risk["pnl_cny"] == -20
    assert scenario(days[:3], "risk")["exit"] is None
    assert scenario(days, "market")["exit_trigger"]["day"] == days[2]["day"]
    assert scenario(days, "thesis")["pnl_cny"] is None


def test_missing_input_and_factor_change_do_not_create_fills():
    days = simulated_days()
    days[1]["series"]["limits"].clear()
    assert scenario(days, "risk")["entry"] is None
    days = simulated_days()
    days[2]["series"]["factor"][days[2]["day"]]["adj_factor"] = 2
    assert scenario(days, "risk")["pnl_cny"] is None
    assert not cn.freeze(fake(), DAY)["risk"]["allow_new"]


def test_unsafe_table_and_future_policy_are_rejected():
    with pytest.raises(ValueError):
        validate_table({"fields": ["close", "close"], "items": [[1, 1]]}, "close")
    assert not any(x["id"] == "implementation" for x in cn.events("20240826", ["20240826"]))
    assert any(x["id"] == "implementation" for x in cn.events("20240827", ["20240826", "20240827"]))


def test_missing_benchmark_never_defaults():
    s = cn.freeze(fake(), DAY)
    assert s["market_candidate"] is None
    assert s["breadth"] is None
    assert s["excess_pp"] is None


def test_build_is_repeatable_offline_and_excludes_later_evidence(tmp_path, monkeypatch):
    import socket

    from scripts.cn_market.report import build, daily_report
    from scripts.cn_market.source import queries

    def no_network(*args, **kwargs):
        raise AssertionError("network forbidden during replay")

    monkeypatch.setattr(socket, "socket", no_network)
    data = tmp_path / "local"
    data.mkdir()
    start = date(2024, 7, 1)
    name, api, params, fields = next(queries())
    days = [start + timedelta(days=i) for i in range(92)]
    entry = {
        "api": api,
        "params": params,
        "fields": fields,
        "retrieved_at": "2025-01-01T00:00:00Z",
        "data": {
            "fields": ["cal_date", "is_open"],
            "items": [[d.strftime("%Y%m%d"), int(d.weekday() < 5)] for d in days],
        },
    }
    write_once(data / "batch.json", {"version": 1, "files": {name: digest(entry)}})
    write_once(data / "calendar.json", entry)
    for out in (tmp_path / "a", tmp_path / "b"):
        build(data, out)
        day = out / "days" / DAY
        assert daily_report(cn.read_snapshot(day)) == (day / "review.md").read_text(encoding="utf8")
        assert "20240826" not in (day / "snapshot.json").read_text(encoding="utf8")
        assert not (out / "panel").exists()
        assert "20240826" in (out / "index.html").read_text(encoding="utf8")
    for path in (tmp_path / "a").rglob("*"):
        if path.is_file():
            assert (
                path.read_bytes()
                == (tmp_path / "b" / path.relative_to(tmp_path / "a")).read_bytes()
            )


def test_membership_excludes_delisted_and_has_separate_basket(monkeypatch):
    tables = fake()
    tables.update(
        {
            "stocks_L": [{"ts_code": "000888.SZ", "list_date": "20170101"}],
            "stocks_D": [
                {"ts_code": "600222.SH", "list_date": "20160101", "delist_date": "20230601"}
            ],
            "industry_Y": [{"ts_code": "000888.SZ", "l1_code": cn.SW, "in_date": "20180101"}],
            "industry_N": [{"ts_code": "600222.SH", "l1_code": cn.SW, "in_date": "20180101"}],
            "basket": [{"ts_code": cn.ETF, "trade_date": DAY, "qty": 100, "con_code": "600111.SH"}],
        }
    )
    monkeypatch.setattr(cn, "slices", lambda t: {"000888.SZ": {"pct_chg": 1.3}})
    view = cn.cross_section(tables)
    assert view["members"] == ["000888.SZ"]
    assert view["overlap"] == 0 and view["sector"]["up"] == 1
    tables["industry_N"][0]["out_date"] = DAY
    assert cn.cross_section(tables) is None


def test_fetch_scrubs_secrets_respects_limits_and_uses_cached_parts(monkeypatch, tmp_path):
    import sys
    from contextlib import nullcontext
    from types import SimpleNamespace

    from scripts.cn_market import source

    delays = []
    key = "offline-test-placeholder"
    calls = []

    def post(url, **kwargs):
        assert url == source.GATEWAY and not kwargs["allow_redirects"]
        assert kwargs["json"]["token"] == key
        calls.append(kwargs["json"]["api_name"])
        code = 429 if len(calls) == 1 else 0
        return SimpleNamespace(
            status_code=200,
            headers={"Retry-After": "40"},
            json=lambda: {
                "code": code,
                "msg": key,
                "data": {"fields": ["ts_code"], "items": [["000001.SZ"]]},
            },
        )

    monkeypatch.setitem(
        sys.modules,
        "requests",
        SimpleNamespace(
            Session=lambda: nullcontext(SimpleNamespace(post=post)), RequestException=OSError
        ),
    )
    monkeypatch.setattr(source, "queries", lambda: [("demo", "daily", {}, "ts_code")])
    monkeypatch.setattr(source.time, "sleep", delays.append)
    monkeypatch.setenv("TS_GATEWAY_KEY", key)
    monkeypatch.delenv("TS_GATEWAY_URL", raising=False)
    first, second = tmp_path / "first", tmp_path / "second"
    source.fetch(first)
    source.fetch(second, previous=first)
    assert load_batch(first) == load_batch(second)
    assert 40 in delays and calls == ["daily", "daily"]
    assert all(key not in p.read_text(encoding="utf8") for p in tmp_path.rglob("*.json"))
    with pytest.raises(ValueError, match="sealed"):
        source.fetch(first)
    monkeypatch.setenv("TS_GATEWAY_URL", "http://invalid.example")
    with pytest.raises(ValueError, match="HTTPS"):
        source.fetch(tmp_path / "third")
