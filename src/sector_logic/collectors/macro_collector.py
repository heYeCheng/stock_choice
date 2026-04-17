# -*- coding: utf-8 -*-
"""
MacroCollector: fetches macro environment data (China + US + global).

Sources:
  China:
  - Tushare/AKShare: M2, DR007, 社融，PMI, CPI/PPI
  - 央行官网：MLF/SLF 利率

  US:
  - Tushare/AKShare: Fed Rate, 10Y Treasury, ISM PMI, 非农
  - Fed 官网：FOMC 决策

  Global:
  - Polymarket: 预测市场概率
  - 新闻：地缘政治冲突

Priority:
  - Priority 0: Tushare/AKShare (structured API)
  - Priority 1: 央行/Fed 官网 (semi-structured)
  - Priority 2: Polymarket (supplementary)
  - Fallback: cached data from DataStore
"""

import json
import logging
from datetime import date, timedelta
from typing import Any, Dict, List, Optional

import pandas as pd

from .base import AsyncCollector

logger = logging.getLogger(__name__)


class MacroCollector(AsyncCollector):
    """
    Collects macro environment data for China + US + global.

    Returns a unified macro data snapshot with three dimensions.
    """

    def __init__(self, datastore, skill_loader=None):
        super().__init__(datastore, max_retries=3, base_delay=1.0, fallback_enabled=True)
        self.skill_loader = skill_loader

    async def fetch_data(self, target: str, d: date) -> Optional[Dict[str, Any]]:
        """
        Fetch macro data snapshot.

        Target is always "macro" (single macro snapshot per date).
        """
        logger.info(f"[MacroCollector] fetching macro data for {d.isoformat()}")

        # 1. China macro data
        china_data = await self._fetch_china_data(d)

        # 2. US macro data
        us_data = await self._fetch_us_data(d)

        # 3. Global/Polymarket data
        global_data = await self._fetch_global_data(d)

        # Aggregate into unified snapshot
        snapshot = {
            "snapshot_date": d.isoformat(),
            "china": china_data,
            "us": us_data,
            "global": global_data,
        }

        # Compute preliminary scores (final scoring done by MacroAnalyzer)
        snapshot["china_score"] = self._calc_china_score(china_data)
        snapshot["us_score"] = self._calc_us_score(us_data)
        snapshot["global_score"] = self._calc_global_score(global_data)

        logger.info(f"[MacroCollector] macro snapshot: china={snapshot['china_score']:.1f}, us={snapshot['us_score']:.1f}, global={snapshot['global_score']:.1f}")
        return snapshot

    async def _fetch_china_data(self, d: date) -> Dict[str, Any]:
        """Fetch China macro data."""
        data = {
            "m2_yoy": None,  # M2 同比
            "dr007": None,  # DR007 利率
            "mlf_rate": None,  # MLF 利率
            "shibor_overnight": None,  # Shibor 隔夜
            "pmi": None,  # 官方 PMI
            "cpi": None,  # CPI 同比
            "ppi": None,  # PPI 同比
            "social_financing": None,  # 社融规模
        }

        try:
            import tushare as ts
            from src.config import get_config

            config = get_config()
            tushare_token = config.tushare_token if hasattr(config, 'tushare_token') else None

            if tushare_token:
                pro = ts.pro_api(tushare_token)

                # Shibor overnight rate
                try:
                    shibor_df = pro.shibor(
                        start_date=d.strftime("%Y%m%d"),
                        end_date=d.strftime("%Y%m%d"),
                    )
                    if shibor_df is not None and not shibor_df.empty:
                        data["shibor_overnight"] = float(shibor_df.get("O/N", 0).iloc[0])
                except Exception as e:
                    logger.warning(f"[MacroCollector] China shibor fetch failed: {e}")

                # CPI/PPI (monthly data, use latest available)
                try:
                    cpi_df = pro.cpi(start_date=(d - timedelta(days=60)).strftime("%Y%m%d"), end_date=d.strftime("%Y%m%d"))
                    if cpi_df is not None and not cpi_df.empty:
                        data["cpi"] = float(cpi_df.get("cpi", 100).iloc[-1])
                except Exception as e:
                    logger.warning(f"[MacroCollector] China CPI fetch failed: {e}")

                try:
                    ppi_df = pro.ppi(start_date=(d - timedelta(days=60)).strftime("%Y%m%d"), end_date=d.strftime("%Y%m%d"))
                    if ppi_df is not None and not ppi_df.empty:
                        data["ppi"] = float(ppi_df.get("ppi", 100).iloc[-1])
                except Exception as e:
                    logger.warning(f"[MacroCollector] China PPI fetch failed: {e}")

        except Exception as e:
            logger.error(f"[MacroCollector] China data fetch error: {e}")

        # Fallback: use efinance for market data
        try:
            import efinance as ef

            # 上证指数 as economic proxy
            end_date_str = d.strftime("%Y%m%d")
            start_date_str = (d - timedelta(days=30)).strftime("%Y%m%d")

            df = ef.stock.get_quote_history(
                stock_codes="000001",
                beg=start_date_str,
                end=end_date_str,
                klt=101,
            )

            if df is not None and not df.empty:
                latest = df.iloc[-1]
                data["market_pct_chg"] = float(latest.get("涨跌幅", 0))
        except Exception as e:
            logger.warning(f"[MacroCollector] efinance index fetch failed: {e}")

        return data

    async def _fetch_us_data(self, d: date) -> Dict[str, Any]:
        """Fetch US macro data."""
        data = {
            "fed_funds_rate": None,  # 联邦基金利率
            "treasury_10y": None,  # 10 年期国债收益率
            "ism_pmi": None,  # ISM 制造业 PMI
            "nonfarm_payrolls": None,  # 非农就业
            "unemployment_rate": None,  # 失业率
        }

        try:
            import tushare as ts
            from src.config import get_config

            config = get_config()
            tushare_token = config.tushare_token if hasattr(config, 'tushare_token') else None

            if tushare_token:
                pro = ts.pro_api(tushare_token)

                # US Treasury 10Y (via Tushare economic data)
                try:
                    # Tushare 美债收益率
                    us_data = pro.us_treasury()
                    if us_data is not None and not us_data.empty:
                        data["treasury_10y"] = float(us_data.get("tc_10y", 0).iloc[-1])
                except Exception as e:
                    logger.warning(f"[MacroCollector] US Treasury fetch failed: {e}")

        except Exception as e:
            logger.error(f"[MacroCollector] US data fetch error: {e}")

        # Fallback: use search/news for US macro signals
        # (Implementation deferred to Phase 3 with LLM)
        data["signal_source"] = "tushare_fallback"

        return data

    async def _fetch_global_data(self, d: date) -> Dict[str, Any]:
        """Fetch global/Polymarket data."""
        data = {
            "polymarket": {},
            "geopolitical_risk": "normal",  # normal/elevated/severe
            "tariff_risk": "normal",  # normal/elevated/severe
        }

        # Polymarket data collection (deferred to PolymarketCollector)
        # For now, return placeholder
        data["signal_source"] = "placeholder"

        return data

    def _calc_china_score(self, china_data: Dict) -> float:
        """Calculate China macro score (0-10)."""
        score = 5.0

        # Liquidity score (SHIBOR overnight)
        if china_data.get("shibor_overnight"):
            shibor = china_data["shibor_overnight"]
            if shibor < 1.8:
                score += 2.0  # 宽松
            elif shibor < 2.5:
                score += 0.5  # 中性
            else:
                score -= 1.5  # 偏紧

        # Market performance
        if china_data.get("market_pct_chg") is not None:
            pct = china_data["market_pct_chg"]
            if pct > 1:
                score += 1.5
            elif pct > 0:
                score += 0.5
            elif pct < -1:
                score -= 1.0

        return max(0, min(10, score))

    def _calc_us_score(self, us_data: Dict) -> float:
        """Calculate US macro score (0-10)."""
        score = 5.0

        # Treasury 10Y (lower = better for stocks)
        if us_data.get("treasury_10y"):
            yield_10y = us_data["treasury_10y"]
            if yield_10y < 3.5:
                score += 1.5
            elif yield_10y < 4.5:
                score += 0.5
            else:
                score -= 1.0

        return max(0, min(10, score))

    def _calc_global_score(self, global_data: Dict) -> float:
        """Calculate global macro score (0-10)."""
        score = 5.0

        # Geopolitical risk
        if global_data.get("geopolitical_risk") == "elevated":
            score -= 1.0
        elif global_data.get("geopolitical_risk") == "severe":
            score -= 2.0

        # Tariff risk
        if global_data.get("tariff_risk") == "elevated":
            score -= 1.0
        elif global_data.get("tariff_risk") == "severe":
            score -= 2.0

        return max(0, min(10, score))

    def get_targets(self, d: date) -> List[str]:
        """Return list of targets (always ["macro"])."""
        return ["macro"]

    async def collect(self, d: date) -> Optional[Dict[str, Any]]:
        """Convenience method: fetch macro data and return."""
        return await self.fetch_with_retry("macro", d)
