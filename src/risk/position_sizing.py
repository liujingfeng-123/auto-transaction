"""
Position sizing module for A-share quantitative trading system.

This module provides various position sizing methods for A-share trading,
including equal weight allocation and volatility-adjusted sizing.
All methods enforce A-share constraints (100-share round lots).

A股仓位管理模块
提供多种仓位分配方法，支持等权重分配和波动率调整，并自动应用A股100股整数倍约束。
"""

from typing import Optional
import math

from config.settings import get_settings
from src.utils.exceptions import TradingError


# A股交易约束常量
ROUND_LOT_SIZE = 100  # 最小交易单位（1手=100股）
MIN_SHARES = 100      # 最小交易数量


def calculate_equal_weight_position(
    capital: float,
    price: float,
    num_positions: int,
    apply_constraint: bool = True
) -> int:
    """
    Calculate position size using equal weight allocation.

    使用等权重分配策略计算仓位大小。

    Formula: allocation = capital / num_positions
             shares = allocation / price

    Args:
        capital: Total available capital (可用资金总额)
        price: Current stock price (当前股价)
        num_positions: Number of positions to hold (持仓数量)
        apply_constraint: Whether to apply 100-share constraint (是否应用100股约束)

    Returns:
        Number of shares to purchase (购买的股数)
        Returns 0 if capital is insufficient or inputs are invalid

    Raises:
        TradingError: If price <= 0

    Example:
        >>> calculate_equal_weight_position(100000, 50.0, 5)
        400  # 100000/5/50 = 400 shares (already rounded to 100s)
    """
    if price <= 0:
        raise TradingError(
            "Price must be greater than zero",
            {"price": price}
        )

    if capital <= 0 or num_positions <= 0:
        return 0

    # 计算每只股票的资金分配
    allocation = capital / num_positions

    # 计算可购买的股数
    shares = allocation / price

    if apply_constraint:
        shares = apply_round_lot_constraint(shares)

    return int(shares)


def calculate_volatility_adjusted_position(
    capital: float,
    price: float,
    volatility: float,
    target_volatility: float = 0.02,
    apply_constraint: bool = True
) -> int:
    """
    Calculate position size adjusted for volatility.

    根据波动率调整仓位大小。高波动率 -> 小仓位，低波动率 -> 大仓位。

    Formula: volatility_factor = target_volatility / actual_volatility
             adjusted_shares = (capital / price) * volatility_factor

    Args:
        capital: Total available capital (可用资金总额)
        price: Current stock price (当前股价)
        volatility: Actual volatility (e.g., standard deviation of returns)
                   (实际波动率，例如收益率的标准差)
        target_volatility: Target volatility level (default 2% daily)
                          (目标波动率，默认日波动率2%)
        apply_constraint: Whether to apply 100-share constraint (是否应用100股约束)

    Returns:
        Number of shares to purchase (购买的股数)
        Returns 0 if capital is insufficient or volatility is invalid

    Raises:
        TradingError: If price <= 0 or volatility <= 0

    Example:
        >>> calculate_volatility_adjusted_position(100000, 50.0, 0.04, 0.02)
        100  # (100000/50)*(0.02/0.04) = 100 shares
    """
    if price <= 0:
        raise TradingError(
            "Price must be greater than zero",
            {"price": price}
        )

    if volatility <= 0:
        raise TradingError(
            "Volatility must be greater than zero",
            {"volatility": volatility}
        )

    if capital <= 0 or target_volatility <= 0:
        return 0

    # 计算基础股数
    base_shares = capital / price

    # 根据波动率调整仓位
    # 波动率越高，仓位越小
    volatility_factor = target_volatility / volatility
    adjusted_shares = base_shares * volatility_factor

    if apply_constraint:
        adjusted_shares = apply_round_lot_constraint(adjusted_shares)

    return int(adjusted_shares)


def apply_round_lot_constraint(shares: float) -> int:
    """
    Round shares down to nearest 100 (A股 round lot constraint).

    将股数向下取整到100的整数倍（A股交易约束）。

    A股交易规则：
    - 最小交易单位：100股（1手）
    - 所有交易必须是100股的整数倍

    Args:
        shares: Raw number of shares (原始股数)

    Returns:
        Shares rounded down to nearest 100 (向下取整到100的整数倍)

    Example:
        >>> apply_round_lot_constraint(450)
        400
        >>> apply_round_lot_constraint(99)
        0
        >>> apply_round_lot_constraint(100)
        100
    """
    if shares < ROUND_LOT_SIZE:
        return 0

    return int(shares // ROUND_LOT_SIZE) * ROUND_LOT_SIZE


def calculate_max_position(
    capital: float,
    price: float,
    max_positions: Optional[int] = None,
    apply_constraint: bool = True
) -> int:
    """
    Calculate maximum position size per stock based on risk configuration.

    根据风险配置计算每只股票的最大仓位。

    Args:
        capital: Total available capital (可用资金总额)
        price: Current stock price (当前股价)
        max_positions: Maximum number of concurrent positions.
                      If None, uses value from RiskConfig.
                      (最大持仓数量，如果为None则使用配置值)
        apply_constraint: Whether to apply 100-share constraint (是否应用100股约束)

    Returns:
        Maximum number of shares per position (每只股票的最大股数)
        Returns 0 if capital is insufficient

    Raises:
        TradingError: If price <= 0

    Example:
        >>> calculate_max_position(100000, 50.0, max_positions=5)
        400  # Max 400 shares per stock when holding 5 positions
    """
    if price <= 0:
        raise TradingError(
            "Price must be greater than zero",
            {"price": price}
        )

    if capital <= 0:
        return 0

    # 使用配置值或传入的参数
    if max_positions is None:
        settings = get_settings()
        max_positions = settings.risk.max_positions

    if max_positions <= 0:
        return 0

    return calculate_equal_weight_position(
        capital=capital,
        price=price,
        num_positions=max_positions,
        apply_constraint=apply_constraint
    )


def validate_position_size(shares: int, price: float, available_capital: float) -> bool:
    """
    Validate if a position size is valid and affordable.

    验证仓位大小是否有效且资金充足。

    Args:
        shares: Number of shares (股数)
        price: Stock price (股价)
        available_capital: Available capital (可用资金)

    Returns:
        True if position is valid and affordable, False otherwise

    Example:
        >>> validate_position_size(100, 50.0, 10000.0)
        True  # 100 * 50 = 5000 <= 10000
        >>> validate_position_size(100, 50.0, 4000.0)
        False  # 100 * 50 = 5000 > 4000
        >>> validate_position_size(150, 50.0, 10000.0)
        False  # 150 is not multiple of 100
    """
    # 检查是否为100的整数倍
    if shares % ROUND_LOT_SIZE != 0:
        return False

    # 检查是否达到最小交易数量
    if shares < MIN_SHARES:
        return False

    # 检查资金是否充足
    cost = shares * price
    if cost > available_capital:
        return False

    return True


def calculate_position_value(shares: int, price: float) -> float:
    """
    Calculate the total value of a position.

    计算仓位的总价值。

    Args:
        shares: Number of shares (股数)
        price: Stock price (股价)

    Returns:
        Total position value (仓位总价值)

    Raises:
        TradingError: If price < 0

    Example:
        >>> calculate_position_value(100, 50.0)
        5000.0
    """
    if price < 0:
        raise TradingError(
            "Price cannot be negative",
            {"price": price}
        )

    return shares * price
