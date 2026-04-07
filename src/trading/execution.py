"""
Trading execution simulation module for A-share quantitative trading system.

This module provides execution simulation functionality with:
- Slippage calculation (0.1% price impact)
- Commission calculation (0.03%, default)
- Stamp duty calculation (0.1% on sell only, China A-share rule)
- Total fees calculation
- Full execution simulation

A 股交易执行模拟模块
提供交易执行模拟功能，包括滑点、手续费、印花税计算。
"""


# =============================================================================
# Default Fee Parameters
# =============================================================================

# Default slippage rate: 0.1% (0.001)
DEFAULT_SLIPPAGE_PCT = 0.001

# Default commission rate: 0.03% (0.0003)
DEFAULT_COMMISSION_RATE = 0.0003

# Default stamp duty rate: 0.1% (0.001)
DEFAULT_STAMP_DUTY_RATE = 0.001


# =============================================================================
# Slippage Calculation
# =============================================================================

def calculate_slippage(price: float, slippage_pct: float = DEFAULT_SLIPPAGE_PCT, is_buy: bool = True) -> float:
    """
    Calculate the actual execution price with slippage.
    
    计算含滑点的实际成交价。
    
    Args:
        price: The intended price
        slippage_pct: Slippage percentage (e.g., 0.001 = 0.1%)
        is_buy: True for buy order, False for sell order
        
    Returns:
        The actual execution price after slippage
        
    Examples:
        >>> calculate_slippage(10.0, 0.001, is_buy=True)
        10.01  # Buy: price increases
        >>> calculate_slippage(10.0, 0.001, is_buy=False)
        9.99   # Sell: price decreases
    """
    if is_buy:
        # Buy: price moves up (worse execution)
        return price * (1 + slippage_pct)
    else:
        # Sell: price moves down (worse execution)
        return price * (1 - slippage_pct)


# =============================================================================
# Commission Calculation
# =============================================================================

def calculate_commission(value: float, rate: float = DEFAULT_COMMISSION_RATE) -> float:
    """
    Calculate trading commission.
    
    计算交易佣金。
    
    Args:
        value: The transaction value (price × shares)
        rate: Commission rate (e.g., 0.0003 = 0.03%)
        
    Returns:
        The commission amount
        
    Examples:
        >>> calculate_commission(1000.0)
        0.3  # 1000 * 0.0003
    """
    return value * rate


# =============================================================================
# Stamp Duty Calculation
# =============================================================================

def calculate_stamp_duty(value: float, is_sell: bool = False, rate: float = DEFAULT_STAMP_DUTY_RATE) -> float:
    """
    Calculate stamp duty for A-share trading.
    
    计算 A 股印花税。
    
    According to China A-share trading rules:
    - Stamp duty is only charged on SELL transactions
    - Buy transactions are exempt from stamp duty
    
    Args:
        value: The transaction value (price × shares)
        is_sell: True if this is a sell transaction
        rate: Stamp duty rate (e.g., 0.001 = 0.1%)
        
    Returns:
        The stamp duty amount (0 for buy transactions)
        
    Examples:
        >>> calculate_stamp_duty(1000.0, is_sell=True)
        1.0  # 1000 * 0.001
        >>> calculate_stamp_duty(1000.0, is_sell=False)
        0.0  # No stamp duty on buy
    """
    if is_sell:
        return value * rate
    return 0.0


# =============================================================================
# Total Fees Calculation
# =============================================================================

def calculate_total_fees(value: float, is_sell: bool = False) -> float:
    """
    Calculate total trading fees (commission + stamp duty).
    
    计算总交易费用（佣金 + 印花税）。
    
    Args:
        value: The transaction value (price × shares)
        is_sell: True if this is a sell transaction
        
    Returns:
        The total fees amount
        
    Examples:
        >>> calculate_total_fees(1000.0, is_sell=False)
        0.3  # Commission only
        >>> calculate_total_fees(1000.0, is_sell=True)
        1.3  # Commission + Stamp duty
    """
    commission = calculate_commission(value)
    stamp_duty = calculate_stamp_duty(value, is_sell)
    return commission + stamp_duty


# =============================================================================
# Execution Simulation
# =============================================================================

def simulate_execution(price: float, shares: int, is_buy: bool, slippage_pct: float = DEFAULT_SLIPPAGE_PCT) -> dict:
    """
    Simulate a complete trade execution with slippage and fees.
    
    模拟完整交易执行（含滑点和费用）。
    
    Args:
        price: The intended price per share
        shares: Number of shares to trade
        is_buy: True for buy order, False for sell order
        slippage_pct: Slippage percentage (e.g., 0.001 = 0.1%)
        
    Returns:
        Dictionary containing execution details:
        - actual_price: Execution price after slippage
        - total_value: Gross transaction value (actual_price × shares)
        - commission: Commission fee
        - stamp_duty: Stamp duty (0 for buy, charged for sell)
        - total_fees: Total fees (commission + stamp_duty)
        - total_cost: Total cost (fees only, for reference)
        - net_proceeds: Net cash flow (negative for buy, positive for sell)
        
    Examples:
        >>> simulate_execution(10.0, 100, is_buy=True)
        {
            'actual_price': 10.01,
            'total_value': 1001.0,
            'commission': 0.3003,
            'stamp_duty': 0.0,
            'total_fees': 0.3003,
            'total_cost': 0.3003,
            'net_proceeds': -1001.3003
        }
        
        >>> simulate_execution(12.0, 100, is_buy=False)
        {
            'actual_price': 11.988,
            'total_value': 1198.8,
            'commission': 0.35964,
            'stamp_duty': 1.1988,
            'total_fees': 1.55844,
            'total_cost': 1.55844,
            'net_proceeds': 1197.24156
        }
    """
    # Calculate actual price with slippage
    actual_price = calculate_slippage(price, slippage_pct, is_buy)
    
    # Calculate gross transaction value
    total_value = actual_price * shares
    
    # Calculate fees
    commission = calculate_commission(total_value)
    stamp_duty = calculate_stamp_duty(total_value, is_sell=not is_buy)
    total_fees = commission + stamp_duty
    
    # Calculate net proceeds
    if is_buy:
        # For buy: money goes out (negative)
        net_proceeds = -(total_value + total_fees)
    else:
        # For sell: money comes in (positive)
        net_proceeds = total_value - total_fees
    
    # Total cost is the absolute amount spent/received (value + fees for buy, fees for sell)
    total_cost = total_value + total_fees if is_buy else total_fees
    
    return {
        'actual_price': actual_price,
        'total_value': total_value,
        'commission': commission,
        'stamp_duty': stamp_duty,
        'total_fees': total_fees,
        'total_cost': total_cost,
        'net_proceeds': net_proceeds
    }
