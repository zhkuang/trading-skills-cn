"""Offline acceptance via the installed command line, with previously observed source evidence."""

import argparse
import os
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from .package_skill import NAME, build
from .phase6 import load
from .research import read_snapshot
from .source import encoded, write_once

ORIGIN = (
    "https://www.sse.com.cn/disclosure/fund/announcement/c/new/2025-05-30/515170_20250530_KMU4.pdf"
)
REGISTRY = {
    "products": {
        "515170.SH": dict(
            type="domestic_equity_etf",
            status="listed",
            index="中证细分食品饮料产业主题指数",
            list_date="20210113",
            known_on="20250530",
            t_plus=1,
            industry="食品饮料",
            coverage="proxy",
            source=ORIGIN,
        )
    },
    "themes": [
        dict(
            name="食品饮料篮子",
            industry="食品饮料",
            basket="515170.SH",
            source=ORIGIN,
            known_on="20250530",
        )
    ],
}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def verify(root, out):
    out.mkdir(parents=True, exist_ok=False)
    trial = root / "trial-20261230"
    base = root / "phase6"
    market = root / "phase4-input/market"
    book = out / "book"
    events = out / "events"
    news = root / "phase6-news"
    with TemporaryDirectory() as name:
        temp = Path(name)
        archive = temp / "desk.zip"
        build(archive)
        with ZipFile(archive) as z:
            z.extractall(temp)
        env = {
            k: v
            for k, v in os.environ.items()
            if k.upper() in ("SYSTEMROOT", "TEMP", "TMP", "PATH", "WINDIR")
        }

        def cmd(*args):
            subprocess.run(
                [sys.executable, "-I", "-B", "-X", "utf8", temp / NAME / "scripts/daily.py", *args],
                env=env,
                cwd=temp,
                check=True,
                stdout=subprocess.DEVNULL,
            )

        def check_day(day, prices, bulletins, idea, note, judgment, withdraw=None, **files):
            folder = book / day
            options = [a for key, path in files.items() for a in ("--" + key, path)]
            cmd(
                "open",
                day,
                "--book",
                book,
                "--market",
                prices,
                "--news",
                bulletins,
                "--events",
                events,
                "--mode",
                "replay",
                *options,
            )
            require(load(folder / "ideas.json")["sources"] == idea["sources"], "目录来源变化")
            (folder / "ideas.json").write_bytes(encoded(idea))
            cmd("scan", day, "--book", book, "--market", prices)
            require(not (folder / "scan").exists(), "提前展示行情")
            draft = folder / "event_review.json"
            draft.write_bytes(encoded(dict(load(draft), note=note, withdraw=withdraw or {})))
            cmd("scan", day, "--book", book, "--market", prices)
            result = read_snapshot(folder / "scan")
            review = folder / "review.json"
            review.write_bytes(encoded(load(review) | judgment))
            cmd("close", day, "--book", book)
            decision = read_snapshot(folder / "decision")
            require(decision["blocks"] and not decision["allow_trade"], "缺资料误放行")
            return result, (folder / "brief.md").read_text("utf8")

        for day, industry in (("20260119", "有色金属"), ("20260622", "电子"), ("20260624", None)):
            old = read_snapshot(base / "days" / day)
            files = {}
            if not industry:
                # Include June 23 to restore the original cooldown. The control uses the sealed inputs.
                prior = read_snapshot(base / "days/20260623")
                check_day(
                    "20260623",
                    market,
                    news,
                    prior["review"],
                    "回放不补写当时未记录的信息。",
                    dict(watch=None, reason="流程核验", against="资料有限", next="下一交易日核对"),
                )
                wallet = dict(
                    day=day,
                    nav=96,
                    peak=100,
                    max_drawdown_pct=4,
                    cash=500,
                    remaining_risk=10,
                    market_ok=False,
                    market_basis="模拟",
                    overlap_ok=True,
                    cooldown_until=None,
                    positions=[
                        dict(
                            code="515170.SH",
                            book="satellite",
                            lots=[dict(qty=100, bought_on=day)],
                            available_qty=100,
                            stop_close=1.1,
                            logic_failed=False,
                            risk_failed=False,
                            review_on="20260625",
                        )
                    ],
                )
                catalog = dict(
                    day=day,
                    products={
                        "515170.SH": dict(
                            REGISTRY["products"]["515170.SH"], trade_date=day, close=1.0
                        )
                    },
                )
                files = dict(risk=out / "simulated.json", products=out / "synthetic-catalog.json")
                write_once(files["risk"], wallet)
                write_once(files["products"], catalog)
            result, page = check_day(
                day,
                market,
                news,
                old["review"],
                "旧样本只测试工作台，新增信息源未采集。",
                dict(
                    watch=None,
                    reason="保留历史记录，本次不作新提名",
                    against="样本已知",
                    next="只核实持续观察和风险待办",
                ),
                **files,
            )
            require(result["row"]["picks"] == old["picks"], "旧版名单漂移")
            if industry:
                require(
                    industry in result["v2"]["continuing"][:3]
                    and industry not in result["row"]["picks"]["both"],
                    "漏掉持续强势",
                )
            else:
                require(
                    not result["row"]["picks"]["both"]
                    and not result["v2"]["picks"]
                    and "行情破位" in page
                    and "不可卖" in page,
                    "空日退出待办缺失",
                )

        registry = out / "registry.json"
        write_once(registry, REGISTRY)
        products = out / "products.json"
        actual = trial / "normalized"
        cmd(
            "products",
            "20261230",
            "--market",
            actual,
            "--registry",
            registry,
            "--raw",
            trial / "extra",
            "--out",
            products,
            "--mode",
            "replay",
        )
        original = read_snapshot(trial / "book/20261230/decision")["review"]
        judgment = {key: original[key] for key in ("watch", "reason", "against", "next", "plan")}
        judgment["reason"] = judgment["reason"].replace("2.23%", "2.22%")
        result, page = check_day(
            "20261230",
            actual,
            trial / "bulletins",
            read_snapshot(trial / "blind")["rows"][-1],
            "事后对照此前已核查的公告，网上办证和港澳人才签注不能证明入境游普遍扩张。原试跑没有同期快讯和公告归档，不补作当时提名。",
            judgment,
            withdraw={"社会服务": "适用对象与旅游增量假设不符，保留旧版提名供对照"},
            products=products,
        )
        require(
            "社会服务" in result["row"]["picks"]["info"]
            and "社会服务" not in result["v2"]["events"],
            "核查未剔除旧目录误读",
        )
        item = load(products)["products"]["515170.SH"]
        require(
            item["basket"]["up"] == 32
            and item["basket"]["beat"] == 16
            and item["basket"]["median_pct"] == 0.57,
            "ETF 参与面漂移",
        )
        require(item["returns"]["5"] == 0.976562 and item["amount_20d"] is None, "短样本被补齐")
        require("临时补源" in page and "港澳人才签注" in page and "32/50" in page, "缺少关键分歧")
        print(
            "verified",
            book,
            "continuing 2, empty 1, ETF 32/50 and 16/50, incomplete history marked unknown",
        )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out", type=Path)
    parser.add_argument("--root", type=Path, default=Path("state/cn"))
    a = parser.parse_args()
    verify(a.root.resolve(), a.out.resolve())
