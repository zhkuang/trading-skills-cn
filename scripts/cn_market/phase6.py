"""Separate information intake, market screening and daily research decisions."""

import argparse
import json
from pathlib import Path

from .extend import load_jobs
from .market_batch import jobs_for
from .phase6_news import days, fetch, load_news
from .research import calendar, numeric, read_snapshot, save_snapshot
from .scan import at_day, prepare
from .source import digest, validate_table, write_once

WINDOWS = [("20260119", "20260130"), ("20260622", "20260703")]
DRAFT = Path(__file__).resolve().parents[2] / "docs/internal/cases/phase6-info.json"
ARMS = ("market", "info", "both")


def load(path):
    return json.loads(path.read_text("utf8"))


def jobs(root):
    span = load(root / "calendar.json")["params"]
    return list(jobs_for(span["start_date"], span["end_date"])), span


def market_panel(root, *, sources=None):
    tasks, span = jobs(root)
    t = load_jobs(root, tasks, digest(tasks), sources=sources)
    return prepare(t, start=span["start_date"], end=span["end_date"])


def schedule(root, windows):
    # Never open a price series for the news-only desk.
    tasks, span = jobs(root)
    manifest = load(root / "manifest.json")
    if manifest["base"] != digest(tasks):
        raise ValueError("wrong market plan")
    t = {}
    for key, api, params, fields in tasks[:2]:
        q = load(root / (key + ".json"))
        if (q["api"], q["params"], q["fields"]) != (api, params, fields) or digest(q) != manifest[
            "files"
        ][key]:
            raise ValueError("wrong date or classification file")
        t[key] = validate_table(q["data"], fields)
    dates = calendar(t)
    names = sorted(r["industry_name"] for r in t["def"])
    if len(set(names)) != 31 or len(names) != 31:
        raise ValueError("need 31 distinct industries")
    result = []
    for w, (a, b) in enumerate(windows):
        if a > b or dates.index(a) < 10 or (w and windows[w - 1][1] >= a):
            raise ValueError("need ordered windows and ten earlier sessions")
        for i in range(dates.index(a), dates.index(b) + 1):
            result.append({"window": w + 1, "day": dates[i], "since": dates[i - 1]})
    return result, names


def packet(slot, news):
    reports = {d: load_news(news, d) for d in days(slot["since"], slot["day"])}
    return {**slot, "reports": reports, "missing": [d for d, v in reports.items() if v is None]}


def fingerprint(p):
    # Re-fetching identical source text should preserve its references.
    return digest(
        {d: None if v is None else [v["url"], v["items"]] for d, v in p["reports"].items()}
    )


def inbox(root, news, out, windows):
    slots, names = schedule(root, windows)
    packets = [packet(s, news) for s in slots]
    save_snapshot({"packets": packets, "industries": names}, out / "inbox")
    template = [
        {"day": p["day"], "sources": fingerprint(p), "note": "", "leads": []} for p in packets
    ]
    write_once(out / "draft.json", template)
    print("sessions", len(packets), "missing", sum(len(p["missing"]) for p in packets))


def review(packets, names, rows):
    if not isinstance(rows, list) or len(rows) != len(packets):
        raise ValueError("one reviewed row per day required")
    seen = set()
    for p, r in zip(packets, rows, strict=True):
        if r["day"] != p["day"] or r["sources"] != fingerprint(p):
            raise ValueError("wrong observation day or changed source list")
        if (
            not isinstance(r["note"], str)
            or not r["note"].strip()
            or not isinstance(r["leads"], list)
            or len(r["leads"]) > 2
        ):
            raise ValueError("need a reason and at most two leads")
        for lead in r["leads"]:
            source = p["reports"].get(lead["date"])
            n = lead["item"]
            if (
                not source
                or type(n) is not int
                or not 1 <= n <= len(source["items"])
                or source["items"][n - 1].rstrip("：:") == "联播快讯"
            ):
                raise ValueError("invalid or unavailable source")
            if lead["industry"] not in names or any(
                not isinstance(lead.get(k), str) or not lead[k].strip()
                for k in ("event", "why", "against", "verify")
            ):
                raise ValueError("unsupported industry or missing rationale")
            for ref in [(lead["date"], n), lead["event"].strip()]:
                if ref in seen:
                    raise ValueError("repeat news")
                seen.add(ref)
    return rows


def lock(out, draft):
    box = read_snapshot(out / "inbox")
    rows = review(box["packets"], box["industries"], load(draft))
    save_snapshot({"inbox": digest(box), "rows": rows}, out / "info")
    print("locked", sum(len(r["leads"]) for r in rows), digest(rows))


def market(panel, day):
    dates, names, data = panel
    i = dates.index(day)
    if i < 6:
        raise ValueError("insufficient market history")
    frame = at_day(*panel, day)
    prior = {r["code"]: r["met"] for r in at_day(*panel, dates[i - 1])["ranking"]}
    share = {}
    for d in frame["window"]:
        amounts = {k: data[k][d].get("amount") for k in names}
        if all(numeric(v) and v > 0 for v in amounts.values()):
            total = sum(amounts.values())
            share[d] = {k: 100 * v / total for k, v in amounts.items()}
    frame["complete"] = len(share) == 6
    for r in frame["ranking"]:
        k = r["code"]
        r["new"] = r["met"] and not prior[k]
        shift = None
        if frame["complete"]:
            shift = share[day][k] - sum(share[d][k] for d in frame["window"][:-1]) / 5
        r["shift_pp"] = round(shift, 6) if shift is not None else None
        r["candidate"] = r["new"] and shift is not None and shift > 0
    return frame


def combine(history, markets, ideas):
    def available(arm, k):
        return not any(k in h[arm] for h in history[-4:])

    def take(arm, items):
        return [k for k in dict.fromkeys(items) if available(arm, k)][:2]

    m = take("market", markets)
    n = take("info", ideas)
    recent = {a: {k for h in history[-3:] for k in h[a]} for a in ARMS[:2]}
    cross = [
        k
        for k in dict.fromkeys(m + n)
        if (k in m and (k in n or k in recent["info"])) or (k in n and k in recent["market"])
    ]
    both = take("both", cross)
    paths = [m, n]
    if set(both).intersection(m) and not set(both).intersection(n):
        paths.reverse()
    for i in range(2):
        for path in paths:
            if (
                i < len(path)
                and path[i] not in both
                and available("both", path[i])
                and len(both) < 2
            ):
                both.append(path[i])
    return {"market": m, "info": n, "both": both, "cross": cross}


def decisions(panel, box, info, *, previous=()):
    if digest(box) != info["inbox"] or sorted(panel[1].values()) != box["industries"]:
        raise ValueError("mismatched material")
    rows = review(box["packets"], box["industries"], info["rows"])
    result = []
    history = list(previous)
    for p, r in zip(box["packets"], rows, strict=True):
        day = p["day"]
        if p["since"] != panel[0][panel[0].index(day) - 1]:
            raise ValueError("inconsistent trading calendar")
        if result and result[-1]["window"] != p["window"]:
            history = []
        f = market(panel, day)
        m = [v["name"] for v in f["ranking"] if v["candidate"]]
        n = [v["industry"] for v in r["leads"]]
        picks = combine(history, m, n)
        history.append(picks)
        result.append(
            {
                "day": day,
                "window": p["window"],
                "cutoff": day + " 20:00 Asia/Shanghai",
                "news": p,
                "review": r,
                "frame": f,
                "picks": picks,
                "allow_trade": False,
            }
        )
    return result


def note(row, *, with_header=True):
    f = row["frame"]
    info = row["review"]
    picks = row["picks"]
    header = [
        f"# {row['day']} · 盘后研究",
        "",
        "只作观察。没有账户授权、ETF 覆盖或退出计划核验。",
        "",
    ]
    lines = [
        *(header if with_header else []),
        f"当日上涨 {f['up']}/31，五日上涨且跑赢 {f['count']}/31。",
        "信息缺页　" + ("、".join(row["news"]["missing"]) or "无"),
        "成交覆盖　" + ("齐全" if f["complete"] else "未知，暂停市场提名"),
        "",
    ]
    for k, label in zip((*ARMS, "cross"), ("市场", "信息", "合并观察", "三日内交叉"), strict=True):
        lines.append(f"- {label}　" + ("、".join(picks[k]) or "无"))
    lines.extend(["", "## 合并后先核查什么", ""])
    if not picks["both"]:
        lines.append("今日没有新增观察对象。")
    for name in picks["both"]:
        item = next(v for v in f["ranking"] if v["name"] == name)
        lines.append(
            f"**{name}**　五日 {item['return_5d']:+.2f}%，相对沪深 300 {item['excess_pp']:+.2f} 个百分点，排名 {item['rank']}/31。"
        )
        if name not in picks["info"]:
            lines.append("检查相关行业和内部参与面，先核对原始材料，驱动未确认。")
        if name not in picks["market"]:
            lines.append("今日未进入市场名单，核对需求是否兑现及价格是否已提前反应。")
    lines.extend(["", "## 信息线原始提名（含冷却期内的线索）", "", info["note"]])
    for e in info["leads"]:
        url = row["news"]["reports"][e["date"]]["url"]
        lines.extend(
            [
                "",
                f"**{e['industry']} · {e['event']}**　[{e['date']} 目录第 {e['item']} 项]({url})",
                "",
                e["why"],
                e["against"],
                e["verify"],
            ]
        )
    return "\n".join(lines) + "\n"


def scan(root, out):
    box = read_snapshot(out / "inbox")
    info = read_snapshot(out / "info")
    rows = decisions(market_panel(root), box, info)
    for row in rows:
        folder = out / "days" / row["day"]
        save_snapshot(row, folder)
        (folder / "review.md").write_text(note(row), "utf8")
    save_snapshot(
        {
            "daily": digest(rows),
            "info": digest(info),
            "market": digest(load(root / "manifest.json")),
        },
        out / "seal",
    )
    print("decisions", len(rows), digest(rows))


def daily_rows(out):
    seal = read_snapshot(out / "seal")
    info = read_snapshot(out / "info")
    rows = [read_snapshot(out / "days" / r["day"]) for r in info["rows"]]
    if digest(info) != seal["info"] or digest(rows) != seal["daily"]:
        raise ValueError("daily log differs from seal")
    return rows, seal


def updates(rows, i):
    row = rows[i]
    items = []
    for name in row["picks"]["cross"]:
        previous = rows[max(0, i - 3) : i + 1]
        matches = {
            arm: next(
                r
                for r in reversed(previous)
                if r["window"] == row["window"] and name in r["picks"][arm]
            )
            for arm in ("market", "info")
        }
        lead = next(e for e in matches["info"]["review"]["leads"] if e["industry"] == name)
        items.append(
            {
                "name": name,
                "market": matches["market"]["day"],
                "info": matches["info"]["day"],
                "event": lead["event"],
                "new": name in row["picks"]["both"],
            }
        )
    return items


def annotate(out, draft):
    rows, seal = daily_rows(out)
    data = load(draft)
    if data["daily"] != seal["daily"] or len(rows) != len(data["rows"]):
        raise ValueError("review does not match daily decisions")
    pages = []
    for i, (row, item) in enumerate(zip(rows, data["rows"], strict=True)):
        p = row["picks"]
        if (
            row["day"] != item["day"]
            or item["watch"] not in [None, *p["both"], *p["cross"]]
            or not isinstance(item["reason"], str)
            or not item["reason"].strip()
        ):
            raise ValueError("invalid review")
        lines = [f"## 优先复核 · {item['watch'] or '无新增'}", "", item["reason"], ""]
        for u in updates(rows, i):
            lines.append(
                f"- {u['name']} · {u['event']}　信息 {u['info']}，市场 {u['market']}，"
                + ("本次入选" if u["new"] else "仅更新已有观察")
            )
        pages.append(note(row) + "\n" + "\n".join(lines) + "\n")
    save_snapshot(data, out / "review")
    for row, page in zip(rows, pages, strict=True):
        (out / "days" / row["day"] / "brief.md").write_text(page, "utf8")


def main():
    parser = argparse.ArgumentParser(description="盘后双路径发现，按交易日冻结")
    cmds = parser.add_subparsers(dest="action", required=True)
    for name in ("fetch", "inbox", "scan", "score"):
        p = cmds.add_parser(name)
        p.add_argument("market", type=Path)
        if name == "score":
            p.add_argument("--followup", type=Path)
        if name in ("fetch", "inbox"):
            p.add_argument("news", type=Path)
            p.add_argument("--window", nargs=2, action="append")
        if name != "fetch":
            p.add_argument("out", type=Path)
    p = cmds.add_parser("lock")
    p.add_argument("out", type=Path)
    p.add_argument("draft", type=Path, nargs="?", default=DRAFT)
    p = cmds.add_parser("annotate")
    p.add_argument("out", type=Path)
    p.add_argument("draft", type=Path, nargs="?", default=DRAFT.with_name("phase6-review.json"))
    a = parser.parse_args()
    if a.action == "fetch":
        for slot in schedule(a.market, a.window or WINDOWS)[0]:
            fetch(a.news, slot["since"], slot["day"])
    elif a.action == "inbox":
        inbox(a.market, a.news, a.out, a.window or WINDOWS)
    elif a.action == "lock":
        lock(a.out, a.draft)
    elif a.action == "scan":
        scan(a.market, a.out)
    elif a.action == "annotate":
        annotate(a.out, a.draft)
    else:
        from .phase6_score import score

        score(a.market, a.out, a.followup)


if __name__ == "__main__":
    main()
