# Tushare 官方接口目录的范围与读法

2026-12-30 从 [Tushare 数据接口导航](https://tushare.pro/document/2?doc_id=27)逐项核对。可在[速查表](official-catalog.md)按中文标题或接口名查找，也可直接解析 [JSON](official-catalog.json)。这里记录公开文档，没有使用账户、Token、第三方网关或交易系统。权限说明不代表任何账户已获授权。

## 如何计数

导航有 330 个唯一文档编号，其中 39 个栏目、291 个末级页面。末级页面逐项保留，另收录正文明确命名的 9 个补充接口，共 300 行、298 个非空且去重的调用名。

| JSON 的 kind | 行数 | 含义 |
| --- | ---: | --- |
| api | 293 | 284 个末级数据接口，另有 7 个财务批量接口、指数及期货各 1 个分钟回放接口 |
| account_read | 2 | 查询本人的组合或成分，可能涉及私人信息 |
| account_write | 2 | 创建、修改或删除组合，不用于只读探测 |
| sdk | 2 | 同一个 pro_bar 的[通用页](https://tushare.pro/document/2?doc_id=109)和[复权页](https://tushare.pro/document/2?doc_id=146)，由 SDK 计算 |
| file | 1 | [期货 Tick](https://tushare.pro/document/2?doc_id=314)只提供文件交付，api_name 为空 |

范围以本次可见导航和正文明确介绍的接口为准。旧版、未链接或仅在示例中偶然出现的名称没有自动计入。栏目页供复核，不作独立数据接口。登记只覆盖文档可见事实，无法证明历史数据实际完整程度、实际限频或服务可用性。

## 如何读字段

- doc_id、title、category、source 分别给出页面编号、用途标题、栏目路径和详情链接。additional_source 指向补充专题页。source_type 为 catalog 时对应末级页，为 in_page 时对应同页补充接口。
- params 按官方输入表保留参数名、类型、必填标记和简要含义。Y 表示表中必填，N 仍可能有二选一、日期格式、单标的等业务限制，详见 description 和原页。fund_company 明确无输入参数。通用请求外层字段和输出字段不计入此表。
- 7 个财务批量接口没有独立参数表。按季度提取全市场时以 period 为必填、ts_code 为可省，其他字段参照基础表，未逐项验证。[指数回放](https://tushare.pro/document/2?doc_id=420)按同页示例和主表整理。[期货回放](https://tushare.pro/document/2?doc_id=340)有单独输入表。
- 在 293 个数据接口中，288 个有权限提示，244 个有单次行数，31 个有调用频次数字，74 个有历史起点信息，92 个有更新或停更提示。空值表示没有从所列来源确认该项，不能据此推断免费、无限制或没有历史数据。
- access 给出准入、试用或独立授权信息。max_rows 是文档注明的单次行数，实际返回可能更少。rate 只记录单项或专题明确给出的频次。套餐级别和单项限制请结合[权限说明](official-limits.md)核对。history_start 保留原始日期精度，update 描述数据刷新节奏。notes 记录口径与疑点。

## 需要复核的差异

[融资融券担保券](https://tushare.pro/document/2?doc_id=541)接口栏为 margin_coll，示例调用 mrg_guar_stk，二者是否相同尚未确认。[期货专题](https://tushare.pro/document/2?doc_id=134)与[期货日线](https://tushare.pro/document/2?doc_id=138)标注的历史起点不同。[美股列表](https://tushare.pro/document/2?doc_id=252)参数 list_stauts、[基金经理](https://tushare.pro/document/2?doc_id=208)类型 intint 等均保留官方原表拼写。发现冲突时以具体页面、账户合同和小样本验证结果分别记录。
