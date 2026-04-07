# STRATEGIES MODULE

**Generated:** 2026-04-07  
**Stack:** Backtrader Strategy Framework / Signal Enum System

## OVERVIEW

Trading strategy implementations with Backtrader integration, abstract base class pattern, and signal generation framework with priority-based conflict resolution.

## STRUCTURE

```
strategies/
├── base.py          # Abstract BaseStrategy (generate_signal, get_position_size, next)
├── dual_ma.py       # Dual Moving Average crossover strategy
├── bollinger.py     # Bollinger Bands mean-reversion strategy
├── grid.py          # Grid trading strategy with level tracking
├── signal.py        # Signal enum, SignalGenerator, merge/deduplication logic
└── __init__.py      # Module exports (BaseStrategy, Signal, SignalGenerator, etc.)
```

## WHERE TO LOOK

| Task | Location | Notes |
|------|----------|-------|
| Add new strategy | Extend `BaseStrategy` in new file | Implement `generate_signal()` and `get_position_size()` |
| Change signal values | `signal.py:36-63` | Signal IntEnum: STOP_LOSS=-2, SELL=-1, HOLD=0, BUY=1, TAKE_PROFIT=2 |
| Signal priority/conflict | `signal.py:74-132` | STOP_LOSS(100) > TAKE_PROFIT(90) > SELL(70) > BUY(50) > HOLD(10) |
| MA crossover logic | `dual_ma.py:134-184` | CrossOver indicator, golden/death cross detection |
| Bollinger Bands logic | `bollinger.py:87-141` | Price vs upper/lower bands comparison |
| Grid level tracking | `grid.py:170-194` | `_get_current_grid_position()`, crossing detection |
| Position sizing | Strategy-specific `get_position_size()` | 10% capital allocation (dual_ma), fixed per level (grid) |
| Backtrader indicators | Strategy `__init__()` | Use `bt.indicators.SMA`, `bt.indicators.CrossOver`, etc. |

## CONVENTIONS

### Strategy Implementation Pattern
```python
class MyStrategy(BaseStrategy):
    params = (('name', 'MyStrategy'), ('custom_param', 10))
    
    def __init__(self):
        super().__init__()  # Or bypass for Backtrader compatibility
        self.indicator = bt.indicators.SMA(self.data.close, period=self.p.custom_param)
    
    def generate_signal(self) -> Optional[int]:
        # Return Signal.BUY (1), Signal.SELL (-1), Signal.HOLD (0), or None
        if self.indicator[0] > threshold:
            return Signal.BUY
        return Signal.HOLD
    
    def get_position_size(self, signal: int) -> int:
        if signal == Signal.BUY:
            return int(self.broker.get_cash() * 0.10 / self.data.close[0])
        return 0
```

### Signal System
- **Signal enum** (IntEnum): Compatible with integer comparisons (`Signal.BUY == 1`)
- **SignalGenerator**: Collects signals from multiple sources, resolves conflicts by priority
- **merge_signals()**: Returns highest priority signal from a list

### Backtrader Integration
- Strategies inherit `bt.Strategy` via `BaseStrategy`
- Use `bt.indicators.*` for technical indicators
- Callbacks: `notify_order()`, `notify_trade()`, `start()`, `stop()`
- Access data: `self.data.close[0]` (current), `self.data.close[-1]` (previous)

## ANTI-PATTERNS

| Issue | Location | Fix |
|-------|----------|-----|
| Bypassing BaseStrategy.__init__() | `dual_ma.py:84`, `grid.py:99` | Workaround for Backtrader's `_trades` being dict internally; consider refactoring BaseStrategy to not expect list |
| Duplicate notify_* methods | `dual_ma.py:250-299`, `grid.py:353-398` | Should inherit from BaseStrategy properly instead of reimplementing callbacks |
| Hardcoded 10% position sizing | `dual_ma.py:225`, `bollinger.py:180` | Should use `self.settings.strategy.position_pct` or params |
| Bare `except Exception` in position sizing | `bollinger.py:197` | Log and return 0 is acceptable, but could be more specific |