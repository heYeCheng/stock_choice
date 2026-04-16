# -*- coding: utf-8 -*-
"""
Test MacroCollector.

Tests:
  1. MacroCollector initialization
  2. fetch_data with mocked dependencies
  3. get_targets
  4. collect method
"""
import asyncio
import json
import os
import pytest
from datetime import date
from unittest.mock import AsyncMock, MagicMock, patch

from src.sector_logic.collectors.macro_collector import MacroCollector


class TestMacroCollector:
    """Test MacroCollector."""

    @pytest.fixture
    def collector(self):
        """Create MacroCollector instance."""
        from src.sector_logic.collectors.macro_collector import MacroCollector

        mock_datastore = MagicMock()
        mock_datastore.get_snapshot.return_value = None
        return MacroCollector(datastore=mock_datastore)

    def test_collector_initialization(self, collector):
        """Test 1: MacroCollector initialization."""
        assert collector is not None

    def test_fetch_data_live(self, collector):
        """Test 2: fetch_data with real external services when environment is configured."""
        from src.search_service import SearchService

        if not os.getenv("TUSHARE_TOKEN"):
            pytest.skip("TUSHARE_TOKEN not configured for live macro data test")

        search_service = SearchService()
        if not search_service.is_available:
            pytest.skip("SearchService is not available in current environment")

        target_date = date.today()
        result = asyncio.run(collector.fetch_data("macro", target_date))

        assert result is not None
        assert "macro_thesis_score" in result
        assert "macro_state" in result
        assert "summary" in result
        assert isinstance(result["macro_thesis_score"], float)
        assert 0.0 <= result["macro_thesis_score"] <= 1.0
        assert result["macro_state"] in {"loose", "neutral", "tight"}

    @patch('src.config.get_config')
    def test_fetch_data_no_token(self, mock_get_config, collector):
        """Test 3: fetch_data without tushare token."""
        mock_config = MagicMock()
        mock_config.tushare_token = None
        mock_get_config.return_value = mock_config

        target_date = date(2023, 10, 1)
        result = asyncio.run(collector.fetch_data("macro", target_date))

        assert result is None

    def test_get_targets(self, collector):
        """Test 4: get_targets method."""
        target_date = date(2023, 10, 1)
        targets = collector.get_targets(target_date)

        assert targets == ["macro"]

    @patch.object(MacroCollector, 'fetch_with_retry', new_callable=AsyncMock)
    def test_collect(self, mock_fetch_with_retry, collector):
        """Test 5: collect method."""
        mock_fetch_with_retry.return_value = {"test": "data"}
        target_date = date(2023, 10, 1)

        result = asyncio.run(collector.collect(target_date))

        assert result == {"test": "data"}
        mock_fetch_with_retry.assert_called_once_with("macro", target_date)