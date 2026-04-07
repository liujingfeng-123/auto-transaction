"""
Performance metrics calculation module.

This module provides standard financial metrics for evaluating trading strategies:
- Total Return, Annualized Return
- Maximum Drawdown
- Sharpe Ratio, Sortino Ratio, Calmar Ratio
- Win Rate, Profit Factor
"""

from typing import List, Dict, Any, Optional, Sequence, Union
import numpy as np
import pandas as pd

# Type alias for numeric sequences
NumericSequence = Union[Sequence[float], List[float], np.ndarray, pd.Series]


def calculate_total_return(initial_value: float, final_value: float) -> float:
    """
    Calculate total return as (final - initial) / initial.
    
    Args:
        initial_value: Initial portfolio value
        final_value: Final portfolio value
    
    Returns:
        Total return as a decimal (e.g., 0.10 for 10%)
    
    Raises:
        ValueError: If initial_value is zero or negative
    """
    if initial_value <= 0:
        raise ValueError("initial_value must be positive")
    return (final_value - initial_value) / initial_value


def calculate_annualized_return(total_return: float, days: int) -> float:
    """
    Calculate annualized return based on 252 trading days.
    
    Formula: (1 + total_return)^(252/days) - 1
    
    Args:
        total_return: Total return as decimal
        days: Number of days in the period
    
    Returns:
        Annualized return as decimal
    
    Raises:
        ValueError: If days is zero or negative
    """
    if days <= 0:
        raise ValueError("days must be positive")
    return (1 + total_return) ** (252 / days) - 1


def calculate_max_drawdown(values: NumericSequence) -> float:
    """
    Calculate maximum drawdown as max((peak - trough) / peak).
    
    Args:
        values: Sequence of portfolio values
    
    Returns:
        Maximum drawdown as decimal (e.g., 0.20 for 20%)
    
    Raises:
        ValueError: If values is empty or has less than 2 elements
    """
    if len(values) < 2:
        raise ValueError("values must have at least 2 elements")
    
    values = np.array(values, dtype=float)
    if np.any(values <= 0):
        raise ValueError("all values must be positive")
    
    peak = values[0]
    max_dd = 0.0
    
    for value in values:
        if value > peak:
            peak = value
        dd = (peak - value) / peak
        max_dd = max(max_dd, dd)
    
    return max_dd


def calculate_sharpe_ratio(
    returns: NumericSequence,
    risk_free_rate: float = 0.02
) -> float:
    """
    Calculate Sharpe ratio as (mean_return - rf) / std_return.
    
    Formula: (mean(excess_returns) / std(excess_returns)) * sqrt(252)
    
    Args:
        returns: Sequence of daily returns as decimals
        risk_free_rate: Annual risk-free rate (default 2%)
    
    Returns:
        Sharpe ratio
    
    Raises:
        ValueError: If returns is empty or has less than 2 elements
    """
    if len(returns) < 2:
        raise ValueError("returns must have at least 2 elements")
    
    returns = np.array(returns, dtype=float)
    daily_rf = risk_free_rate / 252
    excess_returns = returns - daily_rf
    
    std_return = np.std(excess_returns, ddof=1)  # Sample std
    if std_return == 0:
        return 0.0
    
    mean_excess = np.mean(excess_returns)
    sharpe = (mean_excess / std_return) * np.sqrt(252)
    
    return sharpe


def calculate_sortino_ratio(
    returns: NumericSequence,
    risk_free_rate: float = 0.02
) -> float:
    """
    Calculate Sortino ratio using downside deviation.
    
    Formula: (mean(excess_returns) / downside_std) * sqrt(252)
    where downside_std is std of negative excess returns only
    
    Args:
        returns: Sequence of daily returns as decimals
        risk_free_rate: Annual risk-free rate (default 2%)
    
    Returns:
        Sortino ratio (0 if no downside deviation)
    
    Raises:
        ValueError: If returns is empty or has less than 2 elements
    """
    if len(returns) < 2:
        raise ValueError("returns must have at least 2 elements")
    
    returns = np.array(returns, dtype=float)
    daily_rf = risk_free_rate / 252
    excess_returns = returns - daily_rf
    
    # Only consider negative excess returns for downside deviation
    downside_returns = excess_returns[excess_returns < 0]
    
    if len(downside_returns) == 0:
        return 0.0
    
    downside_std = np.std(downside_returns, ddof=1)
    if downside_std == 0:
        return 0.0
    
    mean_excess = np.mean(excess_returns)
    sortino = (mean_excess / downside_std) * np.sqrt(252)
    
    return sortino


def calculate_calmar_ratio(
    annualized_return: float,
    max_drawdown: float
) -> float:
    """
    Calculate Calmar ratio as annualized_return / abs(max_drawdown).
    
    Args:
        annualized_return: Annualized return as decimal
        max_drawdown: Maximum drawdown as decimal
    
    Returns:
        Calmar ratio (0 if max_drawdown is zero)
    """
    if max_drawdown == 0:
        return 0.0
    return annualized_return / abs(max_drawdown)


def calculate_win_rate(trades: List[Dict[str, Any]]) -> float:
    """
    Calculate win rate as winning_trades / total_trades.
    
    Args:
        trades: List of trade dictionaries with 'pnl' key
    
    Returns:
        Win rate as decimal (e.g., 0.60 for 60%)
    
    Raises:
        ValueError: If trades is empty
    """
    if len(trades) == 0:
        raise ValueError("trades list cannot be empty")
    
    winning_trades = sum(1 for trade in trades if trade.get('pnl', 0) > 0)
    return winning_trades / len(trades)


def calculate_profit_factor(trades: List[Dict[str, Any]]) -> float:
    """
    Calculate profit factor as gross_profit / gross_loss.
    
    Args:
        trades: List of trade dictionaries with 'pnl' key
    
    Returns:
        Profit factor (0 if no losses)
    
    Raises:
        ValueError: If trades is empty
    """
    if len(trades) == 0:
        raise ValueError("trades list cannot be empty")
    
    gross_profit = sum(trade.get('pnl', 0) for trade in trades if trade.get('pnl', 0) > 0)
    gross_loss = abs(sum(trade.get('pnl', 0) for trade in trades if trade.get('pnl', 0) < 0))
    
    if gross_loss == 0:
        return float('inf') if gross_profit > 0 else 0.0
    
    return gross_profit / gross_loss


def calculate_all_metrics(
    portfolio_values: NumericSequence,
    trades: List[Dict[str, Any]]
) -> Dict[str, float]:
    """
    Calculate all performance metrics at once.
    
    Args:
        portfolio_values: Sequence of portfolio values over time
        trades: List of trade dictionaries with 'pnl' key
    
    Returns:
        Dictionary containing all calculated metrics:
        - total_return
        - annualized_return
        - max_drawdown
        - sharpe_ratio
        - sortino_ratio
        - calmar_ratio
        - win_rate
        - profit_factor
    """
    if len(portfolio_values) < 2:
        raise ValueError("portfolio_values must have at least 2 elements")
    if len(trades) == 0:
        raise ValueError("trades list cannot be empty")
    
    # Convert to numpy array for calculations
    values = np.array(portfolio_values)
    
    # Calculate returns
    initial_value = values[0]
    final_value = values[-1]
    days = len(values) - 1
    if days == 0:
        days = 1  # Avoid division by zero
    
    total_return = calculate_total_return(initial_value, final_value)
    annualized_return = calculate_annualized_return(total_return, days)
    
    # Calculate drawdown
    max_dd = calculate_max_drawdown(values)
    
    # Calculate daily returns for Sharpe and Sortino
    daily_returns = np.diff(values) / values[:-1]
    
    sharpe = calculate_sharpe_ratio(daily_returns)
    sortino = calculate_sortino_ratio(daily_returns)
    calmar = calculate_calmar_ratio(annualized_return, max_dd)
    
    # Calculate trade metrics
    win_rate = calculate_win_rate(trades)
    profit_factor = calculate_profit_factor(trades)
    
    return {
        'total_return': total_return,
        'annualized_return': annualized_return,
        'max_drawdown': max_dd,
        'sharpe_ratio': sharpe,
        'sortino_ratio': sortino,
        'calmar_ratio': calmar,
        'win_rate': win_rate,
        'profit_factor': profit_factor if not np.isinf(profit_factor) else float('inf')
    }
