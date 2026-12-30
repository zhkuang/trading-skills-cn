"""Dated policy evidence. 'increase' is the registered observation anchor only."""

from .phase2_cases import Case

SWAP = Case(
    "证券公司与互换便利",
    "801790.SI",
    "20241008",
    "20241231",
    ("801780.SI", "801180.SI"),
    "20240830",
    "20240630",
    29973665826.21,
    "https://www.sse.com.cn/disclosure/fund/announcement/c/new/2024-08-30/512880_20240830_C09H.pdf",
    "中报指数投资中的金融业占净资产 99.92%。只观察券商，不能代表非银全行业，也不能由持仓推出实际操作额度。",
    (
        (
            "preview",
            "20240924",
            "政策预告。提出互换便利及首期规模，实际使用和收益仍待核。",
            "https://www.csrc.gov.cn/csrc/c106311/c7508374/content.shtml",
        ),
        (
            "increase",
            "20241010",
            "开始接受申报。工具和质押品范围明确，5000 亿元首期规模已有预告，不能再算一遍。",
            "https://www.hunan.gov.cn/zqt/zcsd/202410/t20241010_33471459.html",
        ),
        (
            "launch",
            "20241018",
            "操作启动。明确流程和交易权责，是否使用与实际融资成本待核。",
            "https://www.csrc.gov.cn/csrc/c100028/c7513113/content.shtml",
        ),
        (
            "eligible",
            "20241018",
            "证监会公布首批 20 家证券、基金公司。获准操作不等于已用额度。",
            "https://www.csrc.gov.cn/csrc/c100028/c7513142/content.shtml",
        ),
        (
            "usage",
            "20241021",
            "首笔操作金额 500 亿元，验证工具已使用。尚不清楚单家用量和盈利变化。",
            "https://www.news.cn/20241021/5b1a93cd38484ccb85c43f14618126da/c.html",
        ),
    ),
)
DEBT = Case(
    "隐债置换与工程回款",
    "801720.SI",
    "20241008",
    "20241231",
    ("801710.SI", "801780.SI"),
    "20240831",
    "20240630",
    618647531.75,
    "https://www.sse.com.cn/disclosure/fund/announcement/c/new/2024-08-31/516950_20240831_V4YX.pdf",
    "中报指数投资中的建筑业占净资产 67.21%。没有持仓应收款与具体置换项目的映射，跳过参与，仅作价格对照。",
    (
        (
            "preview",
            "20241012",
            "提出一次性增加较大规模债务限额以置换存量隐性债务。具体额度仍待法定程序。",
            "https://www.mof.gov.cn/zhengwuxinxi/caizhengxinwen/202410/t20241012_3945410.htm",
        ),
        (
            "increase",
            "20241108",
            "全国人大常委会批准增加 6 万亿元地方债务限额置换存量隐性债务。明确债务安排，未增加等额工程订单。",
            "https://www.news.cn/20241108/97bf62b28b7240c6a9ff527d5ff5a657/c.html",
        ),
        (
            "details",
            "20241109",
            "财政部实录解释分年安排和专项债化债资源。与 11 月 8 日为同一场发布会，不重复计数。",
            "https://www.mof.gov.cn/zhengwuxinxi/caizhengxinwen/202411/t20241109_3947230.htm",
        ),
        (
            "issue",
            "20241211",
            "河南省财政厅披露当地当年置换限额已全部发行完毕。发行、支付、企业回款须分别确认。",
            "https://czj.pds.gov.cn/contents/12685/729129.html",
        ),
    ),
)
CASES = {"swap": SWAP, "debt": DEBT}
# A conservative manual cross-check of four explicitly named June holdings.
DIRECT = ("600030.SH", "601688.SH", "601211.SH", "600999.SH")
RECHECK = {
    "swap": "重评时核实参与机构实际用量、融资成本和券商业绩。若只见市场普涨，降低政策独立贡献的判断。",
    "debt": "待上市公司披露地方项目收款、账龄与经营现金流后复核。只有发债消息时继续跳过。",
}
