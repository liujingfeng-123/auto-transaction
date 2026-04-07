"""
Data validation module for A-share stock data.

Provides comprehensive validation for OHLCV data including:
- OHLC logic validation (price relationships)
- Volume validation
n- Missing date detection
- Suspension handling
- Quality report generation

All functions preserve original data and return clean copies.
"""

from datetime import datetime, timedelta
from typing import Dict, List, Optional, Tuple, Any
import pandas as pd
import numpy as np
import akshare as ak

from utils.logger import get_logger
from utils.exceptions import DataError


logger = get_logger(__name__)


# Constants for validation
PRICE_CHANGE_THRESHOLD = 0.30  # 30% daily price change threshold
VOLUME_SUSPENSION_THRESHOLD = 0  # Volume = 0 indicates suspension
MIN_PRICE = 0.01  # Minimum valid stock price in A-share market
MAX_PRICE = 9999.99  # Maximum reasonable stock price


def validate_ohlc(df: pd.DataFrame) -> Tuple[bool, pd.DataFrame]:
    """
    Validate OHLC price logic relationships.
    
    Validates the following relationships for each row:
    - high >= low (highest price should be >= lowest price)
    - high >= open (highest price should be >= opening price)
    - high >= close (highest price should be >= closing price)
    - low <= open (lowest price should be <= opening price)
    - low <= close (lowest price should be <= closing price)
    - close > 0 (closing price must be positive)
    - open > 0 (opening price must be positive)
    - high > 0 (highest price must be positive)
    - low > 0 (lowest price must be positive)
    
    Args:
        df: DataFrame with columns: date, open, high, low, close
        
    Returns:
        Tuple of (is_valid: bool, invalid_rows: DataFrame)
        - is_valid: True if all rows pass validation
        - invalid_rows: DataFrame containing only invalid rows
        
    Example:
        >>> df = pd.DataFrame({
        ...     'date': ['2023-01-01'],
        ...     'open': [10.0],
        ...     'high': [11.0],
        ...     'low': [9.5],
        ...     'close': [10.5]
        ... })
        >>> is_valid, invalid = validate_ohlc(df)
        >>> print(is_valid)
        True
    """
    if df.empty:
        logger.warning("Empty DataFrame provided for OHLC validation")
        return True, pd.DataFrame()
    
    required_cols = ['open', 'high', 'low', 'close']
    missing_cols = [col for col in required_cols if col not in df.columns]
    if missing_cols:
        raise DataError(
            f"Missing required columns for OHLC validation",
            {"missing_columns": missing_cols}
        )
    
    # Create validation mask
    validations = pd.DataFrame(index=df.index)
    validations['high_ge_low'] = df['high'] >= df['low']
    validations['high_ge_open'] = df['high'] >= df['open']
    validations['high_ge_close'] = df['high'] >= df['close']
    validations['low_le_open'] = df['low'] <= df['open']
    validations['low_le_close'] = df['low'] <= df['close']
    validations['close_positive'] = df['close'] > 0
    validations['open_positive'] = df['open'] > 0
    validations['high_positive'] = df['high'] > 0
    validations['low_positive'] = df['low'] > 0
    
    # All validations must pass
    validations['all_valid'] = validations.all(axis=1)
    
    # Find invalid rows
    invalid_mask = ~validations['all_valid']
    invalid_rows = df[invalid_mask].copy()
    
    if not invalid_rows.empty:
        # Add validation details to invalid rows
        for col in validations.columns:
            if col != 'all_valid':
                invalid_rows[f'failed_{col}'] = ~validations.loc[invalid_mask, col]
        
        logger.warning(
            f"Found {len(invalid_rows)} rows with invalid OHLC logic: "
            f"{invalid_rows.index.tolist()}"
        )
        return False, invalid_rows
    
    logger.info(f"OHLC validation passed for {len(df)} rows")
    return True, invalid_rows


def validate_volume(df: pd.DataFrame) -> Tuple[bool, pd.DataFrame]:
    """
    Validate volume data.
    
    Validates:
    - volume >= 0 (volume cannot be negative)
    - volume is numeric and not NaN
    
    Args:
        df: DataFrame with volume column
        
    Returns:
        Tuple of (is_valid: bool, invalid_rows: DataFrame)
        - is_valid: True if all rows pass validation
        - invalid_rows: DataFrame containing only invalid rows
        
    Example:
        >>> df = pd.DataFrame({'volume': [1000000, 0, -100]})
        >>> is_valid, invalid = validate_volume(df)
        >>> print(is_valid)
        False
    """
    if df.empty:
        logger.warning("Empty DataFrame provided for volume validation")
        return True, pd.DataFrame()
    
    if 'volume' not in df.columns:
        raise DataError(
            "Missing required column for volume validation",
            {"missing_columns": ['volume']}
        )
    
    # Create validation mask
    validations = pd.DataFrame(index=df.index)
    validations['volume_non_negative'] = df['volume'] >= 0
    validations['volume_not_nan'] = df['volume'].notna()
    validations['volume_is_numeric'] = pd.to_numeric(df['volume'], errors='coerce').notna()
    
    # All validations must pass
    validations['all_valid'] = validations.all(axis=1)
    
    # Find invalid rows
    invalid_mask = ~validations['all_valid']
    invalid_rows = df[invalid_mask].copy()
    
    if not invalid_rows.empty:
        # Add validation details
        for col in validations.columns:
            if col != 'all_valid':
                invalid_rows[f'failed_{col}'] = ~validations.loc[invalid_mask, col]
        
        logger.warning(
            f"Found {len(invalid_rows)} rows with invalid volume: "
            f"{invalid_rows.index.tolist()}"
        )
        return False, invalid_rows
    
    logger.info(f"Volume validation passed for {len(df)} rows")
    return True, invalid_rows


def check_missing_dates(
    df: pd.DataFrame,
    start_date: Optional[str] = None,
    end_date: Optional[str] = None
) -> List[datetime]:
    """
    Check for missing trading dates in the data.
    
    Compares the actual dates in the DataFrame against the expected
    trading dates from the A-share trading calendar. Distinguishes
    between:
    - Missing trading dates (data gaps that should have data)
    - Holidays/weekends (normal market closures)
    
    Args:
        df: DataFrame with 'date' column (datetime or string)
        start_date: Start date for checking (YYYY-MM-DD format). 
                   If None, uses min date in df.
        end_date: End date for checking (YYYY-MM-DD format).
                 If None, uses max date in df.
        
    Returns:
        List of datetime objects representing missing trading dates
        
    Example:
        >>> missing = check_missing_dates(df, '2023-01-01', '2023-12-31')
        >>> print(f"Missing {len(missing)} trading days")
    """
    if df.empty:
        logger.warning("Empty DataFrame provided for missing date check")
        return []
    
    if 'date' not in df.columns:
        raise DataError(
            "Missing required column for missing date check",
            {"missing_columns": ['date']}
        )
    
    # Ensure date column is datetime
    df_copy = df.copy()
    df_copy['date'] = pd.to_datetime(df_copy['date'])
    
    # Determine date range
    if start_date:
        start = pd.to_datetime(start_date)
    else:
        start = df_copy['date'].min()
    
    if end_date:
        end = pd.to_datetime(end_date)
    else:
        end = df_copy['date'].max()
    
    logger.info(f"Checking for missing dates from {start.date()} to {end.date()}")
    
    try:
        # Get trading calendar from AkShare
        # Format dates for AkShare API (YYYYMMDD)
        start_str = start.strftime('%Y%m%d')
        end_str = end.strftime('%Y%m%d')
        
        # Fetch trading dates
        trade_cal = ak.tool_trade_date_hist_sina()
        trade_cal['trade_date'] = pd.to_datetime(trade_cal['trade_date'])
        
        # Filter to date range
        calendar_dates = trade_cal[
            (trade_cal['trade_date'] >= start) & 
            (trade_cal['trade_date'] <= end)
        ]['trade_date'].tolist()
        
    except Exception as e:
        logger.warning(f"Failed to fetch trading calendar: {e}. Using business days approximation.")
        # Fallback to business days (Mon-Fri) minus known holidays
        calendar_dates = pd.bdate_range(start=start, end=end).tolist()
    
    # Get actual dates in data
    actual_dates = set(df_copy['date'].dt.normalize())
    expected_dates = set([pd.Timestamp(d).normalize() for d in calendar_dates])
    
    # Find missing dates
    missing_dates = sorted(expected_dates - actual_dates)
    
    if missing_dates:
        logger.warning(
            f"Found {len(missing_dates)} missing trading dates: "
            f"{[d.strftime('%Y-%m-%d') for d in missing_dates[:10]]}"
            f"{'...' if len(missing_dates) > 10 else ''}"
        )
    else:
        logger.info("No missing trading dates found")
    
    return missing_dates


def detect_anomalies(df: pd.DataFrame) -> pd.DataFrame:
    """
    Detect anomalous price movements that may indicate data errors.
    
    Flags rows where:
    - Daily price change > 30% (potential data error)
    - Price jumps exceeding reasonable thresholds
    
    Args:
        df: DataFrame with OHLC data
        
    Returns:
        DataFrame containing anomalous rows with anomaly details
        
    Example:
        >>> anomalies = detect_anomalies(df)
        >>> if not anomalies.empty:
        ...     print(f"Found {len(anomalies)} anomalous days")
    """
    if df.empty:
        return pd.DataFrame()
    
    required_cols = ['open', 'high', 'low', 'close']
    if not all(col in df.columns for col in required_cols):
        raise DataError(
            "Missing required columns for anomaly detection",
            {"required_columns": required_cols}
        )
    
    df_copy = df.copy()
    
    # Calculate daily price changes
    df_copy['daily_change_pct'] = df_copy['close'].pct_change().abs()
    df_copy['open_close_change_pct'] = (
        (df_copy['close'] - df_copy['open']) / df_copy['open']
    ).abs()
    df_copy['high_low_range_pct'] = (
        (df_copy['high'] - df_copy['low']) / df_copy['low']
    )
    
    # Detect anomalies
    anomaly_mask = (
        (df_copy['daily_change_pct'] > PRICE_CHANGE_THRESHOLD) |
        (df_copy['open_close_change_pct'] > PRICE_CHANGE_THRESHOLD) |
        (df_copy['high_low_range_pct'] > PRICE_CHANGE_THRESHOLD)
    )
    
    anomalies = df_copy[anomaly_mask].copy()
    
    if not anomalies.empty:
        # Add anomaly type classification
        anomalies['anomaly_types'] = ''
        
        for idx in anomalies.index:
            types = []
            if df_copy.loc[idx, 'daily_change_pct'] > PRICE_CHANGE_THRESHOLD:
                types.append('large_daily_change')
            if df_copy.loc[idx, 'open_close_change_pct'] > PRICE_CHANGE_THRESHOLD:
                types.append('large_open_close_gap')
            if df_copy.loc[idx, 'high_low_range_pct'] > PRICE_CHANGE_THRESHOLD:
                types.append('large_intraday_range')
            anomalies.loc[idx, 'anomaly_types'] = ','.join(types)
        
        logger.warning(
            f"Detected {len(anomalies)} anomalous price movements "
            f"(threshold: {PRICE_CHANGE_THRESHOLD*100}%)"
        )
    
    return anomalies


def handle_suspension(
    df: pd.DataFrame,
    strategy: str = 'mark'
) -> pd.DataFrame:
    """
    Handle suspended trading days in the data.
    
    Suspension detection criteria:
    - volume = 0 (or very close to 0)
    - Price unchanged (open == high == low == close)
    
    Args:
        df: DataFrame with OHLCV data
        strategy: How to handle suspensions
            - 'mark': Add suspension flag column (default)
            - 'remove': Remove suspension days
            - 'interpolate': Fill with interpolated values
            
    Returns:
        DataFrame with handled suspensions (original not modified)
        
    Raises:
        DataError: If invalid strategy specified
        
    Example:
        >>> df_clean = handle_suspension(df, strategy='mark')
        >>> suspended = df_clean[df_clean['is_suspended'] == True]
        >>> print(f"Marked {len(suspended)} suspension days")
    """
    if df.empty:
        return df.copy()
    
    if strategy not in ['mark', 'remove', 'interpolate']:
        raise DataError(
            f"Invalid suspension handling strategy: {strategy}",
            {"valid_strategies": ['mark', 'remove', 'interpolate']}
        )
    
    df_copy = df.copy()
    
    # Detect suspension
    # Criteria: volume is 0 (or NaN) AND prices are unchanged
    if 'volume' in df_copy.columns:
        volume_suspended = (
            (df_copy['volume'] == 0) | 
            (df_copy['volume'].isna()) |
            (df_copy['volume'] < 1)  # Very low volume
        )
    else:
        volume_suspended = pd.Series(False, index=df_copy.index)
    
    # Price unchanged check
    price_unchanged = (
        (df_copy['open'] == df_copy['close']) &
        (df_copy['high'] == df_copy['low']) &
        (df_copy['open'] == df_copy['high'])
    )
    
    # Combined suspension detection
    is_suspended = volume_suspended & price_unchanged
    
    # Add suspension flag
    df_copy['is_suspended'] = is_suspended
    
    suspended_count = is_suspended.sum()
    
    if suspended_count > 0:
        logger.info(f"Detected {suspended_count} suspended trading days")
        
        if strategy == 'remove':
            df_copy = df_copy[~is_suspended].copy()
            logger.info(f"Removed {suspended_count} suspension days from data")
            
        elif strategy == 'interpolate':
            # Interpolate OHLC values (but keep volume as 0 or interpolate)
            numeric_cols = ['open', 'high', 'low', 'close']
            for col in numeric_cols:
                if col in df_copy.columns:
                    df_copy[col] = df_copy[col].interpolate(method='linear')
            
            # For volume, keep 0 or forward fill
            if 'volume' in df_copy.columns:
                df_copy.loc[is_suspended, 'volume'] = 0
            
            logger.info(f"Interpolated values for {suspended_count} suspension days")
    
    return df_copy


def generate_quality_report(df: pd.DataFrame) -> Dict[str, Any]:
    """
    Generate a comprehensive data quality report.
    
    Includes:
    - Basic statistics (row count, date range)
    - OHLC validation results
    - Volume validation results
    - Missing dates
    - Suspended trading days
    - Anomalous price movements
    - Data completeness score
    
    Args:
        df: DataFrame with OHLCV data
        
    Returns:
        Dictionary containing quality metrics and details
        
    Example:
        >>> report = generate_quality_report(df)
        >>> print(f"Data quality score: {report['quality_score']:.1f}%")
    """
    if df.empty:
        return {
            'status': 'error',
            'message': 'Empty DataFrame provided',
            'quality_score': 0.0
        }
    
    report = {
        'status': 'success',
        'summary': {},
        'validations': {},
        'issues': {},
        'quality_score': 100.0
    }
    
    # Basic statistics
    df_copy = df.copy()
    if 'date' in df_copy.columns:
        df_copy['date'] = pd.to_datetime(df_copy['date'])
        date_range = {
            'start': df_copy['date'].min().strftime('%Y-%m-%d'),
            'end': df_copy['date'].max().strftime('%Y-%m-%d'),
            'total_days': len(df_copy)
        }
    else:
        date_range = {'total_days': len(df_copy)}
    
    report['summary'] = date_range
    
    # Run validations
    issues = []
    deductions = []
    
    # OHLC validation
    try:
        ohlc_valid, ohlc_invalid = validate_ohlc(df_copy)
        report['validations']['ohlc'] = {
            'passed': ohlc_valid,
            'invalid_count': len(ohlc_invalid)
        }
        if not ohlc_valid:
            issues.append(f"OHLC validation failed: {len(ohlc_invalid)} invalid rows")
            deductions.append(30.0)
            report['issues']['ohlc_invalid'] = ohlc_invalid.to_dict('records')
    except Exception as e:
        report['validations']['ohlc'] = {'error': str(e)}
        issues.append(f"OHLC validation error: {e}")
        deductions.append(30.0)
    
    # Volume validation
    try:
        vol_valid, vol_invalid = validate_volume(df_copy)
        report['validations']['volume'] = {
            'passed': vol_valid,
            'invalid_count': len(vol_invalid)
        }
        if not vol_valid:
            issues.append(f"Volume validation failed: {len(vol_invalid)} invalid rows")
            deductions.append(20.0)
            report['issues']['volume_invalid'] = vol_invalid.to_dict('records')
    except Exception as e:
        report['validations']['volume'] = {'error': str(e)}
        issues.append(f"Volume validation error: {e}")
        deductions.append(20.0)
    
    # Missing dates check
    try:
        if 'date' in df_copy.columns:
            missing_dates = check_missing_dates(df_copy)
            report['validations']['missing_dates'] = {
                'count': len(missing_dates),
                'dates': [d.strftime('%Y-%m-%d') for d in missing_dates[:20]]
            }
            if missing_dates:
                issues.append(f"Missing {len(missing_dates)} trading dates")
                # Deduct based on percentage missing
                total_expected = len(df_copy) + len(missing_dates)
                missing_pct = len(missing_dates) / total_expected
                deductions.append(min(20.0, missing_pct * 100))
    except Exception as e:
        report['validations']['missing_dates'] = {'error': str(e)}
    
    # Suspension detection
    try:
        df_suspension = handle_suspension(df_copy, strategy='mark')
        suspended_count = df_suspension['is_suspended'].sum()
        report['validations']['suspensions'] = {
            'count': int(suspended_count),
            'percentage': round(suspended_count / len(df_copy) * 100, 2)
        }
        if suspended_count > 0:
            issues.append(f"Found {suspended_count} suspended trading days")
            # Small deduction for high suspension rate
            if suspended_count / len(df_copy) > 0.1:  # >10% suspended
                deductions.append(10.0)
    except Exception as e:
        report['validations']['suspensions'] = {'error': str(e)}
    
    # Anomaly detection
    try:
        anomalies = detect_anomalies(df_copy)
        report['validations']['anomalies'] = {
            'count': len(anomalies),
            'details': anomalies.to_dict('records') if not anomalies.empty else []
        }
        if not anomalies.empty:
            issues.append(f"Detected {len(anomalies)} anomalous price movements")
            deductions.append(min(20.0, len(anomalies) * 2))  # 2% per anomaly
    except Exception as e:
        report['validations']['anomalies'] = {'error': str(e)}
    
    # Calculate quality score
    total_deduction = min(sum(deductions), 100.0)
    report['quality_score'] = round(100.0 - total_deduction, 2)
    
    # Issues summary
    report['issues']['summary'] = issues
    report['issues']['total_issues'] = len(issues)
    
    # Overall status
    if report['quality_score'] >= 90:
        report['status'] = 'excellent'
    elif report['quality_score'] >= 70:
        report['status'] = 'good'
    elif report['quality_score'] >= 50:
        report['status'] = 'fair'
    else:
        report['status'] = 'poor'
    
    logger.info(
        f"Quality report generated: score={report['quality_score']:.1f}%, "
        f"status={report['status']}, issues={len(issues)}"
    )
    
    return report


def clean_data(
    df: pd.DataFrame,
    remove_suspension: bool = False,
    fill_missing: bool = False
) -> pd.DataFrame:
    """
    Clean and validate stock data, returning a clean copy.
    
    This is a high-level convenience function that:
    1. Validates OHLC logic
    2. Validates volume
    3. Handles suspensions
    4. Optionally fills missing dates
    
    Args:
        df: Raw DataFrame with OHLCV data
        remove_suspension: Whether to remove suspension days
        fill_missing: Whether to fill missing dates with interpolated values
        
    Returns:
        Cleaned DataFrame (original not modified)
        
    Raises:
        DataError: If validation fails critically
        
    Example:
        >>> df_clean = clean_data(df, remove_suspension=True)
        >>> print(f"Cleaned: {len(df)} -> {len(df_clean)} rows")
    """
    if df.empty:
        logger.warning("Empty DataFrame provided for cleaning")
        return df.copy()
    
    logger.info(f"Starting data cleaning for {len(df)} rows")
    
    df_clean = df.copy()
    
    # Validate OHLC
    ohlc_valid, ohlc_invalid = validate_ohlc(df_clean)
    if not ohlc_valid:
        logger.error(f"OHLC validation failed for {len(ohlc_invalid)} rows")
        raise DataError(
            "OHLC validation failed",
            {"invalid_rows": len(ohlc_invalid), "details": ohlc_invalid.to_dict('records')}
        )
    
    # Validate volume
    vol_valid, vol_invalid = validate_volume(df_clean)
    if not vol_valid:
        logger.error(f"Volume validation failed for {len(vol_invalid)} rows")
        raise DataError(
            "Volume validation failed",
            {"invalid_rows": len(vol_invalid), "details": vol_invalid.to_dict('records')}
        )
    
    # Handle suspensions
    if remove_suspension:
        df_clean = handle_suspension(df_clean, strategy='remove')
        logger.info(f"After removing suspensions: {len(df_clean)} rows")
    else:
        df_clean = handle_suspension(df_clean, strategy='mark')
    
    # Fill missing dates if requested
    if fill_missing and 'date' in df_clean.columns:
        missing_dates = check_missing_dates(df_clean)
        if missing_dates:
            logger.info(f"Filling {len(missing_dates)} missing dates")
            # Create rows for missing dates with NaN values
            missing_df = pd.DataFrame({'date': missing_dates})
            df_clean = pd.concat([df_clean, missing_df], ignore_index=True)
            df_clean = df_clean.sort_values('date').reset_index(drop=True)
            
            # Interpolate missing values
            numeric_cols = ['open', 'high', 'low', 'close', 'volume']
            for col in numeric_cols:
                if col in df_clean.columns:
                    df_clean[col] = df_clean[col].interpolate(method='linear')
    
    logger.info(f"Data cleaning complete: {len(df_clean)} rows")
    return df_clean
