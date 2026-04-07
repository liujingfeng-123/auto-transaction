"""
Circuit Breaker and Drawdown Monitoring System.

This module provides risk management functionality for:
- Tracking portfolio drawdown from peak value
- Implementing circuit breaker levels for risk mitigation
- Automatically halting trading when drawdown exceeds thresholds

Usage:
    monitor = DrawdownMonitor()
    breaker = CircuitBreaker()
    
    # Update with current portfolio value
    info = monitor.update(current_value)
    breaker.update(current_value)
    
    # Check if trading should halt
    if breaker.should_halt():
        # Close all positions and stop trading
        pass
"""

from enum import Enum
from dataclasses import dataclass
from typing import Optional
from config.settings import get_settings


class CircuitBreakerStatus(Enum):
    """Status levels for circuit breaker system."""
    
    NORMAL = "normal"      # No action needed (<5% drawdown)
    WARNING = "warning"    # >5% drawdown - log warning
    REDUCE = "reduce"      # >10% drawdown - reduce positions by 50%
    HALT = "halt"          # >15% drawdown - close all positions, stop trading


@dataclass
class DrawdownInfo:
    """Container for drawdown calculation results."""
    
    current_value: float
    peak_value: float
    drawdown_pct: float
    status: CircuitBreakerStatus


def calculate_drawdown(peak_value: float, current_value: float) -> float:
    """
    Calculate drawdown percentage from peak value.
    
    Formula: drawdown = (peak - current) / peak
    
    Args:
        peak_value: The peak portfolio value
        current_value: The current portfolio value
        
    Returns:
        float: Drawdown as percentage (e.g., 0.10 = 10% drawdown)
               Returns 0.0 if peak is zero/negative or if current exceeds peak
    """
    if peak_value is None or peak_value <= 0:
        return 0.0
    
    # No drawdown if current >= peak
    if current_value >= peak_value:
        return 0.0
    
    return (peak_value - current_value) / peak_value


def check_circuit_breaker(
    drawdown_pct: float,
    warning_threshold: float = 0.05,
    reduce_threshold: float = 0.10,
    halt_threshold: float = 0.15
) -> CircuitBreakerStatus:
    """
    Determine circuit breaker status based on drawdown percentage.
    
    Args:
        drawdown_pct: Current drawdown as percentage (e.g., 0.10 = 10%)
        warning_threshold: Drawdown level to trigger WARNING (default: 5%)
        reduce_threshold: Drawdown level to trigger REDUCE (default: 10%)
        halt_threshold: Drawdown level to trigger HALT (default: 15%)
        
    Returns:
        CircuitBreakerStatus: The appropriate status level
    """
    if drawdown_pct >= halt_threshold:
        return CircuitBreakerStatus.HALT
    elif drawdown_pct >= reduce_threshold:
        return CircuitBreakerStatus.REDUCE
    elif drawdown_pct >= warning_threshold:
        return CircuitBreakerStatus.WARNING
    return CircuitBreakerStatus.NORMAL


class DrawdownMonitor:
    """
    Monitor portfolio drawdown and provide status updates.
    
    Tracks the peak portfolio value and calculates current drawdown
    percentage. Provides status based on configurable thresholds.
    
    Attributes:
        warning_threshold: Drawdown level to trigger WARNING (default: 5%)
        reduce_threshold: Drawdown level to trigger REDUCE (default: 10%)
        halt_threshold: Drawdown level to trigger HALT (default: 15%)
        peak_value: The highest portfolio value seen
    """
    
    def __init__(
        self,
        warning_threshold: float = 0.05,
        reduce_threshold: float = 0.10,
        halt_threshold: float = 0.15
    ):
        """
        Initialize the drawdown monitor.
        
        Args:
            warning_threshold: Drawdown level to trigger WARNING (default: 5%)
            reduce_threshold: Drawdown level to trigger REDUCE (default: 10%)
            halt_threshold: Drawdown level to trigger HALT (default: 15%)
        """
        self.warning_threshold = warning_threshold
        self.reduce_threshold = reduce_threshold
        self.halt_threshold = halt_threshold
        self.peak_value: Optional[float] = None
    
    def update(self, current_value: float) -> DrawdownInfo:
        """
        Update peak value and calculate current drawdown.
        
        If current_value exceeds the current peak, updates the peak.
        Then calculates drawdown and determines status.
        
        Args:
            current_value: Current portfolio value
            
        Returns:
            DrawdownInfo: Complete drawdown information including status
        """
        # Update peak if current value is higher
        if self.peak_value is None or current_value > self.peak_value:
            self.peak_value = current_value
        
        # Calculate drawdown and get status
        drawdown = self._calculate_drawdown(current_value)
        status = self._get_status(drawdown)
        
        return DrawdownInfo(
            current_value=current_value,
            peak_value=self.peak_value,
            drawdown_pct=drawdown,
            status=status
        )
    
    def _calculate_drawdown(self, current_value: float) -> float:
        """
        Calculate drawdown percentage from peak.
        
        Args:
            current_value: Current portfolio value
            
        Returns:
            float: Drawdown as percentage (0.0 to 1.0)
        """
        if self.peak_value is None:
            return 0.0
        return calculate_drawdown(self.peak_value, current_value)
    
    def _get_status(self, drawdown: float) -> CircuitBreakerStatus:
        """
        Determine circuit breaker status based on drawdown.
        
        Args:
            drawdown: Current drawdown percentage
            
        Returns:
            CircuitBreakerStatus: The appropriate status level
        """
        return check_circuit_breaker(
            drawdown,
            self.warning_threshold,
            self.reduce_threshold,
            self.halt_threshold
        )


class CircuitBreaker:
    """
    Circuit breaker system for risk management.
    
    Monitors portfolio drawdown and implements trading halts
    when drawdown exceeds configured thresholds.
    
    Features:
    - Automatic peak value tracking
    - Three-tier status system (WARNING, REDUCE, HALT)
    - Trading halt detection
    
    Usage:
        breaker = CircuitBreaker()
        
        # Update with portfolio value
        breaker.update(10000)  # Initial value
        breaker.update(9500)   # 5% drawdown - WARNING
        
        # Check if trading should halt
        if breaker.should_halt():
            # Close all positions
            pass
    """
    
    def __init__(
        self,
        warning_threshold: float = 0.05,
        reduce_threshold: float = 0.10,
        halt_threshold: float = 0.15
    ):
        """
        Initialize the circuit breaker.
        
        Args:
            warning_threshold: Drawdown level to trigger WARNING (default: 5%)
            reduce_threshold: Drawdown level to trigger REDUCE (default: 10%)
            halt_threshold: Drawdown level to trigger HALT (default: 15%)
        """
        self._monitor = DrawdownMonitor(
            warning_threshold=warning_threshold,
            reduce_threshold=reduce_threshold,
            halt_threshold=halt_threshold
        )
        self._current_value: Optional[float] = None
    
    @property
    def status(self) -> CircuitBreakerStatus:
        """Get current circuit breaker status."""
        if self._monitor.peak_value is None or self._current_value is None:
            return CircuitBreakerStatus.NORMAL
        drawdown = self._monitor._calculate_drawdown(self._current_value)
        return self._monitor._get_status(drawdown)
    
    @property
    def is_trading_halted(self) -> bool:
        """Check if trading is currently halted."""
        return self.status == CircuitBreakerStatus.HALT
    
    def update(self, current_value: float) -> None:
        """
        Update circuit breaker with current portfolio value.
        
        Updates the internal peak value and recalculates status.
        
        Args:
            current_value: Current portfolio value
        """
        self._current_value = current_value
        self._monitor.update(current_value)
    
    def should_halt(self) -> bool:
        """
        Check if trading should be halted.
        
        Returns:
            bool: True if status is HALT, False otherwise
        """
        return self.is_trading_halted
    
    def get_status(self) -> DrawdownInfo:
        """
        Get complete drawdown status information.
        
        Returns:
            DrawdownInfo: Current drawdown information
        """
        if self._monitor.peak_value is None or self._current_value is None:
            return DrawdownInfo(
                current_value=0,
                peak_value=0,
                drawdown_pct=0.0,
                status=CircuitBreakerStatus.NORMAL
            )
        
        drawdown = self._monitor._calculate_drawdown(self._current_value)
        status = self._monitor._get_status(drawdown)
        
        return DrawdownInfo(
            current_value=self._current_value,
            peak_value=self._monitor.peak_value,
            drawdown_pct=drawdown,
            status=status
        )
    
    def reset(self) -> None:
        """
        Reset circuit breaker to initial state.
        
        Clears peak value and resets status to NORMAL.
        Use when manually resuming trading after halt.
        """
        self._monitor.peak_value = None
        self._current_value = None
