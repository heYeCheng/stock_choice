# -*- coding: utf-8 -*-
"""
Test Tushare sector data APIs.

Tests:
  1. TushareFetcher initialization
  2. moneyflow_ind_ths (sector capital flow and rankings)
  3. ths_index (sector index OHLCV)
"""
import os
import pytest
from datetime import date

# Clear proxy environment variables
for key in ['http_proxy', 'https_proxy', 'all_proxy', 'HTTP_PROXY', 'HTTPS_PROXY', 'ALL_PROXY']:
    os.environ.pop(key, None)


class TestTushareSector:
    """Test Tushare sector data APIs."""

    @pytest.fixture
    def fetcher(self):
        """Create TushareFetcher instance."""
        from data_provider.tushare_fetcher import TushareFetcher
        return TushareFetcher()

    def test_fetcher_available(self, fetcher):
        """Test 1: TushareFetcher initialization."""
        assert fetcher is not None
        # Note: Tushare may be unavailable if token is not configured or rate limited

    def test_moneyflow_ind_ths(self, fetcher):
        """Test 2: moneyflow_ind_ths (sector capital flow and rankings)."""
        if not fetcher.is_available():
            pytest.skip("Tushare not available")

        trade_date = date.today().strftime("%Y%m%d")
        df = fetcher._call_api_with_rate_limit("moneyflow_ind_ths", trade_date=trade_date)

        if df is None or df.empty:
            pytest.skip(f"No data for {trade_date} (may be outside trading hours)")

        assert 'industry' in df.columns
        assert 'pct_change' in df.columns
        assert len(df) > 0

    def test_ths_index(self, fetcher):
        """Test 3: ths_index (sector index OHLCV)."""
        if not fetcher.is_available():
            pytest.skip("Tushare not available")

        df = fetcher._call_api_with_rate_limit("ths_index", ts_code="")

        if df is None or df.empty:
            pytest.skip("ths_index returned no data")

        assert 'ts_code' in df.columns
        assert 'name' in df.columns
        assert len(df) > 0
