# Sector Logic Skill 化重构 — 完整技术设计文档

**Version**: 2.0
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
   weekly update                                    daily analysis                                daily scan                                tier classification
```

每层有**独立的评估维度、独立的雷达图、独立的数据模型**。仅在综合决策时，三层分数按权重组合。

### 1.2 当前问题

| 层级 | 当前实现 | 目标架构 | 差距 |
|------|----------|----------|------|
| **宏观层 (2.1)** | 无独立评估框架 | 3 维度评估 + 板块敏感度 + 状态分类 | 完全缺失 |
| **板块层 (2.2)** | rule-based, 硬编码在 Python | 10 类逻辑 skill 化 + LLM 驱动 | Skill 文件已生成，代码未重构 |
| **个股层 (2.3)** | 占位符实现 | 5 维雷达图 + Buffett 过滤器 + 决策矩阵 | 完全缺失 |
| **综合决策 (2.4)** | 无 | 三层分数组合 + 宏观开关 + 分层展示 | 完全缺失 |
| **生命周期管理** | FlipDetector 仅阈值比较 | 5 阶段状态机 + 翻转检测 + Issue 队列 | 部分实现 |

**根本问题**: 知识（评估维度、风险因素、分类规则）与代码强耦合，无法独立优化。

### 1.3 Skill 化原则

> **Skill 定义结构，LLM 填充内容。结构稳定，内容动态。**

- Skill 文件定义评估维度、权重、评分标准、风险因素、状态流转规则
- 代码只负责加载 Skill、调用 LLM、执行状态机
- 输出必须有据可查，不随 LLM 回答波动（Pydantic schema + 重试 + 降级）

---

## 2. 完整 Skill 架构

### 2.1 Skill 文件目录（45 个文件）

```
~/.gstack/skills/sector-logic/
├── README.md                              # Skill 使用说明
│
├── logic-types/                           # 板块层: 逻辑类型定义 (10 个) ✅ 已完成
│   ├── 产业趋势.md
│   ├── 政策驱动.md
│   ├── 供需周期.md
│   ├── 流动性.md
│   ├── 事件驱动.md
│   ├── 估值重构.md
│   ├── 成本反转.md
│   ├── 技术革命.md
│   ├── 竞争格局变化.md
│   └── 制度变革.md
│
├── frameworks/                            # 板块层: 评估框架 (10 个) ✅ 已完成
│   ├── 产业趋势-framework.json
│   ├── 政策驱动-framework.json
│   ├── 供需周期-framework.json
│   ├── 流动性-framework.json
│   ├── 事件驱动-framework.json
│   ├── 估值重构-framework.json
│   ├── 成本反转-framework.json
│   ├── 技术革命-framework.json
│   ├── 竞争格局变化-framework.json
│   └── 制度变革-framework.json
│
├── risk-templates/                        # 板块层: 风险模板 (10 个) ✅ 已完成
│   ├── 产业趋势-risk.json
│   ├── 政策驱动-risk.json
│   ├── 供需周期-risk.json
│   ├── 流动性-risk.json
│   ├── 事件驱动-risk.json
│   ├── 估值重构-risk.json
│   ├── 成本反转-risk.json
│   ├── 技术革命-risk.json
│   ├── 竞争格局变化-risk.json
│   └── 制度变革-risk.json
│
├── macro/                                 # 宏观层 (3 个) ❌ 待创建
│   ├── evaluation-framework.json          # 3 维度评估框架（流动性/政策方向/经济周期）
│   ├── sector-sensitivity-config.json     # 板块敏感度配置表（macro→sector 映射）
│   └── state-classification.json          # macro_state 分类规则（宽松/中性/紧缩）
│
├── stock/                                 # 个股层 (4 个) ❌ 待创建
│   ├── five-dimension-radar.json          # 五维雷达图评估维度定义
│   ├── scoring-rules.json                 # thesis_score × price_score 计算规则
│   ├── decision-matrix.json               # 决策矩阵规则（重点关注/观察/跳过/不参与）
│   └── buffett-qualitative-filter.md      # Buffett 定性过滤器框架
│
├── lifecycle/                             # 逻辑生命周期 (3 个) ❌ 待创建
│   ├── state-machine.json                 # 5 阶段状态机（发现→追踪→监控→确认→输出）
│   ├── transition-rules.json              # 状态流转阈值配置
│   └── issue-queue-lifecycle.json         # Issue 队列生命周期（active→monitoring→resolved）
│
└── composite/                             # 综合决策层 (3 个) ❌ 待创建
    ├── weighting-config.json              # 三层分数组合权重配置
    ├── tier-thresholds.json               # Tier 分级阈值（>0.7 重点关注等）
    └── macro-switch-rules.json            # 宏观开关规则（macro_thesis_score < 0.3 降级）
```

### 2.2 各层级 Skill Schema 详细设计

---

## 3. 宏观层 Skill 设计（Macro Layer）

### 3.1 宏观评估框架 `macro/evaluation-framework.json`

宏观层评估 3 个维度，输出 `macro_thesis_score`（0-1）和 `macro_radar`（3 维度 0-10 分）：

```json
{
  "layer": "macro",
  "version": 1,
  "update_frequency": "weekly",
  "dimensions": [
    {
      "name": "流动性",
      "weight": 0.4,
      "indicators": ["M2_yoy", "DR007", "MLF_rate", "社融规模"],
      "data_sources": ["央行官网", "统计局", "Tushare"],
      "scoring_prompt": "基于以下指标评估流动性 (0-10 分)：\n- M2 同比增速：>9% = 8+ 分，7-9% = 5-7 分，<7% = <5 分\n- DR007：<2.0% = 宽松，2.0-2.5% = 中性，>2.5% = 紧缩\n- MLF/SLF 操作方向：净投放 = 宽松，净回笼 = 紧缩\n- 社融规模：>预期 = 宽松，<预期 = 紧缩"
    },
    {
      "name": "政策方向",
      "weight": 0.35,
      "indicators": ["高层会议定调", "部委政策密度", "产业政策支持度"],
      "data_sources": ["gov.cn", "部委网站", "新华社"],
      "scoring_prompt": "基于以下信号评估政策方向 (0-10 分)：\n- 高层会议定调：稳增长 = 偏暖，中性 = 中性，收紧 = 偏紧\n- 部委政策密度：密集出台 = 8+ 分，正常 = 5-7 分，稀少 = <5 分\n- 关键词频率变化：'促/扶/稳' vs '控/限/防'"
    },
    {
      "name": "经济周期",
      "weight": 0.25,
      "indicators": ["PMI", "CPI", "PPI", "工业增加值", "进出口"],
      "data_sources": ["统计局", "海关总署", "Tushare"],
      "scoring_prompt": "基于以下指标评估经济周期 (0-10 分)：\n- PMI：>50.5 = 扩张(8+ 分)，49.5-50.5 = 临界(5-7 分)，<49.5 = 收缩(<5 分)\n- CPI/PPI 剪刀差：扩大 = 需求修复，缩小 = 需求疲软\n- 工业增加值同比：>5% = 8+ 分，3-5% = 5-7 分，<3% = <5 分"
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

定义每个板块对宏观三维度（流动性、政策方向、经济周期）的敏感度（-1.0 ~ +1.0）：

```json
{
  "version": 1,
  "description": "板块对宏观三维度敏感度配置。宏观调整分 = LLM_impact_score × sector_sensitivity",
  "sectors": {
    "AI/算力": {
      "sensitivity": {"liquidity": 0.6, "policy": 0.7, "economic_cycle": 0.3},
      "rationale": "科技板块对流动性和政策敏感"
    },
    "黄金": {
      "sensitivity": {"liquidity": 0.8, "policy": 0.2, "economic_cycle": 0.1},
      "rationale": "黄金主要为流动性驱动"
    },
    "银行": {
      "sensitivity": {"liquidity": -0.3, "policy": 0.1, "economic_cycle": 0.5},
      "rationale": "流动性宽松压缩息差(负面)，经济周期正面"
    },
    "消费": {
      "sensitivity": {"liquidity": 0.3, "policy": 0.4, "economic_cycle": 0.8},
      "rationale": "消费对经济周期最敏感"
    },
    "新能源": {
      "sensitivity": {"liquidity": 0.5, "policy": 0.8, "economic_cycle": 0.4},
      "rationale": "新能源高度依赖政策驱动"
    },
    "医药": {
      "sensitivity": {"liquidity": 0.2, "policy": 0.6, "economic_cycle": 0.3},
      "rationale": "医药受集采政策影响大"
    },
    "半导体": {
      "sensitivity": {"liquidity": 0.5, "policy": 0.6, "economic_cycle": 0.4},
      "rationale": "半导体受政策和流动性双重影响"
    },
    "地产": {
      "sensitivity": {"liquidity": 0.7, "policy": 0.8, "economic_cycle": 0.6},
      "rationale": "地产对三项均高度敏感"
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
      "description": "流动性宽松，政策友好，经济扩张",
      "system_action": "正常推荐"
    },
    "中性": {
      "min_score": 0.4,
      "max_score": 0.7,
      "description": "流动性适中，政策平稳，经济温和",
      "system_action": "正常推荐"
    },
    "紧缩": {
      "max_score": 0.4,
      "description": "流动性收紧，政策收紧，经济放缓",
      "system_action": "降低推荐强度"
    }
  },
  "macro_switch": {
    "threshold": 0.3,
    "action": "if macro_thesis_score < 0.3, 所有推荐最高 tier = 观察名单，所有仓位建议降级"
  }
}
```

---

## 4. 个股层 Skill 设计（Stock Layer）

### 4.1 五维雷达图定义 `stock/five-dimension-radar.json`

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
      "weight": 0.25,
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
      "weight": 0.2,
      "components": [
        {"name": "趋势方向", "formula": "MA 排列 + MACD", "data_source": "K 线数据"},
        {"name": "量价配合", "formula": "量价相关性", "data_source": "成交量 + 价格"},
        {"name": "支撑/阻力", "formula": "关键价位距离", "data_source": "技术指标"}
      ],
      "scoring_prompt": "评估个股技术面 (0-10 分)：\n- 趋势：多头排列 = 8+ 分，震荡 = 5-7 分，空头排列 = <5 分\n- 量价：量价齐升 = +2 分，量缩价升 = 0 分，量价齐跌 = -2 分\n- 支撑：远离支撑位(>5%) = 8+ 分，接近支撑位 = 5-7 分，已破支撑 = <5 分"
    },
    {
      "name": "资金面",
      "weight": 0.15,
      "components": [
        {"name": "主力资金", "formula": "5 日/10 日主力净流入", "data_source": "东方财富"},
        {"name": "北向持仓", "formula": "北向持仓变化率", "data_source": "Tushare"},
        {"name": "融资融券", "formula": "融资余额变化", "data_source": "交易所"}
      ],
      "scoring_prompt": "评估个股资金面 (0-10 分)：\n- 主力：5 日连续净流入 = 8+ 分，流入流出交替 = 5-7 分，连续净流出 = <5 分\n- 北向：持仓增加 = +1 分，稳定 = 0 分，减少 = -1 分\n- 融资：余额增加 = 8+ 分，稳定 = 5-7 分，减少 = <5 分"
    },
    {
      "name": "情绪面",
      "weight": 0.15,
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
    "stock_price_score": "技术面维度归一化分数"
  }
}
```

### 4.2 评分规则 `stock/scoring-rules.json`

```json
{
  "version": 1,
  "thesis_score_calculation": {
    "formula": "sum(dimension_score × dimension_weight)",
    "dimension_weights": {
      "逻辑面": 0.25,
      "基本面": 0.25,
      "技术面": 0.2,
      "资金面": 0.15,
      "情绪面": 0.15
    }
  },
  "price_score_calculation": {
    "formula": "技术面维度分数 / 10.0",
    "description": "价格行为评分直接复用技术面维度分数"
  },
  "quality_gates": {
    "min_data_dimensions": 3,
    "confidence_mapping": {
      "high": "5 个维度均有数据",
      "medium": "3-4 个维度有数据",
      "low": "<3 个维度有数据"
    }
  },
  "buffett_override": {
    "description": "Buffett 定性过滤器不改变 stock_thesis_score 数值，但可强制降级 tier",
    "override_conditions": [
      "护河持续收窄(连续 2 期 narrowing) → 从重点关注降级到观察",
      "管理诚信存疑 → 从重点关注降级到观察",
      "行业结构性恶化 → 从重点关注降级到观察"
    ]
  }
}
```

### 4.3 决策矩阵 `stock/decision-matrix.json`

```json
{
  "version": 1,
  "matrix": {
    "description": "个股决策矩阵：thesis_score × price_score → tier + action",
    "cells": [
      {
        "condition": "thesis_score >= 0.7 AND price_score >= 0.7 AND 五维无明显短板",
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
    "重点关注": "推荐分数 > 0.7 且五维雷达图各维度都强（最低维度 ≥ 5）",
    "观察名单": "推荐分数 0.5-0.7 或存在单一维度短板",
    "其余": "推荐分数 < 0.5，可展开查看"
  }
}
```

### 4.4 Buffett 定性过滤器 `stock/buffett-qualitative-filter.md`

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

## 5. 逻辑生命周期管理设计

### 5.1 5 阶段状态机 `lifecycle/state-machine.json`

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

```json
{
  "version": 1,
  "states": [
    {
      "id": "discovery",
      "name": "发现逻辑",
      "description": "AI 扫描到新的信息模式，识别主导叙事",
      "initial_status": "emerging",
      "min_evidence": "1 高可信度源 + 1 中可信度源交叉验证"
    },
    {
      "id": "tracking",
      "name": "追踪强度",
      "description": "每日计算 logic_strength，更新 strength_trend",
      "status_transitions": {
        "emerging → dominant": "logic_strength >= 0.5 AND logic_thesis_score >= 0.5",
        "dominant → secondary": "logic_strength 降至 0.3-0.5 或被新逻辑接近",
        "secondary → fading": "logic_strength < 0.3 AND trend = declining",
        "fading → dead": "逻辑证伪或被明确替代"
      },
      "frequency": "daily"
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
        "风险因素触发：risk_template 中的风险信号被扫描到"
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

### 5.2 状态流转阈值 `lifecycle/transition-rules.json`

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
  "strength_trend": {
    "window": 3,
    "increasing": "连续 3 日累计增加 > +0.05",
    "declining": "连续 3 日累计减少 > -0.05",
    "stable": "3 日内累计变化在 ±0.05 范围内"
  },
  "confidence_mapping": {
    "推荐": 0.9,
    "观察": 0.5,
    "跳过": 0.3,
    "不参与": 0.1
  }
}
```

### 5.3 Issue 队列生命周期 `lifecycle/issue-queue-lifecycle.json`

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
      "止损条件基于量价信号描述"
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
      "additional_requirements": ["五维雷达图无明显短板（最低维度 ≥ 5）"]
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
│  输入: M2, DR007, PMI, CPI, PPI, 政策文件, 高层会议                   │
│  Skill: macro/evaluation-framework.json                              │
│         macro/sector-sensitivity-config.json                         │
│         macro/state-classification.json                              │
│                                                                      │
│  处理: LLM 评估 3 维度 → 加权计算 → macro_thesis_score               │
│        LLM 解读宏观→板块差异化影响 → sector_macro_adjustment          │
│                                                                      │
│  输出: MacroContext {                                                │
│    macro_thesis_score: 0.72,                                         │
│    macro_state: "宽松",                                              │
│    macro_radar: {流动性: 8, 政策方向: 7, 经济周期: 6}                │
│  }                                                                   │
│  频率: 每周更新                                                       │
└──────────────────────┬──────────────────────────────────────────────┘
                       │ macro_context (全局注入)
                       │ sector_macro_impact (差异化影响)
                       ▼
┌─────────────────────────────────────────────────────────────────────┐
│  板块层 (Sector Layer)                                               │
│                                                                      │
│  输入: 板块 OHLCV, 资金流向, 新闻, 政策, 供应链信号                      │
│  Skill: logic-types/*.md (10 类逻辑定义)                              │
│         frameworks/*.json (10 类评估框架)                              │
│         risk-templates/*.json (10 类风险模板)                          │
│         lifecycle/*.json (状态机 + 阈值)                               │
│                                                                      │
│  处理:                                                               │
│    Stage 1: LogicExtractor.extract() → TradingLogic                  │
│    Stage 2: StrengthEvaluator.evaluate() → logic_strength             │
│    Stage 3: RiskScanner.scan() → issue_queue                          │
│    Stage 4: FlipDetector.check() → LogicFlipEvent                    │
│    Output: sector_logic_strength, sector_dominant_logic_id,           │
│            sector_radar {logic, fundamental, technical,               │
│                          capital_flow, sentiment}                     │
│                                                                      │
│  输出: SectorLogic {                                                 │
│    sector_logic_strength: 0.68,                                      │
│    sector_dominant_logic_id: "logic_2026_04_cpo_ai_demand",          │
│    sector_logic_change_detected: false,                              │
│    sector_radar: {logic: 8.2, fundamental: 7.5, ...},                │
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
│  输入: 个股 OHLCV, 财务指标, 资金流向, 新闻, sector_result              │
│  Skill: stock/five-dimension-radar.json                              │
│         stock/scoring-rules.json                                     │
│         stock/decision-matrix.json                                   │
│         stock/buffett-qualitative-filter.md                          │
│                                                                      │
│  处理:                                                               │
│    1. 五维雷达图评分 → stock_thesis_score, stock_price_score         │
│    2. Buffett 定性过滤器 → 强制降级检查                               │
│    3. 决策矩阵 → tier (重点关注/观察名单/跳过/不参与)                   │
│                                                                      │
│  输出: StockRadar {                                                  │
│    stock_thesis_score: 0.82,                                         │
│    stock_price_score: 0.75,                                          │
│    stock_radar: {logic: 8.5, fundamental: 7.8, ...},                 │
│    tier: "重点关注",                                                  │
│    stock_recommend_score: 0.78                                       │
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

宏观数据 ──┐
           │                    ┌──────────────┐
政策数据 ──┼──▶ MacroAnalyzer ──▶ MacroContext ──┐
           │                    │ (每周更新)     │   │
价格数据 ──┘                    └──────────────┘   │
                                                   │
                                                   ▼
新闻数据 ──┐                   ┌──────────────┐   ┌──────────────┐
资金数据 ──┼──▶ SectorAgent ──▶ SectorLogic ────┤               │
价格数据 ──┘   │              │ (每日分析)     │   │              │
               │              └──────────────┘   │              │
               │                    │            │              │
               │              FlipDetector       │              │
               │              RiskScanner        │   ┌──────────▼──────────┐
               │                    │            │   │ CompositeSelector   │
财务数据 ──┐   │                    ▼            │   │ (纯代码实现)        │
资金数据 ──┼──▶ StockScorer ──▶ StockRadar ──────┼──▶                     │
OHLCV ────┘   │              │ (每日扫描)      │   │ stock × 0.5          │
              │              └──────────────┘   │   │ + sector × 0.3       │
              │                                 │   │ + macro_adj × 0.2    │
              │              Buffett Filter     │   └──────────┬──────────┘
              │              │ (定性否决)       │              │
              │              ▼                 │              ▼
              │         StockRadar ────────────┘       Tiered Recommendations
              │         (带 override flags)            (重点关注/观察/其余)
              │
异常路径:
  - 宏观数据缺失 → 使用最近一次宏观数据 + 标记 stale
  - LLM 调用失败 → 重试 ×1 → 仍失败 → status="unknown"
  - 板块数据缺失 → 跳过该板块，标记 error
  - 个股数据缺失 → 跳过该个股，标记 error
  - 宏观开关触发 → 所有 tier 上限降级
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
| **输出格式不稳定** | Pydantic schema 强制验证，失败重试 → 降级为 unknown |
| **LLM 完全失败** | 降级：macro 用最近一次数据，sector 标记 unknown，stock 跳过 |

---

## 9. 迁移路径与实施阶段

### Phase 1: Skill 文件补齐（P0，2-3 天）

**目标**: 补齐所有缺失的 skill 文件（15 个）

| 任务 | 产出 | 优先级 |
|------|------|--------|
| 宏观层 Skill | `macro/evaluation-framework.json`, `macro/sector-sensitivity-config.json`, `macro/state-classification.json` | P0 |
| 个股层 Skill | `stock/five-dimension-radar.json`, `stock/scoring-rules.json`, `stock/decision-matrix.json`, `stock/buffett-qualitative-filter.md` | P0 |
| 生命周期 Skill | `lifecycle/state-machine.json`, `lifecycle/transition-rules.json`, `lifecycle/issue-queue-lifecycle.json` | P0 |
| 综合决策 Skill | `composite/weighting-config.json`, `composite/tier-thresholds.json`, `composite/macro-switch-rules.json` | P0 |
| Schema 更新 | `schemas.py` 添加所有新的 Pydantic 模型 | P0 |
| SkillLoader 更新 | 支持加载 macro/stock/lifecycle/composite 层 | P0 |

### Phase 2: 宏观层实现（P0，2-3 天）

**目标**: 实现 Macro Layer 分析与板块敏感度映射

| 任务 | 产出 | 优先级 |
|------|------|--------|
| MacroAnalyzer | `src/sector_logic/agents/macro_analyzer.py` — LLM 评估宏观三维度 | P0 |
| MacroImpactMapper | `src/sector_logic/services/macro_impact_mapper.py` — 计算 sector_macro_adjustment | P0 |
| FrameworkCache 重构 | 改为从 skill 文件加载 | P0 |

### Phase 3: 板块层重构（P0，3-4 天）

**目标**: SectorAgent 从 rule-based 改为 LLM + Skill 驱动

| 任务 | 产出 | 优先级 |
|------|------|--------|
| LogicExtractor | `src/sector_logic/agents/logic_extractor.py` — Stage 1 LLM 逻辑分类 | P0 |
| StrengthEvaluator | `src/sector_logic/agents/strength_evaluator.py` — Stage 2 LLM 维度评分 | P0 |
| RiskScanner 重构 | `src/sector_logic/risk_scanner.py` — Stage 3 LLM 风险匹配 | P0 |
| LifecycleManager | `src/sector_logic/services/lifecycle_manager.py` — 5 阶段状态机 | P0 |
| SectorAgent 重构 | `src/sector_logic/agents/sector_agent.py` — 整合 Stage 1-4 | P0 |

### Phase 4: 个股层实现（P0，3-4 天）

**目标**: 实现 Stock Layer 评分与 Buffett 过滤器

| 任务 | 产出 | 优先级 |
|------|------|--------|
| StockRadarScorer | `src/sector_logic/services/stock_radar_scorer.py` — 五维雷达图评分 | P0 |
| BuffettFilter | `src/sector_logic/services/buffett_filter.py` — 定性过滤器 | P1 |
| DecisionMatrix | `src/sector_logic/services/decision_matrix.py` — 个股决策矩阵 | P0 |

### Phase 5: 综合决策实现（P0，1-2 天）

**目标**: 实现 Composite Selection 组合逻辑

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

| 类型 | 路径 |
|------|------|
| **Skill 目录** | `~/.gstack/skills/sector-logic/` |
| **SkillLoader** | `src/sector_logic/skill_loader.py` |
| **Pydantic Schemas** | `src/sector_logic/schemas.py` |
| **Macro Analyzer** | `src/sector_logic/agents/macro_analyzer.py` (新增) |
| **Macro Impact Mapper** | `src/sector_logic/services/macro_impact_mapper.py` (新增) |
| **Logic Extractor** | `src/sector_logic/agents/logic_extractor.py` (新增) |
| **Strength Evaluator** | `src/sector_logic/agents/strength_evaluator.py` (新增) |
| **Lifecycle Manager** | `src/sector_logic/services/lifecycle_manager.py` (新增) |
| **Stock Radar Scorer** | `src/sector_logic/services/stock_radar_scorer.py` (新增) |
| **Buffett Filter** | `src/sector_logic/services/buffett_filter.py` (新增) |
| **Decision Matrix** | `src/sector_logic/services/decision_matrix.py` (新增) |
| **Composite Selector** | `src/sector_logic/services/composite_selector.py` (新增) |
| **Operation Suggester** | `src/sector_logic/services/operation_suggester.py` (新增) |
| **FrameworkCache** | `src/sector_logic/framework_cache.py` (重构) |
| **SectorAgent** | `src/sector_logic/agents/sector_agent.py` (重构) |
| **RiskScanner** | `src/sector_logic/risk_scanner.py` (重构) |
| **FlipDetector** | `src/sector_logic/flip_detector.py` (重构) |
| **AnalysisEngine** | `src/sector_logic/engine.py` (重构) |
| **Tests** | `tests/test_skill_loader.py`, `tests/test_sector_logic_integration.py` |

---

## 11. 成功标准

| # | 标准 | 验证方式 |
|---|------|---------|
| 1 | 45 个 skill 文件全部创建并验证通过 | SkillLoader 加载无报错 |
| 2 | 宏观层可评估 3 维度并输出 macro_thesis_score | 输入模拟数据验证 |
| 3 | 板块层 LLM 逻辑分类一致性 > 80%（10 次运行） | 一致性测试 |
| 4 | 个股层五维雷达图评分在合理范围 | 输入模拟数据验证 |
| 5 | 风险匹配正确触发（构造数据验证） | 构造已知风险数据 |
| 6 | 综合决策正确分层（重点关注/观察/其余） | 输入完整三层数据 |
| 7 | 代码不再硬编码任何框架/风险模板/阈值 | 代码审查 |
| 8 | 生命周期状态机正确流转 | 状态流转测试 |

---

## 12. 回滚方案

| 场景 | 回滚方式 |
|------|---------|
| Skill 文件格式错误 | Pydantic 验证失败时，SkillLoader 返回 None，使用默认值 |
| LLM 调用失败 | 重试 ×1 → 降级为 rule-based fallback → 标记 unknown |
| 重构后系统不稳定 | `USE_SKILL_MODE=false` 环境变量切换回旧实现 |
| Skill 文件与代码不同步 | 版本号机制，加载时检查兼容性 |

---

## 13. 文档管理

所有设计文档集中在项目目录下：

```
/Users/heyecheng/Program/llm/daily_stock_analysis-main/
├── .claude/
│   └── reviews/
│       └── REQUIREMENTS.md                    # 需求文档（v1.3）
│
├── docs/
│   ├── sector-logic-architecture.md           # 系统架构说明（待创建）
│   ├── data-flow-diagram.md                   # 数据流图（待创建）
│   ├── pipeline-design.md                     # Pipeline 设计（待创建）
│   └── skill-architecture.md                  # Skill 架构说明（待创建）
│
├── .claude/
│   └── plans/
│       ├── sector-logic-skill-refactor-tech-design.md  # 本文档（v1.0）
│       └── sequential-swinging-rivest.md               # 原计划文档
│
└── ~/.gstack/skills/sector-logic/              # Skill 文件目录
    ├── logic-types/
    ├── frameworks/
    ├── risk-templates/
    ├── macro/
    ├── stock/
    ├── lifecycle/
    └── composite/
```
