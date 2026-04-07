"""
Technical indicators module for A-share quantitative trading system.

Provides functions for calculating:
- Moving Averages (MA)
- Relative Strength Index (RSI)
- Price position relative to MA
- MA trend (fast MA vs slow MA)
- Period returns
- Relative strength vs benchmark

All calculations avoid future functions - only historical data is used.
"""

from typing import Optional
import pandas as pd
import numpy as np

from utils.logger import get_logger
from utils.exceptions import DataError


# Initialize logger
logger = get_logger(__name__)


def calculate_ma(df: pd.DataFrame, period: int, col: str = 'close') -> pd.DataFrame:
    """
    Calculate Simple Moving Average (SMA).
    
    Uses only historical data up to current bar (no future function).
    
    Args:
        df: DataFrame with OHLCV data (must include 'close' column or specified col)
        period: MA period (e.g., 20 for 20-day MA)
        col: Column name to calculate MA on (default: 'close')
        
    Returns:
        DataFrame with added ma_{period} column
        
    Raises:
        DataError: If required column missing or period invalid
        
    Example:
        >>> df = calculate_ma(df, period=20)
        >>> df['ma_20']  # 20-day moving average
    """
    # Validate input
    if df.empty:
        logger.debug("Empty DataFrame passed to calculate_ma")
        return df.copy()
    
    if col not in df.columns:
        raise DataError(
            f"Required column '{col}' not found in DataFrame",
            {"available_columns": list(df.columns)}
        )
    
    if period < 1:
        raise DataError(
            f"MA period must be >= 1",
            {"period": period}
        )
    
    # Create copy to avoid modifying original
    result = df.copy()
    
    # Calculate MA using rolling window
    # This automatically uses only historical data (current and previous bars)
    result[f'ma_{period}'] = result[col].rolling(window=period).mean()
    
    logger.debug(f"Calculated MA({period}) for {len(result)} rows")
    
    return result


def calculate_rsi(df: pd.DataFrame, period: int = 14, col: str = 'close') -> pd.DataFrame:
    """
    Calculate Relative Strength Index (RSI).
    
    RSI = 100 - 100 / (1 + RS)
    RS = Average Gain / Average Loss over specified period
    
    Uses Wilder's smoothing method for RSI calculation.
    
    Args:
        df: DataFrame with OHLCV data
        period: RSI period (default: 14)
        col: Column to use for calculation (default: 'close')
        
    Returns:
        DataFrame with added rsi_{period} column
        
    Raises:
        DataError: If required column missing or period invalid
        
    Example:
        >>> df = calculate_rsi(df, period=14)
        >>> df['rsi_14']  # RSI values (0-100)
    """
    # Validate input
    if df.empty:
        logger.debug("Empty DataFrame passed to calculate_rsi")
        return df.copy()
    
    if col not in df.columns:
        raise DataError(
            f"Required column '{col}' not found in DataFrame",
            {"available_columns": list(df.columns)}
        )
    
    if period < 2:
        raise DataError(
            f"RSI period must be >= 2",
            {"period": period}
        )
    
    # Handle insufficient data gracefully
    if len(df) < period + 1:
        logger.debug(f"Insufficient data ({len(df)} rows) for RSI({period})")
        result = df.copy()
        result[f'rsi_{period}'] = np.nan
        return result
    
    # Create copy to avoid modifying original
    result = df.copy()
    
    # Calculate price changes
    delta = result[col].diff()
    
    # Separate gains and losses
    gains = delta.where(delta > 0, 0.0)
    losses = (-delta).where(delta < 0, 0.0)
    
    # Calculate average gains and losses using Wilder's smoothing
    # Use list to collect values, then convert to Series
    avg_gain_list = []
    avg_loss_list = []
    
    # Calculate initial average (simple MA of first 'period' gains/losses)
    # Note: gains and losses start from index 0, but first actual change is at index 1
    
    # Ensure we have enough data
    if len(gains) < period + 1:
        result[f'rsi_{period}'] = np.nan
        return result
    
    first_avg_gain = gains.iloc[1:period+1].mean()
    first_avg_loss = losses.iloc[1:period+1].mean()
    
    # Initialize first values
    for i in range(period):
        avg_gain_list.append(np.nan)
        avg_loss_list.append(np.nan)
    
    avg_gain_list.append(first_avg_gain)
    avg_loss_list.append(first_avg_loss)
    
    # Apply Wilder's smoothing for subsequent values
    for i in range(period + 1, len(result)):
        new_avg_gain = (avg_gain_list[-1] * (period - 1) + gains.iloc[i]) / period
        new_avg_loss = (avg_loss_list[-1] * (period - 1) + losses.iloc[i]) / period
        avg_gain_list.append(new_avg_gain)
        avg_loss_list.append(new_avg_loss)
    
    # Convert to Series
    avg_gain = pd.Series(avg_gain_list, index=result.index)
    avg_loss = pd.Series(avg_loss_list, index=result.index)
    
    # Calculate RS and RSI
    # Avoid division by zero
    rs = avg_gain / avg_loss
    # Where avg_loss is 0, RS = inf, RSI = 100
    # Where avg_gain is 0, RS = 0, RSI = 0
    rsi = 100 - (100 / (1 + rs))
    
    # Handle edge cases
    rsi = rsi.replace([np.inf, -np.inf], np.nan)
    
    result[f'rsi_{period}'] = rsi
    
    logger.debug(f"Calculated RSI({period}) for {len(result)} rows")
    
    return result


def calculate_price_above_ma(df: pd.DataFrame, ma_period: int = 20, col: str = 'close') -> pd.DataFrame:
    """
    Check if price is above moving average.
    
    Uses previous day's MA to avoid future function (signal at index i uses MA from i-1).
    
    Args:
        df: DataFrame with OHLCV data
        ma_period: MA period for comparison (default: 20)
        col: Price column to compare (default: 'close')
        
    Returns:
        DataFrame with added price_above_ma_{ma_period} column (boolean)
        
    Raises:
        DataError: If required column missing
        
    Example:
        >>> df = calculate_price_above_ma(df, ma_period=20)
        >>> df['price_above_ma_20']  # True if close > MA_20
    """
    # Validate input
    if df.empty:
        logger.debug("Empty DataFrame passed to calculate_price_above_ma")
        return df.copy()
    
    if col not in df.columns:
        raise DataError(
            f"Required column '{col}' not found in DataFrame",
            {"available_columns": list(df.columns)}
        )
    
    # Create copy to avoid modifying original
    result = df.copy()
    
    # Calculate MA
    ma_col = f'ma_{ma_period}'
    result[ma_col] = result[col].rolling(window=ma_period).mean()
    
    # Shift MA by 1 to use previous day's MA (avoid future function)
    # Current price compared to previous MA
    result[f'price_above_ma_{ma_period}'] = result[col] > result[ma_col].shift(1)
    
    logger.debug(f"Calculated price above MA({ma_period}) for {len(result)} rows")
    
    return result


def calculate_ma_trend(df: pd.DataFrame, fast: int = 20, slow: int = 60, col: str = 'close') -> pd.DataFrame:
    """
    Detect MA trend by comparing fast MA to slow MA.
    
    Bullish trend: Fast MA > Slow MA
    Bearish trend: Fast MA < Slow MA
    
    Uses previous day's MA values to avoid future function.
    
    Args:
        df: DataFrame with OHLCV data
        fast: Fast MA period (default: 20)
        slow: Slow MA period (default: 60)
        col: Price column for MA calculation (default: 'close')
        
    Returns:
        DataFrame with added ma_trend_bullish column (boolean)
        
    Raises:
        DataError: If fast >= slow or invalid periods
        
    Example:
        >>> df = calculate_ma_trend(df, fast=20, slow=60)
        >>> df['ma_trend_bullish']  # True if MA_20 > MA_60
    """
    # Validate input
    if df.empty:
        logger.debug("Empty DataFrame passed to calculate_ma_trend")
        return df.copy()
    
    if col not in df.columns:
        raise DataError(
            f"Required column '{col}' not found in DataFrame",
            {"available_columns": list(df.columns)}
        )
    
    if fast >= slow:
        raise DataError(
            f"Fast MA period ({fast}) must be less than slow MA period ({slow})",
            {"fast": fast, "slow": slow}
        )
    
    # Create copy to avoid modifying original
    result = df.copy()
    
    # Calculate both MAs
    fast_ma_col = f'ma_{fast}'
    slow_ma_col = f'ma_{slow}'
    
    result[fast_ma_col] = result[col].rolling(window=fast).mean()
    result[slow_ma_col] = result[col].rolling(window=slow).mean()
    
    # Shift MAs by 1 to use previous day's values (avoid future function)
    result['ma_trend_bullish'] = result[fast_ma_col].shift(1) > result[slow_ma_col].shift(1)
    
    logger.debug(f"Calculated MA trend ({fast}/{slow}) for {len(result)} rows")
    
    return result


def calculate_5day_return(df: pd.DataFrame, period: int = 5, col: str = 'close') -> pd.DataFrame:
    """
    Calculate N-day return percentage.
    
    Return = (Close_now - Close_N_days_ago) / Close_N_days_ago
    
    Uses only historical prices (no future function).
    
    Args:
        df: DataFrame with OHLCV data
        period: Number of days for return calculation (default: 5)
        col: Price column to use (default: 'close')
        
    Returns:
        DataFrame with added return_{period}d column
        
    Raises:
        DataError: If required column missing or period invalid
        
    Example:
        >>> df = calculate_5day_return(df, period=5)
        >>> df['return_5d']  # 5-day return percentage (e.g., 0.05 = 5%)
    """
    # Validate input
    if df.empty:
        logger.debug("Empty DataFrame passed to calculate_5day_return")
        return df.copy()
    
    if col not in df.columns:
        raise DataError(
            f"Required column '{col}' not found in DataFrame",
            {"available_columns": list(df.columns)}
        )
    
    if period < 1:
        raise DataError(
            f"Return period must be >= 1",
            {"period": period}
        )
    
    # Create copy to avoid modifying original
    result = df.copy()
    
    # Calculate N-day return
    # Current close compared to close N days ago
    result[f'return_{period}d'] = (result[col] - result[col].shift(period)) / result[col].shift(period)
    
    logger.debug(f"Calculated {period}-day return for {len(result)} rows")
    
    return result


def calculate_relative_strength(df: pd.DataFrame, benchmark_df: pd.DataFrame, 
                                 period: int = 5, 
                                 stock_col: str = 'close', 
                                 bench_col: str = 'close') -> pd.DataFrame:
    """
    Calculate relative strength vs benchmark.
    
    Relative Strength = Stock Return - Benchmark Return
    
    Positive RS: Stock outperforms benchmark
    Negative RS: Stock underperforms benchmark
    
    Args:
        df: Stock DataFrame with OHLCV data
        benchmark_df: Benchmark DataFrame (e.g., CSI 300)
        period: Return period for comparison (default: 5)
        stock_col: Stock price column (default: 'close')
        bench_col: Benchmark price column (default: 'close')
        
    Returns:
        DataFrame with added relative_strength column
        
    Raises:
        DataError: If required columns missing
        
    Example:
        >>> df = calculate_relative_strength(stock_df, benchmark_df, period=20)
        >>> df['relative_strength']  # Positive if outperforming
    """
    # Validate input
    if df.empty:
        logger.debug("Empty DataFrame passed to calculate_relative_strength")
        return df.copy()
    
    if stock_col not in df.columns:
        raise DataError(
            f"Required column '{stock_col}' not found in stock DataFrame",
            {"available_columns": list(df.columns)}
        )
    
    if bench_col not in benchmark_df.columns:
        raise DataError(
            f"Required column '{bench_col}' not found in benchmark DataFrame",
            {"available_columns": list(benchmark_df.columns)}
        )
    
    # Create copy to avoid modifying original
    result = df.copy()
    
    # Calculate stock return
    stock_return = (result[stock_col] - result[stock_col].shift(period)) / result[stock_col].shift(period)
    
    # Calculate benchmark return separately, then align
    if 'date' in result.columns and 'date' in benchmark_df.columns:
        # Merge on date to align
        bench_with_dates = benchmark_df[['date', bench_col]].copy()
        merged = result[['date']].merge(bench_with_dates, on='date', how='left')
        # Calculate benchmark return
        bench_return = (merged[bench_col] - merged[bench_col].shift(period)) / merged[bench_col].shift(period)
        # Convert to array for alignment
        bench_return_values = bench_return.values
    else:
        # Assume same length and index - direct calculation
        bench_return_values = (benchmark_df[bench_col] - benchmark_df[bench_col].shift(period)) / benchmark_df[bench_col].shift(period)
    
    # Calculate relative strength (stock return - benchmark return)
    result['relative_strength'] = stock_return - bench_return_values
    
    logger.debug(f"Calculated relative strength for {len(result)} rows")
    
    return result


def apply_technical_filters(df: pd.DataFrame, 
                            benchmark_df: Optional[pd.DataFrame] = None,
                            ma_period: int = 20,
                            fast_ma: int = 20, 
                            slow_ma: int = 60,
                            rsi_period: int = 14,
                            rsi_min: float = 40.0,
                            rsi_max: float = 70.0,
                            return_period: int = 5,
                            max_return: float = 0.30) -> pd.DataFrame:
    """
    Apply all technical filters and return combined results.
    
    Filters:
    1. Price > MA(ma_period): Bullish price position
    2. Fast MA > Slow MA: Bullish trend
    3. RSI in range [rsi_min, rsi_max]: Not overbought
    4. N-day return < max_return: Not extended
    
    Args:
        df: DataFrame with OHLCV data
        benchmark_df: Optional benchmark DataFrame for relative strength
        ma_period: MA period for price position filter (default: 20)
        fast_ma: Fast MA period for trend filter (default: 20)
        slow_ma: Slow MA period for trend filter (default: 60)
        rsi_period: RSI period (default: 14)
        rsi_min: Minimum RSI for filter (default: 40)
        rsi_max: Maximum RSI for filter (default: 70)
        return_period: Return period for filter (default: 5)
        max_return: Maximum acceptable return (default: 0.30 = 30%)
        
    Returns:
        DataFrame with all indicator columns and filter results:
        - ma_20, ma_60: Moving averages
        - price_above_ma_20: Boolean filter
        - ma_trend_bullish: Boolean filter
        - rsi_14: RSI value
        - filter_rsi: Boolean (RSI in range)
        - return_5d: 5-day return
        - filter_5d_return: Boolean (return < 30%)
        - technical_score: Sum of passing filters (0-4)
        
    Raises:
        DataError: If required columns missing
        
    Example:
        >>> result = apply_technical_filters(df)
        >>> # Filter stocks passing all criteria
        >>> passing = result[result['technical_score'] == 4]
    """
    # Validate input
    if df.empty:
        logger.debug("Empty DataFrame passed to apply_technical_filters")
        return df.copy()
    
    if 'close' not in df.columns:
        raise DataError(
            "Required column 'close' not found in DataFrame",
            {"available_columns": list(df.columns)}
        )
    
    # Create copy to avoid modifying original
    result = df.copy()
    
    # Calculate all indicators
    
    # 1. Moving Averages
    result = calculate_ma(result, period=ma_period)
    result = calculate_ma(result, period=slow_ma)
    
    # 2. Price above MA filter
    result = calculate_price_above_ma(result, ma_period=ma_period)
    result[f'filter_price_above_ma'] = result[f'price_above_ma_{ma_period}']
    
    # 3. MA Trend filter
    if len(result) >= slow_ma:
        # Only apply if enough data
        result = calculate_ma_trend(result, fast=fast_ma, slow=slow_ma)
        result[f'filter_ma_trend'] = result['ma_trend_bullish']
    else:
        # Not enough data for slow MA
        result['ma_trend_bullish'] = np.nan
        result[f'filter_ma_trend'] = False
        logger.debug(f"Insufficient data ({len(result)} rows) for MA({slow_ma})")
    
    # 4. RSI and filter
    result = calculate_rsi(result, period=rsi_period)
    result[f'filter_rsi'] = (result[f'rsi_{rsi_period}'] >= rsi_min) & (result[f'rsi_{rsi_period}'] <= rsi_max)
    
    # 5. N-day return and filter
    result = calculate_5day_return(result, period=return_period)
    result[f'filter_{return_period}d_return'] = result[f'return_{return_period}d'] < max_return
    
    # 6. Calculate technical score (number of filters passing)
    filter_cols = [
        f'filter_price_above_ma',
        f'filter_ma_trend',
        f'filter_rsi',
        f'filter_{return_period}d_return'
    ]
    
    # Convert boolean to 1/0 and sum
    result['technical_score'] = 0
    for col in filter_cols:
        if col in result.columns:
            # Where filter is True, add 1; where False or NaN, add 0
            result['technical_score'] += result[col].fillna(False).astype(int)
    
    logger.info(f"Applied technical filters to {len(result)} rows")
    
    return result


# Convenience function names for common configurations
calculate_20day_ma = lambda df: calculate_ma(df, period=20)
calculate_60day_ma = lambda df: calculate_ma(df, period=60)
calculate_rsi_14 = lambda df: calculate_rsi(df, period=14)
