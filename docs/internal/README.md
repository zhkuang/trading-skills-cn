# Documentation Directory

This directory contains project-wide documentation, revision histories, and improvement records.

## A 股主题研究与 ETF 参与决策

当前规划见[第三轮改造方案与各阶段收敛标准](china-desk-v3.md)、[实施与验收记录](cases/desk-v3-acceptance.md)和[逐次产品映射](cases/desk-v3-mapping.md)。第二轮定时任务已暂停，第三轮正式试验须先通过真实预演。

第二轮定时任务已暂停，尚无正式样本。保留[原改造方案](china-desk-v2.md)和[登记、演练及接口实测记录](cases/desk-v2-acceptance.md)供复核。

日常从[第七阶段盘后工作台](cases/phase7-desk.md)进入。先查存量风险，再封存信息提名、扫描行业、记录选择或跳过，五日后复查。附独立技能包的安装和验收方法。

[第六阶段双路径发现复盘](cases/phase6-results.md)和[检验登记](cases/phase6-registration.md)。20 个交易日先封存信息提名，再独立扫描 31 个行业。合并名单捕获 48 段中的 7 段，四次信息先行均未达到五日目标。

[第五阶段汽车零售复盘](cases/phase5-review.md)和[检验登记](cases/phase5-registration.md)连续六个月对照月内预估、月度分析与销量排名，核对价格、库存和汽车 ETF。三次超过预估中，仅一次随后五日跑赢沪深 300。

[第四阶段复盘](cases/phase4-review.md)和[事前登记](cases/phase4-registration.md)记录 12 期对照。引用旧案例后改判三次，未显示稳定优势。可查[初判](cases/phase4/initial.json)、[经验卡](cases/phase4/memory-v1.json)和[复核](cases/phase4/review.json)。

[第三阶段研究复盘](cases/phase3-review.md)及[检验登记](cases/phase3-registration.md)包括两个时间窗、互换便利与地方化债案例。

[第二阶段跨案例复盘](cases/phase2-review.md)可对照[事前登记](cases/phase2-registration.md)与[政策及产品证据](cases/phase2-evidence.md)，核查房地产、服务消费与计算机三例及 31 行业换期扫描。

先看[家电以旧换新 · 阶段验收与复盘](cases/appliances-stage1.md)，再查[产业传导与反证](cases/appliances-evidence.md)及[原始登记](cases/appliances-2024.md)。[命令与离线回放说明](../../scripts/cn_market/README.md)涵盖取数、本地批次、逐日判断和模拟退出。自有数据仅在本地生成。

先读[总体方案](china-market-research.md)，了解每天如何发现机会、检查风险、跟踪退出和复盘。实现时查阅[工程适配评估](china-market-assessment.md)和[技能与工作流清单](china-skill-matrix.md)。

数据交接见[基础数据适配与本地数据池衔接](china-data-adaptation.md)，包括首个案例、数据池最小交接要求和待核问题。数据源见 [Tushare 网关实测](tushare/README.md)。用浏览器打开[离线接口查询页](tushare/explorer.html)，可按中文名、接口名或字段查看请求参数、返回列、频率限制和失败记录。

独立数据项目见 [Tushare 本地历史库开源选型](tushare/local-archive-selection.md)，包含历史回补、每日更新、数据存储与迁移建议。

## Directory Structure

```
docs/internal/
├── README.md (this file)
├── china-market-research.md
├── china-data-adaptation.md
├── china-market-assessment.md
├── china-skill-matrix.md
├── tushare/
├── edge_candidate_agent_design.md
├── edge-institutionalization-process.md
├── kanchi-dividend-skills-runbook.md
└── revisions/
    ├── bubble-detector-v2.0-revision.md
    ├── Breadth Chart Analyst Skill_IMPROVEMENTS_v2.0.md
    └── edge_daily_idea_to_strategy_seed_agent_design_archive_2026-02-23.md
```

## `revisions/`

Contains detailed revision and improvement records for each skill.

### Files:

- **`bubble-detector-v2.0-revision.md`** - Comprehensive improvement summary for Bubble Detector skill v2.0
  - Problems identified (4 key issues)
  - Solutions implemented
  - Comparison of improvements (10 points → 3 points case study)
  - Important lessons learned
  - Next steps

## Usage

When making significant improvements to a skill:

1. Document the revision in `revisions/[skill-name]-[version]-revision.md`
2. Include:
   - Problems identified
   - Solutions implemented
   - Before/after comparison
   - Lessons learned
3. Reference the revision document in the skill's main documentation if needed

## Related Directories

- `/[skill-name]/references/` - Skill-specific reference materials
- `/[skill-name]/SKILL.md` - Main skill definition (auto-loaded by Claude Code)

## Runbooks

- **`kanchi-dividend-skills-runbook.md`** - 運用順序固定用の手順書
  - 3スキルの実行順序 (`SOP -> 監視 -> 税務/口座配置`)
  - 日次/週次/月次/四半期/年次の運用リズム
  - スキル間の入力/出力受け渡し
- **`edge-institutionalization-process.md`** - エッジのインスティチューション化手順
  - `観察 -> 抽象化 -> 戦略化 -> パイプライン` の分業フロー
  - 進級ステート（Hint/Ticket/Concept/Draft/Candidate/Live）
  - Concept/Draft/Pipeline/Promotion のゲート基準
