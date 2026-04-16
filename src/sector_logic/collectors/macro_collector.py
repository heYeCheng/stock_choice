# -*- coding: utf-8 -*-
"""
MacroCollector: fetches macro environment data.

Sources:
  - Tushare: Shibor rate (流动性)
  - efinance: 上证指数 OHLCV (经济周期)
  - search_service: 政策信号搜索
"""

import json
import logging
from datetime import date
from typing import Any, Dict, List, Optional

from .base import AsyncCollector

logger = logging.getLogger(__name__)


class MacroCollector(AsyncCollector):
    """Collects macro environment data for a given date."""

    async def fetch_data(self, target: str, d: date) -> Optional[Dict[str, Any]]:
        """Fetch macro environment snapshot."""
        import tushare as ts
        from src.config import get_config

        logger.info(f"[MacroCollector] fetching macro data for {d.isoformat()}")

        config = get_config()
        tushare_token = config.tushare_token

        if not tushare_token:
            logger.error("[MacroCollector] TUSHARE_TOKEN not configured")
            return None

        pro = ts.pro_api(tushare_token)

        # 1. 流动性: Shibor rate
        liquidity_score = 5.0  # neutral default
        try:
            shibor_df = pro.shibor(
                start_date=d.strftime("%Y%m%d"),
                end_date=d.strftime("%Y%m%d"),
            )
            if shibor_df is not None and not shibor_df.empty:
                # SHIBOR overnight rate as liquidity proxy
                overnight = shibor_df.get("O/N")
                if overnight is not None:
                    overnight_val = float(overnight.iloc[0])
                    # SHIBOR < 1.8% = 宽松(8-10), 1.8-2.5% = 中性(5-7), > 2.5% = 紧(0-4)
                    if overnight_val < 1.8:
                        liquidity_score = min(10, 8 + (1.8 - overnight_val) * 2)
                    elif overnight_val < 2.5:
                        liquidity_score = 5 + (2.5 - overnight_val) * 3
                    else:
                        liquidity_score = max(0, 5 - (overnight_val - 2.5) * 5)
        except Exception as e:
            logger.warning(f"[MacroCollector] shibor fetch failed: {e}")

        # 2. 经济周期: 大盘指数表现（用 efinance 拉，不用 Tushare index_daily）
        economic_cycle_score = 5.0
        try:
            import efinance as ef
            import pandas as pd

            # 上证指数 000001 历史30天
            end_date_str = d.strftime("%Y%m%d")
            start_date_str = (d - pd.Timedelta(days=30)).strftime("%Y%m%d")

            df = ef.stock.get_quote_history(
                stock_codes="000001",
                beg=start_date_str,
                end=end_date_str,
                klt=101  # daily
            )

            if df is not None and not df.empty:
                # Get latest day's pct change
                latest = df.iloc[-1]
                pct = float(latest.get("涨跌幅", 0))
                if pct > 1.0:
                    economic_cycle_score = 8
                elif pct > 0:
                    economic_cycle_score = 6
                elif pct > -1.0:
                    economic_cycle_score = 4
                else:
                    economic_cycle_score = 3
        except Exception as e:
            logger.warning(f"[MacroCollector] efinance index fetch failed: {e}")

        # 3. 政策方向: 通过搜索近期政策新闻判断
        policy_score = 5.0
        try:
            from src.search_service import SearchService

            search_service = SearchService()
            # Search for recent policy signals
            results = search_service.search_stock_news(
                stock_code="000001",
                stock_name="宏观 政策",
                max_results=10,
                focus_keywords=["央行", "国务院", "政治局会议", "政策", "降息"],
            )
            if results and results.items:
                policy_items = [
                    item
                    for item in results.items
                    if any(
                        kw in (item.title or "").lower()
                        for kw in ["稳增长", "刺激", "宽松", "降息", "降准", "利好"]
                    )
                ]
                if len(policy_items) > 5:
                    policy_score = 7
                elif len(policy_items) > 2:
                    policy_score = 6
                elif any(
                    kw in (item.title or "")
                    for kw in ["收紧", "加息", "利空", "监管"]
                ):
                    policy_score = 4
        except Exception as e:
            logger.warning(f"[MacroCollector] policy search failed: {e}")

        # Compute macro_thesis_score (0-1)
        macro_thesis_score = round(
            (liquidity_score * 0.35 + policy_score * 0.35 + economic_cycle_score * 0.3) / 10, 4
        )

        # Determine macro_state
        if macro_thesis_score >= 0.7:
            macro_state = "loose"
        elif macro_thesis_score >= 0.4:
            macro_state = "neutral"
        else:
            macro_state = "tight"

        summary = f"流动性{'宽松' if liquidity_score >= 7 else '中性' if liquidity_score >= 5 else '偏紧'}, "
        summary += f"政策{'偏暖' if policy_score >= 6 else '中性' if policy_score >= 4 else '偏冷'}, "
        summary += f"经济{'复苏' if economic_cycle_score >= 6 else '弱复苏' if economic_cycle_score >= 4 else '承压'}"

        data_sources = {
            "liquidity": {"shibor_overnight": liquidity_score},
            "policy": {"score": policy_score, "source": "search_service"},
            "economic_cycle": {
                "score": economic_cycle_score,
                "source": "index_daily_proxy",
            },
        }

        return {
            "snapshot_date": d.isoformat(),
            "macro_thesis_score": macro_thesis_score,
            "macro_state": macro_state,
            "summary": summary,
            "liquidity_score": round(liquidity_score, 1),
            "policy_score": round(policy_score, 1),
            "economic_cycle_score": round(economic_cycle_score, 1),
            "data_sources_json": json.dumps(data_sources, ensure_ascii=False),
        }

    def get_targets(self, d: date) -> List[str]:
        return ["macro"]

    async def collect(self, d: date) -> Optional[Dict[str, Any]]:
        """Convenience method: fetch macro data and return."""
        return await self.fetch_with_retry("macro", d)
