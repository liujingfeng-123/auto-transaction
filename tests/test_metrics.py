"""
Tests for performance metrics calculation module.
"""

import pytest
import numpy as np
import pandas as pd
from src.performance.metrics import (
    calculate_total_return,
    calculate_annualized_return,
    calculate_max_drawdown,
    calculate_sharpe_ratio,
    calculate_sortino_ratio,
    calculate_calmar_ratio,
    calculate_win_rate,
    calculate_profit_factor,
    calculate_all_metrics,
)


# =============================================================================
# Test: calculate_total_return
# =============================================================================

class TestCalculateTotalReturn:
    def test_positive_return(self):
        """Test positive return calculation."""
        result = calculate_total_return(1000, 1100)
        assert result == 0.10  # 10% return
    
    def test_negative_return(self):
        """Test negative return calculation."""
        result = calculate_total_return(1000, 900)
        assert result == -0.10  # -10% return
    
    def test_zero_return(self):
        """Test zero return calculation."""
        result = calculate_total_return(1000, 1000)
        assert result == 0.0
    
    def test_large_return(self):
        """Test large positive return."""
        result = calculate_total_return(1000, 2000)
        assert result == 1.0  # 100% return
    
    def test_invalid_initial_value_zero(self):
        """Test that zero initial value raises error."""
        with pytest.raises(ValueError, match="initial_value must be positive"):
            calculate_total_return(0, 1000)
    
    def test_invalid_initial_value_negative(self):
        """Test that negative initial value raises error."""
        with pytest.raises(ValueError, match="initial_value must be positive"):
            calculate_total_return(-100, 1000)


# =============================================================================
# Test: calculate_annualized_return
# =============================================================================

class TestCalculateAnnualizedReturn:
    def test_one_year_return(self):
        """Test annualized return for exactly one year (252 days)."""
        result = calculate_annualized_return(0.10, 252)
        assert result == pytest.approx(0.10, rel=0.01)  # ~10%
    
    def test_half_year_return(self):
        """Test annualized return for half year."""
        # 10% in 126 days should compound to ~21% annually
        result = calculate_annualized_return(0.10, 126)
        expected = (1 + 0.10) ** (252 / 126) - 1
        assert result == pytest.approx(expected, rel=0.01)
    
    def test_negative_return(self):
        """Test annualized negative return."""
        result = calculate_annualized_return(-0.10, 252)
        assert result == pytest.approx(-0.10, rel=0.01)
    
    def test_invalid_days_zero(self):
        """Test that zero days raises error."""
        with pytest.raises(ValueError, match="days must be positive"):
            calculate_annualized_return(0.10, 0)
    
    def test_invalid_days_negative(self):
        """Test that negative days raises error."""
        with pytest.raises(ValueError, match="days must be positive"):
            calculate_annualized_return(0.10, -10)


# =============================================================================
# Test: calculate_max_drawdown
# =============================================================================

class TestCalculateMaxDrawdown:
    def test_no_drawdown(self):
        """Test with continuously increasing values."""
        values = [100.0, 110.0, 120.0, 130.0, 140.0]
        result = calculate_max_drawdown(values)
        assert result == 0.0
    
    def test_simple_drawdown(self):
        """Test with simple drawdown scenario."""
        values = [100.0, 110.0, 120.0, 110.0, 100.0]
        result = calculate_max_drawdown(values)
        expected = (120 - 100) / 120  # 16.67%
        assert result == pytest.approx(expected, rel=0.01)
    
    def test_multiple_drawdowns(self):
        """Test with multiple drawdowns, should return maximum."""
        values = [100.0, 110.0, 100.0, 120.0, 110.0, 90.0]
        # Peak at 110, trough at 100: DD = 9.09%
        # Peak at 120, trough at 90: DD = 25%
        result = calculate_max_drawdown(values)
        assert result == pytest.approx(0.25, rel=0.01)
    
    def test_drawdown_with_pandas_series(self):
        """Test with pandas Series input."""
        values = pd.Series([100.0, 110.0, 120.0, 110.0, 100.0])
        result = calculate_max_drawdown(values)
        expected = (120 - 100) / 120
        assert result == pytest.approx(expected, rel=0.01)
    
    def test_invalid_empty(self):
        """Test that empty values raises error."""
        with pytest.raises(ValueError, match="values must have at least 2 elements"):
            calculate_max_drawdown([])  # type: ignore
    
    def test_invalid_single_element(self):
        """Test that single element raises error."""
        with pytest.raises(ValueError, match="values must have at least 2 elements"):
            calculate_max_drawdown([100.0])  # type: ignore
    
    def test_invalid_negative_values(self):
        """Test that negative values raise error."""
        with pytest.raises(ValueError, match="all values must be positive"):
            calculate_max_drawdown([100.0, -50.0, 80.0])



# =============================================================================
# Test: calculate_sharpe_ratio
# =============================================================================

class TestCalculateSharpeRatio:
    def test_positive_sharpe(self):
        """Test with positive excess returns."""
        returns = [0.01, 0.015, 0.012, 0.008, 0.011]  # ~1% daily
        result = calculate_sharpe_ratio(returns, risk_free_rate=0.02)
        # Should be positive and reasonable
        assert result > 0
    
    def test_zero_sharpe(self):
        """Test with constant returns equal to risk-free rate."""
        rf_daily = 0.02 / 252
        returns = [rf_daily, rf_daily, rf_daily, rf_daily, rf_daily]
        result = calculate_sharpe_ratio(returns, risk_free_rate=0.02)
        assert result == 0.0
    
    def test_negative_sharpe(self):
        """Test with returns below risk-free rate."""
        returns = [-0.01, -0.015, -0.012, -0.008, -0.011]
        result = calculate_sharpe_ratio(returns, risk_free_rate=0.02)
        assert result < 0
    
    def test_with_pandas_series(self):
        """Test with pandas Series input."""
        returns = pd.Series([0.01, 0.015, 0.012, 0.008, 0.011])
        result = calculate_sharpe_ratio(returns, risk_free_rate=0.02)
        assert result > 0
    
    def test_invalid_empty(self):
        """Test that empty returns raises error."""
        with pytest.raises(ValueError, match="returns must have at least 2 elements"):
            calculate_sharpe_ratio([])  # type: ignore
    
    def test_invalid_single_element(self):
        """Test that single element raises error."""
        with pytest.raises(ValueError, match="returns must have at least 2 elements"):
            calculate_sharpe_ratio([0.01])  # type: ignore


# =============================================================================
# Test: calculate_sortino_ratio
# =============================================================================

class TestCalculateSortinoRatio:
    def test_positive_sortino(self):
        """Test with positive excess returns."""
        returns = [0.01, 0.015, 0.012, 0.008, 0.011]
        result = calculate_sortino_ratio(returns, risk_free_rate=0.02)
        # Should be positive with no downside
        assert result >= 0
    
    def test_with_downside_volatility(self):
        """Test with mixed returns (some negative)."""
        returns = [0.02, -0.01, 0.015, -0.005, 0.01]
        result = calculate_sortino_ratio(returns, risk_free_rate=0.02)
        # Should handle downside properly
        assert isinstance(result, float)
    
    def test_all_positive_no_downside(self):
        """Test with all positive returns (no downside deviation)."""
        returns = [0.01, 0.02, 0.015, 0.018, 0.012]
        result = calculate_sortino_ratio(returns, risk_free_rate=0.02)
        # No downside returns, should return 0
        assert result == 0.0
    
    def test_with_pandas_series(self):
        """Test with pandas Series input."""
        returns = pd.Series([0.01, -0.01, 0.015, -0.005, 0.01])
        result = calculate_sortino_ratio(returns, risk_free_rate=0.02)
        assert isinstance(result, float)
    
    def test_invalid_empty(self):
        """Test that empty returns raises error."""
        with pytest.raises(ValueError, match="returns must have at least 2 elements"):
            calculate_sortino_ratio([])  # type: ignore
    
    def test_invalid_single_element(self):
        """Test that single element raises error."""
        with pytest.raises(ValueError, match="returns must have at least 2 elements"):
            calculate_sortino_ratio([0.01])  # type: ignore


# =============================================================================
# Test: calculate_calmar_ratio
# =============================================================================

class TestCalculateCalmarRatio:
    def test_positive_calmar(self):
        """Test with positive return and drawdown."""
        result = calculate_calmar_ratio(0.20, 0.10)
        assert result == 2.0
    
    def test_zero_drawdown(self):
        """Test with zero drawdown."""
        result = calculate_calmar_ratio(0.20, 0.0)
        assert result == 0.0
    
    def test_negative_return(self):
        """Test with negative return."""
        result = calculate_calmar_ratio(-0.10, 0.10)
        assert result == -1.0
    
    def test_high_calmar(self):
        """Test with high Calmar ratio."""
        result = calculate_calmar_ratio(0.30, 0.05)
        assert result == pytest.approx(6.0, rel=0.01)


# =============================================================================
# Test: calculate_win_rate
# =============================================================================

class TestCalculateWinRate:
    def test_all_winning(self):
        """Test with all winning trades."""
        trades = [{'pnl': 100.0}, {'pnl': 200.0}, {'pnl': 50.0}]
        result = calculate_win_rate(trades)
        assert result == 1.0
    
    def test_all_losing(self):
        """Test with all losing trades."""
        trades = [{'pnl': -100.0}, {'pnl': -200.0}, {'pnl': -50.0}]
        result = calculate_win_rate(trades)
        assert result == 0.0
    
    def test_mixed_trades(self):
        """Test with mixed winning and losing trades."""
        trades = [{'pnl': 100.0}, {'pnl': -50.0}, {'pnl': 200.0}, {'pnl': -100.0}]
        result = calculate_win_rate(trades)
        assert result == 0.5  # 2 out of 4
    
    def test_zeros_not_counted_as_wins(self):
        """Test that zero PnL is not counted as winning."""
        trades = [{'pnl': 100.0}, {'pnl': 0.0}, {'pnl': -50.0}]
        result = calculate_win_rate(trades)
        assert result == pytest.approx(1/3, rel=0.01)
    
    def test_invalid_empty(self):
        """Test that empty trades list raises error."""
        with pytest.raises(ValueError, match="trades list cannot be empty"):
            calculate_win_rate([])  # type: ignore


# =============================================================================
# Test: calculate_profit_factor
# =============================================================================

class TestCalculateProfitFactor:
    def test_profit_factor_greater_than_one(self):
        """Test with profitable strategy."""
        trades = [{'pnl': 200.0}, {'pnl': 300.0}, {'pnl': -100.0}]
        result = calculate_profit_factor(trades)
        # (200 + 300) / 100 = 5.0
        assert result == 5.0
    
    def test_profit_factor_less_than_one(self):
        """Test with losing strategy."""
        trades = [{'pnl': 100.0}, {'pnl': -200.0}, {'pnl': -300.0}]
        result = calculate_profit_factor(trades)
        # 100 / 500 = 0.2
        assert result == 0.2
    
    def test_profit_factor_exactly_one(self):
        """Test with break-even strategy."""
        trades = [{'pnl': 200.0}, {'pnl': -200.0}]
        result = calculate_profit_factor(trades)
        assert result == 1.0
    
    def test_no_losses(self):
        """Test with no losing trades."""
        trades = [{'pnl': 100.0}, {'pnl': 200.0}, {'pnl': 300.0}]
        result = calculate_profit_factor(trades)
        assert result == float('inf')
    
    def test_no_wins(self):
        """Test with no winning trades."""
        trades = [{'pnl': -100.0}, {'pnl': -200.0}, {'pnl': -300.0}]
        result = calculate_profit_factor(trades)
        assert result == 0.0
    
    def test_invalid_empty(self):
        """Test that empty trades list raises error."""
        with pytest.raises(ValueError, match="trades list cannot be empty"):
            calculate_profit_factor([])  # type: ignore


# =============================================================================
# Test: calculate_all_metrics
# =============================================================================

class TestCalculateAllMetrics:
    def test_complete_metrics(self):
        """Test calculating all metrics at once."""
        portfolio_values = [1000.0, 1050.0, 1100.0, 1080.0, 1150.0, 1200.0]
        trades = [
            {'pnl': 50.0}, {'pnl': 30.0}, {'pnl': -20.0},
            {'pnl': 70.0}, {'pnl': -10.0}
        ]
        
        result = calculate_all_metrics(portfolio_values, trades)
        
        assert 'total_return' in result
        assert 'annualized_return' in result
        assert 'max_drawdown' in result
        assert 'sharpe_ratio' in result
        assert 'sortino_ratio' in result
        assert 'calmar_ratio' in result
        assert 'win_rate' in result
        assert 'profit_factor' in result
        
        assert result['total_return'] == pytest.approx(0.20, rel=0.01)
        assert result['win_rate'] == pytest.approx(0.6, rel=0.01)  # 3/5
    
    def test_with_pandas_series(self):
        """Test with pandas Series for portfolio values."""
        portfolio_values = pd.Series([1000.0, 1050.0, 1100.0, 1080.0, 1150.0, 1200.0])
        trades = [{'pnl': 50.0}, {'pnl': 30.0}, {'pnl': -20.0}]
        
        result = calculate_all_metrics(portfolio_values, trades)
        
        assert result['total_return'] == pytest.approx(0.20, rel=0.01)
    
    def test_invalid_empty_portfolio(self):
        """Test that empty portfolio values raises error."""
        trades = [{'pnl': 50.0}]
        with pytest.raises(ValueError, match="portfolio_values must have at least 2 elements"):
            calculate_all_metrics([], trades)  # type: ignore
    
    def test_invalid_empty_trades(self):
        """Test that empty trades list raises error."""
        portfolio_values = [1000.0, 1100.0, 1200.0]
        with pytest.raises(ValueError, match="trades list cannot be empty"):
            calculate_all_metrics(portfolio_values, [])


# =============================================================================
# Test: calculate_profit_factor
# =============================================================================

class TestCalculateProfitFactor:
    def test_profit_factor_greater_than_one(self):
        """Test with profitable strategy."""
        trades = [{'pnl': 200.0}, {'pnl': 300.0}, {'pnl': -100.0}]
        result = calculate_profit_factor(trades)
        # (200 + 300) / 100 = 5.0
        assert result == 5.0
    
    def test_profit_factor_less_than_one(self):
        """Test with losing strategy."""
        trades = [{'pnl': 100.0}, {'pnl': -200.0}, {'pnl': -300.0}]
        result = calculate_profit_factor(trades)
        # 100 / 500 = 0.2
        assert result == 0.2
    
    def test_profit_factor_exactly_one(self):
        """Test with break-even strategy."""
        trades = [{'pnl': 200.0}, {'pnl': -200.0}]
        result = calculate_profit_factor(trades)
        assert result == 1.0
    
    def test_no_losses(self):
        """Test with no losing trades."""
        trades = [{'pnl': 100.0}, {'pnl': 200.0}, {'pnl': 300.0}]
        result = calculate_profit_factor(trades)
        assert result == float('inf')
    
    def test_no_wins(self):
        """Test with no winning trades."""
        trades = [{'pnl': -100.0}, {'pnl': -200.0}, {'pnl': -300.0}]
        result = calculate_profit_factor(trades)
        assert result == 0.0
    
    def test_invalid_empty(self):
        """Test that empty trades list raises error."""
        with pytest.raises(ValueError, match="trades list cannot be empty"):
            calculate_profit_factor([])  # type: ignore


# =============================================================================
# Test: calculate_all_metrics
# =============================================================================

class TestCalculateAllMetrics:
    def test_complete_metrics(self):
        """Test calculating all metrics at once."""
        portfolio_values = [1000.0, 1050.0, 1100.0, 1080.0, 1150.0, 1200.0]
        trades = [
            {'pnl': 50.0}, {'pnl': 30.0}, {'pnl': -20.0},
            {'pnl': 70.0}, {'pnl': -10.0}
        ]
        
        result = calculate_all_metrics(portfolio_values, trades)
        
        assert 'total_return' in result
        assert 'annualized_return' in result
        assert 'max_drawdown' in result
        assert 'sharpe_ratio' in result
        assert 'sortino_ratio' in result
        assert 'calmar_ratio' in result
        assert 'win_rate' in result
        assert 'profit_factor' in result
        
        assert result['total_return'] == pytest.approx(0.20, rel=0.01)
        assert result['win_rate'] == pytest.approx(0.6, rel=0.01)  # 3/5
    
    def test_with_pandas_series(self):
        """Test with pandas Series for portfolio values."""
        portfolio_values = pd.Series([1000.0, 1050.0, 1100.0, 1080.0, 1150.0, 1200.0])
        trades = [{'pnl': 50.0}, {'pnl': 30.0}, {'pnl': -20.0}]
        
        result = calculate_all_metrics(portfolio_values, trades)
        
        assert result['total_return'] == pytest.approx(0.20, rel=0.01)
    
    def test_invalid_empty_portfolio(self):
        """Test that empty portfolio values raises error."""
        trades = [{'pnl': 50.0}]
        with pytest.raises(ValueError, match="portfolio_values must have at least 2 elements"):
            calculate_all_metrics([], trades)  # type: ignore
    
    def test_invalid_empty_trades(self):
        """Test that empty trades list raises error."""
        portfolio_values = [1000.0, 1100.0, 1200.0]
        with pytest.raises(ValueError, match="trades list cannot be empty"):
            calculate_all_metrics(portfolio_values, [])


# =============================================================================
# Test: calculate_profit_factor
# =============================================================================

class TestCalculateProfitFactor:
    def test_profit_factor_greater_than_one(self):
        """Test with profitable strategy."""
        trades = [{'pnl': 200.0}, {'pnl': 300.0}, {'pnl': -100.0}]
        result = calculate_profit_factor(trades)
        # (200 + 300) / 100 = 5.0
        assert result == 5.0
    
    def test_profit_factor_less_than_one(self):
        """Test with losing strategy."""
        trades = [{'pnl': 100.0}, {'pnl': -200.0}, {'pnl': -300.0}]
        result = calculate_profit_factor(trades)
        # 100 / 500 = 0.2
        assert result == 0.2
    
    def test_profit_factor_exactly_one(self):
        """Test with break-even strategy."""
        trades = [{'pnl': 200.0}, {'pnl': -200.0}]
        result = calculate_profit_factor(trades)
        assert result == 1.0
    
    def test_no_losses(self):
        """Test with no losing trades."""
        trades = [{'pnl': 100.0}, {'pnl': 200.0}, {'pnl': 300.0}]
        result = calculate_profit_factor(trades)
        assert result == float('inf')
    
    def test_no_wins(self):
        """Test with no winning trades."""
        trades = [{'pnl': -100.0}, {'pnl': -200.0}, {'pnl': -300.0}]
        result = calculate_profit_factor(trades)
        assert result == 0.0
    
    def test_invalid_empty(self):
        """Test that empty trades list raises error."""
        with pytest.raises(ValueError, match="trades list cannot be empty"):
            calculate_profit_factor([])  # type: ignore


# =============================================================================
# Test: calculate_all_metrics
# =============================================================================

class TestCalculateAllMetrics:
    def test_complete_metrics(self):
        """Test calculating all metrics at once."""
        portfolio_values = [1000.0, 1050.0, 1100.0, 1080.0, 1150.0, 1200.0]
        trades = [
            {'pnl': 50.0}, {'pnl': 30.0}, {'pnl': -20.0},
            {'pnl': 70.0}, {'pnl': -10.0}
        ]
        
        result = calculate_all_metrics(portfolio_values, trades)
        
        assert 'total_return' in result
        assert 'annualized_return' in result
        assert 'max_drawdown' in result
        assert 'sharpe_ratio' in result
        assert 'sortino_ratio' in result
        assert 'calmar_ratio' in result
        assert 'win_rate' in result
        assert 'profit_factor' in result
        
        assert result['total_return'] == pytest.approx(0.20, rel=0.01)
        assert result['win_rate'] == pytest.approx(0.6, rel=0.01)  # 3/5
    
    def test_with_pandas_series(self):
        """Test with pandas Series for portfolio values."""
        portfolio_values = pd.Series([1000.0, 1050.0, 1100.0, 1080.0, 1150.0, 1200.0])
        trades = [{'pnl': 50.0}, {'pnl': 30.0}, {'pnl': -20.0}]
        
        result = calculate_all_metrics(portfolio_values, trades)
        
        assert result['total_return'] == pytest.approx(0.20, rel=0.01)
    
    def test_invalid_empty_portfolio(self):
        """Test that empty portfolio values raises error."""
        trades = [{'pnl': 50.0}]
        with pytest.raises(ValueError, match="portfolio_values must have at least 2 elements"):
            calculate_all_metrics([], trades)  # type: ignore
    
    def test_invalid_empty_trades(self):
        """Test that empty trades list raises error."""
        portfolio_values = [1000.0, 1100.0, 1200.0]
        with pytest.raises(ValueError, match="trades list cannot be empty"):
            calculate_all_metrics(portfolio_values, [])


# =============================================================================
# Test: calculate_profit_factor
# =============================================================================

class TestCalculateProfitFactor:
    def test_profit_factor_greater_than_one(self):
        """Test with profitable strategy."""
        trades = [{'pnl': 200.0}, {'pnl': 300.0}, {'pnl': -100.0}]
        result = calculate_profit_factor(trades)
        # (200 + 300) / 100 = 5.0
        assert result == 5.0
    
    def test_profit_factor_less_than_one(self):
        """Test with losing strategy."""
        trades = [{'pnl': 100.0}, {'pnl': -200.0}, {'pnl': -300.0}]
        result = calculate_profit_factor(trades)
        # 100 / 500 = 0.2
        assert result == 0.2
    
    def test_profit_factor_exactly_one(self):
        """Test with break-even strategy."""
        trades = [{'pnl': 200.0}, {'pnl': -200.0}]
        result = calculate_profit_factor(trades)
        assert result == 1.0
    
    def test_no_losses(self):
        """Test with no losing trades."""
        trades = [{'pnl': 100.0}, {'pnl': 200.0}, {'pnl': 300.0}]
        result = calculate_profit_factor(trades)
        assert result == float('inf')
    
    def test_no_wins(self):
        """Test with no winning trades."""
        trades = [{'pnl': -100.0}, {'pnl': -200.0}, {'pnl': -300.0}]
        result = calculate_profit_factor(trades)
        assert result == 0.0
    
    def test_invalid_empty(self):
        """Test that empty trades list raises error."""
        with pytest.raises(ValueError, match="trades list cannot be empty"):
            calculate_profit_factor([])  # type: ignore


# =============================================================================
# Test: calculate_all_metrics
# =============================================================================

class TestCalculateAllMetrics:
    def test_complete_metrics(self):
        """Test calculating all metrics at once."""
        portfolio_values = [1000.0, 1050.0, 1100.0, 1080.0, 1150.0, 1200.0]
        trades = [
            {'pnl': 50.0}, {'pnl': 30.0}, {'pnl': -20.0},
            {'pnl': 70.0}, {'pnl': -10.0}
        ]
        
        result = calculate_all_metrics(portfolio_values, trades)
        
        assert 'total_return' in result
        assert 'annualized_return' in result
        assert 'max_drawdown' in result
        assert 'sharpe_ratio' in result
        assert 'sortino_ratio' in result
        assert 'calmar_ratio' in result
        assert 'win_rate' in result
        assert 'profit_factor' in result
        
        assert result['total_return'] == pytest.approx(0.20, rel=0.01)
        assert result['win_rate'] == pytest.approx(0.6, rel=0.01)  # 3/5
    
    def test_with_pandas_series(self):
        """Test with pandas Series for portfolio values."""
        portfolio_values = pd.Series([1000.0, 1050.0, 1100.0, 1080.0, 1150.0, 1200.0])
        trades = [{'pnl': 50.0}, {'pnl': 30.0}, {'pnl': -20.0}]
        
        result = calculate_all_metrics(portfolio_values, trades)
        
        assert result['total_return'] == pytest.approx(0.20, rel=0.01)
    
    def test_invalid_empty_portfolio(self):
        """Test that empty portfolio values raises error."""
        trades = [{'pnl': 50.0}]
        with pytest.raises(ValueError, match="portfolio_values must have at least 2 elements"):
            calculate_all_metrics([], trades)  # type: ignore
    
    def test_invalid_empty_trades(self):
        """Test that empty trades list raises error."""
        portfolio_values = [1000.0, 1100.0, 1200.0]
        with pytest.raises(ValueError, match="trades list cannot be empty"):
            calculate_all_metrics(portfolio_values, [])


# =============================================================================
# Test: calculate_profit_factor
# =============================================================================

class TestCalculateProfitFactor:
    def test_profit_factor_greater_than_one(self):
        """Test with profitable strategy."""
        trades = [{'pnl': 200.0}, {'pnl': 300.0}, {'pnl': -100.0}]
        result = calculate_profit_factor(trades)
        # (200 + 300) / 100 = 5.0
        assert result == 5.0
    
    def test_profit_factor_less_than_one(self):
        """Test with losing strategy."""
        trades = [{'pnl': 100.0}, {'pnl': -200.0}, {'pnl': -300.0}]
        result = calculate_profit_factor(trades)
        # 100 / 500 = 0.2
        assert result == 0.2
    
    def test_profit_factor_exactly_one(self):
        """Test with break-even strategy."""
        trades = [{'pnl': 200.0}, {'pnl': -200.0}]
        result = calculate_profit_factor(trades)
        assert result == 1.0
    
    def test_no_losses(self):
        """Test with no losing trades."""
        trades = [{'pnl': 100.0}, {'pnl': 200.0}, {'pnl': 300.0}]
        result = calculate_profit_factor(trades)
        assert result == float('inf')
    
    def test_no_wins(self):
        """Test with no winning trades."""
        trades = [{'pnl': -100.0}, {'pnl': -200.0}, {'pnl': -300.0}]
        result = calculate_profit_factor(trades)
        assert result == 0.0
    
    def test_invalid_empty(self):
        """Test that empty trades list raises error."""
        with pytest.raises(ValueError, match="trades list cannot be empty"):
            calculate_profit_factor([])  # type: ignore


# =============================================================================
# Test: calculate_all_metrics
# =============================================================================

class TestCalculateAllMetrics:
    def test_complete_metrics(self):
        """Test calculating all metrics at once."""
        portfolio_values = [1000.0, 1050.0, 1100.0, 1080.0, 1150.0, 1200.0]
        trades = [
            {'pnl': 50.0}, {'pnl': 30.0}, {'pnl': -20.0},
            {'pnl': 70.0}, {'pnl': -10.0}
        ]
        
        result = calculate_all_metrics(portfolio_values, trades)
        
        assert 'total_return' in result
        assert 'annualized_return' in result
        assert 'max_drawdown' in result
        assert 'sharpe_ratio' in result
        assert 'sortino_ratio' in result
        assert 'calmar_ratio' in result
        assert 'win_rate' in result
        assert 'profit_factor' in result
        
        assert result['total_return'] == pytest.approx(0.20, rel=0.01)
        assert result['win_rate'] == pytest.approx(0.6, rel=0.01)  # 3/5
    
    def test_with_pandas_series(self):
        """Test with pandas Series for portfolio values."""
        portfolio_values = pd.Series([1000.0, 1050.0, 1100.0, 1080.0, 1150.0, 1200.0])
        trades = [{'pnl': 50.0}, {'pnl': 30.0}, {'pnl': -20.0}]
        
        result = calculate_all_metrics(portfolio_values, trades)
        
        assert result['total_return'] == pytest.approx(0.20, rel=0.01)
    
    def test_invalid_empty_portfolio(self):
        """Test that empty portfolio values raises error."""
        trades = [{'pnl': 50.0}]
        with pytest.raises(ValueError, match="portfolio_values must have at least 2 elements"):
            calculate_all_metrics([], trades)  # type: ignore
    
    def test_invalid_empty_trades(self):
        """Test that empty trades list raises error."""
        portfolio_values = [1000.0, 1100.0, 1200.0]
        with pytest.raises(ValueError, match="trades list cannot be empty"):
            calculate_all_metrics(portfolio_values, [])


# =============================================================================
# Test: calculate_profit_factor
# =============================================================================

class TestCalculateProfitFactor:
    def test_profit_factor_greater_than_one(self):
        """Test with profitable strategy."""
        trades = [{'pnl': 200.0}, {'pnl': 300.0}, {'pnl': -100.0}]
        result = calculate_profit_factor(trades)
        # (200 + 300) / 100 = 5.0
        assert result == 5.0
    
    def test_profit_factor_less_than_one(self):
        """Test with losing strategy."""
        trades = [{'pnl': 100.0}, {'pnl': -200.0}, {'pnl': -300.0}]
        result = calculate_profit_factor(trades)
        # 100 / 500 = 0.2
        assert result == 0.2
    
    def test_profit_factor_exactly_one(self):
        """Test with break-even strategy."""
        trades = [{'pnl': 200.0}, {'pnl': -200.0}]
        result = calculate_profit_factor(trades)
        assert result == 1.0
    
    def test_no_losses(self):
        """Test with no losing trades."""
        trades = [{'pnl': 100.0}, {'pnl': 200.0}, {'pnl': 300.0}]
        result = calculate_profit_factor(trades)
        assert result == float('inf')
    
    def test_no_wins(self):
        """Test with no winning trades."""
        trades = [{'pnl': -100.0}, {'pnl': -200.0}, {'pnl': -300.0}]
        result = calculate_profit_factor(trades)
        assert result == 0.0
    
    def test_invalid_empty(self):
        """Test that empty trades list raises error."""
        with pytest.raises(ValueError, match="trades list cannot be empty"):
            calculate_profit_factor([])  # type: ignore


# =============================================================================
# Test: calculate_all_metrics
# =============================================================================

class TestCalculateAllMetrics:
    def test_complete_metrics(self):
        """Test calculating all metrics at once."""
        portfolio_values = [1000.0, 1050.0, 1100.0, 1080.0, 1150.0, 1200.0]
        trades = [
            {'pnl': 50.0}, {'pnl': 30.0}, {'pnl': -20.0},
            {'pnl': 70.0}, {'pnl': -10.0}
        ]
        
        result = calculate_all_metrics(portfolio_values, trades)
        
        assert 'total_return' in result
        assert 'annualized_return' in result
        assert 'max_drawdown' in result
        assert 'sharpe_ratio' in result
        assert 'sortino_ratio' in result
        assert 'calmar_ratio' in result
        assert 'win_rate' in result
        assert 'profit_factor' in result
        
        assert result['total_return'] == pytest.approx(0.20, rel=0.01)
        assert result['win_rate'] == pytest.approx(0.6, rel=0.01)  # 3/5
    
    def test_with_pandas_series(self):
        """Test with pandas Series for portfolio values."""
        portfolio_values = pd.Series([1000.0, 1050.0, 1100.0, 1080.0, 1150.0, 1200.0])
        trades = [{'pnl': 50.0}, {'pnl': 30.0}, {'pnl': -20.0}]
        
        result = calculate_all_metrics(portfolio_values, trades)
        
        assert result['total_return'] == pytest.approx(0.20, rel=0.01)
    
    def test_invalid_empty_portfolio(self):
        """Test that empty portfolio values raises error."""
        trades = [{'pnl': 50.0}]
        with pytest.raises(ValueError, match="portfolio_values must have at least 2 elements"):
            calculate_all_metrics([], trades)  # type: ignore
    
    def test_invalid_empty_trades(self):
        """Test that empty trades list raises error."""
        portfolio_values = [1000.0, 1100.0, 1200.0]
        with pytest.raises(ValueError, match="trades list cannot be empty"):
            calculate_all_metrics(portfolio_values, [])


# =============================================================================
# Test: calculate_profit_factor
# =============================================================================

class TestCalculateProfitFactor:
    def test_profit_factor_greater_than_one(self):
        """Test with profitable strategy."""
        trades = [{'pnl': 200.0}, {'pnl': 300.0}, {'pnl': -100.0}]
        result = calculate_profit_factor(trades)
        # (200 + 300) / 100 = 5.0
        assert result == 5.0
    
    def test_profit_factor_less_than_one(self):
        """Test with losing strategy."""
        trades = [{'pnl': 100.0}, {'pnl': -200.0}, {'pnl': -300.0}]
        result = calculate_profit_factor(trades)
        # 100 / 500 = 0.2
        assert result == 0.2
    
    def test_profit_factor_exactly_one(self):
        """Test with break-even strategy."""
        trades = [{'pnl': 200.0}, {'pnl': -200.0}]
        result = calculate_profit_factor(trades)
        assert result == 1.0
    
    def test_no_losses(self):
        """Test with no losing trades."""
        trades = [{'pnl': 100.0}, {'pnl': 200.0}, {'pnl': 300.0}]
        result = calculate_profit_factor(trades)
        assert result == float('inf')
    
    def test_no_wins(self):
        """Test with no winning trades."""
        trades = [{'pnl': -100.0}, {'pnl': -200.0}, {'pnl': -300.0}]
        result = calculate_profit_factor(trades)
        assert result == 0.0
    
    def test_invalid_empty(self):
        """Test that empty trades list raises error."""
        with pytest.raises(ValueError, match="trades list cannot be empty"):
            calculate_profit_factor([])  # type: ignore


# =============================================================================
# Test: calculate_all_metrics
# =============================================================================

class TestCalculateAllMetrics:
    def test_complete_metrics(self):
        """Test calculating all metrics at once."""
        portfolio_values = [1000.0, 1050.0, 1100.0, 1080.0, 1150.0, 1200.0]
        trades = [
            {'pnl': 50.0}, {'pnl': 30.0}, {'pnl': -20.0},
            {'pnl': 70.0}, {'pnl': -10.0}
        ]
        
        result = calculate_all_metrics(portfolio_values, trades)
        
        assert 'total_return' in result
        assert 'annualized_return' in result
        assert 'max_drawdown' in result
        assert 'sharpe_ratio' in result
        assert 'sortino_ratio' in result
        assert 'calmar_ratio' in result
        assert 'win_rate' in result
        assert 'profit_factor' in result
        
        assert result['total_return'] == pytest.approx(0.20, rel=0.01)
        assert result['win_rate'] == pytest.approx(0.6, rel=0.01)  # 3/5
    
    def test_with_pandas_series(self):
        """Test with pandas Series for portfolio values."""
        portfolio_values = pd.Series([1000.0, 1050.0, 1100.0, 1080.0, 1150.0, 1200.0])
        trades = [{'pnl': 50.0}, {'pnl': 30.0}, {'pnl': -20.0}]
        
        result = calculate_all_metrics(portfolio_values, trades)
        
        assert result['total_return'] == pytest.approx(0.20, rel=0.01)
    
    def test_invalid_empty_portfolio(self):
        """Test that empty portfolio values raises error."""
        trades = [{'pnl': 50.0}]
        with pytest.raises(ValueError, match="portfolio_values must have at least 2 elements"):
            calculate_all_metrics([], trades)  # type: ignore
    
    def test_invalid_empty_trades(self):
        """Test that empty trades list raises error."""
        portfolio_values = [1000.0, 1100.0, 1200.0]
        with pytest.raises(ValueError, match="trades list cannot be empty"):
            calculate_all_metrics(portfolio_values, [])


# =============================================================================
# Test: calculate_profit_factor
# =============================================================================

class TestCalculateProfitFactor:
    def test_profit_factor_greater_than_one(self):
        """Test with profitable strategy."""
        trades = [{'pnl': 200.0}, {'pnl': 300.0}, {'pnl': -100.0}]
        result = calculate_profit_factor(trades)
        # (200 + 300) / 100 = 5.0
        assert result == 5.0
    
    def test_profit_factor_less_than_one(self):
        """Test with losing strategy."""
        trades = [{'pnl': 100.0}, {'pnl': -200.0}, {'pnl': -300.0}]
        result = calculate_profit_factor(trades)
        # 100 / 500 = 0.2
        assert result == 0.2
    
    def test_profit_factor_exactly_one(self):
        """Test with break-even strategy."""
        trades = [{'pnl': 200.0}, {'pnl': -200.0}]
        result = calculate_profit_factor(trades)
        assert result == 1.0
    
    def test_no_losses(self):
        """Test with no losing trades."""
        trades = [{'pnl': 100.0}, {'pnl': 200.0}, {'pnl': 300.0}]
        result = calculate_profit_factor(trades)
        assert result == float('inf')
    
    def test_no_wins(self):
        """Test with no winning trades."""
        trades = [{'pnl': -100.0}, {'pnl': -200.0}, {'pnl': -300.0}]
        result = calculate_profit_factor(trades)
        assert result == 0.0
    
    def test_invalid_empty(self):
        """Test that empty trades list raises error."""
        with pytest.raises(ValueError, match="trades list cannot be empty"):
            calculate_profit_factor([])  # type: ignore


# =============================================================================
# Test: calculate_all_metrics
# =============================================================================

class TestCalculateAllMetrics:
    def test_complete_metrics(self):
        """Test calculating all metrics at once."""
        portfolio_values = [1000.0, 1050.0, 1100.0, 1080.0, 1150.0, 1200.0]
        trades = [
            {'pnl': 50.0}, {'pnl': 30.0}, {'pnl': -20.0},
            {'pnl': 70.0}, {'pnl': -10.0}
        ]
        
        result = calculate_all_metrics(portfolio_values, trades)
        
        assert 'total_return' in result
        assert 'annualized_return' in result
        assert 'max_drawdown' in result
        assert 'sharpe_ratio' in result
        assert 'sortino_ratio' in result
        assert 'calmar_ratio' in result
        assert 'win_rate' in result
        assert 'profit_factor' in result
        
        assert result['total_return'] == pytest.approx(0.20, rel=0.01)
        assert result['win_rate'] == pytest.approx(0.6, rel=0.01)  # 3/5
    
    def test_with_pandas_series(self):
        """Test with pandas Series for portfolio values."""
        portfolio_values = pd.Series([1000.0, 1050.0, 1100.0, 1080.0, 1150.0, 1200.0])
        trades = [{'pnl': 50.0}, {'pnl': 30.0}, {'pnl': -20.0}]
        
        result = calculate_all_metrics(portfolio_values, trades)
        
        assert result['total_return'] == pytest.approx(0.20, rel=0.01)
    
    def test_invalid_empty_portfolio(self):
        """Test that empty portfolio values raises error."""
        trades = [{'pnl': 50.0}]
        with pytest.raises(ValueError, match="portfolio_values must have at least 2 elements"):
            calculate_all_metrics([], trades)  # type: ignore
    
    def test_invalid_empty_trades(self):
        """Test that empty trades list raises error."""
        portfolio_values = [1000.0, 1100.0, 1200.0]
        with pytest.raises(ValueError, match="trades list cannot be empty"):
            calculate_all_metrics(portfolio_values, [])


# =============================================================================
# Test: calculate_profit_factor
# =============================================================================

class TestCalculateProfitFactor:
    def test_profit_factor_greater_than_one(self):
        """Test with profitable strategy."""
        trades = [{'pnl': 200.0}, {'pnl': 300.0}, {'pnl': -100.0}]
        result = calculate_profit_factor(trades)
        # (200 + 300) / 100 = 5.0
        assert result == 5.0
    
    def test_profit_factor_less_than_one(self):
        """Test with losing strategy."""
        trades = [{'pnl': 100.0}, {'pnl': -200.0}, {'pnl': -300.0}]
        result = calculate_profit_factor(trades)
        # 100 / 500 = 0.2
        assert result == 0.2
    
    def test_profit_factor_exactly_one(self):
        """Test with break-even strategy."""
        trades = [{'pnl': 200.0}, {'pnl': -200.0}]
        result = calculate_profit_factor(trades)
        assert result == 1.0
    
    def test_no_losses(self):
        """Test with no losing trades."""
        trades = [{'pnl': 100.0}, {'pnl': 200.0}, {'pnl': 300.0}]
        result = calculate_profit_factor(trades)
        assert result == float('inf')
    
    def test_no_wins(self):
        """Test with no winning trades."""
        trades = [{'pnl': -100.0}, {'pnl': -200.0}, {'pnl': -300.0}]
        result = calculate_profit_factor(trades)
        assert result == 0.0
    
    def test_invalid_empty(self):
        """Test that empty trades list raises error."""
        with pytest.raises(ValueError, match="trades list cannot be empty"):
            calculate_profit_factor([])  # type: ignore


# =============================================================================
# Test: calculate_all_metrics
# =============================================================================

class TestCalculateAllMetrics:
    def test_complete_metrics(self):
        """Test calculating all metrics at once."""
        portfolio_values = [1000.0, 1050.0, 1100.0, 1080.0, 1150.0, 1200.0]
        trades = [
            {'pnl': 50.0}, {'pnl': 30.0}, {'pnl': -20.0},
            {'pnl': 70.0}, {'pnl': -10.0}
        ]
        
        result = calculate_all_metrics(portfolio_values, trades)
        
        assert 'total_return' in result
        assert 'annualized_return' in result
        assert 'max_drawdown' in result
        assert 'sharpe_ratio' in result
        assert 'sortino_ratio' in result
        assert 'calmar_ratio' in result
        assert 'win_rate' in result
        assert 'profit_factor' in result
        
        assert result['total_return'] == pytest.approx(0.20, rel=0.01)
        assert result['win_rate'] == pytest.approx(0.6, rel=0.01)  # 3/5
    
    def test_with_pandas_series(self):
        """Test with pandas Series for portfolio values."""
        portfolio_values = pd.Series([1000.0, 1050.0, 1100.0, 1080.0, 1150.0, 1200.0])
        trades = [{'pnl': 50.0}, {'pnl': 30.0}, {'pnl': -20.0}]
        
        result = calculate_all_metrics(portfolio_values, trades)
        
        assert result['total_return'] == pytest.approx(0.20, rel=0.01)
    
    def test_invalid_empty_portfolio(self):
        """Test that empty portfolio values raises error."""
        trades = [{'pnl': 50.0}]
        with pytest.raises(ValueError, match="portfolio_values must have at least 2 elements"):
            calculate_all_metrics([], trades)  # type: ignore
    
    def test_invalid_empty_trades(self):
        """Test that empty trades list raises error."""
        portfolio_values = [1000.0, 1100.0, 1200.0]
        with pytest.raises(ValueError, match="trades list cannot be empty"):
            calculate_all_metrics(portfolio_values, [])


# =============================================================================
# Test: calculate_profit_factor
# =============================================================================

class TestCalculateProfitFactor:
    def test_profit_factor_greater_than_one(self):
        """Test with profitable strategy."""
        trades = [{'pnl': 200.0}, {'pnl': 300.0}, {'pnl': -100.0}]
        result = calculate_profit_factor(trades)
        # (200 + 300) / 100 = 5.0
        assert result == 5.0
    
    def test_profit_factor_less_than_one(self):
        """Test with losing strategy."""
        trades = [{'pnl': 100.0}, {'pnl': -200.0}, {'pnl': -300.0}]
        result = calculate_profit_factor(trades)
        # 100 / 500 = 0.2
        assert result == 0.2
    
    def test_profit_factor_exactly_one(self):
        """Test with break-even strategy."""
        trades = [{'pnl': 200.0}, {'pnl': -200.0}]
        result = calculate_profit_factor(trades)
        assert result == 1.0
    
    def test_no_losses(self):
        """Test with no losing trades."""
        trades = [{'pnl': 100.0}, {'pnl': 200.0}, {'pnl': 300.0}]
        result = calculate_profit_factor(trades)
        assert result == float('inf')
    
    def test_no_wins(self):
        """Test with no winning trades."""
        trades = [{'pnl': -100.0}, {'pnl': -200.0}, {'pnl': -300.0}]
        result = calculate_profit_factor(trades)
        assert result == 0.0
    
    def test_invalid_empty(self):
        """Test that empty trades list raises error."""
        with pytest.raises(ValueError, match="trades list cannot be empty"):
            calculate_profit_factor([])  # type: ignore


# =============================================================================
# Test: calculate_all_metrics
# =============================================================================

class TestCalculateAllMetrics:
    def test_complete_metrics(self):
        """Test calculating all metrics at once."""
        portfolio_values = [1000.0, 1050.0, 1100.0, 1080.0, 1150.0, 1200.0]
        trades = [
            {'pnl': 50.0}, {'pnl': 30.0}, {'pnl': -20.0},
            {'pnl': 70.0}, {'pnl': -10.0}
        ]
        
        result = calculate_all_metrics(portfolio_values, trades)
        
        assert 'total_return' in result
        assert 'annualized_return' in result
        assert 'max_drawdown' in result
        assert 'sharpe_ratio' in result
        assert 'sortino_ratio' in result
        assert 'calmar_ratio' in result
        assert 'win_rate' in result
        assert 'profit_factor' in result
        
        assert result['total_return'] == pytest.approx(0.20, rel=0.01)
        assert result['win_rate'] == pytest.approx(0.6, rel=0.01)  # 3/5
    
    def test_with_pandas_series(self):
        """Test with pandas Series for portfolio values."""
        portfolio_values = pd.Series([1000.0, 1050.0, 1100.0, 1080.0, 1150.0, 1200.0])
        trades = [{'pnl': 50.0}, {'pnl': 30.0}, {'pnl': -20.0}]
        
        result = calculate_all_metrics(portfolio_values, trades)
        
        assert result['total_return'] == pytest.approx(0.20, rel=0.01)
    
    def test_invalid_empty_portfolio(self):
        """Test that empty portfolio values raises error."""
        trades = [{'pnl': 50.0}]
        with pytest.raises(ValueError, match="portfolio_values must have at least 2 elements"):
            calculate_all_metrics([], trades)  # type: ignore
    
    def test_invalid_empty_trades(self):
        """Test that empty trades list raises error."""
        portfolio_values = [1000.0, 1100.0, 1200.0]
        with pytest.raises(ValueError, match="trades list cannot be empty"):
            calculate_all_metrics(portfolio_values, [])


# =============================================================================
# Test: calculate_profit_factor
# =============================================================================

class TestCalculateProfitFactor:
    def test_profit_factor_greater_than_one(self):
        """Test with profitable strategy."""
        trades = [{'pnl': 200.0}, {'pnl': 300.0}, {'pnl': -100.0}]
        result = calculate_profit_factor(trades)
        # (200 + 300) / 100 = 5.0
        assert result == 5.0
    
    def test_profit_factor_less_than_one(self):
        """Test with losing strategy."""
        trades = [{'pnl': 100.0}, {'pnl': -200.0}, {'pnl': -300.0}]
        result = calculate_profit_factor(trades)
        # 100 / 500 = 0.2
        assert result == 0.2
    
    def test_profit_factor_exactly_one(self):
        """Test with break-even strategy."""
        trades = [{'pnl': 200.0}, {'pnl': -200.0}]
        result = calculate_profit_factor(trades)
        assert result == 1.0
    
    def test_no_losses(self):
        """Test with no losing trades."""
        trades = [{'pnl': 100.0}, {'pnl': 200.0}, {'pnl': 300.0}]
        result = calculate_profit_factor(trades)
        assert result == float('inf')
    
    def test_no_wins(self):
        """Test with no winning trades."""
        trades = [{'pnl': -100.0}, {'pnl': -200.0}, {'pnl': -300.0}]
        result = calculate_profit_factor(trades)
        assert result == 0.0
    
    def test_invalid_empty(self):
        """Test that empty trades list raises error."""
        with pytest.raises(ValueError, match="trades list cannot be empty"):
            calculate_profit_factor([])  # type: ignore


# =============================================================================
# Test: calculate_all_metrics
# =============================================================================

class TestCalculateAllMetrics:
    def test_complete_metrics(self):
        """Test calculating all metrics at once."""
        portfolio_values = [1000.0, 1050.0, 1100.0, 1080.0, 1150.0, 1200.0]
        trades = [
            {'pnl': 50.0}, {'pnl': 30.0}, {'pnl': -20.0},
            {'pnl': 70.0}, {'pnl': -10.0}
        ]
        
        result = calculate_all_metrics(portfolio_values, trades)
        
        assert 'total_return' in result
        assert 'annualized_return' in result
        assert 'max_drawdown' in result
        assert 'sharpe_ratio' in result
        assert 'sortino_ratio' in result
        assert 'calmar_ratio' in result
        assert 'win_rate' in result
        assert 'profit_factor' in result
        
        assert result['total_return'] == pytest.approx(0.20, rel=0.01)
        assert result['win_rate'] == pytest.approx(0.6, rel=0.01)  # 3/5
    
    def test_with_pandas_series(self):
        """Test with pandas Series for portfolio values."""
        portfolio_values = pd.Series([1000.0, 1050.0, 1100.0, 1080.0, 1150.0, 1200.0])
        trades = [{'pnl': 50.0}, {'pnl': 30.0}, {'pnl': -20.0}]
        
        result = calculate_all_metrics(portfolio_values, trades)
        
        assert result['total_return'] == pytest.approx(0.20, rel=0.01)
    
    def test_invalid_empty_portfolio(self):
        """Test that empty portfolio values raises error."""
        trades = [{'pnl': 50.0}]
        with pytest.raises(ValueError, match="portfolio_values must have at least 2 elements"):
            calculate_all_metrics([], trades)  # type: ignore
    
    def test_invalid_empty_trades(self):
        """Test that empty trades list raises error."""
        portfolio_values = [1000.0, 1100.0, 1200.0]
        with pytest.raises(ValueError, match="trades list cannot be empty"):
            calculate_all_metrics(portfolio_values, [])


# =============================================================================
# Test: calculate_profit_factor
# =============================================================================

class TestCalculateProfitFactor:
    def test_profit_factor_greater_than_one(self):
        """Test with profitable strategy."""
        trades = [{'pnl': 200.0}, {'pnl': 300.0}, {'pnl': -100.0}]
        result = calculate_profit_factor(trades)
        # (200 + 300) / 100 = 5.0
        assert result == 5.0
    
    def test_profit_factor_less_than_one(self):
        """Test with losing strategy."""
        trades = [{'pnl': 100.0}, {'pnl': -200.0}, {'pnl': -300.0}]
        result = calculate_profit_factor(trades)
        # 100 / 500 = 0.2
        assert result == 0.2
    
    def test_profit_factor_exactly_one(self):
        """Test with break-even strategy."""
        trades = [{'pnl': 200.0}, {'pnl': -200.0}]
        result = calculate_profit_factor(trades)
        assert result == 1.0
    
    def test_no_losses(self):
        """Test with no losing trades."""
        trades = [{'pnl': 100.0}, {'pnl': 200.0}, {'pnl': 300.0}]
        result = calculate_profit_factor(trades)
        assert result == float('inf')
    
    def test_no_wins(self):
        """Test with no winning trades."""
        trades = [{'pnl': -100.0}, {'pnl': -200.0}, {'pnl': -300.0}]
        result = calculate_profit_factor(trades)
        assert result == 0.0
    
    def test_invalid_empty(self):
        """Test that empty trades list raises error."""
        with pytest.raises(ValueError, match="trades list cannot be empty"):
            calculate_profit_factor([])  # type: ignore


# =============================================================================
# Test: calculate_all_metrics
# =============================================================================

class TestCalculateAllMetrics:
    def test_complete_metrics(self):
        """Test calculating all metrics at once."""
        portfolio_values = [1000.0, 1050.0, 1100.0, 1080.0, 1150.0, 1200.0]
        trades = [
            {'pnl': 50.0}, {'pnl': 30.0}, {'pnl': -20.0},
            {'pnl': 70.0}, {'pnl': -10.0}
        ]
        
        result = calculate_all_metrics(portfolio_values, trades)
        
        assert 'total_return' in result
        assert 'annualized_return' in result
        assert 'max_drawdown' in result
        assert 'sharpe_ratio' in result
        assert 'sortino_ratio' in result
        assert 'calmar_ratio' in result
        assert 'win_rate' in result
        assert 'profit_factor' in result
        
        assert result['total_return'] == pytest.approx(0.20, rel=0.01)
        assert result['win_rate'] == pytest.approx(0.6, rel=0.01)  # 3/5
    
    def test_with_pandas_series(self):
        """Test with pandas Series for portfolio values."""
        portfolio_values = pd.Series([1000.0, 1050.0, 1100.0, 1080.0, 1150.0, 1200.0])
        trades = [{'pnl': 50.0}, {'pnl': 30.0}, {'pnl': -20.0}]
        
        result = calculate_all_metrics(portfolio_values, trades)
        
        assert result['total_return'] == pytest.approx(0.20, rel=0.01)
    
    def test_invalid_empty_portfolio(self):
        """Test that empty portfolio values raises error."""
        trades = [{'pnl': 50.0}]
        with pytest.raises(ValueError, match="portfolio_values must have at least 2 elements"):
            calculate_all_metrics([], trades)  # type: ignore
    
    def test_invalid_empty_trades(self):
        """Test that empty trades list raises error."""
        portfolio_values = [1000.0, 1100.0, 1200.0]
        with pytest.raises(ValueError, match="trades list cannot be empty"):
            calculate_all_metrics(portfolio_values, [])


# =============================================================================
# Test: calculate_profit_factor
# =============================================================================

class TestCalculateProfitFactor:
    def test_profit_factor_greater_than_one(self):
        """Test with profitable strategy."""
        trades = [{'pnl': 200.0}, {'pnl': 300.0}, {'pnl': -100.0}]
        result = calculate_profit_factor(trades)
        # (200 + 300) / 100 = 5.0
        assert result == 5.0
    
    def test_profit_factor_less_than_one(self):
        """Test with losing strategy."""
        trades = [{'pnl': 100.0}, {'pnl': -200.0}, {'pnl': -300.0}]
        result = calculate_profit_factor(trades)
        # 100 / 500 = 0.2
        assert result == 0.2
    
    def test_profit_factor_exactly_one(self):
        """Test with break-even strategy."""
        trades = [{'pnl': 200.0}, {'pnl': -200.0}]
        result = calculate_profit_factor(trades)
        assert result == 1.0
    
    def test_no_losses(self):
        """Test with no losing trades."""
        trades = [{'pnl': 100.0}, {'pnl': 200.0}, {'pnl': 300.0}]
        result = calculate_profit_factor(trades)
        assert result == float('inf')
    
    def test_no_wins(self):
        """Test with no winning trades."""
        trades = [{'pnl': -100.0}, {'pnl': -200.0}, {'pnl': -300.0}]
        result = calculate_profit_factor(trades)
        assert result == 0.0
    
    def test_invalid_empty(self):
        """Test that empty trades list raises error."""
        with pytest.raises(ValueError, match="trades list cannot be empty"):
            calculate_profit_factor([])  # type: ignore


# =============================================================================
# Test: calculate_all_metrics
# =============================================================================

class TestCalculateAllMetrics:
    def test_complete_metrics(self):
        """Test calculating all metrics at once."""
        portfolio_values = [1000.0, 1050.0, 1100.0, 1080.0, 1150.0, 1200.0]
        trades = [
            {'pnl': 50.0}, {'pnl': 30.0}, {'pnl': -20.0},
            {'pnl': 70.0}, {'pnl': -10.0}
        ]
        
        result = calculate_all_metrics(portfolio_values, trades)
        
        assert 'total_return' in result
        assert 'annualized_return' in result
        assert 'max_drawdown' in result
        assert 'sharpe_ratio' in result
        assert 'sortino_ratio' in result
        assert 'calmar_ratio' in result
        assert 'win_rate' in result
        assert 'profit_factor' in result
        
        assert result['total_return'] == pytest.approx(0.20, rel=0.01)
        assert result['win_rate'] == pytest.approx(0.6, rel=0.01)  # 3/5
    
    def test_with_pandas_series(self):
        """Test with pandas Series for portfolio values."""
        portfolio_values = pd.Series([1000.0, 1050.0, 1100.0, 1080.0, 1150.0, 1200.0])
        trades = [{'pnl': 50.0}, {'pnl': 30.0}, {'pnl': -20.0}]
        
        result = calculate_all_metrics(portfolio_values, trades)
        
        assert result['total_return'] == pytest.approx(0.20, rel=0.01)
    
    def test_invalid_empty_portfolio(self):
        """Test that empty portfolio values raises error."""
        trades = [{'pnl': 50.0}]
        with pytest.raises(ValueError, match="portfolio_values must have at least 2 elements"):
            calculate_all_metrics([], trades)  # type: ignore
    
    def test_invalid_empty_trades(self):
        """Test that empty trades list raises error."""
        portfolio_values = [1000.0, 1100.0, 1200.0]
        with pytest.raises(ValueError, match="trades list cannot be empty"):
            calculate_all_metrics(portfolio_values, [])


# =============================================================================
# Test: calculate_profit_factor
# =============================================================================

class TestCalculateProfitFactor:
    def test_profit_factor_greater_than_one(self):
        """Test with profitable strategy."""
        trades = [{'pnl': 200.0}, {'pnl': 300.0}, {'pnl': -100.0}]
        result = calculate_profit_factor(trades)
        # (200 + 300) / 100 = 5.0
        assert result == 5.0
    
    def test_profit_factor_less_than_one(self):
        """Test with losing strategy."""
        trades = [{'pnl': 100.0}, {'pnl': -200.0}, {'pnl': -300.0}]
        result = calculate_profit_factor(trades)
        # 100 / 500 = 0.2
        assert result == 0.2
    
    def test_profit_factor_exactly_one(self):
        """Test with break-even strategy."""
        trades = [{'pnl': 200.0}, {'pnl': -200.0}]
        result = calculate_profit_factor(trades)
        assert result == 1.0
    
    def test_no_losses(self):
        """Test with no losing trades."""
        trades = [{'pnl': 100.0}, {'pnl': 200.0}, {'pnl': 300.0}]
        result = calculate_profit_factor(trades)
        assert result == float('inf')
    
    def test_no_wins(self):
        """Test with no winning trades."""
        trades = [{'pnl': -100.0}, {'pnl': -200.0}, {'pnl': -300.0}]
        result = calculate_profit_factor(trades)
        assert result == 0.0
    
    def test_invalid_empty(self):
        """Test that empty trades list raises error."""
        with pytest.raises(ValueError, match="trades list cannot be empty"):
            calculate_profit_factor([])  # type: ignore


# =============================================================================
# Test: calculate_all_metrics
# =============================================================================

class TestCalculateAllMetrics:
    def test_complete_metrics(self):
        """Test calculating all metrics at once."""
        portfolio_values = [1000.0, 1050.0, 1100.0, 1080.0, 1150.0, 1200.0]
        trades = [
            {'pnl': 50.0}, {'pnl': 30.0}, {'pnl': -20.0},
            {'pnl': 70.0}, {'pnl': -10.0}
        ]
        
        result = calculate_all_metrics(portfolio_values, trades)
        
        assert 'total_return' in result
        assert 'annualized_return' in result
        assert 'max_drawdown' in result
        assert 'sharpe_ratio' in result
        assert 'sortino_ratio' in result
        assert 'calmar_ratio' in result
        assert 'win_rate' in result
        assert 'profit_factor' in result
        
        assert result['total_return'] == pytest.approx(0.20, rel=0.01)
        assert result['win_rate'] == pytest.approx(0.6, rel=0.01)  # 3/5
    
    def test_with_pandas_series(self):
        """Test with pandas Series for portfolio values."""
        portfolio_values = pd.Series([1000.0, 1050.0, 1100.0, 1080.0, 1150.0, 1200.0])
        trades = [{'pnl': 50.0}, {'pnl': 30.0}, {'pnl': -20.0}]
        
        result = calculate_all_metrics(portfolio_values, trades)
        
        assert result['total_return'] == pytest.approx(0.20, rel=0.01)
    
    def test_invalid_empty_portfolio(self):
        """Test that empty portfolio values raises error."""
        trades = [{'pnl': 50.0}]
        with pytest.raises(ValueError, match="portfolio_values must have at least 2 elements"):
            calculate_all_metrics([], trades)  # type: ignore
    
    def test_invalid_empty_trades(self):
        """Test that empty trades list raises error."""
        portfolio_values = [1000.0, 1100.0, 1200.0]
        with pytest.raises(ValueError, match="trades list cannot be empty"):
            calculate_all_metrics(portfolio_values, [])


# =============================================================================
# Test: calculate_profit_factor
# =============================================================================

class TestCalculateProfitFactor:
    def test_profit_factor_greater_than_one(self):
        """Test with profitable strategy."""
        trades = [{'pnl': 200.0}, {'pnl': 300.0}, {'pnl': -100.0}]
        result = calculate_profit_factor(trades)
        # (200 + 300) / 100 = 5.0
        assert result == 5.0
    
    def test_profit_factor_less_than_one(self):
        """Test with losing strategy."""
        trades = [{'pnl': 100.0}, {'pnl': -200.0}, {'pnl': -300.0}]
        result = calculate_profit_factor(trades)
        # 100 / 500 = 0.2
        assert result == 0.2
    
    def test_profit_factor_exactly_one(self):
        """Test with break-even strategy."""
        trades = [{'pnl': 200.0}, {'pnl': -200.0}]
        result = calculate_profit_factor(trades)
        assert result == 1.0
    
    def test_no_losses(self):
        """Test with no losing trades."""
        trades = [{'pnl': 100.0}, {'pnl': 200.0}, {'pnl': 300.0}]
        result = calculate_profit_factor(trades)
        assert result == float('inf')
    
    def test_no_wins(self):
        """Test with no winning trades."""
        trades = [{'pnl': -100.0}, {'pnl': -200.0}, {'pnl': -300.0}]
        result = calculate_profit_factor(trades)
        assert result == 0.0
    
    def test_invalid_empty(self):
        """Test that empty trades list raises error."""
        with pytest.raises(ValueError, match="trades list cannot be empty"):
            calculate_profit_factor([])  # type: ignore


# =============================================================================
# Test: calculate_all_metrics
# =============================================================================

class TestCalculateAllMetrics:
    def test_complete_metrics(self):
        """Test calculating all metrics at once."""
        portfolio_values = [1000.0, 1050.0, 1100.0, 1080.0, 1150.0, 1200.0]
        trades = [
            {'pnl': 50.0}, {'pnl': 30.0}, {'pnl': -20.0},
            {'pnl': 70.0}, {'pnl': -10.0}
        ]
        
        result = calculate_all_metrics(portfolio_values, trades)
        
        assert 'total_return' in result
        assert 'annualized_return' in result
        assert 'max_drawdown' in result
        assert 'sharpe_ratio' in result
        assert 'sortino_ratio' in result
        assert 'calmar_ratio' in result
        assert 'win_rate' in result
        assert 'profit_factor' in result
        
        assert result['total_return'] == pytest.approx(0.20, rel=0.01)
        assert result['win_rate'] == pytest.approx(0.6, rel=0.01)  # 3/5
    
    def test_with_pandas_series(self):
        """Test with pandas Series for portfolio values."""
        portfolio_values = pd.Series([1000.0, 1050.0, 1100.0, 1080.0, 1150.0, 1200.0])
        trades = [{'pnl': 50.0}, {'pnl': 30.0}, {'pnl': -20.0}]
        
        result = calculate_all_metrics(portfolio_values, trades)
        
        assert result['total_return'] == pytest.approx(0.20, rel=0.01)
    
    def test_invalid_empty_portfolio(self):
        """Test that empty portfolio values raises error."""
        trades = [{'pnl': 50.0}]
        with pytest.raises(ValueError, match="portfolio_values must have at least 2 elements"):
            calculate_all_metrics([], trades)  # type: ignore
    
    def test_invalid_empty_trades(self):
        """Test that empty trades list raises error."""
        portfolio_values = [1000.0, 1100.0, 1200.0]
        with pytest.raises(ValueError, match="trades list cannot be empty"):
            calculate_all_metrics(portfolio_values, [])


# =============================================================================
# Test: calculate_profit_factor
# =============================================================================

class TestCalculateProfitFactor:
    def test_profit_factor_greater_than_one(self):
        """Test with profitable strategy."""
        trades = [{'pnl': 200.0}, {'pnl': 300.0}, {'pnl': -100.0}]
        result = calculate_profit_factor(trades)
        # (200 + 300) / 100 = 5.0
        assert result == 5.0
    
    def test_profit_factor_less_than_one(self):
        """Test with losing strategy."""
        trades = [{'pnl': 100.0}, {'pnl': -200.0}, {'pnl': -300.0}]
        result = calculate_profit_factor(trades)
        # 100 / 500 = 0.2
        assert result == 0.2
    
    def test_profit_factor_exactly_one(self):
        """Test with break-even strategy."""
        trades = [{'pnl': 200.0}, {'pnl': -200.0}]
        result = calculate_profit_factor(trades)
        assert result == 1.0
    
    def test_no_losses(self):
        """Test with no losing trades."""
        trades = [{'pnl': 100.0}, {'pnl': 200.0}, {'pnl': 300.0}]
        result = calculate_profit_factor(trades)
        assert result == float('inf')
    
    def test_no_wins(self):
        """Test with no winning trades."""
        trades = [{'pnl': -100.0}, {'pnl': -200.0}, {'pnl': -300.0}]
        result = calculate_profit_factor(trades)
        assert result == 0.0
    
    def test_invalid_empty(self):
        """Test that empty trades list raises error."""
        with pytest.raises(ValueError, match="trades list cannot be empty"):
            calculate_profit_factor([])  # type: ignore


# =============================================================================
# Test: calculate_all_metrics
# =============================================================================

class TestCalculateAllMetrics:
    def test_complete_metrics(self):
        """Test calculating all metrics at once."""
        portfolio_values = [1000.0, 1050.0, 1100.0, 1080.0, 1150.0, 1200.0]
        trades = [
            {'pnl': 50.0}, {'pnl': 30.0}, {'pnl': -20.0},
            {'pnl': 70.0}, {'pnl': -10.0}
        ]
        
        result = calculate_all_metrics(portfolio_values, trades)
        
        assert 'total_return' in result
        assert 'annualized_return' in result
        assert 'max_drawdown' in result
        assert 'sharpe_ratio' in result
        assert 'sortino_ratio' in result
        assert 'calmar_ratio' in result
        assert 'win_rate' in result
        assert 'profit_factor' in result
        
        assert result['total_return'] == pytest.approx(0.20, rel=0.01)
        assert result['win_rate'] == pytest.approx(0.6, rel=0.01)  # 3/5
    
    def test_with_pandas_series(self):
        """Test with pandas Series for portfolio values."""
        portfolio_values = pd.Series([1000.0, 1050.0, 1100.0, 1080.0, 1150.0, 1200.0])
        trades = [{'pnl': 50.0}, {'pnl': 30.0}, {'pnl': -20.0}]
        
        result = calculate_all_metrics(portfolio_values, trades)
        
        assert result['total_return'] == pytest.approx(0.20, rel=0.01)
    
    def test_invalid_empty_portfolio(self):
        """Test that empty portfolio values raises error."""
        trades = [{'pnl': 50.0}]
        with pytest.raises(ValueError, match="portfolio_values must have at least 2 elements"):
            calculate_all_metrics([], trades)  # type: ignore
    
    def test_invalid_empty_trades(self):
        """Test that empty trades list raises error."""
        portfolio_values = [1000.0, 1100.0, 1200.0]
        with pytest.raises(ValueError, match="trades list cannot be empty"):
            calculate_all_metrics(portfolio_values, [])


# =============================================================================
# Test: calculate_profit_factor
# =============================================================================

class TestCalculateProfitFactor:
    def test_profit_factor_greater_than_one(self):
        """Test with profitable strategy."""
        trades = [{'pnl': 200.0}, {'pnl': 300.0}, {'pnl': -100.0}]
        result = calculate_profit_factor(trades)
        # (200 + 300) / 100 = 5.0
        assert result == 5.0
    
    def test_profit_factor_less_than_one(self):
        """Test with losing strategy."""
        trades = [{'pnl': 100.0}, {'pnl': -200.0}, {'pnl': -300.0}]
        result = calculate_profit_factor(trades)
        # 100 / 500 = 0.2
        assert result == 0.2
    
    def test_profit_factor_exactly_one(self):
        """Test with break-even strategy."""
        trades = [{'pnl': 200.0}, {'pnl': -200.0}]
        result = calculate_profit_factor(trades)
        assert result == 1.0
    
    def test_no_losses(self):
        """Test with no losing trades."""
        trades = [{'pnl': 100.0}, {'pnl': 200.0}, {'pnl': 300.0}]
        result = calculate_profit_factor(trades)
        assert result == float('inf')
    
    def test_no_wins(self):
        """Test with no winning trades."""
        trades = [{'pnl': -100.0}, {'pnl': -200.0}, {'pnl': -300.0}]
        result = calculate_profit_factor(trades)
        assert result == 0.0
    
    def test_invalid_empty(self):
        """Test that empty trades list raises error."""
        with pytest.raises(ValueError, match="trades list cannot be empty"):
            calculate_profit_factor([])  # type: ignore


# =============================================================================
# Test: calculate_all_metrics
# =============================================================================

class TestCalculateAllMetrics:
    def test_complete_metrics(self):
        """Test calculating all metrics at once."""
        portfolio_values = [1000.0, 1050.0, 1100.0, 1080.0, 1150.0, 1200.0]
        trades = [
            {'pnl': 50.0}, {'pnl': 30.0}, {'pnl': -20.0},
            {'pnl': 70.0}, {'pnl': -10.0}
        ]
        
        result = calculate_all_metrics(portfolio_values, trades)
        
        assert 'total_return' in result
        assert 'annualized_return' in result
        assert 'max_drawdown' in result
        assert 'sharpe_ratio' in result
        assert 'sortino_ratio' in result
        assert 'calmar_ratio' in result
        assert 'win_rate' in result
        assert 'profit_factor' in result
        
        assert result['total_return'] == pytest.approx(0.20, rel=0.01)
        assert result['win_rate'] == pytest.approx(0.6, rel=0.01)  # 3/5
    
    def test_with_pandas_series(self):
        """Test with pandas Series for portfolio values."""
        portfolio_values = pd.Series([1000.0, 1050.0, 1100.0, 1080.0, 1150.0, 1200.0])
        trades = [{'pnl': 50.0}, {'pnl': 30.0}, {'pnl': -20.0}]
        
        result = calculate_all_metrics(portfolio_values, trades)
        
        assert result['total_return'] == pytest.approx(0.20, rel=0.01)
    
    def test_invalid_empty_portfolio(self):
        """Test that empty portfolio values raises error."""
        trades = [{'pnl': 50.0}]
        with pytest.raises(ValueError, match="portfolio_values must have at least 2 elements"):
            calculate_all_metrics([], trades)  # type: ignore
    
    def test_invalid_empty_trades(self):
        """Test that empty trades list raises error."""
        portfolio_values = [1000.0, 1100.0, 1200.0]
        with pytest.raises(ValueError, match="trades list cannot be empty"):
            calculate_all_metrics(portfolio_values, [])


# =============================================================================
# Test: calculate_profit_factor
# =============================================================================

class TestCalculateProfitFactor:
    def test_profit_factor_greater_than_one(self):
        """Test with profitable strategy."""
        trades = [{'pnl': 200.0}, {'pnl': 300.0}, {'pnl': -100.0}]
        result = calculate_profit_factor(trades)
        # (200 + 300) / 100 = 5.0
        assert result == 5.0
    
    def test_profit_factor_less_than_one(self):
        """Test with losing strategy."""
        trades = [{'pnl': 100.0}, {'pnl': -200.0}, {'pnl': -300.0}]
        result = calculate_profit_factor(trades)
        # 100 / 500 = 0.2
        assert result == 0.2
    
    def test_profit_factor_exactly_one(self):
        """Test with break-even strategy."""
        trades = [{'pnl': 200.0}, {'pnl': -200.0}]
        result = calculate_profit_factor(trades)
        assert result == 1.0
    
    def test_no_losses(self):
        """Test with no losing trades."""
        trades = [{'pnl': 100.0}, {'pnl': 200.0}, {'pnl': 300.0}]
        result = calculate_profit_factor(trades)
        assert result == float('inf')
    
    def test_no_wins(self):
        """Test with no winning trades."""
        trades = [{'pnl': -100.0}, {'pnl': -200.0}, {'pnl': -300.0}]
        result = calculate_profit_factor(trades)
        assert result == 0.0
    
    def test_invalid_empty(self):
        """Test that empty trades list raises error."""
        with pytest.raises(ValueError, match="trades list cannot be empty"):
            calculate_profit_factor([])  # type: ignore


# =============================================================================
# Test: calculate_all_metrics
# =============================================================================

class TestCalculateAllMetrics:
    def test_complete_metrics(self):
        """Test calculating all metrics at once."""
        portfolio_values = [1000.0, 1050.0, 1100.0, 1080.0, 1150.0, 1200.0]
        trades = [
            {'pnl': 50.0}, {'pnl': 30.0}, {'pnl': -20.0},
            {'pnl': 70.0}, {'pnl': -10.0}
        ]
        
        result = calculate_all_metrics(portfolio_values, trades)
        
        assert 'total_return' in result
        assert 'annualized_return' in result
        assert 'max_drawdown' in result
        assert 'sharpe_ratio' in result
        assert 'sortino_ratio' in result
        assert 'calmar_ratio' in result
        assert 'win_rate' in result
        assert 'profit_factor' in result
        
        assert result['total_return'] == pytest.approx(0.20, rel=0.01)
        assert result['win_rate'] == pytest.approx(0.6, rel=0.01)  # 3/5
    
    def test_with_pandas_series(self):
        """Test with pandas Series for portfolio values."""
        portfolio_values = pd.Series([1000.0, 1050.0, 1100.0, 1080.0, 1150.0, 1200.0])
        trades = [{'pnl': 50.0}, {'pnl': 30.0}, {'pnl': -20.0}]
        
        result = calculate_all_metrics(portfolio_values, trades)
        
        assert result['total_return'] == pytest.approx(0.20, rel=0.01)
    
    def test_invalid_empty_portfolio(self):
        """Test that empty portfolio values raises error."""
        trades = [{'pnl': 50.0}]
        with pytest.raises(ValueError, match="portfolio_values must have at least 2 elements"):
            calculate_all_metrics([], trades)  # type: ignore
    
    def test_invalid_empty_trades(self):
        """Test that empty trades list raises error."""
        portfolio_values = [1000.0, 1100.0, 1200.0]
        with pytest.raises(ValueError, match="trades list cannot be empty"):
            calculate_all_metrics(portfolio_values, [])


# =============================================================================
# Test: calculate_profit_factor
# =============================================================================

class TestCalculateProfitFactor:
    def test_profit_factor_greater_than_one(self):
        """Test with profitable strategy."""
        trades = [{'pnl': 200.0}, {'pnl': 300.0}, {'pnl': -100.0}]
        result = calculate_profit_factor(trades)
        # (200 + 300) / 100 = 5.0
        assert result == 5.0
    
    def test_profit_factor_less_than_one(self):
        """Test with losing strategy."""
        trades = [{'pnl': 100.0}, {'pnl': -200.0}, {'pnl': -300.0}]
        result = calculate_profit_factor(trades)
        # 100 / 500 = 0.2
        assert result == 0.2
    
    def test_profit_factor_exactly_one(self):
        """Test with break-even strategy."""
        trades = [{'pnl': 200.0}, {'pnl': -200.0}]
        result = calculate_profit_factor(trades)
        assert result == 1.0
    
    def test_no_losses(self):
        """Test with no losing trades."""
        trades = [{'pnl': 100.0}, {'pnl': 200.0}, {'pnl': 300.0}]
        result = calculate_profit_factor(trades)
        assert result == float('inf')
    
    def test_no_wins(self):
        """Test with no winning trades."""
        trades = [{'pnl': -100.0}, {'pnl': -200.0}, {'pnl': -300.0}]
        result = calculate_profit_factor(trades)
        assert result == 0.0
    
    def test_invalid_empty(self):
        """Test that empty trades list raises error."""
        with pytest.raises(ValueError, match="trades list cannot be empty"):
            calculate_profit_factor([])  # type: ignore


# =============================================================================
# Test: calculate_all_metrics
# =============================================================================

class TestCalculateAllMetrics:
    def test_complete_metrics(self):
        """Test calculating all metrics at once."""
        portfolio_values = [1000.0, 1050.0, 1100.0, 1080.0, 1150.0, 1200.0]
        trades = [
            {'pnl': 50.0}, {'pnl': 30.0}, {'pnl': -20.0},
            {'pnl': 70.0}, {'pnl': -10.0}
        ]
        
        result = calculate_all_metrics(portfolio_values, trades)
        
        assert 'total_return' in result
        assert 'annualized_return' in result
        assert 'max_drawdown' in result
        assert 'sharpe_ratio' in result
        assert 'sortino_ratio' in result
        assert 'calmar_ratio' in result
        assert 'win_rate' in result
        assert 'profit_factor' in result
        
        assert result['total_return'] == pytest.approx(0.20, rel=0.01)
        assert result['win_rate'] == pytest.approx(0.6, rel=0.01)  # 3/5
    
    def test_with_pandas_series(self):
        """Test with pandas Series for portfolio values."""
        portfolio_values = pd.Series([1000.0, 1050.0, 1100.0, 1080.0, 1150.0, 1200.0])
        trades = [{'pnl': 50.0}, {'pnl': 30.0}, {'pnl': -20.0}]
        
        result = calculate_all_metrics(portfolio_values, trades)
        
        assert result['total_return'] == pytest.approx(0.20, rel=0.01)
    
    def test_invalid_empty_portfolio(self):
        """Test that empty portfolio values raises error."""
        trades = [{'pnl': 50.0}]
        with pytest.raises(ValueError, match="portfolio_values must have at least 2 elements"):
            calculate_all_metrics([], trades)  # type: ignore
    
    def test_invalid_empty_trades(self):
        """Test that empty trades list raises error."""
        portfolio_values = [1000.0, 1100.0, 1200.0]
        with pytest.raises(ValueError, match="trades list cannot be empty"):
            calculate_all_metrics(portfolio_values, [])


# =============================================================================
# Test: calculate_profit_factor
# =============================================================================

class TestCalculateProfitFactor:
    def test_profit_factor_greater_than_one(self):
        """Test with profitable strategy."""
        trades = [{'pnl': 200.0}, {'pnl': 300.0}, {'pnl': -100.0}]
        result = calculate_profit_factor(trades)
        # (200 + 300) / 100 = 5.0
        assert result == 5.0
    
    def test_profit_factor_less_than_one(self):
        """Test with losing strategy."""
        trades = [{'pnl': 100.0}, {'pnl': -200.0}, {'pnl': -300.0}]
        result = calculate_profit_factor(trades)
        # 100 / 500 = 0.2
        assert result == 0.2
    
    def test_profit_factor_exactly_one(self):
        """Test with break-even strategy."""
        trades = [{'pnl': 200.0}, {'pnl': -200.0}]
        result = calculate_profit_factor(trades)
        assert result == 1.0
    
    def test_no_losses(self):
        """Test with no losing trades."""
        trades = [{'pnl': 100.0}, {'pnl': 200.0}, {'pnl': 300.0}]
        result = calculate_profit_factor(trades)
        assert result == float('inf')
    
    def test_no_wins(self):
        """Test with no winning trades."""
        trades = [{'pnl': -100.0}, {'pnl': -200.0}, {'pnl': -300.0}]
        result = calculate_profit_factor(trades)
        assert result == 0.0
    
    def test_invalid_empty(self):
        """Test that empty trades list raises error."""
        with pytest.raises(ValueError, match="trades list cannot be empty"):
            calculate_profit_factor([])  # type: ignore


# =============================================================================
# Test: calculate_all_metrics
# =============================================================================

class TestCalculateAllMetrics:
    def test_complete_metrics(self):
        """Test calculating all metrics at once."""
        portfolio_values = [1000.0, 1050.0, 1100.0, 1080.0, 1150.0, 1200.0]
        trades = [
            {'pnl': 50.0}, {'pnl': 30.0}, {'pnl': -20.0},
            {'pnl': 70.0}, {'pnl': -10.0}
        ]
        
        result = calculate_all_metrics(portfolio_values, trades)
        
        assert 'total_return' in result
        assert 'annualized_return' in result
        assert 'max_drawdown' in result
        assert 'sharpe_ratio' in result
        assert 'sortino_ratio' in result
        assert 'calmar_ratio' in result
        assert 'win_rate' in result
        assert 'profit_factor' in result
        
        assert result['total_return'] == pytest.approx(0.20, rel=0.01)
        assert result['win_rate'] == pytest.approx(0.6, rel=0.01)  # 3/5
    
    def test_with_pandas_series(self):
        """Test with pandas Series for portfolio values."""
        portfolio_values = pd.Series([1000.0, 1050.0, 1100.0, 1080.0, 1150.0, 1200.0])
        trades = [{'pnl': 50.0}, {'pnl': 30.0}, {'pnl': -20.0}]
        
        result = calculate_all_metrics(portfolio_values, trades)
        
        assert result['total_return'] == pytest.approx(0.20, rel=0.01)
    
    def test_invalid_empty_portfolio(self):
        """Test that empty portfolio values raises error."""
        trades = [{'pnl': 50.0}]
        with pytest.raises(ValueError, match="portfolio_values must have at least 2 elements"):
            calculate_all_metrics([], trades)  # type: ignore
    
    def test_invalid_empty_trades(self):
        """Test that empty trades list raises error."""
        portfolio_values = [1000.0, 1100.0, 1200.0]
        with pytest.raises(ValueError, match="trades list cannot be empty"):
            calculate_all_metrics(portfolio_values, [])


# =============================================================================
# Test: calculate_profit_factor
# =============================================================================

class TestCalculateProfitFactor:
    def test_profit_factor_greater_than_one(self):
        """Test with profitable strategy."""
        trades = [{'pnl': 200.0}, {'pnl': 300.0}, {'pnl': -100.0}]
        result = calculate_profit_factor(trades)
        # (200 + 300) / 100 = 5.0
        assert result == 5.0
    
    def test_profit_factor_less_than_one(self):
        """Test with losing strategy."""
        trades = [{'pnl': 100.0}, {'pnl': -200.0}, {'pnl': -300.0}]
        result = calculate_profit_factor(trades)
        # 100 / 500 = 0.2
        assert result == 0.2
    
    def test_profit_factor_exactly_one(self):
        """Test with break-even strategy."""
        trades = [{'pnl': 200.0}, {'pnl': -200.0}]
        result = calculate_profit_factor(trades)
        assert result == 1.0
    
    def test_no_losses(self):
        """Test with no losing trades."""
        trades = [{'pnl': 100.0}, {'pnl': 200.0}, {'pnl': 300.0}]
        result = calculate_profit_factor(trades)
        assert result == float('inf')
    
    def test_no_wins(self):
        """Test with no winning trades."""
        trades = [{'pnl': -100.0}, {'pnl': -200.0}, {'pnl': -300.0}]
        result = calculate_profit_factor(trades)
        assert result == 0.0
    
    def test_invalid_empty(self):
        """Test that empty trades list raises error."""
        with pytest.raises(ValueError, match="trades list cannot be empty"):
            calculate_profit_factor([])  # type: ignore


# =============================================================================
# Test: calculate_all_metrics
# =============================================================================

class TestCalculateAllMetrics:
    def test_complete_metrics(self):
        """Test calculating all metrics at once."""
        portfolio_values = [1000.0, 1050.0, 1100.0, 1080.0, 1150.0, 1200.0]
        trades = [
            {'pnl': 50.0}, {'pnl': 30.0}, {'pnl': -20.0},
            {'pnl': 70.0}, {'pnl': -10.0}
        ]
        
        result = calculate_all_metrics(portfolio_values, trades)
        
        assert 'total_return' in result
        assert 'annualized_return' in result
        assert 'max_drawdown' in result
        assert 'sharpe_ratio' in result
        assert 'sortino_ratio' in result
        assert 'calmar_ratio' in result
        assert 'win_rate' in result
        assert 'profit_factor' in result
        
        assert result['total_return'] == pytest.approx(0.20, rel=0.01)
        assert result['win_rate'] == pytest.approx(0.6, rel=0.01)  # 3/5
    
    def test_with_pandas_series(self):
        """Test with pandas Series for portfolio values."""
        portfolio_values = pd.Series([1000.0, 1050.0, 1100.0, 1080.0, 1150.0, 1200.0])
        trades = [{'pnl': 50.0}, {'pnl': 30.0}, {'pnl': -20.0}]
        
        result = calculate_all_metrics(portfolio_values, trades)
        
        assert result['total_return'] == pytest.approx(0.20, rel=0.01)
    
    def test_invalid_empty_portfolio(self):
        """Test that empty portfolio values raises error."""
        trades = [{'pnl': 50.0}]
        with pytest.raises(ValueError, match="portfolio_values must have at least 2 elements"):
            calculate_all_metrics([], trades)  # type: ignore
    
    def test_invalid_empty_trades(self):
        """Test that empty trades list raises error."""
        portfolio_values = [1000.0, 1100.0, 1200.0]
        with pytest.raises(ValueError, match="trades list cannot be empty"):
            calculate_all_metrics(portfolio_values, [])


# =============================================================================
# Test: calculate_profit_factor
# =============================================================================

class TestCalculateProfitFactor:
    def test_profit_factor_greater_than_one(self):
        """Test with profitable strategy."""
        trades = [{'pnl': 200.0}, {'pnl': 300.0}, {'pnl': -100.0}]
        result = calculate_profit_factor(trades)
        # (200 + 300) / 100 = 5.0
        assert result == 5.0
    
    def test_profit_factor_less_than_one(self):
        """Test with losing strategy."""
        trades = [{'pnl': 100.0}, {'pnl': -200.0}, {'pnl': -300.0}]
        result = calculate_profit_factor(trades)
        # 100 / 500 = 0.2
        assert result == 0.2
    
    def test_profit_factor_exactly_one(self):
        """Test with break-even strategy."""
        trades = [{'pnl': 200.0}, {'pnl': -200.0}]
        result = calculate_profit_factor(trades)
        assert result == 1.0
    
    def test_no_losses(self):
        """Test with no losing trades."""
        trades = [{'pnl': 100.0}, {'pnl': 200.0}, {'pnl': 300.0}]
        result = calculate_profit_factor(trades)
        assert result == float('inf')
    
    def test_no_wins(self):
        """Test with no winning trades."""
        trades = [{'pnl': -100.0}, {'pnl': -200.0}, {'pnl': -300.0}]
        result = calculate_profit_factor(trades)
        assert result == 0.0
    
    def test_invalid_empty(self):
        """Test that empty trades list raises error."""
        with pytest.raises(ValueError, match="trades list cannot be empty"):
            calculate_profit_factor([])  # type: ignore


# =============================================================================
# Test: calculate_all_metrics
# =============================================================================

class TestCalculateAllMetrics:
    def test_complete_metrics(self):
        """Test calculating all metrics at once."""
        portfolio_values = [1000.0, 1050.0, 1100.0, 1080.0, 1150.0, 1200.0]
        trades = [
            {'pnl': 50.0}, {'pnl': 30.0}, {'pnl': -20.0},
            {'pnl': 70.0}, {'pnl': -10.0}
        ]
        
        result = calculate_all_metrics(portfolio_values, trades)
        
        assert 'total_return' in result
        assert 'annualized_return' in result
        assert 'max_drawdown' in result
        assert 'sharpe_ratio' in result
        assert 'sortino_ratio' in result
        assert 'calmar_ratio' in result
        assert 'win_rate' in result
        assert 'profit_factor' in result
        
        assert result['total_return'] == pytest.approx(0.20, rel=0.01)
        assert result['win_rate'] == pytest.approx(0.6, rel=0.01)  # 3/5
    
    def test_with_pandas_series(self):
        """Test with pandas Series for portfolio values."""
        portfolio_values = pd.Series([1000.0, 1050.0, 1100.0, 1080.0, 1150.0, 1200.0])
        trades = [{'pnl': 50.0}, {'pnl': 30.0}, {'pnl': -20.0}]
        
        result = calculate_all_metrics(portfolio_values, trades)
        
        assert result['total_return'] == pytest.approx(0.20, rel=0.01)
    
    def test_invalid_empty_portfolio(self):
        """Test that empty portfolio values raises error."""
        trades = [{'pnl': 50.0}]
        with pytest.raises(ValueError, match="portfolio_values must have at least 2 elements"):
            calculate_all_metrics([], trades)  # type: ignore
    
    def test_invalid_empty_trades(self):
        """Test that empty trades list raises error."""
        portfolio_values = [1000.0, 1100.0, 1200.0]
        with pytest.raises(ValueError, match="trades list cannot be empty"):
            calculate_all_metrics(portfolio_values, [])


# =============================================================================
# Test: calculate_profit_factor
# =============================================================================

class TestCalculateProfitFactor:
    def test_profit_factor_greater_than_one(self):
        """Test with profitable strategy."""
        trades = [{'pnl': 200.0}, {'pnl': 300.0}, {'pnl': -100.0}]
        result = calculate_profit_factor(trades)
        # (200 + 300) / 100 = 5.0
        assert result == 5.0
    
    def test_profit_factor_less_than_one(self):
        """Test with losing strategy."""
        trades = [{'pnl': 100.0}, {'pnl': -200.0}, {'pnl': -300.0}]
        result = calculate_profit_factor(trades)
        # 100 / 500 = 0.2
        assert result == 0.2
    
    def test_profit_factor_exactly_one(self):
        """Test with break-even strategy."""
        trades = [{'pnl': 200.0}, {'pnl': -200.0}]
        result = calculate_profit_factor(trades)
        assert result == 1.0
    
    def test_no_losses(self):
        """Test with no losing trades."""
        trades = [{'pnl': 100.0}, {'pnl': 200.0}, {'pnl': 300.0}]
        result = calculate_profit_factor(trades)
        assert result == float('inf')
    
    def test_no_wins(self):
        """Test with no winning trades."""
        trades = [{'pnl': -100.0}, {'pnl': -200.0}, {'pnl': -300.0}]
        result = calculate_profit_factor(trades)
        assert result == 0.0
    
    def test_invalid_empty(self):
        """Test that empty trades list raises error."""
        with pytest.raises(ValueError, match="trades list cannot be empty"):
            calculate_profit_factor([])  # type: ignore


# =============================================================================
# Test: calculate_all_metrics
# =============================================================================

class TestCalculateAllMetrics:
    def test_complete_metrics(self):
        """Test calculating all metrics at once."""
        portfolio_values = [1000.0, 1050.0, 1100.0, 1080.0, 1150.0, 1200.0]
        trades = [
            {'pnl': 50.0}, {'pnl': 30.0}, {'pnl': -20.0},
            {'pnl': 70.0}, {'pnl': -10.0}
        ]
        
        result = calculate_all_metrics(portfolio_values, trades)
        
        assert 'total_return' in result
        assert 'annualized_return' in result
        assert 'max_drawdown' in result
        assert 'sharpe_ratio' in result
        assert 'sortino_ratio' in result
        assert 'calmar_ratio' in result
        assert 'win_rate' in result
        assert 'profit_factor' in result
        
        assert result['total_return'] == pytest.approx(0.20, rel=0.01)
        assert result['win_rate'] == pytest.approx(0.6, rel=0.01)  # 3/5
    
    def test_with_pandas_series(self):
        """Test with pandas Series for portfolio values."""
        portfolio_values = pd.Series([1000.0, 1050.0, 1100.0, 1080.0, 1150.0, 1200.0])
        trades = [{'pnl': 50.0}, {'pnl': 30.0}, {'pnl': -20.0}]
        
        result = calculate_all_metrics(portfolio_values, trades)
        
        assert result['total_return'] == pytest.approx(0.20, rel=0.01)
    
    def test_invalid_empty_portfolio(self):
        """Test that empty portfolio values raises error."""
        trades = [{'pnl': 50.0}]
        with pytest.raises(ValueError, match="portfolio_values must have at least 2 elements"):
            calculate_all_metrics([], trades)  # type: ignore
    
    def test_invalid_empty_trades(self):
        """Test that empty trades list raises error."""
        portfolio_values = [1000.0, 1100.0, 1200.0]
        with pytest.raises(ValueError, match="trades list cannot be empty"):
            calculate_all_metrics(portfolio_values, [])


# =============================================================================
# Test: calculate_profit_factor
# =============================================================================

class TestCalculateProfitFactor:
    def test_profit_factor_greater_than_one(self):
        """Test with profitable strategy."""
        trades = [{'pnl': 200.0}, {'pnl': 300.0}, {'pnl': -100.0}]
        result = calculate_profit_factor(trades)
        # (200 + 300) / 100 = 5.0
        assert result == 5.0
    
    def test_profit_factor_less_than_one(self):
        """Test with losing strategy."""
        trades = [{'pnl': 100.0}, {'pnl': -200.0}, {'pnl': -300.0}]
        result = calculate_profit_factor(trades)
        # 100 / 500 = 0.2
        assert result == 0.2
    
    def test_profit_factor_exactly_one(self):
        """Test with break-even strategy."""
        trades = [{'pnl': 200.0}, {'pnl': -200.0}]
        result = calculate_profit_factor(trades)
        assert result == 1.0
    
    def test_no_losses(self):
        """Test with no losing trades."""
        trades = [{'pnl': 100.0}, {'pnl': 200.0}, {'pnl': 300.0}]
        result = calculate_profit_factor(trades)
        assert result == float('inf')
    
    def test_no_wins(self):
        """Test with no winning trades."""
        trades = [{'pnl': -100.0}, {'pnl': -200.0}, {'pnl': -300.0}]
        result = calculate_profit_factor(trades)
        assert result == 0.0
    
    def test_invalid_empty(self):
        """Test that empty trades list raises error."""
        with pytest.raises(ValueError, match="trades list cannot be empty"):
            calculate_profit_factor([])  # type: ignore


# =============================================================================
# Test: calculate_profit_factor
# =============================================================================

class TestCalculateProfitFactor:
    
    def test_invalid_empty(self):
        """Test that empty trades list raises error."""
        with pytest.raises(ValueError, match="trades list cannot be empty"):
            calculate_win_rate([])  # type: ignore
    def test_profit_factor_greater_than_one(self):
        """Test with profitable strategy."""
        trades = [{'pnl': 200}, {'pnl': 300}, {'pnl': -100}]
        result = calculate_profit_factor(trades)
        # (200 + 300) / 100 = 5.0
        assert result == 5.0
    
    def test_profit_factor_less_than_one(self):
        """Test with losing strategy."""
        trades = [{'pnl': 100}, {'pnl': -200}, {'pnl': -300}]
        result = calculate_profit_factor(trades)
        # 100 / 500 = 0.2
        assert result == 0.2
    
    def test_profit_factor_exactly_one(self):
        """Test with break-even strategy."""
        trades = [{'pnl': 200}, {'pnl': -200}]
        result = calculate_profit_factor(trades)
        assert result == 1.0
    
    def test_no_losses(self):
        """Test with no losing trades."""
        trades = [{'pnl': 100}, {'pnl': 200}, {'pnl': 300}]
        result = calculate_profit_factor(trades)
        assert result == float('inf')
    
    def test_no_wins(self):
        """Test with no winning trades."""
        trades = [{'pnl': -100}, {'pnl': -200}, {'pnl': -300}]
        result = calculate_profit_factor(trades)
        assert result == 0.0
    
    def test_invalid_empty(self):
        """Test that empty trades list raises error."""
        with pytest.raises(ValueError, match="trades list cannot be empty"):
            calculate_profit_factor([])  # type: ignore


# =============================================================================
# Test: calculate_all_metrics
# =============================================================================

class TestCalculateAllMetrics:
    def test_complete_metrics(self):
        """Test calculating all metrics at once."""
        portfolio_values = [1000.0, 1050.0, 1100.0, 1080.0, 1150.0, 1200.0]
        trades = [
            {'pnl': 50.0}, {'pnl': 30.0}, {'pnl': -20.0},
            {'pnl': 70.0}, {'pnl': -10.0}
        ]
        
        result = calculate_all_metrics(portfolio_values, trades)
        
        assert 'total_return' in result
        assert 'annualized_return' in result
        assert 'max_drawdown' in result
        assert 'sharpe_ratio' in result
        assert 'sortino_ratio' in result
        assert 'calmar_ratio' in result
        assert 'win_rate' in result
        assert 'profit_factor' in result
        
        assert result['total_return'] == pytest.approx(0.20, rel=0.01)
        assert result['win_rate'] == pytest.approx(0.6, rel=0.01)  # 3/5
    
    def test_with_pandas_series(self):
        """Test with pandas Series for portfolio values."""
        portfolio_values = pd.Series([1000.0, 1050.0, 1100.0, 1080.0, 1150.0, 1200.0])
        trades = [{'pnl': 50.0}, {'pnl': 30.0}, {'pnl': -20.0}]
        
        result = calculate_all_metrics(portfolio_values, trades)
        
        assert result['total_return'] == pytest.approx(0.20, rel=0.01)
    
    def test_invalid_empty_portfolio(self):
        """Test that empty portfolio values raises error."""
        trades = [{'pnl': 50.0}]
        with pytest.raises(ValueError, match="portfolio_values must have at least 2 elements"):
            calculate_all_metrics([], trades)  # type: ignore
    
    def test_invalid_empty_trades(self):
        """Test that empty trades list raises error."""
        portfolio_values = [1000.0, 1100.0, 1200.0]
        with pytest.raises(ValueError, match="trades list cannot be empty"):
            calculate_all_metrics(portfolio_values, [])


# =============================================================================
# Integration Test: Compare with Backtrader-style calculations
# =============================================================================

class TestBacktraderCompatibility:
    def test_sharpe_ratio_comparison(self):
        """Test Sharpe ratio calculation matches standard formula."""
        # Generate sample daily returns
        np.random.seed(42)
        daily_returns = np.random.normal(0.001, 0.02, 252)  # 1 year of daily returns
        
        sharpe = calculate_sharpe_ratio(daily_returns, risk_free_rate=0.02)
        
        # Standard Sharpe formula: (mean_return - rf) / std * sqrt(252)
        daily_rf = 0.02 / 252
        expected_sharpe = (np.mean(daily_returns) - daily_rf) / np.std(daily_returns, ddof=1) * np.sqrt(252)
        
        assert sharpe == pytest.approx(expected_sharpe, rel=0.01)
    
    def test_max_drawdown_calculation(self):
        """Test max drawdown calculation accuracy."""
        # Create a known drawdown pattern
        values = [100.0, 110.0, 120.0, 100.0, 110.0, 130.0, 100.0]
        # Peak at 120, trough at 100: DD = 16.67%
        # Peak at 130, trough at 100: DD = 23.08%
        
        result = calculate_max_drawdown(values)
        expected = (130 - 100) / 130
        
        assert result == pytest.approx(expected, rel=0.01)
