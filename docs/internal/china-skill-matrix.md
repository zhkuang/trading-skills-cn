# 中国市场适配清单

本清单是[总体方案](china-market-research.md)的能力索引。实现边界见[工程适配评估](china-market-assessment.md)。基于 `bb99b25c` 的静态评估，技能名链接到源说明，依赖列取自 `skills-index.yaml`，仅列声明的外部集成，省略本地文件、用户输入与计算。星号标记必需项。未声明外部集成也可能使用美国默认值或依赖上游。

A 表示优先复用方法，B 表示保留主体并改造输入或规则，C 表示重建核心数据或决策逻辑，D 表示保留原用途、暂不移植。分组与优先级相互独立，均未经中国市场运行验收。

| 领域 | A 复用 | B 改造 | C 重建 | D 暂缓 | 合计 |
|---|---:|---:|---:|---:|---:|
| 市场环境 | 0 | 9 | 5 | 3 | 17 |
| 核心组合 | 0 | 0 | 2 | 0 | 2 |
| 红利收入 | 0 | 4 | 1 | 2 | 7 |
| 波段机会 | 0 | 6 | 2 | 1 | 9 |
| 交易计划 | 0 | 6 | 1 | 2 | 9 |
| 交易记忆 | 2 | 4 | 0 | 0 | 6 |
| 策略研究 | 13 | 9 | 4 | 1 | 27 |
| 进阶策略 | 0 | 3 | 3 | 2 | 8 |
| 工具与导航 | 4 | 2 | 2 | 1 | 9 |
| 合计 | 19 | 43 | 20 | 12 | 94 |

## 首轮从哪些技能借用方法

按研究问题选取方法，先用快照和人工复核验证必要性。下表中的原版技能不要求全部安装或迁移。

| 研究问题 | 优先参考 | 本轮保留的能力 |
|---|---|---|
| 当时能看到什么 | `data-quality-checker`、`lookahead-bias-tester` | 历史成员、可用时间、未来数据扰动检查 |
| 哪条路径先发现 | `market-news-analyst`、`market-breadth-analyzer`、`relative-strength-ranker` | 分别保留信息与市场候选及首次出现时刻 |
| 行情发展到哪里 | `theme-detector`、`trade-hypothesis-ideator` | 受益路径、扩散、竞争解释、反证和时限 |
| 是否可以新增风险 | `exposure-coach`、`drawdown-circuit-breaker`、`pre-trade-discipline-gate` | 市场、账户、单次参与分别判断。受限时仍继续研究与已有持仓管理 |
| 何时退出、能否执行 | `exit-manager`、`failed-rally-screener`、`breakout-breadth-analyzer`、`execution-feasibility-analyzer` | 验证行情转弱的候选指标，分别记录触发、可执行与实际结果。原始参数不直接启用 |
| 方法与执行各错在哪里 | `strategy-research-journal`、`trader-memory-core`、`signal-postmortem` | 研究试验和交易执行分账，用案例编号关联 |

## 14 条工作流

| 工作流 | 建议 | 处理方式 |
|---|---|---|
| [market-regime-daily](../../workflows/market-regime-daily.yaml) | 重建 | 先输出沪深广度与行业扩散，验证前不沿用仓位建议。 |
| [multi-asset-opportunity-daily](../../workflows/multi-asset-opportunity-daily.yaml) | 拆分 | 抽出主题、假设和记录，国内市场与海外背景分别标注，暂不接仓位。 |
| [strategy-research-pipeline](../../workflows/strategy-research-pipeline.yaml) | 改造 | 重用候选、提示、评审流程，外接实际回测并校验数据与策略版本。 |
| [trade-memory-loop](../../workflows/trade-memory-loop.yaml) | 改造 | 增加主题观察、放弃、不可参与及反例记录，研究样本与实际交易分账。 |
| [monthly-performance-review](../../workflows/monthly-performance-review.yaml) | 改造 | 区分假设命中、ETF 可参与和实际账户损益。 |
| [portfolio-holdings-review](../../workflows/portfolio-holdings-review.yaml) | 改造 | 增加人民币 ETF 持仓导入和拒绝错币种的测试。 |
| [core-portfolio-weekly](../../workflows/core-portfolio-weekly.yaml) | 改造 | 等本地持仓、分配与记忆接口稳定后再接。 |
| [swing-opportunity-daily](../../workflows/swing-opportunity-daily.yaml) | 改造 | 等个股池、风控和计划工具支持沪深交易规则后再开。 |
| [earnings-weekly](../../workflows/earnings-weekly.yaml) | 重建 | 重建披露时间线和事件分组，再连接日历与报告。 |
| [kanchi-dividend-weekly](../../workflows/kanchi-dividend-weekly.yaml) | 重建 | 国内红利研究需独立财务和分配口径。 |
| [stockbee-20pct-study-daily](../../workflows/stockbee-20pct-study-daily.yaml) | 重建 | 按市场制度重定义异常波动及后续窗口。 |
| [stockbee-ep-daily](../../workflows/stockbee-ep-daily.yaml) | 改造 | 本地催化剂分类与可成交日替换原路径。 |
| [stockbee-fluency-loop](../../workflows/stockbee-fluency-loop.yaml) | 改造 | 在本地形态、未来收益标签和样本册就绪后复用。 |
| [shapiro-contrarian](../../workflows/shapiro-contrarian.yaml) | 保留 | 美国 COT 与期货合约路径暂不移植。 |

## 市场环境 · `market-regime`

| 技能 | 组 | 外部集成 | 本土化要点 |
|---|:---:|---|---|
| [breadth-chart-analyst](../../skills/breadth-chart-analyst/SKILL.md) | B | — | 替换图表布局、色义和坐标识别，优先以原始数据核图。 |
| [breakout-breadth-analyzer](../../skills/breakout-breadth-analyzer/SKILL.md) | B | `fmp` | 只用已结束观察窗口的结果，替换 XNYS，封板成交不确定时单列，验证信号滞后与成本。 |
| [downtrend-duration-analyzer](../../skills/downtrend-duration-analyzer/SKILL.md) | B | `fmp*` | 换指数、交易日和历史分布，按本地样本重算持续时间。 |
| [ftd-detector](../../skills/ftd-detector/SKILL.md) | B | `fmp*` | 替换指数和量能口径，按不同涨跌幅制度验证跟进日。 |
| [ibd-distribution-day-monitor](../../skills/ibd-distribution-day-monitor/SKILL.md) | B | `fmp*` | 改指数成交额与交易日逻辑，重估计数窗口和阈值。 |
| [market-environment-analysis](../../skills/market-environment-analysis/SKILL.md) | B | `websearch*` | 替换检索清单、行业基准、交易时段和政策来源。 |
| [market-news-analyst](../../skills/market-news-analyst/SKILL.md) | B | `websearch*` | 接入中文公告、政策与产业来源，保留首次发布时间、转载链和反证。 |
| [news-reaction-failure-analyzer](../../skills/news-reaction-failure-analyzer/SKILL.md) | B | `fmp*`, `websearch*` | 增加跨日、停牌及涨跌停反应窗口，区分未反应和不能成交。 |
| [sector-analyst](../../skills/sector-analyst/SKILL.md) | B | — | 固定行业分类版本、图例、基准和权重，增加中文读图样例。 |
| [exposure-coach](../../skills/exposure-coach/SKILL.md) | C | — | 保留多输入和置信度报告，重做风险分级，验证前关闭仓位映射。 |
| [macro-regime-detector](../../skills/macro-regime-detector/SKILL.md) | C | `yfinance*`, `fmp` | 重建境内规模、集中度、信用与股债指标，海外变量单列。 |
| [market-breadth-analyzer](../../skills/market-breadth-analyzer/SKILL.md) | C | `public_csv*` | 从历史成员逐日重算广度和基准背离，移除外部美股预计算信号。 |
| [market-top-detector](../../skills/market-top-detector/SKILL.md) | C | `fmp*`, `public_csv` | 重建高位风险因子，不能把缺失的美股期权指标当中性。 |
| [uptrend-analyzer](../../skills/uptrend-analyzer/SKILL.md) | C | `public_csv*` | 自算全市场和分行业趋势比例，替换 11 板块及周期防御分组。 |
| [cot-contrarian-detector](../../skills/cot-contrarian-detector/SKILL.md) | D | `fmp*` | 美国 COT 可作境外背景，国内期货持仓需单独定义覆盖范围。 |
| [crypto-regime-analyzer](../../skills/crypto-regime-analyzer/SKILL.md) | D | `coingecko*`, `binance_funding` | 独立资产市场，不进入 A 股默认路由。 |
| [us-market-bubble-detector](../../skills/us-market-bubble-detector/SKILL.md) | D | — | 保留美国环境参考，国内泡沫诊断须另做指标和验证。 |

## 核心组合 · `core-portfolio`

| 技能 | 组 | 外部集成 | 本土化要点 |
|---|:---:|---|---|
| [portfolio-manager](../../skills/portfolio-manager/SKILL.md) | C | `alpaca` | 新增人民币持仓导入，区分 ETF、权益、现金、可卖量和成本口径。 |
| [us-undervalued-growth-screener](../../skills/us-undervalued-growth-screener/SKILL.md) | C | `fmp`, `alternate_market_data`, `sec_edgar*`, `company_ir*`, `official_macro*` | 如需个股研究，另建国内披露和估值模型，替换 SEC 与美股筛选池。 |

## 红利收入 · `dividend-income`

| 技能 | 组 | 外部集成 | 本土化要点 |
|---|:---:|---|---|
| [dividend-growth-pullback-screener](../../skills/dividend-growth-pullback-screener/SKILL.md) | B | `fmp*`, `finviz` | 使用除息和分红事件，重新验证股息率、成长及回撤阈值。 |
| [dividend-growth-ranker](../../skills/dividend-growth-ranker/SKILL.md) | B | `fmp_mcp` | 重定义常规与特别分红、年度归属和缺年处理，再复用排名。 |
| [kanchi-dividend-review-monitor](../../skills/kanchi-dividend-review-monitor/SKILL.md) | B | `fmp` | 按国内分配公告、实施和财报节点更新复核条件。 |
| [value-dividend-screener](../../skills/value-dividend-screener/SKILL.md) | B | `fmp*`, `finviz` | 以本地财报和行业估值分位替换美国筛选条件。 |
| [kanchi-dividend-sop](../../skills/kanchi-dividend-sop/SKILL.md) | C | `fmp` | 重新定义利润分配、财务质量与红利组合流程。 |
| [japan-trader-tax-guide](../../skills/japan-trader-tax-guide/SKILL.md) | D | — | 日本居民税务场景单独保留。 |
| [kanchi-dividend-us-tax-accounting](../../skills/kanchi-dividend-us-tax-accounting/SKILL.md) | D | — | 不映射美国账户和税务规则，国内税务独立评估。 |

## 波段机会 · `swing-opportunity`

| 技能 | 组 | 外部集成 | 本土化要点 |
|---|:---:|---|---|
| [breakout-trade-planner](../../skills/breakout-trade-planner/SKILL.md) | B | — | 计划增加最小申报量、隔夜跳空、封板和不能当日卖出情景。 |
| [relative-strength-ranker](../../skills/relative-strength-ranker/SKILL.md) | B | `fmp`, `fmp_mcp` | 复用离线排名器，换基准和证券池，单独检验短历史与复权。 |
| [stockbee-exhaustion-hammer-screener](../../skills/stockbee-exhaustion-hammer-screener/SKILL.md) | B | `fmp*` | 重新验证跌停、复牌和除权形成的形态，替换流动性过滤。 |
| [stockbee-momentum-burst-screener](../../skills/stockbee-momentum-burst-screener/SKILL.md) | B | `fmp*` | 用收益分位与成交额替代固定美元涨幅，区分板块制度。 |
| [vcp-intraday-entry](../../skills/vcp-intraday-entry/SKILL.md) | B | — | 按沪深分段时段重新对齐分钟线及同时间段量比，日频版暂缓。 |
| [vcp-screener](../../skills/vcp-screener/SKILL.md) | B | `fmp*` | 重写股票池、量价与相对强度输入，验证限价对收缩形态的影响。 |
| [canslim-screener](../../skills/canslim-screener/SKILL.md) | C | `fmp*` | 业绩披露、机构参与、市场方向都需重建，本地验证成长标准。 |
| [theme-detector](../../skills/theme-detector/SKILL.md) | C | `fmp`, `finviz` | 建立按日期生效的主题证据、行业、指数和 ETF 映射，新增历史入口。 |
| [finviz-screener](../../skills/finviz-screener/SKILL.md) | D | `finviz` | 网站 URL 构造器保留原用途，国内筛选走结构化条件。 |

## 交易计划 · `trade-planning`

| 技能 | 组 | 外部集成 | 本土化要点 |
|---|:---:|---|---|
| [drawdown-circuit-breaker](../../skills/drawdown-circuit-breaker/SKILL.md) | B | — | 按含浮盈亏的净值、资金进出、重叠风险及本地日历复核新增限制和恢复条件，区分空仓与未知。 |
| [exit-manager](../../skills/exit-manager/SKILL.md) | B | — | 分开记录逻辑、行情、风险退出与到期复核，保留触发、最早可卖时刻及实际成交结果。 |
| [position-sizer](../../skills/position-sizer/SKILL.md) | B | — | 保留风险预算数学，按品种数量步长、价格档位和可用余额重算。 |
| [pre-trade-discipline-gate](../../skills/pre-trade-discipline-gate/SKILL.md) | B | — | 增加规则版本、可交易状态、可卖数量和缺失数据阻断。 |
| [technical-analyst](../../skills/technical-analyst/SKILL.md) | B | `fmp` | 明确图表红绿色、周期、复权及基准，替换可选行情源。 |
| [volatility-target-sizer](../../skills/volatility-target-sizer/SKILL.md) | B | — | 改年化假设、人民币资金、数量步长及调仓成本。 |
| [us-stock-analysis](../../skills/us-stock-analysis/SKILL.md) | C | `websearch*` | 本地企业研究需另设披露来源、财报科目与行业比较模板。 |
| [contrarian-setup-gate](../../skills/contrarian-setup-gate/SKILL.md) | D | — | 依赖 COT 等特定上游，国内逆向信号先建立独立证据。 |
| [futures-position-sizer](../../skills/futures-position-sizer/SKILL.md) | D | — | 国内合约乘数、夜盘、保证金和换月需另建合约库。 |

## 交易记忆 · `trade-memory`

| 技能 | 组 | 外部集成 | 本土化要点 |
|---|:---:|---|---|
| [trade-performance-coach](../../skills/trade-performance-coach/SKILL.md) | A | — | 保留纪律与过程复盘，验证本地交易记录和成本单位。 |
| [weekly-performance-digest](../../skills/weekly-performance-digest/SKILL.md) | A | — | 复用汇总统计，核对本地周界、费用、币种和空仓周。 |
| [signal-postmortem](../../skills/signal-postmortem/SKILL.md) | B | `fmp` | 换本地价格与观察窗口，区分跳过、无法参与和信号失效。 |
| [stockbee-setup-fluency-trainer](../../skills/stockbee-setup-fluency-trainer/SKILL.md) | B | `fmp` | 以本地形态样本训练，按停复牌和成交可能性重算后续路径。 |
| [trade-hypothesis-ideator](../../skills/trade-hypothesis-ideator/SKILL.md) | B | — | 接受主题阶段和中文证据，隔离历史已知信息与事后结果。 |
| [trader-memory-core](../../skills/trader-memory-core/SKILL.md) | B | `fmp` | 校验数字代码、币种、持仓生命周期及价格适配，隔离不同市场状态。 |

## 策略研究 · `strategy-research`

| 技能 | 组 | 外部集成 | 本土化要点 |
|---|:---:|---|---|
| [backtest-expert](../../skills/backtest-expert/SKILL.md) | A | — | 复用评审方法，另附国内执行约束检查项。 |
| [blind-backtest-replication](../../skills/blind-backtest-replication/SKILL.md) | A | — | 冻结数据和规则版本，复用独立复现及差异定位。 |
| [edge-concept-synthesizer](../../skills/edge-concept-synthesizer/SKILL.md) | A | — | 保留假设、机制和失效条件，补中文样例。 |
| [edge-strategy-reviewer](../../skills/edge-strategy-reviewer/SKILL.md) | A | — | 保留过拟合审查，补交易制度、历史成分和成本项。 |
| [forward-test-designer](../../skills/forward-test-designer/SKILL.md) | A | — | 复用事前设计，按独立主题事件而非每天重复计数。 |
| [lookahead-bias-tester](../../skills/lookahead-bias-tester/SKILL.md) | A | — | 扰动未来成分、公告修订及复权数据，断言过去决策不变。 |
| [quant-method-selector](../../skills/quant-method-selector/SKILL.md) | A | — | 补充中国市场样本、基准和制度分段的选法。 |
| [residual-edge-analyzer](../../skills/residual-edge-analyzer/SKILL.md) | A | — | 使用同币种同口径基准，复用残差与稳定性统计。 |
| [strategy-ablation-analyzer](../../skills/strategy-ablation-analyzer/SKILL.md) | A | — | 复用逐项剔除比较，固定成本和基准。 |
| [strategy-pivot-designer](../../skills/strategy-pivot-designer/SKILL.md) | A | — | 保留研究停滞与方向复审方法，替换案例。 |
| [strategy-portfolio-analyzer](../../skills/strategy-portfolio-analyzer/SKILL.md) | A | — | 同币种净收益与日历对齐后复用组合比较，另查重叠暴露。 |
| [strategy-research-journal](../../skills/strategy-research-journal/SKILL.md) | A | — | 复用追加式试验日志，登记样本、失败尝试和留出集使用。 |
| [trading-strategy-auditor](../../skills/trading-strategy-auditor/SKILL.md) | A | — | 复用证据绑定与指标复算，另查本地成交模型是否成立。 |
| [cross-sectional-edge-miner](../../skills/cross-sectional-edge-miner/SKILL.md) | B | — | 复用分组与秩相关，核验市值时点、行业、停牌和次日开盘可得性。 |
| [edge-candidate-agent](../../skills/edge-candidate-agent/SKILL.md) | B | `fmp` | 参数化 SPY、价格和成交量门槛，以本地基准生成候选。 |
| [edge-hint-extractor](../../skills/edge-hint-extractor/SKILL.md) | B | — | 核查输入字段与本地时间，增加政策及产业证据来源。 |
| [edge-pipeline-orchestrator](../../skills/edge-pipeline-orchestrator/SKILL.md) | B | — | 修改上下游选择与工件校验，禁止意外回退美国默认值。 |
| [edge-signal-aggregator](../../skills/edge-signal-aggregator/SKILL.md) | B | — | 校准本地输入权重，剔除同源指数、ETF 和转载的重复证据。 |
| [edge-strategy-designer](../../skills/edge-strategy-designer/SKILL.md) | B | — | 使策略草案显式声明市场、数据时点和可执行规则。 |
| [manifoldbt-backtester](../../skills/manifoldbt-backtester/SKILL.md) | B | `manifoldbt*` | 先验引擎能否表达本地成交约束，不能覆盖时仅作理论基线。 |
| [rebound-episode-analyzer](../../skills/rebound-episode-analyzer/SKILL.md) | B | — | 按本地交易日、停牌和重复事件规则验证反弹分组与对照。 |
| [scenario-analyzer](../../skills/scenario-analyzer/SKILL.md) | B | `websearch*` | 更新中文来源、政策传导路径、产业链和反事实场景。 |
| [event-edge-miner](../../skills/event-edge-miner/SKILL.md) | C | — | 原版研究盈利惊喜，需重建预告、快报、正式披露与当时预期，政策事件另建。 |
| [execution-feasibility-analyzer](../../skills/execution-feasibility-analyzer/SKILL.md) | C | — | 扩展美元输入、账本及输出，建模可卖库存、涨跌停和报价不足。 |
| [stanley-druckenmiller-investment](../../skills/stanley-druckenmiller-investment/SKILL.md) | C | — | 重建多项上游与权重，国内模型独立验证。 |
| [stockbee-20pct-study](../../skills/stockbee-20pct-study/SKILL.md) | C | `fmp*`, `websearch` | 改为分板块、分制度的极端事件研究，避免按单一幅度筛选。 |
| [mt5-robot-tester](../../skills/mt5-robot-tester/SKILL.md) | D | — | 独立终端测试流程，首版不接。 |

## 进阶策略 · `advanced-satellite`

| 技能 | 组 | 外部集成 | 本土化要点 |
|---|:---:|---|---|
| [failed-rally-screener](../../skills/failed-rally-screener/SKILL.md) | B | `fmp` | 复用本地 CSV 路径，验证周线边界、除权与涨跌停。 |
| [pair-trade-screener](../../skills/pair-trade-screener/SKILL.md) | B | `fmp*` | 研究价差时重做复权和行业池，未验证融券条件时不推断双腿可交易。 |
| [stockbee-episodic-pivot-analyzer](../../skills/stockbee-episodic-pivot-analyzer/SKILL.md) | B | `fmp` | 替换催化剂分类和公告时间映射，验证连续封板情形。 |
| [earnings-trade-analyzer](../../skills/earnings-trade-analyzer/SKILL.md) | C | `fmp*` | 重建多次披露、首个可交易时点和封板后的事件评分。 |
| [institutional-flow-tracker](../../skills/institutional-flow-tracker/SKILL.md) | C | `fmp*` | 分开处理基金披露、ETF 份额、互联互通和两融，不能等同 13F。 |
| [pead-screener](../../skills/pead-screener/SKILL.md) | C | `fmp*` | 重定事件首发、预期、跳空截断和最早可参与日。 |
| [options-strategy-advisor](../../skills/options-strategy-advisor/SKILL.md) | D | `fmp` | 国内期权需独立合约、行权与保证金规则。 |
| [parabolic-short-trade-planner](../../skills/parabolic-short-trade-planner/SKILL.md) | D | `fmp*`, `alpaca` | 美国盘前做空路径不进国内默认流程。 |

## 工具与导航 · `meta`

| 技能 | 组 | 外部集成 | 本土化要点 |
|---|:---:|---|---|
| [dual-axis-skill-reviewer](../../skills/dual-axis-skill-reviewer/SKILL.md) | A | — | 增加中文触发、市场错配及数据偏差评审用例。 |
| [skill-designer](../../skills/skill-designer/SKILL.md) | A | — | 复用技能设计流程，补市场与语言声明。 |
| [skill-idea-miner](../../skills/skill-idea-miner/SKILL.md) | A | — | 复用开发辅助能力，中文日志识别与脱敏另测。 |
| [skill-integration-tester](../../skills/skill-integration-tester/SKILL.md) | A | — | 补本地输入输出契约和市场隔离测试。 |
| [data-quality-checker](../../skills/data-quality-checker/SKILL.md) | B | — | 沿用研究面板，增加单位、停牌、涨跌停、复权和 ETF 映射旁表校验。 |
| [trading-skills-navigator](../../skills/trading-skills-navigator/SKILL.md) | B | — | 增加中文意图、市场筛选、数据权限和无数据降级路由。 |
| [earnings-calendar](../../skills/earnings-calendar/SKILL.md) | C | `fmp*` | 区分预约、变更、预告、快报、正式报告和更正。 |
| [economic-calendar-fetcher](../../skills/economic-calendar-fetcher/SKILL.md) | C | `fmp*` | 引入境内官方发布日历，保存预定、实际发布时间和修订。 |
| [fxmacrodata-calendar](../../skills/fxmacrodata-calendar/SKILL.md) | D | `fxmacrodata` | 保留跨境宏观补充，先核覆盖范围再纳入国内流程。 |
