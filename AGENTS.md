# PROJECT KNOWLEDGE BASE

**Generated:** 2026-04-07
**Commit:** main branch
**Stack:** Python 3.9+ / Backtrader / Streamlit / AkShare / SQLAlchemy

## OVERVIEW

A股量化交易模拟系统 - A-share quantitative trading system for learning strategies. Paper trading with T+1 constraints, SQLite persistence, Streamlit web UI, real-time market data support.

## STRUCTURE

```
auto-transaction/
├── app.py              # Streamlit entry point (streamlit run app.py)
├── config/             # Pydantic settings (singleton pattern)
├── data/               # SQLite DB + CSV cache
├── src/
│   ├── strategies/     # Trading strategies (BaseStrategy + impls)
│   ├── risk/           # Stop-loss, position sizing, circuit breaker
│   ├── trading/        # PaperTrader engine (T+1, round lot constraints)
│   ├── screening/      # Stock filtering, technical indicators, ranking
│   ├── data/           # Data downloader, database, cache, validator, realtime
│   ├── performance/    # Metrics calculation, backtest reports
│   └── ui/             # Streamlit pages (home, positions, signals, etc.)
│   └── utils/          # Logger, exceptions
├── tests/              # pytest suite (21 files, conftest.py fixtures)
└── requirements.txt    # Dependencies
```

## WHERE TO LOOK

| Task | Location | Notes |
|------|----------|-------|
| Add trading strategy | `src/strategies/` | Extend BaseStrategy, implement generate_signal() |
| Modify risk parameters | `config/settings.py` | Pydantic validation, APP_ prefix env vars |
| Paper trading logic | `src/trading/paper_trader.py` | T+1 constraint, 100-share lot size |
| Stop-loss/trailing stop | `src/risk/stop_loss.py` | StopLossManager class |
| Stock screening | `src/screening/initial_filter.py` | Multi-factor filtering |
| Technical indicators | `src/screening/technical_indicators.py` | RSI, MACD, Bollinger, etc. |
| Data download | `src/data/downloader.py` | AkShare API, rate limiting |
| **Real-time quotes** | `src/data/realtime_service.py` | AkShare real-time API, 5s cache |
| **Trading scheduler** | `src/data/scheduler.py` | Auto-update during trading hours |
| UI pages | `src/ui/pages/` | 5 Streamlit pages (home, positions, signals, performance, config) |
| Test fixtures | `tests/conftest.py` | Mock AkShare, temp DB, sample configs |

## CODE MAP

| Symbol | Type | Location | Role |
|--------|------|----------|------|
| `BaseStrategy` | Class | `src/strategies/base.py:17` | Abstract strategy base (generate_signal, get_position_size) |
| `PaperTrader` | Class | `src/trading/paper_trader.py:187` | Simulated trading engine with T+1 |
| `Settings` | Class | `config/settings.py:190` | Pydantic singleton configuration |
| `StopLossManager` | Class | `src/risk/stop_loss.py:65` | Fixed/trailing stop-loss management |
| `get_settings()` | Function | `config/settings.py:261` | Singleton config accessor |
| `rank_stocks()` | Function | `src/screening/ranking.py:177` | Multi-factor stock ranking |
| `get_realtime_quotes_batch()` | Function | `src/data/realtime_service.py:154` | Batch real-time quotes with cache |
| `is_trading_hours()` | Function | `src/data/realtime_service.py:68` | Check A-share trading hours |
| `MarketDataScheduler` | Class | `src/data/scheduler.py:37` | Background data update scheduler |

## CONVENTIONS

- **PEP 8** coding standards, type hints throughout
- **Pydantic Settings** for config with `APP_` prefix env vars (`APP_STRATEGY__DUAL_MA__FAST_PERIOD=15`)
- **Singleton pattern** for settings (`get_settings()` returns cached instance)
- **A-share constraints**: 100-share minimum lot, T+1 rule enforced
- **Chinese/English bilingual** docstrings and comments
- **pytest markers**: `@pytest.mark.slow`, `@pytest.mark.integration`, `@pytest.mark.unit`, `@pytest.mark.smoke`
- **Real-time data**: Auto-refresh during trading hours (9:30-11:30, 13:00-15:00), 10s interval

## ANTI-PATTERNS (THIS PROJECT)

- **Bare `except:`** in `src/screening/initial_filter.py:163` - catches KeyboardInterrupt (fix to `except Exception:`)
- **DeprecationWarning filter** in pytest.ini may hide breaking changes
- **No CI/CD** - no GitHub Actions, Makefile, or automated testing pipeline
- **No package build** - missing pyproject.toml/setup.py (run directly, not pip-installable)

## COMMANDS

```bash
pip install -r requirements.txt    # Install dependencies
streamlit run app.py                # Launch web UI (auto-refresh during trading hours)
pytest tests/                       # Run all tests
pytest tests/ -m smoke              # Run smoke tests only
pytest tests/ --cov=src             # Run with coverage
```

## NOTES

- Database persists at `data/quant.db` - trader state auto-loaded on startup
- Environment config: copy `.env.example` to `.env` and set `APP_*` variables
- Coverage reports generated to `htmlcov/` directory
- Verification scripts (`tests/verify_*.py`) are manual check tools, not pytest tests
- **Real-time data**: First load takes 30-60s (downloads all A-share stocks), subsequent loads use 5s cache
- **Auto-refresh**: Only active during trading hours; toggle via checkbox in UI