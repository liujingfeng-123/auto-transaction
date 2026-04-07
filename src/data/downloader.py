"""
AkShare data downloader module.
Downloads and caches Chinese A-share stock daily historical data.
"""

import time
import os
import sys
from datetime import datetime
from pathlib import Path
from typing import Optional
import pandas as pd
import akshare as ak

from utils.logger import get_logger
from utils.exceptions import DataError


# Initialize logger
logger = get_logger(__name__)

# Rate limiting configuration
MIN_REQUEST_INTERVAL = 3.0  # Minimum seconds between requests (AkShare limit)
_last_request_time: Optional[float] = None


def _enforce_rate_limit() -> None:
    """
    Enforce rate limiting between API requests.
    
    Ensures at least MIN_REQUEST_INTERVAL seconds between consecutive requests.
    Updates global _last_request_time after each call.
    """
    global _last_request_time
    
    current_time = time.time()
    
    if _last_request_time is not None:
        elapsed = current_time - _last_request_time
        if elapsed < MIN_REQUEST_INTERVAL:
            sleep_time = MIN_REQUEST_INTERVAL - elapsed
            logger.debug(f"Rate limiting: sleeping for {sleep_time:.2f}s")
            time.sleep(sleep_time)
    
    _last_request_time = time.time()


def _format_date(date_str: str) -> str:
    """
    Format date string to YYYYMMDD format required by AkShare.
    
    Args:
        date_str: Date string in various formats (YYYY-MM-DD, YYYY/MM/DD, YYYYMMDD)
        
    Returns:
        Date string in YYYYMMDD format
        
    Raises:
        DataError: If date format is invalid
    """
    # Already in YYYYMMDD format
    if len(date_str) == 8 and date_str.isdigit():
        return date_str
    
    # Try parsing common formats
    formats = ["%Y-%m-%d", "%Y/%m/%d", "%Y%m%d"]
    
    for fmt in formats:
        try:
            dt = datetime.strptime(date_str, fmt)
            return dt.strftime("%Y%m%d")
        except ValueError:
            continue
    
    raise DataError(
        f"Invalid date format: {date_str}",
        {"supported_formats": ["YYYY-MM-DD", "YYYY/MM/DD", "YYYYMMDD"]}
    )


def _download_with_retry(
    symbol: str,
    start_date: str,
    end_date: str,
    max_retries: int = 3,
    adjust: str = "qfq"
) -> pd.DataFrame:
    """
    Download stock data with exponential backoff retry logic.
    
    Args:
        symbol: Stock symbol (6-digit code without market prefix, e.g., "000001")
        start_date: Start date in YYYYMMDD format
        end_date: End date in YYYYMMDD format
        max_retries: Maximum number of retry attempts (default: 3)
        adjust: Price adjustment type ('qfq'=forward, 'hfq'=backward, ''=no adjustment)
        
    Returns:
        DataFrame with stock historical data
        
    Raises:
        DataError: If all retry attempts fail
    """
    retry_intervals = [1, 2, 4]  # Exponential backoff: 1s, 2s, 4s
    
    for attempt in range(max_retries):
        try:
            # Enforce rate limit before each request
            _enforce_rate_limit()
            
            logger.info(
                f"Downloading data for {symbol} from {start_date} to {end_date} "
                f"(attempt {attempt + 1}/{max_retries})"
            )
            
            # Call AkShare API
            df = ak.stock_zh_a_hist(
                symbol=symbol,
                period="daily",
                start_date=start_date,
                end_date=end_date,
                adjust=adjust
            )
            
            if df.empty:
                raise DataError(
                    f"Empty data returned for {symbol}",
                    {"symbol": symbol, "start_date": start_date, "end_date": end_date}
                )
            
            logger.info(f"Successfully downloaded {len(df)} records for {symbol}")
            return df
            
        except Exception as e:
            if attempt < max_retries - 1:
                sleep_time = retry_intervals[attempt]
                logger.warning(
                    f"Download failed (attempt {attempt + 1}/{max_retries}): {e}. "
                    f"Retrying in {sleep_time}s..."
                )
                time.sleep(sleep_time)
            else:
                # Final attempt failed
                raise DataError(
                    f"Failed to download data for {symbol} after {max_retries} attempts",
                    {
                        "symbol": symbol,
                        "start_date": start_date,
                        "end_date": end_date,
                        "error": str(e),
                        "attempts": max_retries
                    }
                )


def _standardize_columns(df: pd.DataFrame) -> pd.DataFrame:
    """
    Standardize DataFrame columns to expected format.
    
    AkShare returns columns in Chinese, this function converts them to English.
    
    Args:
        df: Raw DataFrame from AkShare
        
    Returns:
        DataFrame with standardized column names: date, open, high, low, close, volume
    """
    # Column mapping (AkShare Chinese -> English)
    column_map = {
        "日期": "date",
        "开盘": "open",
        "收盘": "close",
        "最高": "high",
        "最低": "low",
        "成交量": "volume",
        "成交额": "amount",
        "振幅": "amplitude",
        "涨跌幅": "change_pct",
        "涨跌额": "change_amount",
        "换手率": "turnover_rate"
    }
    
    # Rename columns
    df = df.rename(columns=column_map)
    
    # Ensure date column is datetime
    if "date" in df.columns:
        df["date"] = pd.to_datetime(df["date"])
    
    # Select only required columns for basic OHLCV data
    required_columns = ["date", "open", "high", "low", "close", "volume"]
    
    # Check if all required columns exist
    missing_columns = [col for col in required_columns if col not in df.columns]
    if missing_columns:
        raise DataError(
            f"Missing required columns in downloaded data",
            {"missing_columns": missing_columns, "available_columns": list(df.columns)}
        )
    
    # Return only required columns
    df = df[required_columns].copy()
    
    # Sort by date
    df = df.sort_values("date").reset_index(drop=True)
    
    return df


def _save_to_csv(df: pd.DataFrame, symbol: str, data_dir: str = "data") -> str:
    """
    Save DataFrame to CSV file.
    
    Args:
        df: DataFrame to save
        symbol: Stock symbol for file naming
        data_dir: Directory for data storage (default: "data")
        
    Returns:
        Path to saved CSV file
        
    Raises:
        DataError: If save operation fails
    """
    # Ensure data directory exists
    abs_data_dir = os.path.abspath(data_dir)
    if not os.path.exists(abs_data_dir):
        os.makedirs(abs_data_dir, exist_ok=True)
        logger.info(f"Created data directory: {abs_data_dir}")
    
    # Generate file path
    file_path = os.path.join(abs_data_dir, f"{symbol}_daily.csv")
    
    try:
        # Save to CSV
        df.to_csv(file_path, index=False, encoding="utf-8")
        logger.info(f"Saved {len(df)} records to {file_path}")
        return file_path
    except Exception as e:
        raise DataError(
            f"Failed to save data to CSV",
            {"symbol": symbol, "file_path": file_path, "error": str(e)}
        )


def download_daily_data(
    symbol: str,
    start_date: str,
    end_date: str,
    adjust: str = "qfq",
    save: bool = True,
    data_dir: str = "data"
) -> pd.DataFrame:
    """
    Download Chinese A-share stock daily historical data.
    
    Downloads OHLCV data for a specified stock and date range with:
    - Retry logic (3 attempts with exponential backoff)
    - Rate limiting (3+ seconds between requests)
    - Optional CSV caching
    
    Args:
        symbol: Stock symbol (6-digit code, e.g., "000001" for Ping An Bank)
        start_date: Start date (YYYY-MM-DD, YYYY/MM/DD, or YYYYMMDD format)
        end_date: End date (YYYY-MM-DD, YYYY/MM/DD, or YYYYMMDD format)
        adjust: Price adjustment type:
            - 'qfq': Forward adjusted (前复权) - recommended for backtesting
            - 'hfq': Backward adjusted (后复权)
            - '': No adjustment (不复权)
        save: Whether to save data to CSV (default: True)
        data_dir: Directory for data storage (default: "data")
        
    Returns:
        DataFrame with columns: date, open, high, low, close, volume
        
    Raises:
        DataError: If download fails after retries or data is invalid
        
    Example:
        >>> df = download_daily_data("000001", "2023-01-01", "2023-12-31")
        >>> print(df.head())
           date   open   high    low  close    volume
        0 2023-01-03  13.22  13.45  13.17  13.42  1127097
        1 2023-01-04  13.40  13.62  13.35  13.55  1019036
    """
    logger.info(
        f"Starting download for {symbol}: {start_date} to {end_date} "
        f"(adjust={adjust})"
    )
    
    # Format dates
    start_date_fmt = _format_date(start_date)
    end_date_fmt = _format_date(end_date)
    
    # Download with retry
    raw_df = _download_with_retry(
        symbol=symbol,
        start_date=start_date_fmt,
        end_date=end_date_fmt,
        adjust=adjust
    )
    
    # Standardize columns
    std_df = _standardize_columns(raw_df)
    
    # Save to CSV if requested
    if save:
        file_path = _save_to_csv(std_df, symbol, data_dir)
        logger.info(f"Data cached at: {file_path}")
    
    logger.info(
        f"Download complete: {len(std_df)} records, "
        f"date range: {std_df['date'].min()} to {std_df['date'].max()}"
    )
    
    return std_df


def get_last_request_time() -> Optional[float]:
    """
    Get the timestamp of the last API request.
    
    Useful for testing rate limiting behavior.
    
    Returns:
        Timestamp of last request, or None if no requests made
    """
    return _last_request_time


def reset_rate_limit() -> None:
    """
    Reset rate limiting state.
    
    Useful for testing to clear the request timestamp.
    """
    global _last_request_time
    _last_request_time = None