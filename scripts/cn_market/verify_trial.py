"""Offline end-to-end trial rehearsal against the registered package. Never writes a real day."""

import hashlib
import io
import json
import os
import subprocess
import sys
from contextlib import redirect_stdout
from datetime import date, datetime, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

HOME = Path(__file__).resolve().parents[2]
STATE = HOME / "state/cn"
SKILL = STATE / "release/v2/cn-market-snapshot"
RECEIPT = STATE / "forward-v2/registration"


def require(ok, message):
    if not ok:
        raise ValueError(message)


def check_install():
    for line in (SKILL / "SHA256SUMS").read_text("utf8").splitlines():
        expected, name = line.split("  ", 1)
        require(hashlib.sha256((SKILL / name).read_bytes()).hexdigest() == expected, name)
    return hashlib.sha256((STATE / "release/cn-market-snapshot-v2.zip").read_bytes()).hexdigest()


class TestClock(datetime):
    stamp = None

    @classmethod
    def now(cls, tz=None):
        return cls.stamp.astimezone(tz)


def fixture(trial, profile, day):
    products = profile["registry"]["products"]
    security = "600001.SH"
    industries = [t["industry"] for t in profile["registry"]["themes"]]
    sessions = set(profile["sessions"])
    from scripts.cn_market.market_batch import sector_codes

    def request(api, params, fields):
        code = params.get("ts_code")
        cols = fields.split(",") if fields else ["ann_date", "ann_time", "ts_code", "url", "title"]
        if api == "news":
            when = datetime.fromisoformat(params["start_date"]) + timedelta(minutes=5)
            rows = [[when.isoformat(), "模拟消息" + when.isoformat(), "仅供离线测试"]]
        elif api == "anns_d":
            d = params["start_date"]
            rows = [[d, "18:00:00", security, "https://example.invalid/" + d, "测试公告" + d]]
        elif api == "index_classify":
            rows = [
                [c, industries[i] if i < len(industries) else "行业" + str(i)]
                for i, c in enumerate(sector_codes())
            ]
        elif api == "etf_basic":
            rows = [[code, products[code]["list_date"]]]
        elif api == "fund_nav":
            rows = [[code, day, day, 1]]
        elif api == "fund_portfolio":
            rows = [
                [code, "20261026", "20260930", f"{600001 + i}.SH", 100 - i, 10] for i in range(10)
            ]
        elif api in ("etf_sh_cons", "etf_sz_cons"):
            rows = [[code, day, security]]
        elif api == "daily":
            rows = [[security, day, 101, 100, 1]]
        else:
            rows = []
            d = date.fromisoformat(params["start_date"])
            while d <= date.fromisoformat(day):
                s = d.strftime("%Y%m%d")
                trading = s in sessions if s >= profile["sessions"][0] else d.weekday() < 5
                if api == "trade_cal":
                    rows.append([s, int(trading)])
                elif trading:
                    if api == "fund_daily":
                        rows.append([code, s, 1, 1, 1000])
                    elif api == "fund_adj":
                        rows.append([code, s, 1])
                    elif api == "etf_limit":
                        rows.append([code, s, 1.1, 0.9])
                    elif api in ("index_daily", "sw_daily"):
                        rows.append([code, s, 100, 100, 1000, 0])
                    else:
                        raise ValueError(api)
                d += timedelta(days=1)
        return dict(
            api=api,
            params=params,
            fields=fields,
            data=dict(fields=cols, items=rows),
            retrieved_at=TestClock.stamp.isoformat(),
        )

    return request


def news(root, start, stop):
    from scripts.cn_market.phase6_news import days
    from scripts.cn_market.source import write_once

    root.mkdir(parents=True, exist_ok=True)
    for d in days(start, stop):
        path = date.fromisoformat(d).strftime("%Y/%m/%d")
        write_once(
            root / (d + ".json"),
            dict(
                date=d,
                url=f"https://tv.cctv.com/{path}/VIDEtest.shtml",
                items=["模拟栏目" + d],
                retrieved_at=TestClock.stamp.isoformat(),
            ),
        )


def run():
    archive = check_install()
    sys.path.insert(0, str(SKILL / "runtime"))
    from scripts.cn_market import trial
    from scripts.cn_market.source import encoded

    profile = trial.read_snapshot(RECEIPT)
    require(trial.program_hash() == profile["program"], "program drift")
    require(trial.sessions() == profile["sessions"], "calendar drift")
    days = profile["sessions"]
    labels = [p["industry"] for p in profile["registry"]["products"].values()]
    require(len(set(labels)) == 5, "registry drift")

    def edit(path, **values):
        path.write_bytes(encoded(trial.load(path) | values))

    def forbid_network(event, args):
        if event in ("socket.connect", "socket.getaddrinfo", "socket.sendto"):
            raise RuntimeError("network disabled in rehearsal")

    sys.addaudithook(forbid_network)
    with (
        TemporaryDirectory() as temp,
        patch.object(trial, "datetime", TestClock),
        patch.object(trial.daily, "datetime", TestClock),
        patch.object(trial, "fetch", news),
    ):
        root = Path(temp) / "synthetic"
        trial.save_snapshot(profile, root / "registration")

        def invoke(action, day, hour=20, minute=3):
            TestClock.stamp = trial.events.cutoff(day).replace(hour=hour, minute=minute)
            with (
                patch.object(sys, "argv", ["trial", "--root", str(root), action, day]),
                patch.object(trial, "Reader", return_value=fixture(trial, profile, day)),
                redirect_stdout(io.StringIO()),
            ):
                trial.main()

        for i, day in enumerate(days):
            invoke("collect", day, 18, 20)
            if i < 20:
                invoke("events", day, 19, 50)
            invoke("open", day)
            folder = root / "book" / day
            if i < 20:
                previous = days[i - 1] if i else profile["previous"]
                item = dict(
                    industry=labels[i % 5],
                    event="模拟",
                    why="测试传导",
                    against="测试反证",
                    verify="测试核查",
                    item=1,
                )
                edit(folder / "ideas.json", note="模拟目录", leads=[dict(item, date=previous)])
                invoke("scan", day)
                require(
                    (folder / "events.md").exists() and not (folder / "scan.md").exists(),
                    "early prices",
                )
                edit(
                    folder / "event_review.json",
                    note="模拟公告",
                    leads=[dict(item, industry=labels[(i + 1) % 5])],
                )
                invoke("scan", day)
                edit(folder / "review.json", reason="演练跳过", against="模拟证据", next="次日复核")
                invoke("close", day)
                require(not trial.daily.closed(folder)["allow_trade"], "unsafe")
            else:
                require(not folder.exists(), "unexpected additional selection")
            invoke("report", day)
            report = next((root / "reviews" / day).glob("*/report.md"))
            result = trial.read_snapshot(report.parent)
            # JSON object keys are sorted on disk ("10" before "5"). Render the fresh
            # evaluation exactly as the registered CLI does, then compare canonical data.
            fresh = trial.evaluate(root, profile, day)
            require(encoded(fresh) == encoded(result), f"changed data {day}")
            require(
                report.read_bytes() == (trial.render(fresh).rstrip() + "\n").encode("utf8"),
                f"changed report {day}",
            )
            require(result["final"] == (i == 29), "early verdict")
            require(not result["usage"]["violations"], str(result["usage"]))
            require(
                result["usage"]["complete"] == min(i + 1, 20),
                str(result["days"][-1].get("data_issues")),
            )
            require(result["research"]["days"] == min(20, max(0, i - 4)), f"maturity {day}")
            for n in (5, 10):
                require(
                    result["research"]["etf"][str(n)]["days"] == min(20, max(0, i + 1 - n)),
                    f"ETF {n} {day}",
                )
        require(
            result["research"]["status"] == "回退自动排序", "flat synthetic prices must not pass"
        )
        require(result["usage"]["status"] == "人工耗时未验证", "no invented timings")
        require(len(result["days"]) == 20 and len(result["timeline"]) == 5, "missing timelines")
        require(
            all(
                abs(item["5"]["net_pct"] + 0.1998) < 1e-5
                for row in result["days"]
                for item in row["etf"].values()
            ),
            "cost mismatch",
        )
        require(
            encoded(trial.evaluate(root, profile, days[-1])) == encoded(result),
            "offline reproduction",
        )
        print(
            json.dumps(
                dict(
                    synthetic=True,
                    archive=archive,
                    days=len(days),
                    observations=len(result["days"]),
                    method=result["research"]["status"],
                    etf=result["research"]["etf"],
                    usage=result["usage"]["status"],
                    reproduced=True,
                ),
                ensure_ascii=False,
            )
        )


if __name__ == "__main__":
    if sys.argv[1:] == ["--isolated"] and sys.flags.isolated:
        run()
    else:
        env = {
            k: v
            for k, v in os.environ.items()
            if k.upper() in ("SYSTEMROOT", "TEMP", "TMP", "PATH", "WINDIR")
        }
        with TemporaryDirectory() as base:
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
                env=env,
                cwd=base,
                check=True,
            )
