# -*- coding: utf-8 -*-
"""
SectorAgent: rule-based synthesis for MVP (no LLM dependency).

In Phase 3+, this will be replaced with LLM-powered analysis.
For now, uses deterministic rules on collected data.

4-stage pipeline:
  Stage 1: Logic extraction — classify by price + capital flow pattern
  Stage 2: Strength calculation — evaluate framework dimensions
  Stage 3: Risk scanning — check risk templates
  Stage 4: Output — sector radar scores, thesis/price scores
"""

import logging
from datetime import date
from typing import Any, Dict, List, Optional

from src.sector_logic.framework_cache import DEFAULT_FRAMEWORKS

logger = logging.getLogger(__name__)


class SectorAgent:
    """
    Rule-based sector analysis for MVP.

    Input: sector collected data (index OHLCV, capital flow, news)
    Output: TradingLogic records, SectorLogic scoring, issue queue entries
    """

    def __init__(self, llm_client=None, framework_cache=None):
        self.llm_client = llm_client
        self.framework_cache = framework_cache

    async def analyze_sector(
        self,
        sector: str,
        d: date,
        collected_data: Dict[str, Any],
        macro_context: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """Run the full 4-stage pipeline for one sector."""
        logger.info(f"[SectorAgent] analyzing {sector} for {d.isoformat()}")

        # Stage 1: Logic extraction (rule-based for MVP)
        logics = self._stage1_extract_logics(sector, d, collected_data)

        # Stage 2: Strength calculation
        for logic in logics:
            self._stage2_calc_strength(logic, collected_data)

        # Stage 3: Risk scanning (basic for MVP)
        issue_queue = self._stage3_scan_risks(sector, logics, d)

        # Stage 4: Output assembly
        sector_logic = self._stage4_assemble_output(
            sector, d, logics, macro_context, collected_data
        )

        return {
            "logics": logics,
            "sector_logic": sector_logic,
            "issue_queue": issue_queue,
            "flip_events": [],
        }

    def _stage1_extract_logics(
        self,
        sector: str,
        d: date,
        collected_data: Dict[str, Any],
    ) -> List[Dict[str, Any]]:
        """
        Stage 1: Classify trading logic from data patterns.

        Rules:
        - price up + capital net inflow → 产业趋势/供需改善
        - price up + capital net outflow → 估值重构/投机
        - price down + capital net inflow → 估值重构(抄底)
        - price down + capital net outflow → 成本反转/竞争恶化
        """
        capital = collected_data.get("capital_flow", {})
        index_data = collected_data.get("sector_index", {})
        news = collected_data.get("news_items", [])

        pct_chg = index_data.get("pct_chg", 0)
        net_flow = capital.get("net_flow", 0)

        logics = []

        # Determine logic category from price + capital flow pattern
        if pct_chg > 0 and net_flow > 0:
            category = "供需周期"
            title = f"{sector} 供需改善逻辑"
            logic_strength = 0.5 + min(0.3, abs(pct_chg) / 10) + min(0.2, net_flow / 1000)
            confidence = 0.7  # price + capital aligned
        elif pct_chg > 0 and net_flow <= 0:
            category = "估值重构"
            title = f"{sector} 估值修复逻辑"
            logic_strength = 0.4  # weaker signal
            confidence = 0.5
        elif pct_chg <= 0 and net_flow > 0:
            category = "估值重构"
            title = f"{sector} 左侧抄底逻辑"
            logic_strength = 0.45
            confidence = 0.4
        else:
            category = "竞争格局变化"
            title = f"{sector} 竞争恶化逻辑"
            logic_strength = max(0.2, 0.5 + pct_chg / 10)
            confidence = 0.5

        logic_strength = max(0.1, min(0.9, logic_strength))

        logic = {
            "logic_id": f"logic_{d.isoformat()}_{sector.replace('/', '')}",
            "sector": sector,
            "title": title,
            "description": f"{sector} {'价量齐升' if pct_chg > 0 and net_flow > 0 else '价升量缩' if pct_chg > 0 else '价缩量进' if net_flow > 0 else '价量齐跌'}",
            "category": category,
            "logic_thesis_score": round(logic_strength, 4),
            "logic_price_score": round(min(1.0, max(0, (pct_chg + 5) / 10)), 4),
            "logic_strength": round(logic_strength, 4),
            "logic_strength_trend": "increasing" if pct_chg > 0 else "declining" if pct_chg < -1 else "stable",
            "status": "dominant" if logic_strength >= 0.5 else "emerging",
            "identified_date": d.isoformat(),
        }

        logics.append(logic)

        # Check news for additional logic signals
        if news:
            positive_keywords = ["利好", "突破", "增长", "创新高", "景气", "爆发"]
            negative_keywords = ["利空", "下滑", "萎缩", "承压", "风险", "下跌"]

            pos_count = sum(1 for n in news if any(kw in (n.get("title", "") or "") for kw in positive_keywords))
            neg_count = sum(1 for n in news if any(kw in (n.get("title", "") or "") for kw in negative_keywords))

            if pos_count > neg_count and pos_count >= 2:
                # Additional bullish logic from news
                news_logic = {
                    "logic_id": f"logic_{d.isoformat()}_{sector.replace('/', '')}_news",
                    "sector": sector,
                    "title": f"{sector} 新闻利好逻辑",
                    "description": f"新闻面 {pos_count} 条利好 vs {neg_count} 条利空",
                    "category": "事件驱动",
                    "logic_thesis_score": round(min(1.0, 0.3 + pos_count * 0.05), 4),
                    "logic_price_score": round(min(1.0, 0.3 + pos_count * 0.05), 4),
                    "logic_strength": round(min(1.0, 0.3 + pos_count * 0.05), 4),
                    "logic_strength_trend": "increasing",
                    "status": "emerging",
                    "identified_date": d.isoformat(),
                }
                logics.append(news_logic)

        return logics

    def _stage2_calc_strength(
        self,
        logic: Dict[str, Any],
        collected_data: Dict[str, Any],
    ) -> None:
        """
        Stage 2: Calculate logic strength using framework dimensions.
        """
        category = logic.get("category", "供需周期")
        framework = DEFAULT_FRAMEWORKS.get(category)

        if framework:
            # Evaluate each dimension based on collected data
            dimensions = framework.get("dimensions", [])
            index_data = collected_data.get("sector_index", {})
            capital = collected_data.get("capital_flow", {})
            news = collected_data.get("news_items", [])

            pct_chg = index_data.get("pct_chg", 0)
            net_flow = capital.get("net_flow", 0)
            news_count = len(news)

            # Score dimensions based on available data
            for dim in dimensions:
                name = dim.get("name", "")
                if "需求" in name or "供给" in name or "基本面" in name:
                    # Supply/demand proxy: price + flow
                    dim["score"] = min(10, max(1, 5 + pct_chg + (net_flow / 500)))
                elif "资金" in name or "流动性" in name:
                    # Capital flow proxy
                    dim["score"] = min(10, max(1, 5 + net_flow / 200))
                elif "政策" in name or "竞争" in name or "技术" in name:
                    # Policy/competition proxy: news sentiment
                    dim["score"] = min(10, max(1, 5 + news_count * 0.5 - 2))
                else:
                    dim["score"] = 5.0

            # Recalculate logic_strength
            total_score = 0.0
            total_weight = 0.0
            for dim in dimensions:
                total_score += dim["score"] * dim.get("weight", 1.0)
                total_weight += dim.get("weight", 1.0)

            if total_weight > 0:
                logic["logic_strength"] = round(total_score / total_weight / 10.0, 4)
                logic["logic_strength_framework"] = dimensions

    def _stage3_scan_risks(
        self,
        sector: str,
        logics: List[Dict[str, Any]],
        d: date,
    ) -> List[Dict[str, Any]]:
        """
        Stage 3: Scan risks for all active logics.

        Checks:
        - Logic strength < 0.3 → warning
        - Price declining but news positive → divergence
        """
        from src.sector_logic.risk_scanner import RiskScanner

        scanner = RiskScanner()
        return scanner.scan(logics, d)

    def _stage4_assemble_output(
        self,
        sector: str,
        d: date,
        logics: List[Dict[str, Any]],
        macro_context: Optional[Dict[str, Any]],
        collected_data: Dict[str, Any],
    ) -> Dict[str, Any]:
        """Stage 4: Assemble sector-level output."""
        sorted_logics = sorted(
            logics, key=lambda l: l.get("logic_strength", 0), reverse=True
        )

        dominant = sorted_logics[0] if sorted_logics else None

        total_strength = 0.0
        all_logics_summary = []
        for i, logic in enumerate(sorted_logics):
            if i == 0:
                weight = 0.6
                status = "dominant"
            elif i == 1:
                weight = 0.25
                status = "secondary"
            else:
                weight = 0.15 / max(len(sorted_logics) - 2, 1)
                status = "fading"

            total_strength += logic.get("logic_strength", 0.5) * weight
            all_logics_summary.append({
                "logic_id": logic.get("logic_id"),
                "title": logic.get("title"),
                "category": logic.get("category"),
                "logic_strength": logic.get("logic_strength", 0.5),
                "status": status,
                "weight": round(weight, 2),
            })

        # Macro adjustment
        macro_adj = 0.0
        if macro_context:
            macro_score = macro_context.get("macro_thesis_score", 0.5)
            macro_adj = (macro_score - 0.5) * 0.3  # -0.15 to +0.15

        # Radar scores from collected data
        index_data = collected_data.get("sector_index", {})
        capital = collected_data.get("capital_flow", {})
        news = collected_data.get("news_items", [])

        pct_chg = index_data.get("pct_chg", 0)
        net_flow = capital.get("net_flow", 0)

        radar_logic = min(10, max(0, total_strength * 10))
        radar_technical = min(10, max(0, 5 + pct_chg))
        radar_capital_flow = min(10, max(0, 5 + net_flow / 200))
        radar_sentiment = min(10, max(0, 3 + len(news) * 0.7))

        return {
            "sector": sector,
            "snapshot_date": d.isoformat(),
            "sector_logic_strength": round(total_strength, 4),
            "sector_dominant_logic_id": dominant.get("logic_id") if dominant else None,
            "sector_dominant_logic_title": dominant.get("title") if dominant else None,
            "sector_dominant_logic_category": dominant.get("category") if dominant else None,
            "sector_logic_change_detected": False,
            "radar_logic": round(radar_logic, 1),
            "radar_fundamental": 5.0,
            "radar_technical": round(radar_technical, 1),
            "radar_capital_flow": round(radar_capital_flow, 1),
            "radar_sentiment": round(radar_sentiment, 1),
            "sector_thesis_score": round(total_strength, 4),
            "sector_price_score": round(min(1.0, max(0, (pct_chg + 5) / 10)), 4),
            "sector_macro_adjustment": round(macro_adj, 4),
            "sector_all_logics": all_logics_summary,
            "issue_queue": [],
        }
