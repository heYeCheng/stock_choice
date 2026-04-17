# Sector Logic Engine 实施计划

**Created**: 2026-04-17  
**Based on**: 
- `docs/sector-logic-skill-refactor-tech-design-v4.md` (Backend Tech Design v4)
- `docs/sector-logic-frontend-design-v4.md` (Frontend Design v4)
- `.claude/reviews/REQUIREMENTS.md` (Requirements v1.3)

---

## 当前状态 (2026-04-17)

### 已完成

- [x] `.gitignore` 更新：添加 worktrees 和 gstack 规则
- [x] `SectorLogicSkillLoader` 实现与测试 (19 tests passing)
- [x] `FrameworkCache` 重构：使用 SkillLoader 替代硬编码
- [x] `SectorAgent` 重构：使用 FrameworkCache
- [x] `RiskScanner` 重构：使用 SkillLoader
- [x] Git worktree 基础设施：5 个并行开发分支
- [x] **Phase 1 Complete**: 所有 44 个 skill 文件创建完成

### Skill 文件状态 (`~/.gstack/skills/sector-logic/`)

- [x] `logics/{10 类型}/` - 每个类型 3 文件 (definition.md, framework.json, risk-template.json) = 30 文件
- [x] `macro/` - 4 文件 (evaluation-framework.json, sector-sensitivity-config.json, state-classification.json, polymarket-config.json)
- [x] `stock/` - 4 文件 (four-dimension-radar.json, scoring-rules.json, decision-matrix.json, buffett-filter.md)
- [x] `lifecycle/` - 3 文件 (state-machine.json, transition-rules.json, issue-queue-lifecycle.json)
- [x] `composite/` - 3 文件 (weighting-config.json, tier-thresholds.json, macro-switch-rules.json)

**Total: 44 skill files completed**

---

## 实施阶段

### Phase 1: Skill 文件补齐 (预计 3-4 天)

**目标**: 完成所有 45 个 skill 文件创建

- [ ] **1.1** 创建 `macro/evaluation-framework.json` - 宏观三维度评估框架 (中国 + 美国 + Polymarket)
- [ ] **1.2** 创建 `macro/sector-sensitivity-config.json` - Top15 板块敏感度配置
- [ ] **1.3** 创建 `macro/state-classification.json` - macro_state 分类 + 事件触发规则
- [ ] **1.4** 创建 `macro/polymarket-config.json` - Polymarket 市场 ID 映射配置
- [ ] **1.5** 创建 `stock/four-dimension-radar.json` - 四维雷达图配置 (逻辑面/基本面/技术面/情绪面)
- [ ] **1.6** 创建 `stock/scoring-rules.json` - 个股评分计算规则
- [ ] **1.7** 创建 `stock/decision-matrix.json` - 决策矩阵 (重点关注/观察/其余阈值)
- [ ] **1.8** 创建 `stock/buffett-qualitative-filter.md` - Buffett 定性过滤器
- [ ] **1.9** 创建 `lifecycle/state-machine.json` - 5 阶段状态机定义
- [ ] **1.10** 创建 `lifecycle/transition-rules.json` - 状态流转阈值 + 翻转检测规则
- [ ] **1.11** 创建 `lifecycle/issue-queue-lifecycle.json` - Issue 队列生命周期
- [ ] **1.12** 创建 `composite/weighting-config.json` - 三层分数组合权重 (stock×0.5 + sector×0.3 + macro×0.2)
- [ ] **1.13** 创建 `composite/tier-thresholds.json` - Tier 分级阈值
- [ ] **1.14** 创建 `composite/macro-switch-rules.json` - 宏观开关规则

**验收标准**:
- 所有 JSON 文件通过 schema 验证
- SkillLoader 可成功加载所有文件
- 编写测试验证加载和验证逻辑

---

### Phase 2: 数据采集层扩展 (预计 2-3 天)

**目标**: 实现宏观数据采集和事件触发检测

- [ ] **2.1** 实现 `PolymarketCollector` - Polymarket 预测数据采集
  - API 端点：`https://gamma-api.polymarket.com`
  - 数据：市场概率、交易量、24h 变化
  - Fallback: 缓存数据
- [ ] **2.2** 扩展 `MacroCollector` - 中美双维度宏观数据
  - 中国维度：M2、DR007、社融、PMI、CPI/PPI
  - 美国维度：Fed Rate、10Y Treasury、ISM PMI、非农
  - 数据源优先级：Tushare → AKShare → 缓存
- [ ] **2.3** 实现 `EventTriggerDetector` - 事件触发检测器
  - 规则：美联储利率变化>25BP、关税政策变化、地缘冲突、Polymarket 概率变化>20%
  - 输出：是否需要立即重跑宏观评估
- [ ] **2.4** 实现数据源降级链
  - Priority 0 → Priority 1 → Priority 2 → 缓存 → 标记缺失

**验收标准**:
- 单元测试覆盖所有 collector
- 集成测试验证 fallback 逻辑
- 手动验证 Polymarket 数据可用性

---

### Phase 3: 宏观层实现 (预计 2-3 天)

**目标**: 实现宏观分析引擎

- [ ] **3.1** 实现 `MacroAnalyzer` - 宏观分析器
  - 输入：宏观数据快照 + Polymarket 数据
  - 处理：LLM 评估三维度 → macro_thesis_score
  - 输出：macro_state (宽松/中性/紧缩) + summary
- [ ] **3.2** 实现 `MacroImpactMapper` - 宏观影响映射器
  - 输入：macro_result + 板块敏感度配置
  - 处理：计算每个板块的 sector_macro_adjustment
  - 输出：Dict[sector, adjustment_score]
- [ ] **3.3** 实现宏观事件触发重跑机制
  - 检查 EventTriggerDetector 输出
  - 触发条件满足时立即重跑 MacroAnalyzer
- [ ] **3.4** 编写宏观分析集成测试

**验收标准**:
- macro_thesis_score 计算正确 (0-1 范围)
- sector_macro_adjustment 符合敏感度配置
- 事件触发重跑逻辑正确

---

### Phase 4: 板块层重构 (预计 3-4 天)

**目标**: 完成 SectorAgent 4-stage pipeline 重构

- [ ] **4.1** 实现 `LogicExtractor` - 逻辑提取器
  - 输入：板块数据 + SkillLoader 加载的 logic definition
  - 处理：LLM 分类 or Rule-based fallback
  - 输出：TradingLogic (category, thesis_score, price_score)
- [ ] **4.2** 实现 `StrengthEvaluator` - 强度评估器
  - 输入：TradingLogic + SkillLoader 加载的 framework
  - 处理：LLM 评估 5 维度 → dimension_scores → weighted_average
  - 输出：logic_strength (0-1) + framework with scores
- [ ] **4.3** 重构 `RiskScanner` - 风险扫描器
  - 输入：TradingLogic + SkillLoader 加载的 risk_template
  - 处理：匹配风险因素 → 降级维度分数 → 重新计算强度
  - 输出：IssueEntry 列表
- [ ] **4.4** 实现 `LifecycleManager` - 生命周期管理器
  - 状态机：discovery → tracking → monitoring → confirmation → output
  - 状态流转：基于 strength、status、issues
  - 翻转检测：dominant_collapse / new_emergence / price_divergence
  - 输出：LifecycleState + LogicFlipEvent (可选)
- [ ] **4.5** 重构 `SectorAgent` - 板块分析 Agent
  - 编排 4-stage pipeline
  - 组装输出：SectorLogic + issue_queue + flip_events

**验收标准**:
- 4-stage pipeline 顺序正确
- 生命周期状态流转正确
- 翻转事件检测准确
- 与 DataStore 集成正确

---

### Phase 5: 个股层实现 (预计 3-4 天)

**目标**: 实现个股四维雷达图评分和决策

- [ ] **5.1** 实现 `StockRadarScorer` - 个股雷达评分器
  - 四维：逻辑面 (继承板块逻辑) / 基本面 (PE/PB/ROE) / 技术面 (量价) / 情绪面 (FinBERT)
  - 输入：个股数据 + sector_result + SkillLoader 配置
  - 输出：stock_radar_scores (4 维分数) + stock_thesis_score
- [ ] **5.2** 实现 `BuffettFilter` - Buffett 定性过滤器
  - 检查：护城河、管理层、财务健康、业务可理解性
  - 输出：pass/fail + 降级建议
- [ ] **5.3** 实现 `DecisionMatrix` - 决策矩阵
  - 输入：stock_thesis_score + buffett_result + tier_thresholds
  - 输出：tier (重点关注/观察/其余)
- [ ] **5.4** 编写个股分析集成测试

**验收标准**:
- 四维雷达图分数计算正确
- Buffett 过滤器强制降级逻辑正确
- tier 分级符合阈值配置

---

### Phase 6: 综合决策与输出 (预计 2-3 天)

**目标**: 实现三层分数组合和 EventBus 推送

- [ ] **6.1** 实现 `CompositeSelector` - 综合决策器
  - 宏观开关检查：macro_thesis_score < 0.3 → 降级
  - 个股加权：recommend_score = stock×0.5 + sector×0.3 + macro×0.2
  - 输出：带推荐分数的股票列表
- [ ] **6.2** 实现 `OperationSuggester` - 操作建议生成器
  - 输入：tier 分级 + 个股详情
  - 输出：方向 (买/卖/观察) + 仓位建议 + 止损条件
- [ ] **6.3** 实现 `EventBus` - 内部事件总线
  - 事件类型：logic_flip (HIGH) / risk_alert (MEDIUM) / analysis_complete (LOW)
  - 订阅者：DSAPipeline / Bot / Dashboard
  - 推送方式：同步调用
- [ ] **6.4** 实现事件推送集成
  - LogicFlipEvent → EventBus → DSAPipeline + Bot + Dashboard
  - RiskAlertEvent → EventBus → Bot (汇总) + Dashboard
  - AnalysisCompleteEvent → EventBus → 所有订阅者

**验收标准**:
- 三层分数加权正确
- 宏观开关降级逻辑正确
- 事件推送时序正确
- 订阅者正确处理事件

---

### Phase 7: 可观测性与测试 (预计 2-3 天)

**目标**: 实现日志、指标、调试工具

- [ ] **7.1** 实现结构化日志
  - JSON 格式日志
  - 关键日志点：采集、分析、LLM 调用、事件推送
- [ ] **7.2** 实现 `SectorLogicMetrics` - 指标收集器
  - Counters: collection_success, llm_call, flip_event, risk_alert
  - Histograms: collection_duration, analysis_duration, llm_call_duration
  - Gauges: sector_logic_strength, macro_thesis_score
- [ ] **7.3** 实现调试 CLI 命令
  - `--sector-replay --date YYYY-MM-DD`
  - `--sector-compare --dates d1,d2,d3`
  - `--sector-lifecycle --sector <name>`
  - `--sector-flips --sector <name>`
- [ ] **7.4** 编写集成测试和端到端测试

**验收标准**:
- 日志可查询、可过滤
- 指标可采集、可展示
- CLI 调试命令可用
- 测试覆盖率 > 80%

---

### Phase 8: 前端实现 (预计 5-7 天)

**目标**: 实现前端页面和组件

**工作分支**: `feat/frontend` (git worktree)

- [ ] **8.1** 创建基础架构
  - 新增 pages: LogicTrackerPage, StockSelectionPage, FlipEventsPage
  - 新增 stores: useSectorLogicStore, useStockSelectionStore, useMacroStore
  - 新增 API hooks: useSectorLogic, useStockSelection, useMacro
- [ ] **8.2** 实现宏观层组件
  - `MacroDashboard.tsx` - 宏观仪表盘
  - `MacroRadar.tsx` - 三维度雷达图
  - `PolymarketWidget.tsx` - Polymarket 预测小部件
- [ ] **8.3** 实现板块层组件
  - `SectorSelector.tsx` - 板块选择器
  - `LogicCard.tsx` - 逻辑卡片
  - `RadarChart.tsx` - 五维雷达图 (ECharts)
  - `KLineOverlay.tsx` - K 线逻辑标注 (ECharts markArea/markLine)
  - `LifecycleIndicator.tsx` - 生命周期状态指示器
  - `IssueQueueTable.tsx` - 排查清单表格
  - `LogicTimeline.tsx` - 逻辑时间线
- [ ] **8.4** 实现个股层组件
  - `TierTabs.tsx` - 分层标签
  - `StockList.tsx` - 股票列表 (分层展示)
  - `StockDetail.tsx` - 个股详情弹窗
  - `OperationSuggestion.tsx` - 操作建议卡片
- [ ] **8.5** 实现翻转事件页面
  - `FlipEventsPage.tsx` - 事件列表 + 详情
  - 事件类型筛选
  - 事件详情展示 (强度曲线 + K 线标注)
- [ ] **8.6** 实现历史回放功能
  - 日期选择器
  - 历史分析结果展示
  - 多日对比视图

**验收标准**:
- 所有页面可访问、可交互
- K 线图标注正确 (markArea/markLine)
- 雷达图渲染正确 (五维/四维)
- 响应式设计 (桌面端适配)
- 与后端 API 集成正确

---

## 设计模式应用

### 已应用

- **Strategy Pattern**: Collector 基类 + 具体采集器实现
- **Factory Pattern**: SkillLoader 统一加载 skill 文件
- **Observer Pattern**: EventBus 事件订阅/发布
- **State Pattern**: LifecycleManager 状态机

### 待应用

- **Command Pattern**: CLI 命令封装
- **Repository Pattern**: DataStore 数据访问层
- **CQRS**: 分析结果读写分离

---

## AI Agent 工程化考虑

### 当前设计支持

1. **Skill 化配置**: 所有评估框架、风险模板、状态机配置都 skill 化，AI Agent 可独立修改
2. **LLM 调用点明确**: LogicExtractor、StrengthEvaluator、MacroAnalyzer 使用 LLM，有 fallback
3. **Rule-based Fallback**: LLM 失败时可降级到规则判断
4. **可解释性**: 所有评分都有维度分解和数据来源

### 未来扩展方向

1. **Agent 自主决策**: LifecycleManager 可升级为自主决策 Agent
2. **多 Agent 协作**: MacroAnalyzer、SectorAgent、StockScorer 可作为独立 Agent
3. **强化学习**: 基于历史回测优化评分权重
4. **知识图谱**: 板块 - 逻辑 - 个股关系图谱

---

## 量化交易扩展考虑

### 当前设计支持

1. **评分系统**: 所有评分 (0-1) 可直接用于量化因子
2. **回测支持**: DataStore 快照式存储支持历史回放
3. **因子分解**: 五维/四维雷达图可拆分为独立因子

### 未来扩展方向

1. **因子库**: 将雷达图维度拆分为可组合因子
2. **组合优化**: 基于推荐分数构建投资组合
3. **风险控制**: 基于风险告警实现自动止损
4. **绩效归因**: 分析各逻辑类型贡献度

---

## 风险与待确认问题

### 技术风险

- [ ] **RISK-1**: Polymarket API 可用性和稳定性待验证
- [ ] **RISK-2**: LLM 调用成本和延迟可能影响每日分析时效
- [ ] **RISK-3**: 板块与个股映射关系可能不准确

### 待确认问题

- [ ] **TODO-1**: 宏观层更新频率：周更 or 事件驱动？(设计文档：周更 + 事件驱动)
- [ ] **TODO-2**: 翻转事件推送方式：即时 or 汇总？(设计文档：HIGH 优先级即时推送)
- [ ] **TODO-3**: 前端 K 线图数据来源：已有 or 新增？(需要确认)
- [ ] **TODO-4**: 与现有 DSA Pipeline 集成方式？(需要确认)

---

## 下一步行动

1. **立即执行**: Phase 1 - Skill 文件补齐
2. **并行开发**: 使用 git worktree 在 `feat/skill-files` 分支开发
3. **验证策略**: 每完成一个子任务，编写测试验证

---

## Git Worktree 使用说明

```bash
# 查看现有 worktree
git worktree list

# 切换到 skill-files worktree
cd .claude/worktrees/skill-files

# 开发完成后返回主分支
cd /Users/heyecheng/Program/llm/daily_stock_analysis-main

# 提交更改
git add <changed_files>
git commit -m "Phase 1.x: <description>"
```

---

## 文件位置约定

- **文档**: `/Users/heyecheng/Program/llm/daily_stock_analysis-main/docs/`
- **后端代码**: `/Users/heyecheng/Program/llm/daily_stock_analysis-main/src/sector_logic/`
- **前端代码**: `/Users/heyecheng/Program/llm/daily_stock_analysis-main/apps/dsa-web/src/`
- **Skill 文件**: `~/.gstack/skills/sector-logic/`
- **测试**: `/Users/heyecheng/Program/llm/daily_stock_analysis-main/tests/`
