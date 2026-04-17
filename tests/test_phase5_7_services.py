# -*- coding: utf-8 -*-
"""
Integration tests for Phase 5-7: Stock layer, Composite, Observability.
"""

import asyncio
import pytest
from datetime import date
from unittest.mock import MagicMock

from src.sector_logic.skill_loader import SectorLogicSkillLoader
from src.sector_logic.services.stock_radar_scorer import StockRadarScorer
from src.sector_logic.services.buffett_filter import BuffettFilter
from src.sector_logic.services.decision_matrix import DecisionMatrix
from src.sector_logic.services.composite_selector import CompositeSelector
from src.sector_logic.services.operation_suggester import OperationSuggester
from src.sector_logic.services.event_bus import EventBus
from src.sector_logic.services.metrics import SectorLogicMetrics


class TestStockRadarScorer:
    """Test StockRadarScorer with various stock profiles."""

    @pytest.fixture
    def scorer(self):
        return StockRadarScorer(SectorLogicSkillLoader())

    def test_strong_stock(self, scorer):
        """Strong stock across all dimensions."""
        data = {
            "pe_percentile": 15, "pb_percentile": 10, "roe": 25,
            "revenue_growth": 35, "gross_margin_trend": 0.08,
            "price": 50, "ma20": 42, "ma60": 38, "volume_ratio": 2.5, "momentum_pct": 8,
            "news_sentiment_score": 0.75, "positive_news_count": 6, "search_trend_change": 35,
        }
        sector = {"sector_logic_strength": 0.80}
        result = asyncio.run(scorer.score("600519", data, sector))
        assert result["stock_thesis_score"] >= 0.65
        assert result["stock_radar_scores"]["fundamental"] >= 7.0

    def test_weak_stock(self, scorer):
        """Weak stock with poor fundamentals."""
        data = {
            "pe_percentile": 85, "pb_percentile": 80, "roe": 5,
            "revenue_growth": -10, "gross_margin_trend": -0.10,
            "price": 20, "ma20": 25, "ma60": 28, "volume_ratio": 0.5, "momentum_pct": -8,
            "news_sentiment_score": -0.3, "positive_news_count": 0, "search_trend_change": -15,
        }
        sector = {"sector_logic_strength": 0.40}
        result = asyncio.run(scorer.score("000001", data, sector))
        assert result["stock_thesis_score"] < 0.5

    def test_minimal_data(self, scorer):
        """Stock with minimal data should return neutral scores."""
        result = asyncio.run(scorer.score("688001", {}, {}))
        assert result["stock_code"] == "688001"
        assert 0.0 < result["stock_thesis_score"] < 1.0
        assert "logic" in result["stock_radar_scores"]


class TestBuffettFilter:
    """Test Buffett qualitative filter."""

    def test_pass_stock(self):
        bf = BuffettFilter()
        data = {
            "brand_premium": True, "cost_advantage": True, "network_effect": True,
            "switching_cost": False, "franchise_or_patent": False,
            "management_stability": True, "management_integrity": True, "management_focus": True,
            "incentive_alignment": True, "capital_allocation": True,
            "debt_ratio": 0.40, "positive_operating_cashflow": True, "goodwill_to_equity": 0.10,
            "receivable_to_revenue": 0.20, "inventory_to_revenue": 0.15,
            "simple_business_model": True, "top5_customer_revenue_ratio": 0.30,
            "within_competence_circle": True, "complex_related_transactions": False,
        }
        result = asyncio.run(bf.filter("600519", data))
        assert result["final_result"] == "pass"

    def test_fail_due_to_integrity(self):
        bf = BuffettFilter()
        data = {
            "brand_premium": True, "cost_advantage": True,
            "network_effect": False, "switching_cost": False, "franchise_or_patent": False,
            "management_stability": True, "management_integrity": False, "management_focus": True,
            "incentive_alignment": True, "capital_allocation": True,
            "debt_ratio": 0.40, "positive_operating_cashflow": True, "goodwill_to_equity": 0.10,
            "receivable_to_revenue": 0.20, "inventory_to_revenue": 0.15,
            "simple_business_model": True, "top5_customer_revenue_ratio": 0.30,
            "within_competence_circle": True, "complex_related_transactions": False,
        }
        result = asyncio.run(bf.filter("000001", data))
        assert result["final_result"] == "fail"

    def test_pass_with_concerns(self):
        bf = BuffettFilter()
        data = {
            "brand_premium": True, "cost_advantage": False,
            "network_effect": False, "switching_cost": False, "franchise_or_patent": False,
            "management_stability": True, "management_integrity": True, "management_focus": True,
            "incentive_alignment": True, "capital_allocation": True,
            "debt_ratio": 0.40, "positive_operating_cashflow": True, "goodwill_to_equity": 0.10,
            "receivable_to_revenue": 0.20, "inventory_to_revenue": 0.15,
            "simple_business_model": True, "top5_customer_revenue_ratio": 0.30,
            "within_competence_circle": True, "complex_related_transactions": False,
        }
        result = asyncio.run(bf.filter("000001", data))
        assert result["final_result"] in ("pass", "pass_with_concerns")

    def test_downgrade_rules(self):
        bf = BuffettFilter()
        assert bf.apply_downgrade("fail", "重点关注") == "其余"
        assert bf.apply_downgrade("fail", "观察名单") == "其余"
        assert bf.apply_downgrade("pass_with_concerns", "重点关注") == "观察名单"
        assert bf.apply_downgrade("pass_with_concerns", "观察名单") == "观察名单"
        assert bf.apply_downgrade("pass", "重点关注") == "重点关注"


class TestDecisionMatrix:
    """Test DecisionMatrix tier classification."""

    @pytest.fixture
    def dm(self):
        return DecisionMatrix(SectorLogicSkillLoader())

    def test_key_point(self, dm):
        result = dm.classify("600519", 0.82, "pass")
        assert result["tier"] == "重点关注"

    def test_watch_list(self, dm):
        result = dm.classify("000858", 0.58, "pass")
        assert result["tier"] == "观察名单"

    def test_other(self, dm):
        result = dm.classify("000001", 0.35, "pass")
        assert result["tier"] == "其余"

    def test_buffett_override_fail(self, dm):
        result = dm.classify("000001", 0.90, "fail")
        assert result["tier"] == "其余"

    def test_buffett_override_concerns(self, dm):
        result = dm.classify("600519", 0.75, "pass_with_concerns")
        assert result["tier"] == "观察名单"


class TestCompositeSelector:
    """Test CompositeSelector three-layer scoring."""

    @pytest.fixture
    def selector(self):
        return CompositeSelector(SectorLogicSkillLoader())

    def test_normal_market(self, selector):
        macro = {"macro_thesis_score": 0.65}
        sectors = {"半导体": {"sector_logic_strength": 0.72, "sector_macro_adjustment": 0.03}}
        stocks = [
            {"stock_code": "600519", "stock_thesis_score": 0.78, "sector": "半导体", "tier": None},
        ]
        result = selector.select(macro, sectors, stocks)
        assert result["macro_switch_status"]["triggered"] is False
        assert len(result["recommendations"]) == 1
        rec = result["recommendations"][0]
        # stock*0.5 + sector*0.3 + macro*0.2 = 0.78*0.5 + 0.72*0.3 + 0.65*0.2 = 0.736
        assert abs(rec["recommend_score"] - 0.736) < 0.01

    def test_macro_switch_triggered(self, selector):
        macro = {"macro_thesis_score": 0.20}
        sectors = {"半导体": {"sector_logic_strength": 0.72, "sector_macro_adjustment": 0.03}}
        stocks = [
            {"stock_code": "600519", "stock_thesis_score": 0.80, "sector": "半导体", "tier": "重点关注"},
        ]
        result = selector.select(macro, sectors, stocks)
        assert result["macro_switch_status"]["triggered"] is True
        # After downgrade: 重点关注 → 观察名单, score * 0.8
        rec = result["recommendations"][0]
        assert rec["tier"] == "观察名单"
        assert rec["recommend_score"] < 0.80


class TestEventBus:
    """Test EventBus pub/sub."""

    def test_subscribe_and_publish(self):
        eb = EventBus()
        received = []
        async def handler(data): received.append(data)
        eb.subscribe("logic_flip", handler)
        asyncio.run(eb.publish("logic_flip", {"test": True}))
        assert len(received) == 1

    def test_publish_with_no_subscribers(self):
        eb = EventBus()
        asyncio.run(eb.publish("nonexistent", {}))  # Should not raise

    def test_unsubscribe(self):
        eb = EventBus()
        async def handler(data): pass
        eb.subscribe("logic_flip", handler)
        assert eb.get_subscriber_count("logic_flip") == 1
        eb.unsubscribe("logic_flip", handler)
        assert eb.get_subscriber_count("logic_flip") == 0

    def test_handler_error_doesnt_break_others(self):
        eb = EventBus()
        received = []
        async def bad_handler(data): raise ValueError("boom")
        async def good_handler(data): received.append(data)
        eb.subscribe("logic_flip", bad_handler)
        eb.subscribe("logic_flip", good_handler)
        asyncio.run(eb.publish("logic_flip", {"test": True}))
        assert len(received) == 1


class TestMetrics:
    """Test SectorLogicMetrics collection."""

    def test_counter(self):
        metrics = SectorLogicMetrics()
        metrics.counters.inc("test_counter")
        metrics.counters.inc("test_counter")
        assert metrics.counters.get("test_counter") == 2

    def test_histogram(self):
        metrics = SectorLogicMetrics()
        metrics.histograms.observe("test_duration", 100.0)
        metrics.histograms.observe("test_duration", 200.0)
        stats = metrics.histograms.get_stats("test_duration")
        assert stats["count"] == 2
        assert stats["avg"] == 150.0

    def test_gauge(self):
        metrics = SectorLogicMetrics()
        metrics.gauges.set("test_gauge", 0.72)
        assert metrics.gauges.get("test_gauge") == 0.72
        metrics.gauges.set("test_gauge", 0.85)
        assert metrics.gauges.get("test_gauge") == 0.85  # Overwrites

    def test_record_sector_analysis(self):
        metrics = SectorLogicMetrics()
        metrics.record_sector_analysis("半导体", "产业趋势", 0.72, 500)
        assert metrics.gauges.get("sector_logic_strength", {"sector": "半导体"}) == 0.72

    def test_reset(self):
        metrics = SectorLogicMetrics()
        metrics.counters.inc("test")
        metrics.reset()
        assert metrics.counters.get("test") == 0


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
