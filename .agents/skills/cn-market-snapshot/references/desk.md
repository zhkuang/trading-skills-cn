# 本地工作台

使用 Python 3.11 及以上。下列命令从可写的研究目录运行，脚本路径按安装位置替换。历史复现把 paper 换为 replay，另设 --book。日期、路径均为示例。

```powershell
$run = "D:/Projects/trading-skills-cn/.agents/skills/cn-market-snapshot/scripts/daily.py"
python -I -B -X utf8 $run risk 20260119 --risk private/account.json
python -I -B -X utf8 $run open 20260119 --mode replay --market state/cn/phase4-input/market --news state/cn/phase6-news --book state/cn/example
# 只读 inbox.md，编辑 state/cn/example/20260119/ideas.json
python -I -B -X utf8 $run scan 20260119 --market state/cn/phase4-input/market --book state/cn/example
# 读 scan.md，编辑同目录 review.json
python -I -B -X utf8 $run close 20260119 --book state/cn/example
python -I -B -X utf8 $run week 20260126 --since 20260119 --market state/cn/phase4-input/market --book state/cn/example
```

日常默认账本 state/cn/desk。open 接受可选 --risk，独立 risk 不会自动传入。未提供则持仓未知，新增风险暂停。日档只可顺序追加，先关闭上一日。连续前四个交易日去重，断档处重启。区间复盘要覆盖起点之前十个交易日，同一区间只写一次。

联网需 requests。fetch、events --previous、products --fetch 默认使用兼容网关和 TS_GATEWAY_KEY，可通过 --provider pro 使用官方入口与独立的 TUSHARE_TOKEN。行情默认 state/cn/market/YYYYMMDD，央视节目目录 state/cn/news。fetch --since 指定复盘起点，--lookback 默认 20 个交易日。未封存的失败批次可用原命令补齐，修订已封存数据另开目录。fetch --pool 指向符合约定的已封存行情目录，全程离线，目录新闻另备。当天 20 时前完成取数，20 时后用 open --mode paper，再 scan、close。旧版目录仅含前一交易日至昨日。

## 新版入口

日常使用独立账本。先 fetch，再 products 和 events，最后给 open 增加 --events 目录和 --products 文件。products 去掉 --fetch 即离线读取已有原始文件，输出文件须为新路径。以下均为示例。

```powershell
python -I -B -X utf8 $run fetch 20261231
python -I -B -X utf8 $run products 20261231 --mode paper --registry registry.json --raw snapshots/1231 --fetch --out snapshots/products-1231.json
python -I -B -X utf8 $run events 20261231 --previous 20261230 --events snapshots/events
python -I -B -X utf8 $run open 20261231 --mode paper --events snapshots/events --products snapshots/products-1231.json --book snapshots/book
```

新闻、公告和外部原文按北京时间前一交易日 20 时之后至当日 20 时首次可用归档。事件公开与本地实收取较晚者，只有日期或零点占位顺延至下一自然日。人工补入用 events YYYYMMDD --manual 文件 --events 同一目录，文件为数组，每条含 key、title、url、published，可含 body、version。实收时间由程序记，不能回填。保留原始响应和标题出处，公告索引不保证全文。每日 19:45 之后刷新当日尾段，查看最后实收时间和缺页，不推断最后一次请求之后的消息。

## 固定试用

独立包的 scripts/trial.py 使用默认根目录 state/cn/forward-v2，必要时在子命令前传 --root。register 仅在首次登记时使用，接收事前产品和主题 JSON。之后固定同一包，勿重登。每次子命令后带八位日期。只读本地登记的 sessions，休市日跳过。

1. 15 时至 20 时用 collect 取行情、产品及旧目录。失败可补缺。前 20 个交易日另用 events 收快讯和公告，必要时重采。手工原文也可从 daily.py 导入试用根目录下 events。不要把密钥写入任何文件。
2. 20 时后 open，可选 --risk 脱敏账户。前 20 日在 book/日期 依次读 inbox.md、填 ideas.json、scan、读 events.md、填 event_review.json、再 scan、读 scan.md、填 review.json、close。打开降级时保留 book/attempts 中的状态和存量风险，不补写过去判断。第 21 至 30 日仅 collect、open 和 report。
3. 每天 report 生成 reviews/日期/摘要/report.md 和 snapshot.json。每五个观察日核查误报和漏报。usage 日期 --minutes 分钟数 只记录实际人工操作时间，每五日另加 --week-minutes 周复盘分钟数。无人试用时留空。第 30 日按登记门槛结项。

## 只改当前步骤生成的草稿

- ideas.json 保留 day、sources，填写 note。leads 为空数组或至多两条，每项形如 `{"date":"20260118","item":1,"industry":"环保","event":"事件摘要","why":"传导路径","against":"反证","verify":"验证条件"}`。按实际目录替换，序号从 1 开始。
- review.json 保留 day、scan。watch 填名称或 null，reason 写选择或跳过依据，against 写竞争解释，next 写下次检查的日期或事件与条件。plan 默认 null。
- event_review.json 仅新版出现，字段同 ideas.json，leads 每条去掉 date，item 对应 events.md 里方括号中的原序号。按新增事实可核验程度排序，政策适用对象、受益环节和最强反证不清时可留空数组，说明原因。
- 目录提名经原文核对发现不成立，可在第二次 scan 前把 withdraw 填成行业名到具体理由的映射，例如 `{"社会服务":"新规适用对象不足以支持入境游增量"}`。旧版提名照原样计分。撤回仅针对目录线索，市场信号独立保留。

## 可选模拟输入

以下数字和代码仅示意字段，不能据此设定风险偏好。净值和峰值需剔除外部出入金影响，金额单位为人民币元。market_ok、overlap_ok、持仓触发状态由用户按自己的规则确认。无持仓时显式传空数组。底仓用 core，主题用 satellite。

```json
{"day":"20260119","market_ok":false,"market_basis":"市场权限待复核","overlap_ok":false,
 "nav":96,"peak":100,"max_drawdown_pct":4,"cooldown_until":null,"cash":1000,"remaining_risk":10,
 "positions":[{"code":"515170.SH","book":"satellite","logic_failed":false,"stop_close":1.0,
 "risk_failed":false,"review_on":"20260120","available_qty":0,"lots":[{"bought_on":"20260119","qty":100}]}]}
```

独立 risk 同样接收 --products 文件。仅核查登记为境内股票 ETF、T+1 且上市有效的品种。可卖上限取账户可卖份额与昨日及更早买入的剩余份额较小值。用当日收盘与 stop_close 比较，逻辑证伪仍由人确认。没有账户时不假定空仓。

plan 支持 code、industry、coverage（direct、proxy、unavailable、unknown）、source（可核验产品依据）、known_on（依据可知日，保守要求早于观察日）、expires（计划到期日）、total_cost（含费支出）、stress_loss（含跳空和无法卖出的压力损失）、logic_exit、price_exit、risk_exit、execution（最早买卖时点、流动性及不可成交处理）。后三类退出均需写清触发条件。仅直接覆盖且各项齐全时可送人工复核。脚本不读取券商账户。
