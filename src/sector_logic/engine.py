# -*- coding: utf-8 -*-
"""
AnalysisEngine: orchestrates the full three-layer analysis pipeline.

Provides:
  run(date):          run analysis for a given date
  replay(date):       replay analysis on historical data (no collection)
  compare(dates):     compare analysis results across multiple dates

Dependencies:
  - DataStore: data access
  - SkillLoader: configuration loading
  - LLM Client: AI calls (optional)
  - EventBus: event publishing (optional)
"""

import json
import logging
import time
from datetime import date
from pathlib import Path
from typing import Any, Dict, List, Optional

from src.sector_logic.datastore import DataStore
from src.sector_logic.skill_loader import SectorLogicSkillLoader
from src.sector_logic.framework_cache import FrameworkCache
from src.sector_logic.agents.sector_agent import SectorAgent
from src.sector_logic.services.event_bus import EventBus
from src.sector_logic.services.metrics import SectorLogicMetrics

logger = logging.getLogger(__name__)


class AnalysisEngine:
    """
    Orchestrates three-layer analysis: Macro → Sector → Stock → Composite.

    Pure computation: only reads from DataStore, never writes snapshots.
    """

    def __init__(
        self,
        datastore: Optional[DataStore] = None,
        skill_loader: Optional[SectorLogicSkillLoader] = None,
        framework_cache: Optional[FrameworkCache] = None,
        llm_client=None,
        event_bus: Optional[EventBus] = None,
        metrics: Optional[SectorLogicMetrics] = None,
    ):
        self.datastore = datastore or DataStore()
        self.skill_loader = skill_loader or SectorLogicSkillLoader()
        self.framework_cache = framework_cache or FrameworkCache(
            skill_loader=self.skill_loader
        )
        self.llm_client = llm_client
        self.event_bus = event_bus or EventBus()
        self.metrics = metrics or SectorLogicMetrics()

        # Initialize agents and services
        self.sector_agent = SectorAgent(
            llm_client=self.llm_client,
            skill_loader=self.skill_loader,
            datastore=self.datastore,
        )

        # Lazy-initialized stock/composite services
        self._stock_radar_scorer = None
        self._buffett_filter = None
        self._decision_matrix = None
        self._composite_selector = None
        self._operation_suggester = None

    def _get_stock_radar_scorer(self):
        if self._stock_radar_scorer is None:
            from src.sector_logic.services.stock_radar_scorer import StockRadarScorer
            self._stock_radar_scorer = StockRadarScorer(self.skill_loader)
        return self._stock_radar_scorer

    def _get_buffett_filter(self):
        if self._buffett_filter is None:
            from src.sector_logic.services.buffett_filter import BuffettFilter
            self._buffett_filter = BuffettFilter(self.skill_loader, self.llm_client)
        return self._buffett_filter

    def _get_decision_matrix(self):
        if self._decision_matrix is None:
            from src.sector_logic.services.decision_matrix import DecisionMatrix
            self._decision_matrix = DecisionMatrix(self.skill_loader)
        return self._decision_matrix

    def _get_composite_selector(self):
        if self._composite_selector is None:
            from src.sector_logic.services.composite_selector import CompositeSelector
            self._composite_selector = CompositeSelector(self.skill_loader)
        return self._composite_selector

    def _get_operation_suggester(self):
        if self._operation_suggester is None:
            from src.sector_logic.services.operation_suggester import OperationSuggester
            self._operation_suggester = OperationSuggester(self.skill_loader)
        return self._operation_suggester

    async def run(self, d: date) -> Dict[str, Any]:
        """
        Run full analysis for date d.

        Reads collected data from DataStore, runs SectorAgent for each sector,
        computes stock recommendations, returns results dict.

        Returns:
            {
                "date": "...",
                "macro_context": {...},
                "sector_results": {sector: result, ...},
                "stock_recommendations": {code: radar, ...},
                "issue_queue": [...],
                "flip_events": [...],
            }
        """
        start_time = time.time()
        logger.info(f"[AnalysisEngine] running analysis for {d.isoformat()}")

        # 1. Load macro context
        macro_context = self.datastore.get_snapshot(d, "macro")
        if macro_context is None:
            macro_context = {
                "macro_thesis_score": 0.5,
                "macro_state": "neutral",
                "summary": "macro data not available",
            }

        # 2. Load all sector collected data
        sector_data = self._load_all_sector_data(d)

        # 3. Run SectorAgent for each sector (async)
        import asyncio
        sector_results = {}
        all_flip_events = []
        all_issues = []

        tasks = []
        for sector, data in sector_data.items():
            tasks.append(self._run_sector_analysis(sector, d, data or {}, macro_context))

        if tasks:
            results = await asyncio.gather(*tasks, return_exceptions=True)
            for sector, result in zip(sector_data.keys(), results):
                if isinstance(result, Exception):
                    logger.error(f"[AnalysisEngine] sector analysis error for {sector}: {result}")
                    sector_results[sector] = {}
                else:
                    sector_results[sector] = result
                    all_flip_events.extend(result.get("flip_events", []))
                    all_issues.extend(result.get("issue_queue", []))

                    sl = result.get("sector_logic", {})
                    self.metrics.record_sector_analysis(
                        sector=sector,
                        logic_category=sl.get("sector_dominant_logic_category", "unknown"),
                        strength=sl.get("sector_logic_strength", 0.5),
                        duration_ms=0,  # Placeholder
                    )

        # 4. Compute stock recommendations
        stock_recommendations = await self._compute_stock_recommendations(
            d, sector_results
        )

        # 5. Publish flip events
        for flip_event in all_flip_events:
            await self.event_bus.publish_flip_event(flip_event)
            self.metrics.record_flip_event(flip_event.get("flip_type", "unknown"))

        # 6. Publish analysis complete event
        await self.event_bus.publish_analysis_complete({
            "date": d.isoformat(),
            "sector_count": len(sector_results),
            "stock_count": len(stock_recommendations) if isinstance(stock_recommendations, dict) else 0,
            "flip_event_count": len(all_flip_events),
            "issue_count": len(all_issues),
        })

        duration_ms = (time.time() - start_time) * 1000
        self.metrics.record_analysis_duration(d.isoformat(), duration_ms)

        return {
            "date": d.isoformat(),
            "macro_context": macro_context,
            "sector_results": sector_results,
            "stock_recommendations": stock_recommendations,
            "issue_queue": all_issues,
            "flip_events": all_flip_events,
            "metrics": self.metrics.summary(),
            "duration_ms": round(duration_ms, 2),
        }

    async def _run_sector_analysis(
        self,
        sector: str,
        d: date,
        collected_data: Dict[str, Any],
        macro_context: Optional[Dict[str, Any]],
    ) -> Dict[str, Any]:
        """Run SectorAgent for one sector."""
        return await self.sector_agent.analyze_sector(
            sector=sector,
            d=d,
            collected_data=collected_data,
            macro_context=macro_context,
        )

    async def _compute_stock_recommendations(
        self,
        d: date,
        sector_results: Dict[str, Any],
    ) -> Dict[str, Any]:
        """
        Compute stock recommendations based on sector results.

        Loads stock collected data, applies sector logic scores,
        runs radar scoring, Buffett filter, decision matrix, and composite selection.
        """
        stocks_dir = self.datastore.snapshots_dir / d.isoformat() / "stocks"
        if not stocks_dir.exists():
            logger.warning(f"[AnalysisEngine] no stock data for {d.isoformat()}")
            return {}

        # Build sector result lookup
        sector_logic_lookup = {}
        for sector, result in sector_results.items():
            sl = result.get("sector_logic", {})
            sector_logic_lookup[sector] = sl

        stock_radar_scorer = self._get_stock_radar_scorer()
        buffett_filter = self._get_buffett_filter()
        decision_matrix = self._get_decision_matrix()

        stock_results = []
        for stock_file in stocks_dir.glob("*.json"):
            code = stock_file.stem
            with open(stock_file, "r", encoding="utf-8") as f:
                stock_data = json.load(f)

            sector_name = stock_data.get("sector", "")
            sector_result = sector_logic_lookup.get(sector_name, {})

            try:
                # Radar scoring
                radar_result = await stock_radar_scorer.score(
                    stock_code=code,
                    stock_data=stock_data,
                    sector_result=sector_result,
                    d=d,
                )

                # Buffett filter
                qual_data = stock_data.get("qualitative_data", {})
                buffett_result = await buffett_filter.filter(code, qual_data)

                # Decision matrix
                tier_result = decision_matrix.classify(
                    stock_code=code,
                    stock_thesis_score=radar_result["stock_thesis_score"],
                    buffett_result=buffett_result["final_result"],
                    stock_metadata=stock_data.get("metadata"),
                )

                stock_results.append({
                    **radar_result,
                    **buffett_result,
                    **tier_result,
                    "sector": sector_name,
                })
            except Exception as e:
                logger.error(f"[AnalysisEngine] stock analysis failed for {code}: {e}")

        # Composite selection
        if stock_results:
            composite_selector = self._get_composite_selector()
            composite_result = composite_selector.select(
                macro_result={"macro_thesis_score": 0.5},  # Simplified
                sector_results={k: v for k, v in sector_logic_lookup.items()},
                stock_results=stock_results,
            )

            # Generate suggestions
            operation_suggester = self._get_operation_suggester()
            suggestions = operation_suggester.generate(composite_result["tiers"])

            return {
                "stocks": stock_results,
                "composite": composite_result,
                "suggestions": suggestions,
            }

        return {}

    def replay(self, d: date) -> Dict[str, Any]:
        """
        Replay analysis on historical date d.
        Same as run() but explicitly labeled as replay.
        Does NOT trigger any data collection.
        """
        logger.info(f"[AnalysisEngine] replaying analysis for {d.isoformat()}")
        return self.run(d)

    def compare(self, dates: List[date]) -> Dict[str, Any]:
        """
        Compare analysis results across multiple dates.
        """
        logger.info(f"[AnalysisEngine] comparing dates: {[d.isoformat() for d in dates]}")

        import asyncio

        async def _compare():
            results = {}
            for d in dates:
                results[d.isoformat()] = await self.run(d)

            comparison = {
                "dates": [d.isoformat() for d in dates],
                "macro_comparison": [
                    results.get(d.isoformat(), {}).get("macro_context")
                    for d in dates
                ],
                "sector_comparison": {},
                "stock_comparison": {},
                "flip_events": [],
            }

            all_sectors = set()
            for d in dates:
                sr = results.get(d.isoformat(), {}).get("sector_results", {})
                all_sectors.update(sr.keys())

            for sector in all_sectors:
                comparison["sector_comparison"][sector] = [
                    results.get(d.isoformat(), {}).get("sector_results", {}).get(sector)
                    for d in dates
                ]

            return comparison

        return asyncio.get_event_loop().run_until_complete(_compare())

    def _load_all_sector_data(self, d: date) -> Dict[str, Optional[Dict[str, Any]]]:
        """Load all sector collected data from DataStore."""
        sectors_dir = self.datastore.snapshots_dir / d.isoformat() / "sectors"
        if not sectors_dir.exists():
            logger.warning(f"[AnalysisEngine] no sector data for {d.isoformat()}")
            return {}

        sector_data = {}
        for sector_file in sectors_dir.glob("*.json"):
            sector_name = sector_file.stem
            with open(sector_file, "r", encoding="utf-8") as f:
                sector_data[sector_name] = json.load(f)

        return sector_data
