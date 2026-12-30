"""Preregister and audit a bounded, forward-only trial. No broker access."""

import argparse
import hashlib
import time
from datetime import date, datetime, timedelta
from pathlib import Path

from . import daily, events, instruments
from .desk_risk import valid_day
from .market_batch import Reader, acquire, load
from .phase6 import market_panel
from .phase6_news import fetch
from .phase6_score import outcomes
from .research import read_snapshot, save_snapshot
from .source import digest, write_once
from .trial_score import etf_outcome, score, usability


def sessions():
    # 2026/27 Shanghai and Shenzhen notices. These exceptions apply to this trial only.
    d = date(2026, 12, 31)
    days = []
    while d <= date(2027, 2, 19):
        s = d.strftime("%Y%m%d")
        if d.weekday() < 5 and s != "20270101" and not "20270205" <= s <= "20270214":
            days.append(s)
        d += timedelta(days=1)
    if len(days) != 30:
        raise ValueError("试用日期错误")
    return days


def program_hash():
    base = Path(__file__).resolve().parent
    names = (
        "daily desk_risk events instruments desk_v2 trial trial_score extend "
        "market_batch persistence phase2_data phase6 phase6_news phase6_score "
        "research scan source"
    ).split()
    paths = [base / (name + ".py") for name in names] + [base.parent / "evaluation_coverage.py"]
    return digest({p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in paths})


def register(root, registry):
    days = sessions()
    now = datetime.now(events.CN)
    if now.date() >= date.fromisoformat(days[0]):
        raise ValueError("不能事后登记试验")
    if not registry["products"] or not 1 <= len(registry["themes"]) <= 12:
        raise ValueError("核对事前池")
    profile = dict(
        sessions=days,
        previous="20261230",
        observations=20,
        follow=10,
        spread_and_fee_bps_each_side=10,
        registered_at=now.isoformat(),
        program=program_hash(),
        rules="desk-v2",
        registry=registry,
        exchanges=[
            "https://www.sse.com.cn/disclosure/announcement/general/c/c_20261223_10841920.shtml",
            "https://www.szse.cn/disclosure/notice/general/t20261223_624535.html",
        ],
        limits=dict(complete=18, minutes=15, weekly_minutes=60, min_picks=10, slots=2, cooldown=4),
    )
    save_snapshot(profile, root / "registration")
    print(days[0], days[19], days[-1], digest(profile))


def product_batches(folder):
    return sorted(p.parent for p in folder.glob("raw*/collection.json"))


def collect(root, profile, day, part, reader):
    days = profile["sessions"]
    i = days.index(day)
    previous = days[i - 1] if i else profile["previous"]
    if part == "events":
        if i < 20:
            print(events.collect(root / "events", previous, day, reader))
        return
    folder = root / "inputs" / day
    errors = []
    try:
        dates = acquire(folder / "market", day, reader=reader)
        if dates[-2] != previous:
            raise ValueError("交易日历与登记不一致")
    except (ValueError, OSError) as e:
        errors.append(str(e))
    if i < 20:
        try:
            fetch(root / "news", previous, day)
        except (ValueError, OSError) as e:
            errors.append(type(e).__name__)
    batches = product_batches(folder)
    previous = batches[-1] if batches else None
    mark = load(previous / "collection.json") if previous else {}
    if not previous or mark["failures"] or mark["missing"]:
        raw = folder / ("raw-" + datetime.now(events.CN).strftime("%H%M%S%f"))
        instruments.fetch_products(
            raw, day, profile["registry"], "gateway", reader=reader, previous=previous
        )
        mark = load(raw / "collection.json")
        if mark["failures"] or mark["missing"]:
            errors.append(
                f"产品待补 {len(mark['failures'])} 项，未覆盖成分 {len(mark['missing'])} 只"
            )
    if errors:
        raise ValueError("；".join(errors))


def prepare(root, profile, day, wallet):
    folder = root / "inputs" / day
    path = folder / "market"
    panel = market_panel(path)
    daily.paper_batch(day, path)
    i = profile["sessions"].index(day)
    if panel[0][-2] != (profile["sessions"][i - 1] if i else profile["previous"]):
        raise ValueError("实际交易日历与登记不一致")
    batches = product_batches(folder)
    products = instruments.build(
        batches[-1] if batches else folder / "absent", day, profile["registry"], panel, "paper"
    )
    target = folder / "products"
    if target.exists():
        if read_snapshot(target) != products:
            raise ValueError("已封存的产品资料发生变化")
    else:
        save_snapshot(products, target)
    if i < 20:
        daily.start(
            root / "book", day, path, root / "news", "paper", wallet, products, root / "events"
        )


def day_record(root, profile, day):
    folder = root / "book" / day
    state, result = daily.scanned(folder)
    entry = daily.closed(folder)
    v = result["v2"]
    ref = events.cutoff(day)
    if (
        entry["allow_trade"] is not False
        or not entry["blocks"]
        and (not state["account"] or not entry["review"]["plan"])
        or v["registry"] != digest(profile["registry"])
        or state["mode"] != "paper"
        or v["version"] != profile["rules"]
        or v["day"] != day
        or len(v["picks"]) > 2
        or len(v["baseline"]) > 2
        or state["batch"] != digest(load(root / "inputs" / day / "market/manifest.json"))
        or read_snapshot(root / "inputs" / day / "products") != state["products"]
    ):
        raise ValueError("版本或封存不一致")
    stamps = [
        events.local(x) for x in (state["recorded_at"], result["prepared_at"], entry["recorded_at"])
    ]
    if not ref <= stamps[0] <= stamps[1] <= stamps[2] or stamps[2].date() != ref.date():
        raise ValueError("超时补记或时序错误")
    if any(events.local(q["available"]) > ref for q in state["events"]["items"]):
        raise ValueError("未来信息混入")
    prior = result["row"]
    market_ok = bool(
        not prior["news"]["missing"]
        and prior["frame"]["complete"]
        and not state["events"]["issues"]
        and "20" in v["frames"]
        and not load(root / "inputs" / day / "market/manifest.json").get("mode")
    )
    # Missing optional fund disclosures affect instrument conclusions only.
    # The update seat requires participation for each registered basket.
    participation_ok = all(
        "share" in (t["breadth"] or {}) for t in v["themes"] if t["basis"] != "事前成员"
    )
    ok = market_ok and participation_ok and not state["products"]["warnings"]
    return dict(
        recorded=True,
        day=day,
        seal=digest(entry),
        ready=ok and stamps[1] <= ref + timedelta(minutes=30),
        comparable=market_ok and participation_ok,
        data_issues=state["events"]["issues"] + state["products"]["warnings"],
        visible=dict(
            baseline=list(dict.fromkeys(prior["picks"]["market"] + prior["picks"]["info"])),
            v2=list(v["timeline"]),
        ),
        prepared_at=stamps[1].isoformat(),
        baseline=v["baseline"],
        v2=v["picks"],
        tools=v["tools"],
        watch=entry["review"]["watch"],
        risk=entry["blocks"],
        previous=state["previous"],
    )


def market_result(root, days, i):
    day = days[i]
    panel = market_panel(root / "inputs" / days[i + 5] / "market")
    dates = panel[0]
    if dates[-6:] != days[i : i + 6]:
        raise ValueError("到期行情与交易日历不一致")
    snapshot = read_snapshot(root / "book" / day / "scan")
    if daily.history_slice(panel, day, 20) != snapshot["panel20"]:
        raise ValueError("观察日行情被修订")
    return outcomes(panel, [snapshot["row"]])[0]


def evaluate(root, profile, as_of):
    days = profile["sessions"]
    stop = days.index(as_of)
    final = stop == 29
    rows = []
    violations = []
    prev = None
    timeline = {}
    for i, day in enumerate(days[: min(20, stop + 1)]):
        folder = root / "book" / day
        item = dict(index=i, day=day, recorded=False, comparable=False, ready=False)
        rows.append(item)
        if not (folder / "decision").exists():
            attempts = list((root / "book/attempts" / day).glob("*/manifest.json"))
            if (folder / "inbox").exists():
                attempts.append(folder / "inbox/manifest.json")
            try:
                item["recorded"] = any(
                    events.local(read_snapshot(f.parent)["recorded_at"]).date()
                    == date.fromisoformat(day)
                    for f in attempts
                )
            except (OSError, KeyError, ValueError, TypeError):
                violations.append(day + " 状态记录校验失败")
            item["status"] = "降级或未完成" if item["recorded"] else "缺日档"
            continue
        try:
            item.update(day_record(root, profile, day))
            if item["previous"] != prev:
                raise ValueError("日档断链")
            prev = item["seal"]
        except (ValueError, KeyError, TypeError, OSError, IndexError) as e:
            item.update(ready=False, comparable=False, status="封存核验失败")
            violations.append(day + " " + str(e))
            continue
        record = read_snapshot(folder / "scan")
        for key, delta in record["v2"]["timeline"].items():
            timeline.setdefault(key, []).append(dict(day=day, **delta))
        item["status"] = "未满五日" if item["comparable"] else "资料降级"
        if stop >= i + 5 and item["comparable"]:
            try:
                item["values"] = market_result(root, days, i)
                item["status"] = "可比较"
            except (OSError, ValueError, KeyError, IndexError) as e:
                item.update(comparable=False, status="无法计分 " + str(e))
        item["etf"] = {}
        for name, codes in item["tools"].items():
            if not codes:
                continue
            code = codes[0]
            item["etf"][name] = {"code": code}
            for n in (5, 10):
                if stop < i + n:
                    continue
                try:
                    series = [
                        read_snapshot(root / "inputs" / d / "products")["products"].get(code)
                        for d in days[i + 1 : i + n + 1]
                    ]
                    if any(
                        not q or q.get("trade_date") != d
                        for d, q in zip(days[i + 1 : i + n + 1], series, strict=True)
                    ):
                        raise ValueError("产品证据缺失")
                    value = etf_outcome(series, profile["spread_and_fee_bps_each_side"])
                except (KeyError, OSError, ValueError):
                    value = None
                item["etf"][name][str(n)] = value
    weekly = []
    for row in rows:
        logs = [load(f) for f in sorted((root / "timing" / row["day"]).glob("*.json"))]
        row["fetch_seconds"] = round(sum(log["seconds"] for log in logs), 1) if logs else None
        timefile = root / "usage" / (row["day"] + ".json")
        if timefile.exists():
            actual = load(timefile)
            row["minutes"] = actual["minutes"]
            if row["index"] % 5 == 4 and actual.get("week_minutes") is not None:
                weekly.append(actual["week_minutes"])
    measured = usability(rows, weekly, final=final, violations=violations)
    research = score(rows, final=final and not violations)
    if violations:
        research["status"] = "封存异常，暂停方法升级"
    milestones = {}
    for r in rows:
        for arm, names in r.get("visible", {}).items():
            for name in dict.fromkeys([*names, *r[arm]]):
                pair = milestones.setdefault(
                    name, {a: dict(visible=None, nominated=None) for a in ("baseline", "v2")}
                )
                if name in names and not pair[arm]["visible"]:
                    pair[arm]["visible"] = r["day"]
                if name in r[arm] and not pair[arm]["nominated"]:
                    pair[arm]["nominated"] = r["day"]
    return dict(
        as_of=as_of,
        milestones=milestones,
        final=final,
        profile=digest(profile),
        days=rows,
        usage=measured,
        research=research,
        timeline=timeline,
    )


def render(result):
    s, u = result["research"], result["usage"]

    def number(n):
        return "未验证" if n is None else f"{n:+.3f}"

    lines = [
        f"# {result['as_of']} · " + ("结项" if result["final"] else "阶段记录"),
        "",
        f"工作台　{u['status']}。有记录 {u['records']}/20，按时完整 {u['complete']}/20，人工耗时实测 {u['measured_days']} 天。",
        f"日常中位用时（分钟）　{u['median_minutes'] if u['median_minutes'] is not None else '未验证'}。周复盘（分钟）　{u['weekly'] or '未验证'}。",
        "",
        f"研究方法　{s['status']}。可比较 {s['days']} 天。",
        "",
    ]
    for k, label in (("baseline", "旧版"), ("v2", "新版")):
        m = s["metrics"][k]
        loss = "未验证" if m["loss_rate"] is None else f"{m['loss_rate']:.1%}"
        lines.append(
            f"- {label}　提名 {m['count']} 次，达标 {m['hits']} 次，同日等名额参照期望 {m['expected_hits']:.2f} 次，漏掉 {m['missed']} 段。"
            f"两席日均超额（百分点）{number(m['excess'])}，提名平均涨跌（%）{number(m['absolute'])}，触及 −3% 占比 {loss}。"
        )

    lines.extend(
        [
            "",
            f"每日两席超额差 {number(s['gap'])} 个百分点。去掉贡献最大的一天后为 {number(s['trimmed'])}。两段分别为 {' / '.join(number(x) for x in s['halves'])}。",
            "",
            f"共同捕获 {s['common']} 段，提前量中位数（交易日）{number(s['lead'])}。"
            + ("提前量中位数为正。" if s["earlier"] else "尚不能确认更早。"),
            "",
            "ETF 参与　"
            + (
                "模拟费用后有改善，仍需独立验证。"
                if s["etf_confirmed"]
                else "成交证据不足或优势未确认。"
            ),
            "",
        ]
    )
    for n, pair in s["etf"].items():
        lines.append(
            f"- ETF 第 {n} 日　双边可核 {pair['days']} 天，模拟扣费后差异（百分点）{number(pair['improvement_pp'])}。"
        )
    for field, label in (("false", "最弱未达标提名"), ("miss", "最大漏报")):
        x = s[field]
        lines.append(
            f"- {label}　" + (f"{x[1]} {x[2]}，超额 {x[0]:+.2f} 个百分点" if x else "无可评价记录")
        )
    lines.extend(["", "## 日档", ""])
    lines.extend(
        f"- {r['day']}　{r['status']}　{r.get('watch') or '未选'}　取数秒数 {r.get('fetch_seconds') if r.get('fetch_seconds') is not None else '未知'}"
        for r in result["days"]
    )
    return "\n".join(lines)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--root", type=Path, default=Path("state/cn/forward-v2"))
    sub = cli.add_subparsers(dest="action", required=True)
    sub.add_parser("register").add_argument("registry", type=Path)
    for name in ("collect", "events", "open", "scan", "close", "report", "usage"):
        cmd = sub.add_parser(name)
        cmd.add_argument("day")
        if name == "open":
            cmd.add_argument("--risk", type=Path)
        if name == "usage":
            cmd.add_argument("--minutes", type=int, required=True)
            cmd.add_argument("--week-minutes", type=int)
    a = cli.parse_args()
    root = a.root
    if a.action == "register":
        register(root, load(a.registry))
        return
    profile = read_snapshot(root / "registration")
    if profile["program"] != program_hash():
        cli.error("程序与登记不一致，请使用登记时的完整技能包")
    day = a.day
    now = datetime.now(events.CN)
    if not valid_day(day) or day not in profile["sessions"]:
        cli.error("不在登记的交易日内")
    folder = root / "book" / day
    if day > now.strftime("%Y%m%d"):
        cli.error("尚未到交易日")
    if a.action == "report":
        if now < events.cutoff(day):
            cli.error("当日尚未截止")
        result = evaluate(root, profile, day)
        folder = root / "reviews" / day / digest(result)
        if not folder.exists():
            save_snapshot(result, folder)
            daily.page(folder / "report.md", render(result))
        print(folder / "report.md")
        return
    if a.action == "usage":
        if a.minutes < 0 or a.week_minutes is not None and a.week_minutes < 0:
            cli.error("耗时无效")
        path = root / "usage" / (day + ".json")
        path.parent.mkdir(parents=True, exist_ok=True)
        write_once(path, dict(minutes=a.minutes, week_minutes=a.week_minutes))
        return
    if day != now.strftime("%Y%m%d"):
        cli.error("不补记历史判断")
    if a.action in ("collect", "events"):
        if not events.cutoff(day).replace(hour=15) <= now <= events.cutoff(day):
            cli.error("只能在当日收盘后至 20 时采集")
        start = time.monotonic()
        try:
            collect(root, profile, day, a.action, Reader("gateway"))
        finally:
            log = root / "timing" / day / (now.strftime("%H%M%S%f") + ".json")
            log.parent.mkdir(parents=True, exist_ok=True)
            write_once(
                log,
                dict(
                    action=a.action,
                    start=now.isoformat(),
                    seconds=round(time.monotonic() - start, 2),
                ),
            )
        return
    if a.action == "open":
        if now < events.cutoff(day):
            cli.error("20 时后才能打开日档")
        wallet = load(a.risk) if a.risk else None
        try:
            prepare(root, profile, day, wallet)
        except (OSError, KeyError, ValueError, TypeError, IndexError) as exc:
            if not folder.exists():
                daily.degraded(root / "book", day, "paper", wallet, None, str(exc))
            raise
    elif a.action == "scan":
        daily.scan(folder, root / "inputs" / day / "market")
    else:
        daily.close(folder)


if __name__ == "__main__":
    main()
