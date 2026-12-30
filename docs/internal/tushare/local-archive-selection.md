# Tushare 本地历史库开源选型

2026-12-30 · 选型建议，尚未部署。目标是单独建一个数据项目，由它负责历史回补、持续采集、查漏和版本管理。研究项目按数据集与版本读取，日后更换研究框架或数据通道时保留历史库。

与当前[研究工程的数据交接约定](../china-data-adaptation.md)一致，优先导出一份批次清单和一组只读数据文件。清单逐表声明来源、版本、时间边界、单位、分区、行数、校验值和未取到的范围。研究工程可直接冻结这批输入，不需要连接正在写入的库。

**建议先试 [CNEquity 仓库里的 EquityLake Core](https://github.com/rootSunc/CNEquity/blob/ca13fbc4c4975b271e37491c84f2c5a62bcf3d41/src/equitylake_core/README.md)，独立编写 Tushare 采集配置和少量专用采集器。** 当前最值得复用的部分是分区、缺口、修订和快照管理。若只想快速跑通部分常用行情，可直接试 [zer0share](https://github.com/zer0quant/zer0share)。对照[这张卡的实测](README.md)，未发现一个能直接覆盖全部可取历史、适配这条网关并自动跑到安全吞吐上限的成品。

## 一、对照源码后的候选

通过 GitHub 搜索并阅读二十余份项目说明，重点核对下列项目的采集、存储或恢复代码。链接尽量固定到查看过的提交。数量按指定目录或源码静态统计，不代表在本机运行成功。本轮没有安装项目、执行外部代码或向这些项目提供凭据。

| 项目 | 实际能解决的问题 | 采用时的缺口 |
|---|---|---|
| [CNEquity / equitylake-core](https://github.com/rootSunc/CNEquity/blob/ca13fbc4c4975b271e37491c84f2c5a62bcf3d41/src/equitylake_core/pyproject.toml) · Apache-2.0 | [独立发布的引擎](https://pypi.org/project/equitylake-core/)支持不可变 Parquet 分区、版本快照、[覆盖与缺口](https://github.com/rootSunc/CNEquity/blob/ca13fbc4c4975b271e37491c84f2c5a62bcf3d41/src/equitylake_core/coverage.py)、[原始响应归档](https://github.com/rootSunc/CNEquity/blob/ca13fbc4c4975b271e37491c84f2c5a62bcf3d41/src/equitylake_core/raw_store.py)和[跨进程限速](https://github.com/rootSunc/CNEquity/blob/ca13fbc4c4975b271e37491c84f2c5a62bcf3d41/src/equitylake_core/rate_limit.py)。另有可选只读网页 | 整套 CNEquity 以多来源 A 股研究为主，部分 [Tushare 回补](https://github.com/rootSunc/CNEquity/blob/ca13fbc4c4975b271e37491c84f2c5a62bcf3d41/src/cnequity/steps/tushare_fill.py)会跳过其他来源已有的键。要保留完整 Tushare 原貌，应建独立数据集。引擎需要自己登记数据集、日历、来源和调度 |
| [zer0share](https://github.com/zer0quant/zer0share/blob/2ef12af00e85e9a69d57c35d6c47baf8952b1b16/LICENSE) · MIT | [行情采集](https://github.com/zer0quant/zer0share/blob/2ef12af00e85e9a69d57c35d6c47baf8952b1b16/zer0share/sources/tushare.py)中有 34 个不同的直接 SDK 调用名，另含 [2 个新闻接口](https://github.com/zer0quant/zer0share/blob/2ef12af00e85e9a69d57c35d6c47baf8952b1b16/zer0share/news/specs.py)。有 ETF、期货、期权、[定时调度](https://github.com/zer0quant/zer0share/blob/2ef12af00e85e9a69d57c35d6c47baf8952b1b16/zer0share/scheduler.py)、Docker 和质检。新闻会按行数上限拆分时间窗 | 36 个名字中有 35 个在我们此前拿到过数据。股票和 ETF 分钟主路径用 RiceQuant。[日任务](https://github.com/zer0quant/zer0share/blob/2ef12af00e85e9a69d57c35d6c47baf8952b1b16/zer0share/sync/_jobs.py#L128-L175)遇空也会推进日期。[新闻任务](https://github.com/zer0quant/zer0share/blob/2ef12af00e85e9a69d57c35d6c47baf8952b1b16/zer0share/news/syncer.py#L63-L116)在最小窗口仍触顶时会警告，但可能把当天标为完成。不能照搬完成条件 |
| [wtx17/tushare-fetcher](https://github.com/wtx17/tushare-fetcher/blob/4235b1c6215b224a85050f0c7b0df25310e6fa22/README.md) · 未见根目录许可证 | 默认网关与用户提供的相同。[13 个数据集](https://github.com/wtx17/tushare-fetcher/blob/4235b1c6215b224a85050f0c7b0df25310e6fa22/_specs.py)覆盖财报、股东、行业、行情、日历。[分页代码](https://github.com/wtx17/tushare-fetcher/blob/4235b1c6215b224a85050f0c7b0df25310e6fa22/_client.py#L244-L319)处理跨页分组不稳定，[同步代码](https://github.com/wtx17/tushare-fetcher/blob/4235b1c6215b224a85050f0c7b0df25310e6fa22/_sync.py)记录修订待办和上次完成位置 | README 说明请求串行。研究需保留修订前版本，不能只留下最新行。适合参考网关行为和故障案例，未确认授权前不复制源码 |
| [KAKIQUANT/tushare_integration](https://github.com/KAKIQUANT/tushare_integration/blob/f1e59696aaf7fa7aa8f663b21de0bdf365795d2d/LICENSE) · MIT | 96 个数据定义 YAML，股票 72、指数 17、期货 7。文件名中有 81 个与本次官方接口清单完全一致。[日线定义](https://github.com/KAKIQUANT/tushare_integration/blob/f1e59696aaf7fa7aa8f663b21de0bdf365795d2d/tushare_integration/schema/stock/quotes/daily.yaml)明确依赖、主键、列类型，适合参考如何批量登记 | [配置](https://github.com/KAKIQUANT/tushare_integration/blob/f1e59696aaf7fa7aa8f663b21de0bdf365795d2d/tushare_integration/settings.py#L16-L21)中的积分频率表不能直接用于这张卡。定义文件存在也不证明接口仍可用。ETF、公告和政策需另补 |
| [tycallen/TushareDB](https://github.com/tycallen/TushareDB/blob/b7cd84f7d23c9fee1eb928106612955cd790a793/src/tushare_db/tushare_fetcher.py#L78-L96) | 支持自定义代理地址、[逐接口限速](https://github.com/tycallen/TushareDB/blob/b7cd84f7d23c9fee1eb928106612955cd790a793/src/tushare_db/tushare_fetcher.py#L244-L277)、DuckDB 本地读写、[日常更新](https://github.com/tycallen/TushareDB/blob/b7cd84f7d23c9fee1eb928106612955cd790a793/scripts/update_daily.py) | [初始化](https://github.com/tycallen/TushareDB/blob/b7cd84f7d23c9fee1eb928106612955cd790a793/scripts/init_data.py#L32-L50)中股票日线从 2000 年开始，拉最早历史需重定起点。SDK 版本与鉴权格式也要复核。README 写 MIT，[许可证文件](https://github.com/tycallen/TushareDB/blob/b7cd84f7d23c9fee1eb928106612955cd790a793/LICENSE)为 Apache-2.0 |
| [stock-sync-tushare](https://github.com/just-a-stone/stock-sync-tushare/blob/685307756c4d4bbeb00c1b22956fa61b01d5a906/README.md) · 未见根目录许可证 | [回补](https://github.com/just-a-stone/stock-sync-tushare/blob/685307756c4d4bbeb00c1b22956fa61b01d5a906/stock_sync/sync/backfill.py)、[缺口检查](https://github.com/just-a-stone/stock-sync-tushare/blob/685307756c4d4bbeb00c1b22956fa61b01d5a906/stock_sync/sync/consistency.py)、PostgreSQL 与 TimescaleDB，适合已有数据库运维环境的 A 股日频用户 | 日频范围较窄，部分概念成分仍需远程获取。当前需求还包括分钟、文本和多市场，暂不引入常驻数据库服务 |

也看了 [qteasy](https://github.com/shepherdpp/qteasy/blob/master/qteasy/core.py)、[tutake](https://github.com/WittFan/tutake/blob/5c46967b797c8ba21ab39f27c062dae2c130a8ac/tutake/api/ts/tushare_base.py)、[TuAlpha](https://github.com/joshuaxql/tualpha/blob/e45f2030ff6f27ae75dc5c1e0299594c916f413a/src/tualpha/data/bundle/manager.py) 和 [tushare2doris](https://github.com/xtuyaowu/tushare2doris/blob/b26022bd53d77d1b048dbb95914ccfe58ad79afa/README.md)。它们分别可参考批量回补、兼容查询、不可变版本发布及数据库导入。本轮按独立数据管理、单机迁移和长期维护成本筛选，暂不把策略平台或额外数据库集群作为前置条件。

## 二、全历史要怎样定义

把本次[接口目录](official-catalog.md)作为逐项验收清单。293 个官方数据接口中，220 个曾返回非空数据，其余 73 个保留待核原因和复测计划。另有 3 个目录外名字曾返回数据。一次成功只证明样本能取到。先为每个接口登记历史能力、最早可查日期、日期含义、请求粒度、主键、更新规律、行数上限、权限及空结果怎么判断。

| 类型 | 历史回补方式 | 以后怎么维护 |
|---|---|---|
| 股票、ETF、指数日线，复权、限价、资金流 | 先建各市场日历和含退市证券的历史名单。优先按交易日取全市场，超限再分页或切分。原始价、复权因子分开 | 收盘后按接口到达时间更新，核对停牌、更码、行数与缺口。重读近期分区检查修订 |
| 股票、ETF、期货等历史分钟 | 按市场、标的、频率、起止时间切片。滚动范围先抢救最早会过期的窗口。验证交易时段、夜盘、边界重复和截断 | 每日补前一交易时段并检查漏分钟。不同频率的供应商原表与本地合成表分开登记 |
| 财报、持仓、分红等 | 按报告期拉基线，再按公告或修订日找变更。同一报告期保留多个披露版本 | 新公告触发历史分区重查，定期轮查旧期。保留报告期、公告时间、首次观察时间和修订版本 |
| 指数成分、行业、ETF 篮子、规模 | 区分有效区间、定期权重、每日清单及仅当前快照。保留已退出成分和历史代码 | 每天留存当前状态，记录生效和退出日期。无历史版本时不倒推过去 |
| 新闻、政策、公告 | 按来源与时间窗取数，触顶拆窗，重叠核对。保存接口返回的正文、标题、链接和时间精度 | 自然日含周末运行，回查迟到记录。未知空窗待核。公告 PDF 是链接指向的另一批文件，另记下载状态、来源授权和容量 |
| 宏观、海外、低频数据 | 按各自日历、统计期、发布日期拉取。修订前版本若来源未提供，记录缺失 | 按发布节奏重查，维护新旧值和观察日期 |
| 只提供当前值的实时接口 | 同类历史接口能回补的单独登记。无法追溯的值从启用当天起自行留存 | 需要盘中序列时按许可在盘中采样。仅每天收盘抓一次无法复原盘中历史 |

**先启用每日采集，再用剩余资源回补旧数据。** 每个数据集报告最早已核实日期、连续覆盖到哪天、跳过的空档及原因。部分数据早已归档，部分还在回填，两者可以同时存在。不要用“最近一次请求成功”代表整张表齐全。

## 三、家用服务器怎么存

建议让一个采集服务管理一个数据根目录。最初在本地写入，迁移后只在服务器上写。上层研究只读已发布版本。目录内部沿用[引擎已有设计](https://github.com/rootSunc/CNEquity/blob/ca13fbc4c4975b271e37491c84f2c5a62bcf3d41/docs/zh/architecture/overview.md#lake-layout)，避免自行发明一套文件注册机制。

| 内容 | 存放方式 | 理由 |
|---|---|---|
| 原始响应、原始文本、可取的附件 | 脱敏压缩归档，按内容摘要去重。PDF 等已压缩文件单独存 | 日后发现字段转换错误可离线重建。只保留数据和脱敏参数，不保存凭据和完整请求头 |
| 正式研究表 | Parquet 列式文件，DuckLake 管快照，SQLite 存目录，DuckDB 查数据 | 行情按时间段，分钟按市场和时间再视规模分桶，财报按报告期，事件按发布时间。日请求和物理文件不必一一对应，避免每股每天一个小文件。参见 [DuckDB 分区建议](https://duckdb.org/docs/stable/data/partitioning/partitioned_writes) |
| 文本检索 | 正文与时间元数据正式入表，按需要加可重建的全文索引 | 研究可以按时间、发布者和主题查找，不依赖几百万个散文件 |
| 进度与质量 | 用核心组件的覆盖记录和任务清单，另记网关配额、失败原因、校验摘要 | 区分已完整、确认为空、疑似截断、部分完成和待复测。异常重跑不重复入库 |
| 对外查询 | 服务器本地只读 SQL、网页或只读接口。每次研究记录数据集版本和时间边界 | 防止读取下载中的分区或混入后续修订。固定快照保证可重复读取，历史上何时可知还要靠发布时间和修订证据判断 |

**搬迁与备份。** 首次部署前在相同文件系统内测试引擎需要的硬链接、锁和数据库扩展。迁移时暂停写入，复制完整数据根目录，包括目录库、已发布分区、原始归档、恢复进度和版本信息。配置和密钥单独部署。新机离线核对清单、文件摘要、抽样查询和一次中断续跑，再切换每日任务。引擎[重定位数据目录](https://github.com/rootSunc/CNEquity/blob/ca13fbc4c4975b271e37491c84f2c5a62bcf3d41/src/equitylake_core/catalog.py#L405-L415)有实现依据，跨系统迁移仍要实测。[内置元数据备份](https://github.com/rootSunc/CNEquity/blob/ca13fbc4c4975b271e37491c84f2c5a62bcf3d41/src/cnequity/storage/meta_backup.py#L1-L18)不含正式 Parquet 表，需另做独立数据副本。不要让两台机器同时写共享盘上的目录库。

## 四、如何尽量跑满可用额度

**以每分钟通过校验的新数据量和已完成分片数优化速度。** 先减少请求总数，再调并发。同一交易日能一次拿全市场，就无需按每只股票各请求一次。单接口有单独上限时，用其他可用任务填充剩余能力。

1. **统一计数。** 这张卡响应头给出总额度 500、IP 额度 500、普通类 200，刷新现象与分钟窗口一致，不能相加。另有各接口的分钟、日次、行数和权限限制。比如[指数公告](https://tushare.pro/document/2?doc_id=460)官方标明每分钟 50 次、每天 1000 次。官方[权限表](https://tushare.pro/document/1?doc_id=290)和代理实测分别记录，不以积分推算代理承诺。
2. **逐步升速。** 用真实待下载分片做测试。统一调度器按可用配额平滑发放请求，初期保守，观察成功吞吐、响应耗时、剩余额度、错误率和写盘积压后提高并发。并发初值可按目标每秒请求数乘平均响应秒数估算，实际发出频率始终受所有适用配额约束。此前最密集的 60 秒只发起 59 次，尚未测得长期上限。
3. **只为可靠结果推进进度。** 检查 HTTP 和业务码。429 按提示冷却，503、超时与连接错误退避重试，持续异常降低速率并隔离故障接口。业务码 0 仍需核对所需列、日期、行数、分页边界与自然键。新闻空表和最小窗口仍触顶都不能直接标完成。
4. **日更优先。** 对当天任务、即将过期的历史和异常重查留出调度空间。剩余资源持续回补多年历史。任务重启只重做未完成分片。对长期不可用的接口列明原因并周期复测，不能让它阻塞其他数据。
5. **单独估计分钟与附件。** 以 5000 只证券、每年 240 个交易日、每个交易日 240 根一分钟柱为示意，一年约 2.88 亿行。按每次 8000 行且页页满载，至少 3.6 万次请求。若实际稳定 200 次/分钟，光这部分理论下限约 3 小时。未计空档、停牌、重试及日期切片。这只是工作量示例，不能外推全库耗时。先实测不同年份分片的压缩字节、请求数和有效吞吐，再按实际标的存续期汇总，并单列原始归档、旧版、临时空间和备份。

## 五、开工前最小验证

建独立仓库，首轮只验证几种差异最大的取数方式。下列样本用于验收方案，不缩减最终归档范围。

| 验证 | 通过条件 |
|---|---|
| 网关与历史覆盖 | [CNEquity 的客户端](https://github.com/rootSunc/CNEquity/blob/ca13fbc4c4975b271e37491c84f2c5a62bcf3d41/src/cnequity/sources/tushare.py#L146-L225)支持基础地址 JSON POST，仍需核验本卡业务码、分页、响应头与字段变化。用 2024-07-25 的日线、停牌和更码样本验证分页、去重与分母 |
| 保存多种表 | 用 `stk_mins` 测大表，`etf_sz_cons` 测每日篮子，`fund_portfolio` 测同一报告期两版披露，`news` 和 `anns_d` 测正文、缺失时间及异常空窗 |
| 恢复与幂等 | 请求中断、写入中断、反复执行同一天、字段变化、历史修订后，旧快照仍可读，缺口能准确定位且补齐，主键不重复 |
| 容量与日更 | 采样普通交易日、活跃交易日、财报季及休市日，测出有效行数/分钟、压缩体积、日增量和失败分布。历史回补过程中连续完成日更并能追补一次漏跑 |
| 迁移 | 复制到另一目录后断开旧路径，离线重读同一快照并恢复未完成任务。验证数据备份可恢复，不能只验证目录库 |

如果试验表明核心引擎的注册、扩展依赖或跨系统迁移代价过高，再改为直接管理 Parquet、SQLite 任务表和 DuckDB 查询。优先保留与引擎无关的采集参数、原始响应和验收规则。这样可以更换存储实现，避免重拉全部历史。
