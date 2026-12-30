"""Offline preflight for the installed first V3 rehearsal. Never create a real session."""

import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile

HOME = Path(__file__).resolve().parents[2]
STATE = HOME / "state/cn"
RELEASE = STATE / "release"
ARCHIVE = RELEASE / "cn-market-snapshot-v3.1.zip"
SKILL = RELEASE / "v3.1/cn-market-snapshot"
REGISTRATION = STATE / "desk-v3.1/rehearsal-1/registration"
PROBES = STATE / "v3-probes"
PIN = "3363217a20d76c144b6eccccedaafb307ce1ceac401801af659da169d5553a15"
RECEIPT = "a983b26f6326f115741a2c275808a64b41e71f76361c899bdc6c432bd2286d4c"


def require(condition, message):
    if not condition:
        raise ValueError(message)


def check_install():
    require(hashlib.sha256(ARCHIVE.read_bytes()).hexdigest() == PIN, "冻结包已变动")
    with ZipFile(ARCHIVE) as z:
        names = z.namelist()
        require(len(names) == len(set(names)) == 35, "安装包文件清单异常")
        for name in names:
            path = SKILL.parent / name
            require(
                path.resolve().is_relative_to(SKILL.resolve())
                and path.read_bytes() == z.read(name),
                "安装文件与归档不一致",
            )
        actual = {str(p.relative_to(SKILL.parent).as_posix()) for p in SKILL.rglob("*.py")}
        require(actual == {n for n in names if n.endswith(".py")}, "存在登记外 Python 文件")
    return len(names)


def check():
    def deny(event, args):
        if event in ("socket.connect", "socket.getaddrinfo", "socket.sendto", "socket.bind"):
            raise RuntimeError("核查禁止使用网络")

    sys.addaudithook(deny)
    count = check_install()
    sys.path.insert(0, str(SKILL / "runtime"))
    from scripts.cn_market import v3, v3_breadth, v3_news
    from scripts.cn_market.market_batch import load
    from scripts.cn_market.research import read_snapshot
    from scripts.cn_market.source import digest, validate_table

    p = read_snapshot(REGISTRATION)
    require(digest(p) == RECEIPT and p["program"] == v3.program(), "登记或依赖漂移")
    superseded = read_snapshot(STATE / "desk-v3/rehearsal-1/registration")
    require(
        digest(superseded) == "a73579cc1cdda805ee24e9022046fefec3c17931ccca9662a3b9847755af7402",
        "历史登记变化",
    )
    require(
        all(
            p[k] == superseded[k]
            for k in superseded
            if k not in ("program", "registered_at", "fix")
        ),
        "除接口核验外登记有变化",
    )
    require(not (STATE / "desk-v3/rehearsal-1/book").exists(), "旧版出现平行观察")
    require(
        p["registry"] == load(HOME / "docs/internal/cases/desk-v3-registry.json"),
        "公开名录和登记名录不同",
    )
    require(
        p["sessions"] == ["20261231", "20270104", "20270105", "20270106", "20270107"], "日期变化"
    )
    require(v3.recovery_test(), "故障恢复失败")

    def records(path, api):
        raw = load(path)
        require(raw["api"] == api, "来源错误")
        return validate_table(raw["data"], raw["fields"])

    def filing(api, params, fields):
        name = (
            "scope-" + params["ts_code"] if "ts_code" in params else "anns" + str(params["offset"])
        )
        return load(PROBES / (name + ".json"))

    query = dict(ann_date="20261229")
    duplicate = v3_news.pages(filing, query, size=10)
    require(duplicate["status"] == "repeat", "未拦截公告重复页")
    expected = {"300147.SZ": 8, "000333.SZ": 0, "000001.SZ": 0, "300750.SZ": 0}
    for code, n in expected.items():
        result = v3_news.pages(filing, dict(query, ts_code=code))
        require(
            result["records"] == n and result["status"] == ("ok" if n else "empty"),
            "公告范围或状态不符",
        )
    old = STATE / "v2-rehearsal-1230-b"
    (source,) = list((old / "events" / "20261230").glob("*/snapshot.json"))
    samples = read_snapshot(source.parent)
    jobs = [r for r in samples["runs"] if r["api"] == "news" and r["status"] == "ok"]
    require(len(jobs) == 2, "快讯样本缺失")
    runs = []
    for job in jobs:

        def cached(api, params, fields, sample=job["entry"]):
            require(
                sample["api"] == api and sample["params"] == params and sample["fields"] == fields,
                "快讯范围不一致",
            )
            return sample

        runs.append(v3_news.flash(cached, job["params"]))
    require(all(r["status"] == "ok" for r in runs), "快讯样本字段或时间范围异常")
    # Build a deliberately incomplete, isolated input using the actual receipt times.
    pending = dict(since="20261229", day="20261230", issuers=p["registry"]["issuers"], runs=runs)
    with TemporaryDirectory() as scratch:
        path = Path(scratch)
        v3.save_snapshot(pending, path / "20261230" / digest(pending))
        window = v3_news.window(path, "20261229", "20261230", pending["issuers"])
        require(
            any("交叉核验未完成" in x for x in window["issues"])
            and any("anns_d" in x for x in window["issues"]),
            "旧快讯被错误判断为覆盖完整",
        )
    fixture = PROBES / "flash-20261230-184652"
    by_range = {}
    for file in sorted(fixture.glob("*.json")):
        run = load(file)
        if run["entries"]:
            by_range[digest(run["params"])] = run["entries"][0]

    def from_archive(api, params, fields):
        key = digest(params)
        if key not in by_range:
            raise OSError("该时间片没有实收文件")
        return by_range[key]

    differences = {}
    for d in ("2026-12-29", "2026-12-30"):
        result = v3_news.checked_flash(
            from_archive, dict(src="cls", start_date=d + " 08:00:00", end_date=d + " 20:00:00")
        )
        require(
            result["status"] == "inconsistent" and len(result["missing_ids"]) == 15,
            "未识别真实长窗遗漏",
        )
        differences[d] = dict(parent=result["records"], missing=len(result["missing_ids"]))
    quotes = {}
    for offset in (0, 500):
        rows = records(old / "raw" / f"prices{offset}.json", "daily")
        require(
            len(rows) == 500 and all(x["trade_date"] == "20261230" for x in rows), "个股日线错日"
        )
        quotes.update({r["ts_code"]: r["pct_chg"] for r in rows})
    require(len(quotes) == 1000, "报价重复")
    cons = records(PROBES / "159996.SZ-pcf.json", "etf_sz_cons")
    halts = records(PROBES / "halt.json", "suspend_d")
    index = records(STATE / "trial-20261230/normalized/000300.json", "index_daily")
    (market,) = [r["pct_chg"] for r in index if r["trade_date"] == "20261230"]
    sample = v3_breadth.panel("20261230", cons, quotes, halts, market)
    require(len(sample["stock"]) == 73 and len(sample["excluded"]) == 2, "沪深样本范围漂移")
    require(
        sample["missing"]
        and sample["issues"]
        and not v3_breadth.growth(sample, sample)["improved"],
        "不完整报价被误用",
    )
    print(
        json.dumps(
            dict(
                archive=PIN,
                registration=RECEIPT,
                files=count,
                offline=True,
                announcement_repeat=duplicate["status"],
                filings=expected,
                news_records=[r["records"] for r in runs],
                unchecked_detected=True,
                crosscheck=differences,
                stock_rows=len(sample["stock"]),
                halted=len(sample["stopped"]),
                observed=sample["observed"],
                unquoted=len(sample["missing"]),
                unknown=True,
                sessions_added=0,
            ),
            ensure_ascii=False,
        )
    )


if __name__ == "__main__":
    if sys.argv[1:] == ["--isolated"] and sys.flags.isolated:
        check()
    else:
        clean = {
            k: v
            for k, v in os.environ.items()
            if k.upper() in ("SYSTEMROOT", "TEMP", "TMP", "PATH", "WINDIR")
        }
        with TemporaryDirectory() as scratch:
            subprocess.run(
                [
                    sys.executable,
                    "-I",
                    "-B",
                    "-X",
                    "utf8",
                    str(Path(__file__).resolve()),
                    "--isolated",
                ],
                env=clean,
                cwd=scratch,
                check=True,
            )
