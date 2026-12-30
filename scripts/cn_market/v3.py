"""Bounded A-share desk. Only actual receipts enter the prospective ledger."""

import argparse
import hashlib
import sys
from datetime import date, datetime, timedelta
from importlib.metadata import version
from pathlib import Path

from . import daily, events, phase6, trial, v3_book, v3_news, v3_products, v3_score
from .market_batch import Reader, acquire, load
from .research import read_snapshot, save_snapshot
from .source import digest, write_once

RUNS = ("rehearsal-1", "rehearsal-2", "formal")


def calendar():
    days = ["20261230", *trial.sessions()]
    d = date(2027, 2, 20)
    while d < date(2027, 4, 1):
        if d.weekday() < 5:
            days.append(d.strftime("%Y%m%d"))
        d += timedelta(days=1)
    return days


def program():
    files = "v3 v3_book v3_breadth v3_products v3_news v3_discovery v3_score".split()
    return dict(
        baseline=trial.program_hash(),
        modules={
            n: hashlib.sha256(Path(__file__).with_name(n + ".py").read_bytes()).hexdigest()
            for n in files
        },
        python=sys.version.split()[0],
        requests=version("requests"),
    )


def register(base, run, registry, fix=None):
    now = datetime.now(events.CN)
    today = now.strftime("%Y%m%d")
    days = calendar()
    if today < days[0] or today >= days[-1] or run not in RUNS:
        raise ValueError("超出经核对的交易日历")
    upcoming = [d for d in days if d > today]
    count = 30 if run == "formal" else 5
    if len(upcoming) < count:
        raise ValueError("日历不足，需先核查交易所通知")
    if (
        registry["version"] != "desk-v3"
        or len(registry["industries"]) != 31
        or set(registry["style"]) != set(registry["industries"].values())
        or not 8 <= len(registry["themes"]) <= 12
        or not registry["issuers"]
        or registry["as_of"] > today
    ):
        raise ValueError("登记资料不完整或晚到")
    prior = None
    if run != RUNS[0]:
        first = base / RUNS[0]
        prev = base / RUNS[1] if run == "formal" and (base / RUNS[1]).exists() else first
        receipt = read_snapshot(prev / "conclusion")
        old = read_snapshot(prev / "registration")
        if (
            receipt["profile"] != digest(old)
            or not receipt["final"]
            or receipt["as_of"] != old["sessions"][-1]
        ):
            raise ValueError("预演尚未结束")
        passed = receipt["rehearsal"]["passed"]
        if run == "formal" and (
            not passed or program() != old["program"] or registry != old["registry"]
        ):
            raise ValueError("未通过同版预演")
        if run == RUNS[1] and (passed or not fix or not fix.strip()):
            raise ValueError("仅失败后凭故障说明可再预演一次")
        if run == RUNS[1] and (base / "formal" / "registration").exists():
            raise ValueError("正式登记后不可追加预演")
        prior = digest(receipt)
    profile = dict(
        run=run,
        registered_at=now.isoformat(),
        program=program(),
        sessions=upcoming[:count],
        previous=days[days.index(upcoming[0]) - 1],
        observations=min(20, count),
        follow=max(0, count - 20),
        registry=registry,
        prior=prior,
        fix=fix,
        cost_bps_each=10,
        clock=["18:20", "19:46", "20:00", "20:30"],
        sources=["cctv", "cls", "anns_d", "manual"],
        news_check="v3.1 财联社分时交叉核验。缺失、比对失败或截断不算完整日。",
        rules=dict(
            baseline="phase6",
            candidate="desk-v3",
            slots=2,
            cooldown=4,
            min_complete=18,
            min_picks=10,
            etf_fraction=0.7,
            etf_pairs=10,
            market="沪深300统一计分，按登记风格对照，参与面仅用相邻交易日",
            exit=["逻辑", "价格", "账户"],
            missing="缺口可能改变提名时双边剔除，当日保留",
        ),
    )
    save_snapshot(profile, base / run / "registration")
    return profile


def collect(root, profile, day, reader, part):
    since = v3_book.slots(profile, day)
    reg = profile["registry"]
    folder = root / "inputs" / day
    observing = profile["sessions"].index(day) < profile["observations"]
    if part == "events":
        if not observing:
            return
        return v3_news.collect(root / "events", since, day, reader, reg["issuers"])
    failures = []
    try:
        dates = acquire(folder / "market", day, reader=reader)
        if dates[-2] != since:
            raise ValueError("日历冲突")
    except (OSError, ValueError, KeyError):
        failures.append("市场")
    if observing:
        try:
            phase6.fetch(root / "news", since, day)
        except (ValueError, OSError):
            failures.append("目录")
    raw = trial.product_batches(folder)
    dest = folder / ("raw-" + datetime.now(events.CN).strftime("%H%M%S%f"))
    v3_products.collect(dest, day, reg, reader, raw[-1] if raw else None)
    mark = load(dest / "collection.json")
    return dict(
        failures=failures,
        products=len(mark["failures"]),
        missing=len(mark["missing"]),
        raw=dest.name,
    )


def recovery_test():
    # Isolated fault injection, never counts as a trading day or a natural outage.
    params = dict(ann_date="20261229")

    def missing(*a):
        raise OSError()

    def restored(api, p, fields):
        return dict(
            api=api,
            params=p,
            fields=fields,
            retrieved_at="2026-12-29T19:50:00+08:00",
            data=dict(
                fields=["ann_date", "ts_code", "ann_time", "url", "title"],
                items=[
                    ["20261229", "600001.SH", "17:00:00", "https://example.invalid/1", "隔离测试"]
                ],
            ),
        )

    return [v3_news.pages(reader, params)["status"] for reader in (missing, restored)] == [
        "failed",
        "ok",
    ]


def outcomes(root, profile, item, stop):
    i = item["index"]
    days = profile["sessions"]
    item["etf"] = {}
    for name, choice in item["tools"].items():
        code = choice["chosen"]
        q = dict(code=code)
        item["etf"][name] = q
        for n in (5, 10):
            if stop < i + n:
                continue
            if not code:
                q["reason" + str(n)] = (
                    "无适合工具" if choice["status"] == "unavailable" else "数据未知"
                )
                continue
            seq = days[i + 1 : i + n + 1]
            series = []
            for day in seq:
                p = root / "inputs" / day / "products"
                if not p.exists():
                    series.append(None)
                else:
                    record = read_snapshot(p)
                    if record["registry"] != digest(profile["registry"]) or record["day"] != day:
                        raise ValueError("产品版本不符")
                    series.append(record["products"].get(code))
            q[str(n)], q["reason" + str(n)] = v3_score.outcome(
                series, seq, profile["cost_bps_each"]
            )


def evaluate(root, profile, as_of):
    days = profile["sessions"]
    stop = days.index(as_of)
    final = stop == len(days) - 1
    rows = []
    violations = []
    weekly = []
    weekend = []
    nav = []
    timeline = {}
    for i, day in enumerate(days[: min(stop + 1, profile["observations"])]):
        path = root / "book" / day
        item = dict(
            day=day,
            index=i,
            recorded=False,
            replayed=False,
            ready=False,
            comparable=False,
            status="缺失",
        )
        rows.append(item)
        prior = date.fromisoformat(v3_book.slots(profile, day))
        if any(
            (prior + timedelta(days=k)).weekday() >= 5
            for k in range(1, (date.fromisoformat(day) - prior).days)
        ):
            weekend.append(day)
        if not (path / "decision").exists():
            if (path / "inbox").exists():
                item.update(recorded=True, status="判断未完成")
            continue
        try:
            item.update(v3_book.replay(root, profile, day))
            scan = read_snapshot(path / "scan")
            v = scan["v3"]
            for name, t in v["timeline"].items():
                track = timeline.setdefault(
                    name, dict(market=None, information=None, nominated=None, history=[])
                )
                for k, flag in (
                    ("market", t["market"] or t["improved"]),
                    ("information", t["early"]),
                    ("nominated", t["nominated"]),
                ):
                    if flag and not track[k]:
                        track[k] = day
                track["history"].append([day, t["stage"]])
            for f in (root / "nav" / day).glob("*/snapshot.json"):
                receipt = read_snapshot(f.parent)
                if (
                    receipt["day"] != day
                    or receipt["products"] != read_snapshot(path / "inbox")["products"]
                    or digest(receipt) != f.parent.name
                ):
                    raise ValueError("净值错配")
                if (
                    not events.cutoff(day)
                    < events.local(receipt["received"])
                    <= datetime.now(events.CN)
                ):
                    raise ValueError("净值回执时序异常")
                if any(x["premium"] is not None for x in receipt["rows"].values()):
                    nav.append(day)
            if stop >= i + 5 and item["comparable"]:
                try:
                    daily.paper_batch(days[i + 5], root / "inputs" / days[i + 5] / "market")
                    item["values"] = trial.market_result(root, days, i)
                except (OSError, KeyError, ValueError, IndexError):
                    item.update(status="到期行情不可核", comparable=False)
                if item["comparable"]:
                    outcomes(root, profile, item, stop)
            timing = root / "usage" / (day + ".json")
            if timing.exists():
                actual = load(timing)
                item["minutes"] = actual["minutes"]
                if i % 5 == 4:
                    weekly.append(actual.get("week_minutes"))
            item["attempts"] = [load(f) for f in sorted((root / "timing" / day).glob("*.json"))]
        except (OSError, ValueError, KeyError, TypeError, IndexError) as exc:
            violations.append(day + " " + type(exc).__name__)
            item.update(ready=False, replayed=False, comparable=False, status="复算异常")
    result = dict(
        as_of=as_of,
        final=final,
        profile=digest(profile),
        rows=rows,
        timeline=timeline,
        violations=violations,
    )
    if profile["run"] == "formal":
        result.update(
            usability=v3_score.trial_score.usability(
                rows, weekly, final=final, violations=violations
            ),
            score=v3_score.summarize(
                rows,
                final=final,
                qualified=profile["registry"]["etf_eligible"],
                violations=violations,
            ),
        )
    else:
        result.update(
            rehearsal=v3_score.rehearsal(
                rows, weekend=weekend, nav=nav, recovered=recovery_test(), violations=violations
            ),
            nav=sorted(set(nav)),
            recovery_source="隔离故障注入",
            measured=sum(r.get("minutes") is not None for r in rows),
            etf_eligible=profile["registry"]["etf_eligible"],
            run=profile["run"],
        )
    return result


def render(r):
    lines = [
        "# 盘后研究核查 · " + r["as_of"],
        "",
        "已结束" if r["final"] else "尚未到期，禁止提前定论",
        "",
    ]
    if "rehearsal" in r:
        h = r["rehearsal"]
        lines.append(
            "产品映射门槛　"
            + ("通过，允许单列模拟" if r["etf_eligible"] else "未通过，仅做行业观察")
        )
        lines.extend(
            [
                f"完整 {h['complete']}/5，实际人工计时 {r['measured']} 天。未实测的耗时保留未知。",
                "故障恢复采用隔离注入。实际净值补核　" + ("、".join(r["nav"]) or "未取得"),
                "",
            ]
        )
        labels = ["五日留档", "至少四日完整", "跨周末", "实收净值", "隔离恢复", "安全", "离线复算"]
        for label, key in zip(
            labels,
            ["five", "sufficient", "weekend", "nav", "recovery", "safe", "replay"],
            strict=True,
        ):
            lines.append("- " + label + "　" + ("通过" if h["checks"][key] else "未满足"))
        if r["final"]:
            lines.append("预演通过，可另行登记" if h["passed"] else "不得启动正式试验")
    else:
        s = r["score"]
        lines.extend(
            [
                "- 日用　" + r["usability"]["status"],
                f"- 排序　{s['status']}，可比 {s['days']} 天，平均差 {s['gap']} 个百分点",
                f"- 提前识别　{'达到验证条件' if s['earlier'] else '证据不足'}，共同捕获 {s['common']} 段，中位差 {s['lead']} 个交易日",
                f"- ETF　{s['etf_status']}，五日配对 {s['etf']['5']['days']} 天",
            ]
        )
        for k, label in (("false", "误报"), ("miss", "漏报")):
            x = s[k]
            if x:
                lines.append(f"- {label}　{x[1]} {x[2]}，见 [当时证据](../book/{x[1]}/desk.md)")
    lines.extend(["", "| 观察日 | 状态 | 按时完整 |", "|---|---|---|"])
    for q in r["rows"]:
        lines.append(f"| {q['day']} | {q['status']} | {'是' if q['ready'] else '否'} |")
    return "\n".join(lines) + "\n"


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument(
        "action",
        choices=[
            "register",
            "collect",
            "events",
            "manual",
            "open",
            "scan",
            "close",
            "nav",
            "check",
            "report",
            "finish",
        ],
    )
    cli.add_argument("day", nargs="?")
    cli.add_argument("--base", type=Path, default=Path("state/cn/desk-v3.1"))
    cli.add_argument("--run", choices=RUNS, default=RUNS[0])
    cli.add_argument("--file", type=Path)
    cli.add_argument("--fix")
    cli.add_argument("--nav", type=Path)
    a = cli.parse_args()
    root = a.base / a.run
    if a.action == "register":
        if not a.file:
            cli.error("请提供名录")
        p = register(a.base, a.run, load(a.file), a.fix)
        print(p["sessions"], digest(p))
        return
    p = read_snapshot(root / "registration")
    if p["program"] != program():
        cli.error("请使用原登记的程序和依赖")
    day = a.day
    now = datetime.now(events.CN)
    today = now.strftime("%Y%m%d")
    if day not in p["sessions"]:
        cli.error("不在登记日历内")
    ref = events.cutoff(day)
    if a.action in ("report", "finish"):
        if now < ref:
            cli.error("尚未到达观察时刻")
        r = evaluate(root, p, day)
        if a.action == "finish":
            if not r["final"] or now < ref + timedelta(minutes=30):
                cli.error("尚未到期")
            save_snapshot(r, root / "conclusion")
            daily.page(root / "conclusion" / "report.md", render(r))
        print(render(r))
        return
    if (root / "conclusion").exists():
        cli.error("已结项")
    if a.action == "nav":
        catalog = read_snapshot(root / "inputs" / day / "products")
        print(v3_products.append_nav(root / "nav", day, catalog, Reader("gateway")))
        return
    if a.action == "check":
        record = v3_book.replay(root, p, day)
        entry = read_snapshot(root / "book" / day / "decision")
        plan = entry["review"]["plan"]
        if not plan or not a.file:
            cli.error("尚无冻结计划或核查依据")
        nxt = calendar()[calendar().index(day) + 1]
        if today != nxt or now > events.cutoff(nxt).replace(hour=9, minute=30):
            cli.error("禁止事后倒推开盘成交")
        quote = dict(load(a.file), received=now.isoformat())
        catalog = read_snapshot(root / "inputs" / day / "products")
        check = v3_products.execution(day, nxt, plan["code"], catalog, plan, entry, quote, a.nav)
        save_snapshot(
            dict(result=check, quote=quote, decision=record["seal"]), root / "checks" / day
        )
        print(check)
        return
    if today != day:
        cli.error("仅可处理真实当日")
    if a.action in ("collect", "events", "manual"):
        if now > ref or (a.action != "manual" and now < ref.replace(hour=15)):
            cli.error("不在实收时段内")
        if a.action == "manual":
            print(events.manual(root / "events", a.file))
            return
        status = "失败"
        try:
            print(collect(root, p, day, Reader("gateway"), a.action))
            status = "有回执，完整性另核"
        finally:
            end = datetime.now(events.CN)
            (root / "timing" / day).mkdir(parents=True, exist_ok=True)
            write_once(
                root / "timing" / day / (a.action + now.strftime("%H%M%S%f") + ".json"),
                dict(
                    start=now.isoformat(),
                    end=end.isoformat(),
                    seconds=(end - now).total_seconds(),
                    status=status,
                ),
            )
        return
    if now < ref:
        cli.error("尚未截止")
    if a.action == "open":
        print(v3_book.open_day(root, p, day, load(a.file) if a.file else None))
    elif a.action == "scan":
        print(v3_book.scan(root, p, day))
    else:
        print(v3_book.close(root, p, day))


if __name__ == "__main__":
    main()
