"""Pre-registered comparison cases and manually verified evidence."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Case:
    name: str
    sector: str
    start: str
    end: str
    peers: tuple
    report_date: str
    period: str
    assets: float
    report: str
    exposure: str
    events: tuple


HOUSING = Case(
    "住房金融支持",
    "801180.SI",
    "20240506",
    "20240628",
    ("801780.SI", "801710.SI"),
    "20240422",
    "20240331",
    3277827864.88,
    "https://www.sse.com.cn/disclosure/fund/announcement/c/new/2024-04-22/512200_20240422_P8QG.pdf",
    "季报的指数投资中，房地产业占净资产 94.23%。销售、偿债与股东收益分开核对。",
    (
        (
            "context",
            "20240506",
            "4 月 30 日已有保交房和去库存方向。此处按转载日期保守纳入。",
            "https://zjt.hubei.gov.cn/bmdt/dtyw/mtjj/202405/t20240506_5180368.shtml",
        ),
        (
            "increase",
            "20240517",
            "首套、二套商业房贷最低首付下限调整到 15%、25%，各地可以因城施策。",
            "https://app.www.gov.cn/govdata/gov/202405/17/515084/article.html",
        ),
        (
            "funding",
            "20240518",
            "吹风会说明拟设 3000 亿元保障性住房再贷款，收购存量商品房有条件。",
            "https://www.mee.gov.cn/zcwj/zclcfh/202405/t20240518_1073562.shtml",
        ),
        (
            "local",
            "20240527",
            "上海调整购房条件和住房信贷等措施，需区分地方政策与全国结果。",
            "https://www.shanghai.gov.cn/nw12344/20240527/e489e9cb4bde42759ce5c4f6697e979f.html",
        ),
        (
            "review",
            "20240617",
            "1 至 5 月开发投资同比下降 10.1%，5 月末待售面积同比增加 15.8%。累计窗口大多在新政前。",
            "https://www.stats.gov.cn/sj/zxfb/202406/t20240617_1954711.html",
        ),
    ),
)
TRAVEL = Case(
    "服务消费与旅游",
    "801210.SI",
    "20240722",
    "20240923",
    ("801200.SI", "801120.SI"),
    "20240719",
    "20240630",
    2860130598.39,
    "https://pdf.dfcfw.com/pdf/H2_AN202407181638055873_1.pdf",
    "季报指数投资中交通运输、仓储和邮政业占净资产 32.49%，住宿和餐饮业占 17.45%。仅作错配对照。",
    (
        (
            "context",
            "20240726",
            "上半年国内出游人次同比增长 14.3%，游客总花费增长 19.0%，是文件出台前的基数。",
            "https://zwgk.mct.gov.cn/zfxxgkml/tjxx/202407/t20240726_954368.html",
        ),
        (
            "increase",
            "20240803",
            "国务院意见覆盖旅游、文娱等多类服务消费，还需核实具体增量和受益环节。",
            "https://www.sport.gov.cn/gdnps/files/c28046702/28047750.pdf",
        ),
        (
            "traffic",
            "20240906",
            "暑运民航旅客运输量同比增长 12.3%。客流、票价和航司利润需分别核实。",
            "https://www.caac.gov.cn/PHONE/XWZX/MHYW/202409/t20240906_225296.html",
        ),
        (
            "review",
            "20240918",
            "中秋出游人次和总花费较 2019 年同期分别增加 6.3%、8.0%。比较期不同，不能与上半年同比直接拼接。",
            "https://www.mct.gov.cn/wlbphone/wlbydd/xxfb/jiaodianxinwen/202409/t20240918_955318.html",
        ),
    ),
)
# Added only after the first ranked record was sealed. No information trigger.
SELECTED = Case(
    "换期入选 · 计算机",
    "801750.SI",
    "20250205",
    "20250331",
    ("801080.SI", "801770.SI"),
    "20250122",
    "20241231",
    1015925731.93,
    "https://www.sse.com.cn/disclosure/fund/announcement/c/new/2025-01-22/512720_20250122_MUW9.pdf",
    "季报指数投资中信息传输、软件和信息技术服务业占净资产 55.90%，制造业占 37.25%。不据此估算特定模型的收入弹性。",
    (
        (
            "context",
            "20250120",
            "入选后回查。DeepSeek 发布 R1，仅作竞争解释，未参与行业筛选。",
            "https://api-docs.deepseek.com/zh-cn/news/news250120",
        ),
        (
            "context",
            "20250205",
            "入选后回查。新华社报道国家超算互联网平台上线系列模型，部署不等于收入兑现。",
            "https://www.teda.gov.cn/contents/19/81605.html",
        ),
    ),
)
CASES = {"housing": HOUSING, "travel": TRAVEL, "selected": SELECTED}
