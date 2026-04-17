# Sector Logic Engine 实施计划

**Created**: 2026-04-17  
**Updated**: 2026-04-17  
**Based on**: 
- `docs/sector-logic-skill-refactor-tech-design-v4.md` (Backend Tech Design v4)
- `docs/sector-logic-frontend-design-v4.md` (Frontend Design v4)
- `.claude/reviews/REQUIREMENTS.md` (Requirements v1.3)

---

## 当前状态 (2026-04-17)

### 已完成

- [x] `.gitignore` 更新：添加 worktrees 和 gstack 规则
- [x] Git worktree 基础设施：5 个并行开发分支
- [x] **Phase 1**: Skill 文件 (44 个) + 内聚目录重构 `logics/{类型}/`
- [x] **Phase 2**: 数据采集层 (PolymarketCollector, MacroCollector, EventTriggerDetector)
- [x] **Phase 3**: 宏观层 (MacroAnalyzer, MacroImpactMapper)
- [x] **Phase 4**: 板块层 4-stage pipeline (LogicExtractor → StrengthEvaluator → RiskScanner → LifecycleManager → SectorAgent)
- [x] **Phase 5**: 个股层 (StockRadarScorer, BuffettFilter, DecisionMatrix)
- [x] **Phase 6**: 综合决策 (CompositeSelector, OperationSuggester, EventBus)
- [x] **Phase 7**: 可观测性 (Structured logging, Metrics, CLI debug, AnalysisEngine)
- [x] DataStore: lifecycle state 读写方法
- [x] **73 个测试通过** (19 skill_loader + 5 sector_agent_phase4 + 23 phase5_7_services + 26 integration)
- [x] **Phase 8**: 前端实现 (3 页面 + 11 组件 + 2 stores + 1 API 模块 + 1 类型文件)
- [x] TypeScript 编译 0 错误，Vite 构建通过

### 未完成 (需要后续工作)

- [x] 数据源降级链集成测试 (Phase 2.4) - 已完成
- [x] 宏观分析集成测试 (Phase 3.4) - 已完成
- [ ] Polymarket 数据可用性手动验证 (需要网络环境)
- [ ] **Phase 8**: 前端与后端 API 联调测试 (需要运行时验证)
- [ ] 与现有 DSA Pipeline 集成

### Skill 文件 (`~/.gstack/skills/sector-logic/`)

- `logics/{10 类型}/` — 30 文件 (definition.md + framework.json + risk-template.json)
- `macro/` — 4 文件
- `stock/` — 4 文件
- `lifecycle/` — 3 文件
- `composite/` — 3 文件

**Total: 44 skill files**

### Python 模块 (`src/sector_logic/`)

- **collectors/** (5): base, runner, macro_collector, sector_collector, stock_collector, polymarket_collector
- **agents/** (4): logic_extractor, strength_evaluator, lifecycle_manager, sector_agent
- **services/** (13): risk_scanner, macro_analyzer, macro_impact_mapper, event_trigger_detector, stock_radar_scorer, buffett_filter, decision_matrix, composite_selector, operation_suggester, event_bus, metrics, structured_logging, engine
- **core** (5): skill_loader, schemas, datastore, framework_cache, cli

---

## 实施阶段状态

### Phase 1: Skill 文件 ✅ 100%

- [x] **1.1-1.4**: macro/ 4 文件
- [x] **1.5-1.8**: stock/ 4 文件
- [x] **1.9-1.11**: lifecycle/ 3 文件
- [x] **1.12-1.14**: composite/ 3 文件
- [x] **Skill 目录重构**: `logic-types/` → `logics/{类型}/` 内聚结构

**验收标准**:
- [x] 所有 JSON 文件通过 schema 验证
- [x] SkillLoader 可成功加载所有文件
- [x] 测试验证加载和验证逻辑

---

### Phase 2: 数据采集层 ✅ 90%

- [x] **2.1**: PolymarketCollector
- [x] **2.2**: MacroCollector (中美双维度)
- [x] **2.3**: EventTriggerDetector (7 条规则)
- [ ] **2.4**: 数据源降级链集成测试

**验收标准**:
- [x] 导入测试通过
- [ ] 集成测试验证 fallback 逻辑 (待编写)
- [ ] Polymarket 网络可用性验证 (需要网络环境)

---

### Phase 3: 宏观层 ✅ 95%

- [x] **3.1**: MacroAnalyzer
- [x] **3.2**: MacroImpactMapper
- [x] **3.3**: 宏观事件触发重跑机制
- [ ] **3.4**: 宏观分析集成测试 (待编写)

**验收标准**:
- [x] macro_thesis_score 计算正确 (0-1 范围)
- [x] sector_macro_adjustment 符合敏感度配置
- [x] EventTriggerDetector 7 条规则已实现

---

### Phase 4: 板块层 ✅ 100%

- [x] **4.1**: LogicExtractor (10 逻辑类型 + LLM fallback)
- [x] **4.2**: StrengthEvaluator (5 维度加权评分)
- [x] **4.3**: RiskScanner (SkillLoader 加载 risk_template)
- [x] **4.4**: LifecycleManager (5 阶段状态机 + 翻转检测)
- [x] **4.5**: SectorAgent (4-stage pipeline 编排)

**验收标准**:
- [x] 4-stage pipeline 顺序正确
- [x] 生命周期状态流转正确
- [x] 翻转事件检测准确
- [x] 与 DataStore 集成正确
- [x] 5 个集成测试通过

---

### Phase 5: 个股层 ✅ 100%

- [x] **5.1**: StockRadarScorer (四维: 逻辑面/基本面/技术面/情绪面)
- [x] **5.2**: BuffettFilter (护城河/管理层/财务健康/可理解性)
- [x] **5.3**: DecisionMatrix (重点关注/观察名单/其余)
- [x] **5.4**: 23 个测试覆盖 Phase 5-7

**验收标准**:
- [x] 四维雷达图分数计算正确
- [x] Buffett 过滤器强制降级逻辑正确
- [x] tier 分级符合阈值配置

---

### Phase 6: 综合决策 ✅ 100%

- [x] **6.1**: CompositeSelector (三层分数组合 + 宏观开关)
- [x] **6.2**: OperationSuggester (操作建议生成)
- [x] **6.3**: EventBus (事件订阅/发布)
- [x] **6.4**: 事件推送集成 (AnalysisEngine 编排)

**验收标准**:
- [x] 三层分数加权正确 (stock×0.5 + sector×0.3 + macro×0.2)
- [x] 宏观开关降级逻辑正确 (full + partial)
- [x] 事件推送时序正确

---

### Phase 7: 可观测性与测试 ✅ 100%

- [x] **7.1**: 结构化日志 (`services/structured_logging.py`)
- [x] **7.2**: SectorLogicMetrics (Counters/Histograms/Gauges)
- [x] **7.3**: CLI 调试命令 (`--sector-lifecycle`, `--sector-flips`, `--sector-issues`)
- [x] **7.4**: 47 个测试通过

**验收标准**:
- [x] 日志 JSON 格式可查询
- [x] 指标可采集可展示
- [x] CLI 调试命令可用
- [x] 核心模块测试覆盖率充足

---

### Phase 8: 前端实现 (待启动)

**工作分支**: `feat/frontend` (git worktree)

- [ ] **8.1**: 基础架构 (pages/stores/hooks)
- [ ] **8.2**: 宏观层组件 (MacroDashboard, MacroRadar, PolymarketWidget)
- [ ] **8.3**: 板块层组件 (SectorSelector, LogicCard, RadarChart, KLineOverlay, LifecycleIndicator)
- [ ] **8.4**: 个股层组件 (TierTabs, StockList, StockDetail, OperationSuggestion)
- [ ] **8.5**: 翻转事件页面 (FlipEventsPage)
- [ ] **8.6**: 历史回放功能

**验收标准**:
- 所有页面可访问、可交互
- K 线图标注正确 (markArea/markLine)
- 雷达图渲染正确 (五维/四维)
- 响应式设计 (桌面端适配)
- 与后端 API 集成正确

---

## 下一步行动

1. ~~Phase 1-7 后端实现~~ ✅ 完成
2. **Phase 8**: 前端实现 (需要独立分支，需用户确认是否开始)
3. **集成测试**: 补充 Phase 2.4 / 3.4 的集成测试
4. **DSA Pipeline 集成**: 将 AnalysisEngine 接入现有 DSA Pipeline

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
git commit -m "Phase X: <description>"
```

---

## 文件位置约定

- **文档**: `/Users/heyecheng/Program/llm/daily_stock_analysis-main/docs/`
- **后端代码**: `/Users/heyecheng/Program/llm/daily_stock_analysis-main/src/sector_logic/`
- **前端代码**: `/Users/heyecheng/Program/llm/daily_stock_analysis-main/apps/dsa-web/src/`
- **Skill 文件**: `~/.gstack/skills/sector-logic/`
- **测试**: `/Users/heyecheng/Program/llm/daily_stock_analysis-main/tests/`
