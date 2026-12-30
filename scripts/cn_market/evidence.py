"""Hand-verified event ledger and date-specific exposure. No model-generated timestamps."""

from .research import disclosed, events

REPORT = "https://static.cninfo.com.cn/finalpage/2024-07-19/1220674278.PDF"
NET_ASSETS = 1558734942.03
TOP = {"000333.SZ", "000651.SZ", "600690.SH"}
PRODUCTS = TOP | {"000921.SZ", "600839.SH", "600060.SH"}
# A record with no reliable time is usable starting the following session.
# 'invalidate' must only be used for verified withdrawal of this specific policy.
LEDGER = (
    (
        "shanghai",
        "20240330",
        None,
        "context",
        "上海先有绿色智能家电补贴，10% 立减、最高 1000 元。全国政策前已有地方刺激。",
        "https://www.shanghai.gov.cn/nw4411/20240330/4c34d016de2742638c3a113712e837ba.html",
    ),
    (
        "cabinet",
        "20240719",
        None,
        "watch",
        "国常会决定统筹超长期特别国债加力换新。家电品类和比例仍待确认。",
        "https://www.mee.gov.cn/ywdt/szyw/202407/t20240719_1082059.shtml",
    ),
    (
        "hubei",
        "20240807",
        "17:40",
        "rollout",
        "湖北公布 8 月 10 日起执行八类家电补贴。公告是执行计划，尚不能证明核销。",
        "https://swt.hubei.gov.cn/stdt/tzgg/202408/t20240807_5294866.shtml",
    ),
    (
        "retail_july",
        "20240815",
        None,
        "review",
        "7 月限额以上家电和音像器材零售额同比 −2.4%。大部分统计期早于政策，不能据此否定新规。",
        "https://www.stats.gov.cn/xxgk/sjfb/zxfb2020/202408/t20240815_1955981.html",
    ),
    (
        "retail_aug",
        "20240914",
        None,
        "mixed",
        "8 月同类零售额同比 +3.4%。需求有改善迹象，仍需排除基数、促销和消费前置。",
        "https://www.stats.gov.cn/xxgk/sjfb/zxfb2020/202409/t20240914_1956481.html",
    ),
    (
        "macro",
        "20240924",
        None,
        "alternative",
        "金融支持政策集中公布，保留全市场风险偏好改善的竞争解释。",
        "https://www.csrc.gov.cn/csrc/c106311/c7508374/content.shtml",
    ),
    (
        "redemption",
        "20240926",
        "09:36",
        "rollout",
        "商务部转载披露八类家电购买超 520 万台、带动销售超 243 亿元。成交总额不能代表净新增需求或利润。",
        "https://cif.mofcom.gov.cn/cif/html/home_mobile/app_fbh/2024/9/1727314726902.html",
    ),
)


def ledger(day, days, extra=()):
    rows = events(day, days)
    for ident, pub, clock, kind, summary, url in (*LEDGER, *extra):
        if disclosed(pub, day, days) or (pub == day and clock and clock <= "20:00"):
            rows.append(
                {
                    "id": ident,
                    "published": pub,
                    "clock": clock,
                    "kind": kind,
                    "summary": summary,
                    "url": url,
                }
            )
    return sorted(rows, key=lambda r: (r["published"], r["id"]))


def exposure(records):
    if not records:
        return None
    versions = {(r["end_date"], r["ann_date"]) for r in records}
    if len(versions) != 1 or next(iter(versions))[0] != "20240630":
        raise ValueError("fund disclosure denominator mismatch")
    market = {r["symbol"]: r["mkv"] for r in records}
    if len(market) != len(records) or any(v < 0 for v in market.values()):
        raise ValueError("invalid holding rows")

    def weight(names):
        if not set(names) <= market.keys():
            return None
        return round(sum(market[k] for k in sorted(names)) * 100 / NET_ASSETS, 4)

    return {
        "period": "20240630",
        "published": records[0]["ann_date"],
        "net_assets": NET_ASSETS,
        "covered_pct": weight(market),
        "top_pct": weight(TOP),
        "related_pct": weight(PRODUCTS),
        "other_pct": round(100 - weight(market), 4),
        "source": REPORT,
        "positions": {k: weight([k]) for k in sorted(market)},
    }


def thesis_state(info):
    by_type = {e.get("kind") for e in info}
    if "invalidate" in by_type:
        return "核心条件已被撤销，触发逻辑退出"
    if any(r["id"] == "redemption" for r in info):
        return "已见核销进展，净增量和利润仍未知"
    if "mixed" in by_type:
        return "已见地方执行和零售改善，仍需核验消费前置和企业盈利"
    if "review" in by_type:
        return "复核零售偏弱的统计期和地方落地进度，尚不足以证伪"
    if "rollout" in by_type:
        return "已见地方执行安排，核销及利润待核"
    if any(r["id"] == "increase" for r in info):
        return "已明确补贴条件，地方执行待核"
    return "观察方向，尚未纳入本轮全国补贴细则"
