# Sector Logic Engine — 完整技术设计文档

**Version**: 4.0
**Generated**: 2026-04-17
**Branch**: main
**Requirements**: `REQUIREMENTS.md` v1.3
**Design Reference**: `eng-review-sector-logic-architecture-20260416.md`
**Status**: DRAFT

---

## 1. 系统概述

### 1.1 系统定位

**交易逻辑驱动的智能选股系统** — 三层独立评分架构：

```
宏观层 (Macro)  ──sector_macro_adjustment──▶  板块层 (Sector)  ──sector_logic_strength──▶  个股层 (Stock)  ──stock_thesis_score──▶  综合决策 (Composite)
   weekly + event-driven                        daily analysis + lifecycle                      daily scan                              tier classification
   全球事件驱动（含中美关税等）                   5 阶段状态机管理                               量价关系为主
   Polymarket 预测风向标                        板块资金面代表市场关注度
```

每层有**独立的评估维度、独立的雷达图、独立的数据模型**。仅在综合决策时，三层分数按权重组合。

### 1.2 核心架构决策

| 决策点 | 选择 | 理由 |
|--------|------|------|
| **知识存储** | Skill 文件（Markdown/JSON），不在代码中 | 可独立迭代，不需要改代码发版 |
| **Skill 目录** | 按逻辑类型内聚分组 `logics/{类型}/` | 修改一个逻辑只动一个 folder |
| **生命周期管理** | 放在板块层，SectorAgent 管理 | 生命周期跟随逻辑，逻辑属于板块 |
| **板块雷达** | 5 维：逻辑面/基本面/技术面(量价)/情绪面/资金面 | 板块资金面代表真实市场关注度 |
| **个股雷达** | 4 维：逻辑面/基本面/技术面(量价)/情绪面（不含资金面） | 个股资金易被庄家操控 |
| **宏观数据** | 中国 + 美国 + Polymarket，全球视角 | 关税战、美联储等直接影响 A 股 |
| **宏观更新** | 周更为主，重大事件触发立即重跑 | 平衡成本和时效性 |
| **选股流程** | 纯代码实现，配置 skill 化 | 流程逻辑明确，不需要 LLM |

---

## 2. 系统架构总览

### 2.1 组件关系图

```
┌─────────────────────────────────────────────────────────────────────────┐
│                        数据采集层 (Collection Layer)                      │
│                                                                          │
│  ┌──────────┐   ┌──────────┐   ┌──────────┐   ┌──────────┐             │
│  │ Macro    │   │ Sector   │   │ Stock    │   │ Polymarket│             │
│  │Collector │   │Collector │   │Collector │   │Collector  │             │
│  │(weekly)  │   │(daily)   │   │(daily)   │   │(daily)    │             │
│  └────┬─────┘   └────┬─────┘   └────┬─────┘   └────┬─────┘             │
│       │              │              │              │                     │
│       └──────────────┼──────────────┼──────────────┘                     │
│                      │                                                    │
│                      ▼                                                    │
│              ┌──────────────┐                                            │
│              │  DataStore   │  ← 快照式存储，按日期版本化                   │
│              │ (read/write) │     支持断点续传、历史回放                    │
│              └──────┬───────┘                                            │
└─────────────────────┼────────────────────────────────────────────────────┘
                      │ (只读)
                      ▼
┌─────────────────────────────────────────────────────────────────────────┐
│                        分析计算层 (Analysis Layer)                        │
│                                                                          │
│  ┌──────────────────────────────────────────────────────────────────┐   │
│  │                    AnalysisEngine                                 │   │
│  │                                                                   │   │
│  │  ┌────────────────────────────────────────────────────────────┐  │   │
│  │  │ MacroAnalyzer (宏观层)                                      │  │   │
│  │  │  - 加载 macro/* skill 文件                                  │  │   │
│  │  │  - LLM 评估 3 维度 → macro_thesis_score                    │  │   │
│  │  │  - 计算 sector_macro_adjustment                            │  │   │
│  │  │  - 事件触发检测 → 立即重跑                                  │  │   │
│  │  └────────────────────────────────────────────────────────────┘  │   │
│  │                                                                   │   │
│  │  ┌────────────────────────────────────────────────────────────┐  │   │
│  │  │ SectorAgent × N (板块层)                                    │  │   │
│  │  │  - Stage 1: LogicExtractor → 识别主导逻辑                   │  │   │
│  │  │  - Stage 2: StrengthEvaluator → 计算逻辑强度                │  │   │
│  │  │  - Stage 3: RiskScanner → 扫描风险因素                      │  │   │
│  │  │  - Stage 4: LifecycleManager → 状态流转 + 翻转检测          │  │   │
│  │  │  - Output: SectorLogic + issue_queue + flip_events         │  │   │
│  │  └────────────────────────────────────────────────────────────┘  │   │
│  │                                                                   │   │
│  │  ┌────────────────────────────────────────────────────────────┐  │   │
│  │  │ StockScorer × M (个股层)                                    │  │   │
│  │  │  - 四维雷达图评分 → stock_thesis_score                     │  │   │
│  │  │  - Buffett 定性过滤器 → 强制降级检查                        │  │   │
│  │  │  - 决策矩阵 → tier                                        │  │   │
│  │  └────────────────────────────────────────────────────────────┘  │   │
│  │                                                                   │   │
│  │  ┌────────────────────────────────────────────────────────────┐  │   │
│  │  │ CompositeSelector (综合决策)                                 │  │   │
│  │  │  - 宏观开关: macro_thesis_score < 0.3 → 降级                │  │   │
│  │  │  - 个股加权: stock×0.5 + sector×0.3 + macro×0.2            │  │   │
│  │  │  - 分层: 重点关注 / 观察 / 其余                              │  │   │
│  │  │  - 操作建议: 方向 + 仓位 + 止损条件                          │  │   │
│  │  └────────────────────────────────────────────────────────────┘  │   │
│  └──────────────────────────────────────────────────────────────────┘   │
└─────────────────────────────────────────────────────────────────────────┘
                      │
                      ▼
┌─────────────────────────────────────────────────────────────────────────┐
│                        输出与推送层 (Output Layer)                        │
│                                                                          │
│  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐    │
│  │ DataStore   │  │ EventBus    │  │ DSA Pipeline│  │ Dashboard   │    │
│  │ (write)     │  │ (推送)      │  │ (消费)      │  │ (前端展示)  │    │
│  │             │  │             │  │             │  │             │    │
│  │ 分析结果    │  │ 翻转事件    │  │ 个股报告    │  │ K 线 + 逻辑  │    │
│  │ 写入快照    │  │ 风险告警    │  │ 注入逻辑    │  │ 雷达图      │    │
│  └─────────────┘  └─────────────┘  └─────────────┘  └─────────────┘    │
└─────────────────────────────────────────────────────────────────────────┘
```

### 2.2 依赖关系

```
Skill 文件 (~/.gstack/skills/sector-logic/)
       │
       │ 加载
       ▼
┌──────────────┐
│ SkillLoader  │  ← 唯一依赖：文件系统
└──────┬───────┘
       │
       │ 注入
       ▼
┌─────────────────────────────────────────────────────────────────┐
│                    Python 模块依赖关系                             │
│                                                                  │
│  collectors/ ──▶ DataStore ◀── agents/                          │
│       │                  │            │                          │
│       │                  │            │                          │
│       ▼                  ▼            ▼                          │
│  macro_collector    lifecycle     sector_agent                  │
│  sector_collector   states        stock_scorer                  │
│  stock_collector                  composite_selector             │
│  polymarket_collector                                              │
│                                                                  │
│  依赖方向:                                                        │
│  collectors ──▶ DataStore (写入)                                  │
│  agents ──▶ DataStore (读取)                                     │
│  agents ──▶ SkillLoader (加载配置)                               │
│  agents ──▶ LLM Client (调用模型)                                │
│  services ──▶ agents (消费分析结果)                               │
│                                                                  │
│  禁止反向依赖:                                                     │
│  ✗ DataStore ──▶ collectors                                     │
│  ✗ agents ──▶ collectors                                        │
│  ✗ services ──▶ collectors                                      │
└─────────────────────────────────────────────────────────────────┘
```

---

## 3. 数据源设计

### 3.1 数据源全景

```
┌─────────────────────────────────────────────────────────────────────┐
│                         数据源分类                                    │
│                                                                      │
│  ┌─────────────────────────────────────────────────────────────┐    │
│  │ A 类：结构化数据（API 直接获取）                               │    │
│  │  - Tushare/AKShare：行情、财务、资金流向                        │    │
│  │  - 东方财富：板块排名、个股排名                                 │    │
│  │  - 央行/统计局：M2、PMI、CPI、PPI                              │    │
│  │  - 美联储/BEA：Fed Rate、ISM、非农                             │    │
│  │  Priority: 0 (主数据源)                                        │    │
│  └─────────────────────────────────────────────────────────────┘    │
│                                                                      │
│  ┌─────────────────────────────────────────────────────────────┐    │
│  │ B 类：半结构化数据（需要解析）                                  │    │
│  │  - gov.cn/部委网站：政策文件（HTML 解析）                       │    │
│  │  - 新华社/人民日报：新闻（RSS/HTML 解析）                       │    │
│  │  - 券商研报：PDF/HTML 解析                                     │    │
│  │  Priority: 1 (备用数据源)                                      │    │
│  └─────────────────────────────────────────────────────────────┘    │
│                                                                      │
│  ┌─────────────────────────────────────────────────────────────┐    │
│  │ C 类：非结构化数据（需要 AI 处理）                              │    │
│  │  - 新闻全文：NLP 提取关键信息                                  │    │
│  │  - 社交媒体：FinBERT 情绪分析                                 │    │
│  │  - Polymarket：预测市场数据（API/爬虫）                        │    │
│  │  Priority: 2 (补充数据源)                                      │    │
│  └─────────────────────────────────────────────────────────────┘    │
└─────────────────────────────────────────────────────────────────────┘
```

### 3.2 各层数据源详细设计

#### 宏观层数据源

| 数据项 | 数据源 | 优先级 | 采集频率 | Fallback | 备注 |
|--------|--------|--------|----------|----------|------|
| M2 同比 | Tushare/央行官网 | 0 | 月度 | AKShare | 滞后 15 天 |
| DR007 | 央行官网/Tushare | 0 | 每日 | AKShare | |
| MLF/SLF 利率 | 央行官网 | 0 | 操作日 | Tushare | |
| 社融规模 | Tushare/央行官网 | 0 | 月度 | AKShare | 滞后 10 天 |
| PMI | 统计局/Tushare | 0 | 月度 | AKShare | 月末发布 |
| CPI/PPI | 统计局/Tushare | 0 | 月度 | AKShare | 月中发布 |
| Fed Funds Rate | Fed 官网/Tushare | 0 | FOMC 日后 | AKShare | |
| 10Y Treasury | Fed/Tushare | 0 | 每日 | AKShare | |
| ISM PMI | ISM 官网/Tushare | 0 | 月度 | AKShare | 月初发布 |
| 非农就业 | BLS/Tushare | 0 | 月度 | AKShare | 月初发布 |
| 政策文件 | gov.cn/部委网站 | 1 | 每日 | 新华社 RSS | HTML 解析 |
| 关税政策 | USTR/白宫官网 | 1 | 事件驱动 | Polymarket | |
| Polymarket | Polymarket API | 2 | 每日 | Web 爬虫 | 预测概率 |

#### 板块层数据源

| 数据项 | 数据源 | 优先级 | 采集频率 | Fallback | 备注 |
|--------|--------|--------|----------|----------|------|
| 板块 OHLCV | 东方财富 efiance | 0 | 每日 | AKShare | 收盘后 |
| 板块资金流向 | 东方财富 | 0 | 每日 | Tushare | 板块级别净流入/流出 |
| 板块新闻 | Tavily/SerpAPI | 1 | 每日 | 百度搜索 | 按板块关键词搜索 |
| 政策数据 | gov.cn + LLM 分类 | 1 | 每日 | 部委网站 | 按板块关键词过滤 |
| 供应链信号 | Tushare/AKShare | 1 | 每周 | 海关总署 | 进出口数据 |

#### 个股层数据源

| 数据项 | 数据源 | 优先级 | 采集频率 | Fallback | 备注 |
|--------|--------|--------|----------|----------|------|
| 个股 OHLCV | 东方财富 efiance | 0 | 每日 | AKShare | 收盘后 |
| 个股财务指标 | Tushare/AKShare | 0 | 季度 | 财报原文 | PE/PB/ROE/营收 |
| 个股新闻 | Tavily/SerpAPI | 1 | 每日 | 百度搜索 | 按个股代码/名称搜索 |
| FinBERT 情绪 | 本地 FinBERT 模型 | 0 | 每日 | 不调用 | 新闻情绪打分 |
| 搜索指数 | 百度指数 API | 2 | 每日 | 不采集 | 需要 cookie |

### 3.3 数据采集器架构

```python
# src/sector_logic/collectors/

class AsyncCollector(ABC):
    """异步采集器基类"""

    max_retries = 3
    base_delay = 1.0  # 指数退避基础延迟

    async def fetch_with_retry(self, target: str, d: date, fallback_key: str = None):
        """带重试和 fallback 的采集方法"""
        last_error = None
        for attempt in range(1, self.max_retries + 1):
            try:
                result = await self.fetch_data(target, d)
                if result is not None:
                    return result
            except Exception as e:
                last_error = e
                if attempt < self.max_retries:
                    await asyncio.sleep(self.base_delay * (2 ** (attempt - 1)))

        # 全部重试失败，尝试 fallback
        if self.fallback_enabled:
            return await self.fallback(target, d, fallback_key)
        return None

    @abstractmethod
    async def fetch_data(self, target: str, d: date) -> Optional[Dict]:
        """子类实现具体采集逻辑"""
        ...

    async def fallback(self, target: str, d: date, fallback_key: str) -> Optional[Dict]:
        """降级策略：使用最近一次缓存数据"""
        return self.datastore.get_latest(fallback_key)
```

#### Polymarket 采集器

```python
class PolymarketCollector(AsyncCollector):
    """Polymarket 预测数据采集器"""

    name = "polymarket"
    base_url = "https://gamma-api.polymarket.com"

    async def fetch_data(self, target: str, d: date) -> Optional[Dict]:
        """
        采集 Polymarket 预测数据

        target: 市场 ID (如 "us-china-tariffs")
        返回: {"probability": 0.35, "volume": 1234567, "change_24h": 0.05}
        """
        # 1. 调用 Polymarket Gamma API
        # 2. 解析市场概率数据
        # 3. 计算 24 小时变化
        # 4. 返回结构化数据
        ...

    async def fallback(self, target, d, fallback_key):
        """Polymarket API 不可用时，返回最近一次缓存数据"""
        return self.datastore.get_latest(f"polymarket/{target}")
```

### 3.4 数据源优先级与降级链

```
主数据源 (Priority 0)
       │
       │ 失败
       ▼
备用数据源 (Priority 1)
       │
       │ 失败
       ▼
补充数据源 (Priority 2)
       │
       │ 失败
       ▼
缓存数据 (最近一次成功采集)
       │
       │ 无缓存
       ▼
标记缺失 (data_missing = true)
       │
       ▼
分析层降级处理 (使用部分数据继续分析)
```

---

## 4. 分析流程设计

### 4.1 完整 Pipeline

```
┌─────────────────────────────────────────────────────────────────────────┐
│                         每日分析 Pipeline                                │
│                                                                          │
│  触发条件: 每个交易日收盘后（默认 15:30 CST）                             │
│  或手动触发: python main.py --sector-analyze --date 2026-04-17           │
│                                                                          │
│  Step 0: 前置检查                                                         │
│  ┌─────────────────────────────────────────────────────────────────┐    │
│  │ 1. 检查 DataStore 是否有今日快照                                  │    │
│  │    - 无快照 → 先运行 CollectionRunner                            │    │
│  │    - 有快照 → 继续                                               │    │
│  │ 2. 检查宏观数据是否需要更新                                       │    │
│  │    - 距上次更新 > 7 天 → 标记需要更新                             │    │
│  │    - 有事件触发标志 → 标记需要更新                                 │    │
│  │    - 否则 → 复用上次宏观数据                                      │    │
│  │ 3. 加载 Skill 文件                                                │    │
│  │    - SkillLoader 加载所有 skill 到内存                             │    │
│  │    - 验证 schema 合规性                                           │    │
│  │    - 失败 → 使用缓存 skill 或报错                                 │    │
│  └─────────────────────────────────────────────────────────────────┘    │
│       │                                                                  │
│       ▼                                                                  │
│  Step 1: 宏观层分析 (MacroAnalyzer)                                      │
│  ┌─────────────────────────────────────────────────────────────────┐    │
│  │ 1. 加载宏观数据快照                                               │    │
│  │    macro_data = DataStore.get_snapshot(d, "macro")               │    │
│  │ 2. 加载 Polymarket 数据                                           │    │
│  │    polymarket_data = DataStore.get_snapshot(d, "polymarket")     │    │
│  │ 3. 检查是否需要重跑宏观评估                                       │    │
│  │    if needs_macro_update(d, event_triggers):                     │    │
│  │        macro_result = MacroAnalyzer.analyze(macro_data,          │    │
│  │                                             polymarket_data)     │    │
│  │        DataStore.write_snapshot(d, "macro_result", macro_result)  │    │
│  │    else:                                                          │    │
│  │        macro_result = DataStore.get_latest("macro_result")        │    │
│  │ 4. 计算板块敏感度调整分                                           │    │
│  │    sector_adjustments = MacroImpactMapper.compute(               │    │
│  │        macro_result, sensitivity_config)                          │    │
│  └─────────────────────────────────────────────────────────────────┘    │
│       │                                                                  │
│       ▼                                                                  │
│  Step 2: 板块层分析 (SectorAgent × N)                                    │
│  ┌─────────────────────────────────────────────────────────────────┐    │
│  │ for sector in sectors:                                           │    │
│  │     sector_data = DataStore.get_snapshot(d, f"sectors/{sector}") │    │
│  │                                                                  │    │
│  │     # Stage 1: 逻辑提取                                           │    │
│  │     logic = LogicExtractor.extract(sector, sector_data)          │    │
│  │                                                                  │    │
│  │     # Stage 2: 强度计算                                           │    │
│  │     framework, strength = StrengthEvaluator.evaluate(            │    │
│  │         logic, sector_data)                                      │    │
│  │                                                                  │    │
│  │     # Stage 3: 风险扫描                                           │    │
│  │     issues = RiskScanner.scan(logic, sector_data)                │    │
│  │                                                                  │    │
│  │     # Stage 4: 生命周期管理                                        │    │
│  │     lifecycle_state = LifecycleManager.transition(               │    │
│  │         logic, framework, strength, issues, d)                   │    │
│  │     flip_event = LifecycleManager.check_flip(                    │    │
│  │         logic, lifecycle_state, d)                               │    │
│  │                                                                  │    │
│  │     # 组装输出                                                    │    │
│  │     sector_result = SectorAgent.assemble(                        │    │
│  │         sector, logic, framework, strength, issues,              │    │
│  │         lifecycle_state, flip_event, sector_adjustments[sector]) │    │
│  │                                                                  │    │
│  │     DataStore.write_snapshot(d, f"sector_results/{sector}",      │    │
│  │                             sector_result)                       │    │
│  │     DataStore.write_lifecycle_state(logic.logic_id,              │    │
│  │                                    lifecycle_state)              │    │
│  └─────────────────────────────────────────────────────────────────┘    │
│       │                                                                  │
│       ▼                                                                  │
│  Step 3: 个股层分析 (StockScorer × M)                                    │
│  ┌─────────────────────────────────────────────────────────────────┐    │
│  │ for stock in top200_stocks:                                      │    │
│  │     stock_data = DataStore.get_snapshot(d, f"stocks/{stock}")    │    │
│  │     sector_ref = stock_data.get("sector_ref")                    │    │
│  │     sector_result = sector_results.get(sector_ref)               │    │
│  │                                                                  │    │
│  │     # 四维雷达图评分                                              │    │
│  │     radar = StockRadarScorer.score(stock, stock_data,            │    │
│  │                                    sector_result)                │    │
│  │                                                                  │    │
│  │     # Buffett 定性过滤器                                          │    │
│  │     buffett_result = BuffettFilter.check(stock, stock_data)      │    │
│  │                                                                  │    │
│  │     # 决策矩阵                                                    │    │
│  │     tier = DecisionMatrix.decide(radar, buffett_result)          │    │
│  │                                                                  │    │
│  │     stock_result = {**radar, **buffett_result, "tier": tier}     │    │
│  │     DataStore.write_snapshot(d, f"stock_results/{stock}",        │    │
│  │                             stock_result)                        │    │
│  └─────────────────────────────────────────────────────────────────┘    │
│       │                                                                  │
│       ▼                                                                  │
│  Step 4: 综合决策 (CompositeSelector)                                    │
│  ┌─────────────────────────────────────────────────────────────────┐    │
│  │ 1. 宏观开关检查                                                   │    │
│  │    macro_switch = MacroSwitch.check(macro_result)                │    │
│  │                                                                  │    │
│  │ 2. 板块筛选                                                       │    │
│  │    top_sectors = SectorFilter.top5(sector_results)               │    │
│  │                                                                  │    │
│  │ 3. 个股加权评分                                                   │    │
│  │    recommendations = []                                          │    │
│  │    for stock in stock_results:                                    │    │
│  │        score = (stock.thesis_score × 0.5                         │    │
│  │               + stock.sector_logic_strength × 0.3                │    │
│  │               + stock.sector_macro_adjustment × 0.2)             │    │
│  │        recommendations.append({**stock, "recommend_score": score})│   │
│  │                                                                  │    │
│  │ 4. 宏观降级（如触发）                                              │    │
│  │    if macro_switch.triggered:                                     │    │
│  │        recommendations = MacroSwitch.downgrade(recommendations)   │    │
│  │                                                                  │    │
│  │ 5. 分层展示                                                       │    │
│  │    tiers = TierClassifier.classify(recommendations)               │    │
│  │    # tiers = {"重点关注": [...], "观察名单": [...], "其余": [...]} │    │
│  │                                                                  │    │
│  │ 6. 生成操作建议                                                    │    │
│  │    suggestions = OperationSuggester.generate(tiers)               │    │
│  │                                                                  │    │
│  │ 7. 写入最终结果                                                    │    │
│  │    DataStore.write_snapshot(d, "analysis_result", {               │    │
│  │        "macro": macro_result,                                     │    │
│  │        "sectors": sector_results,                                 │    │
│  │        "stocks": stock_results,                                   │    │
│  │        "recommendations": tiers,                                  │    │
│  │        "suggestions": suggestions,                                │    │
│  │        "flip_events": all_flip_events,                            │    │
│  │        "issue_queue": all_issues                                  │    │
│  │    })                                                             │    │
│  └─────────────────────────────────────────────────────────────────┘    │
│       │                                                                  │
│       ▼                                                                  │
│  Step 5: 输出与推送                                                       │
│  ┌─────────────────────────────────────────────────────────────────┐    │
│  │ 1. 写入 DataStore 快照（已在各步骤中完成）                         │    │
│  │ 2. 推送翻转事件 → EventBus                                       │    │
│  │ 3. 推送风险告警 → EventBus                                       │    │
│  │ 4. 推送分析结果 → DSA Pipeline（消费方）                          │    │
│  │ 5. 推送分析结果 → Dashboard（前端展示）                           │    │
│  └─────────────────────────────────────────────────────────────────┘    │
└─────────────────────────────────────────────────────────────────────────┘
```

### 4.2 宏观事件触发检测

```python
# src/sector_logic/services/event_trigger_detector.py

class EventTriggerDetector:
    """检测是否需要立即重跑宏观评估"""

    def __init__(self, skill_loader: SectorLogicSkillLoader):
        self.config = skill_loader.load_json("macro/state-classification.json")

    async def check(self, d: date, new_data: Dict, last_data: Dict) -> bool:
        """
        检查是否触发宏观事件重跑

        返回: True 需要重跑, False 不需要
        """
        triggers = self.config.get("event_triggered_update_rules", {}).get("rules", [])

        for rule in triggers:
            triggered = await self._check_rule(rule, new_data, last_data)
            if triggered:
                logger.info(f"[EventTriggerDetector] 事件触发: {rule['trigger']}")
                return True

        return False

    async def _check_rule(self, rule: Dict, new_data: Dict, last_data: Dict) -> bool:
        """检查单条触发规则"""
        trigger = rule["trigger"]

        if "美联储" in trigger and "加息/降息" in trigger:
            return self._check_fed_rate_change(new_data, last_data)
        elif "关税" in trigger:
            return self._check_tariff_change(new_data, last_data)
        elif "地缘冲突" in trigger:
            return self._check_geopolitical_change(new_data, last_data)
        elif "降准/降息" in trigger:
            return self._check_china_rate_change(new_data, last_data)
        elif "Polymarket" in trigger:
            return self._check_polymarket_change(new_data, last_data, rule.get("threshold", 0.2))

        return False

    def _check_polymarket_change(self, new_data: Dict, last_data: Dict, threshold: float) -> bool:
        """Polymarket 概率变化超过阈值触发"""
        for market_id, new_prob in new_data.get("polymarket", {}).items():
            last_prob = last_data.get("polymarket", {}).get(market_id, new_prob)
            change = abs(new_prob - last_prob)
            if change > threshold:
                logger.info(f"[EventTriggerDetector] Polymarket {market_id} "
                          f"概率变化 {change:.2%} > 阈值 {threshold:.2%}")
                return True
        return False
```

### 4.3 生命周期管理器

```python
# src/sector_logic/services/lifecycle_manager.py

class LifecycleManager:
    """管理 TradingLogic 的生命周期状态流转"""

    def __init__(self, skill_loader: SectorLogicSkillLoader, datastore: DataStore):
        self.state_machine = skill_loader.load_json("lifecycle/state-machine.json")
        self.transition_rules = skill_loader.load_json("lifecycle/transition-rules.json")
        self.datastore = datastore

    async def transition(
        self,
        logic: TradingLogic,
        framework: Framework,
        strength: float,
        issues: List[IssueEntry],
        d: date,
    ) -> LifecycleState:
        """
        执行状态流转

        返回: 新的生命周期状态
        """
        # 1. 加载当前状态
        current_state = await self._load_state(logic.logic_id)

        # 2. 更新强度历史
        current_state.strength_history.append(strength)
        if len(current_state.strength_history) > 30:
            current_state.strength_history = current_state.strength_history[-30:]

        # 3. 计算强度趋势
        current_state.strength_trend = self._calc_trend(current_state.strength_history)

        # 4. 检查状态流转条件
        new_state = self._check_transitions(current_state, logic, strength, issues)

        # 5. 持久化新状态
        await self._save_state(logic.logic_id, new_state)

        return new_state

    def _check_transitions(
        self,
        current: LifecycleState,
        logic: TradingLogic,
        strength: float,
        issues: List[IssueEntry],
    ) -> LifecycleState:
        """检查并执行状态流转"""
        rules = self.transition_rules["thresholds"]

        # emerging → dominant
        if current.status == "emerging" and strength >= rules["dominant"]["logic_strength"]:
            current.status = "dominant"
            current.stage = "tracking"
            current.last_transition = "emerging → dominant"

        # dominant → secondary
        elif current.status == "dominant" and strength < rules["secondary"]["logic_strength"]:
            current.status = "secondary"
            current.last_transition = "dominant → secondary"

        # secondary → fading
        elif current.status == "secondary" and strength < rules["fading"]["logic_strength"]:
            current.status = "fading"
            current.last_transition = "secondary → fading"

        # fading → dead
        elif current.status == "fading" and self._is_falsified(logic, issues):
            current.status = "dead"
            current.last_transition = "fading → dead"

        # tracking → monitoring (当 strength >= 0.5 且 status = dominant)
        if current.stage == "tracking" and current.status == "dominant":
            current.stage = "monitoring"

        return current

    async def check_flip(
        self,
        logic: TradingLogic,
        state: LifecycleState,
        other_logics: List[TradingLogic],
        d: date,
    ) -> Optional[LogicFlipEvent]:
        """
        检查是否触发逻辑翻转

        返回: LogicFlipEvent 或 None
        """
        flip_rules = self.transition_rules["flip_detection"]

        # Trigger 1: 主导逻辑瓦解
        if state.status == "dominant" and state.logic_strength < flip_rules["trigger_1"]["condition_value"]:
            return self._build_flip_event(logic, state, "dominant_collapse", d)

        # Trigger 2: 新逻辑接近超越
        for other in other_logics:
            if other.status != "dominant" and other.logic_strength > state.logic_strength * 0.8:
                return self._build_flip_event(logic, state, "new_emergence", d, other)

        # Trigger 3: 价格行为背离
        if self._check_price_divergence(logic, state, d):
            return self._build_flip_event(logic, state, "price_divergence", d)

        return None
```

---

## 5. 事件推送设计

### 5.1 事件类型

```
┌─────────────────────────────────────────────────────────────────────┐
│                         事件类型分类                                    │
│                                                                      │
│  ┌─────────────────────────────────────────────────────────────┐    │
│  │ A 类：翻转事件 (LogicFlipEvent)                               │    │
│  │  - 触发条件: dominant_collapse / new_emergence / price_divergence │    │
│  │  - 优先级: HIGH                                               │    │
│  │  - 推送方式: 即时推送 + 通知                                   │    │
│  │  - 消费方: DSA Pipeline, Dashboard, Bot                      │    │
│  └─────────────────────────────────────────────────────────────┘    │
│                                                                      │
│  ┌─────────────────────────────────────────────────────────────┐    │
│  │ B 类：风险告警 (RiskAlertEvent)                                │    │
│  │  - 触发条件: 风险模板匹配成功                                  │    │
│  │  - 优先级: MEDIUM                                            │    │
│  │  - 推送方式: 每日汇总推送                                      │    │
│  │  - 消费方: Dashboard, Bot                                    │    │
│  └─────────────────────────────────────────────────────────────┘    │
│                                                                      │
│  ┌─────────────────────────────────────────────────────────────┐    │
│  │ C 类：分析完成 (AnalysisCompleteEvent)                        │    │
│  │  - 触发条件: 每日分析 Pipeline 完成                            │    │
│  │  - 优先级: LOW                                               │    │
│  │  - 推送方式: 每日一次                                          │    │
│  │  - 消费方: DSA Pipeline, Dashboard                           │    │
│  └─────────────────────────────────────────────────────────────┘    │
│                                                                      │
│  ┌─────────────────────────────────────────────────────────────┐    │
│  │ D 类：宏观事件 (MacroEventTriggered)                          │    │
│  │  - 触发条件: 事件触发检测器检测到重大事件                       │    │
│  │  - 优先级: HIGH                                              │    │
│  │  - 推送方式: 即时推送 + 通知                                   │    │
│  │  - 消费方: MacroAnalyzer (触发重跑), Dashboard               │    │
│  └─────────────────────────────────────────────────────────────┘    │
└─────────────────────────────────────────────────────────────────────┘
```

### 5.2 EventBus 架构

```python
# src/sector_logic/services/event_bus.py

class EventBus:
    """内部事件总线（同步调用，非消息队列）"""

    def __init__(self):
        self._subscribers: Dict[str, List[Callable]] = {}

    def subscribe(self, event_type: str, handler: Callable):
        """订阅事件"""
        if event_type not in self._subscribers:
            self._subscribers[event_type] = []
        self._subscribers[event_type].append(handler)

    async def publish(self, event_type: str, event_data: Dict):
        """发布事件"""
        handlers = self._subscribers.get(event_type, [])
        for handler in handlers:
            try:
                await handler(event_data)
            except Exception as e:
                logger.error(f"[EventBus] handler error for {event_type}: {e}")

    async def publish_flip_event(self, flip_event: LogicFlipEvent):
        """发布翻转事件"""
        await self.publish("logic_flip", {
            "event": flip_event.dict(),
            "priority": "HIGH",
            "timestamp": datetime.now().isoformat(),
        })

    async def publish_risk_alert(self, risk_alert: RiskAlertEvent):
        """发布风险告警"""
        await self.publish("risk_alert", {
            "event": risk_alert.dict(),
            "priority": "MEDIUM",
            "timestamp": datetime.now().isoformat(),
        })

    async def publish_analysis_complete(self, result: Dict):
        """发布分析完成事件"""
        await self.publish("analysis_complete", {
            "event": result,
            "priority": "LOW",
            "timestamp": datetime.now().isoformat(),
        })


class DSAPipelineSubscriber:
    """DSA Pipeline 事件消费者"""

    async def on_logic_flip(self, event_data: Dict):
        """处理翻转事件：注入到个股分析管线"""
        flip_event = LogicFlipEvent(**event_data["event"])
        # 更新相关板块的 flip_events 列表
        # 触发个股重新评估

    async def on_risk_alert(self, event_data: Dict):
        """处理风险告警：更新 issue_queue"""
        risk_alert = RiskAlertEvent(**event_data["event"])
        # 更新板块 issue_queue
        # 触发个股降级检查


class BotSubscriber:
    """Bot 通知消费者"""

    async def on_logic_flip(self, event_data: Dict):
        """翻转事件推送通知"""
        flip_event = event_data["event"]
        message = f"⚡ 逻辑翻转告警\n"
        message += f"板块: {flip_event['sector']}\n"
        message += f"类型: {flip_event['flip_type']}\n"
        message += f"置信度: {flip_event['confidence']:.0%}\n"
        message += f"建议: {flip_event['action_hint']['suggestion']}"
        await self.notification_manager.send(message)

    async def on_risk_alert(self, event_data: Dict):
        """风险告警推送（每日汇总）"""
        # 收集当日所有风险告警，生成汇总报告
        ...
```

### 5.3 事件推送时序

```
AnalysisEngine.run()
       │
       │ Stage 4: LifecycleManager.check_flip()
       │
       ├─────────────────────────────────────▶ LogicFlipEvent
       │                                       │
       │                                       ▼
       │                                EventBus.publish("logic_flip")
       │                                       │
       │                              ┌────────┼────────┐
       │                              ▼        ▼        ▼
       │                         DSAPipeline  Bot    Dashboard
       │                         (注入管线)  (通知)  (更新 UI)
       │
       │ Stage 3: RiskScanner.scan()
       │
       ├─────────────────────────────────────▶ RiskAlertEvent
       │                                       │
       │                                       ▼
       │                                EventBus.publish("risk_alert")
       │                                       │
       │                              ┌────────┼────────┐
       │                              ▼        ▼        ▼
       │                         DSAPipeline  Bot    Dashboard
       │                         (更新队列)  (汇总通知) (更新 UI)
       │
       │ Pipeline 完成
       │
       └─────────────────────────────────────▶ AnalysisCompleteEvent
                                               │
                                               ▼
                                        EventBus.publish("analysis_complete")
                                               │
                                        ┌──────┼──────┐
                                        ▼      ▼      ▼
                                   DSAPipeline Bot  Dashboard
                                   (消费结果) (日报) (刷新 UI)
```

---

## 6. 可观测性设计

### 6.1 日志设计

```python
# 日志格式（结构化 JSON）
{
    "timestamp": "2026-04-17T15:35:00+08:00",
    "level": "INFO",
    "module": "sector_agent",
    "action": "analyze_sector",
    "sector": "AI/算力",
    "date": "2026-04-17",
    "duration_ms": 1234,
    "logic_category": "产业趋势",
    "logic_strength": 0.72,
    "logic_status": "dominant",
    "issue_count": 1,
    "flip_detected": false,
}
```

#### 关键日志点

| 模块 | 日志点 | 级别 | 用途 |
|------|--------|------|------|
| CollectionRunner | 开始/完成/失败采集 | INFO/ERROR | 监控采集状态 |
| MacroAnalyzer | 宏观评估完成 | INFO | 确认宏观状态 |
| MacroAnalyzer | 事件触发重跑 | WARN | 标记事件触发 |
| LogicExtractor | 逻辑分类结果 | INFO | 审计逻辑分类 |
| LogicExtractor | LLM 调用失败 | ERROR | 监控 LLM 稳定性 |
| StrengthEvaluator | 维度评分结果 | DEBUG | 调试评分逻辑 |
| RiskScanner | 风险因素触发 | WARN | 监控风险 |
| LifecycleManager | 状态流转 | INFO | 追踪生命周期 |
| LifecycleManager | 翻转检测触发 | WARN | 关键事件 |
| CompositeSelector | 宏观开关触发 | WARN | 宏观降级 |
| EventBus | 事件发布 | INFO | 审计事件流 |

### 6.2 指标设计

```python
# src/sector_logic/services/metrics.py

class SectorLogicMetrics:
    """分析指标收集"""

    def __init__(self):
        self.counters = Counter()
        self.histograms = Histogram()
        self.gauges = Gauge()

    # 采集指标
    def record_collection_duration(self, collector: str, duration_ms: float):
        self.histograms.observe("collection_duration_ms", duration_ms, {"collector": collector})

    def record_collection_success(self, collector: str, target_count: int):
        self.counters.inc("collection_success_total", {"collector": collector})
        self.gauges.set("collection_targets", target_count, {"collector": collector})

    # 分析指标
    def record_analysis_duration(self, date: str, duration_ms: float):
        self.histograms.observe("analysis_duration_ms", duration_ms, {"date": date})

    def record_sector_analysis(self, sector: str, logic_category: str, strength: float, duration_ms: float):
        self.counters.inc("sector_analysis_total", {"sector": sector, "category": logic_category})
        self.histograms.observe("sector_analysis_duration_ms", duration_ms, {"sector": sector})
        self.gauges.set("sector_logic_strength", strength, {"sector": sector})

    # LLM 指标
    def record_llm_call(self, module: str, success: bool, duration_ms: float):
        self.counters.inc("llm_call_total", {"module": module, "success": str(success)})
        self.histograms.observe("llm_call_duration_ms", duration_ms, {"module": module})

    # 事件指标
    def record_flip_event(self, flip_type: str):
        self.counters.inc("flip_event_total", {"flip_type": flip_type})

    def record_risk_alert(self, risk_factor: str):
        self.counters.inc("risk_alert_total", {"risk_factor": risk_factor})

    # 宏观指标
    def record_macro_state(self, state: str, score: float):
        self.gauges.set("macro_thesis_score", score)
        self.gauges.set("macro_state", {"state": state})
```

### 6.3 调试与回放

```bash
# 查看某日分析结果
python main.py --sector-replay --date 2026-04-16

# 对比多日分析结果
python main.py --sector-compare --dates 2026-04-14,2026-04-15,2026-04-16

# 查看某板块生命周期状态
python main.py --sector-lifecycle --sector "AI/算力"

# 查看翻转事件历史
python main.py --sector-flips --sector "AI/算力"

# 查看风险告警队列
python main.py --sector-issues --sector "AI/算力"

# 调试模式（详细日志）
python main.py --sector-analyze --date 2026-04-17 --debug

# 强制重跑宏观评估
python main.py --sector-macro-force-update
```

---

## 7. Skill 文件架构

### 7.1 完整目录结构（45 个文件）

```
~/.gstack/skills/sector-logic/
├── README.md                              # Skill 使用说明
│
├── logics/                                # 板块层：逻辑类型 skill（内聚分组）
│   ├── 产业趋势/
│   │   ├── definition.md                  # 逻辑类型定义
│   │   ├── framework.json                 # 评估框架（5 维度）
│   │   └── risk-template.json             # 风险模板（5 风险因素）
│   ├── 政策驱动/
│   │   ├── definition.md
│   │   ├── framework.json
│   │   └── risk-template.json
│   ├── 供需周期/
│   │   ├── definition.md
│   │   ├── framework.json
│   │   └── risk-template.json
│   ├── 流动性/
│   │   ├── definition.md
│   │   ├── framework.json
│   │   └── risk-template.json
│   ├── 事件驱动/
│   │   ├── definition.md
│   │   ├── framework.json
│   │   └── risk-template.json
│   ├── 估值重构/
│   │   ├── definition.md
│   │   ├── framework.json
│   │   └── risk-template.json
│   ├── 成本反转/
│   │   ├── definition.md
│   │   ├── framework.json
│   │   └── risk-template.json
│   ├── 技术革命/
│   │   ├── definition.md
│   │   ├── framework.json
│   │   └── risk-template.json
│   ├── 竞争格局变化/
│   │   ├── definition.md
│   │   ├── framework.json
│   │   └── risk-template.json
│   └── 制度变革/
│       ├── definition.md
│       ├── framework.json
│       └── risk-template.json
│
├── macro/                                 # 宏观层（全球事件驱动）
│   ├── evaluation-framework.json          # 3 维度评估框架（中+美+全球）
│   ├── sector-sensitivity-config.json     # Top15 板块敏感度配置
│   ├── state-classification.json          # macro_state 分类 + 事件触发规则
│   └── polymarket-config.json             # Polymarket 集成配置
│
├── stock/                                 # 个股层（4 维雷达图）
│   ├── four-dimension-radar.json          # 逻辑面/基本面/技术面/情绪面
│   ├── scoring-rules.json                 # 评分计算规则
│   ├── decision-matrix.json               # 决策矩阵
│   └── buffett-qualitative-filter.md      # Buffett 定性过滤器
│
├── lifecycle/                             # 生命周期管理（板块层）
│   ├── state-machine.json                 # 5 阶段状态机
│   ├── transition-rules.json              # 状态流转阈值
│   └── issue-queue-lifecycle.json         # Issue 队列生命周期
│
└── composite/                             # 综合决策层（纯代码，配置 skill 化）
    ├── weighting-config.json              # 三层分数组合权重
    ├── tier-thresholds.json               # Tier 分级阈值
    └── macro-switch-rules.json            # 宏观开关规则
```

### 7.2 SkillLoader 设计

```python
# src/sector_logic/skill_loader.py

class SectorLogicSkillLoader:
    """
    Skill 文件加载器

    目录结构:
    ~/.gstack/skills/sector-logic/
    ├── logics/{类型}/ (内聚分组)
    ├── macro/
    ├── stock/
    ├── lifecycle/
    └── composite/
    """

    def __init__(self, skill_dir: str = "~/.gstack/skills/sector-logic"):
        self.skill_dir = Path(skill_dir).expanduser()
        self._cache: Dict[str, Any] = {}

    # === 板块层 Skill 加载 ===

    def load_logic_definition(self, category: str) -> Optional[LogicTypeSkill]:
        """加载逻辑类型定义: logics/{类型}/definition.md"""
        cache_key = f"logic_def:{category}"
        if cache_key in self._cache:
            return self._cache[cache_key]

        path = self.skill_dir / "logics" / category / "definition.md"
        if not path.exists():
            return None

        content = path.read_text(encoding="utf-8")
        skill = self._parse_markdown_skill(content, LogicTypeSkill)
        if skill:
            self._cache[cache_key] = skill
        return skill

    def load_framework(self, category: str) -> Optional[Framework]:
        """加载评估框架: logics/{类型}/framework.json"""
        cache_key = f"framework:{category}"
        if cache_key in self._cache:
            return self._cache[cache_key]

        path = self.skill_dir / "logics" / category / "framework.json"
        if not path.exists():
            return None

        data = json.loads(path.read_text(encoding="utf-8"))
        framework = Framework(**data)
        self._cache[cache_key] = framework
        return framework

    def load_risk_template(self, category: str) -> Optional[RiskTemplate]:
        """加载风险模板: logics/{类型}/risk-template.json"""
        cache_key = f"risk_template:{category}"
        if cache_key in self._cache:
            return self._cache[cache_key]

        path = self.skill_dir / "logics" / category / "risk-template.json"
        if not path.exists():
            return None

        data = json.loads(path.read_text(encoding="utf-8"))
        template = RiskTemplate(**data)
        self._cache[cache_key] = template
        return template

    def list_logic_categories(self) -> List[str]:
        """列出所有逻辑类型"""
        logics_dir = self.skill_dir / "logics"
        if not logics_dir.exists():
            return []
        return [d.name for d in logics_dir.iterdir() if d.is_dir()]

    # === 宏观层 Skill 加载 ===

    def load_macro_framework(self) -> Optional[MacroFramework]:
        """macro/evaluation-framework.json"""
        return self._load_json_model("macro/evaluation-framework.json", MacroFramework)

    def load_sector_sensitivity(self) -> Optional[SectorSensitivityConfig]:
        """macro/sector-sensitivity-config.json"""
        return self._load_json_model("macro/sector-sensitivity-config.json", SectorSensitivityConfig)

    def load_macro_state_classification(self) -> Optional[MacroStateClassification]:
        """macro/state-classification.json"""
        return self._load_json_model("macro/state-classification.json", MacroStateClassification)

    def load_polymarket_config(self) -> Optional[PolymarketConfig]:
        """macro/polymarket-config.json"""
        return self._load_json_model("macro/polymarket-config.json", PolymarketConfig)

    # === 个股层 Skill 加载 ===

    def load_stock_radar(self) -> Optional[StockRadarConfig]:
        """stock/four-dimension-radar.json"""
        return self._load_json_model("stock/four-dimension-radar.json", StockRadarConfig)

    def load_stock_scoring_rules(self) -> Optional[StockScoringRules]:
        """stock/scoring-rules.json"""
        return self._load_json_model("stock/scoring-rules.json", StockScoringRules)

    def load_stock_decision_matrix(self) -> Optional[StockDecisionMatrix]:
        """stock/decision-matrix.json"""
        return self._load_json_model("stock/decision-matrix.json", StockDecisionMatrix)

    # === 生命周期 Skill 加载 ===

    def load_lifecycle_state_machine(self) -> Optional[LifecycleStateMachine]:
        """lifecycle/state-machine.json"""
        return self._load_json_model("lifecycle/state-machine.json", LifecycleStateMachine)

    def load_lifecycle_transition_rules(self) -> Optional[LifecycleTransitionRules]:
        """lifecycle/transition-rules.json"""
        return self._load_json_model("lifecycle/transition-rules.json", LifecycleTransitionRules)

    def load_issue_queue_lifecycle(self) -> Optional[IssueQueueLifecycle]:
        """lifecycle/issue-queue-lifecycle.json"""
        return self._load_json_model("lifecycle/issue-queue-lifecycle.json", IssueQueueLifecycle)

    # === 综合决策 Skill 加载 ===

    def load_composite_weighting(self) -> Optional[CompositeWeightingConfig]:
        """composite/weighting-config.json"""
        return self._load_json_model("composite/weighting-config.json", CompositeWeightingConfig)

    def load_composite_tier_thresholds(self) -> Optional[CompositeTierThresholds]:
        """composite/tier-thresholds.json"""
        return self._load_json_model("composite/tier-thresholds.json", CompositeTierThresholds)

    def load_macro_switch_rules(self) -> Optional[MacroSwitchRules]:
        """composite/macro-switch-rules.json"""
        return self._load_json_model("composite/macro-switch-rules.json", MacroSwitchRules)

    # === 通用方法 ===

    def _load_json_model(self, path: str, model_class: Type[BaseModel]) -> Optional[BaseModel]:
        """加载 JSON 文件并验证为 Pydantic 模型"""
        full_path = self.skill_dir / path
        if not full_path.exists():
            logger.warning(f"[SkillLoader] file not found: {path}")
            return None

        try:
            data = json.loads(full_path.read_text(encoding="utf-8"))
            return model_class(**data)
        except ValidationError as e:
            logger.error(f"[SkillLoader] validation error for {path}: {e}")
            return None
        except json.JSONDecodeError as e:
            logger.error(f"[SkillLoader] JSON parse error for {path}: {e}")
            return None

    def clear_cache(self):
        """清空缓存"""
        self._cache.clear()
```

---

## 8. Python 模块架构

### 8.1 目录结构

```
src/sector_logic/
├── __init__.py
│
├── skill_loader.py                    # Skill 文件加载器
├── schemas.py                         # Pydantic 数据模型
├── datastore.py                       # 快照式数据存储（已有）
├── engine.py                          # 分析引擎入口（重构）
├── cli.py                             # CLI 入口（更新）
│
├── collectors/                        # 数据采集层
│   ├── __init__.py
│   ├── base.py                        # AsyncCollector 基类（已有）
│   ├── runner.py                      # CollectionRunner（已有）
│   ├── macro_collector.py             # 宏观数据采集
│   ├── sector_collector.py            # 板块数据采集
│   ├── stock_collector.py             # 个股数据采集
│   └── polymarket_collector.py        # Polymarket 数据采集（新增）
│
├── agents/                            # 分析 Agent 层
│   ├── __init__.py
│   ├── macro_analyzer.py              # 宏观分析（新增）
│   ├── sector_agent.py                # 板块分析 Agent（重构）
│   ├── logic_extractor.py             # Stage 1: 逻辑提取（新增）
│   └── strength_evaluator.py          # Stage 2: 强度评估（新增）
│
├── services/                          # 业务服务层
│   ├── __init__.py
│   ├── risk_scanner.py                # 风险扫描（重构）
│   ├── lifecycle_manager.py           # 生命周期管理（新增）
│   ├── stock_radar_scorer.py          # 个股雷达评分（新增）
│   ├── buffett_filter.py              # Buffett 过滤器（新增）
│   ├── decision_matrix.py             # 决策矩阵（新增）
│   ├── composite_selector.py          # 综合决策（新增）
│   ├── operation_suggester.py         # 操作建议生成（新增）
│   ├── macro_impact_mapper.py         # 宏观影响映射（新增）
│   ├── event_trigger_detector.py      # 事件触发检测（新增）
│   ├── event_bus.py                   # 事件总线（新增）
│   └── metrics.py                     # 指标收集（新增）
│
└── models/                            # 数据模型（新增）
    ├── __init__.py
    ├── trading_logic.py               # TradingLogic 模型
    ├── sector_logic.py                # SectorLogic 模型
    ├── macro_context.py               # MacroContext 模型
    ├── stock_radar.py                 # StockRadar 模型
    ├── flip_event.py                  # LogicFlipEvent 模型
    └── lifecycle_state.py             # LifecycleState 模型
```

### 8.2 AnalysisEngine 重构

```python
# src/sector_logic/engine.py

class AnalysisEngine:
    """
    分析引擎：编排三层分析流程

    依赖注入:
    - DataStore: 数据读取
    - SkillLoader: 配置加载
    - LLM Client: AI 调用
    - EventBus: 事件推送
    """

    def __init__(
        self,
        datastore: DataStore,
        skill_loader: SectorLogicSkillLoader,
        llm_client,
        event_bus: EventBus,
        metrics: SectorLogicMetrics,
    ):
        self.datastore = datastore
        self.skill_loader = skill_loader
        self.llm_client = llm_client
        self.event_bus = event_bus
        self.metrics = metrics

        # 初始化各层分析器
        self.macro_analyzer = MacroAnalyzer(skill_loader, llm_client, datastore)
        self.macro_impact_mapper = MacroImpactMapper(skill_loader)
        self.sector_agent = SectorAgent(skill_loader, llm_client, datastore)
        self.stock_scorer = StockRadarScorer(skill_loader, llm_client)
        self.buffett_filter = BuffettFilter(skill_loader, llm_client)
        self.decision_matrix = DecisionMatrix(skill_loader)
        self.composite_selector = CompositeSelector(skill_loader)
        self.operation_suggester = OperationSuggester(skill_loader, llm_client)
        self.event_trigger_detector = EventTriggerDetector(skill_loader)

    async def run(self, d: date) -> AnalysisResult:
        """
        运行完整分析流程

        返回: AnalysisResult 包含所有层的分析结果
        """
        start_time = time.time()

        # Step 0: 前置检查
        await self._preflight_check(d)

        # Step 1: 宏观层分析
        macro_result = await self._run_macro_analysis(d)

        # Step 2: 板块层分析
        sector_results = await self._run_sector_analysis(d, macro_result)

        # Step 3: 个股层分析
        stock_results = await self._run_stock_analysis(d, sector_results)

        # Step 4: 综合决策
        composite_result = await self._run_composite_selection(
            d, macro_result, sector_results, stock_results
        )

        # Step 5: 输出与推送
        await self._publish_results(d, composite_result)

        duration_ms = (time.time() - start_time) * 1000
        self.metrics.record_analysis_duration(d.isoformat(), duration_ms)

        return AnalysisResult(
            date=d,
            macro=macro_result,
            sectors=sector_results,
            stocks=stock_results,
            composite=composite_result,
            duration_ms=duration_ms,
        )
```

---

## 9. 错误处理与降级策略

### 9.1 错误分类

```
┌─────────────────────────────────────────────────────────────────────┐
│                         错误分类与处理策略                              │
│                                                                      │
│  ┌─────────────────────────────────────────────────────────────┐    │
│  │ A 类：数据源错误                                               │    │
│  │  - 表现: API 超时、反爬、认证失败                               │    │
│  │  - 处理: 重试 ×3 → 备用数据源 → 缓存数据 → 标记缺失             │    │
│  │  - 影响: 该数据源对应的维度分数降低或标记 unknown                │    │
│  └─────────────────────────────────────────────────────────────┘    │
│                                                                      │
│  ┌─────────────────────────────────────────────────────────────┐    │
│  │ B 类：LLM 错误                                                │    │
│  │  - 表现: 超时、Rate Limit、返回格式错误                        │    │
│  │  - 处理: 重试 ×1 → rule-based fallback → 标记 unknown         │    │
│  │  - 影响: 该步骤输出降级，但不阻塞整个流程                        │    │
│  └─────────────────────────────────────────────────────────────┘    │
│                                                                      │
│  ┌─────────────────────────────────────────────────────────────┐    │
│  │ C 类：Skill 文件错误                                           │    │
│  │  - 表现: JSON 解析失败、schema 验证失败、文件缺失               │    │
│  │  - 处理: 使用缓存 skill → 使用内置默认值 → 报错                │    │
│  │  - 影响: 该 skill 对应的功能降级                                │    │
│  └─────────────────────────────────────────────────────────────┘    │
│                                                                      │
│  ┌─────────────────────────────────────────────────────────────┐    │
│  │ D 类：系统错误                                                 │    │
│  │  - 表现: 内存溢出、磁盘满、数据库连接失败                       │    │
│  │  - 处理: 记录错误 → 发送告警 → 中止当前分析                    │    │
│  │  - 影响: 当日分析失败，需人工介入                               │    │
│  └─────────────────────────────────────────────────────────────┘    │
└─────────────────────────────────────────────────────────────────────┘
```

### 9.2 降级链

```
正常流程
    │
    │ 数据源错误
    ▼
备用数据源
    │
    │ 备用数据源也失败
    ▼
使用缓存数据（最近一次成功采集）
    │
    │ 无缓存
    ▼
标记数据缺失 (data_missing = true)
    │
    ▼
分析层降级：跳过该维度或给默认分 (5 分)
    │
    ▼
输出中标记降级原因


正常流程
    │
    │ LLM 错误
    ▼
重试 ×1（不同 temperature）
    │
    │ 重试失败
    ▼
Rule-based Fallback
    │
    │ 无 fallback
    ▼
标记 unknown + 最近一次有效结果
    │
    ▼
输出中标记 LLM 调用失败
```

### 9.3 降级示例

```python
async def extract_logic_with_fallback(self, sector: str, d: date, data: Dict) -> TradingLogic:
    """逻辑提取带降级"""
    try:
        # 1. 尝试 LLM 提取
        return await self.logic_extractor.extract(sector, d, data)
    except LLMTimeoutError:
        logger.warning(f"[SectorAgent] LLM timeout for {sector}, retrying...")
        try:
            # 2. 重试一次（降低 temperature）
            return await self.logic_extractor.extract(sector, d, data, temperature=0.1)
        except LLMTimeoutError:
            logger.error(f"[SectorAgent] LLM retry failed for {sector}, using fallback")
            # 3. Rule-based fallback
            return self._rule_based_fallback(sector, d, data)
    except LLMFormatError as e:
        logger.error(f"[SectorAgent] LLM format error for {sector}: {e}")
        # 4. 格式错误，重试一次
        try:
            return await self.logic_extractor.extract(sector, d, data)
        except Exception:
            return self._rule_based_fallback(sector, d, data)
```

---

## 10. 实施阶段

### Phase 1: Skill 文件补齐（P0，3-4 天）

- [ ] 重构现有 Skill 目录为内聚分组
- [ ] 创建 macro/ 4 个 skill 文件
- [ ] 创建 stock/ 4 个 skill 文件
- [ ] 创建 lifecycle/ 3 个 skill 文件
- [ ] 创建 composite/ 3 个 skill 文件
- [ ] 更新 schemas.py 添加所有 Pydantic 模型
- [ ] 更新 SkillLoader 支持新目录结构

### Phase 2: 数据采集层扩展（P0，2-3 天）

- [ ] PolymarketCollector 实现
- [ ] MacroCollector 扩展（中美双维度）
- [ ] 数据源优先级与降级链实现
- [ ] 事件触发检测器实现

### Phase 3: 宏观层实现（P0，2-3 天）

- [ ] MacroAnalyzer 实现
- [ ] MacroImpactMapper 实现
- [ ] 宏观事件触发重跑机制
- [ ] 宏观分析集成测试

### Phase 4: 板块层重构（P0，3-4 天）

- [ ] LogicExtractor 实现
- [ ] StrengthEvaluator 实现
- [ ] RiskScanner 重构
- [ ] LifecycleManager 实现
- [ ] SectorAgent 重构

### Phase 5: 个股层实现（P0，3-4 天）

- [ ] StockRadarScorer 实现
- [ ] BuffettFilter 实现
- [ ] DecisionMatrix 实现

### Phase 6: 综合决策与输出（P0，2-3 天）

- [ ] CompositeSelector 实现
- [ ] OperationSuggester 实现
- [ ] EventBus 实现
- [ ] 事件推送集成

### Phase 7: 可观测性与测试（P1，2-3 天）

- [ ] Metrics 收集
- [ ] 结构化日志
- [ ] 集成测试
- [ ] 一致性测试
- [ ] 端到端测试

---

## 11. 文档管理

所有文档集中在项目目录下：

```
/Users/heyecheng/Program/llm/daily_stock_analysis-main/
├── .claude/reviews/
│   └── REQUIREMENTS.md                    # 需求文档（v1.3）
│
├── docs/
│   ├── sector-logic-skill-refactor-tech-design-v4.md  # 本文档
│   ├── design-risk.md                         # 设计风险分析
│   └── ...                                # 后续补充文档
│
├── src/sector_logic/                      # Python 代码
└── ~/.gstack/skills/sector-logic/         # Skill 文件
```

---

## 12. 关键问题深入分析

本章节内容已迁移至 `docs/design-risk.md`，请在该文档中查看详细的风险点与具体实现方案。

