"""Offline tests for the workspace and portable A-share research desk."""

from datetime import date, timedelta
from zipfile import ZipFile

import pytest

from scripts.cn_market import daily as desk
from scripts.cn_market import phase6 as p
from scripts.cn_market.desk_risk import account, check_plan
from scripts.cn_market.package_skill import build
from scripts.cn_market.phase2_data import plan
from scripts.cn_market.research import read_snapshot
from scripts.cn_market.source import digest, encoded, write_once

DAY = "20260113"


def wallet(**kwargs):
    return (
        dict(
            day=DAY,
            nav=99,
            peak=100,
            max_drawdown_pct=4,
            cash=2000,
            remaining_risk=50,
            positions=[],
            market_ok=True,
            market_basis="模拟环境",
            overlap_ok=True,
            cooldown_until=None,
        )
        | kwargs
    )


def proposal(**kwargs):
    return (
        dict(
            code="515170.SH",
            industry="甲",
            coverage="direct",
            source="虚构持仓公告",
            known_on="20260111",
            total_cost=1500,
            stress_loss=30,
            expires="20260119",
            execution="模拟最早可成交日",
            logic_exit="假设失效",
            price_exit="价格跌破",
            risk_exit="风险超限",
        )
        | kwargs
    )


def test_pending_exit_is_independent_of_market():
    position = dict(
        code="000000.SH",
        book="satellite",
        logic_failed=False,
        price_failed=True,
        risk_failed=True,
        review_on=DAY,
        sellable=False,
    )
    result = account(
        DAY, wallet(positions=[position, position | {"book": "core"}], market_ok=False)
    )
    assert len(result["tasks"]) == 2
    assert "主题" in result["tasks"][0] and "底仓" in result["tasks"][1]
    assert all("破位" in t and "风险触发" in t and "继续计入风险" in t for t in result["tasks"])
    assert any("跨账" in b for b in result["blocks"])
    assert (
        account(DAY, wallet(positions=[position | dict(logic_failed=True)]))["tasks"][0].count(
            "逻辑证伪"
        )
        == 1
    )


@pytest.mark.parametrize(
    "invalid",
    [
        None,
        {},
        wallet(nav=96),
        wallet(cash=True),
        wallet(remaining_risk=float("nan")),
        wallet(market_ok=1),
        wallet(cooldown_until=DAY),
        wallet(positions=None),
        wallet(day="20260112"),
        wallet(overlap_ok=None),
        wallet(peak=0),
    ],
)
def test_account_fails_closed(invalid):
    assert account(DAY, invalid)["blocks"]


def test_unknowns_never_promote_an_instrument():
    a = wallet()
    risk = account(DAY, a)
    assert risk["drawdown_pct"] == 1 and not risk["blocks"]
    row = {"news": {"missing": []}, "frame": {"complete": True}}

    catalog = {
        "day": DAY,
        "products": {
            "515170.SH": dict(
                type="domestic_equity_etf",
                status="listed",
                t_plus=1,
                known_on="20260111",
                list_date="20200101",
                source="模拟名录",
                index="X",
                trade_date=DAY,
                close=1,
                amount_20d=10000,
                industry="甲",
            )
        },
    }

    def blocks(plan, watch="甲"):
        return check_plan(DAY, dict(watch=watch, plan=plan), a, risk, row, catalog)

    assert not blocks(proposal())
    assert blocks(proposal(code="600519.SH"))
    assert check_plan(DAY, dict(watch="甲", plan=proposal()), a, risk, row)
    for invalid in (
        None,
        proposal(coverage="proxy"),
        proposal(known_on=DAY),
        proposal(stress_loss=51),
        proposal(total_cost=2100),
        proposal(execution=""),
        proposal(price_exit=""),
        proposal(expires=DAY),
    ):
        assert blocks(invalid)
    assert blocks(proposal(), None)
    row["news"]["missing"].append("20260112")
    assert blocks(proposal())


def batch(root, revised=False):
    root.mkdir()
    dates = [(date(2026, 1, 1) + timedelta(days=i)).strftime("%Y%m%d") for i in range(20)]
    tasks = []
    files = {}
    for key, api, params, cols in plan("scan"):
        fields = cols.split(",")
        if "start_date" in params:
            params = dict(params, start_date=dates[0], end_date=dates[-1])
        tasks.append((key, api, params, cols))
        if key == "calendar":
            values = [[d, 1] for d in dates]
        elif key == "def":
            from scripts.cn_market.extend import sector_codes

            values = [[k, k[:6]] for k in sector_codes()]
        else:
            values = [[params["ts_code"], d, 100, 100, 10, 0] for d in dates]
            if key == "801010":
                values[12][3:5] = [105, 20]
                if revised:
                    values[11][3] = 99
        item = dict(
            api=api,
            params=params,
            fields=cols,
            retrieved_at="2026-01-20T11:45:00Z",
            data=dict(fields=fields, items=values),
        )
        write_once(root / (key + ".json"), item)
        files[key] = digest(item)
    write_once(root / "manifest.json", dict(files=files, base=digest(tasks), version=1))


def edit(path, **changes):
    path.write_bytes(encoded(p.load(path) | changes))


def test_daily_round_trip_and_revision(tmp_path):
    market, news, book = (tmp_path / x for x in ("market", "news", "book"))
    batch(market)
    folder = book / DAY
    desk.start(book, DAY, market, news, "replay", None)
    assert not (folder / "scan").exists()
    with pytest.raises(ValueError):
        desk.scan(folder, market)
    edit(folder / "ideas.json", note="目录缺页")
    desk.scan(folder, market)
    with pytest.raises(ValueError):
        desk.close(folder)
    edit(folder / "review.json", reason="待核", watch="其他行业", against="未扩散", next="明日")
    with pytest.raises(ValueError):
        desk.close(folder)
    edit(folder / "review.json", watch="801010")
    desk.close(folder)
    assert not desk.closed(folder)["allow_trade"]
    assert "新增风险　暂停" in (folder / "brief.md").read_text("utf8")
    with pytest.raises(FileExistsError):
        desk.close(folder)
    with pytest.raises(ValueError):
        desk.start(book, DAY, market, news, "replay", None)
    with pytest.raises(ValueError, match="分账"):
        desk.start(book, "20260114", market, news, "paper", None)
    desk.week(book, "20260117", market, DAY)
    early = read_snapshot(book / "reviews/20260113-20260117")
    assert early["pending"] == [DAY] and not early["windows"]
    desk.week(book, "20260118", market, DAY)
    result = read_snapshot(book / "reviews/20260113-20260118")
    assert (
        not result["pending"]
        and result["windows"][0]["summary"]["totals"]["both"]["captured"] is None
    )
    batch(tmp_path / "revised", revised=True)
    with pytest.raises(ValueError, match="修订"):
        desk.week(book, "20260119", tmp_path / "revised", DAY)
    edit(folder / "decision/snapshot.json", allow_trade=True)
    with pytest.raises(ValueError, match="integrity"):
        desk.closed(folder)


def test_paper_cutoff_and_replay():
    late = [dict(retrieved_at="2026-01-13T12:00:01Z")]
    desk.check_time("replay", DAY, late)
    with pytest.raises(ValueError, match="晚于"):
        desk.check_time("paper", DAY, late)
    desk.check_time("paper", DAY, [{"retrieved_at": "2026-01-13T12:00:00Z"}])


def test_late_batch_leaves_book_usable_and_paper_records_time(tmp_path):
    market, news, book = (tmp_path / x for x in ("market", "news", "book"))
    batch(market)
    with pytest.raises(ValueError, match="晚于"):
        desk.start(book, DAY, market, news, "paper", None)
    assert not book.exists()
    day = "20260120"
    desk.start(book, day, market, news, "paper", wallet(day=day))
    folder = book / day
    edit(folder / "ideas.json", note="缺页")
    desk.scan(folder, market)
    edit(folder / "review.json", reason="跳过", against="不确定", next="下一交易日")
    desk.close(folder)
    assert desk.closed(folder)["recorded_at"] >= read_snapshot(folder / "inbox")["recorded_at"]
    assert "主动跳过" in desk.closed(folder)["blocks"]


def test_portable_build(tmp_path):
    a, b = tmp_path / "a.zip", tmp_path / "b.zip"
    build(a)
    build(b)
    assert a.read_bytes() == b.read_bytes()
    with ZipFile(a) as z:
        assert z.testzip() is None
        assert "cn-market-snapshot/runtime/scripts/cn_market/daily.py" in z.namelist()
        assert not any("/state/" in name or name.endswith(".json") for name in z.namelist())
