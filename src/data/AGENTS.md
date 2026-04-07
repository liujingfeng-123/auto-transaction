# DATA MODULE KNOWLEDGE BASE

**Domain:** Data acquisition, caching, validation, and real-time quotes for A-share market data via AkShare API

## OVERVIEW

Data layer handles market data download, CSV caching, SQLAlchemy persistence, multi-level validation, and real-time quotes with auto-refresh during trading hours.

## WHERE TO LOOK

| Task | Location | Notes |
|------|----------|-------|
| Download stock data | `downloader.py:246` | `download_daily_data()` - retry logic, rate limiting |
| Rate limit implementation | `downloader.py:27` | `_enforce_rate_limit()` - global state, sleep between requests |
| **Get real-time quotes** | `realtime_service.py:154` | `get_realtime_quotes_batch()` - batch fetch with 5s cache |
| **Check trading hours** | `realtime_service.py:68` | `is_trading_hours()` - A-share sessions (9:30-11:30, 13:00-15:00) |
| **Preload all stocks** | `realtime_service.py:320` | `preload_all_stocks()` - heavy init, makes subsequent queries instant |
| **Background scheduler** | `scheduler.py:37` | `MarketDataScheduler` - auto-update during trading hours |
| **Get scheduler instance** | `scheduler.py:261` | `get_scheduler()` - singleton pattern |
| Add stock to pool | `database.py:202` | `add_to_pool()` - StockPool CRUD |
| Query trading calendar | `database.py:476` | `is_trading_day()` - date check against calendar |
| Check cache coverage | `cache.py:218` | `is_cached()` - verify date range exists in CSV |
| Incremental download | `cache.py:359` | `incremental_download()` - only fetch missing dates |
| File locking | `cache.py:122` | `_acquire_file_lock()` - fcntl (Unix) / msvcrt (Windows) |
| Validate OHLC logic | `validator.py:34` | `validate_ohlc()` - high>=low, high>=open/close, all positive |
| Validate volume | `validator.py:116` | `validate_volume()` - non-negative, not NaN |
| Check missing dates | `validator.py:177` | `check_missing_dates()` - uses AkShare trading calendar |
| Detect anomalies | `validator.py:272` | `detect_anomalies()` - 30% threshold for price changes |
| Handle suspensions | `validator.py:343` | `handle_suspension()` - volume=0 detection |
| Quality report | `validator.py:432` | `generate_quality_report()` - score-based assessment |

## CONVENTIONS

### AkShare API Patterns
- **Symbol format**: 6-digit codes without prefix (e.g., "000001", not "sz000001")
- **Price adjustment**: `"qfq"` (forward adjusted, recommended for backtesting), `"hfq"` (backward), `""` (no adjustment)
- **API functions**: `ak.stock_zh_a_hist()` for OHLCV, `ak.stock_zh_a_spot_em()` for real-time quotes
- **Column mapping**: Chinese column names mapped to English (日期→date, 开盘→open, etc.)

### Real-time Data (NEW)
- **Data source**: `ak.stock_zh_a_spot_em()` - returns ALL A-share stocks (~5000+)
- **Cache TTL**: `CACHE_TTL_SECONDS = 5` - 5 second cache
- **First load**: 30-60 seconds (downloads all stocks)
- **Subsequent loads**: Instant if cache valid, otherwise re-fetch
- **Trading hours detection**: 09:30-11:30 (morning), 13:00-15:00 (afternoon)
- **Quote fields**: price, change_pct, change_amount, volume, amount, high, low, open, prev_close, turnover_rate, pe_ratio

### Scheduler Pattern (NEW)
```python
# Get scheduler instance
scheduler = get_scheduler(symbols=["000001", "000002"], interval_seconds=10)

# Set callbacks
scheduler.on_update = lambda quotes: print(f"Updated {len(quotes)} quotes")
scheduler.on_error = lambda e: print(f"Error: {e}")

# Start/Stop
scheduler.start()  # Only updates during trading hours
scheduler.stop()
```

### Rate Limiting
- **Minimum interval**: `MIN_REQUEST_INTERVAL = 3.0` seconds between requests
- **Global state**: `_last_request_time` global variable tracks last request timestamp
- **Implementation**: `_enforce_rate_limit()` checks elapsed time, sleeps if needed, updates timestamp
- **Retry logic**: Exponential backoff [1s, 2s, 4s], max 3 retries with `_download_with_retry()`

### Cache Strategy
- **File location**: `data/{symbol}_daily.csv` for historical data
- **Cache check**: `is_cached(symbol, (start, end))` verifies date range coverage
- **Incremental updates**: `incremental_download()` calculates missing ranges, merges with existing data
- **Thread safety**: File locking with 30s timeout, retry interval 0.1s
- **Cleanup**: `cleanup(days_to_keep=365)` removes old files by modification time
- **Lock files**: Unix uses fcntl, Windows uses `.lock` file with `O_CREAT | O_EXCL`

### Validation Thresholds
- **OHLC constraints**: `high >= low`, `high >= open/close`, `low <= open/close`, all prices > 0
- **Volume**: Non-negative, not NaN, must be numeric
- **Anomaly threshold**: `PRICE_CHANGE_THRESHOLD = 0.30` (30% daily change flags anomaly)
- **Suspension detection**: `volume == 0` AND `open == close == high == low`
- **Price bounds**: `MIN_PRICE = 0.01`, `MAX_PRICE = 9999.99`

### Database Patterns
- **ORM base**: `Base(DeclarativeBase)` for SQLAlchemy models
- **Session management**: `get_session()` context manager with auto-commit on success, rollback on exception
- **Detached objects**: Use `session.expunge(obj)` before returning to prevent lazy-loading issues
- **Composite indexes**: `idx_symbol_date` on StockPool for efficient symbol+date queries
- **Session factory**: Lazy-initialized singleton via `_get_session_factory()`

### Data Quality Scoring
- **Starting score**: 100.0, deductions per validation failure
- **OHLC failure**: -30 points
- **Volume failure**: -20 points
- **Missing dates**: Deduction based on percentage missing (max -20)
- **High suspension rate** (>10%): -10 points
- **Anomalies**: -2 points per anomaly (max -20)
- **Final score**: Rounded to 2 decimal places, capped at 0-100

## Anti-Patterns (THIS MODULE)
- **Bare `except:` in cache.py:203, 209** - catches KeyboardInterrupt during lock release (fix to `except Exception:`)
- **Global mutable state** - `_last_request_time` is module-level global, may cause issues in multi-process environments
- **Hardcoded thresholds** - 30% anomaly threshold may not suit all stocks (should be configurable)
- **Heavy first load** - `get_realtime_quotes_batch()` fetches ALL stocks on first call (30-60s), not suitable for single-symbol queries