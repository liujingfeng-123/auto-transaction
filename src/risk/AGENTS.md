# Risk Management Module

**Generated:** 2026-04-07

## OVERVIEW

Risk control layer with stop-loss, position sizing, and circuit breaker for drawdown protection.

## WHERE TO LOOK

| Task | File | Key Symbol | Notes |
|------|------|------------|-------|
| Add custom stop-loss type | `stop_loss.py` | `StopLossManager.check_stop_loss()` | Extend trigger type logic in lines 228-251 |
| Modify trailing stop formula | `stop_loss.py` | `trailing_stop_price` calculation (line 229) | Formula: `highest_price * (1 - trailing_stop_pct)` |
| Add position sizing method | `position_sizing.py` | New function after line 138 | Must call `apply_round_lot_constraint()` for A-share compliance |
| Change circuit breaker thresholds | `circuit_breaker.py` | `CircuitBreaker.__init__()` (lines 217-235) | Defaults: WARNING 5%, REDUCE 10%, HALT 15% |
| Adjust volatility factor | `position_sizing.py` | `calculate_volatility_adjusted_position()` (lines 76-137) | Formula: `volatility_factor = target_volatility / actual_volatility` |

## CONVENTIONS

### Stop-Loss Formula Patterns

```python
# Fixed stop-loss: triggers when current_price <= entry * (1 - pct)
fixed_stop_price = entry_price * (1 - self.stop_loss_pct)

# Trailing stop-loss: triggers when current_price <= highest * (1 - pct)
trailing_stop_price = self.highest_price * (1 - self.trailing_stop_pct)

# Take-profit: triggers when current_price >= entry * (1 + pct)
take_profit_price = entry_price * (1 + self.take_profit_pct)
```

### Position Sizing Algorithms

- **Equal weight**: `shares = (capital / num_positions) / price` → round down to 100s
- **Volatility adjusted**: `shares = (capital / price) * (target_vol / actual_vol)` → round down to 100s
- **Always apply A-share constraint**: `apply_round_lot_constraint(shares)` returns multiple of 100

### Circuit Breaker Triggers

| Drawdown % | Status | Action |
|------------|--------|--------|
| < 5% | NORMAL | No action |
| 5-10% | WARNING | Log warning |
| 10-15% | REDUCE | Reduce positions by 50% |
| >= 15% | HALT | Close all positions, stop trading |

### Integration Points

- `StopLossManager` pulls defaults from `settings.risk.stop_loss_pct`, `settings.risk.take_profit_pct`
- `CircuitBreaker.reset()` required before resuming trading after HALT
- All position sizing functions return `int` (rounded shares), not `float`

### Float Comparison

Use `_float_ge()` and `_float_le()` helpers (lines 35-42) for epsilon-tolerant comparisons, avoiding direct `==` on float prices.