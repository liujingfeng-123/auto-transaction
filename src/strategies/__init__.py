"""
交易策略模块
包含各种交易策略的实现和信号管理
"""

from src.strategies.base import BaseStrategy
from src.strategies.signal import (
    Signal,
    SignalPriority,
    SignalGenerator,
    SignalValidationError,
    merge_signals,
    deduplicate_signals,
    resolve_signal_conflict,
    get_signal_priority,
    is_valid_signal,
    signal_to_string,
    int_to_signal,
)

__all__ = [
    'BaseStrategy',
    'Signal',
    'SignalPriority',
    'SignalGenerator',
    'SignalValidationError',
    'merge_signals',
    'deduplicate_signals',
    'resolve_signal_conflict',
    'get_signal_priority',
    'is_valid_signal',
    'signal_to_string',
    'int_to_signal',
]