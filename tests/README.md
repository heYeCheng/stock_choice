# Tests Directory Structure

Tests are organized by functionality into the following subdirectories:

## Directory Structure

```
tests/
├── __init__.py              # Package init
├── agent/                   # Agent-related tests
│   ├── test_agent_executor.py
│   ├── test_agent_models_api.py
│   ├── test_agent_orchestrator_sniper_fallback.py
│   ├── test_agent_pipeline.py
│   ├── test_agent_registry.py
│   ├── test_agent_sse_cleanup.py
│   ├── test_ask_command.py
│   └── test_multi_agent.py
├── api/                     # API endpoint tests
│   ├── test_analysis_api_contract.py
│   ├── test_api_app_cors.py
│   ├── test_auth.py
│   ├── test_auth_api.py
│   ├── test_auth_status_setup_state.py
│   ├── test_portfolio_api.py
│   ├── test_system_config_api.py
│   └── test_system_config_service.py
├── data_provider/           # Data fetcher tests
│   ├── test_akshare_realtime_logging.py
│   ├── test_data_fetcher_prefetch_stock_names.py
│   ├── test_data_tools_get_capital_flow.py
│   ├── test_data_tools_get_stock_info.py
│   ├── test_data_tools_portfolio_snapshot.py
│   ├── test_fetcher_logging.py
│   ├── test_longbridge_fetcher.py
│   ├── test_stooq_fallback.py
│   ├── test_tickflow_fetcher.py
│   ├── test_tickflow_market_review_fallback.py
│   ├── test_tushare_fetcher_*.py
│   └── test_yfinance_us_indices.py
├── frontend/                # Web/Desktop frontend tests
│   ├── test_bot_dispatcher_async.py
│   ├── test_desktop_installer_config.py
│   ├── test_discord_platform.py
│   ├── test_feishu_stream.py
│   ├── test_feishu_stream_ordering.py
│   └── test_webui_frontend.py
├── integration/             # Integration and end-to-end tests
│   ├── longbridge_live_smoke.py
│   ├── test_autocomplete_pr0.py
│   ├── test_backtest_*.py
│   ├── test_image_stock_extractor_litellm.py
│   ├── test_market_*.py
│   ├── test_news_*.py
│   ├── test_portfolio_pr2.py
│   ├── test_report_*.py
│   └── test_social_sentiment_service.py
├── pipeline/                # Pipeline tests
│   ├── test_main_schedule_mode.py
│   ├── test_notification*.py
│   └── test_pipeline_*.py
├── sector/                  # Sector analysis tests
│   └── test_tushare_sector.py
├── stock/                   # Stock data and collector tests
│   ├── test_chip_structure_fallback.py
│   ├── test_hk_*.py
│   ├── test_name_to_code_resolver.py
│   ├── test_realtime_*.py
│   ├── test_stock_*.py
│   └── test_us_*.py
└── utils/                   # Utility and helper tests
    ├── litellm_stub.py
    ├── test_anspire_search.py
    ├── test_config_*.py
    ├── test_conversation_manager.py
    ├── test_cwe345_xff_bypass.py
    ├── test_formatters.py
    ├── test_generate_index_from_csv.py
    ├── test_get_latest_data.py
    ├── test_history_news_fallback.py
    ├── test_import_parser.py
    ├── test_llm_*.py
    ├── test_scheduler_background.py
    ├── test_search_*.py
    ├── test_skill_load_warning.py
    ├── test_storage.py
    ├── test_task_*.py
    └── test_trading_calendar.py
```

## Running Tests

### Run all tests
```bash
python -m pytest tests/
```

### Run by category
```bash
# Agent tests
python -m pytest tests/agent/

# API tests
python -m pytest tests/api/

# Data provider tests
python -m pytest tests/data_provider/

# Pipeline tests
python -m pytest tests/pipeline/

# Sector tests
python -m pytest tests/sector/

# Stock tests
python -m pytest tests/stock/

# Integration tests
python -m pytest tests/integration/

# Utils tests
python -m pytest tests/utils/
```

### Run specific test file
```bash
python -m pytest tests/sector/test_tushare_sector.py
```

### Run with coverage
```bash
python -m pytest tests/ --cov=src --cov-report=html
```

## Adding New Tests

When adding new test files, place them in the appropriate directory:

| Test Type | Directory |
|-----------|-----------|
| Agent logic, multi-agent, orchestration | `agent/` |
| API endpoints, auth, CORS | `api/` |
| Data fetchers (Tushare, AKShare, etc.) | `data_provider/` |
| Web UI, Desktop, bots (Feishu, Discord) | `frontend/` |
| End-to-end, backtest, market, reports | `integration/` |
| Pipeline, scheduler, notification | `pipeline/` |
| Sector analysis, sector collectors | `sector/` |
| Stock data, realtime quotes, HK/US stocks | `stock/` |
| Utilities, config, search, helpers | `utils/` |
