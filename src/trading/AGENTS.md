# TRADING MODULE

**Generated:** 2026-04-07

## OVERVIEW

Paper trading engine with A-share specific constraints (T+1, round lots) and SQLite persistence for position tracking.

## WHERE TO LOOK

| Task | Location | Notes |
|------|----------|-------|
| T+1 validation logic | `paper_trader.py:354-358` | Checks `position.first_purchase_date == trade_date` before sell |
| Round lot validation | `paper_trader.py:274-284, 368-378` | Minimum 100 shares, must be multiple of ROUND_LOT_SIZE |
| Fee calculation | `execution.py:34-144` | Slippage (0.1%), commission (0.03%), stamp duty (0.1% sell-only) |
| Position tracking | `paper_trader.py:115-181` | Position dataclass with first_purchase_date for T+1 |
| Database schema | `paper_trader.py:71-108` | PositionModel (current holdings), TransactionModel (trade history) |
| State persistence | `paper_trader.py:496-558` | save_state(), load_state() - SQLite read/write |
| Buy validation | `paper_trader.py:254-322` | Capital check, lot size check, price validation |
| Sell validation | `paper_trader.py:324-404` | T+1 check, share count check, lot size check |
| Execution simulation | `execution.py:151-226` | Full trade execution with slippage and fees |

## CONVENTIONS

### A-SHARE TRADING CONSTRAINTS

- **T+1 Rule**: `position.first_purchase_date == trade_date` raises `TPlusOneError`
  - Tracked via Position dataclass first_purchase_date field
  - Cannot sell shares bought on same day
  - Enforced in sell() method before share validation
  
- **Round Lot Size**: `ROUND_LOT_SIZE = 100` constant
  - All orders must be >= 100 shares (1 lot minimum)
  - All orders must be multiples of 100
  - Validated in both buy() and sell() with same logic

### FEE STRUCTURE (A-SHARE SPECIFIC)

- **Stamp Duty**: 0.1% on SELL only (China A-share regulatory rule)
  - Buy transactions exempt (stamp duty = 0.0)
  - Charged on sell transaction value
  
- **Commission**: 0.03% on both buy and sell transactions
- **Slippage**: 0.1% price impact simulation
  - Buy orders: price increases by slippage (worse execution)
  - Sell orders: price decreases by slippage (worse execution)

### DATABASE PERSISTENCE PATTERN

- **PositionModel**: Stores current holdings with first_purchase_date for T+1 tracking
- **TransactionModel**: Immutable trade history log (date, symbol, action, shares, price)
- **SQLite**: `data/quant.db` with SQLAlchemy ORM and session-per-operation pattern
- **State Recovery**: Trader state auto-loaded on startup, positions recreated from DB
- **Engine Disposal**: Database engine disposed after each operation to release file locks

### EXCEPTION HIERARCHY

- `TPlusOneError`: Same-day sell attempt (inherits from TradingError)
- `InsufficientSharesError`: Attempting to sell more shares than held
- `InsufficientCapitalError`: Capital shortage for buy order
- All exceptions inherit from `TradingError` with structured error context dict