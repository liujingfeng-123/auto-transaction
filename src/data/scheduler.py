"""
Market data scheduler for automatic updates during trading hours.

Provides:
- Trading hours-aware scheduling
- Background data refresh
- Configurable update intervals
- Graceful start/stop
"""

import threading
import time
from datetime import datetime, time as time_type
from typing import Callable, List, Optional, Dict, Any
from enum import Enum

from utils.logger import get_logger
from data.realtime_service import (
    is_trading_hours,
    get_trading_status,
    get_realtime_quotes_batch,
    clear_cache
)

logger = get_logger(__name__)


class SchedulerState(Enum):
    """Scheduler running state."""
    STOPPED = "stopped"
    RUNNING = "running"
    PAUSED = "paused"


class MarketDataScheduler:
    """
    Background scheduler for market data updates.
    
    Features:
    - Only updates during trading hours
    - Configurable interval
    - Callback-based notifications
    - Thread-safe
    
    Example:
        scheduler = MarketDataScheduler(symbols=["000001", "000002"])
        scheduler.on_update = lambda data: print(data)
        scheduler.start()
        # ... later
        scheduler.stop()
    """
    
    # Trading sessions (A-share)
    TRADING_SESSIONS = [
        (time_type(9, 30), time_type(11, 30)),   # Morning
        (time_type(13, 0), time_type(15, 0)),    # Afternoon
    ]
    
    def __init__(
        self,
        symbols: Optional[List[str]] = None,
        interval_seconds: int = 10,
        update_on_start: bool = True
    ):
        """
        Initialize scheduler.
        
        Args:
            symbols: List of stock symbols to monitor
            interval_seconds: Update interval in seconds (default: 10)
            update_on_start: Whether to update immediately on start
        """
        self.symbols = symbols or []
        self.interval = interval_seconds
        self.update_on_start = update_on_start
        
        self._state = SchedulerState.STOPPED
        self._thread: Optional[threading.Thread] = None
        self._stop_event = threading.Event()
        
        # Callbacks
        self.on_update: Optional[Callable[[Dict[str, Any]], None]] = None
        self.on_error: Optional[Callable[[Exception], None]] = None
        self.on_status_change: Optional[Callable[[SchedulerState], None]] = None
        
        # Statistics
        self._update_count = 0
        self._error_count = 0
        self._last_update_time: Optional[datetime] = None
    
    @property
    def state(self) -> SchedulerState:
        """Current scheduler state."""
        return self._state
    
    @property
    def is_running(self) -> bool:
        """Check if scheduler is running."""
        return self._state == SchedulerState.RUNNING
    
    def add_symbol(self, symbol: str) -> None:
        """Add a symbol to monitor."""
        if symbol not in self.symbols:
            self.symbols.append(symbol)
            logger.info(f"Added symbol to scheduler: {symbol}")
    
    def remove_symbol(self, symbol: str) -> None:
        """Remove a symbol from monitoring."""
        if symbol in self.symbols:
            self.symbols.remove(symbol)
            logger.info(f"Removed symbol from scheduler: {symbol}")
    
    def set_symbols(self, symbols: List[str]) -> None:
        """Set symbols to monitor."""
        self.symbols = list(symbols)
        logger.info(f"Updated symbols: {len(self.symbols)} symbols")
    
    def start(self) -> None:
        """Start the scheduler."""
        if self._state == SchedulerState.RUNNING:
            logger.warning("Scheduler already running")
            return
        
        logger.info(f"Starting scheduler with {len(self.symbols)} symbols, interval={self.interval}s")
        
        self._stop_event.clear()
        self._state = SchedulerState.RUNNING
        
        self._thread = threading.Thread(
            target=self._run_loop,
            name="MarketDataScheduler",
            daemon=True
        )
        self._thread.start()
        
        if self.on_status_change:
            self.on_status_change(self._state)
    
    def stop(self) -> None:
        """Stop the scheduler."""
        if self._state == SchedulerState.STOPPED:
            logger.warning("Scheduler already stopped")
            return
        
        logger.info("Stopping scheduler")
        
        self._stop_event.set()
        self._state = SchedulerState.STOPPED
        
        if self._thread and self._thread.is_alive():
            self._thread.join(timeout=5)
        
        if self.on_status_change:
            self.on_status_change(self._state)
    
    def pause(self) -> None:
        """Pause the scheduler (keeps thread running but stops updates)."""
        if self._state == SchedulerState.RUNNING:
            self._state = SchedulerState.PAUSED
            logger.info("Scheduler paused")
            if self.on_status_change:
                self.on_status_change(self._state)
    
    def resume(self) -> None:
        """Resume a paused scheduler."""
        if self._state == SchedulerState.PAUSED:
            self._state = SchedulerState.RUNNING
            logger.info("Scheduler resumed")
            if self.on_status_change:
                self.on_status_change(self._state)
    
    def force_update(self) -> Optional[Dict[str, Any]]:
        """
        Force an immediate update regardless of trading hours.
        
        Returns:
            Latest quote data or None on error
        """
        logger.info("Forcing immediate update")
        return self._do_update()
    
    def get_stats(self) -> Dict[str, Any]:
        """Get scheduler statistics."""
        return {
            "state": self._state.value,
            "symbols_count": len(self.symbols),
            "interval_seconds": self.interval,
            "update_count": self._update_count,
            "error_count": self._error_count,
            "last_update": self._last_update_time.isoformat() if self._last_update_time else None,
            "is_trading_hours": is_trading_hours()
        }
    
    def _run_loop(self) -> None:
        """Main scheduler loop (runs in background thread)."""
        logger.info("Scheduler loop started")
        
        # Immediate update on start
        if self.update_on_start:
            self._do_update()
        
        while not self._stop_event.is_set():
            try:
                # Check if paused
                if self._state == SchedulerState.PAUSED:
                    time.sleep(1)
                    continue
                
                # Check trading hours
                if is_trading_hours():
                    self._do_update()
                    # Wait for interval (but check stop event)
                    self._stop_event.wait(timeout=self.interval)
                else:
                    # Not trading hours - sleep longer
                    logger.debug("Outside trading hours, waiting...")
                    self._stop_event.wait(timeout=60)  # Check every minute
                    
            except Exception as e:
                logger.error(f"Error in scheduler loop: {e}")
                self._error_count += 1
                if self.on_error:
                    self.on_error(e)
                time.sleep(5)  # Prevent tight error loop
        
        logger.info("Scheduler loop stopped")
    
    def _do_update(self) -> Optional[Dict[str, Any]]:
        """Perform the actual data update."""
        if not self.symbols:
            logger.debug("No symbols to update")
            return None
        
        try:
            logger.debug(f"Updating {len(self.symbols)} symbols")
            
            # Fetch quotes
            quotes = get_realtime_quotes_batch(self.symbols, use_cache=False)
            
            self._update_count += 1
            self._last_update_time = datetime.now()
            
            # Notify callback
            if self.on_update:
                self.on_update(quotes)
            
            return quotes
            
        except Exception as e:
            logger.error(f"Update failed: {e}")
            self._error_count += 1
            if self.on_error:
                self.on_error(e)
            return None


# Global scheduler instance (singleton pattern)
_scheduler_instance: Optional[MarketDataScheduler] = None


def get_scheduler(
    symbols: Optional[List[str]] = None,
    interval_seconds: int = 10,
    auto_start: bool = False
) -> MarketDataScheduler:
    """
    Get or create the global scheduler instance.
    
    Args:
        symbols: Symbols to monitor (only used on first call)
        interval_seconds: Update interval (only used on first call)
        auto_start: Whether to start automatically
        
    Returns:
        Global scheduler instance
    """
    global _scheduler_instance
    
    if _scheduler_instance is None:
        _scheduler_instance = MarketDataScheduler(
            symbols=symbols or [],
            interval_seconds=interval_seconds
        )
        logger.info("Created global scheduler instance")
    
    if auto_start and not _scheduler_instance.is_running:
        _scheduler_instance.start()
    
    return _scheduler_instance


def stop_scheduler() -> None:
    """Stop the global scheduler."""
    global _scheduler_instance
    
    if _scheduler_instance and _scheduler_instance.is_running:
        _scheduler_instance.stop()
        logger.info("Global scheduler stopped")


def is_scheduler_running() -> bool:
    """Check if global scheduler is running."""
    global _scheduler_instance
    return _scheduler_instance is not None and _scheduler_instance.is_running