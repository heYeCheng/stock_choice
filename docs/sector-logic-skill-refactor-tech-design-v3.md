# Sector Logic Skill 化重构 — 完整技术设计文档

**Version**: 3.0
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

### 1.2 当前问题

| 层级 | 当前实现 | 目标架构 | 差距 |
|------|----------|----------|------|
| **宏观层 (2.1)** | 无独立评估框架 | 3 维度评估 + 板块敏感度 + 状态分类 | 完全缺失 |
| **板块层 (2.2)** | rule-based, 硬编码在 Python | 10 类逻辑 skill 化 + LLM 驱动 + 生命周期管理 | Skill 文件已生成，代码未重构 |
| **个股层 (2.3)** | 占位符实现 | 4 维雷达图（逻辑面/基本面/技术面/情绪面）+ Buffett 过滤器 | 完全缺失 |
| **综合决策 (2.4)** | 无 | 三层分数组合 + 宏观开关 + 分层展示 | 完全缺失 |
| **生命周期管理** | FlipDetector 仅阈值比较 | 5 阶段状态机（放在板块层） | 部分实现 |

**根本问题**: 知识（评估维度、风险因素、分类规则）与代码强耦合，无法独立优化。

### 1.3 Skill 化原则

> **Skill 定义结构，LLM 填充内容。结构稳定，内容动态。**

- Skill 文件定义评估维度、权重、评分标准、风险因素、状态流转规则
- 代码只负责加载 Skill、调用 LLM、执行状态机
- 输出必须有据可查，不随 LLM 回答波动（Pydantic schema + 重试 + 降级）
- 每个逻辑类型的 skill 文件内聚在一个 folder 中，修改只需操作一个 folder

---

## 2. Skill 文件目录与结构设计

### 2.1 为什么按逻辑类型分组

**之前的设计问题**：logic-types/、frameworks/、risk-templates/ 三个目录，同类型文件分散在三处，修改一个逻辑类型需要跨 3 个文件。

**新设计**：每个逻辑类型一个 folder，包含该类型的所有 skill 文件。新增/删除逻辑类型只需操作一个 folder。

### 2.2 完整目录结构（~50 个文件）

```
~/.gstack/skills/sector-logic/
├── README.md                              # Skill 使用说明
│
├── logics/                                # 板块层：逻辑类型 skill（内聚分组）
│   ├── 产业趋势/
│   │   ├── definition.md                  # 逻辑类型定义（核心定义/典型场景/判定规则）
│   │   ├── framework.json                 # 评估框架（5 维度 + 权重 + 评分标准）
│   │   └── risk-template.json             # 风险模板（5 风险因素 + 信号源 + 触发条件）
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
│   ├── evaluation-framework.json          # 3 维度评估框架（流动性/政策方向/经济周期）
│   ├── sector-sensitivity-config.json     # Top15 板块敏感度配置（macro→sector 映射）
│   ├── state-classification.json          # macro_state 分类规则（宽松/中性/紧缩）
│   └── polymarket-config.json             # Polymarket 预测市场集成配置
│
├── stock/                                 # 个股层
│   ├── four-dimension-radar.json          # 四维雷达图定义（逻辑面/基本面/技术面/情绪面）
│   ├── scoring-rules.json                 # thesis_score × price_score 计算规则
│   ├── decision-matrix.json               # 决策矩阵规则（重点关注/观察/跳过/不参与）
│   └── buffett-qualitative-filter.md      # Buffett 定性过滤器框架
│
├── composite/                             # 综合决策层（纯代码，但配置 skill 化）
│   ├── weighting-config.json              # 三层分数组合权重配置
│   ├── tier-thresholds.json               # Tier 分级阈值（>0.7 重点关注等）
│   └── macro-switch-rules.json            # 宏观开关规则（macro_thesis_score < 0.3 降级）
│
└── lifecycle/                             # 生命周期管理（板块层）
    ├── state-machine.json                 # 5 阶段状态机（发现→追踪→监控→确认→输出）
    ├── transition-rules.json              # 状态流转阈值配置
    └── issue-queue-lifecycle.json         # Issue 队列生命周期（active→monitoring→resolved）
```

**总计**：10 个逻辑 folder × 3 文件 + 4 宏观 + 4 个股 + 3 综合决策 + 3 生命周期 + 1 README = **45 个文件**

### 2.3 Skill 文件格式规范

#### 逻辑类型定义 `logics/{类型}/definition.md`

```markdown
---
name: 产业趋势
category: logic-type
version: 1.0
---

## 核心定义

仅限于需求/供给变化和产业长期结构性扩张，不含单纯政策刺激或估值事件。

## 典型场景

- AI 算力爆发
- 固态电池突破
- 创新药出海

## 持续时间

数月至数年

## 判定规则

1. 必须有需求侧或供给侧的结构性变化证据
2. 必须有 2+ 高可信度数据源交叉验证
3. 排除单纯政策刺激事件（归类为"政策驱动"）
4. 排除估值事件（归类为"估值重构"）

## 评估框架

见同目录 `framework.json`

## 风险模板

见同目录 `risk-template.json`
```

#### 评估框架 `logics/{类型}/framework.json`

```json
{
  "logic_type": "产业趋势",
  "version": 1,
  "dimensions": [
    {
      "name": "需求验证",
      "weight": 0.3,
      "data_source": "下游订单、销量数据、云厂商资本开支",
      "scoring_prompt": "基于以下证据评估需求验证强度 (0-10 分)：\n..."
    },
    ...
  ],
  "metadata": {
    "created_at": "2026-04-17",
    "failure_count": 0
  }
}
```

#### 风险模板 `logics/{类型}/risk-template.json`

```json
{
  "logic_type": "产业趋势",
  "version": 1,
  "risk_factors": [
    {
      "risk": "需求不及预期",
      "source": "云厂商资本开支数据、下游订单、销量数据",
      "trigger_prompt": "判断以下数据是否构成'需求不及预期'风险：...",
      "action": "降低需求验证维度分数 → 降低 logic_strength",
      "suggestion": "减仓"
    },
    ...
  ]
}
```

---

## 3. 宏观层 Skill 设计（Macro Layer）

### 3.1 宏观评估框架 `macro/evaluation-framework.json`

宏观层评估 3 个维度，但**数据源包含全球事件**（不仅中国，还包括美国政策、关税战等）：

```json
{
  "layer": "macro",
  "version": 1,
  "update_frequency": "weekly",
  "event_triggered_update": true,
  "event_triggers": [
    "美联储突然加息/降息",
    "中美关税重大变化",
    "地缘冲突升级/缓和",
    "中国央行意外降准/降息",
    "Polymarket 重大概率变化（>20% 单日波动）"
  ],
  "dimensions": [
    {
      "name": "流动性",
      "weight": 0.4,
      "indicators": [
        "中国：M2_yoy, DR007, MLF_rate, 社融规模",
        "美国：Fed Funds Rate, 10Y Treasury, QE/QT 规模",
        "全球：美元指数(DXY), 全球流动性指数"
      ],
      "data_sources": ["央行官网", "美联储", "Tushare", "Bloomberg"],
      "scoring_prompt": "基于以下指标评估全球流动性 (0-10 分)：\n- 中国 M2 同比增速：>9% = 8+ 分，7-9% = 5-7 分，<7% = <5 分\n- 美联储政策方向：降息周期 = 宽松(+2 分)，加息周期 = 紧缩(-2 分)\n- 全球流动性指数：扩张 = 8+ 分，稳定 = 5-7 分，收缩 = <5 分"
    },
    {
      "name": "政策方向",
      "weight": 0.35,
      "indicators": [
        "中国：高层会议定调, 部委政策密度, 产业政策支持度",
        "美国：财政部表态, 贸易政策, 科技制裁方向",
        "国际：关税变化, 制裁/反制裁, 贸易谈判进展",
        "Polymarket：关税战概率, 政策转向概率"
      ],
      "data_sources": ["gov.cn", "白宫", "USTR", "Polymarket"],
      "scoring_prompt": "基于以下信号评估全球政策方向 (0-10 分)：\n- 中国高层会议定调：稳增长 = 偏暖，中性 = 中性，收紧 = 偏紧\n- 中美关系：缓和/合作 = +1 分，紧张/对抗 = -1 分\n- 关税政策：降关税 = 偏暖，加关税 = 偏紧\n- Polymarket 关税战概率：<30% = 偏暖，30-60% = 中性，>60% = 偏紧"
    },
    {
      "name": "经济周期",
      "weight": 0.25,
      "indicators": [
        "中国：PMI, CPI, PPI, 工业增加值, 进出口",
        "美国：非农就业, GDP, ISM PMI, 消费者信心",
        "全球：全球 PMI 综合指数, 大宗商品价格指数",
        "Polymarket：衰退概率, 软着陆概率"
      ],
      "data_sources": ["中国统计局", "美国 BEA/BLS", "Winds", "Polymarket"],
      "scoring_prompt": "基于以下指标评估全球经济周期 (0-10 分)：\n- 中国 PMI：>50.5 = 扩张(8+ 分)，49.5-50.5 = 临界(5-7 分)，<49.5 = 收缩(<5 分)\n- 美国 ISM PMI：>52 = 扩张(8+ 分)，48-52 = 临界，<48 = 收缩\n- Polymarket 衰退概率：<20% = 8+ 分，20-40% = 5-7 分，>40% = <5 分\n- 全球大宗商品价格：上行 = 需求修复(+1 分)，下行 = 需求疲软(-1 分)"
    }
  ],
  "aggregation": {
    "formula": "weighted_sum(dimensions) / 10.0",
    "macro_state_mapping": {
      "宽松": "macro_thesis_score >= 0.7",
      "中性": "0.4 <= macro_thesis_score < 0.7",
      "紧缩": "macro_thesis_score < 0.4"
    }
  }
}
```

### 3.2 板块敏感度配置 `macro/sector-sensitivity-config.json`

仅配置 **Top15 主流板块**：

```json
{
  "version": 1,
  "description": "Top15 主流板块对宏观三维度敏感度配置（-1.0 ~ +1.0）。宏观调整分 = LLM_impact_score × sector_sensitivity",
  "sectors": {
    "AI/算力": {
      "sensitivity": {"liquidity": 0.6, "policy": 0.7, "economic_cycle": 0.3},
      "rationale": "科技板块对流动性和政策敏感"
    },
    "半导体": {
      "sensitivity": {"liquidity": 0.5, "policy": 0.6, "economic_cycle": 0.4},
      "rationale": "半导体受政策和流动性双重影响"
    },
    "新能源": {
      "sensitivity": {"liquidity": 0.5, "policy": 0.8, "economic_cycle": 0.4},
      "rationale": "新能源高度依赖政策驱动"
    },
    "消费": {
      "sensitivity": {"liquidity": 0.3, "policy": 0.4, "economic_cycle": 0.8},
      "rationale": "消费对经济周期最敏感"
    },
    "医药": {
      "sensitivity": {"liquidity": 0.2, "policy": 0.6, "economic_cycle": 0.3},
      "rationale": "医药受集采政策影响大"
    },
    "银行": {
      "sensitivity": {"liquidity": -0.3, "policy": 0.1, "economic_cycle": 0.5},
      "rationale": "流动性宽松压缩息差(负面)，经济周期正面"
    },
    "黄金": {
      "sensitivity": {"liquidity": 0.8, "policy": 0.2, "economic_cycle": 0.1},
      "rationale": "黄金主要为流动性驱动"
    },
    "地产": {
      "sensitivity": {"liquidity": 0.7, "policy": 0.8, "economic_cycle": 0.6},
      "rationale": "地产对三项均高度敏感"
    },
    "军工": {
      "sensitivity": {"liquidity": 0.2, "policy": 0.9, "economic_cycle": 0.2},
      "rationale": "军工高度依赖国防政策和地缘事件"
    },
    "券商": {
      "sensitivity": {"liquidity": 0.7, "policy": 0.5, "economic_cycle": 0.5},
      "rationale": "券商对市场流动性和经济周期敏感"
    },
    "煤炭/能源": {
      "sensitivity": {"liquidity": 0.3, "policy": 0.4, "economic_cycle": 0.7},
      "rationale": "能源板块受全球经济周期影响大"
    },
    "钢铁/有色": {
      "sensitivity": {"liquidity": 0.4, "policy": 0.5, "economic_cycle": 0.7},
      "rationale": "周期性板块，对经济周期高度敏感"
    },
    "农业/养殖": {
      "sensitivity": {"liquidity": 0.2, "policy": 0.5, "economic_cycle": 0.5},
      "rationale": "农业受政策补贴和经济周期影响"
    },
    "化工": {
      "sensitivity": {"liquidity": 0.3, "policy": 0.3, "economic_cycle": 0.8},
      "rationale": "化工板块对经济周期和全球贸易高度敏感"
    },
    "光伏/风电": {
      "sensitivity": {"liquidity": 0.4, "policy": 0.8, "economic_cycle": 0.3},
      "rationale": "光伏/风电高度依赖新能源政策"
    }
  }
}
```

### 3.3 宏观状态分类 `macro/state-classification.json`

```json
{
  "version": 1,
  "state_definitions": {
    "宽松": {
      "min_score": 0.7,
      "description": "全球流动性宽松，政策友好，经济扩张",
      "system_action": "正常推荐"
    },
    "中性": {
      "min_score": 0.4,
      "max_score": 0.7,
      "description": "全球流动性适中，政策平稳，经济温和",
      "system_action": "正常推荐"
    },
    "紧缩": {
      "max_score": 0.4,
      "description": "全球流动性收紧，政策收紧，经济放缓",
      "system_action": "降低推荐强度"
    }
  },
  "macro_switch": {
    "threshold": 0.3,
    "action": "if macro_thesis_score < 0.3, 所有推荐最高 tier = 观察名单，所有仓位建议降级"
  },
  "event_triggered_update_rules": {
    "description": "周更为主，但遇到重大事件立即重新运行",
    "rules": [
      {
        "trigger": "美联储突然加息/降息超过 25BP",
        "action": "立即重新运行宏观评估"
      },
      {
        "trigger": "中美关税重大变化（加征/取消）",
        "action": "立即重新运行宏观评估"
      },
      {
        "trigger": "地缘冲突重大升级/缓和（战争/和平协议）",
        "action": "立即重新运行宏观评估"
      },
      {
        "trigger": "中国央行意外降准/降息",
        "action": "立即重新运行宏观评估"
      },
      {
        "trigger": "Polymarket 重大概率变化（单日波动 > 20%）",
        "action": "立即重新运行宏观评估"
      }
    ]
  }
}
```

### 3.4 Polymarket 集成配置 `macro/polymarket-config.json`

```json
{
  "version": 1,
  "description": "Polymarket 预测市场数据作为宏观和事件驱动的信号源",
  "markets": [
    {
      "id": "fed-rate-decision",
      "name": "美联储利率决议",
      "description": "下次 FOMC 会议利率变化概率",
      "macro_dimension": "流动性",
      "sensitivity": {"threshold": 0.2, "direction": "rate_change_probability"},
      "data_source": "https://polymarket.com/markets/fed-rate-decisions"
    },
    {
      "id": "us-china-tariffs",
      "name": "中美关税",
      "description": "中美新增关税概率",
      "macro_dimension": "政策方向",
      "sensitivity": {"threshold": 0.3, "direction": "tariff_increase_probability"},
      "data_source": "https://polymarket.com/markets/us-china-tariffs"
    },
    {
      "id": "us-recession",
      "name": "美国经济衰退",
      "description": "美国 12 个月内衰退概率",
      "macro_dimension": "经济周期",
      "sensitivity": {"threshold": 0.15, "direction": "recession_probability"},
      "data_source": "https://polymarket.com/markets/us-recession"
    },
    {
      "id": "geopolitical-risk",
      "name": "地缘冲突",
      "description": "地缘冲突升级概率",
      "macro_dimension": "政策方向",
      "sensitivity": {"threshold": 0.25, "direction": "conflict_escalation_probability"},
      "data_source": "https://polymarket.com/markets/geopolitical-risk"
    }
  ],
  "integration_rules": {
    "update_frequency": "每次宏观评估时抓取最新数据",
    "data_mapping": "Polymarket 概率值 → 宏观维度评分修正项（±1 分）",
    "weight_in_aggregation": 0.1,
    "threshold_for_event_trigger": "单日概率变化 > 20% 触发事件更新"
  }
}
```

---

## 4. 板块层 Skill 设计（Sector Layer）

### 4.1 板块五维雷达图

板块雷达图保持 5 维，但调整维度定义：

| 维度 | 评分要素 | 计算方式 |
|------|---------|---------|
| **板块逻辑面** | 主导逻辑 logic_strength + 逻辑趋势 | 由 TradingLogics 计算得出 |
| **板块基本面** | 板块整体盈利增速、估值分位、景气度 | 板块成分股财务指标聚合 + 行业景气指数 |
| **板块技术面** | **量价关系**：板块指数趋势、量价配合、支撑/阻力 | 板块指数 K 线量价分析（量价齐升/量缩价升/量价背离） |
| **板块资金面** | **板块级别资金净流入/流出、北向持仓变化** | 板块整体资金流向聚合（不依赖个股主力资金） |
| **板块情绪面** | 板块新闻热度、社交媒体讨论度、Polymarket 事件概率 | 新闻聚合 + 搜索指数 + Polymarket 相关市场 |

**为什么个股资金面不可靠**：个股资金流动容易被庄家操控（对倒、大单假象），但板块级别的资金流入/流出是市场真实关注度的体现，难以被单一参与者操控。

### 4.2 生命周期管理（板块层）

生命周期管理放在板块层，由 `SectorAgent` 管理 TradingLogic 的状态流转：

```
                    ┌─────────────────────────────────────┐
                    │                                     │
                    ▼                                     │
┌─────────────┐  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐
│  发现逻辑    │─▶│  追踪强度    │─▶│  监控拐点    │─▶│  确认切换    │
│  Discovery   │  │  Tracking   │  │  Monitoring  │  │ Confirmation│
└─────────────┘  └─────────────┘  └─────────────┘  └─────────────┘
       │                │                │                 │
       ▼                ▼                ▼                 ▼
  AI 多源数据扫描    每日 strength      检测关键信号        翻转确认(右侧)
  识别主导逻辑       计算 + 趋势更新    政策转向/成本突破    或前兆确认(左侧)
                     风险自动扫描       量价异动/龙头信号    输出操作建议

循环路径:
  确认后同一逻辑持续 ────────────▶ 回到 追踪强度（继续追踪）
  确认新逻辑出现 ────────────────▶ 回到 发现逻辑（新逻辑生命周期开始）
  监控发现信号但不足以确认 ──────▶ 回到 追踪强度（继续观察）
```

#### 状态机定义 `lifecycle/state-machine.json`

```json
{
  "version": 1,
  "managed_by": "SectorAgent",
  "states": [
    {
      "id": "discovery",
      "name": "发现逻辑",
      "description": "AI 扫描到新的信息模式，识别主导叙事",
      "initial_status": "emerging",
      "min_evidence": "1 高可信度源 + 1 中可信度源交叉验证",
      "quality_gate": "至少一个高可信度源（官方文件/券商报告）+ 一个中可信度源（主流财经媒体）"
    },
    {
      "id": "tracking",
      "name": "追踪强度",
      "description": "每日计算 logic_strength，更新 strength_trend，执行风险自动扫描",
      "status_transitions": {
        "emerging → dominant": "logic_strength >= 0.5 AND logic_thesis_score >= 0.5",
        "dominant → secondary": "logic_strength 降至 0.3-0.5 或被新逻辑接近",
        "secondary → fading": "logic_strength < 0.3 AND trend = declining",
        "fading → dead": "逻辑证伪或被明确替代"
      },
      "frequency": "daily",
      "strength_trend_calculation": {
        "window": 3,
        "increasing": "连续 3 日累计增加 > +0.05",
        "declining": "连续 3 日累计减少 > -0.05",
        "stable": "3 日内累计变化在 ±0.05 范围内"
      }
    },
    {
      "id": "monitoring",
      "name": "监控拐点",
      "description": "检测翻转信号，输出 signal_events",
      "monitor_signals": [
        "政策转向信号：政策文件变化、部委表态变化",
        "成本突破信号：关键原材料/产品成本突破阈值",
        "量价异动信号：板块成交量/价格异常波动",
        "龙头订单信号：中军/龙头公司订单、业绩、产能变化",
        "券商评级变动：集中上调或下调评级",
        "风险因素触发：risk_template 中的风险信号被扫描到",
        "Polymarket 信号：相关预测概率大幅变化"
      ],
      "signal_classification": {
        "left_side": "逻辑即将翻转的前兆（强度尚未变化但信号已出现）",
        "right_side": "逻辑已经开始翻转（强度已变化、新逻辑 logic_strength 上升）"
      }
    },
    {
      "id": "confirmation",
      "name": "确认切换",
      "description": "翻转条件满足，生成 LogicFlipEvent",
      "flip_triggers": [
        "当前 dominant logic_strength < 0.3（逻辑瓦解）",
        "新逻辑 logic_strength > dominant × 0.8（新逻辑接近超越）",
        "价格行为与当前主导逻辑方向连续 3 日背离"
      ],
      "output": "LogicFlipEvent + 操作建议（含 invalidation 条件）"
    },
    {
      "id": "output",
      "name": "输出决策",
      "description": "K 线逻辑标注 + 板块操作建议",
      "outputs": [
        "板块 K 线逻辑标注（彩色条带 + 翻转标记）",
        "板块操作建议：方向 + 仓位 + 止损条件",
        "issue_queue 更新"
      ]
    }
  ],
  "transitions": [
    {"from": "discovery", "to": "tracking", "condition": "quality_gate_passed"},
    {"from": "tracking", "to": "monitoring", "condition": "logic_strength >= 0.5 AND status = dominant"},
    {"from": "monitoring", "to": "confirmation", "condition": "flip_trigger_triggered"},
    {"from": "confirmation", "to": "output", "condition": "always"},
    {"from": "output", "to": "tracking", "condition": "same_logic_continues"},
    {"from": "output", "to": "discovery", "condition": "new_logic_emerges"},
    {"from": "tracking", "to": "monitoring", "condition": "monitoring_signal_detected"}
  ]
}
```

#### 状态流转阈值 `lifecycle/transition-rules.json`

```json
{
  "version": 1,
  "thresholds": {
    "dominant": {
      "description": "标记主导逻辑",
      "logic_thesis_score": ">= 0.5",
      "logic_strength": ">= 0.5"
    },
    "secondary": {
      "description": "次要逻辑",
      "logic_strength": "0.3 ~ 0.5 或被新逻辑接近"
    },
    "fading": {
      "description": "衰退标记",
      "logic_strength": "< 0.3",
      "strength_trend": "declining"
    },
    "dead": {
      "description": "逻辑证伪",
      "conditions": ["逻辑被明确替代", "风险因素持续触发", "价格行为持续背离"]
    }
  },
  "flip_detection": {
    "trigger_1": {
      "name": "主导逻辑瓦解",
      "condition": "dominant logic_strength < 0.3"
    },
    "trigger_2": {
      "name": "新逻辑接近超越",
      "condition": "new logic logic_strength > dominant × 0.8"
    },
    "trigger_3": {
      "name": "价格行为背离",
      "condition": "price_direction != logic_direction for 3+ consecutive days"
    }
  },
  "confidence_mapping": {
    "推荐": 0.9,
    "观察": 0.5,
    "跳过": 0.3,
    "不参与": 0.1
  }
}
```

#### Issue 队列生命周期 `lifecycle/issue-queue-lifecycle.json`

```json
{
  "version": 1,
  "queue_lifecycle": {
    "stages": [
      {
        "stage": "active",
        "entry_condition": "风险因素被 signal_data 匹配并确认触发",
        "display": "在 Dashboard 中按严重程度排序展示",
        "exit_condition": "连续 3 日未出现新风险信号",
        "next_stage": "monitoring"
      },
      {
        "stage": "monitoring",
        "entry_condition": "从 active 自动流转",
        "display": "标记为 monitoring，仍可见但不突出",
        "exit_condition": "logic_strength 恢复到触发前水平 OR logic.status = dead",
        "next_stage": "resolved"
      },
      {
        "stage": "resolved",
        "entry_condition": "从 monitoring 自动流转",
        "action": "移出 issue_queue"
      }
    ],
    "display": {
      "format": "{板块名称} | {逻辑ID} | {风险因素} | {触发信号摘要} | {自动动作: logic_strength 降 X 分} | {建议: 观察/减仓/离场}",
      "sort_key": "severity = logic_strength_drop × current_logic_strength",
      "sort_order": "desc"
    }
  }
}
```

---

## 5. 个股层 Skill 设计（Stock Layer）

### 5.1 四维雷达图定义 `stock/four-dimension-radar.json`

个股层 **4 维雷达图**（不含资金面，个股资金面不可靠）：

```json
{
  "layer": "stock",
  "version": 1,
  "radar_dimensions": [
    {
      "name": "逻辑面",
      "weight": 0.25,
      "components": [
        {
          "name": "板块逻辑一致性",
          "formula": "sector_logic_strength × consistency_coefficient(0-1)",
          "data_source": "板块主导逻辑结果"
        },
        {
          "name": "个股催化剂",
          "formula": "sum(catalyst_score × recency_weight)",
          "data_source": "个股新闻、公告、研报"
        }
      ],
      "scoring_prompt": "评估个股逻辑面强度 (0-10 分)：\n- 与所属板块主导逻辑的一致性：完全一致=8+ 分，部分相关=5-7 分，无关或矛盾=<5 分\n- 个股近期催化剂事件：有重大利好=+2 分，有普通利好=+1 分，无或利空=0 分"
    },
    {
      "name": "基本面",
      "weight": 0.3,
      "components": [
        {"name": "估值分位", "formula": "PE/PB 历史百分位(反向)", "data_source": "Tushare/AKShare"},
        {"name": "盈利质量", "formula": "ROE × 毛利率 × 净利率", "data_source": "财报"},
        {"name": "成长性", "formula": "营收增速 × 净利增速", "data_source": "财报"},
        {"name": "现金流", "formula": "经营性现金流/净利润", "data_source": "财报"},
        {"name": "护城河", "formula": "Buffett 定性评估", "data_source": "研报 + AI 分析"}
      ],
      "scoring_prompt": "评估个股基本面 (0-10 分)：\n- 估值：PE/PB < 30% 分位 = 8+ 分，30-70% = 5-7 分，>70% = <5 分\n- 盈利：ROE >15% = 8+ 分，10-15% = 5-7 分，<10% = <5 分\n- 成长：营收增速 >20% = 8+ 分，10-20% = 5-7 分，<10% = <5 分\n- 现金流：OCF/净利润 >1 = 健康，0.5-1 = 正常，<0.5 = 警惕\n- 护城河：widening = +1 分，stable = 0 分，narrowing = -1 分"
    },
    {
      "name": "技术面",
      "weight": 0.25,
      "components": [
        {"name": "趋势方向", "formula": "MA 排列 + MACD", "data_source": "K 线数据"},
        {"name": "量价关系", "formula": "量价相关性 + 量价齐升/量缩价升/量价背离", "data_source": "成交量 + 价格"},
        {"name": "支撑/阻力", "formula": "关键价位距离", "data_source": "技术指标"}
      ],
      "scoring_prompt": "评估个股技术面 (0-10 分)：\n- 趋势：多头排列 = 8+ 分，震荡 = 5-7 分，空头排列 = <5 分\n- 量价：量价齐升 = 8+ 分，量缩价升 = 5-7 分，量价齐跌 = <5 分，量价背离 = 警惕\n- 支撑：远离支撑位(>5%) = 8+ 分，接近支撑位 = 5-7 分，已破支撑 = <5 分"
    },
    {
      "name": "情绪面",
      "weight": 0.2,
      "components": [
        {"name": "FinBERT 情绪", "formula": "新闻情绪聚合(-1~1→0~10)", "data_source": "新闻聚合"},
        {"name": "搜索指数", "formula": "百度指数趋势", "data_source": "百度指数"},
        {"name": "社交讨论", "formula": "雪球/淘股吧讨论热度与倾向", "data_source": "社交平台"}
      ],
      "scoring_prompt": "评估个股情绪面 (0-10 分)：\n- FinBERT：>0.5 = 8+ 分，0-0.5 = 5-7 分，<0 = <5 分\n- 搜索指数：快速上升 = 8+ 分，稳定 = 5-7 分，下降 = <5 分\n- 社交讨论：正面讨论主导 = 8+ 分，中性 = 5-7 分，负面主导 = <5 分"
    }
  ],
  "aggregation": {
    "stock_thesis_score": "weighted_sum(radar_dimensions) / 10.0",
    "stock_price_score": "技术面维度分数 / 10.0"
  },
  "note": "个股层不包含资金面维度。个股资金流动容易被庄家操控（对倒、大单假象），不可靠。板块级别的资金面已在板块层评估。"
}
```

### 5.2 评分规则 `stock/scoring-rules.json`

```json
{
  "version": 1,
  "thesis_score_calculation": {
    "formula": "sum(dimension_score × dimension_weight)",
    "dimension_weights": {
      "逻辑面": 0.25,
      "基本面": 0.3,
      "技术面": 0.25,
      "情绪面": 0.2
    }
  },
  "price_score_calculation": {
    "formula": "技术面维度分数 / 10.0",
    "description": "价格行为评分直接复用技术面维度分数"
  },
  "quality_gates": {
    "min_data_dimensions": 3,
    "confidence_mapping": {
      "high": "4 个维度均有数据",
      "medium": "3 个维度有数据",
      "low": "<3 个维度有数据"
    }
  },
  "buffett_override": {
    "description": "Buffett 定性过滤器不改变 stock_thesis_score 数值，但可强制降级 tier",
    "override_conditions": [
      "护城河持续收窄(连续 2 期 narrowing) → 从重点关注降级到观察",
      "管理诚信存疑 → 从重点关注降级到观察",
      "行业结构性恶化 → 从重点关注降级到观察"
    ]
  }
}
```

### 5.3 决策矩阵 `stock/decision-matrix.json`

```json
{
  "version": 1,
  "matrix": {
    "description": "个股决策矩阵：thesis_score × price_score → tier + action",
    "cells": [
      {
        "condition": "thesis_score >= 0.7 AND price_score >= 0.7 AND 四维无明显短板",
        "tier": "重点关注",
        "action": "推荐",
        "position_suggestion": "可重仓（若宏观开关未触发）"
      },
      {
        "condition": "thesis_score >= 0.7 AND price_score < 0.7",
        "tier": "观察名单",
        "action": "观察（逻辑对但市场没跟）",
        "position_suggestion": "轻仓试探"
      },
      {
        "condition": "thesis_score < 0.7 AND price_score >= 0.7",
        "tier": "跳过",
        "action": "跳过（市场在交易但逻辑不清）",
        "position_suggestion": "不参与"
      },
      {
        "condition": "thesis_score < 0.5 OR price_score < 0.5",
        "tier": "不参与",
        "action": "不参与",
        "position_suggestion": "不参与"
      }
    ]
  },
  "tier_display": {
    "重点关注": "推荐分数 > 0.7 且四维雷达图各维度都强（最低维度 ≥ 5）",
    "观察名单": "推荐分数 0.5-0.7 或存在单一维度短板",
    "其余": "推荐分数 < 0.5，可展开查看"
  }
}
```

### 5.4 Buffett 定性过滤器 `stock/buffett-qualitative-filter.md`

```markdown
---
name: Buffett 定性过滤器
category: stock-qualitative
version: 1.0
---

## 核心定位

Buffett 定性分析**不直接改变数值化的 `stock_thesis_score` 计算公式**。

作用：
1. **快速否决**：满足否决条件 → 从"重点关注"降级到"观察名单"
2. **定性标签**：在个股详情页展示护城河类型、趋势、管理质量
3. **透明提示**：量化评分高但定性存疑时，界面明确提示

## 五类护城河

| 护城河类型 | 评估要素 | 数据来源 |
|-----------|---------|---------|
| 无形资产 | 品牌溢价、专利数量、牌照壁垒 | 研报、专利数据库 |
| 成本优势 | 规模效应、独特资源、地理位置 | 财报、行业报告 |
| 转换成本 | 用户粘性、生态系统、数据迁移成本 | 用户调研、财报 |
| 网络效应 | 用户增长带动价值、双边市场 | 用户数据、平台指标 |
| 有效规模 | 利基市场占有率、竞争者进入壁垒 | 市场份额数据 |

## 护城河趋势判断

- **widening**（拓宽）：护城河持续加深，竞争力增强
- **stable**（稳定）：护城河维持现状
- **narrowing**（收窄）：护城河削弱，竞争力下降 → **连续 2 期触发降级**

## 管理质量评估

| 维度 | 评估标准 |
|------|---------|
| 资本配置 | ROIC > WACC = 优秀，= 一般，< = 差 |
| 诚信记录 | 无违规/财务造假 = 优秀，有小问题 = 关注，有重大违规 = 否决 |
| 股东利益 | 分红/回购 = 友好，无动作 = 中性，损害股东利益 = 否决 |

## 否决条件（强制降级）

满足以下任一条件 → 从"重点关注"降级到"观察名单"：
1. 护城河连续 2 期 narrowing
2. 管理诚信存疑（财务造假、重大违规、利益输送）
3. 行业结构性恶化（政策禁止性变化、技术淘汰）

## 输出格式

```json
{
  "moat_types": ["无形资产", "成本优势"],
  "moat_trend": "widening",
  "management_quality": "high",
  "qualitative_flags": [],
  "override_triggered": false,
  "override_reason": null
}
```
```

---

## 6. 综合决策层设计（Composite Selection）

### 6.1 权重配置 `composite/weighting-config.json`

```json
{
  "version": 1,
  "stock_recommendation_formula": {
    "description": "个股推荐分数 = f(macro, sector, stock)",
    "formula": "stock_thesis_score × 0.5 + sector_logic_strength × 0.3 + sector_macro_adjustment × 0.2",
    "weights": {
      "stock_thesis": 0.5,
      "sector_logic": 0.3,
      "sector_macro": 0.2
    }
  },
  "sector_filter": {
    "description": "板块筛选规则",
    "method": "按 sector_logic_strength 排序，选 top5 作为重点推荐板块"
  },
  "operation_suggestion": {
    "format": "方向（看多/看空/观望）+ 仓位（轻仓/半仓/重仓）+ 止损条件",
    "constraints": [
      "不给具体入场价位",
      "不给目标价",
      "不给具体止损价",
      "止损条件基于量价信号描述",
      "符合'跟随不预测'原则"
    ],
    "examples": [
      "看多，轻仓试探，若跌破前低或量能连续萎缩则离场",
      "观望，逻辑面模糊，不建议参与",
      "看多但需等待，技术面尚未确认，待放量突破后再入场"
    ]
  }
}
```

### 6.2 Tier 分级阈值 `composite/tier-thresholds.json`

```json
{
  "version": 1,
  "tier_mapping": {
    "重点关注": {
      "min_score": 0.7,
      "additional_requirements": ["四维/五维雷达图无明显短板（最低维度 ≥ 5）"]
    },
    "观察名单": {
      "min_score": 0.5,
      "max_score": 0.7,
      "or_condition": "存在单一维度短板（某维度 < 5）"
    },
    "其余": {
      "max_score": 0.5
    }
  },
  "macro_cap": {
    "description": "宏观环境恶劣时的 tier 上限",
    "condition": "macro_thesis_score < 0.3",
    "action": "所有推荐最高 tier = 观察名单，所有仓位建议降级一级"
  }
}
```

### 6.3 宏观开关规则 `composite/macro-switch-rules.json`

```json
{
  "version": 1,
  "macro_switch": {
    "threshold": 0.3,
    "description": "当宏观环境极度恶化时，系统整体降低推荐强度",
    "rules": [
      {
        "condition": "macro_thesis_score < 0.3",
        "actions": [
          "所有个股推荐最高 tier 降为 观察名单",
          "所有仓位建议降级一级（重仓→半仓，半仓→轻仓，轻仓→不参与）",
          "在推荐结果中明确标注原因：宏观环境不佳，建议谨慎"
        ]
      }
    ]
  },
  "position_downgrade_map": {
    "重仓": "半仓",
    "半仓": "轻仓",
    "轻仓": "不参与"
  }
}
```

---

## 7. 完整系统架构与数据流

### 7.1 三层评分架构

```
┌─────────────────────────────────────────────────────────────────────┐
│  宏观层 (Macro Layer)                                                │
│                                                                      │
│  输入: 中国 M2/DR007/PMI + 美国 Fed/ISM/非农 + 关税 + Polymarket       │
│  Skill: macro/evaluation-framework.json                              │
│         macro/sector-sensitivity-config.json                         │
│         macro/state-classification.json                              │
│         macro/polymarket-config.json                                 │
│                                                                      │
│  处理: LLM 评估 3 维度 → 加权计算 → macro_thesis_score               │
│        LLM 解读宏观→板块差异化影响 → sector_macro_adjustment          │
│        频率: 周更，但重大事件触发立即重跑                               │
│                                                                      │
│  输出: MacroContext {                                                │
│    macro_thesis_score: 0.72,                                         │
│    macro_state: "宽松",                                              │
│    macro_radar: {流动性: 8, 政策方向: 7, 经济周期: 6}                │
│    data_sources: {china: {...}, us: {...}, polymarket: {...}}       │
│  }                                                                   │
└──────────────────────┬──────────────────────────────────────────────┘
                       │ macro_context (全局注入)
                       │ sector_macro_impact (差异化影响)
                       ▼
┌─────────────────────────────────────────────────────────────────────┐
│  板块层 (Sector Layer)                                               │
│                                                                      │
│  输入: 板块 OHLCV, 资金流向(板块级), 新闻, 政策, 供应链信号              │
│  Skill: logics/{逻辑类型}/ (30 文件，内聚在 10 folder)                │
│         lifecycle/state-machine.json                                 │
│         lifecycle/transition-rules.json                              │
│         lifecycle/issue-queue-lifecycle.json                         │
│                                                                      │
│  处理: SectorAgent 管理完整生命周期                                    │
│    Stage 1: LogicExtractor.extract() → TradingLogic                  │
│    Stage 2: StrengthEvaluator.evaluate() → logic_strength             │
│    Stage 3: RiskScanner.scan() → issue_queue                          │
│    Stage 4: LifecycleManager.check() → 状态流转 + LogicFlipEvent     │
│                                                                      │
│  输出: SectorLogic {                                                 │
│    sector_logic_strength: 0.68,                                      │
│    sector_dominant_logic_id: "logic_2026_04_cpo_ai_demand",          │
│    sector_logic_status: "dominant",                                  │
│    sector_radar: {logic: 8.2, fundamental: 7.5, technical: 7.0,      │
│                   capital_flow: 6.8, sentiment: 7.2},                │
│    sector_thesis_score: 0.74,                                        │
│    sector_price_score: 0.68,                                         │
│    sector_macro_adjustment: 0.15,                                    │
│    issue_queue: [...]                                                │
│  }                                                                   │
│  频率: 每日收盘后                                                      │
└──────────────────────┬──────────────────────────────────────────────┘
                       │ sector_dominant_logic
                       │ sector_logic_strength
                       │ sector_macro_adjustment
                       ▼
┌─────────────────────────────────────────────────────────────────────┐
│  个股层 (Stock Layer)                                                │
│                                                                      │
│  输入: 个股 OHLCV, 财务指标, 新闻, sector_result                      │
│  Skill: stock/four-dimension-radar.json                              │
│         stock/scoring-rules.json                                     │
│         stock/decision-matrix.json                                   │
│         stock/buffett-qualitative-filter.md                          │
│                                                                      │
│  处理:                                                               │
│    1. 四维雷达图评分 → stock_thesis_score, stock_price_score         │
│       (逻辑面/基本面/技术面/情绪面 — 不含资金面)                        │
│    2. Buffett 定性过滤器 → 强制降级检查                               │
│    3. 决策矩阵 → tier (重点关注/观察名单/跳过/不参与)                   │
│                                                                      │
│  输出: StockRadar {                                                  │
│    stock_thesis_score: 0.82,                                         │
│    stock_price_score: 0.75,                                          │
│    stock_radar: {logic: 8.5, fundamental: 7.8,                       │
│                  technical: 7.2, sentiment: 7.6},                    │
│    tier: "重点关注",                                                  │
│    stock_recommend_score: 0.78,                                      │
│    buffett_override: {triggered: false, reason: null}                │
│  }                                                                   │
│  频率: 每日收盘后 (top200 + 用户自选)                                  │
└──────────────────────┬──────────────────────────────────────────────┘
                       │ stock_thesis_score
                       │ stock_price_score
                       │ stock_recommend_score
                       ▼
┌─────────────────────────────────────────────────────────────────────┐
│  综合决策层 (Composite Selection)                                      │
│                                                                      │
│  Skill: composite/weighting-config.json                              │
│         composite/tier-thresholds.json                               │
│         composite/macro-switch-rules.json                            │
│  (纯代码实现，仅配置 skill 化)                                          │
│                                                                      │
│  处理:                                                               │
│    1. 宏观开关: if macro_thesis_score < 0.3 → 降级                    │
│    2. 板块筛选: top5 by sector_logic_strength                         │
│    3. 个股加权: stock × 0.5 + sector × 0.3 + macro_adj × 0.2         │
│    4. 分层展示: >0.7 重点关注, 0.5-0.7 观察, <0.5 其余                │
│                                                                      │
│  输出: Tiered Recommendations {                                      │
│    重点关注: [StockA, StockB, ...],                                  │
│    观察名单: [StockC, StockD, ...],                                  │
│    其余: [StockE, ...]                                               │
│  }                                                                   │
└─────────────────────────────────────────────────────────────────────┘
```

### 7.2 数据流（含异常路径）

```
输入层                          处理层                           输出层
─────────                      ─────────                       ─────────

中国宏观数据 ──┐
美国宏观数据 ──┼──▶ MacroAnalyzer ──▶ MacroContext ──┐
Polymarket ──┘   │ (周更 + 事件触发) │ (每周更新)     │   │
                 │                   │                │   │
                 │         event_triggered? ──────────┤   │
                 │         Yes → 立即重跑              │   │
                 │                                    ▼   │
板块新闻 ──┐     │                   ┌──────────────┐   ┌──────────────┐
资金数据 ──┼──▶ SectorAgent ──▶ SectorLogic ─────────┤               │
OHLCV ───┘     │  (板块层生命周期)  │ (每日分析)     │   │              │
               │                   │                │   │              │
               │              LifecycleManager       │   │              │
               │              FlipDetector           │   ┌──────────▼──────────┐
               │                   │                 │   │ CompositeSelector   │
财务数据 ──┐   │                   ▼                 │   │ (纯代码 + skill 配置)│
OHLCV ───┼──▶ StockScorer ──▶ StockRadar ──────────┤   │                     │
新闻 ────┘     │              (每日扫描)             │   │ stock × 0.5          │
               │                   │                 │   │ + sector × 0.3       │
               │              Buffett Filter         │   │ + macro_adj × 0.2    │
               │              (定性否决)             │   └──────────┬──────────┘
               │                   │                 │              │
               │                   ▼                 │              ▼
               │            StockRadar ──────────────┘       Tiered Recommendations
               │            (带 override flags)              (重点关注/观察/其余)
               │
异常路径:
  - 宏观数据缺失 → 使用最近一次宏观数据 + 标记 stale
  - 事件触发检测失败 → 跳过事件触发，按周更节奏继续
  - Polymarket 数据不可用 → 跳过 Polymarket 修正项，不影响宏观评估
  - LLM 调用失败 → 重试 ×1 → 仍失败 → status="unknown"
  - 板块数据缺失 → 跳过该板块，标记 error
  - 个股数据缺失 → 跳过该个股，标记 error
  - 宏观开关触发 → 所有 tier 上限降级，仓位建议降级
```

### 7.3 生命周期状态持久化

生命周期状态需要跨日持久化：

```
DataStore (snapshots/)
├── 2026-04-16/
│   ├── macro.json
│   ├── sectors/
│   │   ├── CPO.json           ← 包含 sector_logic + lifecycle_state
│   │   └── AI.json
│   └── stocks/
│       └── 300502.json
├── lifecycle_states/           ← 新增：生命周期状态持久化目录
│   ├── CPO_ai_demand.json     ← 记录该逻辑当前生命周期状态
│   ├── CPO_competition.json
│   └── ...
└── metadata.json
```

每个逻辑的生命周期状态文件：
```json
{
  "logic_id": "logic_2026_04_cpo_ai_demand",
  "sector": "CPO/光通信模块",
  "category": "产业趋势",
  "current_state": "tracking",
  "status": "dominant",
  "logic_strength": 0.72,
  "strength_history": [0.68, 0.70, 0.72],
  "strength_trend": "increasing",
  "identified_date": "2026-03-15",
  "last_updated": "2026-04-16",
  "issue_queue_count": 1,
  "flip_events": []
}
```

---

## 8. LLM 随机性防护

| 风险 | 防护措施 |
|------|----------|
| **逻辑分类不一致** | Skill 预定义 10 类逻辑 + 判定规则，LLM 只能从预定义目录选择 |
| **维度评分波动** | Framework 预定义维度 + 数据源 + 评分标准，LLM 只评分 |
| **风险匹配漂移** | Risk Template 预定义风险因素 + 信号源，LLM 只做匹配判断 |
| **宏观评估波动** | Macro Framework 预定义指标 + 评分标准，LLM 基于指标评分 |
| **个股评分波动** | Stock Radar 预定义维度 + 计算公式，LLM 只评分不改变结构 |
| **Polymarket 数据异常** | 概率值范围校验 (0-1)，单日变化 > 50% 标记异常并忽略 |
| **输出格式不稳定** | Pydantic schema 强制验证，失败重试 → 降级为 unknown |
| **LLM 完全失败** | 降级：macro 用最近一次数据，sector 标记 unknown，stock 跳过 |

---

## 9. 迁移路径与实施阶段

### Phase 1: Skill 文件补齐与重构（P0，3-4 天）

| 任务 | 产出 | 优先级 |
|------|------|--------|
| 重构现有 Skill 目录 | 将 logic-types/ + frameworks/ + risk-templates/ 合并为 logics/{类型}/ | P0 |
| 宏观层 Skill | `macro/evaluation-framework.json`, `macro/sector-sensitivity-config.json`, `macro/state-classification.json`, `macro/polymarket-config.json` | P0 |
| 个股层 Skill | `stock/four-dimension-radar.json`, `stock/scoring-rules.json`, `stock/decision-matrix.json`, `stock/buffett-qualitative-filter.md` | P0 |
| 生命周期 Skill | `lifecycle/state-machine.json`, `lifecycle/transition-rules.json`, `lifecycle/issue-queue-lifecycle.json` | P0 |
| 综合决策 Skill | `composite/weighting-config.json`, `composite/tier-thresholds.json`, `composite/macro-switch-rules.json` | P0 |
| Schema 更新 | `schemas.py` 添加所有新的 Pydantic 模型 | P0 |
| SkillLoader 更新 | 支持加载 logics/{类型}/ 内聚目录 + macro/stock/lifecycle/composite 层 | P0 |

### Phase 2: 宏观层实现（P0，2-3 天）

| 任务 | 产出 | 优先级 |
|------|------|--------|
| MacroAnalyzer | `src/sector_logic/agents/macro_analyzer.py` — LLM 评估宏观三维度（含中美 + Polymarket） | P0 |
| PolymarketFetcher | `src/sector_logic/collectors/polymarket_collector.py` — 抓取 Polymarket 预测数据 | P0 |
| MacroImpactMapper | `src/sector_logic/services/macro_impact_mapper.py` — 计算 sector_macro_adjustment | P0 |
| FrameworkCache 重构 | 改为从 skill 文件加载 | P0 |

### Phase 3: 板块层重构（P0，3-4 天）

| 任务 | 产出 | 优先级 |
|------|------|--------|
| LogicExtractor | `src/sector_logic/agents/logic_extractor.py` — Stage 1 LLM 逻辑分类 | P0 |
| StrengthEvaluator | `src/sector_logic/agents/strength_evaluator.py` — Stage 2 LLM 维度评分 | P0 |
| RiskScanner 重构 | `src/sector_logic/risk_scanner.py` — Stage 3 LLM 风险匹配 | P0 |
| LifecycleManager | `src/sector_logic/services/lifecycle_manager.py` — 5 阶段状态机（放在板块层） | P0 |
| SectorAgent 重构 | `src/sector_logic/agents/sector_agent.py` — 整合 Stage 1-4 + 生命周期管理 | P0 |

### Phase 4: 个股层实现（P0，3-4 天）

| 任务 | 产出 | 优先级 |
|------|------|--------|
| StockRadarScorer | `src/sector_logic/services/stock_radar_scorer.py` — 四维雷达图评分 | P0 |
| BuffettFilter | `src/sector_logic/services/buffett_filter.py` — 定性过滤器 | P1 |
| DecisionMatrix | `src/sector_logic/services/decision_matrix.py` — 个股决策矩阵 | P0 |

### Phase 5: 综合决策实现（P0，1-2 天）

| 任务 | 产出 | 优先级 |
|------|------|--------|
| CompositeSelector | `src/sector_logic/services/composite_selector.py` — 三层分数组合 | P0 |
| OperationSuggester | `src/sector_logic/services/operation_suggester.py` — 操作建议生成 | P0 |

### Phase 6: 集成与测试（P1，2-3 天）

| 任务 | 产出 | 优先级 |
|------|------|--------|
| 集成测试 | `tests/test_sector_logic_integration.py` | P1 |
| 一致性测试 | LLM 输出一致性验证（10 次运行） | P1 |
| 端到端测试 | Collection → Analysis → Output 完整链路 | P1 |

---

## 10. 关键文件路径

### Skill 文件

| 类型 | 路径 |
|------|------|
| **Skill 目录** | `~/.gstack/skills/sector-logic/` |
| **逻辑类型（内聚）** | `~/.gstack/skills/sector-logic/logics/{类型}/` × 10 |
| **宏观层** | `~/.gstack/skills/sector-logic/macro/` × 4 |
| **个股层** | `~/.gstack/skills/sector-logic/stock/` × 4 |
| **生命周期** | `~/.gstack/skills/sector-logic/lifecycle/` × 3 |
| **综合决策** | `~/.gstack/skills/sector-logic/composite/` × 3 |

### Python 代码

| 类型 | 路径 | 状态 |
|------|------|------|
| SkillLoader | `src/sector_logic/skill_loader.py` | ✅ 已有，需更新 |
| Schemas | `src/sector_logic/schemas.py` | ✅ 已有，需扩展 |
| MacroAnalyzer | `src/sector_logic/agents/macro_analyzer.py` | 新增 |
| PolymarketCollector | `src/sector_logic/collectors/polymarket_collector.py` | 新增 |
| MacroImpactMapper | `src/sector_logic/services/macro_impact_mapper.py` | 新增 |
| LogicExtractor | `src/sector_logic/agents/logic_extractor.py` | 新增 |
| StrengthEvaluator | `src/sector_logic/agents/strength_evaluator.py` | 新增 |
| LifecycleManager | `src/sector_logic/services/lifecycle_manager.py` | 新增 |
| StockRadarScorer | `src/sector_logic/services/stock_radar_scorer.py` | 新增 |
| BuffettFilter | `src/sector_logic/services/buffett_filter.py` | 新增 |
| DecisionMatrix | `src/sector_logic/services/decision_matrix.py` | 新增 |
| CompositeSelector | `src/sector_logic/services/composite_selector.py` | 新增 |
| OperationSuggester | `src/sector_logic/services/operation_suggester.py` | 新增 |
| FrameworkCache | `src/sector_logic/framework_cache.py` | 重构 |
| SectorAgent | `src/sector_logic/agents/sector_agent.py` | 重构 |
| RiskScanner | `src/sector_logic/risk_scanner.py` | 重构 |
| FlipDetector | `src/sector_logic/flip_detector.py` | 重构（整合进 LifecycleManager） |
| AnalysisEngine | `src/sector_logic/engine.py` | 重构 |
| DataStore | `src/sector_logic/datastore.py` | 扩展（lifecycle_states 目录） |

### 测试

| 类型 | 路径 |
|------|------|
| SkillLoader 测试 | `tests/test_skill_loader.py` |
| 集成测试 | `tests/test_sector_logic_integration.py` |
| 生命周期测试 | `tests/test_lifecycle_manager.py` |
| 一致性测试 | `tests/test_llm_consistency.py` |

### 文档

| 类型 | 路径 |
|------|------|
| 需求文档 | `REQUIREMENTS.md` (v1.3) |
| 技术设计文档 | `docs/sector-logic-skill-refactor-tech-design-v3.md` (本文档) |
| 架构说明 | `docs/sector-logic-architecture.md` (待创建) |
| 数据流图 | `docs/data-flow-diagram.md` (待创建) |
| Skill 架构说明 | `docs/skill-architecture.md` (待创建) |

---

## 11. 成功标准

| # | 标准 | 验证方式 |
|---|------|---------|
| 1 | 45 个 skill 文件全部创建并验证通过 | SkillLoader 加载无报错 |
| 2 | Skill 目录按逻辑类型内聚分组（10 folder × 3 文件） | 目录结构检查 |
| 3 | 宏观层可评估 3 维度（含中美 + Polymarket）并输出 macro_thesis_score | 输入模拟数据验证 |
| 4 | 宏观事件触发重跑机制正常工作 | 模拟事件触发测试 |
| 5 | 板块层 LLM 逻辑分类一致性 > 80%（10 次运行） | 一致性测试 |
| 6 | 生命周期 5 阶段状态机正确流转 | 状态流转测试 |
| 7 | 个股层四维雷达图评分在合理范围 | 输入模拟数据验证 |
| 8 | 综合决策正确分层（重点关注/观察/其余） | 输入完整三层数据 |
| 9 | 代码不再硬编码任何框架/风险模板/阈值 | 代码审查 |
| 10 | Polymarket 数据集成正常，概率异常时有防护 | Polymarket 数据模拟测试 |

---

## 12. 回滚方案

| 场景 | 回滚方式 |
|------|---------|
| Skill 文件格式错误 | Pydantic 验证失败时，SkillLoader 返回 None，使用默认值 |
| LLM 调用失败 | 重试 ×1 → 降级为 rule-based fallback → 标记 unknown |
| 重构后系统不稳定 | `USE_SKILL_MODE=false` 环境变量切换回旧实现 |
| Skill 文件与代码不同步 | 版本号机制，加载时检查兼容性 |
| Polymarket 数据不可用 | 跳过 Polymarket 修正项，不影响宏观评估主体 |
| 宏观事件触发误判 | 手动触发周更覆盖，重置宏观状态 |

---

## 13. 文档管理

所有设计文档集中在项目目录下：

```
/Users/heyecheng/Program/llm/daily_stock_analysis-main/
├── .claude/reviews/
│   └── REQUIREMENTS.md                    # 需求文档（v1.3）
│
├── docs/
│   └── sector-logic-skill-refactor-tech-design-v3.md  # 本文档
│
└── ~/.gstack/skills/sector-logic/         # Skill 文件目录
    ├── README.md
    ├── logics/
    │   ├── 产业趋势/
    │   ├── 政策驱动/
    │   └── ... (10 个 folder)
    ├── macro/
    ├── stock/
    ├── lifecycle/
    └── composite/
```
