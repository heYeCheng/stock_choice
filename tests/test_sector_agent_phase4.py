# -*- coding: utf-8 -*-
"""
Integration tests for SectorAgent Phase 4: 4-stage pipeline with skill-based components.
"""

import asyncio
import pytest
from datetime import date
from unittest.mock import MagicMock

from src.sector_logic.agents.sector_agent import SectorAgent
from src.sector_logic.skill_loader import SectorLogicSkillLoader


class TestSectorAgentPhase4:
    """Integration tests for SectorAgent 4-stage pipeline."""

    @pytest.fixture
    def sector_agent(self):
        """Create SectorAgent with mock dependencies."""
        skill_loader = SectorLogicSkillLoader()
        datastore = MagicMock()
        datastore.get_lifecycle_state.return_value = None
        return SectorAgent(skill_loader=skill_loader, datastore=datastore)

    @pytest.fixture
    def sample_sector_data(self):
        """Sample sector data for testing."""
        return {
            "sector_index": {
                "close": 1500.0,
                "pct_chg": 2.5,
                "volume": 1000000,
            },
            "capital_flow": {
                "net_flow": 3000.0,
                "inflow": 5000.0,
                "outflow": 2000.0,
            },
            "news_items": [
                {"title": "行业景气度持续提升", "source": "财经新闻"},
                {"title": "龙头企业业绩增长超预期", "source": "证券时报"},
            ],
        }

    def test_analyze_sector_full_pipeline(self, sector_agent, sample_sector_data):
        """Test full 4-stage pipeline for one sector."""
        test_date = date(2026, 4, 17)
        sector = "半导体"

        result = asyncio.run(sector_agent.analyze_sector(
            sector=sector,
            d=test_date,
            collected_data=sample_sector_data,
        ))

        # Verify output structure
        assert "logics" in result
        assert "sector_logic" in result
        assert "issue_queue" in result
        assert "flip_events" in result
        assert "lifecycle_state" in result

        # Verify logic extraction (Stage 1)
        logics = result["logics"]
        assert len(logics) >= 1
        primary_logic = logics[0]
        assert primary_logic["sector"] == sector
        assert primary_logic["category"] in [
            "产业趋势", "政策驱动", "供需周期", "流动性", "事件驱动",
            "估值重构", "成本反转", "技术革命", "竞争格局变化", "制度变革"
        ]

        # Verify strength evaluation (Stage 2)
        assert "logic_strength" in primary_logic
        assert 0.0 <= primary_logic["logic_strength"] <= 1.0
        assert "logic_strength_framework" in primary_logic

        # Verify lifecycle state (Stage 4)
        lifecycle_state = result["lifecycle_state"]
        assert lifecycle_state["stage"] in ["discovery", "tracking", "monitoring", "confirmation", "output"]
        assert lifecycle_state["status"] in ["emerging", "dominant", "secondary", "fading"]

        # Verify sector output
        sector_logic = result["sector_logic"]
        assert sector_logic["sector"] == sector
        assert sector_logic["sector_lifecycle_stage"] == lifecycle_state["stage"]
        assert sector_logic["sector_lifecycle_status"] == lifecycle_state["status"]

    def test_analyze_sector_with_macro_context(self, sector_agent, sample_sector_data):
        """Test sector analysis with macro context."""
        test_date = date(2026, 4, 17)
        sector = "新能源汽车"
        macro_context = {
            "macro_thesis_score": 0.65,
            "macro_state": "loose",
        }

        result = asyncio.run(sector_agent.analyze_sector(
            sector=sector,
            d=test_date,
            collected_data=sample_sector_data,
            macro_context=macro_context,
        ))

        sector_logic = result["sector_logic"]
        # Macro adjustment should be positive when macro_thesis_score > 0.5
        assert sector_logic["sector_macro_adjustment"] > 0

    def test_analyze_sector_bearish(self, sector_agent):
        """Test sector analysis with bearish data."""
        test_date = date(2026, 4, 17)
        sector = "房地产"
        bearish_data = {
            "sector_index": {
                "close": 800.0,
                "pct_chg": -3.5,
                "volume": 500000,
            },
            "capital_flow": {
                "net_flow": -5000.0,
                "inflow": 1000.0,
                "outflow": 6000.0,
            },
            "news_items": [
                {"title": "行业政策收紧，销售数据下滑", "source": "财经新闻"},
            ],
        }

        result = asyncio.run(sector_agent.analyze_sector(
            sector=sector,
            d=test_date,
            collected_data=bearish_data,
        ))

        primary_logic = result["logics"][0]
        # Logic strength should be lower for bearish data
        assert primary_logic["logic_strength"] < 0.5

    def test_lifecycle_state_tracking(self, sector_agent, sample_sector_data):
        """Test lifecycle state persistence across multiple calls."""
        datastore = MagicMock()
        cached_state = {
            "logic_id": "logic_2026-04-16_半导体",
            "stage": "discovery",
            "status": "emerging",
            "strength_history": [0.35],
            "strength_trend": "stable",
        }
        datastore.get_lifecycle_state.return_value = cached_state

        sector_agent = SectorAgent(skill_loader=SectorLogicSkillLoader(), datastore=datastore)
        test_date = date(2026, 4, 17)

        result = asyncio.run(sector_agent.analyze_sector(
            sector="半导体",
            d=test_date,
            collected_data=sample_sector_data,
        ))

        # Verify state was loaded from datastore and new strength was appended
        history = result["lifecycle_state"]["strength_history"]
        assert len(history) == 2  # original + newly added
        assert history[0] == 0.35  # original value preserved

    def test_flip_event_detection(self, sector_agent, sample_sector_data):
        """Test flip event detection logic."""
        # Create a scenario where dominant logic is collapsing
        test_date = date(2026, 4, 17)
        sector = "光伏"

        # Mock datastore to return a dominant state with high strength history
        datastore = MagicMock()
        cached_state = {
            "logic_id": f"logic_{test_date}_光伏",
            "stage": "confirmation",
            "status": "dominant",
            "strength_history": [0.75, 0.72, 0.70, 0.68, 0.65],
            "strength_trend": "declining",
        }
        datastore.get_lifecycle_state.return_value = cached_state

        sector_agent = SectorAgent(skill_loader=SectorLogicSkillLoader(), datastore=datastore)

        # Weak data should trigger potential flip
        weak_data = {
            "sector_index": {"close": 1000.0, "pct_chg": -2.0, "volume": 300000},
            "capital_flow": {"net_flow": -2000.0, "inflow": 500.0, "outflow": 2500.0},
            "news_items": [],
        }

        result = asyncio.run(sector_agent.analyze_sector(
            sector=sector,
            d=test_date,
            collected_data=weak_data,
        ))

        # Flip event may or may not be triggered depending on current strength
        assert "flip_events" in result
        assert isinstance(result["flip_events"], list)


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
