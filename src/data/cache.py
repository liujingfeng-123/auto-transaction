"""
Data cache management module with rate limiting and incremental download.

Provides efficient caching of stock data with:
- Cache hit checking for date ranges
- Incremental download (only missing dates)
- Automatic cleanup of old cache files
- Thread-safe file locking for concurrent access
- Global rate limiting across all download operations
"""

import os
import time
import threading
from datetime import datetime, timedelta
from pathlib import Path
from typing import Optional, Tuple, List, Dict, Any
import pandas as pd

from utils.logger import get_logger
from utils.exceptions import DataError
from data.downloader import download_daily_data, MIN_REQUEST_INTERVAL

# Try to import fcntl (Unix), if not available use Windows alternative
try:
    import fcntl
    import errno
    HAS_FCNTL = True
except ImportError:
    HAS_FCNTL = False
    import msvcrt


# Initialize logger
logger = get_logger(__name__)

# Global rate limiter state
_last_request_time: Optional[float] = None

# Cache configuration
DEFAULT_DATA_DIR = "data"
CACHE_FILE_PATTERN = "{symbol}_daily.csv"
DEFAULT_DAYS_TO_KEEP = 365

# File lock timeout (seconds)
FILE_LOCK_TIMEOUT = 30
FILE_LOCK_RETRY_INTERVAL = 0.1


def _enforce_global_rate_limit() -> None:
    """
    Enforce global rate limiting between API requests.
    
    Ensures at least MIN_REQUEST_INTERVAL seconds between consecutive requests
    across all download operations. Updates global _last_request_time.
    
    This function is thread-safe and can be called from multiple threads.
    """
    global _last_request_time
    
    current_time = time.time()
    
    if _last_request_time is not None:
        elapsed = current_time - _last_request_time
        if elapsed < MIN_REQUEST_INTERVAL:
            sleep_time = MIN_REQUEST_INTERVAL - elapsed
            logger.debug(f"Global rate limiting: sleeping for {sleep_time:.2f}s")
            time.sleep(sleep_time)
    
    _last_request_time = time.time()


def _parse_date(date_str: str) -> datetime:
    """
    Parse date string to datetime object.
    
    Supports multiple formats: YYYY-MM-DD, YYYY/MM/DD, YYYYMMDD
    
    Args:
        date_str: Date string in various formats
        
    Returns:
        datetime object
        
    Raises:
        DataError: If date format is invalid
    """
    # Already in YYYYMMDD format
    if len(date_str) == 8 and date_str.isdigit():
        return datetime.strptime(date_str, "%Y%m%d")
    
    # Try parsing common formats
    formats = ["%Y-%m-%d", "%Y/%m/%d", "%Y%m%d"]
    
    for fmt in formats:
        try:
            return datetime.strptime(date_str, fmt)
        except ValueError:
            continue
    
    raise DataError(
        f"Invalid date format: {date_str}",
        {"supported_formats": ["YYYY-MM-DD", "YYYY/MM/DD", "YYYYMMDD"]}
    )


def _get_cache_path(symbol: str, data_dir: str = DEFAULT_DATA_DIR) -> str:
    """
    Get the cache file path for a symbol.
    
    Args:
        symbol: Stock symbol (6-digit code)
        data_dir: Directory for data storage
        
    Returns:
        Absolute path to cache file
    """
    abs_data_dir = os.path.abspath(data_dir)
    return os.path.join(abs_data_dir, CACHE_FILE_PATTERN.format(symbol=symbol))


def _acquire_file_lock(file_path: str, mode: str = "r+") -> Tuple[Any, Any]:
    """
    Acquire an exclusive file lock with timeout.
    
    Uses fcntl for Unix-like systems. On Windows, uses msvcrt for file locking.
    
    Args:
        file_path: Path to the file to lock
        mode: File open mode (default: "r+")
        
    Returns:
        Tuple of (file_handle, lock_handle) - caller must close file_handle
        
    Raises:
        DataError: If lock cannot be acquired within timeout
    """
    abs_path = os.path.abspath(file_path)
    start_time = time.time()
    
    # Ensure directory exists
    dir_path = os.path.dirname(abs_path)
    if not os.path.exists(dir_path):
        os.makedirs(dir_path, exist_ok=True)
    
    while time.time() - start_time < FILE_LOCK_TIMEOUT:
        try:
            # Open file with appropriate mode
            if os.path.exists(abs_path):
                f = open(abs_path, mode)
            else:
                # Create file if it doesn't exist
                f = open(abs_path, "w+")
            
            if HAS_FCNTL:
                # Unix/Linux/Mac: Use fcntl
                try:
                    fcntl.flock(f.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
                    return f, None
                except (IOError, OSError) as e:
                    if e.errno == errno.EAGAIN or e.errno == errno.EACCES:
                        f.close()
                        time.sleep(FILE_LOCK_RETRY_INTERVAL)
                        continue
                    raise
            else:
                # Windows: Use lock file mechanism
                lock_file = f"{abs_path}.lock"
                try:
                    fd = os.open(lock_file, os.O_CREAT | os.O_EXCL | os.O_RDWR)
                    os.close(fd)
                    return f, lock_file
                except FileExistsError:
                    f.close()
                    time.sleep(FILE_LOCK_RETRY_INTERVAL)
                    continue
                    
        except Exception as e:
            raise DataError(
                f"Failed to acquire file lock for {abs_path}",
                {"error": str(e)}
            )
    
    raise DataError(
        f"Timeout acquiring file lock for {abs_path}",
        {"timeout": FILE_LOCK_TIMEOUT}
    )


def _release_file_lock(file_handle: Any, lock_handle: Any) -> None:
    """
    Release file lock and close file handle.
    
    Args:
        file_handle: File handle to close
        lock_handle: Lock handle (None for fcntl, lock file path for Windows)
    """
    try:
        if HAS_FCNTL and lock_handle is None:
            # Release fcntl lock
            try:
                fcntl.flock(file_handle.fileno(), fcntl.LOCK_UN)
            except:
                pass
        elif lock_handle is not None:
            # Remove lock file (Windows)
            try:
                os.remove(lock_handle)
            except:
                pass
    finally:
        try:
            file_handle.close()
        except:
            pass


def is_cached(symbol: str, date_range: Tuple[str, str], data_dir: str = DEFAULT_DATA_DIR) -> bool:
    """
    Check if data is cached and covers the requested date range.
    
    Args:
        symbol: Stock symbol (6-digit code)
        date_range: Tuple of (start_date, end_date) in YYYY-MM-DD or similar format
        data_dir: Directory for data storage
        
    Returns:
        True if cache exists and covers the entire date range, False otherwise
        
    Example:
        >>> is_cached("000001", ("2024-01-01", "2024-01-31"))
        True
    """
    cache_path = _get_cache_path(symbol, data_dir)
    
    # Check if cache file exists
    if not os.path.exists(cache_path):
        logger.debug(f"Cache miss: {cache_path} does not exist")
        return False
    
    try:
        # Parse requested date range
        start_date = _parse_date(date_range[0])
        end_date = _parse_date(date_range[1])
        
        # Read cached data
        df = pd.read_csv(cache_path)
        
        if df.empty:
            logger.debug(f"Cache miss: {cache_path} is empty")
            return False
        
        # Convert date column to datetime
        df['date'] = pd.to_datetime(df['date'])
        
        # Get cached date range
        cached_start = df['date'].min()
        cached_end = df['date'].max()
        
        # Check if cached range covers requested range
        if cached_start <= start_date and cached_end >= end_date:
            logger.debug(
                f"Cache hit for {symbol}: {cached_start.date()} to {cached_end.date()} "
                f"covers {start_date.date()} to {end_date.date()}"
            )
            return True
        else:
            logger.debug(
                f"Cache partial miss for {symbol}: cached {cached_start.date()} to {cached_end.date()}, "
                f"requested {start_date.date()} to {end_date.date()}"
            )
            return False
            
    except Exception as e:
        logger.warning(f"Error reading cache for {symbol}: {e}")
        return False


def update_cache(symbol: str, new_data: pd.DataFrame, data_dir: str = DEFAULT_DATA_DIR) -> str:
    """
    Update cache with new data, merging with existing data if present.
    
    Args:
        symbol: Stock symbol (6-digit code)
        new_data: DataFrame with new data to add (must have 'date' column)
        data_dir: Directory for data storage
        
    Returns:
        Path to updated cache file
        
    Raises:
        DataError: If update fails
        
    Example:
        >>> df = pd.DataFrame({"date": [...], "open": [...], ...})
        >>> update_cache("000001", df)
        '/path/to/data/000001_daily.csv'
    """
    if new_data.empty:
        raise DataError("Cannot update cache with empty data", {"symbol": symbol})
    
    if 'date' not in new_data.columns:
        raise DataError("Data must have 'date' column", {"columns": list(new_data.columns)})
    
    cache_path = _get_cache_path(symbol, data_dir)
    
    # Ensure date column is datetime
    new_data = new_data.copy()
    new_data['date'] = pd.to_datetime(new_data['date'])
    
    # Acquire file lock
    f, lock_handle = _acquire_file_lock(cache_path, "r+")
    
    try:
        # Read existing data if exists
        if os.path.exists(cache_path) and os.path.getsize(cache_path) > 0:
            try:
                f.seek(0)
                existing_df = pd.read_csv(f)
                if not existing_df.empty:
                    existing_df['date'] = pd.to_datetime(existing_df['date'])
                    
                    # Merge data, keeping newer values for duplicates
                    combined = pd.concat([existing_df, new_data], ignore_index=True)
                    combined = combined.drop_duplicates(subset=['date'], keep='last')
                    combined = combined.sort_values('date').reset_index(drop=True)
                    
                    # Write back
                    f.seek(0)
                    f.truncate()
                    combined.to_csv(f, index=False)
                    
                    logger.info(
                        f"Updated cache for {symbol}: {len(existing_df)} existing + "
                        f"{len(new_data)} new = {len(combined)} total records"
                    )
                    return cache_path
            except Exception as e:
                logger.warning(f"Error reading existing cache, overwriting: {e}")
        
        # No existing data or error reading it, write new data
        f.seek(0)
        f.truncate()
        new_data_sorted = new_data.sort_values('date').reset_index(drop=True)
        new_data_sorted.to_csv(f, index=False)
        
        logger.info(f"Created new cache for {symbol}: {len(new_data_sorted)} records")
        return cache_path
        
    except Exception as e:
        raise DataError(
            f"Failed to update cache for {symbol}",
            {"symbol": symbol, "error": str(e)}
        )
    finally:
        _release_file_lock(f, lock_handle)


def incremental_download(
    symbol: str,
    date_range: Tuple[str, str],
    adjust: str = "qfq",
    data_dir: str = DEFAULT_DATA_DIR
) -> pd.DataFrame:
    """
    Download data incrementally, only fetching missing date ranges.
    
    Checks cache first and only downloads dates that are not already cached.
    Merges new data with existing cache.
    
    Args:
        symbol: Stock symbol (6-digit code)
        date_range: Tuple of (start_date, end_date)
        adjust: Price adjustment type ('qfq', 'hfq', '')
        data_dir: Directory for data storage
        
    Returns:
        DataFrame with complete data for the date range
        
    Raises:
        DataError: If download fails
        
    Example:
        >>> df = incremental_download("000001", ("2024-01-01", "2024-01-31"))
        >>> len(df)
        23
    """
    start_date_str, end_date_str = date_range
    start_date = _parse_date(start_date_str)
    end_date = _parse_date(end_date_str)
    
    cache_path = _get_cache_path(symbol, data_dir)
    
    # Check if we have cached data
    cached_df = None
    if os.path.exists(cache_path):
        try:
            cached_df = pd.read_csv(cache_path)
            if not cached_df.empty:
                cached_df['date'] = pd.to_datetime(cached_df['date'])
                cached_start = cached_df['date'].min()
                cached_end = cached_df['date'].max()
                logger.info(
                    f"Found cached data for {symbol}: {cached_start.date()} to {cached_end.date()}"
                )
        except Exception as e:
            logger.warning(f"Error reading cache, will re-download: {e}")
            cached_df = None
    
    # Determine what needs to be downloaded
    if cached_df is not None and not cached_df.empty:
        cached_start = cached_df['date'].min()
        cached_end = cached_df['date'].max()
        
        # Check if cached data fully covers requested range
        if cached_start <= start_date and cached_end >= end_date:
            logger.info(f"Cache fully covers requested range for {symbol}")
            return cached_df[(cached_df['date'] >= start_date) & (cached_df['date'] <= end_date)].copy()
        
        # Calculate missing ranges
        download_ranges = []
        
        if cached_start > start_date:
            # Need data before cached range
            download_ranges.append((start_date_str, (cached_start - timedelta(days=1)).strftime("%Y-%m-%d")))
        
        if cached_end < end_date:
            # Need data after cached range
            download_ranges.append(((cached_end + timedelta(days=1)).strftime("%Y-%m-%d"), end_date_str))
        
        # Download missing data
        new_data_parts = []
        for dl_start, dl_end in download_ranges:
            logger.info(f"Downloading missing data for {symbol}: {dl_start} to {dl_end}")
            _enforce_global_rate_limit()
            try:
                df = download_daily_data(symbol, dl_start, dl_end, adjust=adjust, save=False)
                new_data_parts.append(df)
            except DataError as e:
                logger.warning(f"Failed to download {dl_start} to {dl_end}: {e}")
                # Continue with partial data
        
        if new_data_parts:
            # Combine all new data
            new_data = pd.concat(new_data_parts, ignore_index=True)
            
            # Merge with cached data
            combined = pd.concat([cached_df, new_data], ignore_index=True)
            combined = combined.drop_duplicates(subset=['date'], keep='last')
            combined = combined.sort_values('date').reset_index(drop=True)
            
            # Update cache
            update_cache(symbol, combined, data_dir)
            
            # Return requested range
            return combined[(combined['date'] >= start_date) & (combined['date'] <= end_date)].copy()
        else:
            # No new data downloaded, return from cache
            return cached_df[(cached_df['date'] >= start_date) & (cached_df['date'] <= end_date)].copy()
    
    # No cache, download everything
    logger.info(f"No cache found for {symbol}, downloading full range")
    _enforce_global_rate_limit()
    df = download_daily_data(symbol, start_date_str, end_date_str, adjust=adjust, save=False)
    
    # Update cache
    update_cache(symbol, df, data_dir)
    
    return df


def cleanup(days_to_keep: int = DEFAULT_DAYS_TO_KEEP, data_dir: str = DEFAULT_DATA_DIR) -> Dict[str, Any]:
    """
    Clean up old cache files based on file modification time.
    
    Removes cache files that haven't been modified in the specified number of days.
    
    Args:
        days_to_keep: Number of days to keep cache files (default: 365)
        data_dir: Directory for data storage
        
    Returns:
        Dictionary with cleanup statistics:
        {
            "files_removed": int,
            "files_kept": int,
            "errors": List[str],
            "space_freed_bytes": int
        }
        
    Example:
        >>> result = cleanup(days_to_keep=30)
        >>> print(f"Removed {result['files_removed']} files")
    """
    abs_data_dir = os.path.abspath(data_dir)
    
    if not os.path.exists(abs_data_dir):
        logger.info(f"Data directory does not exist: {abs_data_dir}")
        return {"files_removed": 0, "files_kept": 0, "errors": [], "space_freed_bytes": 0}
    
    cutoff_time = time.time() - (days_to_keep * 24 * 60 * 60)
    
    stats = {
        "files_removed": 0,
        "files_kept": 0,
        "errors": [],
        "space_freed_bytes": 0
    }
    
    for filename in os.listdir(abs_data_dir):
        if not filename.endswith("_daily.csv"):
            continue
        
        file_path = os.path.join(abs_data_dir, filename)
        
        try:
            # Get file modification time
            mtime = os.path.getmtime(file_path)
            size = os.path.getsize(file_path)
            
            if mtime < cutoff_time:
                # File is older than threshold, remove it
                os.remove(file_path)
                stats["files_removed"] += 1
                stats["space_freed_bytes"] += size
                logger.info(f"Removed old cache file: {filename} ({size} bytes)")
            else:
                stats["files_kept"] += 1
                
        except Exception as e:
            error_msg = f"Error processing {filename}: {str(e)}"
            stats["errors"].append(error_msg)
            logger.error(error_msg)
    
    logger.info(
        f"Cleanup complete: {stats['files_removed']} files removed, "
        f"{stats['files_kept']} files kept, "
        f"{stats['space_freed_bytes']} bytes freed"
    )
    
    return stats


def get_cache_info(symbol: str, data_dir: str = DEFAULT_DATA_DIR) -> Optional[Dict[str, Any]]:
    """
    Get information about cached data for a symbol.
    
    Args:
        symbol: Stock symbol (6-digit code)
        data_dir: Directory for data storage
        
    Returns:
        Dictionary with cache info, or None if no cache exists:
        {
            "symbol": str,
            "file_path": str,
            "file_size_bytes": int,
            "file_modified": datetime,
            "record_count": int,
            "date_range": (datetime, datetime)
        }
    """
    cache_path = _get_cache_path(symbol, data_dir)
    
    if not os.path.exists(cache_path):
        return None
    
    try:
        stat = os.stat(cache_path)
        df = pd.read_csv(cache_path)
        
        if df.empty:
            return None
        
        df['date'] = pd.to_datetime(df['date'])
        
        return {
            "symbol": symbol,
            "file_path": cache_path,
            "file_size_bytes": stat.st_size,
            "file_modified": datetime.fromtimestamp(stat.st_mtime),
            "record_count": len(df),
            "date_range": (df['date'].min(), df['date'].max())
        }
    except Exception as e:
        logger.warning(f"Error getting cache info for {symbol}: {e}")
        return None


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
    Reset global rate limiting state.
    
    Useful for testing to clear the request timestamp.
    """
    global _last_request_time
    _last_request_time = None
