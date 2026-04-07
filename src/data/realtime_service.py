"""
Real-time market data service for A-share stocks.

Provides real-time quotes using AkShare API with:
- Trading hours detection
- Rate limiting
- Batch symbol queries
- In-memory caching
"""

import time
from datetime import datetime, time as time_type
from typing import Dict, List, Optional, Any
import pandas as pd
import akshare as ak

from utils.logger import get_logger
from utils.exceptions import DataError

logger = get_logger(__name__)

# Rate limiting
MIN_REQUEST_INTERVAL = 3.0  # AkShare rate limit
_last_request_time: Optional[float] = None

# Cache settings
CACHE_TTL_SECONDS = 5  # Cache time-to-live
_price_cache: Dict[str, Dict[str, Any]] = {}  # {symbol: {price, timestamp, ...}}
_cache_timestamp: Optional[float] = None
_all_stocks_df: Optional[pd.DataFrame] = None  # Cache full stocks dataframe


def _enforce_rate_limit() -> None:
    """Enforce rate limiting between API requests."""
    global _last_request_time
    
    current_time = time.time()
    
    if _last_request_time is not None:
        elapsed = current_time - _last_request_time
        if elapsed < MIN_REQUEST_INTERVAL:
            sleep_time = MIN_REQUEST_INTERVAL - elapsed
            logger.debug(f"Rate limiting: sleeping for {sleep_time:.2f}s")
            time.sleep(sleep_time)
    
    _last_request_time = time.time()


def is_trading_hours() -> bool:
    """
    Check if current time is within A-share trading hours.
    
    Trading sessions:
    - Morning: 09:30 - 11:30
    - Afternoon: 13:00 - 15:00
    
    Returns:
        True if within trading hours, False otherwise
    """
    now = datetime.now().time()
    
    morning_start = time_type(9, 30)
    morning_end = time_type(11, 30)
    afternoon_start = time_type(13, 0)
    afternoon_end = time_type(15, 0)
    
    return (morning_start <= now <= morning_end) or \
           (afternoon_start <= now <= afternoon_end)


def get_trading_status() -> Dict[str, Any]:
    """
    Get current trading status.
    
    Returns:
        Dict with trading status info
    """
    now = datetime.now()
    
    # Trading sessions
    sessions = [
        ("morning", time_type(9, 30), time_type(11, 30)),
        ("afternoon", time_type(13, 0), time_type(15, 0))
    ]
    
    current_time = now.time()
    current_session = None
    next_session = None
    
    for name, start, end in sessions:
        if start <= current_time <= end:
            current_session = name
            break
    
    # Determine next session
    if current_time < time_type(9, 30):
        next_session = "morning"
    elif current_time < time_type(13, 0):
        next_session = "afternoon"
    else:
        next_session = "tomorrow"
    
    return {
        "is_trading": is_trading_hours(),
        "current_session": current_session,
        "next_session": next_session,
        "current_time": now.strftime("%H:%M:%S"),
        "date": now.strftime("%Y-%m-%d"),
        "weekday": now.weekday()  # 0=Monday, 6=Sunday
    }


def get_realtime_quote(symbol: str) -> Dict[str, Any]:
    """
    Get real-time quote for a single stock.
    
    Args:
        symbol: 6-digit stock code (e.g., "000001")
        
    Returns:
        Dict with quote data: price, change_pct, volume, etc.
        
    Raises:
        DataError: If fetch fails
    """
    # Check cache first
    if symbol in _price_cache:
        cached = _price_cache[symbol]
        if time.time() - cached.get("_timestamp", 0) < CACHE_TTL_SECONDS:
            logger.debug(f"Cache hit for {symbol}")
            return cached
    
    try:
        _enforce_rate_limit()
        
        # AkShare realtime quote API
        # stock_zh_a_spot_em() returns all A-share stocks
        df = ak.stock_zh_a_spot_em()
        
        # Find the specific stock
        # AkShare uses format like "000001" without prefix
        stock_row = df[df['代码'] == symbol]
        
        if stock_row.empty:
            raise DataError(
                f"Stock not found: {symbol}",
                {"symbol": symbol}
            )
        
        row = stock_row.iloc[0]
        
        quote = {
            "symbol": symbol,
            "name": row.get('名称', ''),
            "price": float(row.get('最新价', 0)),
            "change_pct": float(row.get('涨跌幅', 0)),
            "change_amount": float(row.get('涨跌额', 0)),
            "volume": int(row.get('成交量', 0)),
            "amount": float(row.get('成交额', 0)),
            "high": float(row.get('最高', 0)),
            "low": float(row.get('最低', 0)),
            "open": float(row.get('今开', 0)),
            "prev_close": float(row.get('昨收', 0)),
            "turnover_rate": float(row.get('换手率', 0)) if '换手率' in row else 0.0,
            "pe_ratio": float(row.get('市盈率-动态', 0)) if '市盈率-动态' in row else 0.0,
            "_timestamp": time.time(),
            "_source": "akshare"
        }
        
        # Update cache
        _price_cache[symbol] = quote
        
        logger.info(f"Fetched realtime quote for {symbol}: {quote['price']:.2f}")
        return quote
        
    except Exception as e:
        logger.error(f"Failed to fetch realtime quote for {symbol}: {e}")
        raise DataError(
            f"Failed to fetch realtime quote",
            {"symbol": symbol, "error": str(e)}
        )


def get_realtime_quotes_batch(symbols: List[str], use_cache: bool = True) -> Dict[str, Dict[str, Any]]:
    """
    Get real-time quotes for multiple stocks.
    
    Efficiently fetches all stocks in one API call and caches results.
    
    Note: First call fetches all A-share stocks (~5000+), may take 30-60 seconds.
    Subsequent calls use cache for 5 seconds.
    
    Args:
        symbols: List of 6-digit stock codes
        use_cache: Whether to use cached data (default: True)
        
    Returns:
        Dict mapping symbol to quote data
    """
    global _cache_timestamp, _all_stocks_df
    
    current_time = time.time()
    
    # Check if batch cache is still valid
    if use_cache and _cache_timestamp is not None:
        if current_time - _cache_timestamp < CACHE_TTL_SECONDS:
            logger.debug(f"Using batch cache ({len(symbols)} symbols)")
            return {s: _price_cache.get(s, {}) for s in symbols if s in _price_cache}
    
    try:
        _enforce_rate_limit()
        
        logger.info(f"Fetching batch quotes for {len(symbols)} symbols (this may take 30-60s on first call)")
        
        # AkShare returns all A-share stocks in one call
        # This is the only way to get realtime quotes from AkShare
        df = ak.stock_zh_a_spot_em()
        
        results = {}
        for symbol in symbols:
            stock_row = df[df['代码'] == symbol]
            
            if not stock_row.empty:
                row = stock_row.iloc[0]
                
                quote = {
                    "symbol": symbol,
                    "name": row.get('名称', ''),
                    "price": float(row.get('最新价', 0)),
                    "change_pct": float(row.get('涨跌幅', 0)),
                    "change_amount": float(row.get('涨跌额', 0)),
                    "volume": int(row.get('成交量', 0)),
                    "amount": float(row.get('成交额', 0)),
                    "high": float(row.get('最高', 0)),
                    "low": float(row.get('最低', 0)),
                    "open": float(row.get('今开', 0)),
                    "prev_close": float(row.get('昨收', 0)),
                    "turnover_rate": float(row.get('换手率', 0)) if '换手率' in row else 0.0,
                    "pe_ratio": float(row.get('市盈率-动态', 0)) if '市盈率-动态' in row else 0.0,
                    "_timestamp": current_time,
                    "_source": "akshare"
                }
                
                results[symbol] = quote
                _price_cache[symbol] = quote
            else:
                logger.warning(f"Stock not found in batch: {symbol}")
        
        _cache_timestamp = current_time
        _all_stocks_df = df  # Cache full dataframe
        
        logger.info(f"Batch fetch complete: {len(results)}/{len(symbols)} symbols")
        return results
        
    except Exception as e:
        logger.error(f"Failed to fetch batch quotes: {e}")
        raise DataError(
            f"Failed to fetch batch realtime quotes",
            {"symbols": symbols, "error": str(e)}
        )


def get_realtime_quotes_by_names(names: List[str]) -> Dict[str, Dict[str, Any]]:
    """
    Get real-time quotes by stock names.
    
    Args:
        names: List of stock names (e.g., ["平安银行", "万科A"])
        
    Returns:
        Dict mapping name to quote data
    """
    try:
        _enforce_rate_limit()
        
        df = ak.stock_zh_a_spot_em()
        
        results = {}
        for name in names:
            stock_row = df[df['名称'] == name]
            
            if not stock_row.empty:
                row = stock_row.iloc[0]
                symbol = row.get('代码', '')
                
                quote = {
                    "symbol": symbol,
                    "name": name,
                    "price": float(row.get('最新价', 0)),
                    "change_pct": float(row.get('涨跌幅', 0)),
                    "change_amount": float(row.get('涨跌额', 0)),
                    "volume": int(row.get('成交量', 0)),
                    "amount": float(row.get('成交额', 0)),
                    "high": float(row.get('最高', 0)),
                    "low": float(row.get('最低', 0)),
                    "open": float(row.get('今开', 0)),
                    "prev_close": float(row.get('昨收', 0)),
                    "_timestamp": time.time(),
                    "_source": "akshare"
                }
                
                results[name] = quote
                _price_cache[symbol] = quote
        
        return results
        
    except Exception as e:
        logger.error(f"Failed to fetch quotes by names: {e}")
        raise DataError(
            f"Failed to fetch quotes by names",
            {"names": names, "error": str(e)}
        )


def clear_cache() -> None:
    """Clear all cached data."""
    global _cache_timestamp
    _price_cache.clear()
    _cache_timestamp = None
    logger.info("Realtime cache cleared")


def get_cache_stats() -> Dict[str, Any]:
    """Get cache statistics."""
    return {
        "cached_symbols": len(_price_cache),
        "cache_age_seconds": time.time() - _cache_timestamp if _cache_timestamp else 0,
        "cache_ttl_seconds": CACHE_TTL_SECONDS
    }


def preload_all_stocks(timeout: int = 120) -> bool:
    """
    Preload all A-share stock data into cache.
    
    This is a heavy operation (30-60 seconds) but makes subsequent queries instant.
    Call this during app startup or in background.
    
    Args:
        timeout: Maximum time to wait in seconds (default: 120)
        
    Returns:
        True if successful, False otherwise
    """
    global _all_stocks_df, _cache_timestamp
    
    try:
        logger.info("Preloading all A-share stock data...")
        start_time = time.time()
        
        df = ak.stock_zh_a_spot_em()
        
        elapsed = time.time() - start_time
        logger.info(f"Preloaded {len(df)} stocks in {elapsed:.1f}s")
        
        _all_stocks_df = df
        _cache_timestamp = time.time()
        
        return True
        
    except Exception as e:
        logger.error(f"Failed to preload stocks: {e}")
        return False


def get_quote_from_cache(symbol: str) -> Optional[Dict[str, Any]]:
    """
    Get quote from preloaded cache without API call.
    
    Use this for instant lookups after preload_all_stocks() has been called.
    
    Args:
        symbol: 6-digit stock code
        
    Returns:
        Quote dict or None if not in cache
    """
    global _all_stocks_df
    
    if _all_stocks_df is None:
        return None
    
    stock_row = _all_stocks_df[_all_stocks_df['代码'] == symbol]
    
    if stock_row.empty:
        return None
    
    row = stock_row.iloc[0]
    
    return {
        "symbol": symbol,
        "name": row.get('名称', ''),
        "price": float(row.get('最新价', 0)),
        "change_pct": float(row.get('涨跌幅', 0)),
        "change_amount": float(row.get('涨跌额', 0)),
        "volume": int(row.get('成交量', 0)),
        "amount": float(row.get('成交额', 0)),
        "high": float(row.get('最高', 0)),
        "low": float(row.get('最低', 0)),
        "open": float(row.get('今开', 0)),
        "prev_close": float(row.get('昨收', 0)),
        "_timestamp": _cache_timestamp,
        "_source": "akshare_cache"
    }