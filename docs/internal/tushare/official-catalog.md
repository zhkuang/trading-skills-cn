# Tushare 接口速查

2026-12-30 核对。点击名称进入官方说明。参数后 * 表示必填，† 表示同页补充用法，空缺用 — 标识。组合接口涉及个人账户，保存及删除会改变账户数据。详见[范围与限制](catalog-notes.md)和[机器可读目录](official-catalog.json)。

## 股票数据/基础数据

| 接口及来源 | 用途 | 输入参数 | 权限 | 每次行数 | 调用频次 |
| --- | --- | --- | --- | ---: | --- |
| [stock_basic](https://tushare.pro/document/2?doc_id=25) | 股票列表 | `ts_code`、`name`、`market`、`list_status`、`exchange`、`is_hs` | 2000 积分 | 6000 | 50/分 |
| [stk_premarket](https://tushare.pro/document/2?doc_id=329) | 每日股本（盘前） | `ts_code`、`trade_date`、`start_date`、`end_date` | 单独开通 · 盘前股本 | 8000 | — |
| [trade_cal](https://tushare.pro/document/2?doc_id=26) | 交易日历 | `exchange`、`start_date`、`end_date`、`is_open` | 2000 积分 | — | — |
| [stock_st](https://tushare.pro/document/2?doc_id=397) | ST股票列表 | `ts_code`、`trade_date`、`start_date`、`end_date` | 3000 积分 | 1000 | — |
| [st](https://tushare.pro/document/2?doc_id=423) | ST风险警示板股票 | `ts_code`、`pub_date`、`imp_date` | 6000 积分 | 1000 | — |
| [stock_hsgt](https://tushare.pro/document/2?doc_id=398) | 沪深港通股票列表 | `ts_code`、`trade_date`、`type`\*、`start_date`、`end_date` | 3000 积分 | 2000 | — |
| [namechange](https://tushare.pro/document/2?doc_id=100) | 股票曾用名 | `ts_code`、`start_date`、`end_date` | — | — | — |
| [stock_company](https://tushare.pro/document/2?doc_id=112) | 上市公司基本信息 | `ts_code`、`exchange` | 120 积分 | 4500 | — |
| [stk_managers](https://tushare.pro/document/2?doc_id=193) | 上市公司管理层 | `ts_code`、`ann_date`、`start_date`、`end_date` | 2000 积分 | — | — |
| [stk_rewards](https://tushare.pro/document/2?doc_id=194) | 管理层薪酬和持股 | `ts_code`\*、`end_date` | 2000 积分 | — | — |
| [bse_mapping](https://tushare.pro/document/2?doc_id=375) | 北交所新旧代码对照 | `o_code`、`n_code` | 2000 积分 | 1000 | — |
| [new_share](https://tushare.pro/document/2?doc_id=123) | IPO新股上市 | `start_date`、`end_date` | 120 积分 | 2000 | — |
| [bak_basic](https://tushare.pro/document/2?doc_id=262) | 股票历史列表 | `trade_date`、`ts_code` | 5000 积分 | 7000 | — |

## 股票数据/行情数据

| 接口及来源 | 用途 | 输入参数 | 权限 | 每次行数 | 调用频次 |
| --- | --- | --- | --- | ---: | --- |
| [daily](https://tushare.pro/document/2?doc_id=27) | 历史日线 | `ts_code`、`trade_date`、`start_date`、`end_date` | 120 积分试用，5000 积分基础档 | 6000 | 120 分试用 50/分，5000 分 500/分 |
| [rt_k](https://tushare.pro/document/2?doc_id=372) | 实时日线 | `ts_code`\* | 单独开通 · A股日线RT | 6000 | — |
| [stk_mins](https://tushare.pro/document/2?doc_id=370) | 历史分钟 | `ts_code`\*、`freq`\*、`start_date`、`end_date` | 单独开通 · A股历史分钟 | 8000 | 500/分，滚动 24 小时 300000 次 |
| [rt_min](https://tushare.pro/document/2?doc_id=374) | 实时分钟 | `freq`\*、`ts_code`\* | 单独开通 · A股分钟RT | 1000 | — |
| [rt_min_daily](https://tushare.pro/document/2?doc_id=457) | A股实时分钟-日累计 | `freq`\*、`ts_code`\* | 单独开通 · A股分钟RT | — | — |
| [weekly](https://tushare.pro/document/2?doc_id=144) | 周线行情 | `ts_code`、`trade_date`、`start_date`、`end_date` | 2000 积分 | 6000 | — |
| [monthly](https://tushare.pro/document/2?doc_id=145) | 月线行情 | `ts_code`、`trade_date`、`start_date`、`end_date` | 2000 积分 | 4500 | — |
| [pro_bar](https://tushare.pro/document/2?doc_id=146) | 复权行情 | `ts_code`\*、`start_date`、`end_date`、`asset`\*、`adj`、`freq`\*、`ma` | 按底层数据分别授权 | — | — |
| [stk_weekly_monthly](https://tushare.pro/document/2?doc_id=336) | 周/月线行情(每日更新) | `ts_code`、`trade_date`、`start_date`、`end_date`、`freq`\* | 2000 积分 | 6000 | — |
| [stk_week_month_adj](https://tushare.pro/document/2?doc_id=365) | 周/月线复权行情(每日更新) | `ts_code`、`trade_date`、`start_date`、`end_date`、`freq`\* | 2000 积分 | 6000 | — |
| [adj_factor](https://tushare.pro/document/2?doc_id=28) | 复权因子 | `ts_code`、`trade_date`、`start_date`、`end_date` | 2000 积分 | — | — |
| [daily_basic](https://tushare.pro/document/2?doc_id=32) | 每日指标 | `ts_code`\*、`trade_date`、`start_date`、`end_date` | 2000 积分 | 6000 | — |
| [pro_bar](https://tushare.pro/document/2?doc_id=109) | 通用行情接口 | `ts_code`\*、`start_date`、`end_date`、`asset`、`adj`、`freq`、`ma`、`factors`、`adjfactor` | 按底层数据分别授权 | — | 分钟试用 600 分 2 次，页面未写周期 |
| [stk_limit](https://tushare.pro/document/2?doc_id=183) | 每日涨跌停价格 | `ts_code`、`trade_date`、`start_date`、`end_date` | 2000 积分 | 5800 | — |
| [suspend_d](https://tushare.pro/document/2?doc_id=214) | 每日停复牌信息 | `ts_code`、`trade_date`、`start_date`、`end_date`、`suspend_type` | 2000 积分 | 5000 | — |
| [hsgt_top10](https://tushare.pro/document/2?doc_id=48) | 沪深股通十大成交股 | `ts_code`、`trade_date`、`start_date`、`end_date`、`market_type` | — | — | — |
| [bak_daily](https://tushare.pro/document/2?doc_id=255) | 备用行情 | `ts_code`、`trade_date`、`start_date`、`end_date`、`offset`、`limit` | 5000 积分 | 7000 | — |

## 股票数据/财务数据

| 接口及来源 | 用途 | 输入参数 | 权限 | 每次行数 | 调用频次 |
| --- | --- | --- | --- | ---: | --- |
| [income](https://tushare.pro/document/2?doc_id=33) | 利润表 | `ts_code`\*、`ann_date`、`f_ann_date`、`start_date`、`end_date`、`period`、`report_type`、`comp_type` | 2000 积分 | — | — |
| [balancesheet](https://tushare.pro/document/2?doc_id=36) | 资产负债表 | `ts_code`\*、`ann_date`、`start_date`、`end_date`、`period`、`report_type`、`comp_type` | 2000 积分 | — | — |
| [cashflow](https://tushare.pro/document/2?doc_id=44) | 现金流量表 | `ts_code`\*、`ann_date`、`f_ann_date`、`start_date`、`end_date`、`period`、`report_type`、`comp_type`、`is_calc` | 2000 积分 | — | — |
| [forecast](https://tushare.pro/document/2?doc_id=45) | 业绩预告 | `ts_code`、`ann_date`、`start_date`、`end_date`、`period`、`type` | 2000 积分 | 3500 | — |
| [express](https://tushare.pro/document/2?doc_id=46) | 业绩快报 | `ts_code`\*、`ann_date`、`start_date`、`end_date`、`period` | 2000 积分 | — | — |
| [dividend](https://tushare.pro/document/2?doc_id=103) | 分红送股数据 | `ts_code`、`ann_date`、`record_date`、`ex_date`、`imp_ann_date`、`div_proc` | 2000 积分 | 2000 | — |
| [fina_indicator](https://tushare.pro/document/2?doc_id=79) | 财务指标数据 | `ts_code`\*、`ann_date`、`start_date`、`end_date`、`period` | 2000 积分 | 100 | — |
| [fina_audit](https://tushare.pro/document/2?doc_id=80) | 财务审计意见 | `ts_code`\*、`ann_date`、`start_date`、`end_date`、`period` | 2000 积分 | — | — |
| [fina_mainbz](https://tushare.pro/document/2?doc_id=81) | 主营业务构成 | `ts_code`\*、`period`、`type`、`start_date`、`end_date` | 2000 积分 | 100 | — |
| [disclosure_date](https://tushare.pro/document/2?doc_id=162) | 财报披露日期表 | `ts_code`、`end_date`、`pre_date`、`ann_date`、`actual_date` | 2000 积分 | 6000 | — |
| [income_vip](https://tushare.pro/document/2?doc_id=33)† | 利润表（按季度批量） | `ts_code`、`ann_date`、`f_ann_date`、`start_date`、`end_date`、`period`\*、`report_type`、`comp_type` | 5000 积分 | — | — |
| [balancesheet_vip](https://tushare.pro/document/2?doc_id=36)† | 资产负债表（按季度批量） | `ts_code`、`ann_date`、`start_date`、`end_date`、`period`\*、`report_type`、`comp_type` | 5000 积分 | — | — |
| [cashflow_vip](https://tushare.pro/document/2?doc_id=44)† | 现金流量表（按季度批量） | `ts_code`、`ann_date`、`f_ann_date`、`start_date`、`end_date`、`period`\*、`report_type`、`comp_type`、`is_calc` | 5000 积分 | — | — |
| [forecast_vip](https://tushare.pro/document/2?doc_id=45)† | 业绩预告（按季度批量） | `ts_code`、`ann_date`、`start_date`、`end_date`、`period`\*、`type` | 5000 积分 | — | — |
| [express_vip](https://tushare.pro/document/2?doc_id=46)† | 业绩快报（按季度批量） | `ts_code`、`ann_date`、`start_date`、`end_date`、`period`\* | 5000 积分 | — | — |
| [fina_indicator_vip](https://tushare.pro/document/2?doc_id=79)† | 财务指标数据（按季度批量） | `ts_code`、`ann_date`、`start_date`、`end_date`、`period`\* | 5000 积分 | — | — |
| [fina_mainbz_vip](https://tushare.pro/document/2?doc_id=81)† | 主营业务构成（按季度批量） | `ts_code`、`period`\*、`type`、`start_date`、`end_date` | 5000 积分 | — | — |

## 股票数据/参考数据

| 接口及来源 | 用途 | 输入参数 | 权限 | 每次行数 | 调用频次 |
| --- | --- | --- | --- | ---: | --- |
| [stk_shock](https://tushare.pro/document/2?doc_id=451) | 个股异常波动 | `ts_code`、`trade_date`、`start_date`、`end_date` | 6000 积分 | 1000 | — |
| [stk_high_shock](https://tushare.pro/document/2?doc_id=452) | 个股严重异常波动 | `ts_code`、`trade_date`、`start_date`、`end_date` | 6000 积分 | 1000 | — |
| [stk_alert](https://tushare.pro/document/2?doc_id=453) | 交易所重点提示证券 | `ts_code`、`trade_date`、`start_date`、`end_date` | 6000 积分 | 1000 | — |
| [fgn_hold](https://tushare.pro/document/2?doc_id=559) | 境外投资者持股信息 | `ts_code`、`trade_date`、`start_date`、`end_date`、`exchange` | 6000 积分 | 3000 | — |
| [tender_offer](https://tushare.pro/document/2?doc_id=560) | 上市公司要约收购 | `ts_code`、`exchange`、`trade_date`、`start_date`、`end_date` | 6000 积分 | 3000 | — |
| [top10_holders](https://tushare.pro/document/2?doc_id=61) | 前十大股东 | `ts_code`\*、`period`、`ann_date`、`start_date`、`end_date` | 2000 积分 | — | — |
| [top10_floatholders](https://tushare.pro/document/2?doc_id=62) | 前十大流通股东 | `ts_code`\*、`period`、`ann_date`、`start_date`、`end_date` | 2000 积分 | — | — |
| [pledge_stat](https://tushare.pro/document/2?doc_id=110) | 股权质押统计数据 | `ts_code`、`end_date` | 2000 积分 | 1000 | — |
| [pledge_detail](https://tushare.pro/document/2?doc_id=111) | 股权质押明细数据 | `ts_code`、`ann_date`、`start_date`、`end_date` | 2000 积分 | 1000 | — |
| [repurchase](https://tushare.pro/document/2?doc_id=124) | 股票回购 | `ann_date`、`start_date`、`end_date` | 2000 积分 | — | — |
| [share_float](https://tushare.pro/document/2?doc_id=160) | 限售股解禁 | `ts_code`\*、`ann_date`、`float_date`、`start_date`、`end_date` | 120 积分 | 10000 | — |
| [block_trade](https://tushare.pro/document/2?doc_id=161) | 大宗交易 | `ts_code`、`trade_date`、`start_date`、`end_date` | 2000 积分 | 1000 | — |
| [stk_account](https://tushare.pro/document/2?doc_id=164) | 股票开户数据（停） | `date`、`start_date`、`end_date` | 600 积分 | — | — |
| [stk_holdernumber](https://tushare.pro/document/2?doc_id=166) | 股东人数 | `ts_code`、`ann_date`、`enddate`、`start_date`、`end_date` | 2000 积分 | 3000 | 基础积分 200/分，5000 分以上可提高 |
| [stk_holdertrade](https://tushare.pro/document/2?doc_id=175) | 股东增减持 | `ts_code`、`ann_date`、`start_date`、`end_date`、`trade_type`、`holder_type` | 2000 积分 | 3000 | — |
| [stk_seasoned](https://tushare.pro/document/2?doc_id=494) | 股票增发 | `ts_code`、`ann_date`、`start_date`、`end_date` | 2000 积分 | 3000 | — |

## 股票数据/特色数据

| 接口及来源 | 用途 | 输入参数 | 权限 | 每次行数 | 调用频次 |
| --- | --- | --- | --- | ---: | --- |
| [report_rc](https://tushare.pro/document/2?doc_id=292) | 券商盈利预测数据 | `ts_code`、`report_date`、`start_date`、`end_date` | 2000 积分试用，8000 积分正式 | 3000 | 2000 分试用 10/日，8000 分 100000/日，10000 分以上不限总量 |
| [cyq_perf](https://tushare.pro/document/2?doc_id=293) | 每日筹码及胜率 | `ts_code`\*、`trade_date`、`start_date`、`end_date` | 5000 积分 | 6000 | 5000 分 20000/日，10000 分 200000/日，15000 分不限日总量 |
| [cyq_chips](https://tushare.pro/document/2?doc_id=294) | 每日筹码分布 | `ts_code`\*、`trade_date`、`start_date`、`end_date` | 5000 积分 | 6000 | 5000 分 200/分、20000/日，10000 分 200000/日，15000 分不限日总量 |
| [stk_auction_o](https://tushare.pro/document/2?doc_id=353) | 股票开盘集合竞价数据 | `ts_code`、`trade_date`、`start_date`、`end_date` | 单独开通 · 集合竞价成交 | 10000 | — |
| [stk_auction_c](https://tushare.pro/document/2?doc_id=354) | 股票收盘集合竞价数据 | `ts_code`、`trade_date`、`start_date`、`end_date` | 单独开通 · 集合竞价成交 | 10000 | — |
| [stk_nineturn](https://tushare.pro/document/2?doc_id=364) | 神奇九转指标 | `ts_code`、`trade_date`、`freq`、`start_date`、`end_date` | 6000 积分 | 10000 | — |
| [stk_ah_comparison](https://tushare.pro/document/2?doc_id=399) | AH股比价 | `hk_code`、`ts_code`、`trade_date`、`start_date`、`end_date` | 5000 积分 | 1000 | — |
| [stk_surv](https://tushare.pro/document/2?doc_id=275) | 机构调研数据 | `ts_code`、`trade_date`、`start_date`、`end_date` | 5000 积分 | 400 | — |
| [broker_recommend](https://tushare.pro/document/2?doc_id=267) | 券商月度金股 | `month`\* | 6000 积分 | 1000 | — |

## 股票数据/两融及转融通

| 接口及来源 | 用途 | 输入参数 | 权限 | 每次行数 | 调用频次 |
| --- | --- | --- | --- | ---: | --- |
| [margin](https://tushare.pro/document/2?doc_id=58) | 融资融券交易汇总 | `trade_date`、`start_date`、`end_date`、`exchange_id` | 2000 积分 | 4000 | — |
| [margin_detail](https://tushare.pro/document/2?doc_id=59) | 融资融券交易明细 | `trade_date`、`ts_code`、`start_date`、`end_date` | 2000 积分 | 6000 | — |
| [margin_secs](https://tushare.pro/document/2?doc_id=326) | 融资融券标的（盘前） | `ts_code`、`trade_date`、`exchange`、`start_date`、`end_date` | 2000 积分 | 6000 | — |
| [slb_sec](https://tushare.pro/document/2?doc_id=332) | 转融券交易汇总(停） | `trade_date`、`ts_code`、`start_date`、`end_date` | 2000 积分 | 5000 | 2000 分 200/分，5000 分 500/分 |
| [slb_len](https://tushare.pro/document/2?doc_id=331) | 转融资交易汇总 | `trade_date`、`start_date`、`end_date` | 2000 积分 | 5000 | 2000 分 200/分，5000 分 500/分 |
| [slb_sec_detail](https://tushare.pro/document/2?doc_id=333) | 转融券交易明细(停） | `trade_date`、`ts_code`、`start_date`、`end_date` | 2000 积分 | 5000 | 2000 分 200/分，5000 分 500/分 |
| [slb_len_mm](https://tushare.pro/document/2?doc_id=334) | 做市借券交易汇总(停） | `trade_date`、`ts_code`、`start_date`、`end_date` | 2000 积分 | 5000 | 2000 分 200/分，5000 分 500/分 |
| [margin_mkt_d](https://tushare.pro/document/2?doc_id=539) | 融资融券市场每日统计 | `trade_date`、`start_date`、`end_date` | 6000 积分 | 4000 | — |
| [margin_mkt_m](https://tushare.pro/document/2?doc_id=540) | 融资融券市场月度统计 | `month`、`start_month`、`end_month` | 6000 积分 | — | — |
| [margin_coll](https://tushare.pro/document/2?doc_id=541) | 融资融券担保券统计 | `trade_date`、`ts_code`\*、`start_date`、`end_date` | 6000 积分 | 6000 | — |

## 股票数据/资金流向数据

| 接口及来源 | 用途 | 输入参数 | 权限 | 每次行数 | 调用频次 |
| --- | --- | --- | --- | ---: | --- |
| [moneyflow](https://tushare.pro/document/2?doc_id=170) | 个股资金流向 | `ts_code`、`trade_date`、`start_date`、`end_date` | 2000 积分 | 6000 | — |
| [moneyflow_ths](https://tushare.pro/document/2?doc_id=348) | 个股资金流向（THS） | `ts_code`、`trade_date`、`start_date`、`end_date` | 6000 积分 | 6000 | — |
| [moneyflow_dc](https://tushare.pro/document/2?doc_id=349) | 个股资金流向（DC） | `ts_code`、`trade_date`、`start_date`、`end_date` | 5000 积分 | 6000 | — |
| [moneyflow_cnt_ths](https://tushare.pro/document/2?doc_id=371) | 板块资金流向（THS) | `ts_code`、`trade_date`、`start_date`、`end_date` | 6000 积分 | 5000 | — |
| [moneyflow_ind_ths](https://tushare.pro/document/2?doc_id=343) | 行业资金流向（THS） | `ts_code`、`trade_date`、`start_date`、`end_date` | 6000 积分 | 5000 | — |
| [moneyflow_ind_dc](https://tushare.pro/document/2?doc_id=344) | 板块资金流向（DC） | `ts_code`、`trade_date`、`start_date`、`end_date`、`content_type` | 6000 积分 | 5000 | — |
| [moneyflow_mkt_dc](https://tushare.pro/document/2?doc_id=345) | 大盘资金流向（DC） | `trade_date`、`start_date`、`end_date` | 120 积分试用，6000 积分正式 | 3000 | — |

## 股票数据/打板专题数据

| 接口及来源 | 用途 | 输入参数 | 权限 | 每次行数 | 调用频次 |
| --- | --- | --- | --- | ---: | --- |
| [ts_index](https://tushare.pro/document/2?doc_id=555) | TS概念板块分类 | `ts_code`、`trade_date`、`start_date`、`end_date` | 6000 积分 | 3000 | — |
| [ts_member](https://tushare.pro/document/2?doc_id=557) | TS概念板块成分 | `ts_code`、`con_code`、`trade_date`、`start_date`、`end_date` | 6000 积分 | 6000 | — |
| [ts_daily](https://tushare.pro/document/2?doc_id=556) | TS概念板块行情 | `ts_code`、`trade_date`、`start_date`、`end_date` | 6000 积分 | 3000 | — |
| [top_list](https://tushare.pro/document/2?doc_id=106) | 龙虎榜每日统计单 | `trade_date`\*、`ts_code` | 2000 积分 | 10000 | — |
| [top_inst](https://tushare.pro/document/2?doc_id=107) | 龙虎榜机构交易单 | `trade_date`\*、`ts_code` | 5000 积分 | 10000 | — |
| [limit_list_ths](https://tushare.pro/document/2?doc_id=355) | THS涨跌停榜单 | `trade_date`、`ts_code`、`limit_type`、`market`、`start_date`、`end_date` | 8000 积分 | 4000 | 8000 分以上 500/分，不限日总量 |
| [limit_list_d](https://tushare.pro/document/2?doc_id=298) | 涨跌停和炸板数据 | `trade_date`、`ts_code`、`limit_type`、`exchange`、`start_date`、`end_date` | 5000 积分 | 2500 | 5000 分 200/分、10000/日，8000 分以上 500/分、不限日总量 |
| [limit_step](https://tushare.pro/document/2?doc_id=356) | 涨停股票连板天梯 | `trade_date`、`ts_code`、`start_date`、`end_date`、`nums` | 8000 积分 | 2000 | 8000 分以上 500/分，不限日总量 |
| [limit_cpt_list](https://tushare.pro/document/2?doc_id=357) | 涨停最强板块统计 | `trade_date`、`ts_code`、`start_date`、`end_date` | 8000 积分 | 2000 | 8000 分以上 500/分，不限日总量 |
| [ths_index](https://tushare.pro/document/2?doc_id=259) | THS概念板块分类 | `ts_code`、`exchange`、`type` | 6000 积分 | 5000 | — |
| [ths_daily](https://tushare.pro/document/2?doc_id=260) | THS概念板块行情 | `ts_code`、`trade_date`、`start_date`、`end_date` | 6000 积分 | 3000 | — |
| [ths_member](https://tushare.pro/document/2?doc_id=261) | THS概念板块成分 | `ts_code`、`con_code`、`trade_date`、`start_date`、`end_date` | 6000 积分 | — | 6000 分 200/分 |
| [dc_index](https://tushare.pro/document/2?doc_id=362) | DC概念板块分类 | `ts_code`、`name`、`trade_date`、`start_date`、`end_date`、`idx_type`\* | 6000 积分 | 5000 | — |
| [dc_member](https://tushare.pro/document/2?doc_id=363) | DC概念板块成分 | `ts_code`、`con_code`、`trade_date`、`start_date`、`end_date` | 6000 积分 | 8000 | — |
| [dc_daily](https://tushare.pro/document/2?doc_id=382) | DC概念板块行情 | `ts_code`、`trade_date`、`start_date`、`end_date`、`idx_type` | 6000 积分 | 2000 | — |
| [stk_auction](https://tushare.pro/document/2?doc_id=369) | 开盘竞价成交（当日） | `ts_code`、`trade_date`、`start_date`、`end_date` | 单独开通 · 集合竞价成交 | 8000 | — |
| [hm_list](https://tushare.pro/document/2?doc_id=311) | 市场游资最全名录 | `name` | 5000 积分 | 1000 | — |
| [hm_detail](https://tushare.pro/document/2?doc_id=312) | 游资交易每日明细 | `trade_date`、`ts_code`、`hm_name`、`start_date`、`end_date` | 10000 积分 | 2000 | — |
| [ths_hot](https://tushare.pro/document/2?doc_id=320) | THS热榜 | `trade_date`、`ts_code`、`market`、`is_new` | 6000 积分 | 2000 | — |
| [dc_hot](https://tushare.pro/document/2?doc_id=321) | DC热榜 | `trade_date`、`ts_code`、`market`、`hot_type`、`is_new` | 8000 积分 | 2000 | — |
| [tdx_index](https://tushare.pro/document/2?doc_id=376) | TDX概念板块分类 | `ts_code`、`trade_date`、`idx_type` | 6000 积分 | 1000 | — |
| [tdx_member](https://tushare.pro/document/2?doc_id=377) | TDX概念板块成分 | `ts_code`、`con_code`、`trade_date`、`start_date`、`end_date` | 6000 积分 | 3000 | — |
| [tdx_daily](https://tushare.pro/document/2?doc_id=378) | TDX概念板块行情 | `ts_code`、`trade_date`、`start_date`、`end_date` | 6000 积分 | 3000 | — |
| [kpl_list](https://tushare.pro/document/2?doc_id=347) | 榜单数据（KP） | `ts_code`、`trade_date`、`tag`、`start_date`、`end_date` | 5000 积分 | 8000 | 5000 分 200/分、10000/日，8000 分以上 500/分、不限日总量 |
| [kpl_concept_cons](https://tushare.pro/document/2?doc_id=351) | 题材成分（KP） | `trade_date`、`ts_code`、`con_code` | 5000 积分 | 3000 | — |
| [kpl_member](https://tushare.pro/document/2?doc_id=561) | 概念成分（KP） | `ts_code`、`con_code`、`trade_date`、`start_date`、`end_date` | 6000 积分 | 3000 | — |

## ETF专题

| 接口及来源 | 用途 | 输入参数 | 权限 | 每次行数 | 调用频次 |
| --- | --- | --- | --- | ---: | --- |
| [etf_basic](https://tushare.pro/document/2?doc_id=385) | ETF基本信息 | `ts_code`、`index_code`、`list_date`、`list_status`、`exchange`、`mgr` | 5000 积分 | 5000 | 8000 分 500/分 |
| [etf_index](https://tushare.pro/document/2?doc_id=386) | ETF跟踪指数 | `ts_code`、`pub_date`、`base_date` | 8000 积分 | 5000 | — |
| [rt_etf_min](https://tushare.pro/document/2?doc_id=416) | ETF实时分钟 | `freq`\*、`ts_code`\* | 单独开通 · ETF分钟RT | 1000 | — |
| [rt_etf_min_daily](https://tushare.pro/document/2?doc_id=470) | ETF实时分钟-日累计 | `freq`\*、`ts_code`\* | 单独开通 · ETF分钟RT | 1000 | — |
| [etf_mins](https://tushare.pro/document/2?doc_id=387) | ETF历史分钟 | `ts_code`\*、`freq`\*、`start_date`、`end_date` | 单独开通 · ETF历史分钟 | 8000 | — |
| [rt_etf_k](https://tushare.pro/document/2?doc_id=400) | ETF实时日线 | `ts_code`\* | 单独开通 · ETF日线RT | — | — |
| [fund_daily](https://tushare.pro/document/2?doc_id=127) | ETF日线行情 | `ts_code`、`trade_date`、`start_date`、`end_date` | 5000 积分 | 5000 | — |
| [etf_auction](https://tushare.pro/document/2?doc_id=493) | ETF当日集合竞价 | `ts_code`、`trade_date`、`start_date`、`end_date` | 单独开通 · 集合竞价成交 | 3000 | — |
| [fund_adj](https://tushare.pro/document/2?doc_id=199) | ETF复权因子 | `ts_code`、`trade_date`、`start_date`、`end_date`、`offset`、`limit` | 2000 积分 | 2000 | — |
| [etf_limit](https://tushare.pro/document/2?doc_id=491) | ETF每日涨跌停价格 | `ts_code`、`trade_date`、`start_date`、`end_date` | 2000 积分 | 3000 | — |
| [fund_factor_pro](https://tushare.pro/document/2?doc_id=359) | 技术面因子(专业版) | `ts_code`、`start_date`、`end_date`、`trade_date` | 5000 积分 | 8000 | 5000 分 30/分，8000 分以上 500/分 |
| [etf_share_size](https://tushare.pro/document/2?doc_id=408) | ETF份额规模 | `ts_code`、`trade_date`、`start_date`、`end_date`、`exchange` | 8000 积分 | 5000 | — |
| [rt_etf_sz_iopv](https://tushare.pro/document/2?doc_id=454) | ETF实时参考 | `ts_code` | 单独开通 · 深市IOPV和申赎 | 5000 | — |
| [etf_sh_cons](https://tushare.pro/document/2?doc_id=471) | 每日篮子组合(沪市PCF） | `ts_code`、`trade_date`、`con_code`、`start_date`、`end_date` | 8000 积分 | 3000 | — |
| [etf_sz_cons](https://tushare.pro/document/2?doc_id=472) | 每日篮子组合(深市PCF） | `ts_code`、`trade_date`、`con_code`、`start_date`、`end_date` | 8000 积分 | 3000 | — |
| [etf_bs_sh_detail](https://tushare.pro/document/2?doc_id=535) | ETF申赎清单明细(沪市) | `trade_date`、`ts_code`、`start_date`、`end_date` | 8000 积分 | 5000 | — |
| [etf_bs_sz_detail](https://tushare.pro/document/2?doc_id=536) | ETF申赎清单明细(深市) | `trade_date`、`ts_code`、`start_date`、`end_date` | 8000 积分 | 5000 | — |

## 指数专题

| 接口及来源 | 用途 | 输入参数 | 权限 | 每次行数 | 调用频次 |
| --- | --- | --- | --- | ---: | --- |
| [index_basic](https://tushare.pro/document/2?doc_id=94) | 指数基本信息 | `ts_code`、`symbol`、`name`、`market`、`publisher`、`category` | 2000 积分 | 8000 | — |
| [index_daily](https://tushare.pro/document/2?doc_id=95) | 指数日线行情 | `ts_code`\*、`trade_date`、`start_date`、`end_date` | 2000 积分 | — | — |
| [rt_idx_k](https://tushare.pro/document/2?doc_id=403) | 指数实时日线 | `ts_code`\* | 单独开通 · 指数日线RT | — | — |
| [rt_idx_min](https://tushare.pro/document/2?doc_id=420) | 指数实时分钟 | `freq`\*、`ts_code`\* | 单独开通 · 指数分钟RT | 1000 | — |
| [index_weekly](https://tushare.pro/document/2?doc_id=171) | 指数周线行情 | `ts_code`、`trade_date`、`start_date`、`end_date` | 600 积分 | 1000 | — |
| [idx_mins](https://tushare.pro/document/2?doc_id=419) | 指数历史分钟 | `ts_code`\*、`freq`\*、`start_date`、`end_date` | 单独开通 · 指数历史分钟 | 8000 | — |
| [index_monthly](https://tushare.pro/document/2?doc_id=172) | 指数月线行情 | `ts_code`、`trade_date`、`start_date`、`end_date` | 600 积分 | 1000 | — |
| [index_weight](https://tushare.pro/document/2?doc_id=96) | 指数成分和权重 | `index_code`\*、`trade_date`、`start_date`、`end_date` | 2000 积分 | — | — |
| [index_dailybasic](https://tushare.pro/document/2?doc_id=128) | 大盘指数每日指标 | `trade_date`、`ts_code`、`start_date`、`end_date` | 2000 积分 | — | — |
| [index_classify](https://tushare.pro/document/2?doc_id=181) | 申万行业分类 | `index_code`、`level`、`parent_code`、`src` | 2000 积分 | — | — |
| [index_member_all](https://tushare.pro/document/2?doc_id=335) | 申万行业成分（分级） | `l1_code`、`l2_code`、`l3_code`、`ts_code`、`is_new` | 2000 积分 | 2000 | — |
| [sw_daily](https://tushare.pro/document/2?doc_id=327) | 申万日线行情 | `ts_code`、`trade_date`、`start_date`、`end_date` | 5000 积分 | 4000 | — |
| [rt_sw_k](https://tushare.pro/document/2?doc_id=417) | 申万实时行情 | `ts_code` | 单独开通 · 申万实时行情 | — | — |
| [sw_mins](https://tushare.pro/document/2?doc_id=469) | SW历史分钟 | `ts_code`\*、`freq`\*、`start_date`、`end_date` | 单独开通 | 5000 | — |
| [ci_index_member](https://tushare.pro/document/2?doc_id=373) | 中信行业成分 | `l1_code`、`l2_code`、`l3_code`、`ts_code`、`is_new` | 5000 积分 | 5000 | — |
| [ci_daily](https://tushare.pro/document/2?doc_id=308) | 中信行业指数日行情 | `ts_code`、`trade_date`、`start_date`、`end_date` | 5000 积分 | 4000 | — |
| [ci_index_weight_d](https://tushare.pro/document/2?doc_id=518) | 中信指数日度成分权重 | `ts_code`、`con_code`、`index_type`、`trade_date`、`start_date`、`end_date` | 10000 积分 | 8000 | — |
| [index_global](https://tushare.pro/document/2?doc_id=211) | 国际主要指数 | `ts_code`、`trade_date`、`start_date`、`end_date` | 6000 积分 | 4000 | — |
| [idx_factor_pro](https://tushare.pro/document/2?doc_id=358) | 指数技术面因子(专业版) | `ts_code`、`start_date`、`end_date`、`trade_date` | 5000 积分 | 8000 | 5000 分 30/分，8000 分以上 500/分 |
| [daily_info](https://tushare.pro/document/2?doc_id=215) | 沪深市场每日交易统计 | `trade_date`、`ts_code`、`exchange`、`start_date`、`end_date`、`fields` | 600 积分 | 4000 | — |
| [sz_daily_info](https://tushare.pro/document/2?doc_id=268) | 深圳市场每日交易情况 | `trade_date`、`ts_code`、`start_date`、`end_date` | 2000 积分 | 2000 | — |
| [vix_index](https://tushare.pro/document/2?doc_id=498) | 美股恐慌指数行情 | `trade_date`、`start_date`、`end_date` | 5000 积分 | 300 | — |
| [idx_anns](https://tushare.pro/document/2?doc_id=460) | 指数公司公告 | `ann_date`、`start_date`、`end_date`、`src` | 6000 积分 | 1000 | 50/分，1000/日 |
| [rt_idx_min_daily](https://tushare.pro/document/2?doc_id=420)† | 指数实时分钟（日累计） | `freq`\*、`ts_code`\* | 单独开通 · 指数分钟RT | — | — |

## 公募基金

| 接口及来源 | 用途 | 输入参数 | 权限 | 每次行数 | 调用频次 |
| --- | --- | --- | --- | ---: | --- |
| [fund_basic](https://tushare.pro/document/2?doc_id=19) | 基金列表 | `ts_code`、`market`、`status` | 2000 积分 | 15000 | — |
| [fund_company](https://tushare.pro/document/2?doc_id=118) | 基金管理人 | 无 | 1500 积分 | — | — |
| [fund_manager](https://tushare.pro/document/2?doc_id=208) | 基金经理 | `ts_code`、`ann_date`、`name`、`offset`、`limit` | 500 积分 | 5000 | — |
| [mkt_idx_bmk](https://tushare.pro/document/2?doc_id=462) | 基金业绩基准 | `ts_code`、`bmk_type`、`bmk_level` | 5000 积分 | 500 | — |
| [fund_share](https://tushare.pro/document/2?doc_id=207) | 基金规模 | `ts_code`、`trade_date`、`start_date`、`end_date`、`market` | 2000 积分 | 2000 | — |
| [fund_nav](https://tushare.pro/document/2?doc_id=119) | 基金净值 | `ts_code`、`nav_date`、`market`、`start_date`、`end_date` | 2000 积分 | — | — |
| [fund_div](https://tushare.pro/document/2?doc_id=120) | 基金分红 | `ann_date`、`ex_date`、`pay_date`、`ts_code` | 400 积分 | — | — |
| [fund_portfolio](https://tushare.pro/document/2?doc_id=121) | 基金持仓 | `ts_code`、`symbol`、`ann_date`、`period`、`start_date`、`end_date` | 5000 积分 | — | 5000 分以上 200/分，8000 分以上 500/分 |
| [csrc_fund_new](https://tushare.pro/document/2?doc_id=537) | 新发基金申报数据 | `company`、`report_date`、`start_date`、`end_date` | 5000 积分 | 3000 | — |

## 期货数据

| 接口及来源 | 用途 | 输入参数 | 权限 | 每次行数 | 调用频次 |
| --- | --- | --- | --- | ---: | --- |
| [fut_basic](https://tushare.pro/document/2?doc_id=135) | 合约信息 | `exchange`\*、`fut_type`、`fut_code`、`list_date` | 2000 积分 | 10000 | 80/分（期货专题表） |
| [fut_trade_cal](https://tushare.pro/document/2?doc_id=467) | 期货交易日历 | `exchange`、`start_date`、`end_date`、`is_open` | 2000 积分 | — | — |
| [fut_daily](https://tushare.pro/document/2?doc_id=138) | 期货日线行情 | `trade_date`、`ts_code`、`exchange`、`start_date`、`end_date` | 2000 积分 | 2000 | 120/分（期货专题表） |
| [fut_daily_adj](https://tushare.pro/document/2?doc_id=492) | 期货复权行情 | `trade_date`、`ts_code`、`exchange`、`start_date`、`end_date` | 5000 积分 | 3000 | — |
| [fut_adjfactor](https://tushare.pro/document/2?doc_id=499) | 期货复权因子 | `trade_date`、`ts_code`、`exchange`、`start_date`、`end_date` | 5000 积分 | 3000 | — |
| [fut_weekly_monthly](https://tushare.pro/document/2?doc_id=337) | 期货周/月线行情(每日更新) | `ts_code`、`trade_date`、`start_date`、`end_date`、`freq`\*、`exchange` | — | 6000 | — |
| [rt_fut_min](https://tushare.pro/document/2?doc_id=340) | 实时分钟行情 | `ts_code`\*、`freq`\* | 单独开通 · 期货实时分钟 | — | 500/分 |
| [fut_wsr](https://tushare.pro/document/2?doc_id=140) | 仓单日报 | `trade_date`、`symbol`、`start_date`、`end_date`、`exchange` | 2000 积分 | 1000 | 200/分（期货专题表） |
| [fut_settle](https://tushare.pro/document/2?doc_id=141) | 每日结算参数 | `trade_date`、`ts_code`、`start_date`、`end_date`、`exchange` | 2000 积分 | 1600 | 200/分（期货专题表） |
| [ft_mins](https://tushare.pro/document/2?doc_id=313) | 历史分钟行情 | `ts_code`\*、`freq`\*、`start_date`、`end_date` | 单独开通 · 期货历史分钟 | 8000 | — |
| [文件交付](https://tushare.pro/document/2?doc_id=314) | 历史Tick行情 | — | 单独订购 | — | — |
| [fut_holding](https://tushare.pro/document/2?doc_id=139) | 每日持仓排名 | `trade_date`、`symbol`、`start_date`、`end_date`、`exchange` | 2000 积分 | 2000 | 200/分（期货专题表） |
| [fut_index_daily](https://tushare.pro/document/2?doc_id=468) | 南华期货指数日线行情 | `ts_code`、`trade_date`、`start_date`、`end_date` | 2000 积分 | — | — |
| [fut_inv_weekly](https://tushare.pro/document/2?doc_id=495) | 期货交易所库存周报 | `trade_date`、`ts_code`、`start_date`、`end_date` | 5000 积分 | 3000 | — |
| [fut_rcpt_mat](https://tushare.pro/document/2?doc_id=496) | 标准仓单到期数量 | `trade_date`、`ts_code`、`start_date`、`end_date` | 5000 积分 | 3000 | — |
| [fut_trade_param](https://tushare.pro/document/2?doc_id=497) | 郑商所期货交易参数 | `ts_code`、`trade_date`、`start_date`、`end_date` | 5000 积分 | 3000 | — |
| [fut_trade_param_cfx](https://tushare.pro/document/2?doc_id=500) | 中金期货交易参数 | `ts_code`、`trade_date`、`start_date`、`end_date` | 5000 积分 | 3000 | — |
| [fut_trade_param_gfe](https://tushare.pro/document/2?doc_id=501) | 广州期货交易参数 | `ts_code`、`trade_date`、`start_date`、`end_date` | 5000 积分 | 3000 | — |
| [fut_trade_param_dce](https://tushare.pro/document/2?doc_id=502) | 大连商品交易所交易参数 | `ts_code`、`trade_date`、`start_date`、`end_date` | 5000 积分 | 3000 | — |
| [fut_mapping](https://tushare.pro/document/2?doc_id=189) | 期货主力与连续合约 | `ts_code`、`trade_date`、`start_date`、`end_date` | 2000 积分 | 2000 | — |
| [fut_weekly_detail](https://tushare.pro/document/2?doc_id=216) | 期货主要品种交易周报 | `week`、`prd`、`start_week`、`end_week`、`exchange`、`fields` | 600 积分 | 4000 | — |
| [ft_limit](https://tushare.pro/document/2?doc_id=368) | 期货合约涨跌停价格 | `ts_code`、`trade_date`、`start_date`、`end_date`、`cont`、`exchange` | 5000 积分 | 4000 | — |
| [rt_fut_min_daily](https://tushare.pro/document/2?doc_id=340)† | 期货分钟快照回放 | `ts_code`\*、`freq`\*、`date_str` | 单独开通 · 期货实时分钟 | — | 500/分 |

## 现货数据

| 接口及来源 | 用途 | 输入参数 | 权限 | 每次行数 | 调用频次 |
| --- | --- | --- | --- | ---: | --- |
| [sge_basic](https://tushare.pro/document/2?doc_id=284) | 上海黄金基础信息 | `ts_code` | 5000 积分 | 100 | — |
| [sge_daily](https://tushare.pro/document/2?doc_id=285) | 上海黄金现货日行情 | `ts_code`、`trade_date`、`start_date`、`end_date` | 2000 积分 | 2000 | — |

## 期权数据

| 接口及来源 | 用途 | 输入参数 | 权限 | 每次行数 | 调用频次 |
| --- | --- | --- | --- | ---: | --- |
| [opt_undl](https://tushare.pro/document/2?doc_id=542) | 期权品种 | `ts_code`、`opt_status`、`exchange` | 5000 积分 | 100 | — |
| [opt_basic](https://tushare.pro/document/2?doc_id=158) | 期权合约信息 | `ts_code`、`exchange`、`list_date`、`opt_code`、`call_put` | 5000 积分 | — | — |
| [opt_daily](https://tushare.pro/document/2?doc_id=159) | 期权日线行情 | `ts_code`、`trade_date`、`start_date`、`end_date`、`exchange` | 2000 积分 | 15000 | — |
| [opt_mins](https://tushare.pro/document/2?doc_id=341) | 期权分钟行情 | `ts_code`\*、`freq`\*、`start_date`、`end_date` | 单独开通 · 期权历史分钟 | 8000 | — |
| [opt_factor](https://tushare.pro/document/2?doc_id=543) | 期权风险指标日报 | `ts_code`、`trade_date`、`call_put`、`start_date`、`end_date` | 6000 积分 | 6000 | — |
| [opt_mkt_d](https://tushare.pro/document/2?doc_id=544) | 期权交易日报 | `ts_code`、`trade_date`、`exchange`、`start_date`、`end_date` | 6000 积分 | 3000 | — |
| [opt_mkt_m](https://tushare.pro/document/2?doc_id=545) | 期权交易月报 | `month`、`ts_code`、`exchange`、`start_month`、`end_month` | 6000 积分 | 100 | — |
| [opt_vol_org](https://tushare.pro/document/2?doc_id=546) | 期权经营机构交易 | `ts_code`、`exchange`、`trade_date`、`start_date`、`end_date` | 6000 积分 | 3000 | — |
| [opt_oi_org](https://tushare.pro/document/2?doc_id=547) | 期权经营机构持仓 | `ts_code`、`exchange`、`trade_date`、`start_date`、`end_date` | 6000 积分 | 3000 | — |
| [opt_rank_org](https://tushare.pro/document/2?doc_id=548) | 期权持仓排名 | `ts_code`、`trade_date`、`start_date`、`end_date`、`undl_code` | 6000 积分 | 3000 | — |

## 债券专题

| 接口及来源 | 用途 | 输入参数 | 权限 | 每次行数 | 调用频次 |
| --- | --- | --- | --- | ---: | --- |
| [cb_daily](https://tushare.pro/document/2?doc_id=187) | 可转债历史日线 | `ts_code`、`trade_date`、`start_date`、`end_date` | 2000 积分 | 2000 | — |
| [rt_cb_k](https://tushare.pro/document/2?doc_id=538) | 可转债实时日线 | `ts_code`\* | 单独开通 · 转债日线RT | 2000 | — |
| [cb_basic](https://tushare.pro/document/2?doc_id=185) | 可转债基础信息 | `ts_code`、`list_date`、`exchange` | 2000 积分 | 2000 | — |
| [cb_issue](https://tushare.pro/document/2?doc_id=186) | 可转债发行 | `ts_code`、`ann_date`、`start_date`、`end_date` | 2000 积分 | 2000 | — |
| [cb_call](https://tushare.pro/document/2?doc_id=269) | 可转债赎回信息 | `ts_code`、`ann_date`、`start_date`、`end_date` | 5000 积分 | 2000 | — |
| [cb_rate](https://tushare.pro/document/2?doc_id=305) | 可转债票面利率 | `ts_code`\* | 5000 积分 | 2000 | — |
| [top10_cb_holders](https://tushare.pro/document/2?doc_id=459) | 可转债十大持有人 | `ts_code`\*、`period`、`start_date`、`end_date` | 5000 积分 | 3000 | — |
| [cb_factor_pro](https://tushare.pro/document/2?doc_id=392) | 可转债技术面因子(专业版) | `ts_code`、`start_date`、`end_date`、`trade_date` | 8000 积分 | 10000 | 8000 分以上 500/分 |
| [cb_price_chg](https://tushare.pro/document/2?doc_id=246) | 可转债转股价变动 | `ts_code`\* | 单独开通 · 可转债价格变动 | 2000 | — |
| [cb_share](https://tushare.pro/document/2?doc_id=247) | 可转债转股结果 | `ts_code`\*、`ann_date`\*、`start_date`、`end_date` | 2000 积分 | 2000 | — |
| [cb_rating](https://tushare.pro/document/2?doc_id=458) | 可转债债券评级 | `ts_code`\* | 2000 积分 | 3000 | — |
| [repo_daily](https://tushare.pro/document/2?doc_id=256) | 债券回购日行情 | `ts_code`、`trade_date`、`start_date`、`end_date` | 2000 积分 | 2000 | — |
| [bc_otcqt](https://tushare.pro/document/2?doc_id=322) | 柜台流通式债券报价 | `trade_date`、`start_date`、`end_date`、`ts_code`、`bank` | 500 积分试用 | 2000 | — |
| [bc_bestotcqt](https://tushare.pro/document/2?doc_id=323) | 柜台流通式债券最优报价 | `trade_date`、`start_date`、`end_date`、`ts_code` | 500 积分试用 | 2000 | — |
| [bond_blk](https://tushare.pro/document/2?doc_id=271) | 大宗交易 | `ts_code`、`trade_date`、`start_date`、`end_date` | 5000 积分 | 1000 | — |
| [bond_blk_detail](https://tushare.pro/document/2?doc_id=272) | 大宗交易明细 | `ts_code`、`trade_date`、`start_date`、`end_date` | 5000 积分 | 1000 | — |
| [yc_cb](https://tushare.pro/document/2?doc_id=201) | 国债收益率曲线 | `ts_code`、`curve_type`、`trade_date`、`start_date`、`end_date`、`curve_term` | 单独开通 | 2000 | — |
| [eco_cal](https://tushare.pro/document/2?doc_id=233) | 全球财经事件 | `date`、`start_date`、`end_date`、`currency`、`country`、`event` | 2000 积分 | 100 | — |

## 外汇数据

| 接口及来源 | 用途 | 输入参数 | 权限 | 每次行数 | 调用频次 |
| --- | --- | --- | --- | ---: | --- |
| [fx_midrate](https://tushare.pro/document/2?doc_id=517) | 人民币汇率中间价 | `trade_date`、`ts_code`、`start_date`、`end_date` | 2000 积分 | 3000 | — |
| [fx_obasic](https://tushare.pro/document/2?doc_id=178) | 外汇基础信息（海外） | `exchange`、`classify`、`ts_code` | 2000 积分 | — | — |
| [fx_daily](https://tushare.pro/document/2?doc_id=179) | 外汇日线行情 | `ts_code`、`trade_date`、`start_date`、`end_date`、`exchange` | 2000 积分 | 1000 | — |

## 外汇数据/官方储备资产

| 接口及来源 | 用途 | 输入参数 | 权限 | 每次行数 | 调用频次 |
| --- | --- | --- | --- | ---: | --- |
| [fx_reserves](https://tushare.pro/document/2?doc_id=520) | 外汇储备 | `month`、`start_date`、`end_date` | 5000 积分 | 3000 | — |
| [gold_reserves](https://tushare.pro/document/2?doc_id=521) | 黄金储备 | `month`、`start_date`、`end_date` | 5000 积分 | 3000 | — |
| [sdr_reserves](https://tushare.pro/document/2?doc_id=522) | 特别提款权 | `month`、`start_date`、`end_date` | 5000 积分 | 3000 | — |

## 港股数据

| 接口及来源 | 用途 | 输入参数 | 权限 | 每次行数 | 调用频次 |
| --- | --- | --- | --- | ---: | --- |
| [hk_basic](https://tushare.pro/document/2?doc_id=191) | 港股基础信息 | `ts_code`、`list_status` | 2000 积分 | — | — |
| [hk_tradecal](https://tushare.pro/document/2?doc_id=250) | 港股交易日历 | `start_date`、`end_date`、`is_open` | 2000 积分 | 2000 | — |
| [hk_daily](https://tushare.pro/document/2?doc_id=192) | 港股日线行情 | `ts_code`、`trade_date`、`start_date`、`end_date` | 单独开通 · 港股历史日线 | 5000 | — |
| [hk_daily_adj](https://tushare.pro/document/2?doc_id=339) | 港股复权行情 | `ts_code`、`trade_date`、`start_date`、`end_date` | 单独开通 · 港股历史日线 | 6000 | — |
| [hk_adjfactor](https://tushare.pro/document/2?doc_id=401) | 港股复权因子 | `ts_code`、`trade_date`、`start_date`、`end_date` | 单独开通 · 港股历史日线 | 6000 | — |
| [hk_mins](https://tushare.pro/document/2?doc_id=304) | 港股分钟行情 | `ts_code`\*、`freq`\*、`start_date`、`end_date` | 单独开通 · 港股历史分钟 | 8000 | — |
| [rt_hk_k](https://tushare.pro/document/2?doc_id=383) | 港股实时日线 | `ts_code`\* | 单独开通 · 港股实时日线 | 5000 | — |
| [hk_income](https://tushare.pro/document/2?doc_id=389) | 港股利润表 | `ts_code`\*、`period`、`ind_name`、`start_date`、`end_date` | 单独开通 · 港股财报 | 10000 | — |
| [hk_balancesheet](https://tushare.pro/document/2?doc_id=390) | 港股资产负债表 | `ts_code`\*、`period`、`ind_name`、`start_date`、`end_date` | 单独开通 · 港股财报 | 10000 | — |
| [hk_cashflow](https://tushare.pro/document/2?doc_id=391) | 港股现金流量表 | `ts_code`\*、`period`、`ind_name`、`start_date`、`end_date` | 单独开通 · 港股财报 | 10000 | — |
| [hk_fina_indicator](https://tushare.pro/document/2?doc_id=388) | 港股财务指标数据 | `ts_code`\*、`period`、`report_type`、`start_date`、`end_date` | 单独开通 · 港股财报 | 200 | — |

## 美股数据

| 接口及来源 | 用途 | 输入参数 | 权限 | 每次行数 | 调用频次 |
| --- | --- | --- | --- | ---: | --- |
| [us_basic](https://tushare.pro/document/2?doc_id=252) | 美股基础信息 | `ts_code`、`classify`、`list_stauts`、`exchange`、`offset`、`limit` | 120 积分试用，5000 积分正式 | 6000 | — |
| [us_tradecal](https://tushare.pro/document/2?doc_id=253) | 美股交易日历 | `start_date`、`end_date`、`is_open` | 5000 积分 | 6000 | — |
| [us_daily](https://tushare.pro/document/2?doc_id=254) | 美股日线行情 | `ts_code`、`trade_date`、`start_date`、`end_date` | 单独开通 · 美股历史日线 | 6000 | — |
| [us_daily_adj](https://tushare.pro/document/2?doc_id=338) | 美股复权行情 | `ts_code`、`trade_date`、`start_date`、`end_date`、`exchange`、`offset`、`limit` | 单独开通 · 美股历史日线 | 8000 | — |
| [us_adjfactor](https://tushare.pro/document/2?doc_id=402) | 美股复权因子 | `ts_code`、`trade_date`、`start_date`、`end_date` | 单独开通 · 美股历史日线 | 15000 | — |
| [us_etf_basic](https://tushare.pro/document/2?doc_id=504) | 美股ETF列表 | `ts_code`、`list_date`\*、`list_status`\*、`exchange`\*、`mgr_name`\* | 5000 积分 | 6000 | — |
| [us_etf_daily](https://tushare.pro/document/2?doc_id=506) | 美股ETF日行情表 | `ts_code`、`trade_date`、`start_date`、`end_date` | 单独开通 · 美股历史日线 | 6000 | — |
| [us_income](https://tushare.pro/document/2?doc_id=394) | 美股利润表 | `ts_code`\*、`period`、`ind_name`、`report_type`、`start_date`、`end_date` | 单独开通 · 美股财报 | 10000 | — |
| [us_balancesheet](https://tushare.pro/document/2?doc_id=395) | 美股资产负债表 | `ts_code`\*、`period`、`ind_name`、`report_type`、`start_date`、`end_date` | 单独开通 · 美股财报 | 10000 | — |
| [us_cashflow](https://tushare.pro/document/2?doc_id=396) | 美股现金流量表 | `ts_code`\*、`period`、`ind_name`、`report_type`、`start_date`、`end_date` | 单独开通 · 美股财报 | 10000 | — |
| [us_fina_indicator](https://tushare.pro/document/2?doc_id=393) | 美股财务指标数据 | `ts_code`\*、`period`、`report_type`、`start_date`、`end_date` | 单独开通 · 美股财报 | 200 | — |
| [us_fut_cot_tff](https://tushare.pro/document/2?doc_id=558) | 美国金融期货期权持仓明细 | `ts_code`、`pub_date`、`start_date`、`end_date`、`exchange` | 单独开通 · 美股历史日线 | 3000 | — |

## 宏观经济/国内宏观

| 接口及来源 | 用途 | 输入参数 | 权限 | 每次行数 | 调用频次 |
| --- | --- | --- | --- | ---: | --- |
| [cn_schedule](https://tushare.pro/document/2?doc_id=461) | 中国经济数据发布日程 | `m`、`title` | 2000 积分 | 3000 | — |

## 宏观经济/国内宏观/利率数据

| 接口及来源 | 用途 | 输入参数 | 权限 | 每次行数 | 调用频次 |
| --- | --- | --- | --- | ---: | --- |
| [shibor](https://tushare.pro/document/2?doc_id=149) | Shibor利率 | `date`、`start_date`、`end_date` | 120 积分 | 2000 | — |
| [shibor_quote](https://tushare.pro/document/2?doc_id=150) | Shibor报价数据 | `date`、`start_date`、`end_date`、`bank` | 120 积分 | 4000 | — |
| [shibor_lpr](https://tushare.pro/document/2?doc_id=151) | LPR贷款基础利率 | `date`、`start_date`、`end_date` | 120 积分可调取，5000 积分正式 | 4000 | 正式 5000 分 500/分 |
| [libor](https://tushare.pro/document/2?doc_id=152) | Libor利率 | `date`、`start_date`、`end_date`、`curr_type` | 120 积分 | 4000 | — |
| [hibor](https://tushare.pro/document/2?doc_id=153) | Hibor利率 | `date`、`start_date`、`end_date` | 120 积分 | 4000 | — |
| [wz_index](https://tushare.pro/document/2?doc_id=173) | 温州民间借贷利率 | `date`、`start_date`、`end_date` | 2000 积分 | — | — |
| [gz_index](https://tushare.pro/document/2?doc_id=174) | 广州民间借贷利率 | `date`、`start_date`、`end_date` | 2000 积分 | — | — |

## 宏观经济/国内宏观/国民经济

| 接口及来源 | 用途 | 输入参数 | 权限 | 每次行数 | 调用频次 |
| --- | --- | --- | --- | ---: | --- |
| [cn_gdp](https://tushare.pro/document/2?doc_id=227) | 国内生产总值（GDP） | `q`、`start_q`、`end_q`、`fields` | 600 积分 | 10000 | — |

## 宏观经济/国内宏观/价格指数

| 接口及来源 | 用途 | 输入参数 | 权限 | 每次行数 | 调用频次 |
| --- | --- | --- | --- | ---: | --- |
| [cn_cpi](https://tushare.pro/document/2?doc_id=228) | 居民消费价格指数（CPI） | `m`、`start_m`、`end_m` | 600 积分 | 5000 | — |
| [cn_ppi](https://tushare.pro/document/2?doc_id=245) | 工业生产者出厂价格指数（PPI） | `m`、`start_m`、`end_m` | 600 积分 | 5000 | — |

## 宏观经济/国内宏观/金融/货币供应量

| 接口及来源 | 用途 | 输入参数 | 权限 | 每次行数 | 调用频次 |
| --- | --- | --- | --- | ---: | --- |
| [cn_m](https://tushare.pro/document/2?doc_id=242) | 货币供应量（月） | `m`、`start_m`、`end_m`、`fields` | 600 积分 | 5000 | — |

## 宏观经济/国内宏观/金融/社会融资

| 接口及来源 | 用途 | 输入参数 | 权限 | 每次行数 | 调用频次 |
| --- | --- | --- | --- | ---: | --- |
| [sf_month](https://tushare.pro/document/2?doc_id=310) | 社融增量（月度） | `m`、`start_m`、`end_m` | 2000 积分 | 2000 | — |

## 宏观经济/国内宏观/景气度

| 接口及来源 | 用途 | 输入参数 | 权限 | 每次行数 | 调用频次 |
| --- | --- | --- | --- | ---: | --- |
| [cn_pmi](https://tushare.pro/document/2?doc_id=325) | 采购经理指数（PMI） | `m`、`start_m`、`end_m` | 5000 积分 | 2000 | — |

## 宏观经济/国际宏观/美国利率

| 接口及来源 | 用途 | 输入参数 | 权限 | 每次行数 | 调用频次 |
| --- | --- | --- | --- | ---: | --- |
| [us_tycr](https://tushare.pro/document/2?doc_id=219) | 国债收益率曲线利率 | `date`、`start_date`、`end_date`、`fields` | 120 积分 | 2000 | — |
| [us_trycr](https://tushare.pro/document/2?doc_id=220) | 国债实际收益率曲线利率 | `date`、`start_date`、`end_date`、`fields` | 120 积分 | 2000 | — |
| [us_tbr](https://tushare.pro/document/2?doc_id=221) | 短期国债利率 | `date`、`start_date`、`end_date`、`fields` | 120 积分 | 2000 | — |
| [us_tltr](https://tushare.pro/document/2?doc_id=222) | 国债长期利率 | `date`、`start_date`、`end_date`、`fields` | 120 积分 | 2000 | — |
| [us_trltr](https://tushare.pro/document/2?doc_id=223) | 国债长期利率平均值 | `date`、`start_date`、`end_date`、`fields` | 120 积分 | 2000 | — |

## 宏观经济/国际宏观/美国景气度

| 接口及来源 | 用途 | 输入参数 | 权限 | 每次行数 | 调用频次 |
| --- | --- | --- | --- | ---: | --- |
| [us_pmi](https://tushare.pro/document/2?doc_id=524) | 采购经理人指数 | `trade_date`、`start_date`、`end_date` | 5000 积分 | 300 | — |

## 宏观经济/国际宏观/美国国民经济

| 接口及来源 | 用途 | 输入参数 | 权限 | 每次行数 | 调用频次 |
| --- | --- | --- | --- | ---: | --- |
| [us_unemployment](https://tushare.pro/document/2?doc_id=526) | 美国劳工统计局BLS | `trade_date`、`start_date`、`end_date` | 5000 积分 | 300 | — |
| [us_rs](https://tushare.pro/document/2?doc_id=527) | 美国零售销售月度变化 | `trade_date`、`start_date`、`end_date` | 5000 积分 | 300 | — |
| [us_hs](https://tushare.pro/document/2?doc_id=528) | 美国新房开工数量 | `trade_date`、`start_date`、`end_date` | 5000 积分 | 300 | — |
| [us_bp](https://tushare.pro/document/2?doc_id=531) | 美国新发建筑许可 | `trade_date`、`start_date`、`end_date` | 5000 积分 | 300 | — |
| [us_job_offers](https://tushare.pro/document/2?doc_id=533) | 美国职位空缺与劳动力流动调查 | `trade_date`、`start_date`、`end_date` | 5000 积分 | 300 | — |

## 宏观经济/国际宏观/美国价格指数

| 接口及来源 | 用途 | 输入参数 | 权限 | 每次行数 | 调用频次 |
| --- | --- | --- | --- | ---: | --- |
| [us_pce](https://tushare.pro/document/2?doc_id=530) | 美国核心 PCE 物价指数 | `trade_date`、`start_date`、`end_date` | — | 300 | — |
| [us_ppi](https://tushare.pro/document/2?doc_id=532) | 美国生产者价格指数 | `trade_date`、`start_date`、`end_date` | — | 300 | — |

## 宏观经济/国际宏观/韩国市场

| 接口及来源 | 用途 | 输入参数 | 权限 | 每次行数 | 调用频次 |
| --- | --- | --- | --- | ---: | --- |
| [stk_trend_kofia](https://tushare.pro/document/2?doc_id=509) | 韩国股票市场趋势 | `trade_date`、`start_date`、`end_date` | 5000 积分 | 3000 | — |
| [stk_funding_kofia](https://tushare.pro/document/2?doc_id=510) | 韩国股票市场资金详情 | `trade_date`、`start_date`、`end_date` | 5000 积分 | 3000 | — |
| [fund_aum_amc_kofia](https://tushare.pro/document/2?doc_id=511) | 韩国资产管理公司的AUM | `trade_date`、`start_date`、`end_date` | 5000 积分 | 9000 | — |
| [fund_aum_type_kofia](https://tushare.pro/document/2?doc_id=512) | 韩国投资资产类型的基金AUM | `trade_date`、`start_date`、`end_date` | 5000 积分 | 300 | — |
| [fund_flow_kofia](https://tushare.pro/document/2?doc_id=513) | 韩国基金资金流 | `trade_date`、`start_date`、`end_date` | 5000 积分 | 3000 | — |
| [fund_mmf_kofia](https://tushare.pro/document/2?doc_id=514) | 韩国货币市场基金MMF | `trade_date`、`start_date`、`end_date` | 5000 积分 | 3000 | — |
| [fund_overseas_kofia](https://tushare.pro/document/2?doc_id=516) | 韩国海外投资基金规模 | `trade_date`、`start_date`、`end_date` | 5000 积分 | 3000 | — |
| [fund_sales_kofia](https://tushare.pro/document/2?doc_id=515) | 韩国分销渠道划分的销售余额 | `trade_date`、`start_date`、`end_date` | 5000 积分 | 300 | — |

## 大模型语料

| 接口及来源 | 用途 | 输入参数 | 权限 | 每次行数 | 调用频次 |
| --- | --- | --- | --- | ---: | --- |
| [npr](https://tushare.pro/document/2?doc_id=406) | 国家政策库 | `org`、`start_date`、`end_date`、`ptype` | 单独开通 · 政策法规库 | 500 | — |
| [research_report](https://tushare.pro/document/2?doc_id=415) | 券商研究报告 | `trade_date`、`start_date`、`end_date`、`report_type`、`ts_code`、`inst_csname`、`ind_name` | 单独开通 · 券商研报 | 1000 | — |
| [monetary_policy](https://tushare.pro/document/2?doc_id=465) | 央行货币政策执行报告 | `start_date`、`end_date` | 单独开通 · 央行货币政策执行报告 | 1000 | — |
| [news](https://tushare.pro/document/2?doc_id=143) | 新闻快讯（短讯） | `start_date`\*、`end_date`\*、`src`\* | 单独开通 · 新闻资讯 | 1500 | — |
| [major_news](https://tushare.pro/document/2?doc_id=195) | 新闻通讯（长篇） | `src`、`start_date`、`end_date` | 单独开通 · 新闻资讯 | 400 | — |
| [cctv_news](https://tushare.pro/document/2?doc_id=154) | 新闻联播文字稿 | `date`\* | 单独开通 · 新闻资讯 | — | — |
| [anns_d](https://tushare.pro/document/2?doc_id=176) | 上市公司公告 | `ts_code`、`ann_date`、`start_date`、`end_date` | 单独开通 · 公告数据 | 2000 | — |
| [irm_qa_sh](https://tushare.pro/document/2?doc_id=366) | 上证e互动问答 | `ts_code`、`trade_date`、`start_date`、`end_date`、`pub_start`、`pub_end` | 单独开通 · 沪深董秘问答 | 3000 | — |
| [irm_qa_sz](https://tushare.pro/document/2?doc_id=367) | 深证易互动问答 | `ts_code`、`trade_date`、`start_date`、`end_date`、`pub_start`、`pub_end` | 单独开通 · 沪深董秘问答 | 3000 | — |
| [fintech_award](https://tushare.pro/document/2?doc_id=534) | 金融科技发展奖获奖 | `year`、`org`、`start_year`、`end_year` | 免费 | — | — |

## 大模型语料/海外AI产业链数据

| 接口及来源 | 用途 | 输入参数 | 权限 | 每次行数 | 调用频次 |
| --- | --- | --- | --- | ---: | --- |
| [aichain_ind](https://tushare.pro/document/2?doc_id=550) | 海外AI产业链指标列表 | `ts_code`、`ind_name`、`cat_name` | 大模型语料套餐或海外 AI 产业链权限 | 3000 | — |
| [aichain_data](https://tushare.pro/document/2?doc_id=551) | 海外AI产业链指标数据 | `ts_code`、`start_date`、`end_date` | 大模型语料套餐或海外 AI 产业链权限 | 3000 | — |

## 量化因子库

| 接口及来源 | 用途 | 输入参数 | 权限 | 每次行数 | 调用频次 |
| --- | --- | --- | --- | ---: | --- |
| [factor_list](https://tushare.pro/document/2?doc_id=486) | 因子列表 | `factor_name`、`asset_type`、`factor_type` | 单独开通 · 因子库 | — | — |
| [factor_value](https://tushare.pro/document/2?doc_id=490) | 因子数据 | `ts_code`、`factor_name`、`trade_date`、`start_date`、`end_date` | 单独开通 · 因子库，5000 积分以上可试用 | 6000 | — |

## 自选组合

| 接口及来源 | 用途 | 输入参数 | 权限 | 每次行数 | 调用频次 |
| --- | --- | --- | --- | ---: | --- |
| [p_list](https://tushare.pro/document/2?doc_id=446) | 组合列表 | `name` | 账户自选组合 | — | — |
| [p_get](https://tushare.pro/document/2?doc_id=449) | 成分查询 | `name`\* | 账户自选组合 | — | — |
| [p_save](https://tushare.pro/document/2?doc_id=445) | 组合保存 | `name`\*、`desc`、`items`\* | 账户自选组合 | — | — |
| [p_delete](https://tushare.pro/document/2?doc_id=447) | 组合删除 | `name`\* | 账户自选组合 | — | — |
