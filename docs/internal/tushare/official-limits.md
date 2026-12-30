# Tushare 官方权限、请求频率与单次返回上限

核对日期为 2026-12-30。本表只整理 Tushare 公开文档。第三方网关的响应头、实际请求节奏和业务错误见[网关实测](README.md)。两者的额度和授权不能相互推算。

## 15000 积分能说明什么

[积分与频次权限对应表](https://tushare.pro/document/1?doc_id=290)列出以下档位。[积分说明](https://tushare.pro/document/1?doc_id=108)将积分定义为准入门槛，调用不扣积分。

| 积分档位 | 表列请求数/分钟 | 总量及例外 |
| --- | ---: | --- |
| 120 | 50 | 每天 8000 次，表列非复权日线。部分单页另列试用资格 |
| 2000 以上 | 200 | 每个 API 每天 10 万次，仍受单项准入条件约束 |
| 5000 以上 | 500 | 常规数据无日总量上限 |
| 10000 以上 | 500 | 常规数据无日总量上限，特色数据另列 300 次/分钟 |
| 15000 以上 | 500 | 特色数据无总量限制，仍受接口频率、行数和独立授权约束 |

- **每小时**。总表未列统一小时额度。500 × 60 = 30000 只是满速运行一小时的算术值，不能视作服务承诺。文档中的“每小时更新”描述数据刷新。
- **计数范围**。总表没有解释每分钟计数是否跨接口共享、时间窗如何重置、失败是否计费或允许多少并发。不能将 500 乘以接口数量或客户端数量。总量不限也不能推导出任意调用速度。
- **独立权限**。需分别核对历史分钟、实时行情、境外数据、文本等产品。即便有 15000 积分，也不能据此认定这些产品已开通。[因子值](https://tushare.pro/document/2?doc_id=490)允许 5000 积分以上试用，正式权限另开。试用成功不能证明拥有全年全量权限。
- **MCP**。[官方接入说明](https://tushare.pro/document/1?doc_id=553)说明官方连接器和自定义配置使用同一服务，Token 与 OAuth 均受账号原权限约束，不支持多 IP 同时在线提取。未公布独立的 MCP 小时额度，也未说明一次自然语言请求会产生多少底层调用。不能假设能把 MCP 和 HTTP 的额度相加。

## 单接口限制优先核对

| 接口 | 官方单页给出的边界 |
| --- | --- |
| [stock_basic](https://tushare.pro/document/2?doc_id=25)、[ths_member](https://tushare.pro/document/2?doc_id=261) | 分别为 50、200 次/分钟。高分账号也应按单页规划 |
| [idx_anns](https://tushare.pro/document/2?doc_id=460) | 6000 分，50 次/分钟、1000 次/天、每次最多 1000 行。每小时刷新一次是另一个指标 |
| [cyq_perf](https://tushare.pro/document/2?doc_id=293)、[cyq_chips](https://tushare.pro/document/2?doc_id=294) | 5000、10000、15000 分分别为每天 2 万次、20 万次、无日总量限制 |
| [report_rc](https://tushare.pro/document/2?doc_id=292) | 2000 分试用每天 10 次，8000 分正式每天 10 万次，10000 分以上无总量限制。结构化盈利预测与研报原文分属不同权限 |
| [stk_mins](https://tushare.pro/document/2?doc_id=370) | 另行授权，每次 8000 行、每分钟 500 次、滚动 24 小时最多 30 万次。按每分钟 500 次连续取数，10 小时就会用完 24 小时额度。该滚动窗口仅能确认适用于本接口 |

## 独立授权的典型边界

分钟频率取自[官方总表第二部分](https://tushare.pro/document/1?doc_id=290)及对应单页。表中“未列”表示所查文档未给出该项数字。行数为每次最大返回记录数，标的数量另行说明。

| 数据或接口 | 次/分钟 | 单次与口径 |
| --- | ---: | --- |
| [历史分钟](https://tushare.pro/document/2?doc_id=234)、[期货](https://tushare.pro/document/2?doc_id=313)、[期权](https://tushare.pro/document/2?doc_id=341)、申万分钟 | 500 | 各自授权，8000 行。单标的按时间段切分，日期时间精确到秒，仅填结束日期会漏掉当日 |
| A 股实时分钟 | 500 | 总表写每次最多 300 家。[日内累计](https://tushare.pro/document/2?doc_id=457)按单只股票提取 |
| A 股、指数、申万、ETF 实时日线及 ETF 实时参考 | 50 | 各产品独立，表列可取全市场。实时日线和历史日线分开核权 |
| [期货实时分钟](https://tushare.pro/document/2?doc_id=340) | 500 | `rt_fut_min` 支持多合约。`rt_fut_min_daily` 按单合约回放，日期用 `YYYY-MM-DD`，仅支持回溯一天 |
| [港股未复权](https://tushare.pro/document/2?doc_id=192)、[复权](https://tushare.pro/document/2?doc_id=339)、[历史分钟](https://tushare.pro/document/2?doc_id=304)、[实时日线](https://tushare.pro/document/2?doc_id=383) | 未列 | 分别为 5000、6000、8000、5000 行。前两项同属港股历史日线，后两项分别授权 |
| [美股未复权](https://tushare.pro/document/2?doc_id=254)、[美股 ETF 日线](https://tushare.pro/document/2?doc_id=506) | 500（美股日线产品） | 总表写 8000 行，两个接口页均写 6000 行，建议按 6000 切分。美股 PE/PB 次日更新 |
| [港股利润表](https://tushare.pro/document/2?doc_id=389)、[美股利润表](https://tushare.pro/document/2?doc_id=394) | 500 | 港股财报和美股财报分别授权，单只证券最多 10000 行。美股仅覆盖部分公司 |
| [短讯](https://tushare.pro/document/2?doc_id=143)、[长篇](https://tushare.pro/document/2?doc_id=195)、[新闻联播](https://tushare.pro/document/2?doc_id=154) | 400（新闻资讯产品） | 分别为 1500 行、400 行、按日查询。短讯来源用 `cls` 等标识，长篇使用中文来源名 |
| [政策法规](https://tushare.pro/document/2?doc_id=406)、[研报](https://tushare.pro/document/2?doc_id=415)、[公告](https://tushare.pro/document/2?doc_id=176) | 500 | 分别为 500、1000、2000 行。产品分别授权，公告链接与 PDF 正文须区分 |
| [央行货币政策执行报告](https://tushare.pro/document/2?doc_id=465) | 200 | 1000 行，按发布日期筛选。报告按季度发布，接口按月检查更新 |
| [中债国债收益率曲线](https://tushare.pro/document/2?doc_id=201)、[海外 AI 产业链](https://tushare.pro/document/2?doc_id=551) | 未列 | 分别为 2000、3000 行。海外 AI 指标也可通过大模型语料套餐获得，`is_fcst=0` 包含未标注的记录 |

[期货历史 Tick](https://tushare.pro/document/2?doc_id=314)独立交付 CSV，官方明确当前不提供 API。[新闻专题](https://tushare.pro/document/2?doc_id=142)和[总表](https://tushare.pro/document/1?doc_id=290)对政策刷新次数的描述不同，长篇新闻单页也同时出现每日和每两小时更新的说法。时点研究应记录实际可见时间，避免用刷新计划代替首见时间。

## 同一市场内的积分例外

| 研究场景 | 可以按积分核对的接口 | 应留意的差异 |
| --- | --- | --- |
| 境外证券与指数 | [港股列表](https://tushare.pro/document/2?doc_id=191)和[日历](https://tushare.pro/document/2?doc_id=250)均为 2000 分，[美股列表](https://tushare.pro/document/2?doc_id=252)为 120 分试用、5000 分正式，[国际指数](https://tushare.pro/document/2?doc_id=211)为 6000 分、4000 行 | 基础资料可读不能证明行情已授权。[美国金融期货期权持仓](https://tushare.pro/document/2?doc_id=558)归在美股历史日线权限，最多 3000 行，按发布日期查询 |
| 国内衍生品 | [期货主力映射](https://tushare.pro/document/2?doc_id=189)及[期货日线](https://tushare.pro/document/2?doc_id=138)均为 2000 分、2000 行。[期权合约](https://tushare.pro/document/2?doc_id=158)为 5000 分，[期权日线](https://tushare.pro/document/2?doc_id=159)为 2000 分、15000 行，[风险指标](https://tushare.pro/document/2?doc_id=543)为 6000 分、6000 行 | 主力分钟先查当日月合约。商品期货日线 2020 年起由双边改为单边，历史分钟页说明历史已调整为单边，跨频率合并须核对 |
| 国内宏观 | [GDP](https://tushare.pro/document/2?doc_id=227)、[CPI](https://tushare.pro/document/2?doc_id=228)、[货币供应量](https://tushare.pro/document/2?doc_id=242)均为 600 分，分别为 10000、5000、5000 行。[PMI](https://tushare.pro/document/2?doc_id=325)为 5000 分、2000 行 | 统计期使用 `q` 或 `m`，区间按季度或月份传参。[发布日程](https://tushare.pro/document/2?doc_id=461)为 2000 分、3000 行，须核实实际发布和数据修订 |
| 利率与汇率 | [Shibor](https://tushare.pro/document/2?doc_id=149)和[美国国债收益率](https://tushare.pro/document/2?doc_id=219)单页均列 120 分、2000 行。[外汇日线](https://tushare.pro/document/2?doc_id=179)及[人民币中间价](https://tushare.pro/document/2?doc_id=517)均为 2000 分，分别为 1000、3000 行 | 通用低积分表与部分单页存在差异。中债曲线另开权限，不能从美债利率可读推出中债曲线可读 |

## 如何使用样例

[按接口名索引的 35 个样例](other-examples.json)只包含查询参数、字段、官方文档编号和备注。单页地址为 `https://tushare.pro/document/2?doc_id=<doc_id>`。例如 `fut_mapping` 用 `TF.CFX` 与 `20260930` 查询实际合约，`ft_mins` 则用另一份具体合约示例展示历史分钟参数，两例独立。样例未实际取数，某日无记录、缺权限、接口未映射和被限流应分别记录。

如需接入第三方，建议先确认其产品清单、请求计数单位、共享范围和超限错误格式。实施时从串行单次开始，按最严格的已知额度统一调度。遇到限流按服务返回的重试时间暂停，权限错误停止重试。对达到行数上限的响应，按支持的日期、合约或分页参数拆分并检查重复和漏数。这些是接入建议，未经网关验证。
