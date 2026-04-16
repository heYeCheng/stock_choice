# -*- coding: utf-8 -*-
"""
AnalysisEngine: pure computation, read-only from DataStore.

Provides:
  run(date):        run analysis for a given date
  replay(date):     replay analysis on historical data (no collection)
  compare(dates):   compare analysis results across multiple dates
"""

import json
import logging
from datetime import date
from typing import Any, Dict, List, Optional, Tuple

from src.sector_logic.datastore import DataStore
from src.sector_logic.framework_cache import FrameworkCache
from src.sector_logic.agents.sector_agent import SectorAgent

logger = logging.getLogger(__name__)


class AnalysisEngine:
    """
    Pure computation engine. Only reads from DataStore, never writes snapshots.

    This enables:
    - Re-running analysis on existing data without re-fetching
    - Debugging/testing with cached data
    - Historical replay
    - Algorithm comparison
    """

    def __init__(
        self,
        datastore: Optional[DataStore] = None,
        framework_cache: Optional[FrameworkCache] = None,
        llm_client=None,
    ):
        self.datastore = datastore or DataStore()
        self.framework_cache = framework_cache or FrameworkCache()
        self.llm_client = llm_client
        self.sector_agent = SectorAgent(
            llm_client=llm_client,
            framework_cache=self.framework_cache,
        )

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
            }
        """
        logger.info(f"[AnalysisEngine] running analysis for {d.isoformat()}")

        # 1. Load macro context
        macro_context = self.datastore.get_snapshot(d, "macro")

        # 2. Load all sector collected data
        sector_data = self._load_all_sector_data(d)

        # 3. Run SectorAgent for each sector (async)
        import asyncio
        sector_results = {}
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

        # 4. Compute stock recommendations
        stock_recommendations = self._compute_stock_recommendations(
            d, sector_results
        )

        # 5. Aggregate issue queue
        issue_queue = []
        for sector, result in sector_results.items():
            issue_queue.extend(result.get("issue_queue", []))

        return {
            "date": d.isoformat(),
            "macro_context": macro_context,
            "sector_results": sector_results,
            "stock_recommendations": stock_recommendations,
            "issue_queue": issue_queue,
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

        Useful for:
        - Comparing same data with different parameters
        - Tracking logic evolution over time
        - Algorithm version comparison

        Returns:
            {
                "dates": ["...", ...],
                "macro_comparison": [...],
                "sector_comparison": {sector: [...], ...},
                "stock_comparison": {code: [...], ...},
                "flip_events": [...],
            }
        """
        logger.info(f"[AnalysisEngine] comparing dates: {[d.isoformat() for d in dates]}")

        results = {}
        for d in dates:
            results[d.isoformat()] = self.run(d)

        # Build comparison view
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

        # Aggregate sector comparison
        all_sectors = set()
        for d in dates:
            sr = results.get(d.isoformat(), {}).get("sector_results", {})
            all_sectors.update(sr.keys())

        for sector in all_sectors:
            comparison["sector_comparison"][sector] = [
                results.get(d.isoformat(), {}).get("sector_results", {}).get(sector)
                for d in dates
            ]

        # Aggregate stock comparison
        all_stocks = set()
        for d in dates:
            recs = results.get(d.isoformat(), {}).get("stock_recommendations", {})
            all_stocks.update(recs.keys())

        for code in all_stocks:
            comparison["stock_comparison"][code] = [
                results.get(d.isoformat(), {}).get("stock_recommendations", {}).get(code)
                for d in dates
            ]

        return comparison

    def _load_all_sector_data(self, d: date) -> Dict[str, Optional[Dict[str, Any]]]:
        """Load all sector collected data from DataStore."""
        import os
        from pathlib import Path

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

    def _compute_stock_recommendations(
        self,
        d: date,
        sector_results: Dict[str, Any],
    ) -> Dict[str, Any]:
        """
        Compute stock recommendations based on sector results.

        Reads stock collected data from DataStore, applies sector logic
        scores, and generates radar chart recommendations.
        """
        # Load stock collected data
        stocks_dir = self.datastore.snapshots_dir / d.isoformat() / "stocks"
        if not stocks_dir.exists():
            logger.warning(f"[AnalysisEngine] no stock data for {d.isoformat()}")
            return {}

        # Build sector -> logic_strength mapping
        sector_strength = {}
        for sector, result in sector_results.items():
            sl = result.get("sector_logic", {})
            sector_strength[sector] = sl.get("sector_logic_strength", 0.5)

        recommendations = {}
        for stock_file in stocks_dir.glob("*.json"):
            code = stock_file.stem
            with open(stock_file, "r", encoding="utf-8") as f:
                stock_data = json.load(f)

            # TODO: compute radar scores
            # For now, placeholder
            recommendations[code] = {
                "stock_code": code,
                "snapshot_date": d.isoformat(),
                "stock_thesis_score": 0.5,
                "stock_price_score": 0.5,
                "stock_radar": {
                    "logic": 5.0,
                    "fundamental": 5.0,
                    "technical": 5.0,
                    "capital_flow": 5.0,
                    "sentiment": 5.0,
                },
                "tier": "其余",
                "stock_recommend_score": 0.5,
            }

        return recommendations
