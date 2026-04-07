"""
Signal Generation Framework module for A-share quantitative trading system.

Provides signal types, priorities, deduplication, and conflict resolution
for trading strategies.

QA Scenarios:
- Signal deduplication works correctly
- STOP_LOSS has highest priority
- TAKE_PROFIT has second highest priority
- SELL has higher priority than BUY
- Multiple signals of same type merge to single signal

Priority Order (highest to lowest):
1. STOP_LOSS - Risk management, must execute immediately
2. TAKE_PROFIT - Profit protection, execute before other trading signals
3. SELL - Exit signals, execute before entry
4. BUY - Entry signals
5. HOLD - Default/no action, lowest priority
"""

from __future__ import annotations

from enum import IntEnum, unique
from typing import Any, List, Optional, Sequence, Set, Union

from src.utils.exceptions import StrategyError
from src.utils.logger import get_logger


# Module logger
logger = get_logger(__name__)


@unique
class Signal(IntEnum):
    """
    Trading signal types enumeration.
    
    Provides standardized signal types with integer values for compatibility
    with existing code that uses -1/0/1 integer signals.
    
    Values:
        STOP_LOSS (-2): Risk management exit signal (highest priority)
        SELL (-1): Normal sell/exit signal
        HOLD (0): No action/default signal
        BUY (1): Normal buy/entry signal
        TAKE_PROFIT (2): Profit taking signal
    
    Examples:
        >>> signal = Signal.BUY
        >>> print(signal.value)
        1
        >>> signal == Signal.BUY
        True
        >>> signal in {Signal.BUY, Signal.SELL}
        True
    """
    STOP_LOSS = -2
    SELL = -1
    HOLD = 0
    BUY = 1
    TAKE_PROFIT = 2
    
    def __str__(self) -> str:
        """Return human-readable signal name."""
        return self.name
    
    def __repr__(self) -> str:
        """Return detailed representation."""
        return f"Signal.{self.name}({self.value})"


class SignalPriority:
    """
    Signal priority constants and utilities.
    
    Priority is represented as an integer where higher values indicate
    higher priority in signal resolution.
    
    Priority Order (highest to lowest):
        STOP_LOSS (100): Critical risk management
        TAKE_PROFIT (90): Profit protection
        SELL (70): Exit signals
        BUY (50): Entry signals
        HOLD (10): Default/no action
    
    Examples:
        >>> SignalPriority.STOP_LOSS > SignalPriority.BUY
        True
        >>> get_signal_priority(Signal.STOP_LOSS)
        100
    """
    
    # Priority values (higher = more important)
    STOP_LOSS = 100
    TAKE_PROFIT = 90
    SELL = 70
    BUY = 50
    HOLD = 10
    
    @classmethod
    def get_priority_map(cls) -> dict[Signal, int]:
        """Get mapping of signals to their priorities."""
        return {
            Signal.STOP_LOSS: cls.STOP_LOSS,
            Signal.TAKE_PROFIT: cls.TAKE_PROFIT,
            Signal.SELL: cls.SELL,
            Signal.BUY: cls.BUY,
            Signal.HOLD: cls.HOLD,
        }


def get_signal_priority(signal: Signal) -> int:
    """
    Get the priority value for a signal.
    
    Args:
        signal: The signal to get priority for
    
    Returns:
        Integer priority value (higher = more important)
    
    Examples:
        >>> get_signal_priority(Signal.STOP_LOSS)
        100
        >>> get_signal_priority(Signal.HOLD)
        10
    """
    priority_map = SignalPriority.get_priority_map()
    return priority_map.get(signal, SignalPriority.HOLD)


def merge_signals(signals: Sequence[Union[Signal, None]]) -> Signal:
    """
    Merge multiple signals into a single signal using priority rules.
    
    When multiple signals are generated (e.g., from different strategies
    or risk management), this function resolves conflicts by selecting
    the signal with the highest priority.
    
    Priority Order: STOP_LOSS > TAKE_PROFIT > SELL > BUY > HOLD
    
    Args:
        signals: List of signals to merge. None values are treated as HOLD.
    
    Returns:
        The highest priority signal from the list. Returns HOLD if the
        list is empty or contains only None values.
    
    Examples:
        >>> merge_signals([Signal.BUY, Signal.STOP_LOSS])
        Signal.STOP_LOSS
        >>> merge_signals([Signal.BUY, Signal.SELL])
        Signal.SELL
        >>> merge_signals([])
        Signal.HOLD
        >>> merge_signals([Signal.BUY, None])
        Signal.BUY
    """
    if not signals:
        return Signal.HOLD
    
    # Filter out None values and convert to Signal list
    valid_signals: Sequence[Signal] = [
        s if s is not None else Signal.HOLD 
        for s in signals
    ]
    
    if not valid_signals:
        return Signal.HOLD
    
    # Find the signal with highest priority
    highest_priority_signal = max(
        valid_signals,
        key=lambda s: get_signal_priority(s)
    )
    
    logger.debug(
        f"Merged {len(valid_signals)} signals into {highest_priority_signal.name} "
        f"(priority: {get_signal_priority(highest_priority_signal)})"
    )
    
    return highest_priority_signal


def deduplicate_signals(signals: List[Signal]) -> List[Signal]:
    """
    Remove duplicate signals from a list while preserving order.
    
    When multiple strategies generate the same signal type, we only need
    to consider it once. This function removes duplicates.
    
    Args:
        signals: List of signals that may contain duplicates
    
    Returns:
        List of unique signals (first occurrence is kept)
    
    Examples:
        >>> deduplicate_signals([Signal.BUY, Signal.BUY, Signal.SELL])
        [Signal.BUY, Signal.SELL]
        >>> deduplicate_signals([Signal.HOLD, Signal.HOLD])
        [Signal.HOLD]
        >>> deduplicate_signals([])
        []
    """
    if not signals:
        return []
    
    seen: Set[Signal] = set()
    unique_signals: List[Signal] = []
    
    for signal in signals:
        if signal not in seen:
            seen.add(signal)
            unique_signals.append(signal)
    
    logger.debug(f"Deduplicated {len(signals)} signals to {len(unique_signals)} unique")
    
    return unique_signals


def resolve_signal_conflict(signals: List[Signal]) -> Signal:
    """
    Resolve conflicts between multiple signals.
    
    This is an alias for merge_signals() for semantic clarity.
    When you have conflicting signals, use this function to determine
    which signal should be executed.
    
    Priority Order: STOP_LOSS > TAKE_PROFIT > SELL > BUY > HOLD
    
    Args:
        signals: List of conflicting signals
    
    Returns:
        The signal with highest priority
    
    Examples:
        >>> resolve_signal_conflict([Signal.BUY, Signal.SELL])
        Signal.SELL
        >>> resolve_signal_conflict([Signal.STOP_LOSS, Signal.TAKE_PROFIT])
        Signal.STOP_LOSS
    """
    return merge_signals(signals)


class SignalValidationError(StrategyError):
    """Exception raised for invalid signal operations."""
    pass


def is_valid_signal(obj: Any) -> bool:
    """
    Check if an object is a valid Signal.
    
    Args:
        obj: Object to validate
    
    Returns:
        True if obj is a Signal instance, False otherwise
    
    Examples:
        >>> is_valid_signal(Signal.BUY)
        True
        >>> is_valid_signal("BUY")
        False
        >>> is_valid_signal(1)
        False
    """
    return isinstance(obj, Signal)


def signal_to_string(signal: Signal) -> str:
    """
    Convert a Signal to its string representation.
    
    Args:
        signal: Signal to convert
    
    Returns:
        String name of the signal (e.g., "BUY", "SELL")
    
    Examples:
        >>> signal_to_string(Signal.BUY)
        'BUY'
        >>> signal_to_string(Signal.STOP_LOSS)
        'STOP_LOSS'
    """
    return signal.name


def int_to_signal(value: int) -> Signal:
    """
    Convert an integer value to a Signal enum.
    
    Args:
        value: Integer value representing a signal (-2, -1, 0, 1, 2)
    
    Returns:
        Corresponding Signal enum value
    
    Raises:
        SignalValidationError: If value does not correspond to a valid signal
    
    Examples:
        >>> int_to_signal(1)
        Signal.BUY
        >>> int_to_signal(-2)
        Signal.STOP_LOSS
        >>> int_to_signal(0)
        Signal.HOLD
    """
    try:
        return Signal(value)
    except ValueError as e:
        raise SignalValidationError(
            f"Invalid signal value: {value}. "
            f"Expected one of: {[s.value for s in Signal]}",
            {"value": value}
        ) from e


class SignalGenerator:
    """
    Signal generator for collecting and resolving signals from multiple sources.
    
    This class manages signals from different strategies or components,
    handles deduplication, and resolves conflicts using priority rules.
    
    Attributes:
        _signals: Dictionary mapping signal types to their source names
        _signal_sources: Dictionary tracking which sources generated which signals
    
    Examples:
        >>> generator = SignalGenerator()
        >>> generator.add_signal(Signal.BUY, "dual_ma_strategy")
        >>> generator.add_signal(Signal.SELL, "bollinger_strategy")
        >>> generator.get_resolved_signal()
        Signal.SELL  # SELL has higher priority than BUY
    """
    
    def __init__(self) -> None:
        """Initialize the signal generator."""
        # Store signals and their sources
        self._signals: dict[Signal, Set[str]] = {}
        self._signal_sources: dict[str, Signal] = {}
        
        logger.debug("SignalGenerator initialized")
    
    def add_signal(self, signal: Signal, source: str) -> None:
        """
        Add a signal from a specific source.
        
        Args:
            signal: The signal to add
            source: Name of the source generating this signal (e.g., strategy name)
        
        Examples:
            >>> generator = SignalGenerator()
            >>> generator.add_signal(Signal.BUY, "dual_ma")
            >>> generator.add_signal(Signal.SELL, "bollinger")
        """
        # Initialize set for this signal type if not exists
        if signal not in self._signals:
            self._signals[signal] = set()
        
        # Add source to the signal
        self._signals[signal].add(source)
        self._signal_sources[source] = signal
        
        logger.debug(f"Added signal {signal.name} from source '{source}'")
    
    def get_signals(self) -> List[Signal]:
        """
        Get all unique signals added to the generator.
        
        Returns:
            List of unique signal types
        
        Examples:
            >>> generator = SignalGenerator()
            >>> generator.add_signal(Signal.BUY, "strategy_a")
            >>> generator.add_signal(Signal.BUY, "strategy_b")
            >>> generator.get_signals()
            [Signal.BUY]
        """
        return list(self._signals.keys())
    
    def get_resolved_signal(self) -> Signal:
        """
        Get the resolved signal using priority rules.
        
        Returns:
            The highest priority signal. Returns HOLD if no signals.
        
        Examples:
            >>> generator = SignalGenerator()
            >>> generator.add_signal(Signal.BUY, "strategy_a")
            >>> generator.add_signal(Signal.SELL, "strategy_b")
            >>> generator.get_resolved_signal()
            Signal.SELL  # SELL > BUY
        """
        if not self._signals:
            return Signal.HOLD
        
        # Get all signals and resolve using priority
        signals_list: List[Union[Signal, None]] = list(self._signals.keys())
        resolved = merge_signals(signals_list)
        
        logger.info(
            f"Resolved {len(signals_list)} signal types to {resolved.name} "
            f"(priority: {get_signal_priority(resolved)})"
        )
        
        return resolved
    
    def get_signal_sources(self, signal: Signal) -> Set[str]:
        """
        Get all sources that generated a specific signal.
        
        Args:
            signal: The signal to look up
        
        Returns:
            Set of source names that generated this signal
        
        Examples:
            >>> generator = SignalGenerator()
            >>> generator.add_signal(Signal.BUY, "strategy_a")
            >>> generator.add_signal(Signal.BUY, "strategy_b")
            >>> generator.get_signal_sources(Signal.BUY)
            {'strategy_a', 'strategy_b'}
        """
        return self._signals.get(signal, set()).copy()
    
    def clear(self) -> None:
        """
        Clear all signals from the generator.
        
        Examples:
            >>> generator = SignalGenerator()
            >>> generator.add_signal(Signal.BUY, "strategy")
            >>> generator.clear()
            >>> generator.get_signals()
            []
        """
        self._signals.clear()
        self._signal_sources.clear()
        logger.debug("SignalGenerator cleared")
    
    def has_signal(self, signal: Signal) -> bool:
        """
        Check if a specific signal has been added.
        
        Args:
            signal: Signal to check for
        
        Returns:
            True if the signal exists, False otherwise
        
        Examples:
            >>> generator = SignalGenerator()
            >>> generator.add_signal(Signal.BUY, "strategy")
            >>> generator.has_signal(Signal.BUY)
            True
            >>> generator.has_signal(Signal.SELL)
            False
        """
        return signal in self._signals
    
    def get_signal_count(self) -> int:
        """
        Get the number of unique signal types.
        
        Returns:
            Number of unique signal types (not counting sources)
        
        Examples:
            >>> generator = SignalGenerator()
            >>> generator.add_signal(Signal.BUY, "strategy_a")
            >>> generator.add_signal(Signal.BUY, "strategy_b")
            >>> generator.get_signal_count()
            1
        """
        return len(self._signals)
    
    def get_total_source_count(self) -> int:
        """
        Get the total number of signal sources.
        
        Returns:
            Number of sources that have added signals
        
        Examples:
            >>> generator = SignalGenerator()
            >>> generator.add_signal(Signal.BUY, "strategy_a")
            >>> generator.add_signal(Signal.BUY, "strategy_b")
            >>> generator.get_total_source_count()
            2
        """
        return len(self._signal_sources)
