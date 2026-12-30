"""Build independent rosters, style evidence and a read-only coverage audit from dated files."""

import argparse
import re
from pathlib import Path
from statistics import mean

from .desk_risk import symbol, valid_day
from .market_batch import BENCHMARKS, load, sector_codes
from .phase6 import daily_rows
from .research import numeric
from .source import digest, validate_table, write_once

THEMES = (
    "512480",
    "515880",
    "515790",
    "512720",
    "159996",
    "515170",
    "516110",
    "512880",
    "159611",
    "512010",
)
ISSUERS = ["600519.SH", "000333.SZ", "300750.SZ", "000001.SZ"]


def table(path, api):
    x = load(path)
    if x["api"] != api:
        raise ValueError("错误来源 " + path.name)
    return validate_table(x["data"], x["fields"])


def tools(probes, definitions):
    items = {}
    for k, v in definitions.items():
        rows = table(probes / (k + ".json"), "etf_basic")
        if len(rows) != 1:
            raise ValueError("代码不唯一 " + k)
        r = rows[0]
        s = r["ts_code"]
        when = re.search(r"/(20\d\d-\d\d-\d\d)/", v["source"])[1].replace("-", "")
        if not (
            s[:6] == k
            and symbol(s)
            and r["list_status"] == "L"
            and valid_day(r["list_date"])
            and r["list_date"] <= when
            and r["etf_type"] in ("境内", "纯境内")
            and "交易型开放式" in r["cname"]
        ):
            raise ValueError("请复核上市身份 " + s)
        prices = (
            table(probes / (k + "-price.json"), "fund_daily")
            if (probes / (k + "-price.json")).exists()
            else []
        )
        lookup = {q["trade_date"]: q["amount"] for q in prices if q["ts_code"] == s}
        liquid = None
        if (
            len(prices) == len(lookup) >= 20
            and max(lookup) == "20261230"
            and all(numeric(x) and x >= 0 for x in lookup.values())
        ):
            liquid = round(mean(lookup[d] for d in sorted(lookup)[-20:]) * 1000, 2)
        items[s] = dict(
            v,
            type="domestic_equity_etf",
            status="listed",
            t_plus=1,
            known_on=when,
            list_date=r["list_date"],
            index=r["index_name"],
            index_code=r["index_code"],
            coverage="proxy",
            evidence=digest(load(probes / (k + ".json"))),
            amount_at_screen=liquid,
        )
    return items


def mapping_audit(rows, products):
    detail = []
    for row in rows:
        for name in row["picks"]["both"]:
            relevant = [(s, q) for s, q in products.items() if q["industry"] == name]
            ok = [
                s
                for s, q in relevant
                if q["list_date"] <= row["day"]
                and q["known_on"] < row["day"]
                and q["source"]
                and q["exposure"]
                and q["limitation"]
            ]
            detail.append(
                dict(
                    day=row["day"],
                    industry=name,
                    matched=ok,
                    status="代理" if ok else "当时依据不足" if relevant else "登记范围无产品",
                )
            )
    n = sum(bool(q["matched"]) for q in detail)
    return dict(n=len(detail), mapped=n, eligible=len(detail) == 34 and n >= 24, detail=detail)


def benchmarks(probes, industries):
    groups = {}
    evidence = {}
    for c, n in zip(BENCHMARKS, (300, 500, 1000), strict=True):
        path = probes / ("weight-" + c[:6] + ".json")
        rows = table(path, "index_weight")
        if (
            len(rows) != n
            or any(
                r["trade_date"] != "20261130" or r["index_code"] != c or r["weight"] <= 0
                for r in rows
            )
            or abs(sum(r["weight"] for r in rows) - 100) > 1
        ):
            raise ValueError("规模基准权重不完整 " + c)
        groups[c] = {r["con_code"]: r["weight"] for r in rows}
        evidence[c] = digest(load(path))
    if len(set().union(*groups.values())) != 1800:
        raise ValueError("规模基准成分重复")
    style = {}
    detail = {}
    for c, name in industries.items():
        path = probes / ("member-" + c[:6] + ".json")
        if not path.exists():
            continue
        rows = table(path, "index_member_all")
        if len(rows) >= 2000 or any(r["l1_code"] != c for r in rows):
            raise ValueError("行业成员异常 " + c)
        members = {
            r["ts_code"]
            for r in rows
            if symbol(r["ts_code"]) and valid_day(r["in_date"]) and r["in_date"] <= "20261230"
        }
        weights = {
            k: round(sum(q for s, q in group.items() if s in members), 4)
            for k, group in groups.items()
        }
        if not max(weights.values()):
            continue
        style[name] = max(BENCHMARKS, key=weights.get)
        detail[name] = dict(
            members=len(members),
            industry_pct_in_index=weights,
            source=digest(load(path)),
            chosen=style[name],
        )
    return style, detail, evidence


def build(root, definitions):
    probes = root / "v3-probes"
    products = tools(probes, definitions)
    rows, _ = daily_rows(root / "phase6")
    audit = mapping_audit(rows, products)
    sectors = {
        r["index_code"]: r["industry_name"]
        for r in table(root / "phase4-input/market/def.json", "index_classify")
    }
    if set(sectors) != set(sector_codes()):
        raise ValueError("行业名录变动")
    style, detail, weights = benchmarks(probes, sectors)
    themes = [
        dict(
            name=v["exposure"],
            industry=v["industry"],
            basket=k,
            source=v["source"],
            known_on=v["known_on"],
        )
        for k, v in sorted(products.items())
        if k[:6] in THEMES
    ]
    themes.append(dict(name="县域水体治理项目", industry="环保", reason="无直接核验的项目型工具"))
    profile = dict(
        version="desk-v3",
        as_of="20261230",
        products=products,
        industries=sectors,
        themes=themes,
        issuers=ISSUERS,
        style=style,
        style_evidence=detail,
        weights=weights,
        min_amount_cny=10_000_000,
        etf_eligible=audit["eligible"],
    )
    return profile, audit


def report(profile, audit):
    lines = [
        "# 第三轮工具核查 · 历史映射与当前筛查分开",
        "",
        f"原 {audit['n']} 次提名中有 {audit['mapped']} 次存在已上市、有当时披露依据的行业代理。仅核查工具范围，不能推断当时能成交，也不用于评价历史收益。产品来源采用披露日期，查询结果不补写为当日实收。",
        "",
        "## 候选产品",
        "",
        "12 月 30 日近 20 日成交额仅用于预演前筛查。试行门槛为日均 1,000 万元，属于本项目假设。低于门槛或缺资料不进入当天可用名单。下表均为部分代理，指数口径不同于申万一级。",
        "",
        "| 行业 | 工具与披露 | 上市 | 跟踪标的 | 日均万元 | 暴露限制 |",
        "|---|---|---|---|---:|---|",
    ]
    for code, q in sorted(profile["products"].items()):
        amount = q["amount_at_screen"]
        value = f"{amount / 10000:,.1f}" if amount is not None else "未知"
        lines.append(
            f"| {q['industry']} | [{code}]({q['source']}) | {q['list_date']} | {q['index']} | {value} | {q['limitation']} |"
        )
    lines.extend(
        ["", "## 原提名逐项对照", "", "| 观察日 | 行业 | 当时可知的代理 |", "|---|---|---|"]
    )
    for r in audit["detail"]:
        lines.append(f"| {r['day']} | {r['industry']} | {', '.join(r['matched']) or r['status']} |")
    lines.extend(
        [
            "",
            "## 固定规模对照",
            "",
            "按 2026-12-30 取得的申万成分，分别加总其在 2026-11-30 沪深 300、中证 500、中证 1000 中的指数权重，选择行业相对集中的规模指数。该值是篮子在各指数的权重，不是各指数占行业的份额。只用于后续观察。",
            "",
            "| 行业 | 沪深 300 % | 中证 500 % | 中证 1000 % | 选用 |",
            "|---|---:|---:|---:|---|",
        ]
    )
    for name in profile["industries"].values():
        d = profile["style_evidence"].get(name)
        if d:
            lines.append(
                "| "
                + name
                + " | "
                + " | ".join(str(d["industry_pct_in_index"][k]) for k in BENCHMARKS)
                + " | "
                + d["chosen"]
                + " |"
            )
        else:
            lines.append("| " + name + " | — | — | — | 待核 |")
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("out", type=Path)
    cli.add_argument("--root", type=Path, default=Path("state/cn"))
    cli.add_argument(
        "--mapping", type=Path, default=Path("docs/internal/cases/desk-v3-products.json")
    )
    a = cli.parse_args()
    profile, audit = build(a.root, load(a.mapping))
    a.out.mkdir(parents=True, exist_ok=False)
    write_once(a.out / "registry.json", profile)
    write_once(a.out / "mapping.json", audit)
    (a.out / "report.md").write_text(report(profile, audit), encoding="utf8")
    print(
        len(profile["products"]),
        len(profile["themes"]),
        audit["mapped"],
        audit["n"],
        "styles",
        len(profile["style"]),
    )
